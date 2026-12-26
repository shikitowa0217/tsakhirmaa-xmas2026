"""Захиалгын 2 дахь алхам — төлбөрийн хуудас: промо код хэрэглэх, төлбөрийн арга сонгож төлж эхлэх.

Бүх функц `select_for_update`-аар түгжсэн захиалга авна.
"""

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.payments.qpay_services import is_payable

from .models import OrderStatus, PaymentMethod, TicketOrder, normalize_promo_code
from .services import bank_transfer_deadline, find_promo_for_update, mark_order_paid

NOT_PAYABLE = "Энэ захиалгын төлөх хугацаа дууссан эсвэл төлбөр нь орсон байна."
QPAY_NOT_PAYABLE = "Энэ төлбөрийг QPay-ээр төлөх боломжгүй."
PROMO_LOCKED = "Дансаар шилжүүлэх дүн тогтсон тул промо кодыг өөрчлөх боломжгүй."


def _ensure_unpaid(order: TicketOrder) -> None:
    if order.status != OrderStatus.PENDING or order.expires_at <= timezone.now() or order.payments.exists():
        raise ValidationError({"detail": NOT_PAYABLE})


def set_promo(order: TicketOrder, code: str) -> None:
    """Промо кодыг хэрэглэж төлөх дүнг дахин бодно. Хоосон код — хөнгөлөлтийг хасна."""
    _ensure_unpaid(order)
    if order.payment_method == PaymentMethod.BANK:
        raise ValidationError({"promo_code": PROMO_LOCKED})
    code = normalize_promo_code(code)
    if order.promo_code and order.promo_code.code == code:
        return
    promo = find_promo_for_update(code, order.ticket_type) if code else None
    order.promo_code = promo
    order.discount_amount = promo.discount_for(order.unit_price, order.quantity) if promo else 0
    order.amount_due = order.unit_price * order.quantity - order.discount_amount
    order.save(update_fields=["promo_code", "discount_amount", "amount_due"])


def start_payment(order: TicketOrder, method: str) -> None:
    """«Төлбөр төлөх»: төлбөрийн аргыг тогтооно. Төлөх дүн 0₮ бол тасалбарыг шууд олгоно."""
    _ensure_unpaid(order)
    if order.amount_due == 0:
        mark_order_paid(order)
        return
    if method == PaymentMethod.QPAY and not is_payable(order):
        raise ValidationError({"detail": QPAY_NOT_PAYABLE})
    if order.payment_method == PaymentMethod.BANK:
        # Мөнгө нь замд яваа байж болох тул QPay руу шилжсэн ч амласан хугацаа хэвээр, дахин сунгахгүй.
        return
    order.payment_method = method
    if method == PaymentMethod.BANK:
        order.expires_at = bank_transfer_deadline()
    order.save(update_fields=["payment_method", "expires_at"])
