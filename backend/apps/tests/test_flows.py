from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.codes import find_payment_codes
from apps.contest.models import Contest, ContestRegistration
from apps.events.models import Event
from apps.payments.models import BankTransaction, Expense, ExpenseCategory, TxnStatus
from apps.payments.services import import_statement, manual_match
from apps.payments.statement_parser import StatementError, parse_statement
from apps.tickets.emails import send_pending_ticket_emails
from apps.tickets.models import Ticket, TicketOrder, TicketType

from .statement_factory import ACCOUNT, make_statement

API = "/xmas2026/api"


class BaseCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.event = Event.objects.get(slug="xmas2026")
        self.cosplay = Contest.objects.get(event=self.event, slug="cosplay")
        # Огнооноос хамаарахгүй байхаар хугацаа болон багийн хязгаарыг тестэд чөлөөлнө.
        Contest.objects.filter(pk=self.cosplay.pk).update(
            fee=50000, registration_open=True, registration_deadline=None,
            materials_deadline=timezone.now() + timedelta(days=30), max_teams=None,
        )
        self.ticket_type = TicketType.objects.create(
            event=self.event, name="Энгийн", price=30000, sales_limit=3,
            sales_end=timezone.now() + timedelta(days=30),
        )

    def buyer(self, email="guest@gmail.com", phone="99112233"):
        user = User.objects.filter(email=email).first()
        return user or User.objects.create_user(email, phone, "Str0ng-pass!")

    def guest_order(self, quantity=1, email="guest@gmail.com", phone="99112233"):
        """Нэвтэрсэн худалдан авагчийн захиалга (тасалбарыг зөвхөн нэвтэрсэн хэрэглэгч захиална)."""
        client = APIClient()
        client.force_authenticate(self.buyer(email, phone))
        r = client.post(f"{API}/tickets/orders/", {"ticket_type": self.ticket_type.id, "quantity": quantity}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def contest(self, count=3, members=None, slug="cosplay"):
        if not hasattr(self, "contestant"):
            self.contestant = User.objects.create_user("cosplayer@gmail.com", "88001122", "Str0ng-pass!")
        self.client.force_authenticate(self.contestant)
        members = members or [{"name": f"Гишүүн{i}", "character": f"Дүр{i}", "fandom": "Naruto"} for i in range(count)]
        return self.client.post(f"{API}/contest/{slug}/registrations/", {
            "team_name": "Snow Team", "contact_email": "team@gmail.com", "contact_phone": "88112233",
            "member_count": count, "members": members,
        }, format="json")


class AuthTests(BaseCase):
    def test_login_with_email_or_phone(self):
        User.objects.create_user("user@gmail.com", "99001122", "Str0ng-pass!", full_name="Бат")
        for ident in ("user@gmail.com", "USER@gmail.com", "9900-1122"):
            r = self.client.post(f"{API}/auth/login/", {"identifier": ident, "password": "Str0ng-pass!"}, format="json")
            self.assertEqual(r.status_code, 200, ident)
        r = self.client.post(f"{API}/auth/login/", {"identifier": "99001122", "password": "wrong"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_phone_formats(self):
        from apps.accounts.validators import normalize_phone, validate_phone
        from django.core.exceptions import ValidationError

        for raw, expected in [("55112233", "55112233"), ("+976 9911-2233", "99112233"), ("９９１１２２３３", "99112233")]:
            self.assertEqual(normalize_phone(raw), expected)
            validate_phone(raw)
        for bad in ["9911223", "991122334", "abc"]:
            with self.assertRaises(ValidationError):
                validate_phone(bad)

    def test_logged_in_order_uses_account_contacts(self):
        user = User.objects.create_user("me@gmail.com", "95551234", "Str0ng-pass!")
        self.client.force_authenticate(user)
        r = self.client.post(f"{API}/tickets/orders/", {"ticket_type": self.ticket_type.id, "quantity": 1}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        order = TicketOrder.objects.get()
        self.assertEqual((order.user, order.phone, order.email), (user, "95551234", "me@gmail.com"))
        self.assertFalse(Ticket.objects.exists())  # тасалбар төлбөр баталгаажсаны дараа үүснэ


class TicketTests(BaseCase):
    def test_anonymous_cannot_order(self):
        r = self.client.post(f"{API}/tickets/orders/", {
            "ticket_type": self.ticket_type.id, "quantity": 1, "phone": "99112233", "email": "a@b.mn",
        }, format="json")
        self.assertEqual(r.status_code, 401)
        self.assertFalse(TicketOrder.objects.exists())

    def test_guest_order_is_pending_with_six_char_payment_code(self):
        data = self.guest_order(2)
        self.assertEqual(data["amount_due"], 60000)
        code = data["payment_code"]
        self.assertRegex(code, r"^[A-Z2-9]{6}$")
        self.assertTrue(any(c.isdigit() for c in code) and any(c.isalpha() for c in code))
        self.assertEqual(data["payment"]["description"], code)
        self.assertIsNone(data["ticket"])  # тасалбар төлбөрийн дараа
        order = TicketOrder.objects.get()
        self.assertEqual((order.status, order.phone, order.email, order.quantity), ("pending", "99112233", "guest@gmail.com", 2))
        self.assertEqual(order.user, self.buyer())
        self.assertFalse(Ticket.objects.exists())

    def test_sales_limit_and_end_date(self):
        self.guest_order(3)
        other = APIClient()
        other.force_authenticate(self.buyer("other@gmail.com", "99113344"))
        r = other.post(f"{API}/tickets/orders/", {"ticket_type": self.ticket_type.id, "quantity": 1}, format="json")
        self.assertEqual(r.status_code, 400)
        TicketType.objects.filter(pk=self.ticket_type.pk).update(sales_end=timezone.now() - timedelta(minutes=1), sales_limit=10)
        r = other.post(f"{API}/tickets/orders/", {"ticket_type": self.ticket_type.id, "quantity": 1}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_expired_pending_orders_are_cancelled_and_release_stock(self):
        first = self.guest_order(3)  # хязгаар 3 — дүүрсэн
        TicketOrder.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.guest_order(1, "other@gmail.com", "99113344")  # хугацаа дууссан захиалга цуцлагдаж, зай гарна
        self.assertEqual(TicketOrder.objects.get(payment_code=first["payment_code"]).status, "cancelled")
        self.assertEqual(TicketOrder.objects.filter(status="pending").get().quantity, 1)

    def test_one_pending_order_per_user_and_self_cancel(self):
        first = self.guest_order(1)
        me = APIClient()
        me.force_authenticate(self.buyer())
        r = me.post(f"{API}/tickets/orders/", {"ticket_type": self.ticket_type.id, "quantity": 1}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn(first["payment_code"], str(r.json()))
        # «Миний тасалбар»-т төлбөр хүлээгдэж буй захиалга харагдана, цуцалж болно.
        mine = me.get(f"{API}/tickets/my/").json()
        self.assertEqual([(o["status"], o["can_cancel"]) for o in mine], [("pending", True)])
        r = me.post(f"{API}/tickets/my/{first['payment_code']}/cancel/")
        self.assertEqual((r.status_code, r.json()["status"]), (200, "cancelled"))
        # Бусдын захиалгыг цуцалж чадахгүй.
        second = self.guest_order(1)
        stranger = APIClient()
        stranger.force_authenticate(self.buyer("x@gmail.com", "99117788"))
        self.assertEqual(stranger.post(f"{API}/tickets/my/{second['payment_code']}/cancel/").status_code, 400)

    def test_order_ttl_is_twelve_hours(self):
        data = self.guest_order(1)
        order = TicketOrder.objects.get(payment_code=data["payment_code"])
        self.assertAlmostEqual((order.expires_at - order.created_at).total_seconds(), 12 * 3600, delta=5)


class ContestTests(BaseCase):
    def test_registration_requires_login(self):
        r = APIClient().post(f"{API}/contest/cosplay/registrations/", {}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_registration_and_duration(self):
        r = self.contest(4)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual((d["performance_seconds"], d["performance_label"]), (180, "3 мин"))
        self.assertRegex(d["payment_code"], r"^C[A-Z2-9]{6}$")
        # Хураамж = гишүүний хураамж × гишүүдийн тоо; бүртгүүлэхэд төлбөр шаардахгүй (pending).
        self.assertEqual((d["fee_per_member"], d["amount_due"], d["status"]), (50000, 200000, "pending"))
        self.assertNotIn("payment_code", d["members"][0])  # гишүүн тус бүрийн код байхгүй, багт нэг код
        self.assertEqual(d["materials"]["status"], "none")

    def test_member_count_must_match(self):
        self.assertEqual(self.contest(5, members=[{"name": "a", "character": "b", "fandom": "c"}] * 3).status_code, 400)
        # Удирдамжийн дагуу дээд тал нь 7 гишүүн.
        self.assertEqual(self.contest(7, members=[{"name": "a", "character": "b", "fandom": "c"}] * 9).status_code, 400)
        self.assertEqual(self.contest(7, members=[{"name": f"g{i}", "character": f"x{i}", "fandom": "c"} for i in range(7)]).status_code, 201)

    def test_only_cosplay_contest_takes_registrations(self):
        # Өөр тэмцээн косплей маягттай, нээлттэй байсан ч сайтаар шинэ бүртгэл авахгүй.
        other = Contest.objects.create(event=self.event, name="Өөр тэмцээн", slug="other",
                                       form_type="cosplay_team", fee=20000, registration_open=True)
        r = self.contest(3, slug="other")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(ContestRegistration.objects.filter(contest=other).exists())
        # Косплей тэмцээний бүртгэл хэвийн.
        r = self.contest(3)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["amount_due"], 150000)
        contests = self.client.get(f"{API}/event/").json()["contests"]
        self.assertEqual([(c["slug"], c["has_registration"], c["is_accepting"]) for c in contests],
                         [("cosplay", True, True), ("other", False, False)])

    def test_old_registration_of_other_contest_is_kept(self):
        # Өмнө нь өөр тэмцээнд үүссэн бүртгэл алга болохгүй — эзэмшигч, самбарт харагдсаар байна.
        other = Contest.objects.create(event=self.event, name="Өөр тэмцээн", slug="other",
                                       form_type="cosplay_team", fee=20000, registration_open=True)
        reg_id = self.contest(3).json()["id"]
        ContestRegistration.objects.filter(pk=reg_id).update(contest=other)
        mine = self.client.get(f"{API}/contest/my/").json()
        self.assertEqual([(r["id"], r["contest_slug"]) for r in mine], [(reg_id, "other")])
        self.client.force_authenticate(User.objects.create_user(
            "m@gmail.com", "88009900", "Str0ng-pass!", is_contest_manager=True))
        desk = self.client.get(f"{API}/contest/desk/registrations/").json()["results"]
        self.assertEqual([r["id"] for r in desk], [reg_id])

    def test_announcement_contest_has_no_site_registration(self):
        # Карт тоглоом, дууны тэмцээн: зөвхөн удирдамж зарлагдана, бүртгэл нээлттэй гэж тэмдэглэсэн ч сайтаар авахгүй.
        Contest.objects.create(event=self.event, name="Карт тоглоом", slug="cards",
                               form_type="announcement", fee=10000, registration_open=True)
        cards = next(c for c in self.client.get(f"{API}/contest/").json() if c["slug"] == "cards")
        self.assertEqual((cards["form_type"], cards["is_accepting"]), ("announcement", False))
        self.assertEqual(self.contest(3, slug="cards").status_code, 400)

    def test_duplicate_team_name_rejected(self):
        self.contest(3)
        self.contestant = User.objects.create_user("second@gmail.com", "88003344", "Str0ng-pass!")
        self.assertEqual(self.contest(3).status_code, 400)

    def test_similar_team_by_another_user_rejected(self):
        self.assertEqual(self.contest(3).status_code, 201)  # Snow Team, утас 88112233, Дүр0-2 / Naruto
        other = APIClient()
        other.force_authenticate(User.objects.create_user("o2@gmail.com", "88005566", "Str0ng-pass!"))

        def post(team, phone, members):
            return other.post(f"{API}/contest/cosplay/registrations/", {
                "team_name": team, "contact_email": "x@gmail.com", "contact_phone": phone,
                "member_count": len(members), "members": members,
            }, format="json")

        fresh = [{"name": f"Шинэ{i}", "character": f"Өөр дүр {i}", "fandom": "One Piece"} for i in range(3)]
        # Нэрийг өөр бичлэгээр
        r = post("snow-team", "99001100", fresh)
        self.assertEqual(r.status_code, 400)
        self.assertIn("Танай багийн бүртгэл", str(r.json()))
        # Ижил утас
        self.assertEqual(post("Тэс өөр", "8811 2233", fresh).status_code, 400)
        # Ижил гишүүдийн тоо + дүрүүд давхцсан
        same_roles = [{"name": f"Х{i}", "character": f"дүр{i}", "fandom": "naruto"} for i in range(3)]
        self.assertEqual(post("Өөр нэр", "99001100", same_roles).status_code, 400)
        # Үнэхээр өөр баг
        self.assertEqual(post("Moon Team", "99001100", fresh).status_code, 201)

    def test_team_limit(self):
        Contest.objects.filter(pk=self.cosplay.pk).update(max_teams=1)
        self.assertEqual(self.contest(3).status_code, 201)
        other = APIClient()
        other.force_authenticate(User.objects.create_user("o3@gmail.com", "88007788", "Str0ng-pass!"))
        r = other.post(f"{API}/contest/cosplay/registrations/", {
            "team_name": "Moon", "contact_email": "m@gmail.com", "contact_phone": "99887766", "member_count": 3,
            "members": [{"name": f"m{i}", "character": f"c{i}", "fandom": "One Piece"} for i in range(3)],
        }, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("дүүрсэн", str(r.json()))
        self.assertTrue(other.get(f"{API}/contest/").json()[0]["is_full"])

    def test_one_active_registration_per_user(self):
        self.assertEqual(self.contest(3).status_code, 201)
        r = self.client.post(f"{API}/contest/cosplay/registrations/", {
            "team_name": "Өөр баг", "contact_email": "team@gmail.com", "contact_phone": "88112233",
            "member_count": 3, "members": [{"name": "a", "character": "b", "fandom": "c"}] * 3,
        }, format="json")
        self.assertEqual(r.status_code, 400)

    def test_share_link_shows_team_and_payment_without_login(self):
        reg = self.contest(3).json()
        token = reg["share_token"]
        self.assertGreaterEqual(len(token), 20)
        r = APIClient().get(f"{API}/contest/team/{token}/")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["team_name"], "Snow Team")
        self.assertEqual(data["payment_code"], reg["payment_code"])
        self.assertEqual(len(data["members"]), 3)
        self.assertIn("account_number", data["bank"])
        # Ахлагчийн холбоо барих мэдээлэл, файлын нэр, токен ил гарахгүй.
        for key in ("contact_email", "contact_phone", "share_token", "id"):
            self.assertNotIn(key, data)
        self.assertNotIn("audio", data["materials"])
        self.assertEqual(APIClient().get(f"{API}/contest/team/wrong-token/").status_code, 404)


@override_settings(PAYMENT_ACCOUNT_NUMBER=ACCOUNT)
class StatementImportTests(BaseCase):
    def test_parse_rejects_broken_balance_chain(self):
        data = make_statement([("2026-12-01 10:00:00", 1000, 0, "", "x")], closing="999,999.00")
        with self.assertRaises(StatementError):
            parse_statement(data, ACCOUNT)

    def test_parse_rejects_wrong_account_and_totals(self):
        with self.assertRaises(StatementError):
            parse_statement(make_statement([("2026-12-01 10:00:00", 1000, 0, "", "x")], account="1111"), ACCOUNT)
        with self.assertRaises(StatementError):
            parse_statement(make_statement([("2026-12-01 10:00:00", 1000, 0, "", "x")], totals=(5, 0)), ACCOUNT)

    def test_parse_khan_specific_checks(self):
        import io

        import openpyxl

        khan = "5252355619"
        good = make_statement([("2026-12-01 10:00:00", 1000, 0, "", "a"), ("2026-12-01 11:00:00", 0, 300, "", "b")],
                              account=khan, fmt="khan")
        parsed = parse_statement(good, khan)
        self.assertEqual([r.debit for r in parsed.rows][1], 300)
        self.assertEqual(parsed.account_number, khan)
        # IBAN-аар бичсэн тохиргоо ч таарна.
        parse_statement(good, "MN46 0005 " + khan)

        def tamper(data, row, col, value):
            wb = openpyxl.load_workbook(io.BytesIO(data))
            wb.active.cell(row=row, column=col, value=value)
            buf = io.BytesIO()
            wb.save(buf)
            return buf.getvalue()

        # 4-р мөрийн эхний үлдэгдэл өмнөх мөрийн эцсийн үлдэгдэлтэй таарахгүй.
        with self.assertRaises(StatementError):
            parse_statement(tamper(good, 4, 3, 1.0), khan)
        # Дебит эерэг байж болохгүй.
        with self.assertRaises(StatementError):
            parse_statement(tamper(good, 4, 5, 300.0), khan)
        # Танигдахгүй загвар татгалзагдана.
        with self.assertRaises(StatementError):
            parse_statement(tamper(good, 1, 3, "Өөр хуулга"), khan)
        # ХХБ-ны хуулга (анхдагч) өөр дансаар бол татгалзана.
        with self.assertRaises(StatementError):
            parse_statement(make_statement([("2026-12-01 10:00:00", 1000, 0, "", "x")]), khan)

    def test_parse_rejects_out_of_period_rows(self):
        with self.assertRaises(StatementError):
            parse_statement(make_statement([("2026-11-20 10:00:00", 1000, 0, "", "x")]), ACCOUNT)

    def test_full_flow_matching_duplicates_and_expenses(self):
        order = self.guest_order(2)
        reg = self.contest(3).json()
        rows = [
            ("2026-12-01 10:00:00", 60000, 0, "MN11 БАТ", f"tasalbar {order['payment_code'].lower()}"),
            ("2026-12-01 11:00:00", 150000, 0, "MN22 ДОРЖ", f"{reg['payment_code']} 88112233"),
            ("2026-12-01 12:00:00", 20000, 0, "MN33", "код алга"),
            ("2026-12-01 13:00:00", 0, 300, "", "Банк хооронд гүйлгээний шимтгэл"),
            ("2026-12-01 13:00:00", 0, 300, "", "Банк хооронд гүйлгээний шимтгэл"),
            ("2026-12-02 09:00:00", 0, 150000, "MN44 ЗААЛ", "Заал түрээс"),
        ]
        first = make_statement(rows, period="2026.12.02-2026.12.01")
        res = import_statement(parse_statement(first, ACCOUNT), file_name="a.xlsx")
        self.assertEqual((res.new, res.matched, res.unmatched, res.expenses), (6, 2, 1, 3))

        o = TicketOrder.objects.get(payment_code=order["payment_code"])
        self.assertEqual(o.status, "paid")
        self.assertEqual((o.ticket.status, o.ticket.quantity), ("active", 2))
        self.assertRegex(o.ticket.number, r"^[A-Z2-9]{8}$")
        self.assertEqual(ContestRegistration.objects.get(payment_code=reg["payment_code"]).status, "paid")
        self.assertEqual(Expense.objects.filter(category=ExpenseCategory.BANK_FEE).count(), 2)

        # Ижил файлыг дахин оруулахыг хориглоно.
        with self.assertRaises(StatementError):
            import_statement(parse_statement(first, ACCOUNT), file_name="a.xlsx")

        # Давхцсан хугацаатай шинэ хуулга: хуучин мөрүүд алгасагдаж, зөвхөн шинэ нь орно.
        second = make_statement(rows + [("2026-12-03 09:00:00", 0, 5000, "", "Такси")], period="2026.12.03-2026.12.01")
        res2 = import_statement(parse_statement(second, ACCOUNT), file_name="b.xlsx")
        self.assertEqual((res2.new, res2.duplicates), (1, 6))
        self.assertEqual(BankTransaction.objects.count(), 7)

    def test_double_payment_and_wrong_code_go_to_review_then_manual_match(self):
        order = self.guest_order(1)
        code = order["payment_code"]
        rows = [
            ("2026-12-01 10:00:00", 30000, 0, "", code),
            ("2026-12-01 10:05:00", 30000, 0, "", code),
            ("2026-12-01 10:10:00", 15000, 0, "", "TZZZZZZ"),
        ]
        res = import_statement(parse_statement(make_statement(rows), ACCOUNT), file_name="c.xlsx")
        # Давхар төлбөр → шалгах; танигдахгүй код → тохироогүй орлого.
        self.assertEqual((res.matched, res.review, res.unmatched), (1, 1, 1))

        order2 = self.guest_order(1, "second@gmail.com", "99114455")
        txn = BankTransaction.objects.get(description="TZZZZZZ")
        manual_match(txn, order2["payment_code"], user=None)
        txn.refresh_from_db()
        self.assertEqual(txn.status, TxnStatus.MATCHED)
        self.assertIn("Дутуу", txn.review_note)
        self.assertEqual(TicketOrder.objects.get(payment_code=order2["payment_code"]).status, "pending")

    def test_paid_order_creates_ticket_emails_encrypted_qr_and_scans_once(self):
        from django.core import mail

        from apps.tickets.qr import read_qr_token

        order = self.guest_order(2)
        staff = User.objects.create_user("staff@gmail.com", "99998888", "Str0ng-pass!", is_staff=True)

        import_statement(parse_statement(make_statement([("2026-12-01 10:00:00", 60000, 0, "", f"{order['payment_code'].lower()} tasalbar")]), ACCOUNT), file_name="d.xlsx")
        # Импорт имэйл хүлээхгүй — worker илгээнэ.
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(send_pending_ticket_emails(), 1)
        ticket = Ticket.objects.get()
        self.assertRegex(ticket.number, r"^[A-Z2-9]{8}$")
        self.assertEqual((ticket.quantity, ticket.phone, ticket.email, ticket.user), (2, "99112233", "guest@gmail.com", self.buyer()))

        # Имэйл: 8 оронтой дугаар + QR (PNG) хавсралт.
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["guest@gmail.com"])
        self.assertIn(ticket.number, msg.body)
        # HTML дотор QR холбоосоор (cid биш), мөн PNG хавсралттай.
        import re

        html = msg.alternatives[0][0]
        self.assertNotIn("cid:", html)
        m = re.search(r'<img src="https://tsahirmaa-haru\.com(/xmas2026/api/tickets/qr/(XMT1\.[^"/]+)/)"', html)
        self.assertIsNotNone(m)
        # Шифрлэх бүрт токен өөр гардаг ч бүгд ижил дугаар руу тайлагдана.
        self.assertEqual(read_qr_token(m.group(2)), ticket.number)
        self.assertTrue(any(att[2] == "image/png" for att in msg.attachments))
        self.assertIsNotNone(Ticket.objects.get().email_sent_at)

        # QR зургийн API: имэйл дэх холбоос → PNG, хуурамч → 404.
        r = self.client.get(m.group(1))
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/png"))
        self.assertTrue(r.content.startswith(b"\x89PNG"))
        self.assertEqual(self.client.get(f"{API}/tickets/qr/XMT1.fake/").status_code, 404)

        # QR дотор дугаар ил биш, шифрлэгдсэн; тайлахад дугаар гарна; хуурамч токен хүчингүй.
        token = ticket.qr_token
        self.assertNotIn(ticket.number, token)
        self.assertEqual(read_qr_token(token), ticket.number)
        self.assertIsNone(read_qr_token(token[:-4] + "AAAA"))

        self.client.force_authenticate(staff)
        r = self.client.post(f"{API}/tickets/scan/", {"qr": token}, format="json")
        self.assertEqual((r.status_code, r.json()["quantity"]), (200, 2))
        self.assertEqual(Ticket.objects.get().status, "used")
        r = self.client.post(f"{API}/tickets/scan/", {"qr": token}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertIn("ашиглагдсан", r.json()["detail"])
        self.assertEqual(self.client.post(f"{API}/tickets/scan/", {"qr": "XMT1.fake"}, format="json").status_code, 404)

    def test_people_per_ticket(self):
        """Гэр бүлийн тасалбар: хязгаар ширхэгээр, QR/үүдэнд ширхэг × хүний тоо."""
        TicketType.objects.filter(pk=self.ticket_type.pk).update(people_per_ticket=4)
        order = self.guest_order(quantity=2)
        self.assertEqual((order["quantity"], order["people"], order["amount_due"]), (2, 8, 60000))
        # Захиалсны дараа тохиргоо өөрчлөгдсөн ч энэ захиалгад нөлөөлөхгүй.
        TicketType.objects.filter(pk=self.ticket_type.pk).update(people_per_ticket=3)
        import_statement(parse_statement(make_statement([("2026-12-01 10:00:00", 60000, 0, "", order["payment_code"])]), ACCOUNT), file_name="f.xlsx")
        ticket = Ticket.objects.get()
        self.assertEqual(ticket.quantity, 8)
        self.assertEqual(self.ticket_type.remaining, 1)  # sales_limit=3 ширхэг

        staff = User.objects.create_user("door@gmail.com", "99990009", "Str0ng-pass!", is_staff=True)
        self.client.force_authenticate(staff)
        r = self.client.post(f"{API}/tickets/scan/", {"qr": ticket.qr_token}, format="json")
        self.assertEqual(r.json()["quantity"], 8)
        t = next(x for x in self.client.get(f"{API}/admin/ticket-types/").json() if x["id"] == self.ticket_type.id)
        self.assertEqual((t["people_per_ticket"], t["paid"], t["paid_people"], t["used"], t["used_people"]), (3, 2, 8, 2, 8))

        r = self.client.patch(f"{API}/admin/ticket-types/{self.ticket_type.id}/", {"people_per_ticket": 0}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_logged_in_user_sees_ticket_with_qr_after_payment(self):
        user = User.objects.create_user("buyer@gmail.com", "95550000", "Str0ng-pass!")
        self.client.force_authenticate(user)
        order = self.client.post(f"{API}/tickets/orders/", {"ticket_type": self.ticket_type.id, "quantity": 1}, format="json").json()
        mine = self.client.get(f"{API}/tickets/my/").json()
        self.assertEqual([(o["status"], o["ticket"]) for o in mine], [("pending", None)])  # QR төлбөрийн дараа
        from django.core import mail

        import_statement(parse_statement(make_statement([("2026-12-01 10:00:00", 30000, 0, "", order["payment_code"])]), ACCOUNT), file_name="u.xlsx")
        send_pending_ticket_emails()
        # Бүртгэлтэй хэрэглэгчийн имэйл рүү QR тасалбар явна.
        self.assertEqual([m.to for m in mail.outbox], [["buyer@gmail.com"]])
        mine = self.client.get(f"{API}/tickets/my/").json()[0]
        self.assertEqual(mine["status"], "paid")
        self.assertEqual(mine["ticket"]["quantity"], 1)
        self.assertTrue(mine["ticket"]["qr"].startswith("XMT1."))
        self.assertEqual(Ticket.objects.get().user, user)


@override_settings(PAYMENT_ACCOUNT_NUMBER=ACCOUNT)
class TeamPaymentTests(BaseCase):
    def test_partial_transfers_with_team_code_add_up(self):
        reg = self.contest(3).json()  # 3 × 50,000 = 150,000
        code = reg["payment_code"]
        rows = [
            ("2026-12-01 10:00:00", 50000, 0, "", f"{code} Бат"),            # нэг гишүүн
            ("2026-12-01 11:00:00", 100000, 0, "", f"{code.lower()} 2 хүн"),  # хоёр гишүүнийг нийлүүлж
        ]
        res = import_statement(parse_statement(make_statement(rows[:1]), ACCOUNT), file_name="p1.xlsx")
        self.assertEqual(res.matched, 1)
        my = self.client.get(f"{API}/contest/my/").json()[0]
        self.assertEqual((my["paid_amount"], my["covered_members"], my["status"]), (50000, 1, "pending"))

        import_statement(parse_statement(make_statement(rows), ACCOUNT), file_name="p2.xlsx")
        my = self.client.get(f"{API}/contest/my/").json()[0]
        self.assertEqual((my["status"], my["remaining_amount"], my["covered_members"]), ("paid", 0, 3))

    def test_phone_number_suggests_team_for_review(self):
        reg = self.contest(3).json()  # contact_phone = 88112233
        rows = [("2026-12-01 10:00:00", 50000, 0, "", "tolbor 8811-2233")]
        res = import_statement(parse_statement(make_statement(rows), ACCOUNT), file_name="ph.xlsx")
        self.assertEqual((res.matched, res.review), (0, 1))
        txn = BankTransaction.objects.get()
        self.assertEqual(txn.suggested_code, reg["payment_code"])
        self.assertIn("Snow Team", txn.review_note)
        # Админ холбогдож тодруулаад санал болгосон кодоор баталгаажуулна.
        manual_match(txn, txn.suggested_code, user=None)
        txn.refresh_from_db()
        self.assertEqual((txn.status, txn.suggested_code), (TxnStatus.MATCHED, ""))

    def test_unknown_phone_stays_unmatched(self):
        self.contest(3)
        rows = [("2026-12-01 10:00:00", 50000, 0, "", "99998888")]
        res = import_statement(parse_statement(make_statement(rows), ACCOUNT), file_name="u.xlsx")
        self.assertEqual(res.unmatched, 1)


class RegistrationEditTests(BaseCase):
    def edit(self, reg, **changes):
        body = {k: reg[k] for k in ("team_name", "contact_email", "contact_phone", "member_count", "members")}
        body.update(changes)
        return self.client.put(f"{API}/contest/registrations/{reg['id']}/", body, format="json")

    def test_owner_edits_details_and_member_count_recalculates_fee(self):
        reg = self.contest(3).json()
        self.assertTrue(reg["can_edit"])
        members = [{"name": f"Шинэ{i}", "character": f"Баатар{i}", "fandom": "Bleach"} for i in range(4)]
        r = self.edit(reg, team_name="Ice Team", contact_phone="88114455", member_count=4, members=members)
        self.assertEqual(r.status_code, 200, r.content)
        data = r.json()
        self.assertEqual((data["team_name"], data["contact_phone"], data["amount_due"]), ("Ice Team", "88114455", 200000))
        self.assertEqual([m["name"] for m in data["members"]], ["Шинэ0", "Шинэ1", "Шинэ2", "Шинэ3"])
        self.assertEqual(data["payment_code"], reg["payment_code"])

    def test_member_count_must_match_members(self):
        reg = self.contest(3).json()
        r = self.edit(reg, member_count=4)
        self.assertEqual(r.status_code, 400)

    def test_paid_registration_keeps_member_count(self):
        reg = self.contest(3).json()
        ContestRegistration.objects.filter(pk=reg["id"]).update(status="paid")
        r = self.edit(reg, member_count=3, members=[dict(m, character="Өөр") for m in reg["members"]])
        self.assertEqual(r.status_code, 200, r.content)
        extra = reg["members"] + [{"name": "Х", "character": "Y", "fandom": "Z"}]
        r = self.edit(reg, member_count=4, members=extra)
        self.assertEqual(r.status_code, 400)
        self.assertIn("member_count", r.json())

    def test_decreasing_members_settles_when_already_covered(self):
        reg = self.contest(4).json()
        ContestRegistration.objects.filter(pk=reg["id"]).update(amount_due=200000)
        code = reg["payment_code"]
        import_statement(parse_statement(make_statement([("2026-12-01 10:00:00", 150000, 0, "", code)]), ACCOUNT), file_name="p.xlsx")
        r = self.edit(reg, member_count=3, members=reg["members"][:3])
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual((r.json()["status"], r.json()["remaining_amount"]), ("paid", 0))

    def test_cannot_edit_after_registration_deadline(self):
        reg = self.contest(3).json()
        Contest.objects.filter(pk=self.cosplay.pk).update(registration_deadline=timezone.now() - timedelta(minutes=1))
        self.assertFalse(self.client.get(f"{API}/contest/my/").json()[0]["can_edit"])
        self.assertEqual(self.edit(reg, team_name="Late").status_code, 400)

    def test_edit_still_allowed_when_contest_is_full(self):
        reg = self.contest(3).json()
        Contest.objects.filter(pk=self.cosplay.pk).update(max_teams=1)
        self.assertEqual(self.edit(reg, team_name="Full Team").status_code, 200)

    def test_cannot_take_another_teams_name_or_edit_others(self):
        reg = self.contest(3).json()
        other = APIClient()
        other.force_authenticate(User.objects.create_user("o9@gmail.com", "88009911", "Str0ng-pass!"))
        r = other.post(f"{API}/contest/cosplay/registrations/", {
            "team_name": "Other Team", "contact_email": "o9@gmail.com", "contact_phone": "88009911", "member_count": 3,
            "members": [{"name": f"Бусад{i}", "character": f"Өөр{i}", "fandom": "One Piece"} for i in range(3)],
        }, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.edit(reg, team_name="other team").status_code, 400)
        self.assertEqual(other.put(f"{API}/contest/registrations/{reg['id']}/", {}, format="json").status_code, 404)
        self.assertEqual(self.client.patch(f"{API}/contest/registrations/{reg['id']}/", {}, format="json").status_code, 405)

    def test_shared_link_hides_can_edit(self):
        reg = self.contest(3).json()
        data = APIClient().get(f"{API}/contest/team/{reg['share_token']}/").json()
        self.assertNotIn("can_edit", data)


class MaterialsTests(BaseCase):
    def setUp(self):
        super().setUp()
        import tempfile

        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()

    def tearDown(self):
        import shutil

        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)
        super().tearDown()

    def upload(self, reg_id, **files):
        from django.core.files.uploadedfile import SimpleUploadedFile

        data = {k: SimpleUploadedFile(name, b"x" * 100) for k, name in files.items()}
        return self.client.post(f"{API}/contest/registrations/{reg_id}/materials/", data, format="multipart")

    def test_upload_review_and_deadline(self):
        reg = self.contest(3).json()
        self.assertEqual(self.upload(reg["id"], audio="song.exe").status_code, 400)
        self.assertEqual(self.upload(reg["id"], audio="performance.mp4").status_code, 200)  # видео бичлэг ч болно
        r = self.upload(reg["id"], audio="song.mp3", script="script.pdf")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["materials"]["status"], "submitted")
        self.assertEqual(self.client.get(f"{API}/contest/registrations/{reg['id']}/materials/audio/").status_code, 200)

        # Өөр хэрэглэгч татаж чадахгүй.
        other = APIClient()
        other.force_authenticate(User.objects.create_user("o@gmail.com", "88887777", "Str0ng-pass!"))
        self.assertEqual(other.get(f"{API}/contest/registrations/{reg['id']}/materials/audio/").status_code, 403)
        self.assertEqual(other.post(f"{API}/contest/registrations/{reg['id']}/materials/", {}).status_code, 404)

        staff = APIClient()
        staff.force_authenticate(User.objects.create_user("s@gmail.com", "88886666", "Str0ng-pass!", is_staff=True))
        r = staff.post(f"{API}/admin/registrations/{reg['id']}/materials-review/", {"status": "rejected"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = staff.post(f"{API}/admin/registrations/{reg['id']}/materials-review/",
                       {"status": "rejected", "note": "Аяны урт хэтэрсэн"}, format="json")
        self.assertEqual(r.json()["materials_status"], "rejected")
        my = self.client.get(f"{API}/contest/my/").json()[0]
        self.assertEqual((my["materials"]["status"], my["materials"]["note"]), ("rejected", "Аяны урт хэтэрсэн"))

        Contest.objects.filter(pk=self.cosplay.pk).update(materials_deadline=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.upload(reg["id"], audio="song2.mp3").status_code, 400)

    def test_configured_slots(self):
        """Тэмцээний тохиргоогоор: зөвхөн тохируулсан хэсэг, төрөл, хэмжээ."""
        Contest.objects.filter(pk=self.cosplay.pk).update(material_slots=[
            {"key": "photo", "label": "Дүрийн зураг", "types": ["image"], "max_mb": 1},
        ])
        reg = self.contest(3).json()
        slots = self.client.get(f"{API}/contest/my/").json()[0]["materials"]["slots"]
        self.assertEqual([(s["key"], s["accept"]) for s in slots], [("photo", ".jpg,.jpeg,.png,.webp,.heic")])
        self.assertEqual(self.upload(reg["id"], audio="song.mp3").status_code, 400)  # тохируулаагүй хэсэг
        self.assertEqual(self.upload(reg["id"], photo="me.pdf").status_code, 400)  # буруу төрөл

        from django.core.files.uploadedfile import SimpleUploadedFile

        big = SimpleUploadedFile("me.png", b"x" * (1024 * 1024 + 1))
        r = self.client.post(f"{API}/contest/registrations/{reg['id']}/materials/", {"photo": big}, format="multipart")
        self.assertEqual(r.status_code, 400)  # 1MB-аас их
        r = self.upload(reg["id"], photo="me.png")
        self.assertEqual(r.status_code, 200, r.content)
        files = r.json()["materials"]["files"]
        self.assertEqual([(f["key"], f["label"], f["name"]) for f in files], [("photo", "Дүрийн зураг", "photo.png")])
        # Дахин илгээвэл солигдоно (нэг хэсэгт нэг файл).
        r = self.upload(reg["id"], photo="me2.jpg")
        self.assertEqual([f["name"] for f in r.json()["materials"]["files"]], ["photo.jpg"])
        self.assertEqual(self.client.get(f"{API}/contest/registrations/{reg['id']}/materials/photo/").status_code, 200)


class CodeTests(TestCase):
    def test_find_payment_codes(self):
        self.assertEqual(find_payment_codes("tolbor 7k2mqx 9911"), ["7K2MQX"])  # тасалбар: 6 оронтой
        self.assertEqual(find_payment_codes("CQ5UPBQ Бат"), ["CQ5UPBQ"])  # тэмцээн: C+6
        self.assertEqual(find_payment_codes("X7K2MQXZ"), [])  # урт токен
        self.assertEqual(find_payment_codes("POS Purchase - TSOGLOG SALBAR"), [])  # зөвхөн үсэг — код биш
        self.assertEqual(find_payment_codes("утас 99112233"), [])
