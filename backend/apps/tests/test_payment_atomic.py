"""auto_match / categorize_income нь transaction-гүй дуудлагаас ч ажиллах ёстой (regression).

find_target нь select_for_update ашигладаг. Postgres дээр transaction-гүй дуудвал
TransactionManagementError → админы «дахин тулгах», «— Ангилаагүй —», admin-ий «Кодоор дахин
автоматаар тулгах» 500 өгч байсан. TestCase бүх тестийг transaction-д ороодог, SQLite нь
FOR UPDATE-ийг тоодоггүй тул энд TransactionTestCase ашиглаж, find_target-ийг transaction дотор
дуудагдаж буй эсэхийг шалгагчаар ороож Postgres-ийн зан төлөвийг дуурайна.
"""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.db import transaction
from django.db.transaction import TransactionManagementError
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contest.models import Contest, ContestRegistration
from apps.events.models import Event
from apps.payments import services
from apps.payments.models import BankStatement, BankTransaction, TxnStatus
from apps.tickets.models import TicketOrder, TicketType
from apps.tickets.services import create_order

API = "/xmas2026/api/admin"
_real_find_target = services.find_target


def _guarded_find_target(code):
    """Postgres шиг: select_for_update-ийг transaction-гүй ажиллуулбал алдаа."""
    if not transaction.get_connection().in_atomic_block:
        raise TransactionManagementError("select_for_update cannot be used outside of a transaction.")
    return _real_find_target(code)


@mock.patch("apps.payments.services.find_target", _guarded_find_target)
class AutoMatchOutsideTransactionTests(TransactionTestCase):
    # Migration-оор үүссэн өгөгдлийг (Event, тэмцээн) тест бүрийн дараа сэргээнэ.
    serialized_rollback = True

    def setUp(self):
        self.staff = User.objects.create_user("staff@gmail.com", "99990001", "Str0ng-pass!", is_staff=True, is_superuser=True)
        self.client = APIClient()
        self.client.force_authenticate(self.staff)
        event = Event.objects.get(slug="xmas2026")
        tt = TicketType.objects.create(
            event=event, name="Энгийн", price=30000, sales_limit=10, sales_end=timezone.now() + timedelta(days=5),
        )
        buyer = User.objects.create_user("a@gmail.com", "99112233", "Str0ng-pass!")
        self.order = create_order(ticket_type_id=tt.id, quantity=1, user=buyer)
        self.statement = BankStatement.objects.create(
            file_name="s.xlsx", file_sha256="0" * 64, account_number="4005937721",
            period_start=timezone.localdate(), period_end=timezone.localdate(),
            opening_balance=0, closing_balance=0, total_credit=0, total_debit=0,
            rows_total=0, rows_new=0, rows_duplicate=0,
        )
        self.n = 0

    def txn(self, description, amount=30000, **kw):
        self.n += 1
        return BankTransaction.objects.create(
            statement=self.statement, row_number=self.n, account_number="4005937721", posted_at=timezone.now(),
            direction="in", amount=Decimal(amount), balance=Decimal(amount), description=description,
            fingerprint=f"fp{self.n}", status=kw.pop("status", TxnStatus.UNMATCHED), **kw,
        )

    def test_guard_reproduces_postgres_error(self):
        with self.assertRaises(TransactionManagementError):
            services.find_target(self.order.payment_code)

    def test_staff_rematch(self):
        txn = self.txn(f"tasalbar {self.order.payment_code}")
        r = self.client.post(f"{API}/transactions/{txn.id}/rematch/")
        self.assertEqual(r.status_code, 200, r.content)
        txn.refresh_from_db()
        self.assertEqual(txn.status, TxnStatus.MATCHED)
        self.assertEqual(TicketOrder.objects.get(pk=self.order.pk).status, "paid")

    def test_staff_uncategorize_rematches(self):
        contest = Contest.objects.get(slug="cosplay")
        reg = ContestRegistration.objects.create(
            contest=contest, team_name="Snow", contact_email="t@gmail.com", contact_phone="88112233",
            member_count=3, fee_per_member=10000, amount_due=30000,
        )
        txn = self.txn(reg.payment_code, status=TxnStatus.OTHER_INCOME, income_category="sponsor")
        r = self.client.post(f"{API}/transactions/{txn.id}/categorize/", {"category": ""}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        txn.refresh_from_db()
        self.assertEqual((txn.status, txn.income_category), (TxnStatus.MATCHED, ""))
        self.assertEqual(ContestRegistration.objects.get(pk=reg.pk).status, "paid")

    def test_django_admin_rerun_auto_match_action(self):
        txn = self.txn(self.order.payment_code)
        self.client.logout()
        from django.test import Client

        admin = Client()
        admin.force_login(self.staff)
        r = admin.post(
            reverse("admin:payments_banktransaction_changelist"),
            {"action": "rerun_auto_match", "_selected_action": [txn.pk]},
        )
        self.assertEqual(r.status_code, 302)
        txn.refresh_from_db()
        self.assertEqual(txn.status, TxnStatus.MATCHED)

    def test_uncategorize_is_atomic(self):
        """Дахин тулгах үед алдаа гарвал ангиллыг арилгасан нь хадгалагдахгүй."""
        txn = self.txn("kod alga", status=TxnStatus.OTHER_INCOME, income_category="sponsor")
        with mock.patch("apps.payments.services.auto_match", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                services.categorize_income(txn, "")
        txn.refresh_from_db()
        self.assertEqual((txn.status, txn.income_category), (TxnStatus.OTHER_INCOME, "sponsor"))
