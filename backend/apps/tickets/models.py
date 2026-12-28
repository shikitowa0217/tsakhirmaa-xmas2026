import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.validators import validate_phone
from apps.codes import TICKET_NUMBER_LENGTH, TICKET_PAYMENT_CODE_LENGTH, unique_code


MAX_PEOPLE_PER_TICKET = 20


class TicketType(models.Model):
    """Админ оруулах тасалбарын төрөл."""

    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="ticket_types")
    name = models.CharField("Тасалбарын нэр", max_length=150)
    description = models.TextField("Тайлбар", blank=True)
    name_en = models.CharField("Тасалбарын нэр (англи)", max_length=150, blank=True)
    description_en = models.TextField("Тайлбар (англи)", blank=True)
    price = models.PositiveIntegerField("Үнэ (₮)")
    # Зөвхөн харуулахад: сайтад дундуур нь зурж, хөнгөлөлтийн хувийг бодож харуулна. Төлөх дүнд нөлөөлөхгүй.
    original_price = models.PositiveIntegerField("Хямдрахаас өмнөх үнэ (₮)", null=True, blank=True)
    # Хугацаатай хямдрал: [discount_start, discount_end) хооронд price-ийн оронд discount_price-аар зарна.
    # Гурвуулаа хоосон бол хямдралгүй. Захиалга үүсэх үеийн үнэ хадгалагдах тул хямдрал дуусахад захиалсан дүн өөрчлөгдөхгүй.
    discount_price = models.PositiveIntegerField(
        "Хугацаатай хямдралын үнэ (₮)", null=True, blank=True, validators=[MinValueValidator(1)]
    )
    discount_start = models.DateTimeField("Хямдрал эхлэх", null=True, blank=True)
    discount_end = models.DateTimeField("Хямдрал дуусах", null=True, blank=True)
    sales_limit = models.PositiveIntegerField("Борлуулах хязгаар (ширхэг)")
    sales_end = models.DateTimeField("Борлуулах сүүлийн өдөр")
    max_per_order = models.PositiveSmallIntegerField("Нэг захиалгад дээд тал нь", default=10)
    # Ж: гэр бүлийн тасалбар = 4 хүн. Хязгаар, үлдэгдэл тасалбарын ширхэгээр; QR/үүдэнд хүний тоогоор.
    people_per_ticket = models.PositiveSmallIntegerField(
        "Нэг тасалбарт тооцох хүний тоо", default=1, validators=[MinValueValidator(1), MaxValueValidator(MAX_PEOPLE_PER_TICKET)]
    )
    # False бол энэ тасалбарт промо код хэрэглэх боломжгүй (ж: аль хэдийн хямдруулсан тасалбар).
    allows_promo = models.BooleanField("Промо код хэрэглэж болно", default=True)
    is_active = models.BooleanField("Идэвхтэй", default=True)

    class Meta:
        ordering = ["price", "id"]
        verbose_name = "Тасалбарын төрөл"
        verbose_name_plural = "Тасалбарын төрлүүд"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(discount_price=None, discount_start=None, discount_end=None)
                # NULL-тэй харьцуулалт CHECK-ийг өнгөрөөдөг тул гурвууланг нь isnull-ээр тодорхой шалгана.
                | models.Q(
                    discount_price__isnull=False, discount_start__isnull=False, discount_end__isnull=False,
                    discount_end__gt=models.F("discount_start"),
                ),
                name="ticket_type_discount_period",
                violation_error_message="Хямдралын үнэ, эхлэх, дуусах хугацааг бүгдийг оруулна. Дуусах нь эхлэхээс хойш байна.",
            ),
            models.CheckConstraint(
                condition=models.Q(discount_price=None) | models.Q(discount_price__lt=models.F("price")),
                name="ticket_type_discount_below_price",
                violation_error_message="Хямдралын үнэ ердийн үнээс бага байх ёстой.",
            ),
        ]

    def __str__(self):
        return f"{self.name} — {self.price:,}₮"

    @property
    def reserved_count(self) -> int:
        """Төлөгдөөгүй (pending) болон төлсөн захиалгын тасалбарууд хязгаарт тооцогдоно."""
        return self.orders.exclude(status=OrderStatus.CANCELLED).aggregate(n=Sum("quantity"))["n"] or 0

    @property
    def remaining(self) -> int:
        return max(self.sales_limit - self.reserved_count, 0)

    @property
    def is_on_sale(self) -> bool:
        return self.is_active and timezone.now() <= self.sales_end

    @property
    def discount_status(self) -> str | None:
        """Хугацаатай хямдрал: scheduled — эхлээгүй, active — одоо үйлчилж байгаа, ended — дууссан, None — тохируулаагүй."""
        if self.discount_price is None:
            return None
        now = timezone.now()
        if now < self.discount_start:
            return "scheduled"
        return "active" if now < self.discount_end else "ended"

    @property
    def current_price(self) -> int:
        """Яг одоо захиалахад төлөх нэгж үнэ."""
        return self.discount_price if self.discount_status == "active" else self.price

    @property
    def full_price(self) -> int:
        """Ямар ч хямдралгүй үнэ. Төлөх үнээс их бол сайтад дундуур нь зурж харуулна."""
        return self.original_price or self.price


class OrderStatus(models.TextChoices):
    PENDING = "pending", "Төлбөр хүлээгдэж буй"
    PAID = "paid", "Төлбөр баталгаажсан"
    CANCELLED = "cancelled", "Цуцлагдсан"


class PaymentMethod(models.TextChoices):
    QPAY = "qpay", "QPay"
    BANK = "bank", "Дансаар шилжүүлэх"


PROMO_CODE_RE = r"^[A-Z0-9_-]{3,30}$"


def normalize_promo_code(value: str) -> str:
    return (value or "").strip().upper()


class PromoCode(models.Model):
    """Тасалбарын хөнгөлөлтийн код (админ тохируулна).

    Нэг захиалга = нэг удаа ашиглалт (тасалбарын тооноос үл хамаарна). Цуцлагдсан захиалга тоолохгүй —
    тасалбарын хязгаартай (reserved_count) адил зарчмаар ашиглалт буцаж чөлөөлөгдөнө.
    """

    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Хувиар (%)"
        AMOUNT = "amount", "Тогтмол дүнгээр (нэг тасалбарт, ₮)"

    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="promo_codes")
    code = models.CharField("Код", max_length=30, validators=[RegexValidator(PROMO_CODE_RE)])
    discount_type = models.CharField("Хөнгөлөлтийн төрөл", max_length=10, choices=DiscountType.choices)
    discount_value = models.PositiveIntegerField("Хөнгөлөлтийн хэмжээ", validators=[MinValueValidator(1)])
    usage_limit = models.PositiveIntegerField(
        "Нийт ашиглах тоо", null=True, blank=True, validators=[MinValueValidator(1)],
        help_text="Хоосон бол хязгааргүй. Нэг захиалга = нэг удаа.",
    )
    is_active = models.BooleanField("Идэвхтэй", default=True)
    note = models.CharField("Тайлбар (зөвхөн админд)", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Промо код"
        verbose_name_plural = "Промо кодууд"
        constraints = [
            models.UniqueConstraint(fields=["event", "code"], name="promo_code_unique_per_event"),
            models.CheckConstraint(
                condition=~models.Q(discount_type="percent") | models.Q(discount_value__lte=100),
                name="promo_percent_max_100",
            ),
        ]

    def __str__(self):
        return f"{self.code} ({self.discount_label})"

    def save(self, *args, **kwargs):
        self.code = normalize_promo_code(self.code)
        super().save(*args, **kwargs)

    @property
    def discount_label(self) -> str:
        if self.discount_type == self.DiscountType.PERCENT:
            return f"-{self.discount_value}%"
        return f"-{self.discount_value:,}₮ / тасалбар"

    @property
    def used_count(self) -> int:
        return self.orders.exclude(status=OrderStatus.CANCELLED).count()

    @property
    def remaining_uses(self) -> int | None:
        if self.usage_limit is None:
            return None
        return max(self.usage_limit - self.used_count, 0)

    def discount_for(self, unit_price: int, quantity: int) -> int:
        """Захиалгын нийт хөнгөлөлт (₮). Нийт үнээс хэтрэхгүй; хувийн бутархайг доош тоймлоно."""
        total = unit_price * quantity
        if self.discount_type == self.DiscountType.PERCENT:
            return total * min(self.discount_value, 100) // 100
        return min(self.discount_value, unit_price) * quantity


def new_guest_token() -> str:
    return secrets.token_urlsafe(32)


class TicketOrder(models.Model):
    """Тасалбарын захиалга. Төлбөр баталгаажих хүртэл pending; expires_at хүртэл төлөгдөхгүй бол цуцлагдана.

    Хугацаа: үүсгэхэд ORDER_TTL_MINUTES, дансаар шилжүүлэхийг сонговол UNPAID_ORDER_TTL_HOURS (checkout.py).

    payment_code — гүйлгээний утгад бичих 6 оронтой код. Хуулгаас энэ кодоор захиалгыг олно.
    """

    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT, related_name="orders")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="ticket_orders"
    )
    # Нэвтрэхгүйгээр захиалсан хүн захиалга, тасалбараа энэ токеноор л харна (бүртгэлтэй бол хоосон).
    guest_token = models.CharField("Зочны токен", max_length=64, unique=True, null=True, blank=True, editable=False)
    # Зочин холбоо барих мэдээллээ төлөхийн өмнө оруулна — тэр хүртэл хоосон.
    full_name = models.CharField("Нэр", max_length=150, blank=True)
    phone = models.CharField("Утас", max_length=8, blank=True, validators=[validate_phone])
    email = models.EmailField("Имэйл", blank=True)
    quantity = models.PositiveSmallIntegerField("Тоо ширхэг")
    # Захиалах үеийн утга — дараа нь төрлийн тохиргоо өөрчлөгдсөн ч энэ захиалгад нөлөөлөхгүй.
    people_per_ticket = models.PositiveSmallIntegerField("Нэг тасалбарт тооцох хүний тоо", default=1)
    unit_price = models.PositiveIntegerField("Нэгж үнэ (₮)")
    # Захиалах үеийн хөнгөлөлт — кодын тохиргоо дараа нь өөрчлөгдсөн ч энэ захиалгын дүн хэвээр.
    # amount_due = unit_price × quantity − discount_amount.
    promo_code = models.ForeignKey(
        PromoCode, on_delete=models.PROTECT, null=True, blank=True, related_name="orders", verbose_name="Промо код"
    )
    discount_amount = models.PositiveIntegerField("Хөнгөлөлт (₮)", default=0)
    amount_due = models.PositiveIntegerField("Төлөх дүн (₮)")
    payment_code = models.CharField("Гүйлгээний утгын код", max_length=10, unique=True, editable=False)
    status = models.CharField("Төлөв", max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    payment_method = models.CharField(
        "Сонгосон төлбөрийн арга", max_length=10, choices=PaymentMethod.choices, blank=True,
        help_text="Хоосон бол захиалагч «Төлбөр төлөх» товч дараагүй байна.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField("Төлөх хугацаа")
    paid_at = models.DateTimeField("Төлсөн огноо", null=True, blank=True)
    # Төлөх хугацаа дуусч worker цуцалсан (админ/хэрэглэгч цуцалснаас ялгана). Хуулга оройтож импортлогдоход
    # гүйлгээ нь хугацаандаа орсон бол payments.services.auto_match захиалгыг автоматаар сэргээнэ.
    expired = models.BooleanField("Хугацаа дуусч цуцлагдсан", default=False)
    # Админы олгосон үнэгүй (бэлэг, урилга) тасалбар — төлбөргүй, шууд баталгаажна.
    is_gift = models.BooleanField("Үнэгүй тасалбар", default=False)
    gift_note = models.CharField("Тайлбар (хэнд, яагаад)", max_length=200, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name="Олгосон админ",
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Тасалбарын захиалга"
        verbose_name_plural = "Тасалбарын захиалгууд"

    def save(self, *args, **kwargs):
        if not self.payment_code:
            self.payment_code = unique_code(TicketOrder, "payment_code", TICKET_PAYMENT_CODE_LENGTH, mixed=True)
        super().save(*args, **kwargs)

    @property
    def paid_amount(self) -> int:
        """Орсон төлбөрөөс буцаасан дүнг хассан цэвэр дүн."""
        return int(sum(p.amount for p in self.payments.all()) - sum(r.amount for r in self.refunds.all()))

    @property
    def refunded_amount(self) -> int:
        return int(sum(r.amount for r in self.refunds.all()))

    @property
    def buyer_name(self) -> str:
        """Захиалагчийн нэр. Нэрийг хадгалдаг болохоос өмнөх захиалгад бүртгэлийнх нь нэр."""
        return self.full_name or (self.user.full_name if self.user else "")

    @property
    def people(self) -> int:
        """Энэ захиалгаар нэвтрэх хүний тоо (ширхэг × нэг тасалбарт тооцох хүн)."""
        return self.quantity * self.people_per_ticket

    def __str__(self):
        return f"{self.payment_code} — {self.ticket_type.name} x{self.quantity}"


class Ticket(models.Model):
    """Төлбөр баталгаажсан захиалгад үүсэх тасалбар. Нэг тасалбар `quantity` хүнд хүчинтэй.

    number — 8 оронтой давтагдахгүй дугаар; QR дотор шифрлэгдсэн байдлаар л гарна.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Хүчинтэй"
        USED = "used", "Ашиглагдсан"
        CANCELLED = "cancelled", "Цуцлагдсан"

    order = models.OneToOneField(TicketOrder, on_delete=models.CASCADE, related_name="ticket")
    number = models.CharField("Тасалбарын дугаар", max_length=TICKET_NUMBER_LENGTH, unique=True, editable=False)
    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT, related_name="tickets")
    quantity = models.PositiveSmallIntegerField("Хүний тоо")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets"
    )
    phone = models.CharField("Утас", max_length=8, validators=[validate_phone])
    email = models.EmailField("Имэйл")
    status = models.CharField("Төлөв", max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField("Ашигласан огноо", null=True, blank=True)
    email_sent_at = models.DateTimeField("Имэйл илгээсэн", null=True, blank=True)
    # Worker (`manage.py run_worker`) email_sent_at хоосон тасалбарын имэйлийг илгээнэ; алдаа гарвал хойшлуулж дахин оролдоно.
    email_attempts = models.PositiveSmallIntegerField("Имэйл илгээх оролдлого", default=0)
    email_next_try_at = models.DateTimeField("Дахин оролдох", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Тасалбар"
        verbose_name_plural = "Тасалбарууд"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = unique_code(Ticket, "number", TICKET_NUMBER_LENGTH)
        super().save(*args, **kwargs)

    @property
    def qr_token(self) -> str:
        from .qr import make_qr_token

        return make_qr_token(self.number)

    def __str__(self):
        return f"{self.number} ({self.ticket_type.name} × {self.quantity})"
