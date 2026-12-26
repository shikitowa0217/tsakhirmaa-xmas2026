"""Нэвтэрсэн хэрэглэгчийн төлбөрийн алхам: арга сонгох, төлөх хугацаа, «Гүйлгээг шалгах»."""

from datetime import timedelta

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone

from apps.events.models import Event
from apps.payments import qpay
from apps.payments.models import QPayInvoice
from apps.tickets.models import PromoCode, TicketOrder, TicketType
from apps.tickets.services import create_order

from .test_qpay import API, QPayTestCase

FIFTEEN_MINUTES, TWELVE_HOURS = 15 * 60, 12 * 3600


class CheckoutCase(QPayTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()  # throttle тоолуур тест хооронд дамжихгүй
        self.event = Event.objects.get(slug="xmas2026")
        self.ticket_type = TicketType.objects.create(
            event=self.event, name="Энгийн", price=30000, sales_limit=5, sales_end=timezone.now() + timedelta(days=5),
        )
        self.order = create_order(ticket_type_id=self.ticket_type.id, quantity=1, user=self.user)
        self.my_order = f"{API}/tickets/my/{self.order.payment_code}"

    def start_payment(self, method):
        r = self.client.post(f"{self.my_order}/pay/", {"method": method}, format="json")
        self.order.refresh_from_db()
        return r

    def open_invoice(self) -> QPayInvoice:
        r = self.client.post(f"{API}/payments/qpay/orders/{self.order.payment_code}/")
        self.assertEqual(r.status_code, 200, r.content)
        return QPayInvoice.objects.latest("id")

    def check_payment(self):
        return self.client.post(f"{self.my_order}/check-payment/")

    def assertExpiresIn(self, seconds):
        left = (self.order.expires_at - timezone.now()).total_seconds()
        self.assertAlmostEqual(left, seconds, delta=5)


class PaymentDeadlineTests(CheckoutCase):
    def test_new_order_has_fifteen_minutes(self):
        self.assertExpiresIn(FIFTEEN_MINUTES)

    def test_response_tells_seconds_left(self):
        left = self.client.get(f"{API}/tickets/my/").json()[0]["expires_in"]
        self.assertAlmostEqual(left, FIFTEEN_MINUTES, delta=5)

    def test_qpay_keeps_fifteen_minutes(self):
        self.assertEqual(self.start_payment("qpay").json()["payment_method"], "qpay")
        self.assertExpiresIn(FIFTEEN_MINUTES)

    def test_bank_transfer_gives_twelve_hours(self):
        self.assertEqual(self.start_payment("bank").json()["payment_method"], "bank")
        self.assertExpiresIn(TWELVE_HOURS)

    def test_bank_deadline_is_not_extended_again(self):
        self.start_payment("bank")
        TicketOrder.objects.update(expires_at=timezone.now() + timedelta(hours=1))
        self.start_payment("qpay")
        self.start_payment("bank")
        self.assertExpiresIn(3600)


class StartPaymentTests(CheckoutCase):
    def test_unknown_method_is_rejected(self):
        self.assertEqual(self.start_payment("cash").status_code, 400)

    def test_expired_order_cannot_be_paid(self):
        TicketOrder.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.start_payment("bank").status_code, 400)

    @override_settings(QPAY_USERNAME="")
    def test_qpay_is_rejected_when_not_configured(self):
        self.assertEqual(self.start_payment("qpay").status_code, 400)

    def test_qpay_fee_is_known_before_paying(self):
        payment = self.client.get(f"{API}/tickets/my/").json()[0]["payment"]
        self.assertEqual((payment["amount"], payment["qpay_surcharge"]), (30000, 300))

    def test_qpay_answers_with_qr(self):
        invoice = self.start_payment("qpay").json()["qpay_invoice"]
        self.assertEqual((invoice["amount"], invoice["qr_image"]), ("30300.00", "aW1n"))

    def test_paying_again_reuses_the_qr(self):
        self.start_payment("qpay")
        self.start_payment("qpay")
        self.assertEqual(self.qpay.count("POST", "/v2/invoice"), 1)

    def test_bank_transfer_does_not_create_qr(self):
        self.assertIsNone(self.start_payment("bank").json()["qpay_invoice"])
        self.assertEqual(self.qpay.count("POST", "/v2/invoice"), 0)

    def test_free_order_is_issued_without_qr(self):
        PromoCode.objects.create(event=self.event, code="FREE", discount_type="percent", discount_value=100)
        self.client.post(f"{self.my_order}/promo/", {"promo_code": "FREE"}, format="json")
        paid = self.start_payment("qpay").json()
        self.assertEqual((paid["status"], paid["qpay_invoice"]), ("paid", None))

    def test_qpay_outage_can_be_retried(self):
        self.qpay.failure = qpay.QPayError("down", 500)
        self.assertEqual(self.start_payment("qpay").status_code, 400)
        self.qpay.failure = None
        self.assertEqual(self.start_payment("qpay").status_code, 200)

    def test_invoice_being_closed_is_not_reused_when_promo_is_removed(self):
        PromoCode.objects.create(event=self.event, code="SNOW20", discount_type="percent", discount_value=20)
        first = self.open_invoice()
        self.client.post(f"{self.my_order}/promo/", {"promo_code": "SNOW20"}, format="json")
        self.assertEqual(self.open_invoice().amount, 24240)
        self.client.post(f"{self.my_order}/promo/", {"promo_code": ""}, format="json")
        last = self.open_invoice()
        self.assertEqual(last.amount, first.amount)
        self.assertNotEqual(last.pk, first.pk)


class CheckPaymentTests(CheckoutCase):
    def test_payment_is_found_without_callback(self):
        self.qpay.pay(self.open_invoice())
        shown = self.check_payment().json()
        self.assertEqual((shown["status"], shown["ticket"]["status"]), ("paid", "active"))

    def test_unpaid_order_stays_pending(self):
        self.open_invoice()
        self.assertEqual(self.check_payment().json()["status"], "pending")

    def test_qpay_is_not_asked_before_invoice_exists(self):
        self.assertEqual(self.check_payment().status_code, 200)
        self.assertEqual(self.qpay.count("POST", "/v2/payment/check"), 0)

    def test_qpay_outage_is_reported(self):
        self.open_invoice()
        self.qpay.failure = qpay.QPayError("down", 500)
        self.assertEqual(self.check_payment().status_code, 400)

    def test_checks_are_throttled(self):
        self.assertEqual([self.check_payment().status_code for _ in range(7)], [200] * 6 + [429])


class OriginalPriceTests(CheckoutCase):
    def set_prices(self, **prices):
        url = f"{API}/admin/ticket-types/{self.ticket_type.id}/"
        return self.staff_client().patch(url, prices, format="json")

    def test_discounted_price_is_shown_to_buyers(self):
        self.assertEqual(self.set_prices(original_price=45000).status_code, 200)
        listed = self.client.get(f"{API}/event/").json()["ticket_types"]
        self.assertIn((30000, 45000), [(t["price"], t["original_price"]) for t in listed])
        self.assertEqual(self.client.get(f"{API}/tickets/my/").json()[0]["original_price"], 45000)

    def test_original_price_must_exceed_price(self):
        self.assertIn("original_price", self.set_prices(original_price=30000).json())
