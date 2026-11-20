from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.events.models import Event
from apps.payments.models import BankTransaction, Expense
from apps.tickets.models import TicketOrder, TicketType
from apps.tickets.services import create_order

from .statement_factory import ACCOUNT, make_statement

ADMIN = "/xmas2026/django-admin"


@override_settings(PAYMENT_ACCOUNT_NUMBER=ACCOUNT)
class AdminSmokeTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin@gmail.com", "99990000", "Str0ng-pass!")
        self.client.force_login(self.admin)
        event = Event.objects.get(slug="xmas2026")
        tt = TicketType.objects.create(event=event, name="VIP", price=10000, sales_limit=5,
                                       sales_end=timezone.now() + timedelta(days=5))
        buyer = User.objects.create_user("a@gmail.com", "99112233", "Str0ng-pass!")
        self.order = create_order(ticket_type_id=tt.id, quantity=1, user=buyer)

    def upload(self, data, name="s.xlsx"):
        return self.client.post(f"{ADMIN}/payments/bankstatement/add/",
                                {"file": SimpleUploadedFile(name, data)}, follow=True)

    def test_upload_and_manual_match_via_admin(self):
        rows = [("2026-12-01 10:00:00", 10000, 0, "", "kod buruu"), ("2026-12-01 11:00:00", 0, 500, "", "Fees")]
        # Ижил файлыг (ижил bytes) хоёр удаа — make_statement-ийг дахин дуудвал xlsx-ийн үүсгэсэн цаг
        # өөрчлөгдөж hash өөр болох тул нэг удаа үүсгэнэ.
        data = make_statement(rows)
        r = self.upload(data)
        self.assertContains(r, "Шинэ 2 гүйлгээ")
        r = self.upload(data)
        self.assertContains(r, "өмнө нь импортолсон")
        bad = self.upload(make_statement(rows, closing="1.00"))
        self.assertContains(bad, "таарахгүй")

        txn = BankTransaction.objects.get(direction="in")
        url = f"{ADMIN}/payments/banktransaction/{txn.pk}/change/"
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"status": "unmatched", "review_note": "", "assign_code": self.order.payment_code})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "paid")

        for path in ["payments/bankstatement/", "payments/banktransaction/", "payments/payment/", "payments/expense/",
                     "tickets/ticketorder/", "tickets/ticket/", "tickets/tickettype/", "contest/contestregistration/",
                     "events/event/", "accounts/user/", "accounts/user/add/", "payments/bankstatement/add/",
                     f"payments/banktransaction/{txn.pk}/change/",
                     f"payments/expense/{Expense.objects.get().pk}/change/",
                     f"tickets/ticketorder/{self.order.pk}/change/"]:
            self.assertEqual(self.client.get(f"{ADMIN}/{path}").status_code, 200, path)
