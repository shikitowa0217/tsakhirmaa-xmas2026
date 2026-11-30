"""Арын worker (OTP дараалал, тасалбарын имэйл), health endpoint, үүдний ажилтны эрх, QR зургийн cache."""

import re
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import outbox
from apps.accounts.models import OutgoingMessage, User
from apps.tickets.emails import EMAIL_MAX_ATTEMPTS, send_pending_ticket_emails
from apps.tickets.models import Ticket
from apps.tickets.services import mark_order_paid
from config import health

from .test_flows import API, BaseCase

EMAIL = "django.core.mail.backends.locmem.EmailBackend"


@override_settings(EMAIL_BACKEND=EMAIL, SMS_API_URL="")
class OtpOutboxTests(BaseCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.buyer()

    def request_reset(self, identifier="guest@gmail.com"):
        r = self.client.post(f"{API}/auth/password-reset/request/", {"identifier": identifier}, format="json")
        self.assertEqual(r.status_code, 200, r.content)

    def test_request_only_enqueues_and_code_is_encrypted(self):
        self.request_reset()
        self.assertEqual(len(mail.outbox), 0)  # хүсэлт SMTP хүлээхгүй
        msg = OutgoingMessage.objects.get()
        self.assertEqual((msg.channel, msg.destination, msg.purpose), ("email", "guest@gmail.com", "reset"))

        self.assertEqual(outbox.process(), 1)
        code = re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)
        self.assertNotIn(code, msg.payload)
        self.assertFalse(OutgoingMessage.objects.exists())  # илгээсний дараа устна

    def test_failure_retries_then_gives_up(self):
        self.request_reset()
        with patch("apps.accounts.otp.send_code_email", side_effect=OSError("smtp down")), \
                self.assertLogs("apps.accounts.outbox", "WARNING") as logs:
            self.assertEqual(outbox.process(), 0)
            msg = OutgoingMessage.objects.get()
            self.assertEqual(msg.attempts, 1)
            self.assertGreater(msg.next_try_at, timezone.now())
            # Хойшлуулсан мессеж дараагийн алхамд хүлээгдэнэ
            self.assertEqual(outbox.process(), 0)
            self.assertEqual(OutgoingMessage.objects.get().attempts, 1)
            for _ in range(outbox.MAX_ATTEMPTS - 1):
                OutgoingMessage.objects.update(next_try_at=timezone.now())
                outbox.process()
        self.assertFalse(OutgoingMessage.objects.exists())
        self.assertTrue(any("ERROR" in line and "OSError" in line for line in logs.output))
        # Код, имэйл хаяг log-д орохгүй
        self.assertFalse(any("guest@gmail.com" in line for line in logs.output))

    def test_expired_message_is_dropped(self):
        self.request_reset()
        OutgoingMessage.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(outbox.process(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(OutgoingMessage.objects.exists())


@override_settings(EMAIL_BACKEND=EMAIL)
class TicketEmailWorkerTests(BaseCase):
    def paid_ticket(self):
        order = self.guest_order(1)
        from apps.tickets.models import TicketOrder

        mark_order_paid(TicketOrder.objects.get(payment_code=order["payment_code"]))
        return Ticket.objects.get()

    def test_retries_with_backoff_and_stops_after_max_attempts(self):
        ticket = self.paid_ticket()
        with patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("smtp down")), \
                self.assertLogs("apps.tickets.emails", "WARNING"):
            self.assertEqual(send_pending_ticket_emails(), 0)
            ticket.refresh_from_db()
            self.assertEqual(ticket.email_attempts, 1)
            self.assertGreater(ticket.email_next_try_at, timezone.now())
            self.assertEqual(send_pending_ticket_emails(), 0)  # хойшлуулсан
            Ticket.objects.update(email_attempts=EMAIL_MAX_ATTEMPTS - 1, email_next_try_at=None)
            send_pending_ticket_emails()
        ticket.refresh_from_db()
        self.assertEqual(ticket.email_attempts, EMAIL_MAX_ATTEMPTS)
        self.assertFalse(health.checks()["ticket_emails"])
        # Цааш автоматаар оролдохгүй
        self.assertEqual(send_pending_ticket_emails(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_sent_once_only(self):
        self.paid_ticket()
        self.assertEqual(send_pending_ticket_emails(), 1)
        self.assertEqual(send_pending_ticket_emails(), 0)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(SMS_API_URL="")
    def test_run_worker_once_processes_everything(self):
        cache.clear()
        self.paid_ticket()
        self.client.post(f"{API}/auth/password-reset/request/", {"identifier": "guest@gmail.com"}, format="json")
        call_command("run_worker", once=True, stdout=StringIO())
        subjects = [m.subject for m in mail.outbox]
        self.assertEqual(len(subjects), 2)
        self.assertTrue(any(s.startswith("Нууц үг сэргээх код") for s in subjects))
        self.assertTrue(any("таны тасалбар" in s for s in subjects))
        self.assertFalse(OutgoingMessage.objects.exists())
        self.assertIsNotNone(Ticket.objects.get().email_sent_at)
        self.assertTrue(health.checks()["worker"])


class HealthTests(BaseCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def test_degraded_without_worker_heartbeat(self):
        with self.settings(HEALTH_TOKEN="s3cret"):
            r = self.client.get(f"{API}/health/", HTTP_X_HEALTH_TOKEN="s3cret")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["checks"], {"database": True, "worker": False, "otp_queue": True, "ticket_emails": True})

    def test_public_response_hides_checks(self):
        with self.settings(HEALTH_TOKEN="s3cret"):
            anon = self.client.get(f"{API}/health/")
            wrong = self.client.get(f"{API}/health/?token=nope")
        self.assertEqual(anon.status_code, 503)
        self.assertEqual(anon.json(), {"status": "degraded"})
        self.assertNotIn("checks", wrong.json())

    def test_ok_with_heartbeat(self):
        health.beat()
        r = self.client.get(f"{API}/health/")
        self.assertEqual((r.status_code, r.json()["status"]), (200, "ok"))

    def test_stuck_otp_queue_is_reported(self):
        health.beat()
        old = timezone.now() - timedelta(minutes=5)
        OutgoingMessage.objects.create(channel="sms", destination="99112233", purpose="reset",
                                       created_at=old, expires_at=timezone.now() + timedelta(minutes=5))
        with self.settings(HEALTH_TOKEN="s3cret"):
            r = self.client.get(f"{API}/health/?token=s3cret")
        self.assertEqual(r.status_code, 503)
        self.assertFalse(r.json()["checks"]["otp_queue"])


class GateStaffTests(BaseCase):
    def test_gate_staff_can_scan_but_not_use_admin_api(self):
        order = self.guest_order(2)
        from apps.tickets.models import TicketOrder

        ticket = mark_order_paid(TicketOrder.objects.get(payment_code=order["payment_code"]))
        gate = User.objects.create_user("gate@gmail.com", "99001100", "Str0ng-pass!", is_gate_staff=True)
        client = APIClient()
        client.force_authenticate(gate)
        r = client.post(f"{API}/tickets/scan/", {"qr": ticket.qr_token}, format="json")
        self.assertEqual((r.status_code, r.json()["quantity"]), (200, 2))
        self.assertEqual(client.get(f"{API}/admin/dashboard/").status_code, 403)
        self.assertEqual(client.get(f"{API}/admin/orders/").status_code, 403)
        self.assertTrue(client.get(f"{API}/auth/me/").json()["is_gate_staff"])

    def test_regular_user_cannot_scan(self):
        client = APIClient()
        client.force_authenticate(self.buyer())
        self.assertEqual(client.post(f"{API}/tickets/scan/", {"qr": "XMT1.x"}, format="json").status_code, 403)


class QrImageCacheTests(BaseCase):
    def test_png_is_generated_once_then_served_from_cache(self):
        cache.clear()
        order = self.guest_order(1)
        from apps.tickets.models import TicketOrder

        ticket = mark_order_paid(TicketOrder.objects.get(payment_code=order["payment_code"]))
        url = f"{API}/tickets/qr/{ticket.qr_token}/"
        with patch("apps.tickets.views.qr_png", return_value=b"\x89PNG-fake") as gen:
            first = self.client.get(url)
            second = self.client.get(url)
        self.assertEqual((first.status_code, second.status_code), (200, 200))
        self.assertEqual(second.content, b"\x89PNG-fake")
        self.assertEqual(gen.call_count, 1)
        self.assertEqual(self.client.get(f"{API}/tickets/qr/XMT1.fake/").status_code, 404)
