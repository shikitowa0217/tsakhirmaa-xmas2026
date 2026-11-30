from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.events import live
from apps.events.models import Event, FaqItem
from apps.tickets.models import OrderStatus, TicketOrder


class LiveUpdateTests(TestCase):
    """Админ агуулга хадгалахад сайтын хувилбар шинэчлэгдэж, frontend cache цэвэрлэгдэнэ."""

    def setUp(self):
        cache.delete(live.VERSION_KEY)
        self.event = Event.objects.get(slug="xmas2026")

    def version(self):
        res = self.client.get("/xmas2026/api/event/version/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Cache-Control"], "no-store")
        return res.json()["v"]

    @override_settings(FRONTEND_REVALIDATE_URL="")
    def test_save_and_delete_bump_version_after_commit(self):
        v0 = self.version()
        self.assertEqual(self.version(), v0)
        with mock.patch("apps.events.live.time.time", return_value=v0 / 1000 + 5):
            with self.captureOnCommitCallbacks(execute=True):
                self.event.venue = "Шинэ газар"
                self.event.save()
        v1 = self.version()
        self.assertGreater(v1, v0)

        faq = FaqItem.objects.create(event=self.event, question="Q", answer="A")
        with mock.patch("apps.events.live.time.time", return_value=v1 / 1000 + 5):
            with self.captureOnCommitCallbacks(execute=True):
                faq.delete()
        self.assertGreater(self.version(), v1)

    @override_settings(FRONTEND_REVALIDATE_URL="http://frontend:3000/xmas2026/internal/revalidate", REVALIDATE_SECRET="s3")
    def test_frontend_revalidated_before_version_bump(self):
        calls = []
        with (
            mock.patch("apps.events.live.urllib.request.urlopen", side_effect=lambda req, timeout: calls.append(req) or mock.MagicMock()),
            mock.patch("apps.events.live._bump_version", side_effect=lambda: calls.append("bump")),
            mock.patch("apps.events.live.connections.close_all"),
            mock.patch("apps.events.live.threading.Thread") as thread,
        ):
            thread.side_effect = lambda target, daemon: mock.Mock(start=target)
            with self.captureOnCommitCallbacks(execute=True):
                self.event.save()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0].get_header("X-revalidate-secret"), "s3")
        self.assertEqual(calls[0].get_method(), "POST")
        self.assertEqual(calls[1], "bump")

    @override_settings(FRONTEND_REVALIDATE_URL="")
    def test_order_changes_do_not_bump(self):
        with mock.patch("apps.events.live.transaction.on_commit") as on_commit:
            TicketOrder.objects.filter(status=OrderStatus.PENDING).update(status=OrderStatus.CANCELLED)
        on_commit.assert_not_called()

    def test_version_endpoint_not_throttled(self):
        for _ in range(130):
            self.assertEqual(self.client.get("/xmas2026/api/event/version/").status_code, 200)
