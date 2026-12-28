from django.contrib import admin, messages

from apps.payments.admin import PaymentInlineForTicketOrder

from .models import OrderStatus, PromoCode, Ticket, TicketOrder, TicketType
from rest_framework.exceptions import ValidationError

from .services import cancel_order, reactivate_order


@admin.register(TicketType)
class TicketTypeAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "discount_price", "discount_start", "discount_end", "sales_limit", "sold", "remaining", "sales_end", "allows_promo", "is_active"]
    list_filter = ["event", "is_active", "allows_promo"]
    list_editable = ["allows_promo", "is_active"]

    @admin.display(description="Захиалагдсан")
    def sold(self, obj):
        return obj.reserved_count


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ["code", "discount_type", "discount_value", "used", "usage_limit", "is_active", "created_at"]
    list_filter = ["event", "is_active", "discount_type"]
    search_fields = ["code", "note"]

    @admin.display(description="Ашигласан")
    def used(self, obj):
        return obj.used_count


class TicketInline(admin.StackedInline):
    model = Ticket
    extra = 0
    can_delete = False
    fields = ["number", "quantity", "status", "used_at", "email_sent_at"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(TicketOrder)
class TicketOrderAdmin(admin.ModelAdmin):
    list_display = ["payment_code", "ticket_type", "quantity", "amount_due", "full_name", "phone", "email", "user", "status", "created_at"]
    list_filter = ["status", "ticket_type"]
    search_fields = ["payment_code", "ticket__number", "full_name", "phone", "email"]
    readonly_fields = [
        "payment_code", "unit_price", "promo_code", "discount_amount", "amount_due", "status", "created_at", "paid_at",
    ]
    inlines = [TicketInline, PaymentInlineForTicketOrder]
    actions = ["cancel_orders", "reactivate_orders"]

    @admin.action(description="Сонгосон захиалгыг цуцлах")
    def cancel_orders(self, request, queryset):
        orders = list(queryset.exclude(status=OrderStatus.CANCELLED))
        for order in orders:
            cancel_order(order)
        self.message_user(request, f"{len(orders)} захиалга цуцлагдлаа.", messages.SUCCESS)

    @admin.action(description="Цуцлагдсан захиалгыг сэргээх")
    def reactivate_orders(self, request, queryset):
        for order in queryset.filter(status=OrderStatus.CANCELLED):
            try:
                reactivate_order(order)
                self.message_user(request, f"{order.payment_code} сэргээгдлээ.", messages.SUCCESS)
            except ValidationError as e:
                self.message_user(request, f"{order.payment_code}: {e.detail}", messages.ERROR)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["number", "ticket_type", "quantity", "status", "phone", "email", "user", "used_at"]
    list_filter = ["status", "ticket_type"]
    search_fields = ["number", "phone", "email", "order__payment_code"]
    readonly_fields = ["number", "order", "ticket_type", "quantity", "status", "created_at", "used_at", "email_sent_at"]
