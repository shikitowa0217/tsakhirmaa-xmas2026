import re
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.codes import find_payment_codes, is_contest_payment_code, is_ticket_payment_code
from apps.contest.models import ContestRegistration
from apps.contest.models import PaymentStatus as ContestStatus
from apps.tickets.models import OrderStatus, TicketOrder
from apps.tickets.services import mark_order_paid

from .models import BankStatement, BankTransaction, Expense, ExpenseCategory, IncomeCategory, Payment, TxnStatus
from .statement_parser import ParsedStatement, StatementError

BANK_FEE_MARKERS = ("шимтгэл", "fees", "fee")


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
    regs = ContestRegistration.objects.filter(status="pending").filter(
        Q(contact_phone__in=phones) | Q(user__phone__in=phones)
    )
    for r in regs:
        found.append((r.payment_code, f"«{r.team_name}» баг ({r.payment_code})"))
    for o in TicketOrder.objects.filter(status=OrderStatus.PENDING, phone__in=phones):
        found.append((o.payment_code, f"тасалбарын захиалга {o.payment_code} ({o.quantity} ш)"))
    return found


def _settle_registration(reg: ContestRegistration) -> str:
    """Багийн кодоор орсон бүх төлбөрийг нэмж, нийт хураамж хүрвэл бүртгэлийг баталгаажуулна."""
    if reg.status != "pending":
        return ""
    total = Decimal(sum(p.amount for p in reg.payments.all()))
    if total >= reg.amount_due:
        reg.status = ContestStatus.PAID
        reg.paid_at = timezone.now()
        reg.save(update_fields=["status", "paid_at"])
        return f"Илүү төлөлт: {total - reg.amount_due:,.0f}₮" if total > reg.amount_due else ""
    return (
        f"Хэсэгчилсэн төлбөр: нийт {total:,.0f}₮ / {reg.amount_due:,}₮ "
        f"({reg.covered_members}/{reg.members.count()} гишүүн)"
    )


def allocate(txn: BankTransaction, target, *, method: str, user=None) -> Payment:
    """Орлогын гүйлгээг захиалга/бүртгэлд холбож, нийт төлсөн дүн хүрвэл баталгаажуулна."""
    if txn.direction != BankTransaction.Direction.IN:
        raise ValueError("Зөвхөн орлогын гүйлгээг төлбөрт холбоно.")
    if hasattr(txn, "payment"):
        raise ValueError("Энэ гүйлгээ аль хэдийн төлбөрт холбогдсон.")
    if isinstance(target, TicketOrder):
        payment = Payment.objects.create(
            transaction=txn, kind=Payment.Kind.TICKET, ticket_order=target,
            amount=txn.amount, method=method, created_by=user,
        )
        paid_total = Decimal(sum(p.amount for p in target.payments.all()))
        note = ""
        if target.status == "pending" and paid_total >= target.amount_due:
            mark_order_paid(target)
            if paid_total > target.amount_due:
                note = f"Илүү төлөлт: {paid_total - target.amount_due:,.0f}₮"
        elif target.status == "pending":
            note = f"Дутуу төлөлт: нийт {paid_total:,.0f}₮ / {target.amount_due:,}₮"
    else:
        # Багийн нэг кодоор гишүүд тус тусдаа ч, нийлж ч төлж болно — бүгд нэмэгдэнэ.
        payment = Payment.objects.create(
            transaction=txn, kind=Payment.Kind.CONTEST, contest_registration=target,
            amount=txn.amount, method=method, created_by=user,
        )
        note = _settle_registration(target)
    txn.status = TxnStatus.MATCHED
    txn.review_note = note
    txn.suggested_code = ""
    txn.income_category = ""
    txn.save(update_fields=["status", "review_note", "suggested_code", "income_category"])
    return payment


def auto_match(txn: BankTransaction) -> str:
    """Гүйлгээний утгаас төлбөрийн кодыг олж автоматаар холбоно.

    Код байхгүй ч утасны дугаар бичсэн бол таарах бүртгэлийг санал болгож 'review' болгоно —
    админ холбогдож тодруулаад баталгаажуулна.
    """
    # Гүйлгээний утган дахь санамсаргүй 6 тэмдэгт кодтой андуурагдахгүйн тулд бодитоор байгаа кодыг л тооцно.
    codes = [c for c in find_payment_codes(txn.description) if is_contest_payment_code(c) or find_target(c)]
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
        elif _is_cancelled(target):
            txn.status, txn.review_note = TxnStatus.REVIEW, f"{codes[0]} цуцлагдсан захиалгад төлбөр орсон."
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
    if _is_cancelled(target):
        raise ValueError("Цуцлагдсан захиалга байна. Эхлээд төлөвийг нь 'Төлбөр баталгаажаагүй' болгоно уу.")
    return allocate(txn, target, method=Payment.Method.MANUAL, user=user)


EXCLUDED_INCOME = "excluded"


def categorize_income(txn: BankTransaction, category: str) -> str:
    """Төлбөрт холбогдоогүй орлогыг ангилна.

    IncomeCategory → «Бусад орлого», "excluded" → «Хамааралгүй», "" → ангиллыг арилгаж кодоор дахин тааруулна.
    """
    if txn.direction != BankTransaction.Direction.IN or hasattr(txn, "payment"):
        raise ValueError("Зөвхөн төлбөрт холбогдоогүй орлогын гүйлгээг ангилна.")
    if category == "":
        txn.income_category = ""
        txn.save(update_fields=["income_category"])
        return auto_match(txn)
    if category == EXCLUDED_INCOME:
        txn.status, txn.income_category = TxnStatus.IGNORED, ""
    elif category in IncomeCategory.values:
        txn.status, txn.income_category = TxnStatus.OTHER_INCOME, category
    else:
        raise ValueError("Буруу ангилал.")
    txn.review_note, txn.suggested_code = "", ""
    txn.save(update_fields=["status", "income_category", "review_note", "suggested_code"])
    return txn.status
