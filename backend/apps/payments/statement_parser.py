"""Банкны дансны хуулга (.xlsx)-г уншиж, хатуу шалгана. Хоёр загварыг 1-р мөрийн гарчгаар нь танина:

Худалдаа хөгжлийн банк — "Депозит дансны хуулга"
  1-р мөр: "Дансны дугаар: ...", "Эхний үлдэгдэл: ...", "Эцсийн үлдэгдэл: ...", "Хамрах хугацаа: ..."
  2..N мөр: огноо | суваг | орлого | зарлага | ханш | харьцсан данс | үлдэгдэл | утга
  Сүүлийн мөр: "Нийт:" | | нийт орлого | нийт зарлага

Хаан банк — "Депозит дансны дэлгэрэнгүй хуулга"
  1-р мөр: ... "Интервал:" | эхлэх | "-" | дуусах | ... | "IBAN: MN.."
  2-р мөр: Гүйлгээний огноо | Салбар | Эхний үлдэгдэл | Кредит гүйлгээ | Дебит гүйлгээ (сөрөг) |
           Эцсийн үлдэгдэл | Гүйлгээний утга | Харьцсан данс
  Сүүлийн мөр: "Нийт дүн:" | | | нийт кредит | нийт дебит
"""

import hashlib
import io
import re
import warnings
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import openpyxl

TZ = ZoneInfo("Asia/Ulaanbaatar")
CENT = Decimal("0.01")
MAX_FILE_BYTES = 5 * 1024 * 1024
KHAN_TITLE = "Депозит дансны дэлгэрэнгүй хуулга"
TDB_TITLE = "Депозит дансны хуулга"
# ХХБ-ны баганын байрлал
TDB_DATE, TDB_CHANNEL, TDB_CREDIT, TDB_DEBIT, TDB_RATE, TDB_COUNTERPARTY, TDB_BALANCE, TDB_DESCRIPTION = range(8)

# Толгойн нэр → дотоод түлхүүр
COLUMNS = {
    "Гүйлгээний огноо": "date",
    "Салбар": "branch",
    "Эхний үлдэгдэл": "opening",
    "Кредит гүйлгээ": "credit",
    "Дебит гүйлгээ": "debit",
    "Эцсийн үлдэгдэл": "closing",
    "Гүйлгээний утга": "description",
    "Харьцсан данс": "counterparty",
}


class StatementError(Exception):
    def __init__(self, errors):
        self.errors = errors if isinstance(errors, list) else [errors]
        super().__init__("; ".join(self.errors))


@dataclass
class ParsedRow:
    row_number: int
    posted_at: datetime
    channel: str
    credit: Decimal
    debit: Decimal
    counterparty: str
    balance: Decimal
    description: str
    opening: Decimal = Decimal("0.00")
    fingerprint: str = ""


@dataclass
class ParsedStatement:
    file_sha256: str
    account_number: str
    period_start: date
    period_end: date
    opening_balance: Decimal
    closing_balance: Decimal
    total_credit: Decimal
    total_debit: Decimal
    rows: list[ParsedRow] = field(default_factory=list)


def _money(value, label, row_no) -> Decimal:
    if value is None or value == "":
        return Decimal("0.00")
    try:
        if isinstance(value, (int, float)):
            amount = Decimal(str(value))
        else:
            amount = Decimal(str(value).replace(",", "").replace(" ", ""))
    except InvalidOperation:
        raise StatementError(f"{row_no}-р мөр: {label} тоо биш байна ({value!r}).")
    if amount != amount.quantize(CENT):
        raise StatementError(f"{row_no}-р мөр: {label} 2-оос олон бутархай оронтой ({value!r}).")
    return amount.quantize(CENT)


def _datetime(value, row_no) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.strptime(str(value).strip(), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            raise StatementError(f"{row_no}-р мөр: огноо буруу форматтай ({value!r}).")
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt


def _date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    m = re.fullmatch(r"(\d{4})[/.-](\d{2})[/.-](\d{2})", _text(value))
    return date(int(m[1]), int(m[2]), int(m[3])) if m else None


def _text(value) -> str:
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip()


def _header(cells: list) -> dict:
    """1-р мөрөөс данс, интервалыг уншина."""
    texts = [_text(c) for c in cells]
    if KHAN_TITLE not in texts:
        raise StatementError(f"Энэ файл Хаан банкны '{KHAN_TITLE}' загвартай биш байна.")
    info = {}
    for i, t in enumerate(texts):
        if t.startswith("IBAN"):
            digits = re.sub(r"\D", "", t.partition(":")[2])
            # MN + 2 шалгах орон + 4 банкны код + данс → сүүлийн 10 орон нь дансны дугаар
            info["iban"] = digits
            info["account"] = digits[-10:]
        if t == "Интервал:":
            start = _date(cells[i + 1]) if i + 1 < len(cells) else None
            end = _date(cells[i + 3]) if i + 3 < len(cells) else None
            if start and end:
                info["period"] = (min(start, end), max(start, end))
    if "account" not in info:
        raise StatementError("Толгой мэдээлэлд IBAN / дансны дугаар байхгүй байна.")
    if "period" not in info:
        raise StatementError("Толгой мэдээлэлд 'Интервал' (хамрах хугацаа) байхгүй байна.")
    return info


def fingerprint(account: str, row: ParsedRow) -> str:
    """Нэг гүйлгээг давтагдашгүй тодорхойлох hash. Үлдэгдэл орсон тул ижил цагт ижил дүнтэй хоёр гүйлгээ ч ялгарна."""
    parts = [
        account,
        row.posted_at.isoformat(),
        f"{row.credit:.2f}",
        f"{row.debit:.2f}",
        f"{row.balance:.2f}",
        row.counterparty,
        row.description,
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _account_matches(account: str, iban: str, expected: str) -> bool:
    expected = re.sub(r"\D", "", expected or "")
    return not expected or expected == account or iban.endswith(expected)


def parse_statement(data: bytes, expected_account: str = "") -> ParsedStatement:
    if len(data) > MAX_FILE_BYTES:
        raise StatementError("Файл хэт том байна (5MB-аас ихгүй).")
    try:
        with warnings.catch_warnings():
            # Хаан банкны файлд default style байдаггүй — хор хөнөөлгүй анхааруулга.
            warnings.simplefilter("ignore", UserWarning)
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise StatementError("Excel (.xlsx) файл уншиж чадсангүй.")
    ws = wb.worksheets[0]
    all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()
    if len(all_rows) < 2:
        raise StatementError("Хуулга хоосон байна.")

    titles = [_text(c) for c in all_rows[0]]
    if TDB_TITLE in titles:
        return _parse_tdb(all_rows, data, expected_account)
    if KHAN_TITLE in titles:
        return _parse_khan(all_rows, data, expected_account)
    raise StatementError(
        f"Хуулгын загвар танигдсангүй. Худалдаа хөгжлийн банкны «{TDB_TITLE}» эсвэл "
        f"Хаан банкны «{KHAN_TITLE}» .xlsx файл оруулна уу."
    )


def _finish(data, account, period, opening, closing, rows, errors) -> ParsedStatement:
    """Хоёр загварт нийтлэг: hash, файл доторх давхардал, алдааг нэгтгэх."""
    seen = set()
    for row in rows:
        row.fingerprint = fingerprint(account, row)
        if row.fingerprint in seen:
            errors.append(f"{row.row_number}-р мөр: файл дотор давхардсан гүйлгээ.")
        seen.add(row.fingerprint)
    if errors:
        raise StatementError(errors)
    return ParsedStatement(
        file_sha256=hashlib.sha256(data).hexdigest(),
        account_number=account,
        period_start=period[0],
        period_end=period[1],
        opening_balance=opening,
        closing_balance=closing,
        total_credit=sum((r.credit for r in rows), Decimal("0.00")),
        total_debit=sum((r.debit for r in rows), Decimal("0.00")),
        rows=rows,
    )


def _tdb_period(text: str) -> tuple[date, date]:
    found = re.findall(r"(\d{4})[./](\d{2})[./](\d{2})", text or "")
    if len(found) != 2:
        raise StatementError(f"Хамрах хугацааг уншиж чадсангүй ({text!r}).")
    a, b = (date(int(y), int(m), int(d)) for y, m, d in found)
    return min(a, b), max(a, b)


def _parse_tdb(all_rows: list, data: bytes, expected_account: str) -> ParsedStatement:
    """Худалдаа хөгжлийн банкны «Депозит дансны хуулга»."""
    header = {}
    for c in all_rows[0]:
        t = _text(c)
        if ":" in t:
            k, _, v = t.partition(":")
            header[k.strip()] = v.strip()
    for key in ("Дансны дугаар", "Эхний үлдэгдэл", "Эцсийн үлдэгдэл", "Хамрах хугацаа"):
        if key not in header:
            raise StatementError(f"Толгой мэдээлэлд '{key}' байхгүй байна.")
    account = re.sub(r"\D", "", header["Дансны дугаар"].split()[0])
    if not _account_matches(account, account, expected_account):
        raise StatementError(f"Дансны дугаар таарахгүй байна: файлд {account}, тохиргоонд {expected_account}.")

    errors: list[str] = []
    opening = _money(header["Эхний үлдэгдэл"], "Эхний үлдэгдэл", 1)
    closing = _money(header["Эцсийн үлдэгдэл"], "Эцсийн үлдэгдэл", 1)
    period = _tdb_period(header["Хамрах хугацаа"])

    rows: list[ParsedRow] = []
    totals_row = None
    for idx, raw in enumerate(all_rows[1:], start=2):
        raw = list(raw) + [None] * (8 - len(raw))
        if not any(v not in (None, "") for v in raw):
            continue
        if _text(raw[TDB_DATE]).startswith("Нийт"):
            totals_row = (idx, raw)
            continue
        if totals_row is not None:
            errors.append(f"{idx}-р мөр: 'Нийт' мөрийн дараа гүйлгээ байна.")
            continue
        try:
            row = ParsedRow(
                row_number=idx,
                posted_at=_datetime(raw[TDB_DATE], idx),
                channel=_text(raw[TDB_CHANNEL]),
                credit=_money(raw[TDB_CREDIT], "Орлого", idx),
                debit=_money(raw[TDB_DEBIT], "Зарлага", idx),
                counterparty=_text(raw[TDB_COUNTERPARTY]),
                balance=_money(raw[TDB_BALANCE], "Үлдэгдэл", idx),
                description=_text(raw[TDB_DESCRIPTION]),
            )
        except StatementError as e:
            errors.extend(e.errors)
            continue
        if row.credit < 0 or row.debit < 0:
            errors.append(f"{idx}-р мөр: сөрөг дүн байна.")
        if (row.credit > 0) == (row.debit > 0):
            errors.append(f"{idx}-р мөр: орлого, зарлагын яг нэг нь л утгатай байх ёстой.")
        if not period[0] <= row.posted_at.date() <= period[1]:
            errors.append(f"{idx}-р мөр: огноо {row.posted_at:%Y-%m-%d} хамрах хугацаанаас гадуур байна.")
        rows.append(row)

    if not rows:
        errors.append("Хуулгад гүйлгээ алга.")
    if totals_row is None:
        errors.append("'Нийт' мөр олдсонгүй — файл бүрэн биш байж болзошгүй.")

    # Үлдэгдлийн гинж: эхний үлдэгдэл + орлого − зарлага = мөр бүрийн үлдэгдэл.
    running = opening
    for i, row in enumerate(rows):
        row.opening = running
        if i and row.posted_at < rows[i - 1].posted_at:
            errors.append(f"{row.row_number}-р мөр: огнооны дараалал алдагдсан.")
        running = running + row.credit - row.debit
        if running != row.balance:
            errors.append(
                f"{row.row_number}-р мөр: үлдэгдэл таарахгүй (тооцоолсон {running:,.2f}, файлд {row.balance:,.2f})."
            )
            running = row.balance
    if rows and rows[-1].balance != closing:
        errors.append(f"Эцсийн үлдэгдэл таарахгүй (сүүлийн мөр {rows[-1].balance:,.2f}, толгойд {closing:,.2f}).")

    total_credit = sum((r.credit for r in rows), Decimal("0.00"))
    total_debit = sum((r.debit for r in rows), Decimal("0.00"))
    if totals_row is not None:
        idx, raw = totals_row
        if _money(raw[TDB_CREDIT], "Нийт орлого", idx) != total_credit:
            errors.append(f"Нийт орлого таарахгүй (мөрүүдийн нийлбэр {total_credit:,.2f}).")
        if _money(raw[TDB_DEBIT], "Нийт зарлага", idx) != total_debit:
            errors.append(f"Нийт зарлага таарахгүй (мөрүүдийн нийлбэр {total_debit:,.2f}).")
    if opening + total_credit - total_debit != closing:
        errors.append("Эхний үлдэгдэл + орлого − зарлага ≠ эцсийн үлдэгдэл.")

    return _finish(data, account, period, opening, closing, rows, errors)


def _parse_khan(all_rows: list, data: bytes, expected_account: str) -> ParsedStatement:
    """Хаан банкны «Депозит дансны дэлгэрэнгүй хуулга»."""
    if len(all_rows) < 3:
        raise StatementError("Хуулга хоосон байна.")
    info = _header(all_rows[0])
    account = info["account"]
    period_start, period_end = info["period"]
    if not _account_matches(account, info["iban"], expected_account):
        raise StatementError(f"Дансны дугаар таарахгүй байна: файлд {account}, тохиргоонд {expected_account}.")

    # Баганын толгой мөрийг олж, нэрээр нь индекс тогтооно.
    head_idx = next((i for i, r in enumerate(all_rows[:10]) if "Гүйлгээний огноо" in [_text(c) for c in r]), None)
    if head_idx is None:
        raise StatementError("'Гүйлгээний огноо' баганын толгой олдсонгүй.")
    names = [_text(c) for c in all_rows[head_idx]]
    col = {}
    for title, key in COLUMNS.items():
        if title not in names:
            raise StatementError(f"'{title}' багана олдсонгүй.")
        col[key] = names.index(title)

    def cell(raw, key):
        i = col[key]
        return raw[i] if i < len(raw) else None

    errors: list[str] = []
    rows: list[ParsedRow] = []
    totals_row = None
    for idx, raw in enumerate(all_rows[head_idx + 1:], start=head_idx + 2):
        if not any(v not in (None, "") for v in raw):
            continue
        first = _text(raw[0])
        if first.startswith("Нийт"):
            totals_row = (idx, raw)
            continue
        if totals_row is not None:
            errors.append(f"{idx}-р мөр: 'Нийт дүн' мөрийн дараа гүйлгээ байна.")
            continue
        try:
            debit = _money(cell(raw, "debit"), "Дебит", idx)
            row = ParsedRow(
                row_number=idx,
                posted_at=_datetime(cell(raw, "date"), idx),
                channel=_text(cell(raw, "branch")),
                credit=_money(cell(raw, "credit"), "Кредит", idx),
                debit=abs(debit),  # Хаан банк дебитийг сөрөг тоогоор өгдөг
                counterparty=_text(cell(raw, "counterparty")),
                balance=_money(cell(raw, "closing"), "Эцсийн үлдэгдэл", idx),
                description=_text(cell(raw, "description")),
                opening=_money(cell(raw, "opening"), "Эхний үлдэгдэл", idx),
            )
        except StatementError as e:
            errors.extend(e.errors)
            continue
        if debit > 0:
            errors.append(f"{idx}-р мөр: дебит эерэг тоо байна (Хаан банкны хуулгад сөрөг байх ёстой).")
        if row.credit < 0:
            errors.append(f"{idx}-р мөр: кредит сөрөг байна.")
        if (row.credit > 0) == (row.debit > 0):
            errors.append(f"{idx}-р мөр: кредит, дебитийн яг нэг нь л утгатай байх ёстой.")
        if not period_start <= row.posted_at.date() <= period_end:
            errors.append(f"{idx}-р мөр: огноо {row.posted_at:%Y-%m-%d} интервалаас гадуур байна.")
        rows.append(row)

    if not rows:
        errors.append("Хуулгад гүйлгээ алга.")
    if totals_row is None:
        errors.append("'Нийт дүн' мөр олдсонгүй — файл бүрэн биш байж болзошгүй.")

    # Үлдэгдлийн гинж: мөр бүрт эхний + кредит − дебит = эцсийн, мөн эхний үлдэгдэл = өмнөх мөрийн эцсийн үлдэгдэл.
    for i, row in enumerate(rows):
        if i and row.posted_at < rows[i - 1].posted_at:
            errors.append(f"{row.row_number}-р мөр: огнооны дараалал алдагдсан.")
        if i and row.opening != rows[i - 1].balance:
            errors.append(
                f"{row.row_number}-р мөр: эхний үлдэгдэл ({row.opening:,.2f}) өмнөх мөрийн эцсийн үлдэгдэлтэй "
                f"({rows[i - 1].balance:,.2f}) таарахгүй."
            )
        expected = row.opening + row.credit - row.debit
        if expected != row.balance:
            errors.append(
                f"{row.row_number}-р мөр: үлдэгдэл таарахгүй (тооцоолсон {expected:,.2f}, файлд {row.balance:,.2f})."
            )

    total_credit = sum((r.credit for r in rows), Decimal("0.00"))
    total_debit = sum((r.debit for r in rows), Decimal("0.00"))
    if totals_row is not None:
        idx, raw = totals_row
        if _money(cell(raw, "credit"), "Нийт кредит", idx) != total_credit:
            errors.append(f"Нийт кредит таарахгүй (мөрүүдийн нийлбэр {total_credit:,.2f}).")
        if abs(_money(cell(raw, "debit"), "Нийт дебит", idx)) != total_debit:
            errors.append(f"Нийт дебит таарахгүй (мөрүүдийн нийлбэр {total_debit:,.2f}).")

    opening = rows[0].opening if rows else Decimal("0.00")
    closing = rows[-1].balance if rows else Decimal("0.00")
    return _finish(data, account, (period_start, period_end), opening, closing, rows, errors)
