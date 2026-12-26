from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.events.models import Event
from apps.payments.models import Expense
from apps.tickets.emails import send_pending_ticket_emails
from apps.tickets.models import TicketType
from apps.tickets.services import create_order

from .statement_factory import ACCOUNT, make_statement

API = "/xmas2026/api/admin"


@override_settings(PAYMENT_ACCOUNT_NUMBER=ACCOUNT)
class StaffApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = User.objects.create_user("staff@gmail.com", "99990001", "Str0ng-pass!", is_staff=True)
        self.event = Event.objects.get(slug="xmas2026")

    def test_requires_staff(self):
        self.assertEqual(self.client.get(f"{API}/dashboard/").status_code, 401)
        user = User.objects.create_user("u@gmail.com", "99990002", "Str0ng-pass!")
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get(f"{API}/dashboard/").status_code, 403)

    def test_dashboard_series_ends_on_local_date(self):
        """Улаанбаатарт 00:00–08:00 хооронд UTC-ийн огноо өчигдөр хэвээр байдаг ч цуваа өнөөдрөөр дуусна."""
        night = datetime(2026, 12, 26, 18, tzinfo=UTC)  # Улаанбаатарт 12-27 02:00
        self.client.force_authenticate(self.staff)
        ticket_type = TicketType.objects.create(
            event=self.event, name="Энгийн", price=30000, sales_limit=5, sales_end=night + timedelta(days=5),
        )
        with patch("django.utils.timezone.now", return_value=night):
            order = create_order(ticket_type_id=ticket_type.id, quantity=1, user=self.staff)
            data = make_statement(
                [("2026-12-27 01:30:00", 30000, 0, "", order.payment_code)], period="2026.12.27-2026.12.26",
            )
            r = self.client.post(f"{API}/statements/", {"file": SimpleUploadedFile("s.xlsx", data)}, format="multipart")
            self.assertEqual((r.status_code, r.json()["matched"]), (201, 1), r.content)
            series = self.client.get(f"{API}/dashboard/").json()["series"]
        self.assertEqual(len(series), 30)
        self.assertEqual(series[-1], {"date": "2026-12-27", "ticket": 30000, "contest": 0})

    def test_full_admin_flow(self):
        self.client.force_authenticate(self.staff)
        r = self.client.post(f"{API}/ticket-types/", {
            "name": "Энгийн", "price": 30000, "sales_limit": 100,
            "sales_end": (timezone.now() + timedelta(days=10)).isoformat(),
        }, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        buyer = User.objects.create_user("a@gmail.com", "99112233", "Str0ng-pass!")
        order = create_order(ticket_type_id=r.json()["id"], quantity=2, user=buyer)

        contest = self.client.get(f"{API}/contests/").json()[0]
        r = self.client.patch(f"{API}/contests/{contest['id']}/", {"fee": 25000, "registration_open": True}, format="json")
        self.assertEqual((r.json()["fee"], r.json()["registration_open"]), (25000, True))

        data = make_statement([
            ("2026-12-01 10:00:00", 60000, 0, "", order.payment_code),
            ("2026-12-01 11:00:00", 5000, 0, "", "kod alga"),
            ("2026-12-01 12:00:00", 0, 150000, "", "Заал"),
        ])
        r = self.client.post(f"{API}/statements/", {"file": SimpleUploadedFile("s.xlsx", data)}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.json()["matched"], r.json()["unmatched"], r.json()["expenses"]), (1, 1, 1))
        r = self.client.post(f"{API}/statements/", {"file": SimpleUploadedFile("s.xlsx", data)}, format="multipart")
        self.assertEqual(r.status_code, 400)

        # Кодоор автоматаар бүртгэгдсэн 1, үлдсэн 2 (тохироогүй орлого + зарлага)
        auto = self.client.get(f"{API}/transactions/", {"group": "auto"}).json()["results"]
        self.assertEqual([t["payment"]["kind"] for t in auto], ["ticket"])
        rest = self.client.get(f"{API}/transactions/", {"group": "rest"}).json()["results"]
        self.assertEqual(sorted(t["direction"] for t in rest), ["in", "out"])
        self.assertEqual(next(t for t in rest if t["direction"] == "out")["expense"]["category"], "uncategorized")

        txns = self.client.get(f"{API}/transactions/", {"kind": "unclassified"}).json()["results"]
        self.assertEqual(len(txns), 1)
        r = self.client.post(f"{API}/transactions/{txns[0]['id']}/categorize/", {"category": "sponsor"}, format="json")
        self.assertEqual((r.json()["status"], r.json()["income_category_label"]), ("income", "Ивээн тэтгэгч"))
        self.assertEqual(len(self.client.get(f"{API}/transactions/", {"kind": "sponsor"}).json()["results"]), 1)
        r = self.client.post(f"{API}/transactions/{txns[0]['id']}/categorize/", {"category": "nope"}, format="json")
        self.assertEqual(r.status_code, 400)
        auto_id = auto[0]["id"]
        r = self.client.post(f"{API}/transactions/{auto_id}/categorize/", {"category": "sponsor"}, format="json")
        self.assertEqual(r.status_code, 400)

        fin = self.client.get(f"{API}/finance/").json()
        income = {i["key"]: i["total"] for i in fin["income"]}
        self.assertEqual((income["ticket"], income["sponsor"], fin["income_total"]), (60000, 5000, 65000))
        self.assertEqual((fin["expense_total"], fin["net"], fin["unclassified"]["count"]), (150000, -85000, 0))
        self.assertEqual(fin["groups"], {"auto": 1, "rest": 2})

        r = self.client.post(f"{API}/transactions/{txns[0]['id']}/ignore/")
        self.assertEqual(r.json()["status"], "ignored")

        exp = Expense.objects.get()
        r = self.client.patch(f"{API}/expenses/{exp.id}/", {"category": "venue", "purpose": "Заалны урьдчилгаа"}, format="json")
        self.assertEqual(r.json()["category_label"], "Заал түрээс")
        r = self.client.get(f"{API}/expenses/export/")
        self.assertIn("Заалны урьдчилгаа", r.content.decode())

        d = self.client.get(f"{API}/dashboard/").json()
        self.assertEqual(d["revenue"]["ticket"], 60000)
        self.assertEqual(d["tickets_total"]["paid"], 2)
        self.assertEqual(d["expenses"]["total"], 150000)
        self.assertEqual(len(d["series"]), 30)

        orders = self.client.get(f"{API}/orders/", {"q": order.payment_code}).json()["results"]
        self.assertEqual(orders[0]["status"], "paid")

        # Цуцлагдсан захиалга жагсаалтад харагдахгүй
        cancelled = create_order(ticket_type_id=order.ticket_type_id, quantity=1, user=buyer)
        self.assertEqual(self.client.post(f"{API}/orders/{cancelled.id}/cancel/").status_code, 200)
        codes = [o["payment_code"] for o in self.client.get(f"{API}/orders/").json()["results"]]
        self.assertNotIn(cancelled.payment_code, codes)
        self.assertEqual(self.client.get(f"{API}/orders/", {"status": "cancelled"}).json()["results"], [])

        r = self.client.post(f"{API}/program/", {"start_time": "12:00", "title": "Нээлт"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)

        r = self.client.post(f"{API}/faq/", {"question": "Хүүхэд орох уу?", "answer": "Тийм."}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.client.force_authenticate(None)
        faq = self.client.get("/xmas2026/api/event/").json()["faq"]
        self.assertEqual(faq[0]["question"], "Хүүхэд орох уу?")

    def test_only_cosplay_contest_can_have_registration_form(self):
        self.client.force_authenticate(self.staff)
        new = {"name": "Карт", "slug": "cards", "form_type": "cosplay_team"}
        r = self.client.post(f"{API}/contests/", new, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("form_type", r.json())
        r = self.client.post(f"{API}/contests/", {**new, "form_type": "announcement"}, format="json")
        self.assertEqual((r.status_code, r.json()["has_registration"]), (201, False))
        url = f"{API}/contests/{r.json()['id']}/"
        self.assertEqual(self.client.patch(url, {"form_type": "cosplay_team"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"fee": 5000}, format="json").status_code, 200)
        cosplay = next(c for c in self.client.get(f"{API}/contests/").json() if c["slug"] == "cosplay")
        self.assertTrue(cosplay["has_registration"])
        r = self.client.patch(f"{API}/contests/{cosplay['id']}/", {"form_type": "cosplay_team", "fee": 1000}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_cancelled_registrations_listed_last(self):
        from apps.contest.models import Contest, ContestMember, ContestRegistration

        contest = Contest.objects.get(slug="cosplay")
        for name, status in (("Хуучин", "pending"), ("Төлсөн", "paid"), ("Цуцлагдсан 1", "cancelled"),
                             ("Шинэ", "pending"), ("Цуцлагдсан 2", "cancelled")):
            reg = ContestRegistration.objects.create(
                contest=contest, team_name=name, contact_email="t@gmail.com", contact_phone="88112233",
                member_count=3, amount_due=0, status=status)
            ContestMember.objects.bulk_create(
                ContestMember(registration=reg, position=i, name=f"Гишүүн{i}", character="Д", fandom="Ф") for i in range(3))
        self.client.force_authenticate(self.staff)
        expected = ["Шинэ", "Төлсөн", "Хуучин", "Цуцлагдсан 2", "Цуцлагдсан 1"]
        # Хайлт (гишүүний нэрээр, distinct) хийсэн ч эрэмбэ хадгалагдаж, мөр давхардахгүй.
        for params in ({}, {"contest": contest.id}, {"q": "Гишүүн"}):
            r = self.client.get(f"{API}/registrations/", params).json()
            self.assertEqual([x["team_name"] for x in r["results"]], expected, params)
        r = self.client.get(f"{API}/registrations/", {"page": 2, "page_size": 3}).json()
        self.assertEqual([x["team_name"] for x in r["results"]], expected[3:])

    def test_english_content_editable_and_public(self):
        self.client.force_authenticate(self.staff)
        public = "/xmas2026/api"
        for url, body in (
            ("faq", {"question": "Асуулт", "answer": "Хариулт", "question_en": "Question", "answer_en": "Answer"}),
            ("program", {"start_time": "12:00", "title": "Нээлт", "title_en": "Opening", "stage": "Тайз", "stage_en": "Stage"}),
            ("ticket-types", {"name": "Энгийн", "name_en": "Regular", "price": 1, "sales_limit": 1,
                              "sales_end": (timezone.now() + timedelta(days=1)).isoformat()}),
        ):
            r = self.client.post(f"{API}/{url}/", body, format="json")
            self.assertEqual(r.status_code, 201, r.content)
        cosplay = next(c for c in self.client.get(f"{API}/contests/").json() if c["slug"] == "cosplay")
        self.assertEqual(cosplay["name_en"], "Team Cosplay Contest")  # 0020 migration
        url = f"{API}/contests/{cosplay['id']}/"
        self.client.patch(url, {"rules": {"lead": "Танилцуулга"}}, format="json")
        r = self.client.patch(url, {"rules_en": {"lead": "Intro"}, "material_slots": [
            {"key": "audio", "label": "Ая", "label_en": " Music ", "types": ["audio"], "max_mb": 10},
            {"key": "script", "label": "Зохиол", "types": ["document"], "max_mb": 10}]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.client.patch(url, {"rules_en": {"bad": 1}}, format="json").status_code, 400)

        data = self.client.get(f"{public}/event/").json()
        self.assertIn(("Question", "Answer"), [(q["question_en"], q["answer_en"]) for q in data["faq"]])
        self.assertEqual([(p["title_en"], p["stage_en"]) for p in data["program"]], [("Opening", "Stage")])
        self.assertIn("Regular", [t["name_en"] for t in data["ticket_types"]])
        contest = next(c for c in data["contests"] if c["slug"] == "cosplay")
        # Англи, монгол удирдамж бие биеэ дардаггүй.
        self.assertEqual((contest["rules"]["lead"], contest["rules_en"]["lead"]), ("Танилцуулга", "Intro"))
        self.assertEqual([s.get("label_en") for s in contest["material_slots"]], ["Music", None])

    def test_contest_rules_editable(self):
        self.client.force_authenticate(self.staff)
        contest = next(c for c in self.client.get(f"{API}/contests/").json() if c["slug"] == "cosplay")
        # Кодонд анхны текст байхгүй — админ бичээгүй бол бүх хэсэг хоосон
        self.assertEqual((contest["rules"]["lead"], contest["rules"]["criteria"], contest["rules"]["prizes"]), ("", [], []))

        url = f"{API}/contests/{contest['id']}/"
        r = self.client.patch(url, {"rules": {
            "criteria": [
                {"title": "Хувцас", "items": [
                    {"name": "Эх дүртэй төстэй байдал", "description": "Хувцас, үс", "points": "15"},
                    {"name": "  ", "description": "хоосон нэртэй мөр хасагдана", "points": 5},
                ]},
                {"title": "Хоосон бүлэг", "items": []},
                {"title": "Үзүүлбэр", "items": [{"name": "Шинэлэг санаа", "points": 10}]},
            ],
            "prizes": [{"place": 2, "amount": 300000, "extras": ["Өргөмжлөл"]}, {"place": 1, "amount": "800000", "extras": []}],
        }}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        rules = r.json()["rules"]
        criteria = [
            {"title": "Хувцас", "items": [{"name": "Эх дүртэй төстэй байдал", "description": "Хувцас, үс", "points": 15}]},
            {"title": "Үзүүлбэр", "items": [{"name": "Шинэлэг санаа", "description": "", "points": 10}]},
        ]
        self.assertEqual(rules["criteria"], criteria)
        self.assertEqual([(p["place"], p["amount"]) for p in rules["prizes"]], [(1, 800000), (2, 300000)])
        self.assertEqual(rules["organizer"], "")

        # Хэсэгчилсэн засвар өмнөх засварыг хадгална; сайт мөн шинэ агуулгыг харна
        self.client.patch(url, {"rules": {"lead": "Шинэ танилцуулга"}}, format="json")
        public = next(c for c in self.client.get("/xmas2026/api/contest/").json() if c["slug"] == "cosplay")["rules"]
        self.assertEqual((public["lead"], public["criteria"]), ("Шинэ танилцуулга", criteria))

        for bad in ({"unknown": "x"}, {"prizes": [{"place": 1, "amount": 1}, {"place": 1, "amount": 2}]}, {"criteria": "x"},
                    {"criteria": [{"title": "A", "items": [{"name": "x", "points": -1}]}]},
                    {"criteria": [{"title": "A", "items": [{"name": "x", "points": "abc"}]}]}):
            self.assertEqual(self.client.patch(url, {"rules": bad}, format="json").status_code, 400, bad)

    def test_contest_material_slots_editable(self):
        self.client.force_authenticate(self.staff)
        contest = next(c for c in self.client.get(f"{API}/contests/").json() if c["slug"] == "cosplay")
        # Анхдагч: ая/бичлэг, зохиол
        self.assertEqual([s["key"] for s in contest["material_slots"]], ["audio", "script"])
        url = f"{API}/contests/{contest['id']}/"
        r = self.client.patch(url, {"material_slots": [
            {"key": "audio", "label": "  Ая ", "types": ["audio"], "max_mb": "40"},
            {"label": "Бичлэг", "types": ["video", "audio"], "max_mb": 195},
        ]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        slots = r.json()["material_slots"]
        self.assertEqual(slots[0]["key"], "audio")
        self.assertEqual((slots[0]["label"], slots[0]["max_mb"]), ("Ая", 40))
        self.assertTrue(slots[1]["key"].startswith("f"))  # шинэ хэсэгт түлхүүр автоматаар
        self.assertEqual(slots[1]["types"], ["audio", "video"])
        for bad in (
            [{"label": "", "types": ["audio"], "max_mb": 10}],
            [{"label": "A", "types": [], "max_mb": 10}],
            [{"label": "A", "types": ["exe"], "max_mb": 10}],
            [{"label": "A", "types": ["audio"], "max_mb": 196}],
            "x",
        ):
            self.assertEqual(self.client.patch(url, {"material_slots": bad}, format="json").status_code, 400, bad)

    def test_contest_rules_legacy_criteria(self):
        """Хуучин хэлбэрээр (текстийн жагсаалт) хадгалагдсан шалгуур нэг гарчиггүй бүлэг болж харагдана."""
        from apps.contest.models import Contest

        Contest.objects.filter(slug="cosplay").update(rules={"criteria": ["Хийц", "Үзүүлбэр"]})
        public = next(c for c in self.client.get("/xmas2026/api/contest/").json() if c["slug"] == "cosplay")["rules"]
        self.assertEqual(public["criteria"], [{"title": "", "items": [
            {"name": "Хийц", "description": "", "points": 0}, {"name": "Үзүүлбэр", "description": "", "points": 0},
        ]}])

    def test_event_info_venue_not_editable(self):
        """Байршил кодонд тогтмол — админаас илгээсэн ч хадгалагдахгүй, API-д ч гарахгүй."""
        self.client.force_authenticate(self.staff)
        before = Event.objects.get(slug="xmas2026").venue
        r = self.client.patch(f"{API}/event/", {"venue": "Өөр газар", "map_embed": "x", "date": "2027-01-18"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertNotIn("venue", r.json())
        self.assertEqual(r.json()["date"], "2027-01-18")
        self.assertEqual(Event.objects.get(slug="xmas2026").venue, before)

        public = self.client.get("/xmas2026/api/event/").json()
        self.assertFalse({"venue", "venue_en", "address", "map_embed", "map_link", "venue_tba"} & public.keys())

        r = self.client.patch(f"{API}/event/", {"start_time": "18:00", "end_time": "12:00"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_gift_ticket_only_to_registered_user(self):
        from django.core import mail

        self.client.force_authenticate(self.staff)
        # Борлуулалт дууссан, идэвхгүй төрөл ч олгож болно.
        tt = TicketType.objects.create(
            event=self.event, name="Урилга", price=30000, sales_limit=2,
            sales_end=timezone.now() - timedelta(days=1), is_active=False,
        )
        guest = User.objects.create_user("guest@example.com", "88776655", "Str0ng-pass!")

        r = self.client.get(f"{API}/orders/gift-recipient/", {"q": "+976 8877 6655"})
        self.assertEqual(r.json()["email"], "guest@example.com")
        r = self.client.get(f"{API}/orders/gift-recipient/", {"q": "nobody@example.com"})
        self.assertEqual(r.status_code, 400)

        r = self.client.post(f"{API}/orders/gift/", {
            "ticket_type": tt.id, "quantity": 1, "user": "nobody@example.com",
        }, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("олдсонгүй", str(r.json()))

        r = self.client.post(f"{API}/orders/gift/", {
            "ticket_type": tt.id, "quantity": 2, "user": "GUEST@example.com", "note": "Ивээн тэтгэгч",
        }, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        send_pending_ticket_emails()
        o = r.json()
        self.assertTrue(o["is_gift"])
        self.assertEqual((o["status"], o["amount_due"], o["email"], o["issued_by"]), ("paid", 0, "guest@example.com", "staff@gmail.com"))
        self.assertEqual(len(o["ticket"]["number"]), 8)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("үнэгүй тасалбар олголоо", mail.outbox[0].body)

        # Хэрэглэгчийн «Миний тасалбар»-т харагдана.
        me = APIClient()
        me.force_authenticate(guest)
        mine = me.get("/xmas2026/api/tickets/my/").json()
        self.assertEqual(len(mine), 1)

        # Хязгаар (2) дүүрсэн.
        r = self.client.post(f"{API}/orders/gift/", {"ticket_type": tt.id, "quantity": 1, "user": "guest@example.com"}, format="json")
        self.assertEqual(r.status_code, 400)

        # Үнэгүй тасалбарыг цуцалж, сэргээж болно.
        r = self.client.post(f"{API}/orders/{o['id']}/cancel/")
        self.assertEqual((r.json()["status"], r.json()["ticket"]["status"]), ("cancelled", "cancelled"))
        r = self.client.post(f"{API}/orders/{o['id']}/reactivate/")
        self.assertEqual((r.json()["status"], r.json()["ticket"]["status"]), ("paid", "active"))
        types = {t["id"]: t for t in self.client.get(f"{API}/ticket-types/").json()}
        self.assertEqual((types[tt.id]["paid"], types[tt.id]["gift"]), (2, 2))
