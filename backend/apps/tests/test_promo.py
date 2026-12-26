from datetime import timedelta

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.events.models import Event
from apps.tickets.models import PromoCode, TicketOrder, TicketType
from apps.tickets.services import cancel_order, reactivate_order

from .statement_factory import ACCOUNT, make_statement

API = "/xmas2026/api"


class PromoBase(TestCase):
    def setUp(self):
        cache.clear()  # throttle тоолуур тест хооронд дамжихгүй
        self.event = Event.objects.get(slug="xmas2026")
        self.ticket_type = TicketType.objects.create(
            event=self.event, name="Энгийн", price=30000, sales_limit=50, sales_end=timezone.now() + timedelta(days=30),
        )
        self.staff = User.objects.create_user("staff@gmail.com", "99990001", "Str0ng-pass!", is_staff=True)
        self.admin = APIClient()
        self.admin.force_authenticate(self.staff)
        self._n = 0

    def buyer_client(self):
        self._n += 1
        client = APIClient()
        client.force_authenticate(User.objects.create_user(f"b{self._n}@gmail.com", f"9911{self._n:04d}", "Str0ng-pass!"))
        return client

    def make_promo(self, **kw):
        body = {"code": "snow20", "discount_type": "percent", "discount_value": 20, **kw}
        r = self.admin.post(f"{API}/admin/promo-codes/", body, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return PromoCode.objects.get(pk=r.json()["id"])

    def order(self, client=None, quantity=1, code="SNOW20"):
        client = client or self.buyer_client()
        return client.post(f"{API}/tickets/orders/", {
            "ticket_type": self.ticket_type.id, "quantity": quantity, "promo_code": code,
        }, format="json")


class PromoOrderTests(PromoBase):
    def test_percent_discount_applied_and_code_case_insensitive(self):
        self.make_promo()
        r = self.order(quantity=3, code=" snow20 ")
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual((d["promo_code"], d["discount_amount"], d["amount_due"]), ("SNOW20", 18000, 72000))
        self.assertEqual(d["payment"]["amount"], 72000)

    def test_fixed_amount_is_per_ticket_and_capped_at_price(self):
        self.make_promo(code="MINUS5K", discount_type="amount", discount_value=5000)
        self.assertEqual(self.order(quantity=2, code="MINUS5K").json()["amount_due"], 50000)
        self.make_promo(code="HUGE", discount_type="amount", discount_value=999999)
        d = self.order(code="HUGE").json()
        self.assertEqual((d["amount_due"], d["status"]), (0, "paid"))  # 0₮ бол шууд баталгаажна

    def test_full_percent_issues_ticket_immediately(self):
        self.make_promo(code="FREE", discount_value=100)
        d = self.order(quantity=2, code="FREE").json()
        self.assertEqual((d["amount_due"], d["status"]), (0, "paid"))
        self.assertIsNotNone(d["ticket"])

    def test_invalid_inactive_and_other_event_codes_rejected(self):
        self.assertEqual(self.order(code="NOPE").json()["promo_code"], "Промо код буруу эсвэл идэвхгүй байна.")
        promo = self.make_promo(is_active=False)
        self.assertEqual(self.order().status_code, 400)
        other = Event.objects.create(
            name="Other", slug="other", date=self.event.date, start_time="10:00", end_time="18:00", venue="-",
        )
        PromoCode.objects.filter(pk=promo.pk).update(is_active=True, event=other)
        self.assertEqual(self.order().status_code, 400)
        self.assertFalse(TicketOrder.objects.exists())

    def test_no_code_keeps_full_price(self):
        d = self.order(code="").json()
        self.assertEqual((d["promo_code"], d["discount_amount"], d["amount_due"]), ("", 0, 30000))

    def test_ticket_type_without_promo_rejects_codes(self):
        self.make_promo()
        r = self.admin.patch(f"{API}/admin/ticket-types/{self.ticket_type.id}/", {"allows_promo": False}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.json()["allows_promo"])
        listed = {t["id"]: t for t in APIClient().get(f"{API}/event/").json()["ticket_types"]}
        self.assertFalse(listed[self.ticket_type.id]["allows_promo"])

        r = self.order()
        self.assertEqual((r.status_code, r.json()["promo_code"]), (400, "Энэ тасалбарт промо код хэрэглэх боломжгүй."))
        client = self.buyer_client()
        body = {"code": "SNOW20", "ticket_type": self.ticket_type.id, "quantity": 1}
        r = client.post(f"{API}/tickets/promo/check/", body, format="json")
        self.assertEqual((r.status_code, r.json()["promo_code"]), (400, "Энэ тасалбарт промо код хэрэглэх боломжгүй."))
        d = self.order(client=client, code="").json()  # кодгүй бол хэвийн захиалагдана
        self.assertEqual((d["discount_amount"], d["amount_due"]), (0, 30000))

    def test_usage_limit_counts_orders_and_frees_on_cancel(self):
        promo = self.make_promo(usage_limit=2)
        first = self.order(quantity=3)  # нэг захиалга = нэг удаа (тасалбарын тооноос үл хамаарна)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(self.order().status_code, 201)
        r = self.order()
        self.assertEqual((r.status_code, r.json()["promo_code"]), (400, "Энэ промо кодын ашиглах тоо дууссан байна."))

        order = TicketOrder.objects.get(payment_code=first.json()["payment_code"])
        cancel_order(order)
        self.assertEqual(promo.remaining_uses, 1)
        self.assertEqual(self.order().status_code, 201)

        # Хязгаар дүүрсэн үед цуцлагдсан захиалгыг гараар сэргээхгүй.
        with self.assertRaisesMessage(Exception, "ашиглах тоо (2) дууссан"):
            reactivate_order(order)
        PromoCode.objects.filter(pk=promo.pk).update(usage_limit=3)
        reactivate_order(order)
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    def test_check_endpoint_previews_discount_without_creating_order(self):
        self.make_promo(code="MINUS5K", discount_type="amount", discount_value=5000)
        client = self.buyer_client()
        r = client.post(f"{API}/tickets/promo/check/", {"code": "minus5k", "ticket_type": self.ticket_type.id, "quantity": 2}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json(), {
            "code": "MINUS5K", "discount_type": "amount", "discount_value": 5000,
            "subtotal": 60000, "discount_amount": 10000, "amount_due": 50000,
        })
        self.assertFalse(TicketOrder.objects.exists())
        r = client.post(f"{API}/tickets/promo/check/", {"code": "x", "ticket_type": self.ticket_type.id}, format="json")
        self.assertEqual(r.status_code, 400)

    def guess_codes(self, client):
        body = {"code": "GUESS", "ticket_type": self.ticket_type.id}
        return {client.post(f"{API}/tickets/promo/check/", body, format="json").status_code for _ in range(31)}

    def test_guests_guessing_codes_are_throttled(self):
        self.assertIn(429, self.guess_codes(APIClient()))

    def test_guessing_codes_is_throttled(self):
        client = self.buyer_client()
        self.assertIn(429, self.guess_codes(client))
        # Кодгүй захиалга throttle-д тоологдохгүй.
        self.assertEqual(self.order(client=client, code="").status_code, 201)

    @override_settings(PAYMENT_ACCOUNT_NUMBER=ACCOUNT)
    def test_discounted_amount_settles_order_from_statement(self):
        self.make_promo()
        code = self.order(quantity=2).json()["payment_code"]
        data = make_statement([("2026-12-01 10:00:00", 48000, 0, "", code)])
        r = self.admin.post(f"{API}/admin/statements/", {"file": SimpleUploadedFile("s.xlsx", data)}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(TicketOrder.objects.get(payment_code=code).status, "paid")


class PromoAdminTests(PromoBase):
    def test_admin_crud_and_stats(self):
        promo = self.make_promo(usage_limit=5, note="Instagram")
        self.assertEqual(promo.code, "SNOW20")
        r = self.admin.post(f"{API}/admin/promo-codes/", {"code": "Snow20", "discount_type": "percent", "discount_value": 5}, format="json")
        self.assertEqual(r.status_code, 400)  # давхардсан код
        r = self.admin.post(f"{API}/admin/promo-codes/", {"code": "OVER", "discount_type": "percent", "discount_value": 150}, format="json")
        self.assertIn("discount_value", r.json())
        r = self.admin.post(f"{API}/admin/promo-codes/", {"code": "bad code!", "discount_type": "amount", "discount_value": 5}, format="json")
        self.assertIn("code", r.json())

        self.order(quantity=2)
        free = self.make_promo(code="FREE", discount_value=100)
        self.order(code="FREE")
        rows = {p["code"]: p for p in self.admin.get(f"{API}/admin/promo-codes/").json()}
        self.assertEqual((rows["SNOW20"]["used"], rows["SNOW20"]["paid"], rows["SNOW20"]["discount_total"]), (1, 0, 0))
        self.assertEqual((rows["FREE"]["used"], rows["FREE"]["paid"], rows["FREE"]["discount_total"]), (1, 1, 30000))

        # Хэмжээ, хязгаарыг засна; ашиглагдсан кодын нэрийг солихгүй, устгахгүй.
        r = self.admin.patch(f"{API}/admin/promo-codes/{promo.id}/", {"discount_value": 30, "usage_limit": None}, format="json")
        self.assertEqual((r.status_code, r.json()["usage_limit"]), (200, None))
        r = self.admin.patch(f"{API}/admin/promo-codes/{promo.id}/", {"code": "NEW"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.admin.delete(f"{API}/admin/promo-codes/{free.id}/").status_code, 400)
        unused = self.make_promo(code="UNUSED")
        self.assertEqual(self.admin.delete(f"{API}/admin/promo-codes/{unused.id}/").status_code, 204)

        # Хуучин захиалгын хөнгөлөлт өөрчлөгдөхгүй; захиалгын жагсаалтыг кодоор шүүнэ.
        orders = self.admin.get(f"{API}/admin/orders/", {"promo_code": promo.id}).json()["results"]
        self.assertEqual([(o["promo_code"], o["discount_amount"], o["amount_due"]) for o in orders], [("SNOW20", 12000, 48000)])

    def test_requires_staff(self):
        self.assertEqual(self.buyer_client().get(f"{API}/admin/promo-codes/").status_code, 403)
