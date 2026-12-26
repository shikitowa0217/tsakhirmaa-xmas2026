from rest_framework import serializers

from apps.accounts.validators import normalize_phone, validate_phone
from apps.events.services import bank_info
from apps.payments.qpay_services import is_payable

from .models import Ticket, TicketOrder, TicketType


class TicketTypeSerializer(serializers.ModelSerializer):
    # Үлдсэн тоог харуулахгүй — зөвхөн дууссан эсэх.
    sold_out = serializers.SerializerMethodField()
    is_on_sale = serializers.BooleanField(read_only=True)

    class Meta:
        model = TicketType
        fields = [
            "id", "name", "name_en", "description", "description_en", "price", "people_per_ticket", "sales_end", "max_per_order", "sold_out",
            "is_on_sale", "allows_promo",
        ]

    def get_sold_out(self, obj):
        return obj.remaining <= 0


class TicketSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    qr = serializers.CharField(source="qr_token", read_only=True)

    class Meta:
        model = Ticket
        fields = ["number", "quantity", "status", "status_label", "used_at", "qr"]


class TicketOrderSerializer(serializers.ModelSerializer):
    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)
    ticket_type_name_en = serializers.CharField(source="ticket_type.name_en", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    payment = serializers.SerializerMethodField()
    ticket = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    promo_code = serializers.CharField(source="promo_code.code", read_only=True, default="")

    class Meta:
        model = TicketOrder
        fields = [
            "payment_code", "ticket_type_name", "ticket_type_name_en", "quantity", "people", "unit_price", "promo_code", "discount_amount", "amount_due",
            "phone", "email",
            "status", "status_label", "expires_at", "expired", "paid_at", "created_at", "payment", "ticket", "is_gift",
            "can_cancel",
        ]

    def get_can_cancel(self, obj):
        """Хэрэглэгч өөрөө цуцалж болох эсэх: төлбөр хүлээгдэж буй, төлбөр огт ороогүй."""
        return obj.status == "pending" and not obj.payments.exists()

    def get_payment(self, obj):
        return {**bank_info(), "description": obj.payment_code, "amount": obj.amount_due, "qpay": is_payable(obj)}

    def get_ticket(self, obj):
        # Тасалбар зөвхөн төлбөр баталгаажсаны дараа үүснэ.
        t = getattr(obj, "ticket", None)
        return TicketSerializer(t).data if t else None


class CreateOrderSerializer(serializers.Serializer):
    """Зөвхөн нэвтэрсэн хэрэглэгч — утас, имэйлийг бүртгэлээс нь авна."""

    ticket_type = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    promo_code = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")


class CreateGuestOrderSerializer(CreateOrderSerializer):
    """Нэвтрэхгүйгээр захиалах: холбоо барих мэдээллээ өөрөө бичнэ. Тасалбар энэ имэйл рүү очно."""

    full_name = serializers.CharField(max_length=150)
    # +976, зай, зураастай оруулж болно — 8 оронтой болгож хадгална.
    phone = serializers.CharField(max_length=20)
    email = serializers.EmailField(max_length=254)

    def validate_phone(self, value):
        validate_phone(value)
        return normalize_phone(value)

    def validate_email(self, value):
        return value.lower()


class PromoCheckSerializer(serializers.Serializer):
    """Захиалахаас өмнө промо кодыг шалгаж, хөнгөлөлтийг урьдчилан харуулна."""

    code = serializers.CharField(max_length=30)
    ticket_type = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)
