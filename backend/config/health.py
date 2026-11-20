"""Uptime monitor (UptimeRobot, Better Stack г.м.)-д зориулсан төлөв шалгах endpoint.

GET /xmas2026/api/health/ → 200 бүх зүйл хэвийн, 503 аль нэг нь асуудалтай.
Нууц мэдээлэл буцаахгүй — зөвхөн шалгалт тус бүрийн true/false.
"""

import time
from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

HEARTBEAT_KEY = "worker:heartbeat"
# Worker 30 секунд тутам тэмдэглэнэ. Үүнээс удаан чимээгүй бол зогссон гэж үзнэ.
WORKER_STALE_SECONDS = 120
# OTP хэдэн секундэд явдаг. Нэг минутаас удаан дараалалд хүлээгдвэл ямар нэг зүйл буруу.
OTP_BACKLOG = timedelta(minutes=1)
# Төлбөр баталгаажсанаас хойш 15 минутад тасалбарын имэйл очих ёстой.
TICKET_EMAIL_BACKLOG = timedelta(minutes=15)


def beat() -> None:
    cache.set(HEARTBEAT_KEY, time.time(), timeout=None)


def _database() -> bool:
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        return True
    except Exception:
        return False


def checks() -> dict[str, bool]:
    from apps.accounts.models import OutgoingMessage
    from apps.tickets.emails import failed_ticket_emails
    from apps.tickets.models import Ticket

    if not _database():
        return {"database": False, "worker": False, "otp_queue": False, "ticket_emails": False}
    now = timezone.now()
    last = cache.get(HEARTBEAT_KEY)
    return {
        "database": True,
        "worker": last is not None and time.time() - last < WORKER_STALE_SECONDS,
        "otp_queue": not OutgoingMessage.objects.filter(created_at__lt=now - OTP_BACKLOG).exists(),
        "ticket_emails": not (
            failed_ticket_emails().exists()
            or Ticket.objects.filter(
                email_sent_at__isnull=True, status=Ticket.Status.ACTIVE,
                order__paid_at__lt=now - TICKET_EMAIL_BACKLOG,
            ).exclude(email="").exists()
        ),
    }


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = []  # monitor минут тутам шалгахад 429 авахгүй

    def get(self, request):
        result = checks()
        ok = all(result.values())
        return Response({"status": "ok" if ok else "degraded", "checks": result}, status=200 if ok else 503)
