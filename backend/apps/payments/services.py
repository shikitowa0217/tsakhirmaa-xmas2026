import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.codes import find_payment_codes, is_contest_payment_code, is_ticket_payment_code
from apps.contest.models import ContestRegistration
from apps.contest.models import PaymentStatus as ContestStatus
from apps.tickets.models import OrderStatus, Ticket, TicketOrder, TicketType
from apps.tickets.services import cancel_order, mark_order_paid

from .models import (
    BankStatement, BankTransaction, Expense, ExpenseCategory, IncomeCategory, Payment, PaymentLog, QPayInvoice,
    QPayTransaction, Refund, TxnStatus,
)
from .statement_parser import ParsedStatement, StatementError

# QPay-ийн дансанд шилжүүлсэн мөрийн гүйлгээний утга ингэж эхэлнэ (том, жижиг үсэг хамаагүй).
QPAY_DESCRIPTION_PREFIX = "qpay"
_QPAY_CHARGE_RE = re.compile(r"\bcharge\s*:?\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)", re.IGNORECASE)

BANK_FEE_MARKERS = ("шимтгэл", "fees", "fee")
# Банк хоорондын шилжүүлэг хуулгад хэдэн минут хоцорч бичигдэж болох тул төлөх хугацаанаас хойш үүнийг зөвшөөрнө.
EXPIRY_GRACE = timedelta(hours=1)


@dataclass
class ImportResult:
    statement: BankStatement
    new: int = 0
    duplicates: int = 0
    matched: int = 0
    review: int = 0
    unmatched: int = 0
    expenses: int = 0
    warnings: list[str] = field(default_factory=list)


def find_target(code: str):
    """6 оронтой → тасалбарын захиалга, C+6 → тэмцээний бүртгэл."""
    if is_contest_payment_code(code):
        return ContestRegistration.objects.select_for_update().filter(payment_code=code).first()
    if is_ticket_payment_code(code):
        return TicketOrder.objects.select_for_update().filter(payment_code=code).first()
    return None


def _is_cancelled(target) -> bool:
    return target.status == "cancelled"


def _is_paid(target) -> bool:
    return target.status == "paid"


_PHONE_IN_TEXT = re.compile(r"(?<!\d)(?:976)?(\d{8})(?!\d)")


def phone_candidates(text: str) -> list[tuple[str, str]]:
    """Гүйлгээний утган дахь 8 оронтой утасны дугаартай таарах, төлбөр хүлээгдэж буй бүртгэл/захиалгууд.

    Буцаах: [(төлбөрийн код, тайлбар), ...]
    """
    phones = set(_PHONE_IN_TEXT.findall(re.sub(r"[\s+-]", "", text or "")))
    if not phones:
        return []
    found = []
    regs = ContestRegistration.objects.select_related("contest").filter(status="pending").filter(
        Q(contact_phone__in=phones) | Q(user__phone__in=phones)
    )
    for r in regs:
        found.append((r.payment_code, f"«{r.team_name}» {'тоглогч' if r.contest.is_solo else 'баг'} ({r.payment_code})"))
    for o in TicketOrder.objects.filter(status=OrderStatus.PENDING, phone__in=phones):
        found.append((o.payment_code, f"тасалбарын захиалга {o.payment_code} ({o.quantity} ш)"))
    return found


def _settle_registration(reg: ContestRegistration) -> str:
    """Багийн кодоор орсон бүх төлбөрийг нэмж (буцаалтыг хасаад), нийт хураамж хүрвэл бүртгэлийг баталгаажуулна."""
    total = Decimal(reg.paid_amount)
    if reg.status == "paid":
        return f"Илүү төлөлт: {total - reg.amount_due:,.0f}₮" if total > reg.amount_due else ""
    if reg.status != "pending":
        return ""
    if total >= reg.amount_due:
        reg.status = ContestStatus.PAID
        reg.paid_at = timezone.now()
        reg.save(update_fields=["status", "paid_at"])
        return f"Илүү төлөлт: {total - reg.amount_due:,.0f}₮" if total > reg.amount_due else ""
    return (
        f"Хэсэгчилсэн төлбөр: нийт {total:,.0f}₮ / {reg.amount_due:,}₮ "
        f"({reg.covered_members}/{reg.members.count()} гишүүн)"
    )


def settle_order(order: TicketOrder) -> str:
    """Захиалгад орсон цэвэр дүн хүрвэл төлөгдсөн болгоно. Илүү/дутуу төлөлтийн тэмдэглэлийг буцаана."""
    paid_total = Decimal(order.paid_amount)
    if order.status == "pending" and paid_total >= order.amount_due:
        mark_order_paid(order)
    if order.status == "paid":
        return f"Илүү төлөлт: {paid_total - order.amount_due:,.0f}₮" if paid_total > order.amount_due else ""
    if order.status == "pending":
        return f"Дутуу төлөлт: нийт {paid_total:,.0f}₮ / {order.amount_due:,}₮"
    return ""


def _settle(target) -> str:
    return settle_order(target) if isinstance(target, TicketOrder) else _settle_registration(target)


def restore_expired_order(order, posted_at: datetime, txn: BankTransaction | None = None) -> str:
    """Хугацаа дуусч цуцлагдсан захиалгад хугацаандаа орсон төлбөр ирвэл захиалгыг дахин pending болгоно.

    Хуулгыг оройтож (UNPAID_ORDER_TTL_HOURS-аас хойш) импортлоход хэрэглэгч хохирохгүйн тулд.
    Сэргээсэн бол "" буцаана, үгүй бол админд харуулах шалтгааныг буцаана.
    """
    code = order.payment_code
    if not isinstance(order, TicketOrder) or not order.expired:
        return f"{code} цуцлагдсан захиалгад төлбөр орсон. Холбоод буцаалт хийх эсвэл захиалгыг сэргээнэ үү."
    deadline = timezone.localtime(order.expires_at).strftime("%m-%d %H:%M")
    if posted_at > order.expires_at + EXPIRY_GRACE:
        return (
            f"{code}: төлөх хугацаа ({deadline}) дууссаны дараа төлсөн. Үлдэгдэл байвал захиалгыг сэргээгээд холбох, "
            "эсвэл холбоод буцаалт хийнэ үү."
        )
    ticket_type = TicketType.objects.select_for_update().get(pk=order.ticket_type_id)
    if ticket_type.remaining < order.quantity:
        return (
            f"{code}: хугацаандаа ({deadline}) төлсөн ч тасалбар дууссан (үлдсэн {ticket_type.remaining}). "
            "Холбоод буцаалт хийнэ үү, эсвэл хязгаарыг нэмээд захиалгыг сэргээнэ үү."
        )
    # Промо кодын хязгаарыг энд шалгахгүй: хэрэглэгч хугацаандаа, хөнгөлөлттэй дүнгээр төлсөн тул хүндэтгэнэ
    # (хязгаар 1-ээр хэтэрч болно). Админ гараар сэргээхэд (tickets.services.reactivate_order) шалгана.
    order.status, order.expired = OrderStatus.PENDING, False
    order.save(update_fields=["status", "expired"])
    _log(PaymentLog.Action.STATUS, from_code=code, transaction=txn,
         note=f"Хугацаандаа ({deadline}) төлсөн тул хугацаа дуусч цуцлагдсан захиалгыг автоматаар сэргээсэн")
    return ""


def allocate(txn: BankTransaction, target, *, method: str, user=None) -> Payment:
    """Орлогын гүйлгээг захиалга/бүртгэлд холбож, нийт төлсөн дүн хүрвэл баталгаажуулна."""
    if txn.direction != BankTransaction.Direction.IN:
        raise ValueError("Зөвхөн орлогын гүйлгээг төлбөрт холбоно.")
    if hasattr(txn, "payment"):
        raise ValueError("Энэ гүйлгээ аль хэдийн төлбөрт холбогдсон.")
    if hasattr(txn, "qpay_transaction"):
        raise ValueError("Энэ бол QPay-ээр аль хэдийн тооцсон төлбөрийн дансны орлого.")
    # Багийн нэг кодоор гишүүд тус тусдаа ч, нийлж ч төлж болно — бүгд нэмэгдэнэ.
    payment = Payment.objects.create(transaction=txn, amount=txn.amount, method=method, created_by=user, **_target_fields(target))
    note = _settle(target)
    txn.status = TxnStatus.MATCHED
    txn.review_note = note
    txn.suggested_code = ""
    txn.income_category = ""
    txn.save(update_fields=["status", "review_note", "suggested_code", "income_category"])
    return payment


def _link_qpay_settlement(txn: BankTransaction, order) -> bool:
    """QPay-ээр тооцсон төлбөрийн мөнгө дансанд орж ирсэн мөр бол холбож, орлогод давхар тооцохгүй.

    Шимтгэл хассан цэвэр дүн яг таарсан үед л автоматаар холбоно. Шимтгэлгүй бол хэрэглэгч дансаар давхар
    төлсөнтэй ялгагдахгүй тул админд үлдээнэ.
    """
    if hasattr(txn, "qpay_transaction"):
        return True
    if not isinstance(order, TicketOrder):
        return False
    candidates = QPayTransaction.objects.select_for_update().filter(
        invoice__ticket_order=order, settlement__isnull=True, fee__gt=0,
    )
    settled = next((q for q in candidates if q.net_amount == txn.amount), None)
    if settled is None:
        return False
    settled.settlement = txn
    settled.save(update_fields=["settlement"])
    return True


def _is_qpay_deposit(txn: BankTransaction) -> bool:
    return txn.description.strip().lower().startswith(QPAY_DESCRIPTION_PREFIX)


def _charge_in(description: str) -> Decimal | None:
    """Гүйлгээний утган дахь QPay-ийн суутгал: «..., CHARGE: 303.00 ₮»."""
    found = _QPAY_CHARGE_RE.search(description)
    return Decimal(found.group(1).replace(",", "")) if found else None


def _mark_qpay_deposit(txn: BankTransaction) -> None:
    """QPay-ээс дансанд шилжүүлсэн мөрийг ангилж, суутгасан шимтгэлийг уншаад QPay төлбөртэй нь холбоно.

    Утга: «qpay <QPay-ийн дугаар>, <нэхэмжлэхийн дугаар>, CHARGE: <шимтгэл> ₮».
    """
    invoice = QPayInvoice.objects.filter(number__in=re.findall(r"[A-Z0-9]+", txn.description.upper())).first()
    payment = getattr(txn, "qpay_transaction", None)
    if invoice is not None and payment is None:
        payment = invoice.transactions.select_for_update().filter(settlement__isnull=True).first()
        if payment is not None:
            payment.settlement = txn
            payment.save(update_fields=["settlement"])
    charge = _charge_in(txn.description)
    txn.withheld_fee = charge if charge is not None else (payment.fee if payment else 0)
    txn.status, txn.review_note, txn.suggested_code = TxnStatus.QPAY, "", ""
    if payment is None and invoice is not None:
        txn.status = TxnStatus.REVIEW
        txn.review_note = (
            f"{invoice.number}: QPay-ээс мөнгө орсон ч төлбөр нь бүртгэгдээгүй, эсвэл энэ нэхэмжлэхийн орлого давхардсан. "
            "Django admin → QPay нэхэмжлэхүүд хэсгээс шалгана уу."
        )
    elif payment is None:
        txn.review_note = "Манай QPay нэхэмжлэх олдсонгүй — тасалбарын орлогод тооцогдоогүй."
    txn.save(update_fields=["status", "review_note", "suggested_code", "withheld_fee"])


@transaction.atomic
def auto_match(txn: BankTransaction) -> str:
    """Гүйлгээний утгаас төлбөрийн кодыг олж автоматаар холбоно.

    Код байхгүй ч утасны дугаар бичсэн бол таарах бүртгэлийг санал болгож 'review' болгоно —
    админ холбогдож тодруулаад баталгаажуулна.

    find_target нь select_for_update ашигладаг тул transaction дотор ажиллана: админы «дахин тулгах»,
    ангилал арилгах зэрэг transaction-гүй дуудлагаас ч (Postgres-д) алдаагүй ажиллана.
    """
    # Гүйлгээний утган дахь санамсаргүй 6 тэмдэгт кодтой андуурагдахгүйн тулд бодитоор байгаа кодыг л тооцно.
    codes = [c for c in find_payment_codes(txn.description) if is_contest_payment_code(c) or find_target(c)]
    # Захиалгын код бичсэн бол хэрэглэгч өөрөө дансаар шилжүүлсэн байж болох тул доорх энгийн журмаар тулгана.
    if _is_qpay_deposit(txn) and not codes:
        _mark_qpay_deposit(txn)
        return txn.status
    txn.suggested_code = ""
    if not codes:
        candidates = phone_candidates(txn.description)
        if len(candidates) == 1:
            code, label = candidates[0]
            txn.status, txn.suggested_code = TxnStatus.REVIEW, code
            txn.review_note = f"Утасны дугаар {label}-тай таарч байна. Холбогдож тодруулаад баталгаажуулна уу."
        elif candidates:
            txn.status = TxnStatus.REVIEW
            txn.review_note = ("Утасны дугаар олон бүртгэлтэй таарч байна: " + "; ".join(l for _, l in candidates))[:300]
        else:
            txn.status, txn.review_note = TxnStatus.UNMATCHED, ""
    elif len(codes) > 1:
        txn.status, txn.review_note = TxnStatus.REVIEW, f"Олон код олдсон: {', '.join(codes)}"
    else:
        target = find_target(codes[0])
        if target is None:
            txn.status, txn.review_note = TxnStatus.REVIEW, f"{codes[0]} код бүхий захиалга олдсонгүй."
        elif _link_qpay_settlement(txn, target):
            _mark_qpay_deposit(txn)
            return txn.status
        elif _is_cancelled(target) and (reason := restore_expired_order(target, txn.posted_at, txn)):
            txn.status, txn.review_note = TxnStatus.REVIEW, reason
        elif _is_paid(target):
            txn.status, txn.review_note = TxnStatus.REVIEW, f"{codes[0]} аль хэдийн бүрэн төлөгдсөн — илүү/давхар төлбөр байж болзошгүй."
        else:
            allocate(txn, target, method=Payment.Method.AUTO)
            return txn.status
    txn.save(update_fields=["status", "review_note", "suggested_code"])
    return txn.status


def _guess_category(description: str) -> str:
    low = description.lower()
    return ExpenseCategory.BANK_FEE if any(m in low for m in BANK_FEE_MARKERS) else ExpenseCategory.UNCATEGORIZED


@transaction.atomic
def import_statement(parsed: ParsedStatement, *, file_name: str, user=None) -> ImportResult:
    if BankStatement.objects.filter(file_sha256=parsed.file_sha256).exists():
        raise StatementError("Энэ файлыг өмнө нь импортолсон байна.")

    fingerprints = [r.fingerprint for r in parsed.rows]
    existing = set(
        BankTransaction.objects.filter(fingerprint__in=fingerprints).values_list("fingerprint", flat=True)
    )
    new_rows = [r for r in parsed.rows if r.fingerprint not in existing]

    warnings = []
    # Өмнөх импорттой залгаа эсэхийг шалгана: өмнөх хамгийн сүүлийн гүйлгээний үлдэгдэл = энэ хуулгын эхний үлдэгдэл.
    first = parsed.rows[0]
    prev = (
        BankTransaction.objects.filter(account_number=parsed.account_number, posted_at__lt=first.posted_at)
        .order_by("-posted_at", "-row_number")
        .first()
    )
    if prev and not existing and prev.balance != parsed.opening_balance:
        warnings.append(
            f"Өмнөх импортын сүүлийн үлдэгдэл ({prev.balance:,.2f}) энэ хуулгын эхний үлдэгдэлтэй "
            f"({parsed.opening_balance:,.2f}) таарахгүй — хооронд импортлоогүй гүйлгээ байж болзошгүй."
        )

    statement = BankStatement.objects.create(
        file_name=file_name[:255],
        file_sha256=parsed.file_sha256,
        account_number=parsed.account_number,
        period_start=parsed.period_start,
        period_end=parsed.period_end,
        opening_balance=parsed.opening_balance,
        closing_balance=parsed.closing_balance,
        total_credit=parsed.total_credit,
        total_debit=parsed.total_debit,
        rows_total=len(parsed.rows),
        rows_new=len(new_rows),
        rows_duplicate=len(parsed.rows) - len(new_rows),
        warnings="\n".join(warnings),
        imported_by=user,
    )
    result = ImportResult(statement=statement, new=len(new_rows), duplicates=statement.rows_duplicate, warnings=warnings)

    for row in new_rows:
        is_income = row.credit > 0
        txn = BankTransaction.objects.create(
            statement=statement,
            row_number=row.row_number,
            account_number=parsed.account_number,
            posted_at=row.posted_at,
            channel=row.channel,
            direction=BankTransaction.Direction.IN if is_income else BankTransaction.Direction.OUT,
            amount=row.credit if is_income else row.debit,
            balance=row.balance,
            counterparty=row.counterparty,
            description=row.description,
            fingerprint=row.fingerprint,
            status=TxnStatus.UNMATCHED if is_income else TxnStatus.EXPENSE,
        )
        if is_income:
            status = auto_match(txn)
            if status == TxnStatus.MATCHED:
                result.matched += 1
            elif status == TxnStatus.REVIEW:
                result.review += 1
            else:
                result.unmatched += 1
        else:
            Expense.objects.create(transaction=txn, category=_guess_category(row.description))
            result.expenses += 1
    return result


@transaction.atomic
def manual_match(txn: BankTransaction, code: str, user) -> Payment:
    codes = find_payment_codes(code)
    if len(codes) != 1:
        raise ValueError("Зөв төлбөрийн код оруулна уу (жишээ нь T7K2MQX).")
    target = find_target(codes[0])
    if target is None:
        raise ValueError(f"{codes[0]} код бүхий захиалга олдсонгүй.")
    payment = allocate(txn, target, method=Payment.Method.MANUAL, user=user)
    if _is_cancelled(target):
        # Цуцлагдсан хэвээр холбоно: мөнгийг буцаалтаар бүртгэх, эсвэл захиалгыг сэргээхэд (reactivate_order) энэ
        # төлбөр тооцогдоно. Тасалбар/QR автоматаар гарахгүй.
        txn.review_note = (
            f"{target.payment_code} цуцлагдсан хэвээр холбогдсон: мөнгийг буцаах, эсвэл захиалгыг сэргээнэ үү."
        )
        txn.save(update_fields=["review_note"])
    return payment


EXCLUDED_INCOME = "excluded"
QPAY_INCOME = "qpay"


@transaction.atomic
def categorize_income(txn: BankTransaction, category: str) -> str:
    """Төлбөрт холбогдоогүй орлогыг ангилна.

    IncomeCategory → «Бусад орлого», "excluded" → «Хамааралгүй», "qpay" → «QPay тасалбар»,
    "" → ангиллыг арилгаж кодоор дахин тааруулна.
    """
    if txn.direction != BankTransaction.Direction.IN or hasattr(txn, "payment"):
        raise ValueError("Зөвхөн төлбөрт холбогдоогүй орлогын гүйлгээг ангилна.")
    if category == "":
        txn.income_category = ""
        txn.save(update_fields=["income_category"])
        return auto_match(txn)
    if category == EXCLUDED_INCOME:
        txn.status, txn.income_category = TxnStatus.IGNORED, ""
    elif category == QPAY_INCOME:
        # Админ өөрөө шийдсэн тул шалгах шаардлагатай байсан ч энэ ангилалд үлдээнэ.
        _mark_qpay_deposit(txn)
        txn.status, txn.income_category = TxnStatus.QPAY, ""
    elif category in IncomeCategory.values:
        txn.status, txn.income_category = TxnStatus.OTHER_INCOME, category
    else:
        raise ValueError("Буруу ангилал.")
    txn.review_note, txn.suggested_code = "", ""
    txn.save(update_fields=["status", "income_category", "review_note", "suggested_code"])
    return txn.status


# ---------- Төлбөр шилжүүлэх, буцаалт ----------


def _target_fields(target) -> dict:
    if isinstance(target, TicketOrder):
        return {"kind": Payment.Kind.TICKET, "ticket_order": target, "contest_registration": None}
    return {"kind": Payment.Kind.CONTEST, "ticket_order": None, "contest_registration": target}


def _target_by_code(code: str):
    codes = find_payment_codes(code)
    if len(codes) != 1:
        raise ValueError("Зөв төлбөрийн код оруулна уу (тасалбар: 6 тэмдэгт, тэмцээн: C + 6 тэмдэгт).")
    target = find_target(codes[0])
    if target is None:
        raise ValueError(f"{codes[0]} код бүхий захиалга, бүртгэл олдсонгүй.")
    return target


def _locked(target):
    """Дуудагчийн объект хуучирсан байж болох тул мөрийг түгжээд дахин уншина."""
    return type(target).objects.select_for_update().get(pk=target.pk)


def _has_used_ticket(target) -> bool:
    return isinstance(target, TicketOrder) and Ticket.objects.filter(order=target, status=Ticket.Status.USED).exists()


def _log(action, *, user=None, **kw) -> PaymentLog:
    return PaymentLog.objects.create(action=action, user=user, **kw)


def _cancel_target(target, *, user, reason: str) -> None:
    """Захиалга (тасалбар/QR хүчингүй, тоо чөлөөлөгдөнө) эсвэл бүртгэлийг цуцална."""
    if isinstance(target, TicketOrder):
        cancel_order(target)
    else:
        target.status = ContestStatus.CANCELLED
        target.save(update_fields=["status"])
    _log(PaymentLog.Action.STATUS, user=user, from_code=target.payment_code, note=f"Цуцалсан: {reason}"[:500])


def _short_after(target, amount: Decimal) -> bool:
    return target.status != "cancelled" and Decimal(target.paid_amount) - amount < target.amount_due


def preview_refund(target, amount: Decimal) -> bool:
    """Энэ буцаалтын дараа тасалбарын захиалга цуцлагдах (QR хүчингүй) эсэх.

    Тэмцээний бүртгэлийг буцаалт хэзээ ч цуцлахгүй — гишүүн гарсан, андуурсан мөнгө г.м. хэсэгчилсэн буцаалтаар
    багийг бүхэлд нь хасахгүйн тулд. Бүртгэлийг цуцлах бол админ «Бүртгэл цуцлах»-аар тусад нь шийднэ.
    """
    return isinstance(target, TicketOrder) and _short_after(target, amount)


def preview_unpay(target, amount: Decimal) -> bool:
    """Энэ буцаалтын дараа төлөгдсөн бүртгэл «Төлбөр хүлээгдэж байна» болох эсэх."""
    return isinstance(target, ContestRegistration) and target.status == "paid" and _short_after(target, amount)


def pending_refund_for(target, amount: Decimal):
    """Зарлагатай хараахан нийлээгүй, ижил дүнтэй (урьдчилан бүртгэсэн) буцаалт."""
    target_filter = {"ticket_order": target} if isinstance(target, TicketOrder) else {"contest_registration": target}
    return (
        Refund.objects.select_for_update()
        .filter(transaction__isnull=True, amount=amount, **target_filter)
        .order_by("created_at").first()
    )


def _has_unlinked_refunds(target) -> bool:
    target_filter = {"ticket_order": target} if isinstance(target, TicketOrder) else {"contest_registration": target}
    return Refund.objects.filter(transaction__isnull=True, **target_filter).exists()


def _mark_refund_expense(txn: BankTransaction, refund: Refund, user) -> None:
    """Буцаасан зарлагыг «Буцаалт» ангилалд оруулна — зардлын нийлбэрт тооцогдохгүй."""
    expense, _ = Expense.objects.get_or_create(transaction=txn)
    expense.category = ExpenseCategory.REFUND
    if not expense.purpose:
        expense.purpose = f"Буцаалт: {refund.target.payment_code}"[:300]
    expense.updated_by = user
    expense.save()


def _check_refund_txn(txn: BankTransaction, amount: Decimal) -> None:
    if txn.direction != BankTransaction.Direction.OUT:
        raise ValueError("Буцаалтыг зөвхөн зарлагын гүйлгээтэй холбоно.")
    if Refund.objects.filter(transaction=txn).exists():
        raise ValueError("Энэ зарлага аль хэдийн буцаалттай холбогдсон.")
    if Decimal(amount) != txn.amount:
        raise ValueError(f"Буцаалтын дүн ({Decimal(amount):,.0f}₮) зарлагын дүнтэй ({txn.amount:,.0f}₮) таарахгүй байна.")


@transaction.atomic
def link_refund(refund: Refund, txn: BankTransaction, user=None) -> Refund:
    """Урьдчилан бүртгэсэн буцаалтыг хуулгад орж ирсэн зарлагын гүйлгээтэй нийлүүлнэ."""
    refund = Refund.objects.select_for_update().get(pk=refund.pk)
    if refund.transaction_id:
        raise ValueError("Энэ буцаалт аль хэдийн зарлагатай холбогдсон.")
    _check_refund_txn(txn, refund.amount)
    refund.transaction = txn
    refund.save(update_fields=["transaction"])
    _mark_refund_expense(txn, refund, user)
    _log(PaymentLog.Action.REFUND_LINK, user=user, refund=refund, transaction=txn,
         from_code=refund.target.payment_code, amount=refund.amount)
    return refund


@transaction.atomic
def create_refund(code: str, *, reason: str, user=None, amount=None, txn: BankTransaction | None = None) -> Refund:
    """Захиалга/бүртгэлд орсон мөнгийг буцаасныг бүртгэнэ.

    txn өгвөл (банкны зарлагын мөрөөс) дүн нь зарлагын дүн байна. Ижил дүнтэй, хүлээгдэж буй буцаалт байвал
    шинээр үүсгэхгүй, түүнийг энэ зарлагатай нийлүүлнэ.
    Буцаалтын дараа цэвэр төлсөн дүн шаардлагаас доош орвол захиалга (тасалбар/QR) эсвэл бүртгэл цуцлагдана;
    зөвхөн илүү төлөлтийг буцаавал төлөв өөрчлөгдөхгүй.
    """
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("Буцаалтын шалтгааныг бичнэ үү.")
    if txn is not None:
        amount = txn.amount if amount in (None, "") else amount
    try:
        amount = Decimal(str(amount))
    except Exception:
        raise ValueError("Буцаах дүнг зөв оруулна уу.")
    if amount <= 0:
        raise ValueError("Буцаах дүн 0-ээс их байна.")
    target = _locked(_target_by_code(code))
    if txn is not None:
        _check_refund_txn(txn, amount)
        pending = pending_refund_for(target, amount)
        if pending is not None:
            return link_refund(pending, txn, user)
        if _has_unlinked_refunds(target):
            # Урьдчилан бүртгэсэн буцаалт байхад өөр дүнтэй шинэ буцаалт үүсгэвэл нэг мөнгийг хоёр удаа хасна.
            raise ValueError(
                f"{target.payment_code}-д зарлагатай нийлээгүй, өөр дүнтэй буцаалт бүртгэгдсэн байна. "
                "Давхар хасагдахгүйн тулд эхлээд тэр буцаалтын дүнг шалгана уу."
            )
    paid = Decimal(target.paid_amount)
    if amount > paid:
        raise ValueError(f"Буцаах дүн ({amount:,.0f}₮) {target.payment_code}-д орсон цэвэр дүнгээс ({paid:,.0f}₮) их байна.")
    cancels = preview_refund(target, amount)
    unpays = preview_unpay(target, amount)
    if cancels and _has_used_ticket(target):
        raise ValueError("Үүдэнд ашигласан тасалбарын мөнгийг бүтэн буцаах боломжгүй (зөвхөн илүү төлөлтийг буцаана).")
    fields = _target_fields(target)
    refund = Refund.objects.create(amount=amount, reason=reason[:300], transaction=txn, created_by=user, **fields)
    _log(PaymentLog.Action.REFUND, user=user, refund=refund, transaction=txn, from_code=target.payment_code,
         amount=amount, note=reason[:500])
    if txn is not None:
        _mark_refund_expense(txn, refund, user)
    if cancels:
        _cancel_target(target, user=user, reason=f"мөнгийг буцаасан ({amount:,.0f}₮)")
    elif unpays:
        target.status, target.paid_at = ContestStatus.PENDING, None
        target.save(update_fields=["status", "paid_at"])
        _log(PaymentLog.Action.STATUS, user=user, from_code=target.payment_code,
             note=f"Төлбөр хүлээгдэж байна болгосон: {amount:,.0f}₮ буцаасан")
    return refund


@transaction.atomic
def restore_registration(reg: ContestRegistration, *, user=None) -> ContestRegistration:
    """Цуцлагдсан тэмцээний бүртгэлийг сэргээнэ: орсон цэвэр төлбөр хүрвэл «Төлсөн», үгүй бол «Төлбөр хүлээгдэж байна»."""
    reg = ContestRegistration.objects.select_for_update().get(pk=reg.pk)
    if reg.status != ContestStatus.CANCELLED:
        raise ValueError("Зөвхөн цуцлагдсан бүртгэлийг сэргээнэ.")
    if reg.member_count > 1 and ContestRegistration.objects.filter(
        contest=reg.contest, team_name__iexact=reg.team_name
    ).exclude(status=ContestStatus.CANCELLED).exclude(pk=reg.pk).exists():
        raise ValueError(f"«{reg.team_name}» нэртэй өөр идэвхтэй баг байна.")
    reg.status, reg.paid_at = ContestStatus.PENDING, None
    reg.save(update_fields=["status", "paid_at"])
    _settle_registration(reg)
    _log(PaymentLog.Action.STATUS, user=user, from_code=reg.payment_code, note=f"Бүртгэлийг сэргээсэн → {reg.status}")
    return reg


@transaction.atomic
def reassign_payment(payment: Payment, code: str, *, user=None, note: str = "") -> Payment:
    """Андуурч өөр код руу тулгагдсан төлбөрийг зөв захиалга/бүртгэл рүү шилжүүлнэ.

    Хуучин зорилт: төлсөн цэвэр дүн хүрэлцэхгүй болвол — төлөгдсөн тасалбарын захиалга цуцлагдаж QR хүчингүй,
    тоо нь чөлөөлөгдөнө; төлөгдсөн бүртгэл «Төлбөр хүлээгдэж байна» болно. Шинэ зорилт дахин тооцоологдоно
    (хүрвэл баталгаажна). Илүү гарсан дүнг гүйлгээний тэмдэглэлд бичнэ — түүнийг буцаалтаар бүртгэж болно.
    """
    payment = Payment.objects.select_for_update(of=("self",)).select_related("transaction").get(pk=payment.pk)
    if payment.transaction is None:
        raise ValueError("QPay-ээр орсон төлбөрийг шилжүүлэх боломжгүй.")
    old = _locked(payment.target)
    new = _target_by_code(code)
    if type(new) is type(old) and new.pk == old.pk:
        raise ValueError("Төлбөр аль хэдийн энэ кодод холбогдсон байна.")
    if new.status == "cancelled":
        raise ValueError(f"{new.payment_code} цуцлагдсан байна. Эхлээд төлөвийг нь сэргээнэ үү.")
    if _has_used_ticket(old):
        raise ValueError(f"{old.payment_code} захиалгын тасалбар үүдэнд ашиглагдсан тул төлбөрийг шилжүүлэх боломжгүй.")

    for k, v in _target_fields(new).items():
        setattr(payment, k, v)
    payment.save(update_fields=["kind", "ticket_order", "contest_registration"])

    # Хуучин зорилт: мөнгө нь гарсан тул дахин тооцно.
    if old.status == "paid" and Decimal(old.paid_amount) < old.amount_due:
        if isinstance(old, TicketOrder):
            _cancel_target(old, user=user, reason=f"төлбөрийг {new.payment_code} руу шилжүүлсэн")
        else:
            old.status, old.paid_at = ContestStatus.PENDING, None
            old.save(update_fields=["status", "paid_at"])
            _log(PaymentLog.Action.STATUS, user=user, from_code=old.payment_code,
                 note=f"Төлбөр хүлээгдэж байна болгосон: төлбөрийг {new.payment_code} руу шилжүүлсэн")

    settle_note = _settle(_locked(new))
    txn = payment.transaction
    txn.review_note = f"{old.payment_code} → {new.payment_code} шилжүүлсэн. {settle_note}".strip()[:300]
    txn.save(update_fields=["review_note"])
    _log(PaymentLog.Action.REASSIGN, user=user, payment=payment, transaction=txn, from_code=old.payment_code,
         to_code=new.payment_code, amount=payment.amount, note=note[:500])
    return payment
