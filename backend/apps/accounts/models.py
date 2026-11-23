from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from .validators import normalize_phone, validate_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, phone, password=None, **extra):
        if not email or not phone:
            raise ValueError("Имэйл болон утасны дугаар заавал шаардлагатай.")
        user = self.model(
            email=self.normalize_email(email).lower(),
            phone=normalize_phone(phone),
            **extra,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, phone, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(email, phone, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Имэйл эсвэл утасны дугаараар нэвтэрдэг хэрэглэгч."""

    email = models.EmailField("Имэйл", unique=True)
    phone = models.CharField("Утас", max_length=8, unique=True, validators=[validate_phone])
    full_name = models.CharField("Нэр", max_length=150, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_contest_manager = models.BooleanField(
        "Тэмцээн хариуцагч", default=False,
        help_text="Зөвхөн тэмцээний бүртгэлийн самбарт (/xmas2026/desk) хандана. Бусад админ хэсэгт хандахгүй.",
    )
    is_gate_staff = models.BooleanField(
        "Үүдний ажилтан", default=False,
        help_text="Зөвхөн тасалбар уншуулна (QR уншигч апп). Бусад админ хэсэгт хандахгүй.",
    )
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["phone"]

    class Meta:
        verbose_name = "Хэрэглэгч"
        verbose_name_plural = "Хэрэглэгчид"

    def clean(self):
        super().clean()
        self.email = self.__class__.objects.normalize_email(self.email).lower()
        self.phone = normalize_phone(self.phone)

    def __str__(self):
        return f"{self.email} ({self.phone})"


class PasswordResetCode(models.Model):
    """Нууц үг сэргээх нэг удаагийн код (OTP). Кодыг өөрийг нь биш, зөвхөн HMAC-ийг хадгална."""

    class Channel(models.TextChoices):
        EMAIL = "email", "Имэйл"
        SMS = "sms", "SMS"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_reset_codes")
    channel = models.CharField(max_length=8, choices=Channel.choices)
    salt = models.CharField(max_length=32)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    request_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Нууц үг сэргээх код"
        verbose_name_plural = "Нууц үг сэргээх кодууд"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user_id} {self.channel} {self.created_at:%Y-%m-%d %H:%M}"


class PendingRegistration(models.Model):
    """Имэйл, утсаа баталгаажуулж дуусаагүй бүртгэл. Хоёр код зөв бол хэрэглэгч үүснэ.

    Нууц үгийг hash хэлбэрээр, кодуудыг HMAC хэлбэрээр л хадгална.
    """

    token = models.CharField(max_length=64, unique=True)
    email = models.EmailField()
    phone = models.CharField(max_length=8)
    full_name = models.CharField(max_length=150, blank=True)
    password = models.CharField(max_length=128)
    email_salt = models.CharField(max_length=32)
    email_hash = models.CharField(max_length=64)
    email_expires_at = models.DateTimeField()
    phone_salt = models.CharField(max_length=32)
    phone_hash = models.CharField(max_length=64)
    phone_expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField()
    request_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Баталгаажаагүй бүртгэл"
        verbose_name_plural = "Баталгаажаагүй бүртгэлүүд"

    def __str__(self):
        return f"{self.email} / {self.phone}"


class OtpDelivery(models.Model):
    """Илгээсэн OTP бүрийн тэмдэглэл — хүлээн авагч (имэйл/утас) тус бүрийн хязгаарт ашиглана."""

    channel = models.CharField(max_length=8)
    destination = models.CharField(max_length=254, db_index=True)
    purpose = models.CharField(max_length=16)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    request_ip = models.GenericIPAddressField(null=True, blank=True)


class LoginFailure(models.Model):
    """Буруу нэвтрэх оролдлого. `key` — бүртгэл байвал хэрэглэгчийн id, үгүй бол оруулсан нэр."""

    key = models.CharField(max_length=300, db_index=True)
    ip = models.CharField(max_length=45, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["key", "ip", "created_at"])]


class OutgoingMessage(models.Model):
    """Илгээх дараалал: OTP код, нууц үг солигдсон мэдэгдэл. Worker (`manage.py run_worker`) илгээгээд устгана.

    Код агуулдаг тул `payload`-ийг шифрлэж хадгална. Хугацаа нь дууссан мессежийг илгээхгүй, устгана.
    """

    channel = models.CharField(max_length=8)  # email / sms
    destination = models.CharField(max_length=254)
    purpose = models.CharField(max_length=16)  # register / reset / changed / materials
    payload = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    next_try_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "Илгээх мессеж"
        verbose_name_plural = "Илгээх дараалал"

    def __str__(self):
        return f"{self.channel} {self.purpose} {self.created_at:%Y-%m-%d %H:%M}"
