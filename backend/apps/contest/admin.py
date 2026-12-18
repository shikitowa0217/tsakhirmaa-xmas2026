from django.contrib import admin, messages
from django.db.models import Count, Q

from apps.payments.admin import PaymentInlineForContest

from .models import Contest, ContestMember, ContestRegistration


@admin.register(Contest)
class ContestAdmin(admin.ModelAdmin):
    list_display = ["name", "form_type", "fee", "registration_open", "registration_deadline", "registered", "paid", "is_published"]
    list_editable = ["fee", "registration_open", "is_published"]
    list_filter = ["event", "form_type"]
    prepopulated_fields = {"slug": ["name"]}
    # Удирдамж, материалын файлуудыг зөвхөн админ панелаас (Тэмцээн → Засварлах) засна — шалгалт нь тэнд.
    exclude = ["rules", "rules_en", "material_slots"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            n_registered=Count("registrations", filter=~Q(registrations__status="cancelled")),
            n_paid=Count("registrations", filter=Q(registrations__status="paid")),
        )

    @admin.display(description="Бүртгүүлсэн", ordering="n_registered")
    def registered(self, obj):
        return obj.n_registered

    @admin.display(description="Төлсөн", ordering="n_paid")
    def paid(self, obj):
        return obj.n_paid


class ContestMemberInline(admin.TabularInline):
    model = ContestMember
    extra = 0


@admin.register(ContestRegistration)
class ContestRegistrationAdmin(admin.ModelAdmin):
    list_display = [
        "team_name", "contest", "member_count", "performance", "contact_phone", "contact_email",
        "payment_code", "amount_due", "status", "created_at",
    ]
    list_filter = ["contest", "status", "member_count"]
    search_fields = ["team_name", "payment_code", "contact_phone", "contact_email", "members__name"]
    readonly_fields = ["payment_code", "amount_due", "status", "paid_at", "created_at"]
    actions = ["cancel_registrations"]
    inlines = [ContestMemberInline, PaymentInlineForContest]

    @admin.display(description="Үзүүлбэр")
    def performance(self, obj):
        return obj.performance_label

    @admin.action(description="Сонгосон бүртгэлийг цуцлах")
    def cancel_registrations(self, request, queryset):
        n = queryset.exclude(status="cancelled").update(status="cancelled")
        self.message_user(request, f"{n} бүртгэл цуцлагдлаа.", messages.SUCCESS)
