"""Бүртгэл: имэйл болон утсыг OTP-оор баталгаажуулсны дараа л хэрэглэгч үүснэ.

1. start  — мэдээллийг шалгаад PendingRegistration үүсгэж, имэйл рүү нэг, утас руу нэг код илгээнэ.
2. resend — нэг суваг руу шинэ код (хүлээн авагч тус бүрийн хязгаартай).
3. verify — хоёр код зөв бол хэрэглэгч үүсгэнэ. Нийт 5 удаа буруу оруулбал дахин эхлүүлнэ.
"""

import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import Throttled, ValidationError

from . import otp, outbox
from .models import PendingRegistration

# Нийт хугацаа (код дахин авах боломжтой). Код тус бүр OTP_TTL_MINUTES хүчинтэй.
PENDING_LIFETIME = timedelta(minutes=30)
EXPIRED = "Баталгаажуулах хугацаа дууссан эсвэл олон удаа буруу оруулсан. Дахин бүртгүүлнэ үү."


class RegistrationExpired(ValidationError):
    default_code = "expired"


def _channel_destination(pending, channel):
    return pending.email if channel == "email" else pending.phone


def _throttled(channel: str) -> Throttled:
    target = "имэйл" if channel == "email" else "утасны дугаар"
    return Throttled(detail=f"Энэ {target} руу хэт олон код илгээсэн байна. Түр хүлээгээд дахин оролдоно уу.")


def _send(pending, channel, now, ip):
    code, salt, code_hash = otp.new_code()
    setattr(pending, f"{channel}_salt", salt)
    setattr(pending, f"{channel}_hash", code_hash)
    setattr(pending, f"{channel}_expires_at", now + otp.ttl())
    destination = _channel_destination(pending, channel)
    sms_or_email = "email" if channel == "email" else "sms"
    otp.record_delivery(sms_or_email, destination, "register", now, ip)
    outbox.enqueue(sms_or_email, destination, "register", code)


@transaction.atomic
def start(*, email, phone, full_name, password, ip=None) -> PendingRegistration:
    """Мэдээлэл (давхцал, нууц үгийн шаардлага) serializer-ээр шалгагдсан байна."""
    now = timezone.now()
    PendingRegistration.objects.filter(expires_at__lt=now - timedelta(days=1)).delete()
    for channel, destination in (("email", email), ("phone", phone)):
        if not otp.destination_allowed(destination, now):
            raise _throttled(channel)
    # Нэг имэйл/утсанд нэг л баталгаажаагүй бүртгэл.
    PendingRegistration.objects.filter(Q(email__iexact=email) | Q(phone=phone)).delete()
    pending = PendingRegistration(
        token=secrets.token_urlsafe(32), email=email, phone=phone, full_name=full_name,
        password=make_password(password), created_at=now, expires_at=now + PENDING_LIFETIME, request_ip=ip,
    )
    _send(pending, "email", now, ip)
    _send(pending, "phone", now, ip)
    pending.save()
    return pending


def _active(token, now, lock=False) -> PendingRegistration:
    qs = PendingRegistration.objects.select_for_update() if lock else PendingRegistration.objects
    pending = qs.filter(token=token or "", expires_at__gt=now, attempts__lt=otp.MAX_ATTEMPTS).first()
    if pending is None:
        raise RegistrationExpired({"detail": EXPIRED})
    return pending


@transaction.atomic
def resend(token, channel, ip=None) -> PendingRegistration:
    if channel not in ("email", "phone"):
        raise ValidationError({"channel": "email эсвэл phone байна."})
    now = timezone.now()
    pending = _active(token, now, lock=True)
    if not otp.destination_allowed(_channel_destination(pending, channel), now):
        raise _throttled(channel)
    _send(pending, channel, now, ip)
    pending.save()
    return pending


def verify(token, email_code, phone_code):
    """Хоёр код зөв бол хэрэглэгч үүсгэж буцаана. Буруу бол талбар тус бүрийн алдаа шиднэ."""
    now = timezone.now()
    with transaction.atomic():
        pending = _active(token, now, lock=True)
        # Харьцуулахаас өмнө тоолно — зэрэгцээ хүсэлтээр хязгаарыг тойрох боломжгүй.
        PendingRegistration.objects.filter(pk=pending.pk).update(attempts=F("attempts") + 1)
        email_ok = pending.email_expires_at > now and otp.code_matches(pending.email_salt, pending.email_hash, email_code)
        phone_ok = pending.phone_expires_at > now and otp.code_matches(pending.phone_salt, pending.phone_hash, phone_code)
        if not (email_ok and phone_ok):
            errors = {}
            if not email_ok:
                errors["email_code"] = "Имэйлийн код буруу эсвэл хугацаа нь дууссан."
            if not phone_ok:
                errors["phone_code"] = "Утасны код буруу эсвэл хугацаа нь дууссан."
            left = otp.MAX_ATTEMPTS - pending.attempts - 1
            errors["attempts_left"] = max(left, 0)
            failure = ValidationError(errors)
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
        PendingRegistration.objects.filter(Q(email__iexact=pending.email) | Q(phone=pending.phone)).delete()
    return user
