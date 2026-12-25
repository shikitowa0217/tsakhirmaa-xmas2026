import csv

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.db.models import Sum
from django.http import HttpResponse

from .models import (
    NON_EXPENSE_CATEGORIES, BankStatement, BankTransaction, Expense, ExpenseCategory, Payment, PaymentLog,
    QPayInvoice, QPayTransaction, Refund, TxnStatus,
)
from .qpay_services import attach_reviewed, request_check
from .services import auto_match, import_statement, manual_match
from .statement_parser import StatementError, parse_statement


# ---------- Хуулга импорт ----------

class StatementUploadForm(forms.ModelForm):
    file = forms.FileField(label="Хуулга (.xlsx)", help_text="Худалдаа хөгжлийн банкны 'Депозит дансны хуулга' (эсвэл Хаан банкны) .xlsx файл.")

    class Meta:
        model = BankStatement
        fields = []

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not f.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Зөвхөн .xlsx файл оруулна.")
        data = f.read()
        try:
            self.parsed = parse_statement(data, expected_account=settings.PAYMENT_ACCOUNT_NUMBER)
        except StatementError as e:
            raise forms.ValidationError(e.errors)
        if BankStatement.objects.filter(file_sha256=self.parsed.file_sha256).exists():
            raise forms.ValidationError("Энэ файлыг өмнө нь импортолсон байна.")
        return f


@admin.register(BankStatement)
class BankStatementAdmin(admin.ModelAdmin):
    list_display = [
        "imported_at", "account_number", "period_start", "period_end",
        "rows_total", "rows_new", "rows_duplicate", "total_credit", "total_debit", "imported_by",
    ]
    readonly_fields = [f.name for f in BankStatement._meta.fields]

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = StatementUploadForm
            kwargs["fields"] = ["file"]
        return super().get_form(request, obj, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields if obj else []

    def get_fields(self, request, obj=None):
        return ["file"] if obj is None else self.readonly_fields

    def save_model(self, request, obj, form, change):
        result = import_statement(form.parsed, file_name=form.cleaned_data["file"].name, user=request.user)
        obj.pk = result.statement.pk
        obj.refresh_from_db()
        self.message_user(
            request,
            f"Шинэ {result.new} гүйлгээ (давхардсан {result.duplicates} алгассан): "
            f"төлбөрт автоматаар холбогдсон {result.matched}, шалгах {result.review}, "
            f"тохироогүй орлого {result.unmatched}, зарлага {result.expenses}.",
            messages.SUCCESS,
        )
        for w in result.warnings:
            self.message_user(request, w, messages.WARNING)

    def has_change_permission(self, request, obj=None):
        return False if obj else super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False


# ---------- Орлого / гүйлгээ ----------

class TransactionMatchForm(forms.ModelForm):
    assign_code = forms.CharField(
        label="Төлбөрийн кодоор холбох", required=False,
        help_text="Жишээ: T7K2MQX (тасалбар) эсвэл C4HN8RD (тэмцээн). Гүйлгээний утгад код буруу бичигдсэн үед ашиглана.",
    )

    class Meta:
        model = BankTransaction
        fields = ["status", "review_note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [
            (TxnStatus.UNMATCHED, TxnStatus.UNMATCHED.label),
            (TxnStatus.REVIEW, TxnStatus.REVIEW.label),
            (TxnStatus.IGNORED, TxnStatus.IGNORED.label),
            (TxnStatus.QPAY, TxnStatus.QPAY.label),
        ]


class PaymentInlineForTxn(admin.StackedInline):
    model = Payment
    extra = 0
    can_delete = False
    readonly_fields = ["kind", "ticket_order", "contest_registration", "amount", "method", "created_by", "created_at"]
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ["posted_at", "direction", "amount", "counterparty", "description", "status", "review_note"]
    list_filter = ["direction", "status", "statement"]
    search_fields = ["description", "counterparty", "payment__ticket_order__payment_code", "payment__contest_registration__payment_code"]
    date_hierarchy = "posted_at"
    readonly_fields = [
        "statement", "row_number", "account_number", "posted_at", "channel", "direction",
        "amount", "balance", "counterparty", "description",
    ]
    actions = ["rerun_auto_match", "mark_ignored"]

    def get_inlines(self, request, obj):
        return [PaymentInlineForTxn] if obj and hasattr(obj, "payment") else []

    def get_form(self, request, obj=None, **kwargs):
        if obj and obj.direction == "in" and not hasattr(obj, "payment"):
            kwargs["form"] = TransactionMatchForm
            kwargs["fields"] = None
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        fields = list(self.readonly_fields)
        if obj and obj.direction == "in" and not hasattr(obj, "payment"):
            fields += ["status", "review_note", "assign_code"]
        else:
            fields += ["status", "review_note"]
        return fields

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.direction == "in" and not hasattr(obj, "payment"):
            return self.readonly_fields
        return self.readonly_fields + ["status", "review_note"]

    def save_model(self, request, obj, form, change):
        code = form.cleaned_data.get("assign_code") if hasattr(form, "cleaned_data") else None
        if code:
            try:
                payment = manual_match(obj, code, request.user)
                self.message_user(request, f"Холбогдлоо: {payment}", messages.SUCCESS)
            except ValueError as e:
                self.message_user(request, str(e), messages.ERROR)
            return
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Кодоор дахин автоматаар тулгах")
    def rerun_auto_match(self, request, queryset):
        n = 0
        for txn in queryset.filter(direction="in", status__in=[TxnStatus.UNMATCHED, TxnStatus.REVIEW], payment__isnull=True):
            if auto_match(txn) == TxnStatus.MATCHED:
                n += 1
        self.message_user(request, f"{n} гүйлгээ холбогдлоо.", messages.SUCCESS)

    @admin.action(description="Өдөрлөгт хамааралгүй орлого гэж тэмдэглэх")
    def mark_ignored(self, request, queryset):
        n = queryset.filter(direction="in", payment__isnull=True).update(status=TxnStatus.IGNORED)
        self.message_user(request, f"{n} гүйлгээ тэмдэглэгдлээ.", messages.SUCCESS)


# ---------- Төлбөр ----------

class _PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    can_delete = False
    fields = ["transaction", "amount", "method", "created_at"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class PaymentInlineForTicketOrder(_PaymentInline):
    fk_name = "ticket_order"


class PaymentInlineForContest(_PaymentInline):
    fk_name = "contest_registration"


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "target_code", "amount", "method", "posted_at", "created_by"]
    list_filter = ["kind", "method"]
    search_fields = ["ticket_order__payment_code", "contest_registration__payment_code", "transaction__description"]
    readonly_fields = ["transaction", "qpay_transaction", "kind", "ticket_order", "contest_registration", "amount", "method", "created_by", "created_at"]

    @admin.display(description="Код")
    def target_code(self, obj):
        return obj.target_code

    @admin.display(description="Гүйлгээний огноо")
    def posted_at(self, obj):
        return obj.posted_at

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        try:
            qs = response.context_data["cl"].queryset
            totals = {k: qs.filter(kind=k).aggregate(s=Sum("amount"))["s"] or 0 for k in Payment.Kind.values}
            response.context_data["title"] = (
                f"Төлбөрүүд — тасалбар: {totals['ticket']:,.0f}₮, тэмцээн: {totals['contest']:,.0f}₮"
            )
        except (AttributeError, KeyError):
            pass
        return response

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ---------- Зарлага ----------

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ["posted_at", "amount", "counterparty", "bank_description", "category", "purpose"]
    list_editable = ["category", "purpose"]
    list_filter = ["category", ("transaction__posted_at", admin.DateFieldListFilter)]
    search_fields = ["purpose", "note", "transaction__description", "transaction__counterparty"]
    readonly_fields = ["transaction", "updated_by", "updated_at"]
    fields = ["transaction", "category", "purpose", "note", "updated_by", "updated_at"]
    list_select_related = ["transaction"]
    actions = ["export_csv", "mark_excluded"]

    @admin.display(description="Огноо", ordering="transaction__posted_at")
    def posted_at(self, obj):
        return obj.transaction.posted_at

    @admin.display(description="Дүн", ordering="transaction__amount")
    def amount(self, obj):
        return f"{obj.transaction.amount:,.2f}"

    @admin.display(description="Харьцсан данс")
    def counterparty(self, obj):
        return obj.transaction.counterparty

    @admin.display(description="Гүйлгээний утга")
    def bank_description(self, obj):
        return obj.transaction.description

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        try:
            qs = response.context_data["cl"].queryset
            total = qs.exclude(category__in=NON_EXPENSE_CATEGORIES).aggregate(s=Sum("transaction__amount"))["s"] or 0
            response.context_data["title"] = f"Зарлагууд — нийт (хамааралгүй, буцаалтыг хассан): {total:,.2f}₮"
        except (AttributeError, KeyError):
            pass
        return response

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Өдөрлөгт хамааралгүй гэж тэмдэглэх")
    def mark_excluded(self, request, queryset):
        # Буцаалттай холбогдсон зарлагын ангиллыг хөндөхгүй.
        n = queryset.filter(transaction__refund__isnull=True).update(category=ExpenseCategory.EXCLUDED, updated_by=request.user)
        self.message_user(request, f"{n} зарлага тэмдэглэгдлээ.", messages.SUCCESS)

    @admin.action(description="Тайлангийн CSV татах")
    def export_csv(self, request, queryset):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="expenses.csv"'
        response.write("﻿")
        w = csv.writer(response)
        w.writerow(["Огноо", "Дүн", "Ангилал", "Зориулалт", "Харьцсан данс", "Гүйлгээний утга", "Тэмдэглэл"])
        for e in queryset.select_related("transaction"):
            t = e.transaction
            w.writerow([f"{t.posted_at:%Y-%m-%d %H:%M}", t.amount, e.get_category_display(), e.purpose, t.counterparty, t.description, e.note])
        return response


# ---------- Буцаалт, аудит (зөвхөн харах — өөрчлөлтийг админ самбарын «Санхүү»-гээс хийнэ) ----------

class _ReadOnlyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Refund)
class RefundAdmin(_ReadOnlyAdmin):
    list_display = ["created_at", "kind", "target", "amount", "reason", "transaction", "created_by"]
    list_filter = ["kind"]
    search_fields = ["ticket_order__payment_code", "contest_registration__payment_code", "reason"]


@admin.register(PaymentLog)
class PaymentLogAdmin(_ReadOnlyAdmin):
    list_display = ["created_at", "action", "from_code", "to_code", "amount", "note", "user"]
    list_filter = ["action"]
    search_fields = ["from_code", "to_code", "note"]


class _QPayAdmin(_ReadOnlyAdmin):
    def has_manage_permission(self, request):
        """Үйлдлүүд төлбөрт нөлөөлдөг тул зөвхөн харах эрхтэй ажилтанд нээхгүй."""
        return request.user.has_perm("payments.change_payment")


@admin.register(QPayInvoice)
class QPayInvoiceAdmin(_QPayAdmin):
    list_display = ["number", "ticket_order", "contest_registration", "amount", "surcharge", "status", "created_at", "check_due_at"]
    list_filter = ["status"]
    search_fields = ["number", "ticket_order__payment_code", "contest_registration__payment_code", "invoice_id"]
    fields = readonly_fields = ["number", "ticket_order", "contest_registration", "invoice_id", "amount", "surcharge", "status", "created_at",
                                "check_due_at", "check_attempts", "cancel_due_at", "cancel_attempts"]
    actions = ["check_payment"]

    @admin.action(description="QPay-ээс төлбөрийг шалгах (callback ирээгүй үед)", permissions=["manage"])
    def check_payment(self, request, queryset):
        for invoice in queryset:
            request_check(invoice.callback_token)
        self.message_user(request, "Шалгах дараалалд орлоо. Хэдэн секундын дараа хуудсаа шинэчилнэ үү.", messages.SUCCESS)


@admin.register(QPayTransaction)
class QPayTransactionAdmin(_QPayAdmin):
    list_display = ["paid_at", "invoice", "amount", "surcharge", "fee", "needs_review", "review_note", "settlement"]
    list_filter = ["needs_review"]
    search_fields = ["payment_id", "invoice__number", "invoice__ticket_order__payment_code",
                     "invoice__contest_registration__payment_code"]
    actions = ["attach_to_order", "mark_resolved"]

    @admin.action(description="Захиалга, бүртгэлд нь тооцох (цуцлагдсан бол эхлээд сэргээнэ)", permissions=["manage"])
    def attach_to_order(self, request, queryset):
        for txn in queryset:
            try:
                attach_reviewed(txn, request.user)
                self.message_user(request, f"{txn} тооцогдлоо.", messages.SUCCESS)
            except ValueError as e:
                self.message_user(request, str(e), messages.ERROR)

    @admin.action(description="Шийдвэрлэсэн (мөнгийг QPay/банкаар буцаасан)", permissions=["manage"])
    def mark_resolved(self, request, queryset):
        count = queryset.filter(needs_review=True).update(needs_review=False)
        self.message_user(request, f"{count} гүйлгээг шийдвэрлэсэн гэж тэмдэглэлээ.", messages.SUCCESS)
