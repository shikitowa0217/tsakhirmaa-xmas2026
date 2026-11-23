"""OTP код, мэдэгдлийн илгээх дараалал (DB queue).

* Хүсэлт ирэхэд `enqueue` нь мессежийг кодтой нь хамт нэг transaction-д DB-д бичнэ — хариу удахгүй,
  бүртгэл байгаа эсэх хугацаагаар мэдэгдэхгүй, gunicorn worker дахин асахад мессеж алдагдахгүй.
* Worker (`manage.py run_worker`) хэдэн секунд тутам `process`-ийг дуудаж илгээгээд мөрийг устгана.
* Код DB-д ил хадгалагдахгүй: payload-ийг SECRET_KEY-ээс гаргасан түлхүүрээр шифрлэнэ (Fernet).
* Алдаа гарвал хойшлуулж дахин оролдоно (MAX_ATTEMPTS хүртэл). Хугацаа нь дууссан кодыг илгээхгүй.
* Код, SMS-ийн URL-ийг log-д хэзээ ч бичихгүй.
"""

import base64
import hashlib
import logging
from datetime import timedelta

from cryptography.fernet import Fernet
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import OutgoingMessage

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(seconds=15)
# Нууц үг солигдсон мэдэгдэлд код байхгүй тул удаан хүлээж болно.
NOTICE_TTL = timedelta(days=1)


def _fernet() -> Fernet:
    digest = hashlib.sha256(f"{settings.SECRET_KEY}:accounts-outbox".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def enqueue(channel: str, destination: str, purpose: str, code: str = "", ttl: timedelta | None = None) -> None:
    """Дуудагчийн transaction-д мессеж нэмнэ. Commit хийгдсэний дараа worker илгээнэ."""
    from .otp import ttl as otp_ttl

    now = timezone.now()
    OutgoingMessage.objects.create(
        channel=channel,
        destination=destination,
        purpose=purpose,
        payload=_fernet().encrypt(code.encode()).decode() if code else "",
        created_at=now,
        expires_at=now + (ttl or otp_ttl()),
        next_try_at=now,
    )


def _deliver(msg: OutgoingMessage) -> None:
    from . import otp

    if msg.purpose == "changed":
        otp.send_changed_notice(msg.destination)
        return
    code = _fernet().decrypt(msg.payload.encode()).decode()
    if msg.purpose == "materials":
        from apps.contest import notify  # тэмцээний ая, зохиол буцаасан мэдэгдэл

        notify.deliver(msg.channel, msg.destination, code)
        return
    if msg.channel == "email":
        otp.send_code_email(msg.destination, code, msg.purpose)
    else:
        otp.send_sms(msg.destination, otp.sms_text(code))


def process(limit: int = 20) -> int:
    """Илгээх цаг нь болсон мессежүүдийг илгээнэ. Илгээсэн тоог буцаана."""
    now = timezone.now()
    OutgoingMessage.objects.filter(expires_at__lte=now).delete()
    sent = 0
    for _ in range(limit):
        with transaction.atomic():
            # skip_locked: олон worker зэрэг ажилласан ч нэг мессежийг хоёр удаа илгээхгүй.
            msg = (
                OutgoingMessage.objects.select_for_update(skip_locked=True)
                .filter(next_try_at__lte=now, expires_at__gt=now)
                .order_by("created_at")
                .first()
            )
            if msg is None:
                break
            try:
                _deliver(msg)
            except Exception as e:  # Код, URL-ийг log-д оруулахгүй — зөвхөн алдааны төрөл.
                msg.attempts += 1
                if msg.attempts >= MAX_ATTEMPTS:
                    log.error(
                        "OTP илгээж чадсангүй (%s оролдлого): channel=%s purpose=%s error=%s",
                        msg.attempts, msg.channel, msg.purpose, type(e).__name__,
                    )
                    msg.delete()
                else:
                    log.warning(
                        "OTP илгээх алдаа, дахин оролдоно: channel=%s purpose=%s error=%s",
                        msg.channel, msg.purpose, type(e).__name__,
                    )
                    msg.next_try_at = now + RETRY_DELAY * msg.attempts
                    msg.save(update_fields=["attempts", "next_try_at"])
                continue
            msg.delete()
            sent += 1
    return sent
