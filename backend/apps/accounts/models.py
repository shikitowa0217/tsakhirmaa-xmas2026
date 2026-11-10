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
