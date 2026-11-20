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
