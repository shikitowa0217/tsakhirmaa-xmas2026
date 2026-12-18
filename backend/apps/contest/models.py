from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import models

from apps.accounts.validators import validate_phone
from apps.codes import CONTEST_PAYMENT_PREFIX, PAYMENT_CODE_BODY_LENGTH, unique_code

from .materials import default_slots


class MemberCount(models.IntegerChoices):
    ONE = 1, "1"  # зөвхөн ганцаарчилсан (карт тоглоом) маягтад
    THREE = 3, "3"
    FOUR = 4, "4"
    FIVE = 5, "5"
    SIX = 6, "6"
    SEVEN = 7, "7"


# Гишүүдийн тооноос хамаарах үзүүлбэрийн хугацаа (секунд).
# Удирдамжийн дагуу (3–7 гишүүн). Ганцаарчилсан бүртгэлд (1 тоглогч) үзүүлбэр байхгүй.
PERFORMANCE_SECONDS = {3: 120, 4: 180, 5: 240, 6: 300, 7: 360}
PERFORMANCE_LABELS = {3: "2 мин", 4: "3 мин", 5: "4 мин", 6: "5 мин", 7: "6 мин"}
MAX_MEMBERS = 7


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Төлбөр хүлээгдэж байна"
    PAID = "paid", "Төлбөр баталгаажсан"
    CANCELLED = "cancelled", "Цуцлагдсан"


# xmas2026 сайтаар бүртгэл авдаг цорын ганц тэмцээн (/contest/cosplay хуудас мөн энэ нэрээр хайна).
COSPLAY_SLUG = "cosplay"
# One Piece TCG — өөрийн тусдаа сайттай (repo-ийн optcg/, хаяг нь /optcg; API: apps/contest/optcg.py).
OPTCG_SLUG = "optcg"


class FormType(models.TextChoices):
    """Косплей (багаар), One Piece TCG (ганцаарчилсан) бүртгэлтэй, бусад тэмцээн зөвхөн удирдамжтай."""

    COSPLAY_TEAM = "cosplay_team", "Косплей (багийн) маягт"
    TCG_PLAYER = "tcg_player", "Карт тоглоом (ганцаарчилсан) маягт"
    # Дууны тэмцээн гэх мэт: сайт дээр зөвхөн удирдамж нь зарлагдана, бүртгэл сайтаар авахгүй.
    ANNOUNCEMENT = "announcement", "Зөвхөн удирдамж (сайтаар бүртгэхгүй)"


# Бүртгэл авдаг тэмцээн → маягт. Энд байхгүй тэмцээн сайтаар бүртгэл авахгүй.
REGISTRATION_FORMS = {COSPLAY_SLUG: FormType.COSPLAY_TEAM, OPTCG_SLUG: FormType.TCG_PLAYER}

# Өөрийн тусдаа сайттай тэмцээн: xmas2026-ийн сайт, /desk-д харагдахгүй. xmas2026-ийн админд бүртгэл нь
# харагдана (цуцалж болно), харин тохиргоог нь зөвхөн өөрийн сайтын админаас (/optcg/admin) засна.
SEPARATE_SITE_SLUGS = (OPTCG_SLUG,)


class ContestQuerySet(models.QuerySet):
    def main_site(self):
        """xmas2026 сайтад харагдах тэмцээнүүд — сайтын жагсаалт бүрт үүнийг ашиглана."""
        return self.exclude(slug__in=SEPARATE_SITE_SLUGS)


class Contest(models.Model):
    """Өдөрлөгийн нэг тэмцээн (косплей, бусад...). Хураамж, бүртгэлийн хугацаа тус бүртээ."""

    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="contests")
    name = models.CharField("Нэр", max_length=150)
    name_en = models.CharField("Нэр (англи)", max_length=150, blank=True)
    slug = models.SlugField("URL нэр")
    # Сайтын «Тэмцээний удирдамж» хэсгийн агуулга (apps.contest.rules) — зөвхөн админ панелаас засна.
    # Косплейн удирдамж сайтын кодонд тогтмол (frontend/src/lib/cosplayRules.ts); энд хадгалсан нь харагдахгүй.
    rules = models.JSONField("Удирдамжийн агуулга", default=dict, blank=True)
    rules_en = models.JSONField("Удирдамжийн агуулга (англи)", default=dict, blank=True)
    form_type = models.CharField("Бүртгэлийн маягт", max_length=30, choices=FormType.choices)
    fee = models.PositiveIntegerField("Оролцогчийн хураамж, нэг гишүүнд (₮)", default=0)
    registration_open = models.BooleanField("Бүртгэл нээлттэй", default=False)
    registration_deadline = models.DateTimeField("Бүртгэл хаагдах", null=True, blank=True)
    materials_deadline = models.DateTimeField(
        "Үзүүлбэрийн ая, зохиол байршуулах эцсийн хугацаа", null=True, blank=True,
        default=datetime(2026, 11, 30, 23, 59, tzinfo=ZoneInfo("Asia/Ulaanbaatar")),
    )
    max_teams = models.PositiveIntegerField("Бүртгүүлэх багийн дээд тоо", null=True, blank=True)
    # Оролцогчоос авах файлууд (нэр, төрөл, хэмжээ) — apps.contest.materials, зөвхөн админ панелаас засна.
    material_slots = models.JSONField("Материалын файлууд", default=default_slots, blank=True)
    is_published = models.BooleanField("Сайтад харуулах", default=True)
    position = models.PositiveSmallIntegerField("Дараалал", default=0)

    objects = ContestQuerySet.as_manager()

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
    def effective_rules_en(self) -> dict:
        from .rules import effective_rules

        return effective_rules(self.rules_en)

    @property
    def has_registration(self) -> bool:
        """Сайтаар шинэ бүртгэл авдаг эсэх — зөвхөн REGISTRATION_FORMS дахь тэмцээн."""
        return REGISTRATION_FORMS.get(self.slug) == self.form_type

    @property
    def is_solo(self) -> bool:
        """Ганцаарчилсан тэмцээн: нэг бүртгэл = нэг тоглогч (team_name-д тоглогчийн нэр хадгалагдана)."""
        return self.form_type == FormType.TCG_PLAYER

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
            self.has_registration
            and self.registration_open
            and not (self.registration_deadline and timezone.now() > self.registration_deadline)
            and not self.is_full
        )


class MaterialsStatus(models.TextChoices):
    NONE = "none", "Илгээгээгүй"
    SUBMITTED = "submitted", "Илгээсэн, хянагдаж байна"
    APPROVED = "approved", "Баталгаажсан"
    REJECTED = "rejected", "Засах шаардлагатай"


def materials_path(instance, filename):
    # Нийтэд нээлттэй биш (media нь nginx-ээр үйлчлэгдэхгүй), зөвхөн API-аар татна.
    # instance нь RegistrationFile (хуучин migration-уудад ContestRegistration).
    return f"contest/{getattr(instance, 'registration_id', instance.pk)}/{filename}"


def new_share_token() -> str:
    """Багийн бүртгэлийг гишүүддээ хуваалцах холбоосын таамаглашгүй токен."""
    import secrets

    return secrets.token_urlsafe(16)


class RegistrationQuerySet(models.QuerySet):
    def main_site(self):
        return self.exclude(contest__slug__in=SEPARATE_SITE_SLUGS)


class ContestRegistration(models.Model):
    contest = models.ForeignKey(Contest, on_delete=models.PROTECT, related_name="registrations")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="contest_registrations",
    )
    # Ганцаарчилсан тэмцээнд тоглогчийн нэр (member_count=1, нэг ContestMember дүр/фандомгүй).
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
    materials_status = models.CharField(
        "Материалын төлөв", max_length=20, choices=MaterialsStatus.choices, default=MaterialsStatus.NONE
    )
    materials_note = models.CharField("Админы тайлбар", max_length=500, blank=True)
    materials_submitted_at = models.DateTimeField("Материал илгээсэн", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = RegistrationQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Тэмцээний бүртгэл"
        verbose_name_plural = "Тэмцээний бүртгэлүүд"
        constraints = [
            models.UniqueConstraint(
                "contest", models.functions.Lower("team_name"),
                # Ганцаарчилсан бүртгэлд тоглогчийн нэр давхцаж болно.
                condition=~models.Q(status="cancelled") & models.Q(member_count__gt=1),
                name="unique_active_team_name_per_contest",
            )
        ]

    @property
    def performance_seconds(self) -> int:
        return PERFORMANCE_SECONDS.get(self.member_count, 0)

    @property
    def performance_label(self) -> str:
        return PERFORMANCE_LABELS.get(self.member_count, "")

    @property
    def paid_amount(self) -> int:
        """Орсон төлбөрөөс буцаасан дүнг хассан цэвэр дүн."""
        return int(sum(p.amount for p in self.payments.all()) - sum(r.amount for r in self.refunds.all()))

    @property
    def refunded_amount(self) -> int:
        return int(sum(r.amount for r in self.refunds.all()))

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


class RegistrationFile(models.Model):
    """Бүртгэлийн нэг материалын файл — тэмцээний material_slots-ийн нэг хэсэгт нэг файл."""

    registration = models.ForeignKey(ContestRegistration, on_delete=models.CASCADE, related_name="files")
    slot = models.CharField("Хэсгийн түлхүүр", max_length=40)
    # Хэсгийг тохиргооноос хассан ч файл ямар нэртэй байсан нь харагдана.
    label = models.CharField("Хэсгийн нэр", max_length=150)
    file = models.FileField("Файл", upload_to=materials_path, max_length=255)
    uploaded_at = models.DateTimeField("Илгээсэн", auto_now=True)

    class Meta:
        verbose_name = "Материалын файл"
        verbose_name_plural = "Материалын файлууд"
        constraints = [models.UniqueConstraint("registration", "slot", name="unique_file_per_slot")]

    def __str__(self):
        return f"{self.registration.team_name}: {self.label}"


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
