"""Тасалбарын захиалгыг QPay-ээр төлөх урсгал.

1. open_invoice — хэрэглэгч төлбөрийн хэсгийг нээхэд QPay нэхэмжлэх үүсгэнэ (байвал дахин ашиглана).
2. request_check — QPay callback илгээмэгц нэхэмжлэхийг шалгах дараалалд оруулна. Callback гарын үсэггүй тул
   агуулгад нь итгэхгүй: зөвхөн «шалгах цаг боллоо» гэсэн дохио.
3. process_checks (worker) — QPay-ээс гүйлгээг асууж, батлагдвал захиалгыг төлөгдсөн болгоно.
4. process_cancellations (worker) — захиалга нь цуцлагдсан/өөр замаар төлөгдсөн нэхэмжлэхийг QPay дээр хаана.
"""

import logging
import secrets
from datetime import timedelta
from decimal import ROUND_CEILING, Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.codes import random_code
from apps.tickets.models import OrderStatus, TicketOrder

from . import qpay
from .models import Payment, QPayInvoice, QPayTransaction
from .services import restore_expired_order, settle_order

log = logging.getLogger(__name__)

# Алдаа гарвал, эсвэл гүйлгээ хараахан харагдахгүй бол 20, 40, 80 ... секундын дараа дахин оролдоно.
MAX_ATTEMPTS = 6
RETRY_BASE_SECONDS = 10
INVOICE_SUFFIX_LENGTH = 4


class QPayUnavailable(Exception):
    """Энэ захиалгыг QPay-ээр төлөх боломжгүй. Текст нь хэрэглэгчид харагдана."""


def is_payable(order: TicketOrder) -> bool:
    return (
        qpay.is_configured()
        and order.status == OrderStatus.PENDING
        and order.expires_at > timezone.now()
        and order.amount_due >= qpay.MIN_AMOUNT
        and order.paid_amount == 0
    )


def _callback_url(token: str) -> str:
    return f"{settings.SITE_URL}/{settings.URL_PREFIX}api/payments/qpay/callback/{token}/"


def surcharge_for(amount: int) -> int:
    """Захиалгын дүн дээр нэмэх QPay нэмэгдэл, бүхэл төгрөг рүү дээш тоймлоно."""
    return int((amount * settings.QPAY_SURCHARGE_PERCENT / 100).to_integral_value(ROUND_CEILING))


@transaction.atomic
def open_invoice(user, payment_code: str) -> QPayInvoice:
    """Төлөгдөөгүй захиалгын нээлттэй нэхэмжлэх. Мөрийг түгжсэн тул давхар хүсэлт хоёр нэхэмжлэх үүсгэхгүй."""
    order = TicketOrder.objects.select_for_update().filter(user=user, payment_code=payment_code.upper()).first()
    if order is None:
        raise QPayUnavailable("Захиалга олдсонгүй.")
    if not is_payable(order):
        raise QPayUnavailable("Энэ захиалгыг QPay-ээр төлөх боломжгүй.")
    existing = order.qpay_invoices.filter(status=QPayInvoice.Status.OPEN).first()
    if existing is not None:
        return existing

    # sender_invoice_no QPay дээр давтагдах ёсгүй — оролдлого бүрт шинэ дугаар.
    number = order.payment_code + random_code(INVOICE_SUFFIX_LENGTH)
    token = secrets.token_urlsafe(32)
    surcharge = surcharge_for(order.amount_due)
    total = order.amount_due + surcharge
    try:
        created = qpay.create_invoice(
            number=number, receiver_code=str(user.pk), description=f"Tasalbar {order.payment_code}",
            amount=total, callback_url=_callback_url(token),
        )
    except qpay.QPayError as e:
        log.error("QPay нэхэмжлэх үүсгэж чадсангүй: order=%s %s", order.payment_code, e)
        raise QPayUnavailable("QPay түр ажиллахгүй байна. Дансаар шилжүүлэх эсвэл дараа дахин оролдоно уу.") from e
    return QPayInvoice.objects.create(
        ticket_order=order, number=number, callback_token=token, amount=total, surcharge=surcharge,
        invoice_id=created.invoice_id, qr_text=created.qr_text, qr_image=created.qr_image,
        short_url=created.short_url, bank_links=created.bank_links,
    )


def request_check(callback_token: str) -> bool:
    """Нэхэмжлэхийг шалгах дараалалд оруулна. Ийм токен байхгүй бол False."""
    invoices = QPayInvoice.objects.filter(callback_token=callback_token)
    # Аль хэдийн дараалалд байгаа бол оролдлогын тоог дахин эхлүүлэхгүй.
    invoices.exclude(status=QPayInvoice.Status.PAID).filter(check_due_at__isnull=True).update(
        check_due_at=timezone.now(), check_attempts=0,
    )
    return invoices.exists()


# ---------- Worker ----------

def process_checks(limit: int = 5) -> int:
    """Callback ирсэн нэхэмжлэхүүдийг QPay-ээс шалгана. Шийдэгдсэн тоог буцаана."""
    return sum(_process_next("check", _check) for _ in range(limit)) if qpay.is_configured() else 0


def process_cancellations(limit: int = 5) -> int:
    """Захиалга нь төлбөр хүлээхээ больсон нэхэмжлэхийг QPay дээр цуцална — хуучин QR-аар төлөхөөс сэргийлнэ."""
    if not qpay.is_configured():
        return 0
    QPayInvoice.objects.filter(
        status=QPayInvoice.Status.OPEN, cancel_due_at__isnull=True, cancel_attempts=0,
    ).exclude(ticket_order__status=OrderStatus.PENDING).update(cancel_due_at=timezone.now())
    return sum(_process_next("cancel", _cancel) for _ in range(limit))


def _process_next(job: str, run) -> bool:
    """`job` ("check" / "cancel")-ийн хугацаа болсон нэг нэхэмжлэхийг боловсруулна. Амжилттай дууссан бол True."""
    due_field, attempts_field = f"{job}_due_at", f"{job}_attempts"
    with transaction.atomic():
        invoice = (
            QPayInvoice.objects.select_for_update(skip_locked=True)
            .filter(**{f"{due_field}__lte": timezone.now()}).order_by(due_field).first()
        )
        if invoice is None:
            return False
        try:
            with transaction.atomic():
                done = run(invoice)
        except qpay.QPayError as e:
            log.warning("QPay %s алдаа: invoice=%s %s", job, invoice.number, e)
            done = False
        except Exception:  # Нэг эвдэрсэн мөр бусад ажлыг (OTP, имэйл) зогсоохгүй.
            log.exception("QPay %s алдаа: invoice=%s", job, invoice.number)
            done = False
        attempts = getattr(invoice, attempts_field) + 1
        retry_at = None
        if not done and attempts < MAX_ATTEMPTS:
            retry_at = timezone.now() + timedelta(seconds=RETRY_BASE_SECONDS * 2 ** attempts)
        elif not done:
            log.error("QPay %s %s удаа бүтсэнгүй: invoice=%s — Django admin-аас шалгана уу.", job, attempts, invoice.number)
        QPayInvoice.objects.filter(pk=invoice.pk).update(**{due_field: retry_at, attempts_field: attempts})
        return done


def _check(invoice: QPayInvoice) -> bool:
    paid = [
        p for p in qpay.payments_of_invoice(invoice.invoice_id) if p.is_paid and p.invoice_id == invoice.invoice_id
    ]
    for payment in paid:
        record_payment(invoice, payment)
    return bool(paid)


def _cancel(invoice: QPayInvoice) -> bool:
    qpay.cancel_invoice(invoice.invoice_id)
    QPayInvoice.objects.filter(pk=invoice.pk, status=QPayInvoice.Status.OPEN).update(status=QPayInvoice.Status.CANCELLED)
    return True


# ---------- Төлбөр бүртгэх ----------

@transaction.atomic
def record_payment(invoice: QPayInvoice, info: qpay.PaymentInfo) -> QPayTransaction:
    """QPay-ээр батлагдсан гүйлгээг бүртгэнэ. Нэг payment_id хэдэн ч удаа ирсэн нэг л удаа тооцогдоно."""
    order = TicketOrder.objects.select_for_update().get(pk=invoice.ticket_order_id)
    txn, created = QPayTransaction.objects.get_or_create(
        payment_id=info.payment_id,
        defaults={
            "invoice": invoice, "amount": info.amount, "fee": info.fee, "paid_at": info.paid_at,
            "surcharge": _surcharge_in(invoice, info.amount),
        },
    )
    if not created:
        return txn
    QPayInvoice.objects.filter(pk=invoice.pk).update(status=QPayInvoice.Status.PAID)
    problem = _problem_with(order, txn)
    if problem:
        txn.needs_review, txn.review_note = True, problem[:300]
        txn.save(update_fields=["needs_review", "review_note"])
        log.error("QPay төлбөрийг админ шалгах шаардлагатай: order=%s payment=%s", order.payment_code, txn.payment_id)
        return txn
    allocate_transaction(txn, order)
    return txn


def _surcharge_in(invoice: QPayInvoice, paid: Decimal) -> Decimal:
    """Төлсөн дүнгийн нэмэгдэлд ногдох хэсэг. Дутуу төлсөн бол эхлээд захиалгын дүнг хаана."""
    over_order_amount = paid - (invoice.amount - invoice.surcharge)
    return min(invoice.surcharge, max(Decimal(0), over_order_amount))


def _problem_with(order: TicketOrder, txn: QPayTransaction) -> str:
    """Төлбөрийг автоматаар тооцож болохгүй шалтгаан ("" — болно). Хугацаандаа төлсөн захиалгыг сэргээнэ."""
    if order.status == OrderStatus.PAID:
        return f"{order.payment_code} аль хэдийн төлөгдсөн — давхар төлбөр байж болзошгүй."
    if order.status == OrderStatus.CANCELLED:
        return restore_expired_order(order, txn.paid_at)
    if order.paid_amount > 0:
        return f"{order.payment_code}-д банкны хуулгаар төлбөр орсон байна — нэг мөнгө хоёр тооцогдохоос сэргийлж шалгана уу."
    return ""


def allocate_transaction(txn: QPayTransaction, order: TicketOrder, user=None) -> Payment:
    """Гүйлгээг захиалгын төлбөр болгож, дүн хүрвэл тасалбар үүсгэнэ."""
    payment = Payment.objects.create(
        qpay_transaction=txn, kind=Payment.Kind.TICKET, ticket_order=order, amount=txn.order_amount,
        method=Payment.Method.QPAY, created_by=user,
    )
    txn.needs_review, txn.review_note = False, settle_order(order)[:300]
    txn.save(update_fields=["needs_review", "review_note"])
    return payment


@transaction.atomic
def attach_reviewed(txn: QPayTransaction, user) -> Payment:
    """Админ шалгаад гүйлгээг захиалгад нь тооцно. Цуцлагдсан захиалгыг эхлээд сэргээсэн байх ёстой."""
    txn = QPayTransaction.objects.select_for_update().get(pk=txn.pk)
    order = TicketOrder.objects.select_for_update().get(pk=txn.invoice.ticket_order_id)
    if hasattr(txn, "payment"):
        raise ValueError(f"{txn.payment_id} аль хэдийн тооцогдсон.")
    if order.status != OrderStatus.PENDING:
        raise ValueError(f"{order.payment_code} «{order.get_status_display()}» төлөвтэй. Эхлээд захиалгыг сэргээнэ үү.")
    return allocate_transaction(txn, order, user)
