"""Тасалбарын захиалга, тэмцээний бүртгэлийг (доор «зорилт», target) QPay-ээр төлөх урсгал.

1. open_invoice — хэрэглэгч төлбөрийн хэсгийг нээхэд QPay нэхэмжлэх үүсгэнэ (байвал дахин ашиглана).
2. request_check — QPay callback илгээмэгц нэхэмжлэхийг шалгах дараалалд оруулна. Callback гарын үсэггүй тул
   агуулгад нь итгэхгүй: зөвхөн «шалгах цаг боллоо» гэсэн дохио.
3. process_checks (worker) — QPay-ээс гүйлгээг асууж, батлагдвал зорилтыг төлөгдсөн болгоно.
   check_open_invoice — үүнийг хэрэглэгч «Гүйлгээг шалгах» товчоор шууд хийлгэнэ (callback саатсан, алдагдсан үед).
4. process_cancellations (worker) — зорилт нь цуцлагдсан/өөр замаар төлөгдсөн нэхэмжлэхийг QPay дээр хаана.
"""

import logging
import secrets
from datetime import timedelta
from decimal import ROUND_CEILING, Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.codes import random_code
from apps.contest.models import ContestRegistration
from apps.tickets.models import TicketOrder

from . import qpay
from .models import Payment, QPayInvoice, QPayTransaction
from .services import find_target, locked_target, restore_expired_order, settle, target_fields

Target = TicketOrder | ContestRegistration
# Захиалга, бүртгэлийн төлөвийн утга ижил (OrderStatus, contest.PaymentStatus).
PENDING, PAID, CANCELLED = "pending", "paid", "cancelled"

log = logging.getLogger(__name__)

# Алдаа гарвал, эсвэл гүйлгээ хараахан харагдахгүй бол 20, 40, 80 ... секундын дараа дахин оролдоно.
MAX_ATTEMPTS = 6
RETRY_BASE_SECONDS = 10
INVOICE_SUFFIX_LENGTH = 4


class QPayUnavailable(Exception):
    """Энэ төлбөрийг QPay-ээр төлөх боломжгүй. Текст нь хэрэглэгчид харагдана."""


def _remaining(target: Target) -> int:
    return target.amount_due - target.paid_amount


def is_payable(target: Target) -> bool:
    if not qpay.is_configured() or target.status != PENDING or _remaining(target) < qpay.MIN_AMOUNT:
        return False
    if isinstance(target, TicketOrder):
        # Тасалбарыг бүтэн дүнгээр нь төлнө. Тэмцээний хураамжийн үлдэгдлийг л төлж болно.
        return target.expires_at > timezone.now() and target.paid_amount == 0
    return True


def _callback_url(token: str) -> str:
    return f"{settings.SITE_URL}/{settings.URL_PREFIX}api/payments/qpay/callback/{token}/"


def surcharge_for(amount: int) -> int:
    """Захиалгын дүн дээр нэмэх QPay нэмэгдэл, бүхэл төгрөг рүү дээш тоймлоно."""
    return int((amount * settings.QPAY_SURCHARGE_PERCENT / 100).to_integral_value(ROUND_CEILING))


@transaction.atomic
def open_invoice(user, payment_code: str) -> QPayInvoice:
    """Төлөгдөөгүй зорилтын нээлттэй нэхэмжлэх. find_target мөрийг түгждэг тул давхар хүсэлт хоёрыг үүсгэхгүй."""
    target = find_target(payment_code.upper())
    if target is None or target.user_id != user.pk:
        raise QPayUnavailable("Захиалга олдсонгүй.")
    return _open_invoice_for(target)


@transaction.atomic
def open_guest_invoice(guest_token: str) -> QPayInvoice:
    """Нэвтрэхгүйгээр хийсэн захиалгын нээлттэй нэхэмжлэх."""
    order = TicketOrder.objects.select_for_update().filter(guest_token=guest_token).first()
    if order is None:
        raise QPayUnavailable("Захиалга олдсонгүй.")
    if not order.email:
        # Мэдээлэлгүй захиалгыг төлүүлбэл тасалбарыг илгээх хаяггүй болно.
        raise QPayUnavailable("Нэр, утас, имэйлээ оруулна уу.")
    return _open_invoice_for(order)


@transaction.atomic
def open_order_invoice(order: TicketOrder) -> QPayInvoice:
    """Эзэмшигчийг нь аль хэдийн шалгасан захиалгын нээлттэй нэхэмжлэх."""
    return _open_invoice_for(TicketOrder.objects.select_for_update().get(pk=order.pk))


def _open_invoice_for(target: Target) -> QPayInvoice:
    if not is_payable(target):
        raise QPayUnavailable("Энэ төлбөрийг QPay-ээр төлөх боломжгүй.")
    due = _remaining(target)
    surcharge = surcharge_for(due)
    still_open = target.qpay_invoices.filter(status=QPayInvoice.Status.OPEN)
    # Хаагдах дараалалд орсныг дахин ашиглахгүй: промо код хэрэглээд буцааж хасвал дүн нь эргээд таарч болно.
    existing = still_open.filter(amount=due + surcharge, cancel_due_at__isnull=True).first()
    if existing is not None:
        return existing
    # Төлөх дүн өөрчлөгдсөн (промо код, хэсэгчлэн дансаар төлсөн г.м.) бол хуучин дүнтэй QR-ыг QPay дээр хаана.
    still_open.filter(cancel_due_at__isnull=True).update(cancel_due_at=timezone.now())
    return _create_invoice(target, due + surcharge, surcharge)


def _create_invoice(target: Target, total: int, surcharge: int) -> QPayInvoice:
    # sender_invoice_no QPay дээр давтагдах ёсгүй — оролдлого бүрт шинэ дугаар.
    number = target.payment_code + random_code(INVOICE_SUFFIX_LENGTH)
    token = secrets.token_urlsafe(32)
    fields = target_fields(target)
    label = "Tasalbar" if fields["kind"] == Payment.Kind.TICKET else "Temtseen"
    try:
        created = qpay.create_invoice(
            number=number, receiver_code=str(target.user_id or target.payment_code), description=f"{label} {target.payment_code}",
            amount=total, callback_url=_callback_url(token),
        )
    except qpay.QPayError as e:
        log.error("QPay нэхэмжлэх үүсгэж чадсангүй: code=%s %s", target.payment_code, e)
        # Нэвтрэхгүйгээр захиалсан хүнд дансаар шилжүүлэх сонголт байхгүй.
        advice = "Дансаар шилжүүлэх эсвэл дараа дахин оролдоно уу." if target.user_id else "Түр хүлээгээд дахин оролдоно уу."
        raise QPayUnavailable(f"QPay түр ажиллахгүй байна. {advice}") from e
    return QPayInvoice.objects.create(
        ticket_order=fields["ticket_order"], contest_registration=fields["contest_registration"],
        number=number, callback_token=token, amount=total, surcharge=surcharge,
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


@transaction.atomic
def check_open_invoice(order: TicketOrder) -> None:
    """Захиалгын нээлттэй нэхэмжлэхийн төлбөрийг QPay-ээс шууд асууна. Төлөгдсөн бол тасалбар үүснэ."""
    invoice = order.qpay_invoices.select_for_update().filter(status=QPayInvoice.Status.OPEN).first()
    if invoice is None:
        return
    try:
        _check(invoice)
    except qpay.QPayError as e:
        log.warning("QPay шалгалтын алдаа: invoice=%s %s", invoice.number, e)
        raise QPayUnavailable("Гүйлгээг шалгаж чадсангүй. Түр хүлээгээд дахин оролдоно уу.") from e


# ---------- Worker ----------

def process_checks(limit: int = 5) -> int:
    """Callback ирсэн нэхэмжлэхүүдийг QPay-ээс шалгана. Шийдэгдсэн тоог буцаана."""
    return sum(_process_next("check", _check) for _ in range(limit)) if qpay.is_configured() else 0


def process_cancellations(limit: int = 5) -> int:
    """Зорилт нь төлбөр хүлээхээ больсон нэхэмжлэхийг QPay дээр цуцална — хуучин QR-аар төлөхөөс сэргийлнэ."""
    if not qpay.is_configured():
        return 0
    QPayInvoice.objects.filter(
        status=QPayInvoice.Status.OPEN, cancel_due_at__isnull=True, cancel_attempts=0,
    ).exclude(
        Q(ticket_order__status=PENDING) | Q(contest_registration__status=PENDING)
    ).update(cancel_due_at=timezone.now())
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
    target = locked_target(invoice.target)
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
    problem = _problem_with(target, txn)
    if problem:
        txn.needs_review, txn.review_note = True, problem[:300]
        txn.save(update_fields=["needs_review", "review_note"])
        log.error("QPay төлбөрийг админ шалгах шаардлагатай: code=%s payment=%s", target.payment_code, txn.payment_id)
        return txn
    allocate_transaction(txn, target)
    return txn


def _surcharge_in(invoice: QPayInvoice, paid: Decimal) -> Decimal:
    """Төлсөн дүнгийн нэмэгдэлд ногдох хэсэг. Дутуу төлсөн бол эхлээд үндсэн дүнг хаана."""
    over_order_amount = paid - (invoice.amount - invoice.surcharge)
    return min(invoice.surcharge, max(Decimal(0), over_order_amount))


def _problem_with(target: Target, txn: QPayTransaction) -> str:
    """Төлбөрийг автоматаар тооцож болохгүй шалтгаан ("" — болно). Хугацаандаа төлсөн захиалгыг сэргээнэ."""
    if target.status == PAID:
        return f"{target.payment_code} аль хэдийн төлөгдсөн — давхар төлбөр байж болзошгүй."
    if target.status == CANCELLED:
        return restore_expired_order(target, txn.paid_at)
    if target.paid_amount > 0 and txn.order_amount > _remaining(target):
        return f"{target.payment_code}-д банкны хуулгаар төлбөр орсон байна — нэг мөнгө хоёр тооцогдохоос сэргийлж шалгана уу."
    return ""


def allocate_transaction(txn: QPayTransaction, target: Target, user=None) -> Payment:
    """Гүйлгээг зорилтын төлбөр болгож, дүн хүрвэл баталгаажуулна (тасалбар үүсгэнэ)."""
    payment = Payment.objects.create(
        qpay_transaction=txn, amount=txn.order_amount, method=Payment.Method.QPAY, created_by=user, **target_fields(target),
    )
    txn.needs_review, txn.review_note = False, settle(target)[:300]
    txn.save(update_fields=["needs_review", "review_note"])
    return payment


@transaction.atomic
def attach_reviewed(txn: QPayTransaction, user) -> Payment:
    """Админ шалгаад гүйлгээг зорилтод нь тооцно. Цуцлагдсан бол эхлээд сэргээсэн байх ёстой."""
    txn = QPayTransaction.objects.select_for_update().get(pk=txn.pk)
    target = locked_target(txn.invoice.target)
    if hasattr(txn, "payment"):
        raise ValueError(f"{txn.payment_id} аль хэдийн тооцогдсон.")
    if target.status != PENDING:
        raise ValueError(f"{target.payment_code} «{target.get_status_display()}» төлөвтэй. Эхлээд сэргээнэ үү.")
    return allocate_transaction(txn, target, user)
