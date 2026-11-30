"""Бүртгэл: имэйлийг OTP-оор баталгаажуулсны дараа л хэрэглэгч үүснэ.

Утасны дугаарыг баталгаажуулахгүй — зөвхөн давхцаагүй эсэхийг шалгана (serializer болон verify-д).

1. start  — мэдээллийг шалгаад PendingRegistration үүсгэж, имэйл рүү код илгээнэ.
2. resend — имэйл рүү шинэ код (хүлээн авагч тус бүрийн хязгаартай).
3. verify — код зөв бол хэрэглэгч үүсгэнэ. Нийт 5 удаа буруу оруулбал дахин эхлүүлнэ.
"""

import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import Throttled, ValidationError

from . import otp, outbox
from .models import PendingRegistration

# Нийт хугацаа (код дахин авах боломжтой). Код тус бүр OTP_TTL_MINUTES хүчинтэй.
PENDING_LIFETIME = timedelta(minutes=30)
EXPIRED = "Баталгаажуулах хугацаа дууссан эсвэл олон удаа буруу оруулсан. Дахин бүртгүүлнэ үү."


class RegistrationExpired(ValidationError):
    default_code = "expired"


def _throttled() -> Throttled:
    return Throttled(detail="Энэ имэйл рүү хэт олон код илгээсэн байна. Түр хүлээгээд дахин оролдоно уу.")


def _send(pending, now, ip):
    code, salt, code_hash = otp.new_code()
    pending.email_salt, pending.email_hash = salt, code_hash
    pending.email_expires_at = now + otp.ttl()
    otp.record_delivery("email", pending.email, "register", now, ip)
    outbox.enqueue("email", pending.email, "register", code)


@transaction.atomic
def start(*, email, phone, full_name, password, ip=None) -> PendingRegistration:
    """Мэдээлэл (давхцал, нууц үгийн шаардлага) serializer-ээр шалгагдсан байна."""
    now = timezone.now()
    PendingRegistration.objects.filter(expires_at__lt=now - timedelta(days=1)).delete()
    if not otp.destination_allowed(email, now):
        raise _throttled()
    # Нэг имэйлд нэг л баталгаажаагүй бүртгэл. Утас баталгаажаагүй тул түүгээр бусдын бүртгэлийг устгахгүй —
    # ижил дугаартай хоёр бүртгэлээс эхэлж баталгаажсан нь үлдэнэ.
    PendingRegistration.objects.filter(email__iexact=email).delete()
    pending = PendingRegistration(
        token=secrets.token_urlsafe(32), email=email, phone=phone, full_name=full_name,
        password=make_password(password), created_at=now, expires_at=now + PENDING_LIFETIME, request_ip=ip,
    )
    _send(pending, now, ip)
    pending.save()
    return pending


def _active(token, now, lock=False) -> PendingRegistration:
    qs = PendingRegistration.objects.select_for_update() if lock else PendingRegistration.objects
    pending = qs.filter(token=token or "", expires_at__gt=now, attempts__lt=otp.MAX_ATTEMPTS).first()
    if pending is None:
        raise RegistrationExpired({"detail": EXPIRED})
    return pending


@transaction.atomic
def resend(token, ip=None) -> PendingRegistration:
    now = timezone.now()
    pending = _active(token, now, lock=True)
    if not otp.destination_allowed(pending.email, now):
        raise _throttled()
    _send(pending, now, ip)
    pending.save()
    return pending


def verify(token, email_code):
    """Код зөв бол хэрэглэгч үүсгэж буцаана. Буруу бол алдаа шиднэ."""
    now = timezone.now()
    with transaction.atomic():
        pending = _active(token, now, lock=True)
        # Харьцуулахаас өмнө тоолно — зэрэгцээ хүсэлтээр хязгаарыг тойрох боломжгүй.
        PendingRegistration.objects.filter(pk=pending.pk).update(attempts=F("attempts") + 1)
        email_ok = pending.email_expires_at > now and otp.code_matches(pending.email_salt, pending.email_hash, email_code)
        if not email_ok:
            left = otp.MAX_ATTEMPTS - pending.attempts - 1
            failure = ValidationError({
                "email_code": "Имэйлийн код буруу эсвэл хугацаа нь дууссан.",
                "attempts_left": max(left, 0),
            })
        else:
            failure = None
    if failure:
        raise failure

    User = get_user_model()
    with transaction.atomic():
        pending = _active(token, timezone.now(), lock=True)
        if User.objects.filter(email__iexact=pending.email).exists():
            raise ValidationError({"detail": "Энэ имэйлээр бүртгэл үүссэн байна. Нэвтэрнэ үү."})
        if User.objects.filter(phone=pending.phone).exists():
            raise ValidationError({"detail": "Энэ дугаараар бүртгэл үүссэн байна. Нэвтэрнэ үү."})
        try:
            user = User(email=pending.email, phone=pending.phone, full_name=pending.full_name, password=pending.password)
            user.save()
        except IntegrityError:
            raise ValidationError({"detail": "Энэ имэйл эсвэл дугаараар бүртгэл үүссэн байна. Нэвтэрнэ үү."})
        PendingRegistration.objects.filter(email__iexact=pending.email).delete()
    return user
