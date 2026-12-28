"""Тасалбарын хугацаатай хямдрал: тохируулсан хугацаанд л хямдарсан үнээр зарагдана."""

from datetime import timedelta
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.functional import cached_property

from apps.events import live
from apps.tickets.models import PromoCode, TicketOrder
from apps.tickets.services import create_order

from .test_checkout import CheckoutCase
from .test_qpay import API

HOUR = timedelta(hours=1)


class DiscountCase(CheckoutCase):
    """Ердийн үнэ 30,000₮, хямдралын үнэ 20,000₮."""

    def set_discount(self, start=-HOUR, end=HOUR, price=20000):
        now = timezone.now()
        self.ticket_type.discount_price = price
        self.ticket_type.discount_start, self.ticket_type.discount_end = now + start, now + end
        self.ticket_type.save()

    @cached_property
    def staff(self):
        return self.staff_client()

    def save_type(self, **fields):
        return self.staff.patch(f"{API}/admin/ticket-types/{self.ticket_type.id}/", fields, format="json")

    def shown_type(self):
        types = self.client.get(f"{API}/event/").json()["ticket_types"]
        return next(t for t in types if t["id"] == self.ticket_type.id)

    def new_order(self, quantity=1) -> TicketOrder:
        TicketOrder.objects.all().delete()  # нэг хүнд нэг л төлөгдөөгүй захиалга байна
        return create_order(ticket_type_id=self.ticket_type.id, quantity=quantity, user=self.user)


class DiscountPriceTests(DiscountCase):
    def test_buyer_pays_discounted_price_during_the_period(self):
        self.set_discount()
        order = self.new_order(quantity=2)
        self.assertEqual((order.unit_price, order.amount_due), (20000, 40000))

    def test_regular_price_before_the_period(self):
        self.set_discount(start=HOUR, end=2 * HOUR)
        self.assertEqual(self.new_order().amount_due, 30000)

    def test_regular_price_after_the_period(self):
        self.set_discount(start=-2 * HOUR, end=-HOUR)
        self.assertEqual(self.new_order().amount_due, 30000)

    def test_discount_covers_its_start_but_not_its_end(self):
        self.set_discount()
        for moment, price in ((self.ticket_type.discount_start, 20000), (self.ticket_type.discount_end, 30000)):
            with patch("apps.tickets.models.timezone.now", return_value=moment):
                self.assertEqual(self.ticket_type.current_price, price)

    def test_guest_pays_discounted_price(self):
        self.set_discount()
        body = {"ticket_type": self.ticket_type.id, "quantity": 1}
        order = self.client_class().post(f"{API}/tickets/guest/orders/", body, content_type="application/json")
        self.assertEqual((order.status_code, order.json()["amount_due"]), (201, 20000), order.content)

    def test_order_keeps_its_price_after_the_period(self):
        self.set_discount()
        order = self.new_order()
        self.set_discount(start=-2 * HOUR, end=-HOUR)
        shown = self.client.get(f"{API}/tickets/my/").json()[0]
        self.assertEqual((shown["amount_due"], shown["original_price"]), (20000, 30000))
        r = self.client.post(f"{API}/tickets/my/{order.payment_code}/pay/", {"method": "qpay"}, format="json")
        self.assertEqual(r.json()["qpay_invoice"]["amount"], "20200.00")

    def test_promo_code_applies_to_discounted_price(self):
        PromoCode.objects.create(event=self.event, code="SNOW20", discount_type="percent", discount_value=20)
        self.set_discount()
        order = self.new_order()
        r = self.client.post(f"{API}/tickets/my/{order.payment_code}/promo/", {"promo_code": "SNOW20"}, format="json")
        self.assertEqual(r.json()["amount_due"], 16000)


class ShownDiscountTests(DiscountCase):
    def test_active_discount_is_shown_with_its_end(self):
        self.set_discount()
        shown = self.shown_type()
        self.assertEqual((shown["price"], shown["original_price"]), (20000, 30000))
        self.assertIsNotNone(shown["discount_end"])

    def test_permanent_original_price_stays_crossed_out(self):
        self.ticket_type.original_price = 45000
        self.set_discount()
        self.assertEqual(self.shown_type()["original_price"], 45000)

    def test_upcoming_discount_is_not_revealed(self):
        self.set_discount(start=HOUR, end=2 * HOUR)
        shown = self.shown_type()
        self.assertEqual((shown["price"], shown["original_price"], shown["discount_end"]), (30000, None, None))
        self.assertNotIn("discount_start", shown)

    def test_open_pages_are_refreshed_when_discount_starts_and_ends(self):
        def version_at(moment):
            with patch("apps.events.live.timezone.now", return_value=moment):
                return live.page_version()

        self.set_discount(start=HOUR, end=2 * HOUR)
        start, end = self.ticket_type.discount_start, self.ticket_type.discount_end
        second = timedelta(seconds=1)
        before, during, after = version_at(start - second), version_at(start), version_at(end)
        self.assertLess(before, during)
        self.assertEqual(during, version_at(end - second))
        self.assertLess(during, after)


class DiscountSettingsTests(DiscountCase):
    def period(self, start=-HOUR, end=HOUR):
        now = timezone.now()
        return {"discount_start": (now + start).isoformat(), "discount_end": (now + end).isoformat()}

    def test_staff_sets_and_removes_discount(self):
        saved = self.save_type(discount_price=20000, **self.period())
        self.assertEqual((saved.status_code, saved.json()["discount_status"]), (200, "active"), saved.content)
        self.assertEqual(self.shown_type()["price"], 20000)
        cleared = self.save_type(discount_price=None, discount_start=None, discount_end=None)
        self.assertEqual((cleared.status_code, cleared.json()["discount_status"]), (200, None))
        self.assertEqual(self.shown_type()["price"], 30000)

    def test_status_follows_the_period(self):
        for start, end, status in ((HOUR, 2 * HOUR, "scheduled"), (-2 * HOUR, -HOUR, "ended")):
            saved = self.save_type(discount_price=20000, **self.period(start, end)).json()
            self.assertEqual((saved["discount_status"], saved["price"]), (status, 30000))

    def test_invalid_discounts_are_rejected(self):
        cases = [
            ("discount_price", {"discount_price": 30000, **self.period()}),
            ("discount_price", {"discount_price": 0, **self.period()}),
            ("discount_price", self.period()),
            ("discount_start", {"discount_price": 20000}),
            ("discount_end", {"discount_price": 20000, **self.period(start=HOUR, end=HOUR)}),
        ]
        for field, body in cases:
            with self.subTest(body=body):
                r = self.save_type(**body)
                self.assertEqual((r.status_code, list(r.json())), (400, [field]))

    def test_price_cannot_drop_below_discount_price(self):
        self.set_discount()
        self.assertIn("discount_price", self.save_type(price=15000).json())

    def test_database_rejects_incomplete_discount(self):
        now = timezone.now()
        for fields in (
            {"discount_price": 20000},
            {"discount_price": 20000, "discount_start": now},
            {"discount_price": 20000, "discount_end": now},
            {"discount_start": now, "discount_end": now + HOUR},
            {"discount_price": 30000, "discount_start": now, "discount_end": now + HOUR},
        ):
            with self.subTest(fields=fields), self.assertRaises(IntegrityError), transaction.atomic():
                type(self.ticket_type).objects.filter(pk=self.ticket_type.pk).update(**fields)
