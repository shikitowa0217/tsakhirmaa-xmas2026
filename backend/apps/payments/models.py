from django.conf import settings
from django.db import models
from django.db.models import Q


class BankStatement(models.Model):
    """Импортлосон нэг хуулга файл."""

    file_name = models.CharField("Файлын нэр", max_length=255)
    file_sha256 = models.CharField("Файлын hash", max_length=64, unique=True)
    account_number = models.CharField("Дансны дугаар", max_length=34)
    period_start = models.DateField("Хамрах хугацаа (эхлэх)")
    period_end = models.DateField("Хамрах хугацаа (дуусах)")
    opening_balance = models.DecimalField("Эхний үлдэгдэл", max_digits=16, decimal_places=2)
    closing_balance = models.DecimalField("Эцсийн үлдэгдэл", max_digits=16, decimal_places=2)
    total_credit = models.DecimalField("Нийт орлого", max_digits=16, decimal_places=2)
    total_debit = models.DecimalField("Нийт зарлага", max_digits=16, decimal_places=2)
    rows_total = models.PositiveIntegerField("Нийт мөр")
    rows_new = models.PositiveIntegerField("Шинэ мөр")
    rows_duplicate = models.PositiveIntegerField("Давхардсан мөр (алгассан)")
    warnings = models.TextField("Анхааруулга", blank=True)
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    imported_at = models.DateTimeField("Импортолсон", auto_now_add=True)

    class Meta:
        ordering = ["-imported_at"]
        verbose_name = "Дансны хуулга"
        verbose_name_plural = "Дансны хуулга (импорт)"

    def __str__(self):
        return f"{self.account_number} {self.period_start}–{self.period_end} ({self.file_name})"


class TxnStatus(models.TextChoices):
    UNMATCHED = "unmatched", "Тохироогүй орлого"
    MATCHED = "matched", "Төлбөрт холбогдсон"
    REVIEW = "review", "Шалгах шаардлагатай"
    IGNORED = "ignored", "Хамааралгүй орлого"
    # QPay-ээс дансанд шилжүүлсэн мөнгө (тасалбар, тэмцээн). Орлогод Payment-ээр аль хэдийн тооцсон тул дахин нэмэхгүй.
    QPAY = "qpay", "QPay төлбөр"
    # Тасалбар/тэмцээний бус орлого — админ income_category-оор ангилсан.
    OTHER_INCOME = "income", "Бусад орлого"
    EXPENSE = "expense", "Зарлага"


class IncomeCategory(models.TextChoices):
    """Тасалбар, тэмцээний бүртгэлээс бусад орлогын ангилал."""

    SPONSOR = "sponsor", "Ивээн тэтгэгч"
    DONATION = "donation", "Хандив"
    BOOTH = "booth", "Лангуу, талбайн түрээс"
    MERCH = "merch", "Бараа борлуулалт"
    OTHER = "other", "Бусад орлого"


class BankTransaction(models.Model):
    class Direction(models.TextChoices):
        IN = "in", "Орлого"
        OUT = "out", "Зарлага"

    statement = models.ForeignKey(BankStatement, on_delete=models.PROTECT, related_name="transactions")
    row_number = models.PositiveIntegerField("Файл дахь мөр")
    account_number = models.CharField("Данс", max_length=34)
    posted_at = models.DateTimeField("Гүйлгээний огноо")
    channel = models.CharField("Суваг", max_length=50, blank=True)
    direction = models.CharField("Төрөл", max_length=3, choices=Direction.choices)
    amount = models.DecimalField("Дүн", max_digits=16, decimal_places=2)
    balance = models.DecimalField("Үлдэгдэл", max_digits=16, decimal_places=2)
    counterparty = models.CharField("Харьцсан данс", max_length=255, blank=True)
    description = models.CharField("Гүйлгээний утга", max_length=500, blank=True)
    fingerprint = models.CharField(max_length=64, unique=True, editable=False)
    status = models.CharField("Төлөв", max_length=20, choices=TxnStatus.choices)
    review_note = models.CharField("Тэмдэглэл", max_length=300, blank=True)
    # Утасны дугаараар таарсан захиалга/бүртгэлийн код — админ холбогдож тодруулаад баталгаажуулна.
    suggested_code = models.CharField("Санал болгосон код", max_length=10, blank=True)
    income_category = models.CharField("Орлогын ангилал", max_length=20, choices=IncomeCategory.choices, blank=True)
    # Дансанд орохоос өмнө суутгасан шимтгэл (QPay-ийн CHARGE). amount-д ороогүй; «Банкны шимтгэл» зардалд тооцно.
    withheld_fee = models.DecimalField("Суутгасан шимтгэл", max_digits=16, decimal_places=2, default=0)

    class Meta:
        ordering = ["-posted_at", "-row_number"]
        verbose_name = "Банкны гүйлгээ"
        verbose_name_plural = "Банкны гүйлгээнүүд"
        indexes = [models.Index(fields=["direction", "status"])]

    def __str__(self):
        sign = "+" if self.direction == "in" else "-"
        return f"{self.posted_at:%Y-%m-%d %H:%M} {sign}{self.amount:,.2f} {self.description[:40]}"


class QPayInvoice(models.Model):
    """Тасалбарын захиалга эсвэл тэмцээний бүртгэлд QPay дээр үүсгэсэн нэхэмжлэх (QR).

    QPay-ийн мөрийн урт тогтмол биш тул TextField.
    """

    class Status(models.TextChoices):
        OPEN = "open", "Төлбөр хүлээгдэж буй"
        PAID = "paid", "Төлөгдсөн"
        CANCELLED = "cancelled", "Цуцлагдсан"

    # Яг нэг нь л утгатай (qpay_invoice_exactly_one_target).
    ticket_order = models.ForeignKey(
        "tickets.TicketOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="qpay_invoices",
        verbose_name="Захиалга",
    )
    contest_registration = models.ForeignKey(
        "contest.ContestRegistration", on_delete=models.PROTECT, null=True, blank=True, related_name="qpay_invoices",
        verbose_name="Тэмцээний бүртгэл",
    )
    number = models.CharField("Нэхэмжлэхийн дугаар", max_length=20, unique=True)
    invoice_id = models.TextField("QPay invoice ID", unique=True)
    # Callback хаягийн таамаглах боломжгүй хэсэг.
    callback_token = models.CharField(max_length=64, unique=True, editable=False)
    amount = models.DecimalField("Нийт дүн", max_digits=16, decimal_places=2)
    surcharge = models.DecimalField("Үүнээс QPay нэмэгдэл", max_digits=16, decimal_places=2, default=0)
    qr_text = models.TextField(blank=True)
    qr_image = models.TextField("QR зураг (base64)")
    short_url = models.TextField(blank=True)
    bank_links = models.JSONField("Банкны аппын холбоосууд", default=list)
    status = models.CharField("Төлөв", max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField("Үүсгэсэн", auto_now_add=True)
    # Worker-ийн ажлууд: *_due_at хоосон бол хийх зүйлгүй.
    check_due_at = models.DateTimeField("Төлбөр шалгах цаг", null=True, blank=True, db_index=True)
    check_attempts = models.PositiveSmallIntegerField("Шалгасан оролдлого", default=0)
    cancel_due_at = models.DateTimeField("QPay дээр цуцлах цаг", null=True, blank=True, db_index=True)
    cancel_attempts = models.PositiveSmallIntegerField("Цуцлах оролдлого", default=0)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "QPay нэхэмжлэх"
        verbose_name_plural = "QPay нэхэмжлэхүүд"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(ticket_order__isnull=False, contest_registration__isnull=True)
                    | Q(ticket_order__isnull=True, contest_registration__isnull=False)
                ),
                name="qpay_invoice_exactly_one_target",
            )
        ]

    @property
    def target(self):
        return self.ticket_order or self.contest_registration

    def __str__(self):
        return f"{self.number} {self.amount:,.0f}₮"


class QPayTransaction(models.Model):
    """QPay-ээр батлагдсан нэг гүйлгээ. Банкны хуулгад хожим орж ирэх цэвэр дүн нь `settlement`-д холбогдоно."""

    invoice = models.ForeignKey(QPayInvoice, on_delete=models.PROTECT, related_name="transactions")
    payment_id = models.TextField("QPay payment ID", unique=True)
    amount = models.DecimalField("Төлсөн дүн", max_digits=16, decimal_places=2)
    fee = models.DecimalField("Шимтгэл", max_digits=16, decimal_places=2, default=0)
    surcharge = models.DecimalField("Үүнээс QPay нэмэгдэл", max_digits=16, decimal_places=2, default=0)
    paid_at = models.DateTimeField("Төлсөн огноо")
    needs_review = models.BooleanField("Шалгах шаардлагатай", default=False)
    review_note = models.CharField("Тэмдэглэл", max_length=300, blank=True)
    settlement = models.OneToOneField(
        BankTransaction, on_delete=models.PROTECT, null=True, blank=True, related_name="qpay_transaction",
        verbose_name="Дансанд орсон гүйлгээ",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-paid_at"]
        verbose_name = "QPay гүйлгээ"
        verbose_name_plural = "QPay гүйлгээнүүд"

    @property
    def net_amount(self):
        """Дансанд орж ирэх дүн."""
        return self.amount - self.fee

    @property
    def order_amount(self):
        """Захиалгын төлбөрт тооцогдох дүн (нэмэгдлийг хассан)."""
        return self.amount - self.surcharge

    def __str__(self):
        return f"{self.invoice.number} {self.amount:,.0f}₮"


class Payment(models.Model):
    """Орлогын гүйлгээг (банкны хуулга эсвэл QPay) тасалбарын захиалга, тэмцээний бүртгэлд холбосон бичлэг."""

    class Kind(models.TextChoices):
        TICKET = "ticket", "Тасалбарын төлбөр"
        CONTEST = "contest", "Тэмцээний бүртгэлийн төлбөр"

    class Method(models.TextChoices):
        AUTO = "auto", "Автомат (кодоор)"
        MANUAL = "manual", "Гараар"
        QPAY = "qpay", "QPay"

    # Мөнгөний эх сурвалж: яг нэг нь л утгатай (payment_exactly_one_source).
    transaction = models.OneToOneField(
        BankTransaction, on_delete=models.PROTECT, null=True, blank=True, related_name="payment"
    )
    qpay_transaction = models.OneToOneField(
        QPayTransaction, on_delete=models.PROTECT, null=True, blank=True, related_name="payment"
    )
    kind = models.CharField("Төрөл", max_length=10, choices=Kind.choices)
    ticket_order = models.ForeignKey(
        "tickets.TicketOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="payments"
    )
    contest_registration = models.ForeignKey(
        "contest.ContestRegistration", on_delete=models.PROTECT, null=True, blank=True, related_name="payments"
    )

    amount = models.DecimalField("Дүн", max_digits=16, decimal_places=2)
    method = models.CharField("Холбосон арга", max_length=10, choices=Method.choices)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Төлбөр"
        verbose_name_plural = "Төлбөрүүд"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(kind="ticket", ticket_order__isnull=False, contest_registration__isnull=True)
                    | Q(kind="contest", ticket_order__isnull=True, contest_registration__isnull=False)
                ),
                name="payment_exactly_one_target",
            ),
            models.CheckConstraint(
                condition=(
                    Q(transaction__isnull=False, qpay_transaction__isnull=True)
                    | Q(transaction__isnull=True, qpay_transaction__isnull=False)
                ),
                name="payment_exactly_one_source",
            ),
        ]

    @property
    def target(self):
        return self.ticket_order or self.contest_registration

    @property
    def posted_at(self):
        return self.transaction.posted_at if self.transaction else self.qpay_transaction.paid_at

    @property
    def description(self) -> str:
        return self.transaction.description if self.transaction else self.qpay_transaction.invoice.number

    @property
    def target_code(self) -> str:
        return self.target.payment_code

    def __str__(self):
        return f"{self.get_kind_display()} {self.amount:,.0f}₮ → {self.target}"


class ExpenseCategory(models.TextChoices):
    UNCATEGORIZED = "uncategorized", "Ангилаагүй"
    VENUE = "venue", "Заал түрээс"
    PRIZE = "prize", "Шагнал"
    DECORATION = "decoration", "Чимэглэл"
    PRINTING = "printing", "Хэвлэл"
    MARKETING = "marketing", "Маркетинг"
    EQUIPMENT = "equipment", "Тоног төхөөрөмж"
    FOOD = "food", "Хоол, ундаа"
    TRANSPORT = "transport", "Тээвэр"
    STAFF = "staff", "Ажилтан, сайн дурын"
    BANK_FEE = "bank_fee", "Банкны шимтгэл"
    OTHER = "other", "Бусад"
    EXCLUDED = "excluded", "Өдөрлөгт хамааралгүй"
    # Зөвхөн Refund-тэй холбогдоход автоматаар тавигдана (гараар сонгохгүй). Зардалд тооцохгүй — орлогоос хасагдана.
    REFUND = "refund", "Буцаалт"


# Зардлын нийлбэрт орохгүй ангиллууд.
NON_EXPENSE_CATEGORIES = (ExpenseCategory.EXCLUDED, ExpenseCategory.REFUND)


class Expense(models.Model):
    """Зарлагын гүйлгээ — зориулалтыг админ нөхөж оруулна (тайланд ашиглана)."""

    transaction = models.OneToOneField(BankTransaction, on_delete=models.PROTECT, related_name="expense")
    category = models.CharField(
        "Ангилал", max_length=20, choices=ExpenseCategory.choices, default=ExpenseCategory.UNCATEGORIZED
    )
    purpose = models.CharField("Зориулалт", max_length=300, blank=True)
    note = models.TextField("Тэмдэглэл", blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-transaction__posted_at"]
        verbose_name = "Зарлага"
        verbose_name_plural = "Зарлагууд"

    def __str__(self):
        return f"{self.transaction.posted_at:%Y-%m-%d} {self.transaction.amount:,.2f} {self.purpose}"


class Refund(models.Model):
    """Тасалбарын захиалга эсвэл тэмцээний бүртгэлд орсон мөнгийг буцаасан бичлэг.

    Урьдчилан бүртгэж болно (transaction хоосон → «хүлээгдэж буй»). Банкны хуулгад буцаасан зарлагын гүйлгээ
    орж ирэхэд түүнтэй холбоно (дүн нь яг таарна) → «нийлсэн». Холбогдсон зарлага «Буцаалт» ангилалд орж
    зардлын нийлбэрт тооцогдохгүй; буцаалтын дүн нь тухайн төрлийн орлогоос хасагдана.
    """

    kind = models.CharField("Төрөл", max_length=10, choices=Payment.Kind.choices)
    ticket_order = models.ForeignKey(
        "tickets.TicketOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="refunds"
    )
    contest_registration = models.ForeignKey(
        "contest.ContestRegistration", on_delete=models.PROTECT, null=True, blank=True, related_name="refunds"
    )
    amount = models.DecimalField("Дүн", max_digits=16, decimal_places=2)
    reason = models.CharField("Шалтгаан", max_length=300)
    transaction = models.OneToOneField(
        BankTransaction, on_delete=models.PROTECT, null=True, blank=True, related_name="refund",
        verbose_name="Буцаасан зарлагын гүйлгээ",
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Буцаалт"
        verbose_name_plural = "Буцаалтууд"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(kind="ticket", ticket_order__isnull=False, contest_registration__isnull=True)
                    | Q(kind="contest", ticket_order__isnull=True, contest_registration__isnull=False)
                ),
                name="refund_exactly_one_target",
            ),
            models.CheckConstraint(condition=Q(amount__gt=0), name="refund_amount_positive"),
        ]

    @property
    def target(self):
        return self.ticket_order or self.contest_registration

    @property
    def is_settled(self) -> bool:
        return self.transaction_id is not None

    def __str__(self):
        return f"Буцаалт {self.amount:,.0f}₮ → {self.target}"


class PaymentLog(models.Model):
    """Төлбөр шилжүүлэх, буцаалт бүртгэх зэрэг гар үйлдлийн аудитын тэмдэглэл (засварлахгүй, устгахгүй)."""

    class Action(models.TextChoices):
        REASSIGN = "reassign", "Төлбөр шилжүүлсэн"
        REFUND = "refund", "Буцаалт бүртгэсэн"
        REFUND_LINK = "refund_link", "Буцаалтыг зарлагатай холбосон"
        STATUS = "status", "Төлөв өөрчлөгдсөн"

    action = models.CharField("Үйлдэл", max_length=20, choices=Action.choices)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, null=True, blank=True, related_name="logs")
    refund = models.ForeignKey(Refund, on_delete=models.PROTECT, null=True, blank=True, related_name="logs")
    transaction = models.ForeignKey(BankTransaction, on_delete=models.PROTECT, null=True, blank=True, related_name="logs")
    from_code = models.CharField("Өмнөх код", max_length=10, blank=True)
    to_code = models.CharField("Шинэ код", max_length=10, blank=True)
    amount = models.DecimalField("Дүн", max_digits=16, decimal_places=2, null=True, blank=True)
    note = models.CharField("Тайлбар", max_length=500, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Төлбөрийн аудит"
        verbose_name_plural = "Төлбөрийн аудит"

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.get_action_display()} {self.from_code}→{self.to_code}"
