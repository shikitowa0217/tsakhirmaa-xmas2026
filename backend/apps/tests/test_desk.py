import io
import shutil
import tempfile
import time
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.test import override_settings
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contest.models import ContestRegistration, RegistrationFile

from .test_flows import API, BaseCase


def save_file(reg, name, data=b"ID3 test"):
    rf, _ = RegistrationFile.objects.get_or_create(registration=reg, slot="audio", defaults={"label": "Ая"})
    rf.file.save(name, ContentFile(data), save=True)
    return rf

DESK = f"{API}/contest/desk"


class DeskTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        media = override_settings(MEDIA_ROOT=self.media)
        media.enable()
        self.addCleanup(media.disable)
        r = self.contest(count=4)
        self.assertEqual(r.status_code, 201, r.content)
        self.reg = ContestRegistration.objects.get()
        self.manager = User.objects.create_user("desk@gmail.com", "88990011", "Str0ng-pass!", is_contest_manager=True)
        self.client.force_authenticate(None)

    def as_user(self, user):
        self.client.force_authenticate(user)

    def test_access(self):
        self.assertEqual(self.client.get(f"{DESK}/registrations/").status_code, 401)
        self.as_user(self.contestant)
        self.assertEqual(self.client.get(f"{DESK}/registrations/").status_code, 403)
        self.as_user(self.manager)
        self.assertEqual(self.client.get(f"{DESK}/registrations/").status_code, 200)
        # Хариуцагч бусад админ хэсэгт хандахгүй
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}/admin/registrations/").status_code, 403)
        staff = User.objects.create_user("admin@gmail.com", "88990022", "Str0ng-pass!", is_staff=True)
        self.as_user(staff)
        self.assertEqual(self.client.get(f"{DESK}/registrations/").status_code, 200)

    def test_list_and_summary(self):
        self.as_user(self.manager)
        d = self.client.get(f"{DESK}/registrations/").json()
        self.assertEqual(d["summary"]["teams"], 1)
        self.assertEqual(d["summary"]["members"], 4)
        self.assertEqual(d["summary"]["materials_none"], 1)
        row = d["results"][0]
        self.assertEqual(row["team_name"], "Snow Team")
        self.assertEqual(row["performance_label"], "3 мин")
        self.assertEqual(len(row["members"]), 4)
        self.assertNotIn("payments", row)  # гүйлгээний дэлгэрэнгүй харагдахгүй

    def test_cancelled_registrations_are_hidden(self):
        ContestRegistration.objects.update(status="cancelled")
        self.as_user(self.manager)
        self.assertEqual(self.client.get(f"{DESK}/registrations/").json()["summary"]["teams"], 0)

    def test_review_and_download(self):
        self.as_user(self.manager)
        url = f"{DESK}/registrations/{self.reg.id}/review/"
        self.assertEqual(self.client.post(url, {"status": "approved"}, format="json").status_code, 400)  # файлгүй
        save_file(self.reg, "audio.mp3")
        self.assertEqual(self.client.post(url, {"status": "rejected"}, format="json").status_code, 400)  # тайлбаргүй
        r = self.client.post(url, {"status": "rejected", "note": "Ая тасарч байна"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["materials_status"], "rejected")
        r = self.client.post(url, {"status": "approved"}, format="json")
        self.assertEqual(r.json()["materials_status"], "approved")
        r = self.client.get(f"{API}/contest/registrations/{self.reg.id}/materials/audio/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content), b"ID3 test")

    def test_reject_notifies_team(self):
        from django.core import mail

        from apps.accounts import outbox
        from apps.accounts.models import OutgoingMessage
        from apps.contest.notify import SMS_MAX_LENGTH, to_latin

        save_file(self.reg, "audio.mp3")
        self.as_user(self.manager)
        url = f"{DESK}/registrations/{self.reg.id}/review/"
        self.client.post(url, {"status": "approved"}, format="json")
        self.assertFalse(OutgoingMessage.objects.exists())  # батлахад мэдэгдэл явахгүй

        note = "Ая 3 минутаас урт байна. Өөр хувилбар илгээнэ үү."
        r = self.client.post(url, {"status": "rejected", "note": note}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(
            sorted(OutgoingMessage.objects.values_list("channel", "destination")),
            [("email", self.reg.contact_email), ("sms", self.reg.contact_phone)],
        )
        self.assertNotIn("минут", OutgoingMessage.objects.first().payload)  # шифрлэгдсэн
        self.assertEqual(len(mail.outbox), 0)  # хүсэлт SMTP хүлээхгүй

        with patch("apps.accounts.otp.send_sms") as send_sms:
            self.assertEqual(outbox.process(), 2)
        self.assertFalse(OutgoingMessage.objects.exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.reg.contact_email])
        self.assertIn(note, mail.outbox[0].body)
        self.assertIn("/xmas2026/contest/cosplay/registration", mail.outbox[0].body)
        phone, text = send_sms.call_args.args
        self.assertEqual(phone, self.reg.contact_phone)
        self.assertIn("Aya 3 minutaas urt baina. Uur huvilbar", text)
        self.assertTrue(text.isascii())
        self.assertEqual(to_latin("Өөр Чих"), "Uur Chih")

        # Урт тайлбар SMS-д тасарна, имэйлд бүтнээрээ.
        long_note = "Зохиолын " * 50  # 450 тэмдэгт (хязгаар 500)
        self.client.post(url, {"status": "rejected", "note": long_note}, format="json")
        with patch("apps.accounts.otp.send_sms") as send_sms:
            outbox.process()
        self.assertLessEqual(len(send_sms.call_args.args[1]), SMS_MAX_LENGTH)
        self.assertIn("...", send_sms.call_args.args[1])
        self.assertIn(long_note.strip(), mail.outbox[1].body)

    def test_cannot_review_cancelled(self):
        from apps.accounts.models import OutgoingMessage

        save_file(self.reg, "audio.mp3")
        ContestRegistration.objects.update(status="cancelled")
        staff = User.objects.create_user("st@gmail.com", "88990022", "Str0ng-pass!", is_staff=True)
        self.as_user(staff)
        r = self.client.post(
            f"{API}/admin/registrations/{self.reg.id}/materials-review/",
            {"status": "rejected", "note": "Ая тасарч байна"}, format="json",
        )
        self.assertEqual(r.status_code, 400)
        self.assertFalse(OutgoingMessage.objects.exists())  # цуцлагдсан багт мэдэгдэл явахгүй

    def test_download_link(self):
        from django.core import signing

        save_file(self.reg, "audio.mp3")
        link = f"{API}/contest/registrations/{self.reg.id}/materials/audio/link/"
        self.assertEqual(self.client.get(link).status_code, 401)  # нэвтрээгүй
        self.as_user(self.manager)
        self.assertEqual(self.client.get(f"{API}/contest/registrations/{self.reg.id}/materials/script/link/").status_code, 400)
        token = self.client.get(link).json()["token"]

        anon = APIClient()
        file_url = f"{API}/contest/materials/file/{token}/"
        r = anon.get(file_url)
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertEqual(b"".join(r.streaming_content), b"ID3 test")

        with override_settings(MEDIA_X_ACCEL=True):
            r = anon.get(file_url)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["X-Accel-Redirect"].startswith("/xmas2026/protected-media/"))
        self.assertTrue(r["X-Accel-Redirect"].endswith(".mp3"))
        self.assertIn("attachment", r["Content-Disposition"])

        self.assertEqual(anon.get(f"{API}/contest/materials/file/{token}x/").status_code, 404)  # хуурамч
        forged = signing.dumps({"r": self.reg.pk, "k": "audio", "f": self.reg.files.get(slot="audio").file.name}, salt="other")
        self.assertEqual(anon.get(f"{API}/contest/materials/file/{forged}/").status_code, 404)

        # Файл солигдвол хуучин холбоос хүчингүй.
        save_file(self.reg, "new.mp3", b"ID3 new")
        self.assertEqual(anon.get(file_url).status_code, 404)

        # Хугацаа дууссан.
        token = self.client.get(link).json()["token"]
        with patch("django.core.signing.time.time", return_value=time.time() + 6 * 60):
            self.assertEqual(anon.get(f"{API}/contest/materials/file/{token}/").status_code, 404)

    def test_export_xlsx(self):
        self.as_user(self.manager)
        r = self.client.get(f"{DESK}/export/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Багууд", "Гишүүд"])
        self.assertEqual(wb["Багууд"]["B2"].value, "Snow Team")
        self.assertEqual(wb["Гишүүд"].max_row, 5)  # толгой + 4 гишүүн

    def test_cannot_grant_self_manager_role(self):
        self.as_user(self.contestant)
        self.client.patch(f"{API}/auth/me/", {"is_contest_manager": True}, format="json")
        self.contestant.refresh_from_db()
        self.assertFalse(self.contestant.is_contest_manager)
