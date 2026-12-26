"""Нэвтрэхгүйгээр тасалбар авах: захиалга → нэр, утас, имэйл → QPay → QR тасалбар дэлгэц дээр ба имэйлээр."""

from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.events.models import Event
from apps.payments import qpay
from apps.payments.models import QPayInvoice
from apps.payments.qpay_services import process_checks
from apps.tickets.emails import send_pending_ticket_emails
from apps.tickets.models import PromoCode, TicketOrder, TicketType
from apps.tickets.qr import read_qr_token
from apps.tickets.services import cancel_expired_orders, cancel_order, create_order, reactivate_order

from .test_qpay import API, QPayTestCase

GUEST = {"full_name": "Бат", "phone": "+976 9911-2233", "email": "Bat@Gmail.com"}


class GuestOrderCase(QPayTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()  # throttle тоолуур тест хооронд дамжихгүй
        self.event = Event.objects.get(slug="xmas2026")
        self.ticket_type = TicketType.objects.create(
            event=self.event, name="Энгийн", price=30000, sales_limit=5, people_per_ticket=2,
            sales_end=timezone.now() + timedelta(days=5),
        )
        self.guest = APIClient()

    def post_order(self, quantity=1):
        body = {"ticket_type": self.ticket_type.id, "quantity": quantity}
        return self.guest.post(f"{API}/tickets/guest/orders/", body, format="json")

    def place_order(self, quantity=1) -> str:
        r = self.post_order(quantity)
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["guest_token"]

    def apply_promo(self, token, code):
        return self.guest.post(f"{API}/tickets/guest/orders/{token}/promo/", {"promo_code": code}, format="json")

    def start_payment(self, token, **contact):
        return self.guest.post(f"{API}/tickets/guest/orders/{token}/pay/", {**GUEST, **contact}, format="json")

    def checkout(self, quantity=1) -> str:
        """Захиалаад, холбоо барих мэдээллээ бичиж «Төлбөр төлөх» дарсан зочин."""
        token = self.place_order(quantity)
        self.assertEqual(self.start_payment(token).status_code, 200)
        return token

    def open_invoice(self, token):
        return self.guest.post(f"{API}/payments/qpay/guest/{token}/")

    def order_on_screen(self, token) -> dict:
        r = self.guest.get(f"{API}/tickets/guest/orders/{token}/")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def cancel(self, token):
        return self.guest.post(f"{API}/tickets/guest/orders/{token}/cancel/")

    def pay(self, token):
        self.assertEqual(self.open_invoice(token).status_code, 200)
        invoice = QPayInvoice.objects.latest("id")
        self.qpay.pay(invoice, amount=str(invoice.amount))
        self.callback(invoice)
        process_checks()


class GuestCheckoutTests(GuestOrderCase):
    def test_payment_keeps_normalized_contacts_without_account(self):
        self.checkout()
        order = TicketOrder.objects.get()
        self.assertEqual(
            (order.user, order.full_name, order.phone, order.email, order.status),
            (None, "Бат", "99112233", "bat@gmail.com", "pending"),
        )

    def test_payment_answers_with_qr(self):
        invoice = self.start_payment(self.place_order()).json()["qpay_invoice"]
        self.assertEqual(invoice["qr_image"], "aW1n")

    def test_paid_ticket_is_shown_on_screen(self):
        token = self.checkout()
        self.assertIsNone(self.order_on_screen(token)["ticket"])
        self.pay(token)
        shown = self.order_on_screen(token)
        self.assertEqual((shown["status"], shown["ticket"]["quantity"]), ("paid", 2))
        self.assertEqual(read_qr_token(shown["ticket"]["qr"]), shown["ticket"]["number"])

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_paid_ticket_is_emailed(self):
        token = self.checkout()
        self.pay(token)
        self.assertEqual(send_pending_ticket_emails(), 1)
        self.assertEqual(mail.outbox[0].to, ["bat@gmail.com"])
        self.assertIn(self.order_on_screen(token)["ticket"]["number"], mail.outbox[0].body)

    def test_qpay_does_not_receive_personal_details(self):
        self.open_invoice(self.checkout())
        body = next(c[2] for c in self.qpay.calls if c[1] == "/v2/invoice")
        code = TicketOrder.objects.get().payment_code
        self.assertEqual((body["invoice_receiver_code"], body["invoice_description"]), (code, f"Tasalbar {code}"))

    def test_free_order_needs_contacts_then_issues_ticket(self):
        PromoCode.objects.create(event=self.event, code="FREE", discount_type="percent", discount_value=100)
        token = self.place_order()
        self.apply_promo(token, "free")
        self.assertEqual(self.start_payment(token, email="").status_code, 400)
        shown = self.start_payment(token).json()
        self.assertEqual((shown["status"], shown["ticket"]["status"], shown["email"]), ("paid", "active", "bat@gmail.com"))

    def test_guest_can_use_promo_code(self):
        PromoCode.objects.create(event=self.event, code="SNOW20", discount_type="percent", discount_value=20)
        r = self.apply_promo(self.place_order(), "snow20")
        self.assertEqual((r.status_code, r.json()["amount_due"]), (200, 24000))

    def test_email_typo_can_be_fixed_before_paying(self):
        token = self.checkout()
        self.start_payment(token, email="right@gmail.com")
        self.assertEqual(self.order_on_screen(token)["email"], "right@gmail.com")


class GuestOrderValidationTests(GuestOrderCase):
    def test_contacts_are_required_and_checked(self):
        token = self.place_order()
        for field, bad in [("full_name", " "), ("phone", "123"), ("email", "bat@")]:
            r = self.start_payment(token, **{field: bad})
            self.assertEqual((r.status_code, list(r.json())), (400, [field]))
        self.assertEqual(TicketOrder.objects.get().payment_method, "")

    def test_qr_is_not_given_before_contacts(self):
        self.assertEqual(self.open_invoice(self.place_order()).status_code, 400)

    def test_guest_cannot_choose_bank_transfer(self):
        token = self.place_order()
        self.start_payment(token, method="bank")
        self.assertEqual(TicketOrder.objects.get().payment_method, "qpay")

    def test_sales_limit_applies(self):
        self.assertEqual(self.post_order(quantity=6).status_code, 400)

    @override_settings(QPAY_USERNAME="")
    def test_rejected_without_qpay_and_does_not_hold_stock(self):
        r = self.post_order()
        self.assertEqual(r.status_code, 400)
        self.assertIn("QPay", r.json()["detail"])
        self.assertEqual(self.ticket_type.remaining, 5)

    def test_event_tells_whether_guest_checkout_is_available(self):
        self.assertTrue(self.guest.get(f"{API}/event/").json()["payment"]["qpay"])
        with override_settings(QPAY_USERNAME=""):
            self.assertFalse(self.guest.get(f"{API}/event/").json()["payment"]["qpay"])

    def test_orders_are_limited_per_ip(self):
        TicketType.objects.update(sales_limit=100)
        statuses = [self.post_order().status_code for _ in range(31)]
        self.assertEqual((statuses[29], statuses[30]), (201, 429))


class GuestOrderAccessTests(GuestOrderCase):
    def test_unknown_token_reveals_nothing(self):
        self.place_order()
        self.assertEqual(self.guest.get(f"{API}/tickets/guest/orders/wrong/").status_code, 404)
        self.assertEqual(self.cancel("wrong").status_code, 404)
        self.assertEqual(self.open_invoice("wrong").status_code, 400)

    def test_token_is_only_given_when_ordering(self):
        token = self.place_order()
        self.assertNotIn("guest_token", self.order_on_screen(token))
        self.start_payment(token)
        code = TicketOrder.objects.get().payment_code
        self.assertNotIn(token, self.guest.get(f"{API}/tickets/orders/{code}/?email=bat@gmail.com").content.decode())

    def test_guest_order_is_not_linked_to_account_with_same_email(self):
        User.objects.create_user("bat@gmail.com", "99112233", "Str0ng-pass!")
        self.checkout()
        self.assertIsNone(TicketOrder.objects.get().user)

    def test_status_polling_is_not_throttled(self):
        token = self.place_order()
        self.assertEqual({self.guest.get(f"{API}/tickets/guest/orders/{token}/").status_code for _ in range(130)}, {200})

    def test_admin_finds_order_by_guest_name(self):
        self.checkout()
        found = self.staff_client().get(f"{API}/admin/orders/?q=Бат").json()["results"]
        self.assertEqual([(o["buyer_name"], o["user_email"]) for o in found], [("Бат", "")])


class GuestOrderLifecycleTests(GuestOrderCase):
    def test_unpaid_order_releases_stock_when_time_is_up(self):
        self.place_order(quantity=5)
        TicketOrder.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.place_order(quantity=5)

    def test_payment_made_in_time_restores_expired_order(self):
        token = self.checkout()
        self.open_invoice(token)
        TicketOrder.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(cancel_expired_orders(), 1)
        invoice = QPayInvoice.objects.get()
        self.qpay.pay(invoice, amount=str(invoice.amount))
        self.callback(invoice)
        process_checks()
        self.assertEqual(self.order_on_screen(token)["ticket"]["status"], "active")

    def test_guest_can_cancel_only_unpaid_order(self):
        token = self.place_order()
        self.assertEqual(self.cancel(token).json()["status"], "cancelled")
        paid = self.checkout()
        self.pay(paid)
        self.assertEqual(self.cancel(paid).status_code, 400)

    def test_qpay_outage_does_not_suggest_bank_transfer(self):
        token = self.place_order()
        self.qpay.failure = qpay.QPayError("down", 500)
        r = self.start_payment(token)
        self.assertEqual(r.status_code, 400)
        self.assertNotIn("Дансаар", str(r.json()["detail"]))

    def test_admin_can_reactivate_while_other_guests_have_unpaid_orders(self):
        self.place_order()
        order = TicketOrder.objects.get()
        cancel_order(order)
        self.place_order()
        reactivate_order(order)
        self.assertEqual(order.status, "pending")


class ClaimGuestOrderTests(GuestOrderCase):
    """Зочноор захиалга эхлүүлээд нэвтэрсэн хэрэглэгч (`self.client`) — дансаар шилжүүлэх боломжтой болно."""

    def claim(self, token):
        return self.client.post(f"{API}/tickets/guest/orders/{token}/claim/")

    def test_order_moves_to_account_and_token_stops_working(self):
        token = self.place_order()
        self.assertEqual(self.claim(token).status_code, 200)
        order = TicketOrder.objects.get()
        self.assertEqual((order.user, order.email), (self.user, self.user.email))
        self.assertEqual(self.guest.get(f"{API}/tickets/guest/orders/{token}/").status_code, 404)

    def test_login_is_required(self):
        self.assertEqual(self.guest.post(f"{API}/tickets/guest/orders/{self.place_order()}/claim/").status_code, 401)

    def test_refused_when_account_has_unpaid_order(self):
        create_order(ticket_type_id=self.ticket_type.id, quantity=1, user=self.user)
        self.assertIn("pending_code", self.claim(self.place_order()).json())

    def test_paid_order_stays_with_guest(self):
        token = self.checkout()
        self.pay(token)
        self.assertEqual(self.claim(token).status_code, 400)
        self.assertIsNotNone(self.order_on_screen(token)["ticket"])
