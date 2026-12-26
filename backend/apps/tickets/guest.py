"""Нэвтрэхгүйгээр (зочноор) тасалбар авах: захиалга → нэр, утас, имэйл → QPay → QR тасалбар дэлгэц дээр ба имэйлээр.

Зочин захиалгаа зөвхөн `guest_token`-оор харна — токеныг захиалга үүсгэсэн хариунд ганц удаа өгнө.
Имэйл, утас нь баталгаажаагүй тул тэдгээрээр захиалга харуулахгүй, бүртгэлтэй хэрэглэгчтэй холбохгүй.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from apps.payments.qpay_services import is_payable

from .checkout import start_payment
from .models import OrderStatus, PaymentMethod, TicketOrder, new_guest_token
from .services import cancel_expired_orders, ensure_no_pending_order, place_order


@transaction.atomic
def create_guest_order(*, ticket_type_id, quantity) -> TicketOrder:
    cancel_expired_orders()
    order = place_order(ticket_type_id=ticket_type_id, quantity=quantity, guest_token=new_guest_token())
    # Зочин зөвхөн QPay-ээр төлнө: төлж чадахгүй захиалгаар тасалбарын үлдэгдлийг барихгүй.
    if order.amount_due > 0 and not is_payable(order):
        raise ValidationError({"detail": "QPay-ээр төлөх боломжгүй байна. Нэвтэрч, дансаар шилжүүлж захиална уу."})
    return order


def guest_order(token: str) -> TicketOrder:
    return get_object_or_404(TicketOrder.objects.select_related("ticket_type", "ticket", "promo_code"), guest_token=token)


def guest_order_for_update(token: str) -> TicketOrder:
    """Зочны захиалга (мөрийг түгжинэ). Transaction дотор дуудна."""
    return get_object_or_404(TicketOrder.objects.select_for_update(), guest_token=token)


def start_guest_payment(order: TicketOrder, *, full_name: str, phone: str, email: str) -> None:
    """Тасалбар очих холбоо барих мэдээллийг хадгалаад QPay төлбөрийг эхлүүлнэ. Захиалга түгжигдсэн байна."""
    order.full_name, order.phone, order.email = full_name, phone, email
    order.save(update_fields=["full_name", "phone", "email"])
    start_payment(order, PaymentMethod.QPAY)


@transaction.atomic
def claim_guest_order(user, token: str) -> TicketOrder:
    """Зочноор захиалга эхлүүлээд нэвтэрсэн хүний захиалгыг бүртгэлд нь шилжүүлнэ. Токен нь эзэмшигчийн баталгаа."""
    ensure_no_pending_order(user)
    order = guest_order_for_update(token)
    if order.status != OrderStatus.PENDING:
        raise ValidationError({"detail": "Зөвхөн төлбөр хүлээгдэж буй захиалгыг бүртгэлдээ шилжүүлнэ."})
    order.user, order.guest_token = user, None
    order.full_name, order.phone, order.email = user.full_name, user.phone, user.email
    order.save(update_fields=["user", "guest_token", "full_name", "phone", "email"])
    return order
