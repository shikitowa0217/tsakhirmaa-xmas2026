from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import OrderStatus, PromoCode, Ticket, TicketOrder, TicketType, normalize_promo_code
from .qr import read_qr_token


def cancel_expired_orders() -> int:
    """Төлөх хугацаа (UNPAID_ORDER_TTL_HOURS) дууссан pending захиалгыг цуцалж, хязгаарыг чөлөөлнө.

    Устгахгүй — хэрэглэгч «Миний тасалбар»-т «Цуцлагдсан» гэж харна. Хожим төлбөр орвол хуулга
    импортлоход «цуцлагдсан захиалгад төлбөр орсон» гэж админд шалгуулна.
    Хэсэгчлэн ч гэсэн төлбөр орсон захиалгыг цуцлахгүй (админ шийднэ).
    expired=True: хожим хуулгад хугацаандаа төлсөн гүйлгээ гарвал захиалга автоматаар сэргэнэ (payments.services).
    """
    ids = list(
        TicketOrder.objects.filter(status=OrderStatus.PENDING, expires_at__lt=timezone.now(), payments__isnull=True)
        .values_list("pk", flat=True)
    )
    # status, төлбөрийг UPDATE-д дахин шалгана: SELECT-ийн дараа (жишээ нь хуулга импортлох transaction-д) төлбөр
    # орсон (PAID эсвэл хэсэгчлэн төлөгдсөн) захиалгыг мөрийн түгжээ суларсны дараа дарж цуцлахгүйн тулд.
    return (
        TicketOrder.objects.filter(pk__in=ids, status=OrderStatus.PENDING, payments__isnull=True)
        .update(status=OrderStatus.CANCELLED, expired=True)
    )


# Хуучин нэрийг (cron команд, дуудлагууд) хадгална.
expire_unpaid_orders = cancel_expired_orders


def pending_order_for(user) -> TicketOrder | None:
    return TicketOrder.objects.filter(user=user, status=OrderStatus.PENDING).first()


PROMO_INVALID = "Промо код буруу эсвэл идэвхгүй байна."
PROMO_EXHAUSTED = "Энэ промо кодын ашиглах тоо дууссан байна."
PROMO_NOT_ALLOWED = "Энэ тасалбарт промо код хэрэглэх боломжгүй."


def find_promo(code: str, ticket_type: TicketType, *, lock: bool = False) -> PromoCode:
    """Тухайн тасалбарт хэрэглэж болох, идэвхтэй, ашиглах тоо нь дуусаагүй промо кодыг олно.
    Үгүй бол ValidationError({"promo_code": ...}).

    lock=True: захиалга үүсгэхэд мөрийг түгжиж, зэрэг ирсэн хүсэлтүүд хязгаарыг хэтрүүлэхээс сэргийлнэ.
    """
    if not ticket_type.allows_promo:
        raise ValidationError({"promo_code": PROMO_NOT_ALLOWED})
    qs = PromoCode.objects.select_for_update() if lock else PromoCode.objects
    promo = qs.filter(event_id=ticket_type.event_id, code=normalize_promo_code(code), is_active=True).first()
    if promo is None:
        raise ValidationError({"promo_code": PROMO_INVALID})
    if promo.remaining_uses == 0:
        raise ValidationError({"promo_code": PROMO_EXHAUSTED})
    return promo


def ticket_type_on_sale(ticket_type_id, *, lock: bool = False) -> TicketType:
    qs = TicketType.objects.select_for_update() if lock else TicketType.objects
    ticket_type = qs.filter(pk=ticket_type_id).first()
    if ticket_type is None or not ticket_type.is_on_sale:
        raise ValidationError({"ticket_type": "Энэ тасалбар борлуулалтад байхгүй байна."})
    return ticket_type


@transaction.atomic
def create_order(*, ticket_type_id, quantity, user, promo_code: str = "") -> TicketOrder:
    """Зөвхөн нэвтэрсэн хэрэглэгч захиална. Нэг хүнд нэгээс илүү төлөгдөөгүй захиалга байхгүй."""
    if user is None or not user.is_authenticated:
        raise ValidationError({"detail": "Тасалбар захиалахын тулд нэвтэрнэ үү."})
    # Нэг хэрэглэгчийн зэрэг ирсэн хүсэлтүүд хоёр захиалга үүсгэхгүйн тулд мөрийг түгжинэ.
    type(user).objects.select_for_update().filter(pk=user.pk).first()
    cancel_expired_orders()
    pending = pending_order_for(user)
    if pending is not None:
        raise ValidationError({
            "detail": f"Танд төлөгдөөгүй захиалга ({pending.payment_code}) байна. "
            "Түүнийг төлөх эсвэл цуцалсны дараа шинээр захиална уу.",
            "pending_code": pending.payment_code,
        })
    return place_order(
        ticket_type_id=ticket_type_id, quantity=quantity, promo_code=promo_code,
        expires_at=timezone.now() + timedelta(hours=settings.UNPAID_ORDER_TTL_HOURS),
        user=user, full_name=user.full_name, phone=user.phone, email=user.email,
    )


@transaction.atomic
def place_order(*, ticket_type_id, quantity, promo_code: str, expires_at, **buyer) -> TicketOrder:
    """Үлдэгдэл, промо кодыг түгжиж шалгаад захиалга үүсгэнэ. `buyer` — TicketOrder-ийн захиалагчийн талбарууд."""
    # Нэг төрлийн тасалбарыг зэрэг зарахад хязгаар хэтрэхээс сэргийлж мөрийг түгжинэ.
    ticket_type = ticket_type_on_sale(ticket_type_id, lock=True)
    if not 1 <= quantity <= ticket_type.max_per_order:
        raise ValidationError({"quantity": f"1-{ticket_type.max_per_order} ширхэг захиална уу."})
    if quantity > ticket_type.remaining:
        # Үлдсэн тоог олон нийтэд ил гаргахгүй.
        raise ValidationError({"quantity": "Хүссэн тоогоор тасалбар үлдээгүй байна. Тоогоо багасгаж үзнэ үү."})
    promo = find_promo(promo_code, ticket_type, lock=True) if normalize_promo_code(promo_code) else None
    discount = promo.discount_for(ticket_type.price, quantity) if promo else 0

    order = TicketOrder.objects.create(
        ticket_type=ticket_type,
        quantity=quantity,
        people_per_ticket=ticket_type.people_per_ticket,
        unit_price=ticket_type.price,
        promo_code=promo,
        discount_amount=discount,
        amount_due=ticket_type.price * quantity - discount,
        expires_at=expires_at,
        **buyer,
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
        raise ValidationError({"quantity": f"1-{GIFT_MAX_QUANTITY} ширхэг байна."})
    if quantity > ticket_type.remaining:
        raise ValidationError({
            "quantity": f"«{ticket_type.name}» төрөлд {ticket_type.remaining} л үлдсэн. "
            "Хязгаарыг нэмэх эсвэл өөр төрөл сонгоно уу."
        })
    now = timezone.now()
    order = TicketOrder.objects.create(
        ticket_type=ticket_type,
        user=user,
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        quantity=quantity,
        people_per_ticket=ticket_type.people_per_ticket,
        unit_price=0,
        amount_due=0,
        expires_at=now,
        is_gift=True,
        gift_note=note,
        issued_by=issued_by,
    )
    mark_order_paid(order)
    return order


@transaction.atomic
def mark_order_paid(order: TicketOrder) -> Ticket:
    """Төлбөр баталгаажмагц тасалбар (8 оронтой дугаартай) үүсгэнэ.

    Имэйлийг энд илгээхгүй: worker (`manage.py run_worker`) email_sent_at хоосон тасалбарыг олж илгээнэ.
    Тэгснээр олон төлбөртэй хуулга импортлоход HTTP хүсэлт SMTP-г хүлээж удаашрахгүй.

    Idempotent: мөрийг түгжиж уншаад, аль хэдийн PAID бол анхны paid_at-ийг хадгалж, байгаа тасалбарыг буцаана.
    """
    locked = TicketOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status != OrderStatus.PAID or locked.paid_at is None:
        locked.status = OrderStatus.PAID
        locked.paid_at = locked.paid_at or timezone.now()
        locked.save(update_fields=["status", "paid_at"])
    # Дуудагчийн объект ч шинэ төлөвийг харна.
    order.status, order.paid_at = locked.status, locked.paid_at
    ticket, _ = Ticket.objects.get_or_create(
        order=order,
        defaults={
            "ticket_type": order.ticket_type,
            "quantity": order.people,
            "user": order.user,
            "phone": order.phone,
            "email": order.email,
        },
    )
    if ticket.status == Ticket.Status.CANCELLED:
        _reissue_ticket(ticket)
    return ticket


def _reissue_ticket(ticket: Ticket) -> None:
    """Буцаалтаар цуцлагдсан захиалга сэргэж дахин төлөгдвөл тасалбар хүчинтэй болж, QR имэйл дахин явна."""
    ticket.status = Ticket.Status.ACTIVE
    ticket.email_sent_at, ticket.email_attempts, ticket.email_next_try_at = None, 0, None
    ticket.save(update_fields=["status", "email_sent_at", "email_attempts", "email_next_try_at"])


@transaction.atomic
def cancel_own_order(user, payment_code: str) -> TicketOrder:
    """Хэрэглэгч өөрийн төлөгдөөгүй захиалгыг цуцална (төлбөр огт ороогүй бол)."""
    order = (
        TicketOrder.objects.select_for_update()
        .filter(user=user, payment_code=(payment_code or "").upper())
        .first()
    )
    if order is None:
        raise ValidationError({"detail": "Захиалга олдсонгүй."})
    cancel_unpaid_order(order)
    return order


def cancel_unpaid_order(order: TicketOrder) -> None:
    """Захиалагч өөрөө цуцлах: зөвхөн төлбөр хүлээгдэж буй, төлбөр огт ороогүй захиалга. Мөр нь түгжигдсэн байна."""
    if order.status != OrderStatus.PENDING:
        raise ValidationError({"detail": "Зөвхөн төлбөр хүлээгдэж буй захиалгыг цуцална."})
    if order.payments.exists():
        raise ValidationError({"detail": "Төлбөр орсон захиалгыг цуцлах боломжгүй. Зохион байгуулагчтай холбогдоно уу."})
    cancel_order(order)


def cancel_order(order: TicketOrder) -> None:
    order.status = OrderStatus.CANCELLED
    order.expired = False  # админ/хэрэглэгч/буцаалтаар цуцалсан — автоматаар сэргээхгүй
    order.save(update_fields=["status", "expired"])
    Ticket.objects.filter(order=order, status=Ticket.Status.ACTIVE).update(status=Ticket.Status.CANCELLED)


@transaction.atomic
def reactivate_order(order: TicketOrder) -> None:
    """Цуцлагдсан захиалгыг дахин pending болгоно (админ)."""
    ticket_type = TicketType.objects.select_for_update().get(pk=order.ticket_type_id)
    # Дуудагчийн өгсөн объект хуучирсан байж болох тул түгжээд дахин уншина.
    order.refresh_from_db(fields=["status"])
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
    # «Нэг хэрэглэгчид нэг л төлөгдөөгүй захиалга» (create_order) зарчмыг хадгална. Бүртгэлгүй захиалгад хамаарахгүй.
    if order.user_id and TicketOrder.objects.filter(user_id=order.user_id, status=OrderStatus.PENDING).exclude(pk=order.pk).exists():
        raise ValidationError("Энэ хэрэглэгчид өөр төлөгдөөгүй захиалга байна. Түүнийг эхлээд цуцлах эсвэл төлүүлнэ үү.")
    if order.promo_code_id:
        # Цуцлагдсан захиалга ашиглалтад тоологддоггүй — сэргээхэд кодын хязгаар хэтрэхгүй эсэхийг шалгана.
        promo = PromoCode.objects.select_for_update().get(pk=order.promo_code_id)
        if promo.remaining_uses == 0:
            raise ValidationError(
                f"«{promo.code}» промо кодын ашиглах тоо ({promo.usage_limit}) дууссан. Хязгаарыг нэмээд дахин оролдоно уу."
            )
    order.status = OrderStatus.PENDING
    order.expired = False
    order.expires_at = timezone.now() + timedelta(hours=settings.UNPAID_ORDER_TTL_HOURS)
    order.save(update_fields=["status", "expired", "expires_at"])
    # Цуцлагдсан үед нь холбосон төлбөр (payments.services.manual_match) хүрэлцэж байвал шууд баталгаажна.
    if order.paid_amount >= order.amount_due:
        mark_order_paid(order)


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
