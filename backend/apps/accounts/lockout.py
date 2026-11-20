"""Нууц үг таах оролдлогыг бүртгэл + IP-ийн хослолоор хязгаарлана.

* Нэг IP-аас нэг бүртгэл рүү 15 минутад 10 удаа буруу оруулбал тэр IP-аас тэр бүртгэлээр нэвтрэх 15 минут хаагдана.
  Өөр IP-аас (жинхэнэ эзэн) нэвтэрч чадна — хэн нэгэн бусдын бүртгэлийг санаатайгаар түгжиж чадахгүй.
* Олон IP-аас тархсан brute force-оос хамгаалж, бүх IP-аас нийлээд 15 минутад 100 удаа буруу бол бүртгэлийг бүхэлд нь
  түр хаана.
* Бүртгэлгүй нэрэнд ч адил тоолно — хариунаас бүртгэл байгаа эсэх мэдэгдэхгүй.
* Тоолуур DB-д (gunicorn-ийн бүх worker хуваалцана). Амжилттай нэвтрэхэд тухайн IP-ийн, нууц үг сэргээхэд бүх тоолуур арилна.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import LoginFailure
from .validators import normalize_phone

MAX_FAILURES = 10  # нэг IP-аас нэг бүртгэл рүү
MAX_ACCOUNT_FAILURES = 100  # бүх IP-аас нийлээд нэг бүртгэл рүү
WINDOW = timedelta(minutes=15)


def _key(identifier: str = "", user=None) -> str:
    if user is None:
        identifier = (identifier or "").strip()
        if not identifier:
            return ""
        User = get_user_model()
        lookup = {"email__iexact": identifier} if "@" in identifier else {"phone": normalize_phone(identifier)}
        user = User.objects.filter(**lookup).only("pk").first()
        if user is None:
            # Бүртгэлгүй нэр — хэвийн болгосон утгаар нь тоолно.
            return f"id:{identifier.lower() if '@' in identifier else normalize_phone(identifier)}"
    # Имэйл, утас хоёуланг нь ээлжлэн оролдсон ч нэг тоолуурт орно.
    return f"user:{user.pk}"


def _locked_since(qs, limit):
    times = list(qs.order_by("-created_at").values_list("created_at", flat=True)[:limit])
    # Сүүлийн `limit` оролдлогын хамгийн эртнийх нь цонхноос гармагц дахин оролдож болно.
    return times[-1] + WINDOW if len(times) >= limit else None


def locked_until(identifier: str, ip: str | None = None):
    """Энэ IP-аас (эсвэл бүх IP-аас) түгжигдсэн бол түгжээ тайлагдах цагийг, үгүй бол None буцаана."""
    key = _key(identifier)
    if not key:
        return None
    recent = LoginFailure.objects.filter(key=key, created_at__gte=timezone.now() - WINDOW)
    until = [
        t for t in (
            _locked_since(recent.filter(ip=ip or ""), MAX_FAILURES),
            _locked_since(recent, MAX_ACCOUNT_FAILURES),
        ) if t
    ]
    return max(until) if until else None


def record_failure(identifier: str, ip: str | None = None) -> None:
    key = _key(identifier)
    if not key:
        return
    now = timezone.now()
    LoginFailure.objects.filter(created_at__lt=now - timedelta(days=1)).delete()
    LoginFailure.objects.create(key=key, ip=ip or "", created_at=now)


def clear_failures(identifier: str = "", user=None, ip: str | None = None) -> None:
    """`ip` өгвөл зөвхөн тэр IP-ийн тоолуурыг, үгүй бол бүгдийг арилгана."""
    key = _key(identifier, user)
    if not key:
        return
    qs = LoginFailure.objects.filter(key=key)
    if ip is not None:
        qs = qs.filter(ip=ip)
    qs.delete()
