"""OTP: үүсгэх, илгээх (имэйл / SMS), шалгах. Нууц үг сэргээх урсгал энд; бүртгэлийнх registration.py-д.

Хамгаалалт:
* Код нь `secrets`-ээр үүсгэсэн 6 оронтой тоо. DB-д зөвхөн SECRET_KEY-тэй HMAC (давс бүхий) хадгална.
  Илгээх дараалалд (outbox.py) шифрлэгдсэн байдлаар илгээгдэх хүртэл л (хэдэн секунд) байна.
* Хүчинтэй хугацаа богино (OTP_TTL_MINUTES), нэг кодыг 5-аас олон удаа буруу оруулбал хүчингүй.
* Шинэ код гармагц өмнөх кодууд хүчингүй болно. Ашигласан код дахин ажиллахгүй.
* Нэг хэрэглэгчид 60 секундэд нэг, цагт 5, хоногт 10-аас ихгүй код илгээнэ (SMS bombing, brute force).
* Бүртгэл байгаа эсэхийг хариунаас мэдэх боломжгүй (user enumeration): хүсэлт үргэлж ижил хариутай,
  илгээлт дараалалд (outbox.py) орж worker-ээр явагдана.
* Код, SMS-ийн URL-ийг log-д хэзээ ч бичихгүй.
"""

import hmac
import json
import logging
import secrets
from datetime import timedelta
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.html import escape

from . import outbox
from .models import OtpDelivery, PasswordResetCode
from .validators import normalize_phone

log = logging.getLogger(__name__)

CODE_DIGITS = 6
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_PER_HOUR = 5
MAX_PER_DAY = 10
_HMAC_SALT = "apps.accounts.otp.password-reset"


def channel_for(identifier: str) -> str:
    return PasswordResetCode.Channel.EMAIL if "@" in identifier else PasswordResetCode.Channel.SMS


def find_user(identifier: str):
    identifier = (identifier or "").strip()
    if not identifier:
        return None
    User = get_user_model()
    lookup = {"email__iexact": identifier} if "@" in identifier else {"phone": normalize_phone(identifier)}
    user = User.objects.filter(**lookup).first()
    return user if user is not None and user.is_active else None


def _hash(salt: str, code: str) -> str:
    return salted_hmac(_HMAC_SALT, f"{salt}:{code}", algorithm="sha256").hexdigest()


def new_code() -> tuple[str, str, str]:
    """(код, давс, hash) буцаана. Кодыг өөрийг нь хэзээ ч DB-д хадгалахгүй."""
    code = "".join(secrets.choice("0123456789") for _ in range(CODE_DIGITS))
    salt = secrets.token_hex(16)
    return code, salt, _hash(salt, code)


def clean_code(code) -> str:
    return "".join(ch for ch in str(code or "") if ch.isdigit())


def code_matches(salt: str, code_hash: str, code) -> bool:
    code = clean_code(code)
    # Урт буруу байсан ч харьцуулалтыг хийнэ (хугацааны ялгаа гаргахгүй).
    return hmac.compare_digest(code_hash, _hash(salt, code)) and len(code) == CODE_DIGITS


def ttl() -> timedelta:
    return timedelta(minutes=settings.OTP_TTL_MINUTES)


def destination_allowed(destination: str, now) -> bool:
    """Нэг имэйл/утас руу 60 секундэд нэг, цагт 5, хоногт 10-аас олон код илгээхгүй (бүх зорилгоор нийлж)."""
    recent = OtpDelivery.objects.filter(destination=destination, created_at__gte=now - timedelta(days=1))
    if recent.count() >= MAX_PER_DAY:
        return False
    if recent.filter(created_at__gte=now - timedelta(hours=1)).count() >= MAX_PER_HOUR:
        return False
    return not recent.filter(created_at__gte=now - RESEND_COOLDOWN).exists()


def record_delivery(channel: str, destination: str, purpose: str, now, ip=None) -> None:
    OtpDelivery.objects.filter(created_at__lt=now - timedelta(days=2)).delete()
    OtpDelivery.objects.create(channel=channel, destination=destination, purpose=purpose, created_at=now, request_ip=ip)


def _within_limits(user, now) -> bool:
    recent = PasswordResetCode.objects.filter(user=user, created_at__gte=now - timedelta(days=1))
    if recent.count() >= MAX_PER_DAY:
        return False
    if recent.filter(created_at__gte=now - timedelta(hours=1)).count() >= MAX_PER_HOUR:
        return False
    return not recent.filter(created_at__gte=now - RESEND_COOLDOWN).exists()


def request_code(identifier: str, ip: str | None = None) -> None:
    """Бүртгэл байвал код илгээнэ. Үр дүнг санаатайгаар буцаахгүй (enumeration-аас сэргийлнэ)."""
    user = find_user(identifier)
    if user is None:
        return
    channel = channel_for(identifier)
    now = timezone.now()
    with transaction.atomic():
        # Нэг хэрэглэгчийн зэрэг ирсэн хүсэлтүүд хязгаарыг давахгүйн тулд мөрийг түгжинэ.
        get_user_model().objects.select_for_update().filter(pk=user.pk).first()
        destination = user.email if channel == PasswordResetCode.Channel.EMAIL else user.phone
        if not _within_limits(user, now) or not destination_allowed(destination, now):
            log.info("Нууц үг сэргээх код: хязгаарт хүрсэн user=%s", user.pk)
            return
        PasswordResetCode.objects.filter(user=user, used_at__isnull=True, expires_at__gt=now).update(expires_at=now)
        code, salt, code_hash = new_code()
        PasswordResetCode.objects.create(
            user=user, channel=channel, salt=salt, code_hash=code_hash,
            created_at=now, expires_at=now + ttl(), request_ip=ip,
        )
        record_delivery(channel, destination, "reset", now, ip)
        outbox.enqueue(channel, destination, "reset", code)


def sms_text(code: str) -> str:
    # Зарим SMS gateway кирилл үсгийг гажуудуулдаг тул латинаар бичнэ.
    return f"Cosplay X-Mas: Neg udaagiin nuuts ug: {code}. Kodoo hend ch bitgii ogoorei."


def send_sms(phone: str, message: str) -> None:
    template = settings.SMS_API_URL
    if not template:
        # Local хөгжүүлэлт: SMS_API_URL хоосон бол консол руу хэвлэнэ (имэйлийн console backend-тэй адил).
        print(f"[SMS → {phone}] {message}")  # noqa: T201
        return
    url = template.format(phone=quote(phone, safe=""), msg=quote(message, safe=""))
    with urlopen(Request(url, method="GET"), timeout=settings.SMS_TIMEOUT) as res:
        status = res.status
        body = res.read(2048)
    if not 200 <= status < 300:
        raise RuntimeError(f"SMS API status {status}")
    # Амжилттай үед {"status":"success"} буцаадаг.
    try:
        result = json.loads(body)
    except ValueError:
        return
    if isinstance(result, dict) and result.get("status") not in (None, "success"):
        raise RuntimeError(f"SMS API status {result.get('status')!r}")


_EMAIL_TITLES = {"reset": "Нууц үг сэргээх код", "register": "Бүртгэл баталгаажуулах код"}


def send_code_email(email: str, code: str, purpose: str = "reset") -> None:
    minutes = settings.OTP_TTL_MINUTES
    title = _EMAIL_TITLES.get(purpose, _EMAIL_TITLES["reset"])
    subject = f"{title}: {code}"
    text = (
        f"Сайн байна уу,\n\n"
        f"Таны {title.lower()}: {code}\n"
        f"Код {minutes} минутын дотор хүчинтэй.\n\n"
        f"Хэрэв та хүсэлт илгээгээгүй бол энэ имэйлийг үл тоомсорлоно уу. Кодоо хэнд ч бүү хэлээрэй.\n\n"
        f"{settings.EVENT_ORGANIZER}"
    )
    html = f"""
<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#012554">
  <h2 style="margin:0 0 12px">{escape(title)}</h2>
  <p>Доорх кодыг сайтад оруулна уу. Код {minutes} минутын дотор хүчинтэй.</p>
  <p style="font-size:32px;letter-spacing:8px;font-weight:bold;text-align:center;padding:16px;border:1px solid #b7c3d4;border-radius:12px">{escape(code)}</p>
  <p style="color:#416b96;font-size:13px">Хэрэв та хүсэлт илгээгээгүй бол энэ имэйлийг үл тоомсорлоно уу. Кодоо хэнд ч бүү хэлээрэй.<br>
  {escape(settings.EVENT_ORGANIZER)}</p>
</div>"""
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [email])
    msg.attach_alternative(html, "text/html")
    msg.send()


def send_changed_notice(email: str) -> None:
    """Нууц үг солигдсоныг имэйлээр мэдэгдэнэ (өөрөө хийгээгүй бол анзаарах боломжтой)."""
    when = timezone.localtime().strftime("%Y.%m.%d %H:%M")
    text = (
        f"Сайн байна уу,\n\n"
        f"Таны бүртгэлийн нууц үг {when}-д солигдлоо.\n"
        f"Хэрэв та өөрөө солиогүй бол яаралтай нууц үгээ дахин сэргээж, бидэнтэй холбогдоно уу.\n\n"
        f"{settings.EVENT_ORGANIZER}"
    )
    EmailMultiAlternatives("Нууц үг солигдлоо", text, settings.DEFAULT_FROM_EMAIL, [email]).send()


def verify_and_reset(identifier: str, code: str, password: str):
    """Код зөв бол нууц үгийг сольж хэрэглэгчийг буцаана. Буруу бол None.

    Оролдлогыг кодыг харьцуулахаас өмнө тоолно — зэрэгцээ хүсэлтээр хязгаарыг тойрох боломжгүй.
    """
    user = find_user(identifier)
    code = clean_code(code)
    if user is None or len(code) != CODE_DIGITS:
        return None
    now = timezone.now()
    with transaction.atomic():
        otp = (
            PasswordResetCode.objects.select_for_update()
            .filter(user=user, used_at__isnull=True, expires_at__gt=now, attempts__lt=MAX_ATTEMPTS)
            .order_by("-created_at")
            .first()
        )
        if otp is None:
            return None
        PasswordResetCode.objects.filter(pk=otp.pk).update(attempts=F("attempts") + 1)
        if not code_matches(otp.salt, otp.code_hash, code):
            return None
        PasswordResetCode.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
        user.set_password(password)
        user.save(update_fields=["password"])
        # Нууц үгээ сэргээсэн бол нэвтрэлтийн түгжээг арилгана.
        from .lockout import clear_failures

        clear_failures(user=user)
        outbox.enqueue("email", user.email, "changed", ttl=outbox.NOTICE_TTL)
    return user
