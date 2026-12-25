import base64
import hashlib
import html
import json
import re
from datetime import timedelta
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from django.test import Client, TestCase
from django.urls import resolve
from django.utils import timezone

from apps.accounts import lockout
from apps.accounts.models import User
from apps.events.models import FaqItem
from apps.mcp.models import McpAction, McpConnection
from apps.mcp.tools import all_tools
from apps.tickets.models import OrderStatus, TicketType
from apps.tickets.services import create_order

MCP = "/xmas2026/api/mcp"
CALLBACK = "https://claude.ai/api/mcp/auth_callback"
PASSWORD = "Str0ng-pass!"
VERIFIER = "v" * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()


class McpTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.owner = User.objects.create_superuser("owner@gmail.com", "99990001", PASSWORD)

    def authorize(self, identifier="owner@gmail.com", password=PASSWORD, **overrides):
        params = {
            "response_type": "code", "client_id": "claude", "redirect_uri": CALLBACK, "state": "s&1",
            "code_challenge": CHALLENGE, "code_challenge_method": "S256", **overrides,
        }
        return self.client.post(f"{MCP}/oauth/authorize/", {**params, "identifier": identifier, "password": password})

    def code(self):
        response = self.authorize()
        self.assertEqual(response.status_code, 200, response.content)
        url = html.unescape(re.search(r'content="0;url=([^"]+)"', response.content.decode())[1])
        self.assertTrue(url.startswith(f"{CALLBACK}?"))
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["state"], ["s&1"])
        return query["code"][0]

    def exchange(self, code, **overrides):
        return self.client.post(f"{MCP}/oauth/token/", {
            "grant_type": "authorization_code", "code": code, "redirect_uri": CALLBACK, "client_id": "claude",
            "code_verifier": VERIFIER, **overrides,
        })

    def refresh(self, token):
        return self.client.post(f"{MCP}/oauth/token/", {"grant_type": "refresh_token", "refresh_token": token})

    def connect(self):
        self.tokens = self.exchange(self.code()).json()
        return self.tokens["access_token"]

    def rpc(self, method, params=None, token=None, **extra):
        message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}, **extra}
        return self.client.post(MCP, json.dumps(message), content_type="application/json",
                                headers={"Authorization": f"Bearer {token or self.token}"})

    def tool(self, name, **arguments):
        """(isError, өгөгдөл эсвэл текст)"""
        result = self.rpc("tools/call", {"name": name, "arguments": arguments}).json()["result"]
        text = result["content"][0]["text"]
        try:
            return result["isError"], json.loads(text)
        except ValueError:
            return result["isError"], text


class OAuthTests(McpTestCase):
    def test_discovery_from_unauthorized_response(self):
        response = self.client.post(MCP, "{}", content_type="application/json")
        self.assertEqual(response.status_code, 401)
        url = re.search(r'resource_metadata="([^"]+)"', response["WWW-Authenticate"])[1]
        resource = self.client.get(urlsplit(url).path).json()
        self.assertEqual(resource["resource"], f"http://testserver{MCP}")

        issuer = urlsplit(resource["authorization_servers"][0]).path
        standard = self.client.get(f"/.well-known/oauth-authorization-server{issuer}").json()
        fallback = self.client.get(f"{issuer}/.well-known/openid-configuration").json()
        self.assertEqual(standard, fallback)
        self.assertEqual(standard["issuer"], resource["authorization_servers"][0])
        self.assertEqual(self.client.get(f"/.well-known/oauth-protected-resource{MCP}").json(), resource)

    def test_registration_accepts_only_claude_and_loopback(self):
        def register(uri):
            return self.client.post(f"{MCP}/oauth/register/", json.dumps({"redirect_uris": [uri]}),
                                    content_type="application/json").status_code

        self.assertEqual(register(CALLBACK), 201)
        self.assertEqual(register("http://localhost:53211/callback"), 201)
        for uri in ("https://evil.example/cb", "https://claude.ai.evil.example/api/mcp/auth_callback",
                    "http://localhost:80@evil.example/", "http://localhost.evil.example:80/", "javascript:alert(1)", 5):
            self.assertEqual(register(uri), 400, uri)

    def test_authorize_rejects_bad_requests(self):
        for bad in ({"redirect_uri": "https://evil.example/"}, {"code_challenge_method": "plain"},
                    {"code_challenge": ""}, {"response_type": "token"}, {"client_id": "x"}):
            self.assertEqual(self.authorize(**bad).status_code, 400, bad)
        self.assertFalse(McpConnection.objects.exists())

    def test_only_superuser_with_password(self):
        User.objects.create_user("staff@gmail.com", "99990002", PASSWORD, is_staff=True)
        self.assertEqual(self.authorize("staff@gmail.com").status_code, 400)
        self.assertEqual(self.authorize(password="wrong").status_code, 400)
        self.assertFalse(McpConnection.objects.exists())

    def test_password_guessing_is_locked_out(self):
        for _ in range(lockout.MAX_FAILURES):
            self.authorize(password="wrong")
        self.assertEqual(self.authorize().status_code, 400)

    def test_authorize_requires_csrf_token(self):
        self.client = Client(enforce_csrf_checks=True)
        self.assertEqual(self.authorize().status_code, 403)

    def test_code_is_single_use_and_bound_to_pkce(self):
        code = self.code()
        self.assertEqual(self.exchange(code, code_verifier="x" * 64).status_code, 400)
        self.assertEqual(self.exchange(code, redirect_uri="http://localhost:1/").status_code, 400)
        self.assertEqual(self.exchange(code).status_code, 200)
        self.assertEqual(self.exchange(code).status_code, 400)
        self.assertEqual(self.exchange("").status_code, 400)

    def test_expired_code(self):
        code = self.code()
        McpConnection.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.exchange(code).status_code, 400)

    def test_refresh_rotates_tokens(self):
        old_access = self.connect()
        old_refresh = self.tokens["refresh_token"]
        new = self.refresh(old_refresh).json()
        self.assertEqual(self.rpc("ping", token=new["access_token"]).status_code, 200)
        self.assertEqual(self.rpc("ping", token=old_access).status_code, 401)
        self.assertEqual(self.refresh(old_refresh).status_code, 400)

    def test_access_ends_on_expiry_password_change_demotion_or_disconnect(self):
        def expire():
            McpConnection.objects.update(access_expires_at=timezone.now())

        def change_password():
            self.owner.set_password("An0ther-pass!")
            self.owner.save()

        def demote():
            User.objects.filter(pk=self.owner.pk).update(is_superuser=False)

        def disconnect():
            McpConnection.objects.all().delete()

        for end in (expire, disconnect, demote, change_password):
            User.objects.filter(pk=self.owner.pk).update(is_superuser=True)
            token = self.connect()
            self.assertEqual(self.rpc("ping", token=token).status_code, 200)
            end()
            self.assertEqual(self.rpc("ping", token=token).status_code, 401, end.__name__)
            if end is not expire:
                self.assertEqual(self.refresh(self.tokens["refresh_token"]).status_code, 400, end.__name__)

    def test_tokens_are_not_stored_in_plain_text(self):
        token = self.connect()
        row = str(McpConnection.objects.values().get())
        self.assertNotIn(token, row)
        self.assertNotIn(self.tokens["refresh_token"], row)


class ToolTests(McpTestCase):
    def setUp(self):
        super().setUp()
        self.token = self.connect()

    def _order(self):
        ticket_type = TicketType.objects.create(
            event=FaqItem.objects.first().event, name="Энгийн", price=30000, sales_limit=100,
            sales_end=timezone.now() + timedelta(days=10))
        buyer = User.objects.create_user("buyer@gmail.com", "99112233", PASSWORD)
        return create_order(ticket_type_id=ticket_type.id, quantity=2, user=buyer)

    def test_protocol(self):
        result = self.rpc("initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertEqual(self.rpc("nope").json()["error"]["code"], -32601)
        self.assertEqual(self.rpc("tools/call", {"name": "nope"}).json()["error"]["code"], -32602)
        auth = {"Authorization": f"Bearer {self.token}"}
        note = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self.assertEqual(self.client.post(MCP, note, content_type="application/json", headers=auth).status_code, 202)
        self.assertEqual(self.client.post(MCP, "[", content_type="application/json", headers=auth).status_code, 400)
        self.assertEqual(self.client.get(MCP, headers=auth).status_code, 405)

    def test_every_tool_points_to_an_existing_endpoint(self):
        for tool in all_tools().values():
            view = resolve("/xmas2026/api/" + tool.path.format(id=1)).func
            actions = getattr(view, "actions", None)
            supported = actions if actions is not None else [m for m in ("get", "post", "patch") if hasattr(view.cls, m)]
            self.assertIn(tool.method.lower(), supported, tool.name)

    def test_every_list_tool_works(self):
        for tool in all_tools().values():
            if tool.read_only and not tool.definition()["inputSchema"]["required"]:
                is_error, data = self.tool(tool.name)
                self.assertFalse(is_error, (tool.name, data))
        self.assertFalse(McpAction.objects.exists())

    def test_read_and_cancel_order(self):
        order = self._order()
        _, data = self.tool("list_orders", q=order.payment_code)
        self.assertEqual([o["id"] for o in data["results"]], [order.id])
        is_error, data = self.tool("cancel_order", id=order.id)
        self.assertEqual((is_error, data["status"]), (False, "cancelled"))
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.CANCELLED)
        action = McpAction.objects.get()
        self.assertEqual((action.user, action.tool, action.arguments, action.status_code),
                         (self.owner, "cancel_order", {"id": order.id}, 200))

    def test_create_update_delete(self):
        _, faq = self.tool("create_faq", question="Хэзээ?", answer="Удахгүй")
        self.tool("update_faq", id=faq["id"], answer="Маргааш")
        self.assertEqual(FaqItem.objects.get(pk=faq["id"]).answer, "Маргааш")
        self.assertEqual(self.tool("delete_faq", id=faq["id"]), (False, {"ok": True}))
        self.assertFalse(FaqItem.objects.filter(pk=faq["id"]).exists())

    def test_admin_validation_applies(self):
        is_error, data = self.tool("create_promo_code", code="A!", discount_type="percent", discount_value=10)
        self.assertTrue(is_error)
        self.assertIn("code", data)
        self.assertTrue(self.tool("get_order", id=999999)[0])

    def test_arguments_are_checked_before_calling(self):
        for name, arguments in (
            ("cancel_order", {}), ("cancel_order", {"id": "1/reactivate"}), ("cancel_order", {"id": True}),
            ("get_order", {"id": 1, "extra": 1}), ("list_orders", {"status": "x"}), ("list_orders", {"page_size": 9999}),
        ):
            self.assertTrue(self.tool(name, **arguments)[0], (name, arguments))
        self.assertFalse(McpAction.objects.exists())

    def test_crash_is_reported_and_logged(self):
        with mock.patch("apps.staff.views.cancel_order", side_effect=RuntimeError("secret detail")):
            order = self._order()
            with self.assertLogs("apps.mcp.views", "ERROR"):
                is_error, text = self.tool("cancel_order", id=order.id)
        self.assertTrue(is_error)
        self.assertNotIn("secret detail", str(text))
        self.assertIsNone(McpAction.objects.get().status_code)
