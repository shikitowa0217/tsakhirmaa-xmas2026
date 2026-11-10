from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import OrderStatus, Ticket, TicketOrder, TicketType
from .qr import read_qr_token


def delete_expired_orders() -> int:
    """2 хоногийн дотор төлөгдөөгүй (pending) захиалгыг устгаж, хязгаарыг чөлөөлнө.

    Хэсэгчлэн ч гэсэн төлбөр орсон захиалгыг устгахгүй (админ шийднэ).
    """
    qs = TicketOrder.objects.filter(status=OrderStatus.PENDING, expires_at__lt=timezone.now(), payments__isnull=True)
    count, _ = qs.delete()
    return count


# Хуучин нэрийг (cron команд, дуудлагууд) хадгална.
expire_unpaid_orders = delete_expired_orders


@transaction.atomic
def create_order(*, ticket_type_id, quantity, user=None, phone="", email="") -> TicketOrder:
    # Нэг төрлийн тасалбарыг зэрэг зарахад хязгаар хэтрэхээс сэргийлж мөрийг түгжинэ.
    ticket_type = TicketType.objects.select_for_update().filter(pk=ticket_type_id).first()
    if ticket_type is None or not ticket_type.is_on_sale:
        raise ValidationError({"ticket_type": "Энэ тасалбар борлуулалтад байхгүй байна."})
    if not 1 <= quantity <= ticket_type.max_per_order:
        raise ValidationError({"quantity": f"1-{ticket_type.max_per_order} ширхэг захиална уу."})
    if quantity > ticket_type.remaining:
        # Үлдсэн тоог олон нийтэд ил гаргахгүй.
        raise ValidationError({"quantity": "Хүссэн тоогоор тасалбар үлдээгүй байна. Тоогоо багасгаж үзнэ үү."})

    if user is not None and user.is_authenticated:
        phone, email = user.phone, user.email
    else:
        user = None

    order = TicketOrder.objects.create(
        ticket_type=ticket_type,
        user=user,
        phone=phone,
        email=email,
        quantity=quantity,
        unit_price=ticket_type.price,
        amount_due=ticket_type.price * quantity,
        expires_at=timezone.now() + timedelta(hours=settings.UNPAID_ORDER_TTL_HOURS),
    )
    if order.amount_due == 0:
        mark_order_paid(order)
    return order


GIFT_MAX_QUANTITY = 20


@transaction.atomic
def create_gift_order(*, ticket_type, quantity, user, note="", issued_by=None) -> TicketOrder:
    """Админ бүртгэлтэй хэрэглэгчид үнэгүй тасалбар олгоно.

    Төлбөргүй, шууд баталгаажина. Тасалбар хэрэглэгчийн «Миний тасалбар»-т нэмэгдэж, QR нь имэйлээр очно.
    Борлуулалтын хугацаа, идэвхтэй эсэхийг үл харгалзана. Харин танхимын багтаамжийн тул төрлийн хязгаарт тооцогдоно.
    """
    ticket_type = TicketType.objects.select_for_update().get(pk=ticket_type.pk)
    if not 1 <= quantity <= GIFT_MAX_QUANTITY:
        raise ValidationError({"quantity": f"1-{GIFT_MAX_QUANTITY} хүн байна."})
    if quantity > ticket_type.remaining:
        raise ValidationError({
            "quantity": f"«{ticket_type.name}» төрөлд {ticket_type.remaining} л үлдсэн. "
            "Хязгаарыг нэмэх эсвэл өөр төрөл сонгоно уу."
        })
    now = timezone.now()
    order = TicketOrder.objects.create(
        ticket_type=ticket_type,
        user=user,
        phone=user.phone,
        email=user.email,
        quantity=quantity,
        unit_price=0,
        amount_due=0,
        expires_at=now,
        is_gift=True,
        gift_note=note,
        issued_by=issued_by,
    )
    mark_order_paid(order)
    return order


def mark_order_paid(order: TicketOrder) -> Ticket:
    """Төлбөр баталгаажмагц тасалбар (8 оронтой дугаартай) үүсгэж, имэйлээр илгээнэ."""
    order.status = OrderStatus.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=["status", "paid_at"])
    ticket, _ = Ticket.objects.get_or_create(
        order=order,
        defaults={
            "ticket_type": order.ticket_type,
            "quantity": order.quantity,
            "user": order.user,
            "phone": order.phone,
            "email": order.email,
        },
    )
    from .emails import send_ticket_email

    transaction.on_commit(lambda: send_ticket_email(order.pk))
    return ticket


def cancel_order(order: TicketOrder) -> None:
    order.status = OrderStatus.CANCELLED
    order.save(update_fields=["status"])
    Ticket.objects.filter(order=order, status=Ticket.Status.ACTIVE).update(status=Ticket.Status.CANCELLED)


@transaction.atomic
def reactivate_order(order: TicketOrder) -> None:
    """Цуцлагдсан захиалгыг дахин pending болгоно (админ)."""
    ticket_type = TicketType.objects.select_for_update().get(pk=order.ticket_type_id)
    if order.status != OrderStatus.CANCELLED:
        return
    if ticket_type.remaining < order.quantity:
        raise ValidationError(f"Үлдэгдэл хүрэлцэхгүй (үлдсэн {ticket_type.remaining}).")
    if order.is_gift:
        # Үнэгүй тасалбар төлбөр хүлээхгүй — шууд хүчинтэй болно.
        order.status = OrderStatus.PAID
        order.save(update_fields=["status"])
        Ticket.objects.filter(order=order, status=Ticket.Status.CANCELLED).update(status=Ticket.Status.ACTIVE)
        return
    order.status = OrderStatus.PENDING
    order.expires_at = timezone.now() + timedelta(hours=settings.UNPAID_ORDER_TTL_HOURS)
    order.save(update_fields=["status", "expires_at"])


class CheckInError(Exception):
    def __init__(self, message: str, status: int, ticket: Ticket | None = None):
        super().__init__(message)
        self.message, self.status, self.ticket = message, status, ticket


@transaction.atomic
def check_in(value: str) -> Ticket:
    """QR (шифрлэгдсэн токен) эсвэл 8 оронтой дугаараар тасалбарыг ашиглагдсан болгоно."""
    value = (value or "").strip()
    number = read_qr_token(value) or value.upper()
    ticket = Ticket.objects.select_for_update().select_related("ticket_type").filter(number=number).first()
    if ticket is None:
        raise CheckInError("Тасалбар олдсонгүй эсвэл QR хүчингүй.", 404)
    if ticket.status == Ticket.Status.CANCELLED:
        raise CheckInError("Тасалбар цуцлагдсан.", 400, ticket)
    if ticket.status == Ticket.Status.USED:
        when = timezone.localtime(ticket.used_at).strftime("%m-%d %H:%M") if ticket.used_at else ""
        raise CheckInError(f"Энэ тасалбар ашиглагдсан ({when}).", 409, ticket)
    ticket.status = Ticket.Status.USED
    ticket.used_at = timezone.now()
    ticket.save(update_fields=["status", "used_at"])
    return ticket
