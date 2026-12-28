from django.utils import timezone
from rest_framework import serializers

from apps.accounts.validators import normalize_phone, validate_phone
from apps.events.services import bank_info
from apps.payments.qpay_services import is_payable, surcharge_for

from .models import PaymentMethod, Ticket, TicketOrder, TicketType


def price_before_discount(ticket_type: TicketType, price: int) -> int | None:
    """`price`-ийн дээр дундуур нь зурж харуулах үнэ. None — хямдралгүй."""
    return ticket_type.full_price if ticket_type.full_price > price else None


class TicketTypeSerializer(serializers.ModelSerializer):
    # Одоо төлөх үнэ: хугацаатай хямдрал үйлчилж байвал хямдарсан нь.
    price = serializers.IntegerField(source="current_price", read_only=True)
    original_price = serializers.SerializerMethodField()
    # Зөвхөн одоо үйлчилж байгаа хямдрал. Ирээдүйн хямдралыг олон нийтэд урьдчилж ил гаргахгүй.
    discount_end = serializers.SerializerMethodField()
    # Үлдсэн тоог харуулахгүй — зөвхөн дууссан эсэх.
    sold_out = serializers.SerializerMethodField()
    is_on_sale = serializers.BooleanField(read_only=True)

    class Meta:
        model = TicketType
        fields = [
            "id", "name", "name_en", "description", "description_en", "price", "original_price", "discount_end",
            "people_per_ticket", "sales_end", "max_per_order", "sold_out", "is_on_sale", "allows_promo",
        ]

    def get_original_price(self, obj) -> int | None:
        return price_before_discount(obj, obj.current_price)

    def get_discount_end(self, obj) -> str | None:
        return serializers.DateTimeField().to_representation(obj.discount_end) if obj.discount_status == "active" else None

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
    allows_promo = serializers.BooleanField(source="ticket_type.allows_promo", read_only=True)
    original_price = serializers.SerializerMethodField()
    expires_in = serializers.SerializerMethodField()

    class Meta:
        model = TicketOrder
        fields = [
            "payment_code", "ticket_type_name", "ticket_type_name_en", "quantity", "people", "unit_price", "original_price",
            "allows_promo", "promo_code", "discount_amount", "amount_due",
            "full_name", "phone", "email", "payment_method",
            "status", "status_label", "expires_at", "expires_in", "expired", "paid_at", "created_at", "payment", "ticket", "is_gift",
            "can_cancel",
        ]

    def get_original_price(self, obj) -> int | None:
        # Захиалсны дараа хямдрал дууссан ч захиалга хямдарсан үнээрээ үлдэнэ.
        return price_before_discount(obj.ticket_type, obj.unit_price)

    def get_can_cancel(self, obj):
        """Хэрэглэгч өөрөө цуцалж болох эсэх: төлбөр хүлээгдэж буй, төлбөр огт ороогүй."""
        return obj.status == "pending" and not obj.payments.exists()

    def get_expires_in(self, obj) -> int:
        """Төлөхөд үлдсэн секунд. Countdown хэрэглэгчийн төхөөрөмжийн буруу цагаас хамаарахгүйн тулд."""
        return max(0, int((obj.expires_at - timezone.now()).total_seconds()))

    def get_payment(self, obj):
        return {
            **bank_info(), "description": obj.payment_code, "amount": obj.amount_due,
            "qpay": is_payable(obj), "qpay_surcharge": surcharge_for(obj.amount_due),
        }

    def get_ticket(self, obj):
        # Тасалбар зөвхөн төлбөр баталгаажсаны дараа үүснэ.
        t = getattr(obj, "ticket", None)
        return TicketSerializer(t).data if t else None


class CreateOrderSerializer(serializers.Serializer):
    ticket_type = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class OrderPromoSerializer(serializers.Serializer):
    """Хоосон код — хэрэглэсэн хөнгөлөлтийг хасна."""

    promo_code = serializers.CharField(max_length=30, allow_blank=True)


class PayOrderSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=PaymentMethod.choices)


class PayGuestOrderSerializer(serializers.Serializer):
    """Зочин холбоо барих мэдээллээ төлөхийн өмнө бичнэ. Тасалбар энэ имэйл рүү очно."""

    full_name = serializers.CharField(max_length=150)
    # +976, зай, зураастай оруулж болно — 8 оронтой болгож хадгална.
    phone = serializers.CharField(max_length=20)
    email = serializers.EmailField(max_length=254)

    def validate_phone(self, value):
        validate_phone(value)
        return normalize_phone(value)

    def validate_email(self, value):
        return value.lower()
