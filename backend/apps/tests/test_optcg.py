"""One Piece TCG-ийн тусдаа сайтын API (apps/contest/optcg.py)."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contest.models import Contest, ContestRegistration
from apps.payments.services import find_target, phone_candidates

API = "/xmas2026/api"
MINE = f"{API}/optcg/registration/"
ADMIN = f"{API}/optcg/admin/"


class OptcgTests(TestCase):
    def setUp(self):
        self.contest = Contest.objects.get(slug="optcg")  # 0022 migration үүсгэнэ
        Contest.objects.filter(pk=self.contest.pk).update(registration_open=True, max_teams=2, fee=25000)
        self.n = 0

    def user(self, **kw):
        self.n += 1
        client = APIClient()
        client.force_authenticate(User.objects.create_user(f"u{self.n}@gmail.com", f"8900000{self.n}", "Str0ng-pass!", **kw))
        return client

    def body(self, name="Луффи", phone="89112233"):
        return {"team_name": name, "contact_email": "p@gmail.com", "contact_phone": phone}

    def test_created_closed_with_player_form(self):
        contest = Contest.objects.get(pk=self.contest.pk)
        self.assertEqual((self.contest.form_type, self.contest.registration_open, contest.has_registration), ("tcg_player", False, True))

    def test_info_is_public(self):
        d = APIClient().get(f"{API}/optcg/").json()
        self.assertEqual((d["fee"], d["max_players"], d["registered"], d["is_accepting"]), (25000, 2, 0, True))
        self.assertNotIn("bank", d)

    def test_register_edit_and_pay_code(self):
        self.assertEqual(APIClient().get(MINE).status_code, 401)
        c = self.user()
        self.assertEqual(c.get(MINE).json(), {"registration": None, "cancelled": False})
        self.assertEqual(c.put(MINE, self.body(), format="json").status_code, 400)
        r = c.post(MINE, self.body(), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertRegex(d["payment_code"], r"^C[A-Z2-9]{6}$")
        self.assertEqual((d["team_name"], d["amount_due"], d["status"]), ("Луффи", 25000, "pending"))
        self.assertIn("account_number", d["bank"])
        self.assertNotIn("members", d)
        self.assertEqual(c.post(MINE, self.body("Өөр"), format="json").status_code, 400)  # нэг хүн нэг удаа
        r = c.put(MINE, self.body("Зоро"), format="json")
        self.assertEqual((r.status_code, r.json()["team_name"], r.json()["amount_due"]), (200, "Зоро", 25000))
        reg = ContestRegistration.objects.get(contest=self.contest)
        self.assertEqual([m.name for m in reg.members.all()], ["Зоро"])
        # Нэг backend: банкны гүйлгээ кодоор болон утсаар энэ бүртгэлд таарна.
        self.assertEqual(find_target(reg.payment_code), reg)
        self.assertIn("«Зоро» тоглогч", phone_candidates("89112233")[0][1])

    def test_same_name_allowed_until_full(self):
        self.assertEqual(self.user().post(MINE, self.body("Бат"), format="json").status_code, 201)
        self.assertEqual(self.user().post(MINE, self.body("бат"), format="json").status_code, 400)  # нэр, утас хоёулаа ижил
        self.assertEqual(self.user().post(MINE, self.body("Бат", "89445566"), format="json").status_code, 201)
        r = self.user().post(MINE, self.body("Өөр", "89778899"), format="json")
        self.assertIn("дүүрсэн байна (2 тоглогч)", str(r.json()))

    def test_validation_closed_and_deadline(self):
        r = self.user().post(MINE, self.body("", "12"), format="json")
        self.assertEqual((r.status_code, set(r.json())), (400, {"team_name", "contact_phone"}))
        Contest.objects.filter(pk=self.contest.pk).update(registration_deadline=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.user().post(MINE, self.body(), format="json").status_code, 400)

    def test_hidden_from_main_site_shown_in_admin(self):
        player = self.user()
        reg_id = player.post(MINE, self.body(), format="json").json()["id"]
        self.assertEqual(player.get(f"{API}/contest/my/").json(), [])
        self.assertEqual([c["slug"] for c in player.get(f"{API}/contest/").json()], ["cosplay"])
        self.assertEqual([c["slug"] for c in player.get(f"{API}/event/").json()["contests"]], ["cosplay"])
        self.assertEqual(player.post(f"{API}/contest/optcg/registrations/", self.body(), format="json").status_code, 404)
        self.assertEqual(player.put(f"{API}/contest/registrations/{reg_id}/", self.body(), format="json").status_code, 404)
        staff = self.user(is_staff=True)
        self.assertEqual(staff.get(f"{API}/contest/desk/registrations/").json()["results"], [])
        # xmas2026-ийн админд бүртгэл нь харагдана, тохиргоо нь засагдахгүй.
        contests = {c["slug"]: c for c in staff.get(f"{API}/admin/contests/").json()}
        self.assertEqual((set(contests), contests["optcg"]["separate_site"], contests["optcg"]["registered"]),
                         ({"cosplay", "optcg"}, True, 1))
        self.assertEqual(staff.patch(f"{API}/admin/contests/{self.contest.pk}/", {"fee": 1}, format="json").status_code, 400)
        self.assertEqual(len(staff.get(f"{API}/admin/dashboard/").json()["contests"]), 2)
        rows = staff.get(f"{API}/admin/registrations/", {"contest": self.contest.pk}).json()["results"]
        self.assertEqual([(r["id"], r["team_name"], r["is_individual"], r["has_materials"], r["performance_label"]) for r in rows],
                         [(reg_id, "Луффи", True, False, "")])
        review = f"{API}/admin/registrations/{reg_id}/materials-review/"
        self.assertEqual(staff.post(review, {"status": "approved"}, format="json").status_code, 400)
        r = staff.post(f"{API}/admin/registrations/{reg_id}/cancel/")
        self.assertEqual((r.status_code, r.json()["status"]), (200, "cancelled"))
        new = {"name": "x", "slug": "optcg", "form_type": "announcement"}
        self.assertEqual(staff.post(f"{API}/admin/contests/", new, format="json").status_code, 400)

    def test_organizer_panel(self):
        player = self.user()
        reg_id = player.post(MINE, self.body(), format="json").json()["id"]
        self.assertEqual(player.get(ADMIN).status_code, 403)
        manager = self.user(is_contest_manager=True)
        d = manager.get(ADMIN).json()
        self.assertEqual((d["can_edit"], [p["name"] for p in d["players"]]), (False, ["Луффи"]))
        self.assertEqual(manager.patch(ADMIN, {"fee": 1}, format="json").status_code, 403)
        staff = self.user(is_staff=True)
        r = staff.patch(ADMIN, {"fee": 30000, "max_teams": 64, "rules": {"lead": "Танилцуулга"}}, format="json")
        self.assertEqual((r.status_code, r.json()["fee"], r.json()["rules"]["lead"]), (200, 30000, "Танилцуулга"))
        self.assertEqual(staff.patch(ADMIN, {"slug": "x"}, format="json").status_code, 400)
        self.assertEqual(staff.post(f"{ADMIN}registrations/{reg_id}/cancel/").status_code, 204)
        self.assertEqual(player.get(MINE).json(), {"registration": None, "cancelled": True})
        # Косплейн бүртгэлийг энэ самбараас цуцлах боломжгүй.
        other = ContestRegistration.objects.create(
            contest=Contest.objects.get(slug="cosplay"), team_name="Баг", contact_email="t@gmail.com",
            contact_phone="88112233", member_count=3, amount_due=0)
        self.assertEqual(staff.post(f"{ADMIN}registrations/{other.id}/cancel/").status_code, 404)
        # Цуцлагдсан тоглогчийг сэргээнэ; дахин сэргээхэд 400, косплейн бүртгэлд 404.
        self.assertEqual(staff.post(f"{ADMIN}registrations/{reg_id}/restore/").status_code, 204)
        self.assertEqual(ContestRegistration.objects.get(pk=reg_id).status, "pending")
        self.assertEqual(staff.post(f"{ADMIN}registrations/{reg_id}/restore/").status_code, 400)
        self.assertEqual(staff.post(f"{ADMIN}registrations/{other.id}/restore/").status_code, 404)
        self.assertEqual(manager.post(f"{ADMIN}registrations/{reg_id}/restore/").status_code, 403)
