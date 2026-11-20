import re
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import otp
from apps.accounts.models import PasswordResetCode, User

API = "/xmas2026/api/auth"
OLD = "Str0ng-pass!"
NEW = "Shine-nuuts-2026"


def run_now(fn, *args):
    fn(*args)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", SMS_API_URL="")
@patch("apps.accounts.otp.dispatch", run_now)
class PasswordResetTests(TestCase):
    def setUp(self):
        cache.clear()  # IP throttle тестүүдийн хооронд хуримтлагдахгүй
        self.client = APIClient()
        self.user = User.objects.create_user("bat@gmail.com", "94666851", OLD, full_name="Бат")
        self.sms = []
        sms_patch = patch("apps.accounts.otp.send_sms", lambda phone, msg: self.sms.append((phone, msg)))
        sms_patch.start()
        self.addCleanup(sms_patch.stop)

    def request(self, identifier):
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(f"{API}/password-reset/request/", {"identifier": identifier}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def confirm(self, identifier, code, password=NEW):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"{API}/password-reset/confirm/", {"identifier": identifier, "code": code, "password": password}, format="json",
            )

    def email_code(self):
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def sms_code(self):
        return re.search(r"\b(\d{6})\b", self.sms[-1][1]).group(1)

    def login(self, password):
        return self.client.post(f"{API}/login/", {"identifier": "bat@gmail.com", "password": password}, format="json")

    def test_email_flow_resets_password_and_revokes_old_tokens(self):
        old_access = self.login(OLD).json()["access"]
        body = self.request("Bat@Gmail.com")
        self.assertEqual(body["channel"], "email")
        self.assertEqual(len(mail.outbox), 1)
        code = self.email_code()

        r = self.confirm("bat@gmail.com", code)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("access", r.json())
        self.assertEqual(r.json()["user"]["email"], "bat@gmail.com")
        # Солигдсон мэдэгдэл имэйлээр явна
        self.assertEqual(mail.outbox[-1].subject, "Нууц үг солигдлоо")

        self.assertEqual(self.login(OLD).status_code, 400)
        self.assertEqual(self.login(NEW).status_code, 200)
        # Хуучин token хүчингүй
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get(f"{API}/me/").status_code, 401)
        self.client.credentials()
        # Кодыг дахин ашиглах боломжгүй
        self.assertEqual(self.confirm("bat@gmail.com", code, "Busad-nuuts-77").status_code, 400)

    def test_sms_flow_with_phone(self):
        body = self.request("+976 9466-6851")
        self.assertEqual(body["channel"], "sms")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(self.sms[0][0], "94666851")
        r = self.confirm("94666851", self.sms_code())
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.login(NEW).status_code, 200)

    def test_unknown_account_gets_same_response_and_nothing_sent(self):
        known = self.request("bat@gmail.com")
        cache.clear()
        unknown = self.request("nobody@gmail.com")
        self.assertEqual(known, unknown)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(PasswordResetCode.objects.count(), 1)
        self.assertEqual(self.confirm("nobody@gmail.com", "123456").status_code, 400)

    def test_code_is_not_stored_in_plaintext(self):
        self.request("bat@gmail.com")
        code = self.email_code()
        row = PasswordResetCode.objects.get()
        self.assertNotIn(code, row.code_hash)
        self.assertEqual(len(row.code_hash), 64)

    def test_too_many_wrong_attempts_burns_the_code(self):
        self.request("bat@gmail.com")
        code = self.email_code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(otp.MAX_ATTEMPTS):
            self.assertEqual(self.confirm("bat@gmail.com", wrong).status_code, 400)
        self.assertEqual(self.confirm("bat@gmail.com", code).status_code, 400)
        self.assertEqual(self.login(OLD).status_code, 200)

    def test_weak_password_does_not_spend_an_attempt(self):
        self.request("bat@gmail.com")
        r = self.confirm("bat@gmail.com", "000000", "12345678")
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.json())
        self.assertEqual(PasswordResetCode.objects.get().attempts, 0)

    def test_expired_code_fails(self):
        self.request("bat@gmail.com")
        code = self.email_code()
        PasswordResetCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.confirm("bat@gmail.com", code).status_code, 400)

    def test_new_code_invalidates_previous_and_cooldown_applies(self):
        self.request("bat@gmail.com")
        first = self.email_code()
        # 60 секундийн дотор дахин хүсэхэд шинэ код илгээхгүй
        self.request("bat@gmail.com")
        self.assertEqual(len(mail.outbox), 1)
        PasswordResetCode.objects.update(created_at=timezone.now() - timedelta(seconds=61))
        self.request("bat@gmail.com")
        self.assertEqual(len(mail.outbox), 2)
        second = self.email_code()
        if first != second:
            self.assertEqual(self.confirm("bat@gmail.com", first).status_code, 400)
        self.assertEqual(self.confirm("bat@gmail.com", second).status_code, 200)

    def test_hourly_limit_per_user(self):
        past = timezone.now() - timedelta(minutes=30)
        for _ in range(otp.MAX_PER_HOUR):
            PasswordResetCode.objects.create(user=self.user, channel="email", salt="x", code_hash="y",
                                             created_at=past, expires_at=past)
        self.request("bat@gmail.com")
        self.assertEqual(len(mail.outbox), 0)

    def test_ip_throttle(self):
        for _ in range(10):
            self.client.post(f"{API}/password-reset/request/", {"identifier": "x@gmail.com"}, format="json")
        r = self.client.post(f"{API}/password-reset/request/", {"identifier": "x@gmail.com"}, format="json")
        self.assertEqual(r.status_code, 429)

    def test_invalid_phone_is_rejected(self):
        r = self.client.post(f"{API}/password-reset/request/", {"identifier": "123"}, format="json")
        self.assertEqual(r.status_code, 400)


class SmsApiTests(TestCase):
    @override_settings(SMS_API_URL="http://sms.example/getSms/{phone}/?sms={msg}&call_from=erp")
    def test_url_is_encoded(self):
        res = MagicMock(status=200)
        res.read.return_value = b'{"status":"success"}'
        res.__enter__.return_value = res
        with patch("apps.accounts.otp.urlopen", return_value=res) as urlopen:
            otp.send_sms("94666851", "kod 123456 & test")
        url = urlopen.call_args.args[0].full_url
        self.assertEqual(url, "http://sms.example/getSms/94666851/?sms=kod%20123456%20%26%20test&call_from=erp")

    @override_settings(SMS_API_URL="http://sms.example/getSms/{phone}/?sms={msg}")
    def test_gateway_failure_raises(self):
        res = MagicMock(status=200)
        res.read.return_value = b'{"status":"error"}'
        res.__enter__.return_value = res
        with patch("apps.accounts.otp.urlopen", return_value=res), self.assertRaises(RuntimeError):
            otp.send_sms("94666851", "kod")
