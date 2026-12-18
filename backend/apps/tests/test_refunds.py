"""Андуурсан төлбөр шилжүүлэх, буцаалт бүртгэх (зарлагатай нийлэх), санхүүгийн нийлбэр."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contest.models import Contest, ContestMember, ContestRegistration
from apps.events.models import Event
from apps.payments.models import BankTransaction, Expense, ExpenseCategory, PaymentLog, Refund
from apps.payments.services import import_statement
from apps.payments.statement_parser import parse_statement
from apps.tickets.models import Ticket, TicketOrder, TicketType
from apps.tickets.services import cancel_expired_orders, check_in, create_order

from .statement_factory import ACCOUNT, make_statement

API = "/xmas2026/api/admin"


@override_settings(PAYMENT_ACCOUNT_NUMBER=ACCOUNT)
class RefundTests(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user("staff@gmail.com", "99990001", "Str0ng-pass!", is_staff=True)
        self.staff = APIClient()
        self.staff.force_authenticate(self.staff_user)
        event = Event.objects.get(slug="xmas2026")
        self.tt = TicketType.objects.create(
            event=event, name="Энгийн", price=30000, sales_limit=1, sales_end=timezone.now() + timedelta(days=5),
        )
        self.contest = Contest.objects.get(event=event, slug="cosplay")
        self.n = 0
        self.stmt = 0

    # ---------- туслах ----------
    def order(self):
        self.n += 1
        buyer = User.objects.create_user(f"b{self.n}@gmail.com", f"9911000{self.n}", "Str0ng-pass!")
        return create_order(ticket_type_id=self.tt.id, quantity=1, user=buyer)

    def registration(self, members=3, fee=10000, status="pending"):
        self.n += 1
        reg = ContestRegistration.objects.create(
            contest=self.contest, team_name=f"Team{self.n}", contact_email="t@gmail.com", contact_phone=f"8800000{self.n}",
            member_count=members, fee_per_member=fee, amount_due=fee * members, status=status,
        )
        ContestMember.objects.bulk_create(
            ContestMember(registration=reg, position=i, name=f"M{i}", character="C", fandom="F") for i in range(members)
        )
        return reg

    def statement(self, *rows):
        """rows: (credit, debit, description) — тест бүрт тусдаа хуулга."""
        self.stmt += 1
        base = timezone.localtime().replace(microsecond=0) - timedelta(hours=1)
        data = make_statement(
            [((base + timedelta(minutes=i)).strftime("%Y-%m-%d %H:%M:%S"), c, d, "", desc) for i, (c, d, desc) in enumerate(rows)],
            opening=f"{1000000 + self.stmt}.00",
            period=f"{timezone.localtime():%Y.%m.%d}-{(timezone.localtime() - timedelta(days=2)):%Y.%m.%d}",
        )
        import_statement(parse_statement(data, ACCOUNT), file_name=f"s{self.stmt}.xlsx")

    def txn(self, description):
        return BankTransaction.objects.get(description=description)

    def finance(self):
        return self.staff.get(f"{API}/finance/").json()

    # ---------- андуурсан төлбөр шилжүүлэх ----------
    def test_mistaken_ticket_payment_moved_to_team(self):
        """Бодит тохиолдол: багийн хураамж төлөх гэж байгаад тасалбар авсан — тасалбар төлөгдөж QR очсон."""
        order = self.order()
        reg = self.registration(members=3, fee=10000)
        self.statement((30000, 0, order.payment_code))
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
        qr = order.ticket.qr_token
        self.assertEqual(self.tt.remaining, 0)

        txn = self.txn(order.payment_code)
        r = self.staff.post(f"{API}/transactions/{txn.id}/reassign/", {"code": reg.payment_code, "note": "андуурсан"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["payment"]["code"], reg.payment_code)

        order.refresh_from_db()
        reg.refresh_from_db()
        self.assertEqual((order.status, order.ticket.status), ("cancelled", Ticket.Status.CANCELLED))
        self.assertEqual(TicketType.objects.get(pk=self.tt.pk).remaining, 1)  # тоо чөлөөлөгдсөн
        self.assertEqual((reg.status, reg.paid_amount), ("paid", 30000))
        with self.assertRaisesMessage(Exception, "цуцлагдсан"):
            check_in(qr)  # хуучин QR хүчингүй
        actions = set(PaymentLog.objects.values_list("action", flat=True))
        self.assertEqual(actions, {"reassign", "status"})
        log = PaymentLog.objects.get(action="reassign")
        self.assertEqual((log.from_code, log.to_code, log.user, log.note), (order.payment_code, reg.payment_code, self.staff_user, "андуурсан"))

    def test_reassign_overpayment_then_refund_from_bank_outflow(self):
        order = self.order()
        reg = self.registration(members=2, fee=10000)  # 20 000₮
        self.statement((30000, 0, order.payment_code))
        txn = self.txn(order.payment_code)
        self.staff.post(f"{API}/transactions/{txn.id}/reassign/", {"code": reg.payment_code}, format="json")
        txn.refresh_from_db()
        self.assertIn("Илүү төлөлт: 10,000₮", txn.review_note)

        # Илүү 10 000₮-г банкнаас буцаасан зарлага хуулгад орж ирнэ → зарлагын мөрөөс буцаалт гэж бүртгэнэ.
        self.statement((0, 10000, "butsaalt"))
        out = self.txn("butsaalt")
        self.assertEqual(Expense.objects.get(transaction=out).category, ExpenseCategory.UNCATEGORIZED)
        before = self.finance()
        self.assertEqual(before["expense_total"], 10000)

        r = self.staff.post(f"{API}/transactions/{out.id}/refund/", {"code": reg.payment_code, "reason": "илүү төлсөн"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["refund"]["code"], reg.payment_code)
        reg.refresh_from_db()
        self.assertEqual((reg.status, reg.paid_amount, reg.refunded_amount), ("paid", 20000, 10000))  # төлөв хэвээр
        self.assertEqual(Expense.objects.get(transaction=out).category, ExpenseCategory.REFUND)

        f = self.finance()
        contest = next(i for i in f["income"] if i["key"] == "contest")
        self.assertEqual((contest["gross"], contest["refunded"], contest["total"]), (30000, 10000, 20000))
        self.assertEqual(f["expense_total"], 0)  # буцаалт зардалд давхар тооцогдохгүй
        self.assertEqual(f["net"], before["net"])  # зарлага → буцаалт болсон ч цэвэр дүн өөрчлөгдөхгүй
        self.assertEqual((f["refunds"]["count"], f["refunds"]["pending"]["count"]), (1, 0))
        # «Буцаалт» ангиллаар шүүнэ
        rows = self.staff.get(f"{API}/transactions/?direction=out&category=refund").json()["results"]
        self.assertEqual([t["id"] for t in rows], [out.id])

    def test_reassign_moves_paid_team_back_to_pending(self):
        reg_a = self.registration(members=3, fee=10000)
        reg_b = self.registration(members=3, fee=10000)
        self.statement((30000, 0, reg_a.payment_code))
        reg_a.refresh_from_db()
        self.assertEqual(reg_a.status, "paid")
        self.staff.post(f"{API}/transactions/{self.txn(reg_a.payment_code).id}/reassign/", {"code": reg_b.payment_code}, format="json")
        reg_a.refresh_from_db()
        reg_b.refresh_from_db()
        self.assertEqual((reg_a.status, reg_a.paid_at, reg_b.status), ("pending", None, "paid"))

    def test_reassign_guards(self):
        order = self.order()
        reg = self.registration()
        cancelled = self.registration(status="cancelled")
        self.statement((30000, 0, order.payment_code))
        txn = self.txn(order.payment_code)
        url = f"{API}/transactions/{txn.id}/reassign/"
        self.assertEqual(self.staff.post(url, {"code": order.payment_code}, format="json").status_code, 400)
        self.assertEqual(self.staff.post(url, {"code": cancelled.payment_code}, format="json").status_code, 400)
        self.assertEqual(self.staff.post(url, {"code": "BAD"}, format="json").status_code, 400)
        order.refresh_from_db()
        check_in(order.ticket.number)  # үүдэнд ашигласан
        r = self.staff.post(url, {"code": reg.payment_code}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("ашиглагдсан", str(r.json()["code"]))
        self.assertFalse(PaymentLog.objects.exists())
        # Холбогдоогүй орлого, зарлагыг шилжүүлэхгүй
        self.statement((5000, 0, "kod alga"))
        self.assertEqual(self.staff.post(f"{API}/transactions/{self.txn('kod alga').id}/reassign/", {"code": reg.payment_code}, format="json").status_code, 400)

    # ---------- буцаалт ----------
    def test_pre_registered_refund_is_linked_when_outflow_arrives(self):
        order = self.order()
        self.statement((30000, 0, order.payment_code))
        p = self.staff.get(f"{API}/refunds/preview/?code={order.payment_code}&amount=30000").json()
        self.assertEqual((p["paid_amount"], p["will_cancel"]), (30000, True))

        r = self.staff.post(f"{API}/refunds/", {"code": order.payment_code, "amount": 30000, "reason": "буцаалт хүссэн"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIsNone(r.json()["transaction"])
        order.refresh_from_db()
        self.assertEqual((order.status, order.ticket.status), ("cancelled", "cancelled"))  # бүтэн буцаалт → цуцлагдана
        f = self.finance()
        self.assertEqual(f["refunds"]["pending"], {"total": 30000, "count": 1})
        self.assertEqual(next(i for i in f["income"] if i["key"] == "ticket")["total"], 0)
        self.assertEqual(len(self.staff.get(f"{API}/refunds/?pending=1").json()), 1)

        # Банкнаас мөнгө гарсан нь хуулгад орж ирнэ → ижил код, дүнгээр нийлүүлнэ (шинэ буцаалт үүсэхгүй).
        self.statement((0, 30000, "refund to customer"))
        out = self.txn("refund to customer")
        r = self.staff.post(f"{API}/transactions/{out.id}/refund/", {"code": order.payment_code, "reason": "x"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        refund = Refund.objects.get()
        self.assertEqual((refund.transaction_id, refund.reason), (out.id, "буцаалт хүссэн"))
        self.assertEqual(self.finance()["refunds"]["pending"]["count"], 0)
        self.assertEqual(set(PaymentLog.objects.values_list("action", flat=True)), {"refund", "status", "refund_link"})
        # Нэг зарлагыг дахин холбохгүй
        self.assertEqual(self.staff.post(f"{API}/transactions/{out.id}/refund/", {"code": order.payment_code, "reason": "x"}, format="json").status_code, 400)

    def test_refund_validation(self):
        order = self.order()
        self.statement((30000, 0, order.payment_code), (0, 5000, "out5000"))
        url = f"{API}/refunds/"
        cases = [
            {"code": order.payment_code, "amount": 40000, "reason": "x"},  # орсноос их
            {"code": order.payment_code, "amount": 0, "reason": "x"},
            {"code": order.payment_code, "amount": 1000, "reason": ""},  # шалтгаангүй
            {"code": "ZZZZ22", "amount": 1000, "reason": "x"},
        ]
        for body in cases:
            self.assertEqual(self.staff.post(url, body, format="json").status_code, 400, body)
        # Зарлагын дүн нь орсон дүнгээс бага ч зөвшөөрнө — гэхдээ орлогын мөрийг буцаалт болгохгүй.
        self.assertEqual(self.staff.post(f"{API}/transactions/{self.txn(order.payment_code).id}/refund/",
                                         {"code": order.payment_code, "reason": "x"}, format="json").status_code, 400)
        # Ашигласан тасалбарын мөнгийг бүтэн буцаахгүй
        order.refresh_from_db()
        check_in(order.ticket.number)
        r = self.staff.post(url, {"code": order.payment_code, "amount": 30000, "reason": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Refund.objects.exists())

    def test_partial_refund_cancels_pending_and_works_on_cancelled(self):
        """Хэсэгчлэн төлөөд цуцлагдсан бүртгэлийн мөнгийг буцааж болно (цуцлагдсан хэвээр)."""
        reg = self.registration(members=3, fee=10000)
        self.statement((10000, 0, reg.payment_code))
        reg.status = "cancelled"
        reg.save()
        r = self.staff.post(f"{API}/refunds/", {"code": reg.payment_code, "amount": 10000, "reason": "оролцохгүй"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        reg.refresh_from_db()
        self.assertEqual((reg.status, reg.paid_amount), ("cancelled", 0))
        self.assertFalse(PaymentLog.objects.filter(action="status").exists())

    def test_expense_refund_category_is_managed_by_refunds(self):
        order = self.order()
        self.statement((30000, 0, order.payment_code), (0, 30000, "out"), (0, 2000, "taxi"))
        taxi = Expense.objects.get(transaction__description="taxi")
        r = self.staff.patch(f"{API}/expenses/{taxi.id}/", {"category": "refund"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertNotIn("refund", [c["value"] for c in self.staff.get(f"{API}/expenses/categories/").json()])
        out = self.txn("out")
        self.staff.post(f"{API}/transactions/{out.id}/refund/", {"code": order.payment_code, "reason": "x"}, format="json")
        exp = Expense.objects.get(transaction=out)
        self.assertEqual(self.staff.patch(f"{API}/expenses/{exp.id}/", {"category": "other"}, format="json").status_code, 400)
        self.assertEqual(self.staff.patch(f"{API}/expenses/{exp.id}/", {"purpose": "буцаалт"}, format="json").status_code, 200)

    def test_order_and_registration_expose_refunds(self):
        order = self.order()
        self.statement((35000, 0, order.payment_code))
        self.staff.post(f"{API}/refunds/", {"code": order.payment_code, "amount": 5000, "reason": "илүү"}, format="json")
        o = self.staff.get(f"{API}/orders/{order.id}/").json()
        self.assertEqual((o["status"], o["paid_amount"], o["refunded_amount"]), ("paid", 30000, 5000))
        self.assertEqual(o["refunds"][0]["amount"], 5000)
        self.assertEqual(Decimal(Refund.objects.get().amount), Decimal(5000))

    # ---------- хуулга оройтож импортлогдох (захиалга хугацаа дуусч цуцлагдсан) ----------
    def expired_order(self, hours_ago):
        """Төлөх хугацаа нь hours_ago цагийн өмнө дуусч worker цуцалсан захиалга."""
        order = self.order()
        TicketOrder.objects.filter(pk=order.pk).update(expires_at=timezone.now() - timedelta(hours=hours_ago))
        self.assertEqual(cancel_expired_orders(), 1)
        order.refresh_from_db()
        self.assertEqual((order.status, order.expired), ("cancelled", True))
        return order

    def test_paid_in_time_but_imported_late_restores_order(self):
        """Хуулгын гүйлгээ (1 цагийн өмнө) төлөх хугацаанаас (30 мин өмнө) өмнө — захиалга сэргэж, тасалбар гарна."""
        order = self.expired_order(hours_ago=0.5)
        self.statement((30000, 0, order.payment_code))
        order.refresh_from_db()
        self.assertEqual((order.status, order.expired), ("paid", False))
        self.assertEqual(order.ticket.status, Ticket.Status.ACTIVE)
        self.assertEqual(self.txn(order.payment_code).status, "matched")
        self.assertTrue(PaymentLog.objects.filter(action="status", from_code=order.payment_code).exists())

    def test_paid_after_deadline_goes_to_review(self):
        order = self.expired_order(hours_ago=3)  # гүйлгээ 1 цагийн өмнө > хугацаа + 1 цаг
        self.statement((30000, 0, order.payment_code))
        order.refresh_from_db()
        txn = self.txn(order.payment_code)
        self.assertEqual((order.status, txn.status), ("cancelled", "review"))
        self.assertIn("дууссаны дараа", txn.review_note)

    def test_paid_in_time_but_sold_out_can_be_matched_and_refunded(self):
        """Хугацаандаа төлсөн ч тасалбар дууссан — шалгуулна; цуцлагдсан хэвээр холбоод буцаалт бүртгэж болно."""
        order = self.expired_order(hours_ago=0.5)
        self.order()  # сүүлийн ганц тасалбарыг өөр хүн авсан
        self.statement((30000, 0, order.payment_code), (0, 30000, "refund out"))
        txn = self.txn(order.payment_code)
        self.assertEqual(txn.status, "review")
        self.assertIn("тасалбар дууссан", txn.review_note)

        r = self.staff.post(f"{API}/transactions/{txn.id}/match/", {"code": order.payment_code}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        order.refresh_from_db()
        self.assertEqual((order.status, order.paid_amount), ("cancelled", 30000))
        self.assertFalse(Ticket.objects.filter(order=order).exists())

        out = self.txn("refund out")
        r = self.staff.post(f"{API}/transactions/{out.id}/refund/", {"code": order.payment_code, "reason": "дууссан"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        order.refresh_from_db()
        self.assertEqual((order.status, order.paid_amount, order.refunded_amount), ("cancelled", 0, 30000))

    def test_admin_cancelled_order_is_not_restored(self):
        order = self.order()
        self.staff.post(f"{API}/orders/{order.id}/cancel/")
        self.statement((30000, 0, order.payment_code))
        order.refresh_from_db()
        self.assertEqual((order.status, self.txn(order.payment_code).status), ("cancelled", "review"))

    def test_reactivating_matched_cancelled_order_issues_ticket(self):
        order = self.expired_order(hours_ago=3)
        self.statement((30000, 0, order.payment_code))
        txn = self.txn(order.payment_code)
        self.staff.post(f"{API}/transactions/{txn.id}/match/", {"code": order.payment_code}, format="json")
        r = self.staff.post(f"{API}/orders/{order.id}/reactivate/")
        self.assertEqual(r.status_code, 200, r.content)
        order.refresh_from_db()
        self.assertEqual((order.status, order.ticket.status), ("paid", Ticket.Status.ACTIVE))

    def test_my_orders_flags_expired_cancellation(self):
        """«Миний тасалбар» хугацаа дуусч цуцлагдсаныг (давхар бүү төл) админ цуцалснаас ялгаж харуулна."""
        expired = self.expired_order(hours_ago=0.5)
        manual = self.order()
        self.staff.post(f"{API}/orders/{manual.id}/cancel/")
        flags = {}
        for order in (expired, manual):
            client = APIClient()
            client.force_authenticate(order.user)
            flags.update({o["payment_code"]: o["expired"] for o in client.get("/xmas2026/api/tickets/my/").json()})
        self.assertEqual(flags, {expired.payment_code: True, manual.payment_code: False})

    # ---------- буцаалт тэмцээний бүртгэлийг цуцлахгүй ----------
    def test_refund_never_cancels_team_registration(self):
        """Бодит тохиолдол: багийн мөнгийг буцаахад бүртгэл цуцлагдсан — одоо «Төлбөр хүлээгдэж байна» л болно."""
        reg = self.registration(members=3, fee=10000)
        self.statement((30000, 0, reg.payment_code))
        reg.refresh_from_db()
        self.assertEqual(reg.status, "paid")
        p = self.staff.get(f"{API}/refunds/preview/", {"code": reg.payment_code, "amount": 10000}).json()
        self.assertEqual((p["will_cancel"], p["will_unpay"]), (False, True))
        r = self.staff.post(f"{API}/refunds/", {"code": reg.payment_code, "amount": 10000, "reason": "гишүүн гарсан"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        reg.refresh_from_db()
        self.assertEqual((reg.status, reg.paid_amount, reg.paid_at), ("pending", 20000, None))
        # Бүтэн буцаасан ч цуцлагдахгүй — админ тусад нь цуцална.
        self.staff.post(f"{API}/refunds/", {"code": reg.payment_code, "amount": 20000, "reason": "оролцохгүй"}, format="json")
        reg.refresh_from_db()
        self.assertEqual((reg.status, reg.paid_amount), ("pending", 0))

    def test_restore_cancelled_registration(self):
        reg = self.registration(members=2, fee=10000)
        self.statement((20000, 0, reg.payment_code))
        ContestRegistration.objects.filter(pk=reg.pk).update(status="cancelled")
        r = self.staff.post(f"{API}/registrations/{reg.id}/reactivate/")
        self.assertEqual(r.status_code, 200, r.content)
        reg.refresh_from_db()
        self.assertEqual(reg.status, "paid")
        self.assertEqual(self.staff.post(f"{API}/registrations/{reg.id}/reactivate/").status_code, 400)

    def test_restore_blocked_by_active_team_with_same_name(self):
        reg = self.registration(members=2, fee=10000)
        ContestRegistration.objects.filter(pk=reg.pk).update(status="cancelled")
        other = self.registration(members=2, fee=10000)
        ContestRegistration.objects.filter(pk=other.pk).update(team_name=reg.team_name.upper())
        r = self.staff.post(f"{API}/registrations/{reg.id}/reactivate/")
        self.assertEqual(r.status_code, 400)
        reg.refresh_from_db()
        self.assertEqual(reg.status, "cancelled")

    def test_expense_refund_with_mismatched_pending_refund_is_refused(self):
        """Урьдчилан 10,000₮ бүртгэсэн байхад зарлагын мөрөөс 12,000₮ шинэ буцаалт үүсгэвэл давхар хасна — хориглоно."""
        reg = self.registration(members=3, fee=10000)
        self.statement((40000, 0, reg.payment_code), (0, 12000, "refund 12k"), (0, 10000, "refund 10k"))
        self.staff.post(f"{API}/refunds/", {"code": reg.payment_code, "amount": 10000, "reason": "илүү"}, format="json")
        out12 = self.txn("refund 12k")
        r = self.staff.post(f"{API}/transactions/{out12.id}/refund/", {"code": reg.payment_code, "reason": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Refund.objects.count(), 1)
        out10 = self.txn("refund 10k")
        p = self.staff.get(f"{API}/refunds/preview/", {"code": reg.payment_code, "amount": 10000, "link": 1}).json()
        self.assertEqual((p["links_pending"], p["will_cancel"], p["will_unpay"]), (True, False, False))
        r = self.staff.post(f"{API}/transactions/{out10.id}/refund/", {"code": reg.payment_code, "reason": "x"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Refund.objects.get().transaction_id, out10.id)

    def test_ticket_full_refund_still_cancels_order(self):
        order = self.order()
        self.statement((30000, 0, order.payment_code))
        self.staff.post(f"{API}/refunds/", {"code": order.payment_code, "amount": 30000, "reason": "буцаасан"}, format="json")
        order.refresh_from_db()
        self.assertEqual((order.status, order.ticket.status), ("cancelled", Ticket.Status.CANCELLED))
