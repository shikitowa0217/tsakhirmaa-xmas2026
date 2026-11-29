from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import models

from apps.accounts.validators import validate_phone
from apps.codes import CONTEST_PAYMENT_PREFIX, PAYMENT_CODE_BODY_LENGTH, unique_code


class MemberCount(models.IntegerChoices):
    THREE = 3, "3"
    FOUR = 4, "4"
    FIVE = 5, "5"
    SIX = 6, "6"
    SEVEN = 7, "7"


# Гишүүдийн тооноос хамаарах үзүүлбэрийн хугацаа (секунд).
# Удирдамжийн дагуу (3–7 гишүүн).
PERFORMANCE_SECONDS = {3: 120, 4: 180, 5: 240, 6: 300, 7: 360}
PERFORMANCE_LABELS = {3: "2 мин", 4: "3 мин", 5: "4 мин", 6: "5 мин", 7: "6 мин"}
MAX_MEMBERS = 7


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Төлбөр хүлээгдэж байна"
    PAID = "paid", "Төлбөр баталгаажсан"
    CANCELLED = "cancelled", "Цуцлагдсан"


class FormType(models.TextChoices):
    """Тэмцээн бүр өөрийн бүртгэлийн маягттай. Шинэ төрлийн тэмцээн нэмэхэд энд маягт нэмнэ."""

    COSPLAY_TEAM = "cosplay_team", "Косплей (багийн) маягт"


class Contest(models.Model):
    """Өдөрлөгийн нэг тэмцээн (косплей, бусад...). Хураамж, бүртгэлийн хугацаа тус бүртээ."""

    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="contests")
    name = models.CharField("Нэр", max_length=150)
    slug = models.SlugField("URL нэр")
    description = models.TextField("Удирдамж", blank=True, help_text="Тэмцээний хуудсанд харагдах удирдамж (мөр бүр шинэ мөрөөр).")
    # Сайтын «Тэмцээний удирдамж» хэсгийн засагдах агуулга (apps.contest.rules). Хоосон бол анхны утгаар.
    rules = models.JSONField("Удирдамжийн агуулга", default=dict, blank=True)
    form_type = models.CharField("Бүртгэлийн маягт", max_length=30, choices=FormType.choices)
    fee = models.PositiveIntegerField("Оролцогчийн хураамж, нэг гишүүнд (₮)", default=0)
    registration_open = models.BooleanField("Бүртгэл нээлттэй", default=False)
    registration_deadline = models.DateTimeField("Бүртгэл хаагдах", null=True, blank=True)
    materials_deadline = models.DateTimeField(
        "Үзүүлбэрийн ая, зохиол байршуулах эцсийн хугацаа", null=True, blank=True,
        default=datetime(2026, 11, 30, 23, 59, tzinfo=ZoneInfo("Asia/Ulaanbaatar")),
    )
    max_teams = models.PositiveIntegerField("Бүртгүүлэх багийн дээд тоо", null=True, blank=True)
    is_published = models.BooleanField("Сайтад харуулах", default=True)
    position = models.PositiveSmallIntegerField("Дараалал", default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "Тэмцээн"
        verbose_name_plural = "Тэмцээнүүд"
        constraints = [models.UniqueConstraint("event", "slug", name="unique_contest_slug_per_event")]

    def __str__(self):
        return self.name

    @property
    def effective_rules(self) -> dict:
        from .rules import effective_rules

        return effective_rules(self.rules)

    @property
    def active_teams(self) -> int:
        return self.registrations.exclude(status="cancelled").count()

    @property
    def is_full(self) -> bool:
        return self.max_teams is not None and self.active_teams >= self.max_teams

    @property
    def is_accepting(self) -> bool:
        from django.utils import timezone

        return (
            self.registration_open
            and not (self.registration_deadline and timezone.now() > self.registration_deadline)
            and not self.is_full
        )


class MaterialsStatus(models.TextChoices):
    NONE = "none", "Илгээгээгүй"
    SUBMITTED = "submitted", "Илгээсэн, хянагдаж байна"
    APPROVED = "approved", "Баталгаажсан"
    REJECTED = "rejected", "Засах шаардлагатай"


AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
# Үзүүлбэрийн ая нь видео бичлэг ч байж болно.
VIDEO_EXTENSIONS = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
SCRIPT_EXTENSIONS = (".pdf", ".doc", ".docx", ".txt", ".odt")
MAX_AUDIO_BYTES = 30 * 1024 * 1024
MAX_VIDEO_BYTES = 150 * 1024 * 1024
MAX_SCRIPT_BYTES = 10 * 1024 * 1024


def materials_path(instance, filename):
    # Нийтэд нээлттэй биш (media нь nginx-ээр үйлчлэгдэхгүй), зөвхөн API-аар татна.
    return f"contest/{instance.pk}/{filename}"


def new_share_token() -> str:
    """Багийн бүртгэлийг гишүүддээ хуваалцах холбоосын таамаглашгүй токен."""
    import secrets

    return secrets.token_urlsafe(16)


class ContestRegistration(models.Model):
    contest = models.ForeignKey(Contest, on_delete=models.PROTECT, related_name="registrations")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="contest_registrations",
    )
    team_name = models.CharField("Багийн нэр", max_length=150)
    contact_email = models.EmailField("Холбоо барих имэйл")
    contact_phone = models.CharField("Холбоо барих утас", max_length=8, validators=[validate_phone])
    member_count = models.PositiveSmallIntegerField("Гишүүдийн тоо", choices=MemberCount.choices)
    fee_per_member = models.PositiveIntegerField("Нэг гишүүний хураамж (₮)", default=0)
    payment_code = models.CharField("Төлбөрийн код", max_length=10, unique=True, editable=False)
    # Холбоос эзэмшсэн хүн нэвтрэхгүйгээр бүртгэл, төлбөрийн мэдээллийг харна.
    share_token = models.CharField("Хуваалцах токен", max_length=32, unique=True, editable=False, default=new_share_token)
    amount_due = models.PositiveIntegerField("Нийт төлөх дүн (₮)", help_text="Нэг гишүүний хураамж × гишүүдийн тоо")
    status = models.CharField("Төлөв", max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    paid_at = models.DateTimeField("Төлсөн огноо", null=True, blank=True)
    audio_file = models.FileField("Үзүүлбэрийн ая / бичлэг", upload_to=materials_path, blank=True, max_length=255)
    script_file = models.FileField("Зохиол", upload_to=materials_path, blank=True, max_length=255)
    materials_status = models.CharField(
        "Ая, зохиолын төлөв", max_length=20, choices=MaterialsStatus.choices, default=MaterialsStatus.NONE
    )
    materials_note = models.CharField("Админы тайлбар", max_length=500, blank=True)
    materials_submitted_at = models.DateTimeField("Ая, зохиол илгээсэн", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Тэмцээний бүртгэл"
        verbose_name_plural = "Тэмцээний бүртгэлүүд"
        constraints = [
            models.UniqueConstraint(
                "contest", models.functions.Lower("team_name"),
                condition=~models.Q(status="cancelled"),
                name="unique_active_team_name_per_contest",
            )
        ]

    @property
    def performance_seconds(self) -> int:
        return PERFORMANCE_SECONDS[self.member_count]

    @property
    def performance_label(self) -> str:
        return PERFORMANCE_LABELS[self.member_count]

    @property
    def paid_amount(self) -> int:
        return int(sum(p.amount for p in self.payments.all()))

    @property
    def remaining_amount(self) -> int:
        return max(self.amount_due - self.paid_amount, 0)

    @property
    def covered_members(self) -> int:
        """Орсон төлбөрөөр хэдэн гишүүний хураамж хаагдсан (багийн кодоор хэсэгчлэн төлж болно)."""
        count = self.members.count()
        if self.status == "paid" or not self.fee_per_member:
            return count
        return min(count, self.paid_amount // self.fee_per_member)

    def save(self, *args, **kwargs):
        if not self.payment_code:
            self.payment_code = unique_code(
                ContestRegistration, "payment_code", PAYMENT_CODE_BODY_LENGTH, CONTEST_PAYMENT_PREFIX
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.contest}: {self.team_name} [{self.payment_code}]"


class ContestMember(models.Model):
    """Багийн гишүүн."""

    registration = models.ForeignKey(ContestRegistration, on_delete=models.CASCADE, related_name="members")
    position = models.PositiveSmallIntegerField("Дараалал", default=0)
    name = models.CharField("Нэр", max_length=150)
    character = models.CharField("Дүр", max_length=150)
    fandom = models.CharField("Фандом", max_length=150)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "Гишүүн"
        verbose_name_plural = "Гишүүд"

    def __str__(self):
        return f"{self.name} — {self.character} ({self.fandom})"
