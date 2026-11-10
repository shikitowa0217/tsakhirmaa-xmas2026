from rest_framework import serializers

from apps.accounts.validators import normalize_phone, validate_phone
from apps.events.services import bank_info

from .models import Ticket, TicketOrder, TicketType


class TicketTypeSerializer(serializers.ModelSerializer):
    # Үлдсэн тоог харуулахгүй — зөвхөн дууссан эсэх.
    sold_out = serializers.SerializerMethodField()
    is_on_sale = serializers.BooleanField(read_only=True)

    class Meta:
        model = TicketType
        fields = ["id", "name", "description", "price", "sales_end", "max_per_order", "sold_out", "is_on_sale"]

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
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    payment = serializers.SerializerMethodField()
    ticket = serializers.SerializerMethodField()

    class Meta:
        model = TicketOrder
        fields = [
            "payment_code", "ticket_type_name", "quantity", "unit_price", "amount_due", "phone", "email",
            "status", "status_label", "expires_at", "paid_at", "created_at", "payment", "ticket", "is_gift",
        ]

    def get_payment(self, obj):
        return {**bank_info(), "description": obj.payment_code, "amount": obj.amount_due}

    def get_ticket(self, obj):
        # Тасалбар зөвхөн төлбөр баталгаажсаны дараа үүснэ.
        t = getattr(obj, "ticket", None)
        return TicketSerializer(t).data if t else None


class CreateOrderSerializer(serializers.Serializer):
    ticket_type = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    phone = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.is_authenticated:
            # Нэвтрээгүй хэрэглэгчээс утас, имэйл заавал асууна.
            errors = {}
            if not attrs.get("phone"):
                errors["phone"] = "Утасны дугаараа оруулна уу."
            if not attrs.get("email"):
                errors["email"] = "Имэйл хаягаа оруулна уу."
            if errors:
                raise serializers.ValidationError(errors)
            validate_phone(attrs["phone"])
            attrs["phone"] = normalize_phone(attrs["phone"])
            attrs["email"] = attrs["email"].strip().lower()
        return attrs
