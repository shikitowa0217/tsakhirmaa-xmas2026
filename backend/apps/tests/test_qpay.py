"""QPay: нэхэмжлэх, callback, worker-ийн баталгаажуулалт, хуулгатай давхар тооцохгүй байх, token шинэчлэх."""

import json
import time
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contest.models import Contest, ContestRegistration
from apps.events.models import Event
from apps.payments import qpay
from apps.payments.models import BankTransaction, Payment, QPayInvoice, QPayTransaction
from apps.payments.qpay_services import (
    MAX_ATTEMPTS, attach_reviewed, process_cancellations, process_checks, surcharge_for,
)
from apps.payments.services import categorize_income, create_refund, import_statement
from apps.payments.statement_parser import parse_statement
from apps.tickets.models import Ticket, TicketType
from apps.tickets.services import cancel_order, check_in, create_order, mark_order_paid, reactivate_order

from .statement_factory import ACCOUNT, make_statement

API = "/xmas2026/api"
QPAY = {
    "QPAY_BASE_URL": "https://qpay.test", "QPAY_USERNAME": "user", "QPAY_PASSWORD": "secret",
    "QPAY_INVOICE_CODE": "TEST_INVOICE", "PAYMENT_ACCOUNT_NUMBER": ACCOUNT,
}


class FakeQPay:
    """qpay._send-ийг орлоно: баримтын хариуны бүтцээр хариулна."""

    def __init__(self):
        self.calls, self.payments, self.failure, self.invoices = [], {}, None, 0

    def __call__(self, method, path, authorization, body=None):
        self.calls.append((method, path, body))
        if path == "/v2/auth/token":
            return {"access_token": "t", "expires_in": time.time() + 3600}
        if self.failure:
            raise self.failure
        if (method, path) == ("POST", "/v2/invoice"):
            self.invoices += 1
            return {
                "invoice_id": f"inv-{self.invoices}", "qr_text": "0002", "qr_image": "aW1n",
                "qPay_shortUrl": "https://s.qpay.mn/x",
                "urls": [{"name": "Khan bank", "description": "Хаан банк", "logo": "https://qpay.mn/k.png", "link": "khanbank://q"}],
            }
        if path == "/v2/payment/check":
            rows = [{"payment_id": k} for k, p in self.payments.items() if p["object_id"] == body["object_id"]]
            return {"count": len(rows), "rows": rows}
        if method == "GET":
            return self.payments[path.rsplit("/", 1)[1]]
        return {}

    def pay(self, invoice, payment_id="p1", amount="30300.00", fee="303.00", status="PAID", at=None):
        self.payments[payment_id] = {
            "payment_id": payment_id, "payment_status": status, "payment_amount": amount, "payment_fee": fee,
            "payment_currency": "MNT", "payment_date": (at or timezone.now()).isoformat(), "object_id": invoice.invoice_id,
        }

    def count(self, method, path):
        return sum(c[:2] == (method, path) for c in self.calls)


@override_settings(**QPAY)
class QPayTestCase(TestCase):
    """Хуурамч QPay, хэрэглэгч, хуулга импортлох туслахууд."""

    def setUp(self):
        self.qpay = FakeQPay()
        patcher = patch.object(qpay, "_send", self.qpay)
        patcher.start()
        self.addCleanup(patcher.stop)
        qpay.forget_token()
        self.addCleanup(qpay.forget_token)
        self.user = User.objects.create_user("buyer@gmail.com", "99110001", "Str0ng-pass!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    # ---------- туслах ----------
    def callback(self, invoice):
        r = APIClient().post(f"{API}/payments/qpay/callback/{invoice.callback_token}/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.content)

    def import_income(self, amount, description):
        now = timezone.localtime()
        data = make_statement(
            [(now.strftime("%Y-%m-%d %H:%M:%S"), amount, 0, "", description)],
            period=f"{now:%Y.%m.%d}-{now - timedelta(days=1):%Y.%m.%d}",
        )
        import_statement(parse_statement(data, ACCOUNT), file_name="s.xlsx")
        return BankTransaction.objects.get(description=description)

    def staff_client(self):
        staff = APIClient()
        staff.force_authenticate(User.objects.create_user("s@gmail.com", "99110009", "Str0ng-pass!", is_staff=True))
        return staff


class QPayFlowTests(QPayTestCase):
    def setUp(self):
        super().setUp()
        self.ticket_type = TicketType.objects.create(
            event=Event.objects.get(slug="xmas2026"), name="Энгийн", price=30000, sales_limit=5,
            sales_end=timezone.now() + timedelta(days=5),
        )
        self.order = create_order(ticket_type_id=self.ticket_type.id, quantity=1, user=self.user)

    def open_invoice(self):
        r = self.client.post(f"{API}/payments/qpay/orders/{self.order.payment_code}/")
        self.assertEqual(r.status_code, 200, r.content)
        return QPayInvoice.objects.latest("id")

    def pay(self, invoice, **payment):
        self.qpay.pay(invoice, **payment)
        self.callback(invoice)
        process_checks()
        self.order.refresh_from_db()

    # ---------- нэхэмжлэх ----------
    def test_invoice_is_created_once_and_reused(self):
        first, second = self.open_invoice(), self.open_invoice()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(self.qpay.count("POST", "/v2/invoice"), 1)

    def test_invoice_request_matches_documented_fields(self):
        invoice = self.open_invoice()
        body = next(c[2] for c in self.qpay.calls if c[1] == "/v2/invoice")
        self.assertEqual((body["invoice_code"], body["amount"]), ("TEST_INVOICE", 30300))
        self.assertTrue(body["sender_invoice_no"].isalnum())
        self.assertTrue(body["callback_url"].endswith(f"/payments/qpay/callback/{invoice.callback_token}/"))
        self.assertLessEqual(len(body["callback_url"]), 255)

    def test_other_users_order_is_not_payable(self):
        stranger = APIClient()
        stranger.force_authenticate(User.objects.create_user("x@gmail.com", "99110002", "Str0ng-pass!"))
        r = stranger.post(f"{API}/payments/qpay/orders/{self.order.payment_code}/")
        self.assertEqual(r.status_code, 400)

    def test_qpay_outage_keeps_order_payable_by_transfer(self):
        self.qpay.failure = qpay.QPayError("down", 500)
        r = self.client.post(f"{API}/payments/qpay/orders/{self.order.payment_code}/")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Дансаар", str(r.json()["detail"]))

    @override_settings(QPAY_USERNAME="")
    def test_hidden_when_not_configured(self):
        self.assertFalse(self.client.get(f"{API}/tickets/my/").json()[0]["payment"]["qpay"])

    # ---------- баталгаажуулалт ----------
    def test_verified_payment_issues_ticket(self):
        self.pay(self.open_invoice())
        self.assertEqual((self.order.status, self.order.ticket.status), ("paid", Ticket.Status.ACTIVE))
        self.assertEqual(Payment.objects.get().method, Payment.Method.QPAY)

    def test_callback_alone_does_not_confirm_payment(self):
        invoice = self.open_invoice()
        self.callback(invoice)
        process_checks()
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "pending")

    def test_unpaid_status_does_not_confirm_payment(self):
        self.pay(self.open_invoice(), status="FAILED")
        self.assertEqual(self.order.status, "pending")

    def test_underpayment_does_not_issue_ticket(self):
        self.pay(self.open_invoice(), amount="100.00", fee="0")
        self.assertEqual(self.order.status, "pending")

    def test_surcharge_is_shown_and_not_treated_as_overpayment(self):
        invoice = self.open_invoice()
        r = self.client.post(f"{API}/payments/qpay/orders/{self.order.payment_code}/").json()
        self.assertEqual((r["amount"], r["surcharge"]), ("30300.00", "300.00"))
        self.pay(invoice)
        self.assertEqual((self.order.paid_amount, QPayTransaction.objects.get().review_note), (30000, ""))

    def test_surcharge_rounds_up_to_whole_tugrik(self):
        self.assertEqual([surcharge_for(a) for a in (10, 100, 25050)], [1, 1, 251])

    @override_settings(QPAY_SURCHARGE_PERCENT=Decimal(0))
    def test_surcharge_can_be_turned_off(self):
        self.assertEqual(self.open_invoice().amount, 30000)

    def test_unknown_callback_token_is_404(self):
        self.assertEqual(APIClient().post(f"{API}/payments/qpay/callback/nope/").status_code, 404)

    def test_repeated_callback_counts_payment_once(self):
        invoice = self.open_invoice()
        self.pay(invoice)
        QPayInvoice.objects.update(status=QPayInvoice.Status.OPEN)
        self.pay(invoice)
        self.assertEqual((Payment.objects.count(), self.order.paid_amount), (1, 30000))

    def test_qpay_is_not_asked_without_callback(self):
        self.open_invoice()
        process_checks()
        self.assertEqual(self.qpay.count("POST", "/v2/payment/check"), 0)

    def test_check_retries_after_error_then_gives_up(self):
        invoice = self.open_invoice()
        self.callback(invoice)
        self.qpay.failure = qpay.QPayError("down", 500)
        for _ in range(MAX_ATTEMPTS):
            QPayInvoice.objects.filter(check_due_at__isnull=False).update(check_due_at=timezone.now())
            process_checks()
        invoice.refresh_from_db()
        self.assertEqual((invoice.check_attempts, invoice.check_due_at), (MAX_ATTEMPTS, None))

    # ---------- цуцлагдсан / давхар ----------
    def test_cancelled_order_closes_invoice(self):
        invoice = self.open_invoice()
        cancel_order(self.order)
        process_cancellations()
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, QPayInvoice.Status.CANCELLED)
        self.assertEqual(self.qpay.count("DELETE", "/v2/invoice/inv-1"), 1)

    def test_payment_made_in_time_restores_expired_order(self):
        invoice = self.open_invoice()
        type(self.order).objects.update(status="cancelled", expired=True)
        self.pay(invoice)
        self.assertEqual(self.order.status, "paid")

    def test_payment_for_cancelled_order_waits_for_admin(self):
        invoice = self.open_invoice()
        cancel_order(self.order)
        self.pay(invoice)
        txn = QPayTransaction.objects.get()
        self.assertEqual((self.order.status, txn.needs_review, Payment.objects.count()), ("cancelled", True, 0))
        with self.assertRaises(ValueError):
            attach_reviewed(txn, self.user)
        reactivate_order(self.order)
        attach_reviewed(txn, self.user)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "paid")

    def test_payment_for_already_paid_order_waits_for_admin(self):
        invoice = self.open_invoice()
        mark_order_paid(self.order)
        self.pay(invoice)
        self.assertTrue(QPayTransaction.objects.get().needs_review)

    # ---------- банкны хуулга, санхүү ----------
    def test_bank_settlement_is_not_counted_twice(self):
        self.pay(self.open_invoice())
        txn = self.import_income(29997, f"QPAY {self.order.payment_code}")
        self.assertEqual((txn.status, txn.qpay_transaction.payment_id), ("qpay", "p1"))
        self.assertEqual(self.order.paid_amount, 30000)

    def deposit(self, invoice, amount=29997, charge="303.00"):
        """Хуулгад бодитоор орж ирдэг хэлбэр."""
        return self.import_income(amount, f"qpay 689349324036269, {invoice.number}, CHARGE: {charge} ₮")

    def test_qpay_statement_row_records_charge_as_bank_fee(self):
        invoice = self.open_invoice()
        self.pay(invoice)
        txn = self.deposit(invoice)
        self.assertEqual((txn.status, txn.withheld_fee, txn.review_note), ("qpay", 303, ""))
        self.assertEqual(txn.qpay_transaction.payment_id, "p1")
        staff = self.staff_client()
        finance = staff.get(f"{API}/admin/finance/").json()
        self.assertEqual(finance["qpay_deposits"], {"total": 30300, "count": 1})
        self.assertEqual([(e["key"], e["total"]) for e in finance["expense"]], [("bank_fee", 303)])
        # Цэвэр дүн = дансанд бодитоор орсон мөнгө.
        self.assertEqual((finance["income_total"], finance["net"]), (30300, 29997))
        dashboard = staff.get(f"{API}/admin/dashboard/").json()
        self.assertEqual((dashboard["revenue"]["total"], dashboard["expenses"]["total"]), (30300, 303))
        for query in ("kind=qpay", "direction=out&category=bank_fee"):
            self.assertEqual(staff.get(f"{API}/admin/transactions/?{query}").json()["count"], 1, query)
        self.assertIn("303.00,Банкны шимтгэл", staff.get(f"{API}/admin/expenses/export/").content.decode())

    def test_charge_with_thousand_separator(self):
        invoice = self.open_invoice()
        self.pay(invoice)
        self.assertEqual(self.deposit(invoice, charge="1,303.50").withheld_fee, Decimal("1303.50"))

    def test_qpay_row_without_known_invoice_is_noted(self):
        txn = self.import_income(5000, "QPay 123456789012345, ZZZZ2ZZZZZ, CHARGE: 50.00 ₮")
        self.assertEqual((txn.status, txn.withheld_fee), ("qpay", 50))
        self.assertIn("олдсонгүй", txn.review_note)

    def test_second_deposit_for_same_payment_is_reviewed(self):
        invoice = self.open_invoice()
        self.pay(invoice)
        self.deposit(invoice)
        self.assertEqual(self.import_income(29997, f"qpay 1, {invoice.number}, CHARGE: 303.00 ₮").status, "review")

    def test_qpay_only_counts_at_the_start_of_description(self):
        self.assertEqual(self.import_income(5000, "зээл qpay").status, "unmatched")

    def test_qpay_row_of_invoice_without_recorded_payment_is_reviewed(self):
        txn = self.deposit(self.open_invoice())
        self.order.refresh_from_db()
        self.assertEqual((txn.status, self.order.status), ("review", "pending"))
        self.assertIn(self.order.payment_code, txn.review_note)

    def test_admin_can_move_row_to_and_from_qpay_category(self):
        txn = self.import_income(5000, "QP settlement")
        self.assertEqual(categorize_income(txn, "qpay"), "qpay")
        self.assertEqual(categorize_income(txn, ""), "unmatched")

    def test_full_amount_transfer_after_qpay_is_reviewed_as_double_payment(self):
        self.pay(self.open_invoice())
        self.assertEqual(self.import_income(30000, self.order.payment_code).status, "review")

    def test_admin_reports_include_qpay_income_before_statement(self):
        self.pay(self.open_invoice())
        staff = self.staff_client()
        finance = staff.get(f"{API}/admin/finance/").json()
        self.assertEqual((finance["income_total"], finance["expense_total"]), (30300, 0))
        dashboard = staff.get(f"{API}/admin/dashboard/").json()
        self.assertEqual((dashboard["series"][-1]["ticket"], dashboard["expenses"]["total"]), (30000, 0))
        payment = staff.get(f"{API}/admin/orders/").json()["results"][0]["payments"][0]
        self.assertEqual((payment["method"], payment["amount"]), ("QPay", 30000))

    def test_ticket_works_again_after_refund_reactivation_and_new_payment(self):
        self.pay(self.open_invoice())
        Ticket.objects.update(email_sent_at=timezone.now())
        create_refund(self.order.payment_code, amount=30000, reason="буцаалт")
        self.order.refresh_from_db()
        reactivate_order(self.order)
        self.pay(self.open_invoice(), payment_id="p2")
        ticket = Ticket.objects.get(order=self.order)
        self.assertEqual((self.order.status, ticket.status, ticket.email_sent_at), ("paid", Ticket.Status.ACTIVE, None))
        self.assertEqual(check_in(ticket.qr_token).status, Ticket.Status.USED)


class OptcgQPayTests(QPayTestCase):
    """OPTCG тэмцээний хураамжийг QPay-ээр төлөх."""

    MINE = f"{API}/optcg/registration/"

    def setUp(self):
        super().setUp()
        Contest.objects.filter(slug="optcg").update(registration_open=True, max_teams=5, fee=25000)
        body = {"team_name": "Луффи", "contact_email": "p@gmail.com", "contact_phone": "99110001"}
        self.assertTrue(self.client.post(self.MINE, body, format="json").json()["qpay"])
        self.reg = ContestRegistration.objects.get(contest__slug="optcg")

    def open_invoice(self):
        r = self.client.post(f"{API}/payments/qpay/orders/{self.reg.payment_code}/")
        self.assertEqual(r.status_code, 200, r.content)
        return self.reg.qpay_invoices.latest("id")

    def pay(self, invoice, amount="25250.00", fee="252.50", **payment):
        self.qpay.pay(invoice, amount=amount, fee=fee, **payment)
        self.callback(invoice)
        process_checks()
        self.reg = ContestRegistration.objects.get(pk=self.reg.pk)

    def test_paid_fee_confirms_registration(self):
        invoice = self.open_invoice()
        self.assertEqual((invoice.amount, invoice.surcharge), (25250, 250))
        self.pay(invoice)
        self.assertEqual((self.reg.status, self.reg.paid_amount), ("paid", 25000))
        self.assertEqual(Payment.objects.get().kind, Payment.Kind.CONTEST)
        data = self.client.get(self.MINE).json()["registration"]
        self.assertEqual((data["status"], data["qpay"]), ("paid", False))

    def test_only_owner_can_open_invoice(self):
        stranger = APIClient()
        stranger.force_authenticate(User.objects.create_user("x@gmail.com", "99110002", "Str0ng-pass!"))
        self.assertEqual(stranger.post(f"{API}/payments/qpay/orders/{self.reg.payment_code}/").status_code, 400)

    def test_rest_of_partly_paid_fee_gets_new_invoice(self):
        old = self.open_invoice()
        self.import_income(10000, self.reg.payment_code)
        new = self.open_invoice()
        self.assertEqual((new.amount, new.surcharge), (15150, 150))
        process_cancellations()
        old.refresh_from_db()
        self.assertEqual(old.status, QPayInvoice.Status.CANCELLED)
        self.pay(new, amount="15150.00", fee="151.50")
        self.assertEqual((self.reg.status, self.reg.paid_amount), ("paid", 25000))

    def test_paying_old_invoice_after_partial_transfer_waits_for_admin(self):
        old = self.open_invoice()
        self.import_income(10000, self.reg.payment_code)
        self.pay(old)
        self.assertEqual((self.reg.status, QPayTransaction.objects.get().needs_review), ("pending", True))

    def test_payment_for_cancelled_registration_waits_for_admin(self):
        invoice = self.open_invoice()
        ContestRegistration.objects.update(status="cancelled")
        self.pay(invoice)
        self.assertEqual((self.reg.status, QPayTransaction.objects.get().needs_review), ("cancelled", True))

    def test_cancelled_registration_closes_only_its_invoice(self):
        invoice = self.open_invoice()
        process_cancellations()
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, QPayInvoice.Status.OPEN)
        ContestRegistration.objects.update(status="cancelled")
        process_cancellations()
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, QPayInvoice.Status.CANCELLED)

    def test_statement_row_settles_fee_payment(self):
        invoice = self.open_invoice()
        self.pay(invoice)
        txn = self.import_income(24997.5, f"qpay 689349324036269, {invoice.number}, CHARGE: 252.50 ₮")
        self.assertEqual((txn.status, txn.withheld_fee, txn.qpay_transaction.invoice), ("qpay", Decimal("252.50"), invoice))


@override_settings(**QPAY)
class QPayClientTests(SimpleTestCase):
    """HTTP түвшин: token дахин ашиглах, 401 дээр нэг л удаа шинэчлэх, нууц задрахгүй байх."""

    def setUp(self):
        qpay.forget_token()
        self.addCleanup(qpay.forget_token)

    def serve(self, *responses):
        """responses: dict (амжилттай) эсвэл HTTP алдааны код."""
        def respond(request, timeout):
            self.requests.append(request)
            response = responses[len(self.requests) - 1]
            if isinstance(response, int):
                raise HTTPError(request.full_url, response, "", {}, BytesIO(b'{"message": "UNAUTHORIZED_ERROR"}'))
            return BytesIO(json.dumps(response).encode())

        self.requests = []
        patcher = patch.object(qpay, "urlopen", respond)
        patcher.start()
        self.addCleanup(patcher.stop)

    TOKEN = {"access_token": "abc", "expires_in": 4102444800}
    PAYMENT = {
        "object_id": "i", "payment_status": "PAID", "payment_amount": "100.00", "payment_fee": "1.00",
        "payment_currency": "MNT", "payment_date": "2022-03-11T05:57:47.336Z",
    }

    def test_token_is_reused(self):
        self.serve(self.TOKEN, {}, {})
        qpay.cancel_invoice("a")
        qpay.cancel_invoice("b")
        self.assertEqual([r.method for r in self.requests], ["POST", "DELETE", "DELETE"])

    def test_rejected_token_is_renewed_once(self):
        self.serve(self.TOKEN, 401, self.TOKEN, 401)
        with self.assertRaises(qpay.QPayError) as raised:
            qpay.cancel_invoice("a")
        self.assertEqual(len(self.requests), 4)
        self.assertNotIn("abc", str(raised.exception))

    def test_documented_payment_response_is_parsed(self):
        self.serve(self.TOKEN, {"count": 1, "rows": [{"payment_id": "77"}]}, self.PAYMENT)
        payment, = qpay.payments_of_invoice("i")
        self.assertEqual((payment.amount, payment.fee, payment.is_paid), (Decimal("100.00"), Decimal("1.00"), True))
        self.assertEqual(payment.paid_at.year, 2022)
