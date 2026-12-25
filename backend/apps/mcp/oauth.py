"""Claude-ийг админы бүртгэлд холбох OAuth 2.1 (authorization code + PKCE).

Урсгал: Claude `authorize/` хуудсыг нээнэ → супер админ имэйл, нууц үгээ оруулж зөвшөөрнө → Claude нэг удаагийн
кодыг token болгож солино. Код, token-ийг зөвхөн REDIRECT_URIS болон өөрийн компьютер (loopback) руу буцаана.
"""

import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt

from apps.accounts import lockout
from apps.accounts.views import client_ip

from .models import McpConnection

# Бүх Claude нэг нийтийн client ашиглана: нууцгүй, хамгаалалт нь PKCE болон доорх буцах хаягийн жагсаалт.
CLIENT_ID = "claude"
REDIRECT_URIS = ("https://claude.ai/api/mcp/auth_callback", "https://claude.com/api/mcp/auth_callback")
LOOPBACK_HOSTS = ("localhost", "127.0.0.1")  # Claude Code

CODE_TTL = timedelta(minutes=5)
ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL = timedelta(days=30)

AUTHORIZE_PARAMS = ("response_type", "client_id", "redirect_uri", "code_challenge", "code_challenge_method", "state")
CHALLENGE_RE = re.compile(r"[A-Za-z0-9_-]{43}")


def _url(request, path: str) -> str:
    return request.build_absolute_uri(f"/{settings.URL_PREFIX}api/{path}")


def resource_url(request) -> str:
    return _url(request, "mcp")


def resource_metadata_url(request) -> str:
    return _url(request, "mcp/.well-known/oauth-protected-resource")


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def is_allowed_redirect(uri: str) -> bool:
    if uri in REDIRECT_URIS:
        return True
    try:
        parts = urlsplit(uri)
        return (
            parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS and parts.port is not None
            and "@" not in parts.netloc and not parts.fragment and len(uri) <= 300
        )
    except ValueError:
        return False


def _is_live(connection: McpConnection) -> bool:
    """Хэрэглэгч супер админ хэвээр, нууц үг нь холбосноос хойш солигдоогүй эсэх."""
    user = connection.user
    return (
        user.is_active and user.is_superuser
        and hmac.compare_digest(connection.session_hash, user.get_session_auth_hash())
    )


def user_for_token(token: str):
    """Хүчинтэй access token-ий эзнийг, үгүй бол None буцаана."""
    if not token:
        return None
    connection = McpConnection.objects.select_related("user").filter(
        access_hash=_hash(token), access_expires_at__gt=timezone.now(),
    ).first()
    return connection.user if connection and _is_live(connection) else None


def protected_resource(request, *args):
    return JsonResponse({
        "resource": resource_url(request),
        "authorization_servers": [_url(request, "mcp/oauth")],
        "bearer_methods_supported": ["header"],
    })


def server_metadata(request, *args):
    return JsonResponse({
        "issuer": _url(request, "mcp/oauth"),
        "authorization_endpoint": _url(request, "mcp/oauth/authorize/"),
        "token_endpoint": _url(request, "mcp/oauth/token/"),
        "registration_endpoint": _url(request, "mcp/oauth/register/"),
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
    })


def _oauth_error(code: str, description: str) -> JsonResponse:
    return JsonResponse({"error": code, "error_description": description}, status=400)


@method_decorator(csrf_exempt, name="dispatch")
class RegisterView(View):
    """Dynamic client registration: юу ч хадгалахгүй, зөвшөөрөгдсөн буцах хаягтай бол нийтийн client-ийг өгнө."""

    def post(self, request):
        try:
            uris = json.loads(request.body)["redirect_uris"]
        except (ValueError, KeyError, TypeError):
            return _oauth_error("invalid_client_metadata", "redirect_uris is required")
        if not isinstance(uris, list) or not uris or not all(isinstance(u, str) and is_allowed_redirect(u) for u in uris):
            return _oauth_error("invalid_redirect_uri", "Only Claude redirect URIs are allowed")
        return JsonResponse({
            "client_id": CLIENT_ID,
            "redirect_uris": uris,
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        }, status=201)


@method_decorator(never_cache, name="dispatch")
class AuthorizeView(View):
    """Нэвтрэх + зөвшөөрөх хуудас. Session ашиглахгүй — холбох бүрт нууц үг асууна."""

    def get(self, request):
        params = self._params(request.GET)
        return self._invalid(request, params) or self._form(request, params)

    def post(self, request):
        params = self._params(request.POST)
        invalid = self._invalid(request, params)
        if invalid:
            return invalid
        user, error = self._login(request)
        if error:
            return self._form(request, params, error=error, status=400)
        query = {"code": self._issue_code(user, params)}
        if params["state"]:
            query["state"] = params["state"]
        separator = "&" if urlsplit(params["redirect_uri"]).query else "?"
        # 302 биш, хуудсаар шилжүүлнэ: nginx-ийн CSP "form-action 'self'" нь маягтын дараах гадагш redirect-ийг хаадаг.
        return render(request, "mcp/redirect.html", {"url": f"{params['redirect_uri']}{separator}{urlencode(query)}"})

    @staticmethod
    def _params(data) -> dict:
        return {name: data.get(name, "") for name in AUTHORIZE_PARAMS}

    @staticmethod
    def _invalid(request, params):
        if (
            is_allowed_redirect(params["redirect_uri"]) and params["client_id"] == CLIENT_ID
            and params["response_type"] == "code" and params["code_challenge_method"] == "S256"
            and CHALLENGE_RE.fullmatch(params["code_challenge"])
        ):
            return None
        return render(request, "mcp/authorize.html", {"invalid": True}, status=400)

    @staticmethod
    def _form(request, params, error="", status=200):
        return render(request, "mcp/authorize.html", {
            "params": params, "error": error, "destination": urlsplit(params["redirect_uri"]).netloc,
            "identifier": request.POST.get("identifier", ""),
        }, status=status)

    @staticmethod
    def _login(request):
        identifier = request.POST.get("identifier", "")
        ip = client_ip(request) or ""
        if lockout.locked_until(identifier, ip):
            return None, "Олон удаа буруу оролдсон тул түр хаагдлаа. 15 минутын дараа дахин оролдоно уу."
        user = authenticate(request, username=identifier, password=request.POST.get("password", ""))
        if user is None:
            lockout.record_failure(identifier, ip)
            return None, "Имэйл/утас эсвэл нууц үг буруу байна."
        lockout.clear_failures(user=user, ip=ip)
        if not user.is_superuser:
            return None, "Зөвхөн супер админ Claude холбоно."
        return user, ""

    @staticmethod
    def _issue_code(user, params) -> str:
        now = timezone.now()
        McpConnection.objects.filter(expires_at__lt=now).delete()
        code = secrets.token_urlsafe(32)
        McpConnection.objects.create(
            user=user, redirect_uri=params["redirect_uri"], session_hash=user.get_session_auth_hash(),
            code_hash=_hash(code), code_challenge=params["code_challenge"], expires_at=now + CODE_TTL,
        )
        return code


@method_decorator([csrf_exempt, never_cache], name="dispatch")
class TokenView(View):
    def post(self, request):
        grant_type = request.POST.get("grant_type")
        if grant_type not in ("authorization_code", "refresh_token"):
            return _oauth_error("unsupported_grant_type", "Use authorization_code or refresh_token")
        with transaction.atomic():
            connection = self._by_code(request.POST) if grant_type == "authorization_code" else self._by_refresh(request.POST)
            if connection is None or not _is_live(connection):
                return _oauth_error("invalid_grant", "The code or refresh token is invalid or expired")
            return JsonResponse(self._issue_tokens(connection))

    @staticmethod
    def _find(**lookup):
        return McpConnection.objects.select_for_update(of=("self",)).select_related("user").filter(
            expires_at__gt=timezone.now(), **lookup,
        ).first()

    def _by_code(self, data):
        code = data.get("code")
        connection = self._find(code_hash=_hash(code)) if code else None
        if connection is None:
            return None
        digest = hashlib.sha256(data.get("code_verifier", "").encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        matches = hmac.compare_digest(challenge, connection.code_challenge)
        return connection if matches and data.get("redirect_uri") == connection.redirect_uri else None

    def _by_refresh(self, data):
        token = data.get("refresh_token")
        return self._find(refresh_hash=_hash(token)) if token else None

    @staticmethod
    def _issue_tokens(connection) -> dict:
        """Шинэ хос token. Код болон өмнөх token-ууд хүчингүй болно."""
        now = timezone.now()
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        connection.code_hash = ""
        connection.access_hash, connection.access_expires_at = _hash(access), now + ACCESS_TTL
        connection.refresh_hash, connection.expires_at = _hash(refresh), now + REFRESH_TTL
        connection.save()
        return {
            "access_token": access, "token_type": "Bearer", "expires_in": int(ACCESS_TTL.total_seconds()),
            "refresh_token": refresh,
        }
