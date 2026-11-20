import re
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import lockout, otp, outbox
from apps.accounts.models import LoginFailure, OtpDelivery, PendingRegistration, User

API = "/xmas2026/api/auth"
PASSWORD = "Str0ng-pass!"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", SMS_API_URL="")
class RegistrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.sms = []
        p = patch("apps.accounts.otp.send_sms", lambda phone, msg: self.sms.append((phone, msg)))
        p.start()
        self.addCleanup(p.stop)

    def start(self, **over):
        data = {"email": "Bat@Gmail.com", "phone": "+976 9900-1122", "full_name": "Бат", "password": PASSWORD, **over}
        r = self.client.post(f"{API}/register/start/", data, format="json")
        outbox.process()  # worker-ийн нэг алхам
        return r

    def codes(self):
        email_code = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        phone_code = re.search(r"\b(\d{6})\b", self.sms[-1][1]).group(1)
        return email_code, phone_code

    def verify(self, token, email_code, phone_code):
        return self.client.post(f"{API}/register/verify/", {
            "token": token, "email_code": email_code, "phone_code": phone_code,
        }, format="json")

    def test_user_created_only_after_both_codes(self):
        r = self.start()
        self.assertEqual(r.status_code, 200, r.content)
        token = r.json()["token"]
        self.assertFalse(User.objects.exists())
        self.assertEqual(mail.outbox[-1].to, ["bat@gmail.com"])
        self.assertEqual(self.sms[-1][0], "99001122")
        email_code, phone_code = self.codes()
        # Нууц үг, код DB-д ил хадгалагдахгүй
        pending = PendingRegistration.objects.get()
        self.assertNotIn(PASSWORD, pending.password)
        self.assertNotIn(email_code, pending.email_hash)

        wrong = "000000" if phone_code != "000000" else "111111"
        r = self.verify(token, email_code, wrong)
        self.assertEqual(r.status_code, 400)
        self.assertIn("phone_code", r.json())
        self.assertNotIn("email_code", r.json())
        self.assertFalse(User.objects.exists())

        r = self.verify(token, email_code, phone_code)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("access", r.json())
        user = User.objects.get()
        self.assertEqual((user.email, user.phone, user.full_name), ("bat@gmail.com", "99001122", "Бат"))
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(PendingRegistration.objects.exists())
        # Токеныг дахин ашиглах боломжгүй
        self.assertEqual(self.verify(token, email_code, phone_code).status_code, 400)

    def test_five_wrong_attempts_require_restart(self):
        token = self.start().json()["token"]
        email_code, phone_code = self.codes()
        for _ in range(otp.MAX_ATTEMPTS):
            self.verify(token, "000000" if email_code != "000000" else "111111", phone_code)
        r = self.verify(token, email_code, phone_code)
        self.assertEqual(r.status_code, 400)
        self.assertIn("Дахин бүртгүүлнэ", str(r.json()))
        self.assertFalse(User.objects.exists())

    def test_duplicate_and_weak_password_rejected_before_sending(self):
        User.objects.create_user("bat@gmail.com", "88887777", PASSWORD)
        r = self.start()
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.json())
        r = self.start(email="new@gmail.com", password="12345678")
        self.assertEqual(r.status_code, 400)
        self.assertEqual((len(mail.outbox), len(self.sms)), (0, 0))

    def test_resend_and_per_destination_limits(self):
        token = self.start().json()["token"]
        # 60 секундийн дотор дахин илгээхгүй
        r = self.client.post(f"{API}/register/resend/", {"token": token, "channel": "phone"}, format="json")
        self.assertEqual(r.status_code, 429)
        OtpDelivery.objects.update(created_at=timezone.now() - timedelta(seconds=61))
        r = self.client.post(f"{API}/register/resend/", {"token": token, "channel": "phone"}, format="json")
        outbox.process()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(self.sms), 2)
        # Шинэ кодоор баталгаажна
        email_code, phone_code = self.codes()
        self.assertEqual(self.verify(token, email_code, phone_code).status_code, 201)

    def test_hourly_limit_blocks_sms_bombing(self):
        past = timezone.now() - timedelta(minutes=30)
        for _ in range(otp.MAX_PER_HOUR):
            OtpDelivery.objects.create(channel="sms", destination="99001122", purpose="register", created_at=past)
        r = self.start()
        self.assertEqual(r.status_code, 429)
        self.assertEqual(len(self.sms), 0)

    def test_old_register_endpoint_is_gone(self):
        r = self.client.post(f"{API}/register/", {"email": "a@gmail.com", "phone": "99001122", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 404)
        self.assertFalse(User.objects.exists())


class LoginLockoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user("bat@gmail.com", "99001122", PASSWORD)

    def login(self, identifier, password, ip="10.0.0.1"):
        return self.client.post(f"{API}/login/", {"identifier": identifier, "password": password},
                                format="json", HTTP_X_REAL_IP=ip)

    def test_locks_ip_account_pair_after_ten_failures_with_either_identifier(self):
        for i in range(lockout.MAX_FAILURES):
            ident = "bat@gmail.com" if i % 2 else "9900-1122"  # имэйл, утсыг ээлжлэн
            self.assertEqual(self.login(ident, "wrong-pass").status_code, 400)
        r = self.login("bat@gmail.com", PASSWORD)
        self.assertEqual(r.status_code, 429)
        self.assertTrue(r.json()["locked"])
        # 15 минутын дараа тайлагдана
        LoginFailure.objects.update(created_at=timezone.now() - timedelta(minutes=16))
        self.assertEqual(self.login("bat@gmail.com", PASSWORD).status_code, 200)
        self.assertFalse(LoginFailure.objects.exists())  # амжилттай нэвтрэхэд арилна

    def test_attacker_cannot_lock_owner_out_from_another_ip(self):
        for _ in range(lockout.MAX_FAILURES + 5):
            self.login("bat@gmail.com", "wrong-pass", ip="203.0.113.9")
        self.assertEqual(self.login("bat@gmail.com", PASSWORD, ip="203.0.113.9").status_code, 429)
        # Жинхэнэ эзэн өөр IP-аас нэвтэрнэ; халдагчийн тоолуур хэвээр.
        self.assertEqual(self.login("bat@gmail.com", PASSWORD, ip="10.0.0.1").status_code, 200)
        self.assertEqual(self.login("bat@gmail.com", PASSWORD, ip="203.0.113.9").status_code, 429)

    def test_distributed_brute_force_locks_the_whole_account(self):
        now = timezone.now()
        LoginFailure.objects.bulk_create(
            LoginFailure(key=f"user:{self.user.pk}", ip=f"10.9.{i // 250}.{i % 250}", created_at=now)
            for i in range(lockout.MAX_ACCOUNT_FAILURES)
        )
        self.assertEqual(self.login("bat@gmail.com", PASSWORD, ip="10.0.0.1").status_code, 429)

    def test_unknown_account_locks_the_same_way(self):
        for _ in range(lockout.MAX_FAILURES):
            self.login("nobody@gmail.com", "wrong-pass")
        self.assertEqual(self.login("nobody@gmail.com", "wrong-pass").status_code, 429)

    def test_success_before_limit_resets_counter(self):
        for _ in range(lockout.MAX_FAILURES - 1):
            self.login("bat@gmail.com", "wrong-pass")
        self.assertEqual(self.login("bat@gmail.com", PASSWORD).status_code, 200)
        self.assertEqual(self.login("bat@gmail.com", "wrong-pass").status_code, 400)


class RealIpTests(TestCase):
    def ident(self, **headers):
        from django.test import RequestFactory
        from rest_framework.request import Request
        from rest_framework.throttling import AnonRateThrottle

        from config.middleware import RealIpMiddleware

        seen = {}
        RealIpMiddleware(lambda req: seen.setdefault("r", req))(RequestFactory().get("/", **headers))
        return AnonRateThrottle().get_ident(Request(seen["r"]))

    def test_throttle_uses_x_real_ip_and_ignores_spoofed_forwarded_for(self):
        self.assertEqual(self.ident(HTTP_X_REAL_IP="203.0.113.5", HTTP_X_FORWARDED_FOR="1.2.3.4"), "203.0.113.5")
        self.assertEqual(self.ident(HTTP_X_REAL_IP="203.0.113.5", HTTP_X_FORWARDED_FOR="9.9.9.9, 8.8.8.8"), "203.0.113.5")
        # nginx-гүй (local) үед REMOTE_ADDR; хуурамч XFF нөлөөлөхгүй
        self.assertEqual(self.ident(HTTP_X_FORWARDED_FOR="1.2.3.4"), "127.0.0.1")
        # Буруу утгатай X-Real-IP-г үл тооно
        self.assertEqual(self.ident(HTTP_X_REAL_IP="not-an-ip"), "127.0.0.1")


class ProfileTests(TestCase):
    def test_email_and_phone_cannot_be_changed_without_verification(self):
        user = User.objects.create_user("bat@gmail.com", "99001122", PASSWORD)
        client = APIClient()
        client.force_authenticate(user)
        r = client.patch(f"{API}/me/", {"email": "evil@gmail.com", "phone": "88880000", "full_name": "Бат-Эрдэнэ"}, format="json")
        self.assertEqual(r.status_code, 200)
        user.refresh_from_db()
        self.assertEqual((user.email, user.phone, user.full_name), ("bat@gmail.com", "99001122", "Бат-Эрдэнэ"))
