"""Нэвтрэхгүйгээр (зочноор) тасалбар авах: нэр, утас, имэйл → QPay → QR тасалбар дэлгэц дээр ба имэйлээр.

Зочин захиалгаа зөвхөн `guest_token`-оор харна — токеныг захиалга үүсгэсэн хариунд ганц удаа өгнө.
Имэйл, утас нь баталгаажаагүй тул тэдгээрээр захиалга харуулахгүй, бүртгэлтэй хэрэглэгчтэй холбохгүй.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.payments.qpay_services import is_payable

from .models import OrderStatus, TicketOrder, new_guest_token
from .services import cancel_expired_orders, cancel_unpaid_order, place_order


@transaction.atomic
def create_guest_order(*, ticket_type_id, quantity, full_name, phone, email, promo_code: str = "") -> TicketOrder:
    cancel_expired_orders()
    order = place_order(
        ticket_type_id=ticket_type_id, quantity=quantity, promo_code=promo_code,
        expires_at=timezone.now() + timedelta(minutes=settings.GUEST_ORDER_TTL_MINUTES),
        guest_token=new_guest_token(), full_name=full_name, phone=phone, email=email,
    )
    # Зочин зөвхөн QPay-ээр төлнө: төлж чадахгүй захиалгаар тасалбарын үлдэгдлийг барихгүй.
    if order.status == OrderStatus.PENDING and not is_payable(order):
        raise ValidationError({"detail": "QPay-ээр төлөх боломжгүй байна. Нэвтэрч, дансаар шилжүүлж захиална уу."})
    return order


def guest_order(token: str) -> TicketOrder:
    return get_object_or_404(TicketOrder.objects.select_related("ticket_type", "ticket", "promo_code"), guest_token=token)


@transaction.atomic
def cancel_guest_order(token: str) -> TicketOrder:
    order = get_object_or_404(TicketOrder.objects.select_for_update(), guest_token=token)
    cancel_unpaid_order(order)
    return order
