"""Тестэд зориулж банкны хуулгын загвартай .xlsx файл үүсгэнэ (бодит хуулга ашиглахгүй).

Анхдагч нь Худалдаа хөгжлийн банкны загвар; fmt="khan" бол Хаан банкны загвар.
"""

import io
from decimal import Decimal

import openpyxl

ACCOUNT = "4005937721"


def make_statement(rows, opening="100000.00", account=ACCOUNT, period="2026.12.05-2026.12.01",
                   closing=None, totals=None, fmt="tdb"):
    """rows: [(datetime_str, credit, debit, counterparty, description), ...]

    closing: өгвөл эцсийн үлдэгдлийг (ХХБ: толгойд, Хаан: сүүлийн мөрөнд) энэ утгаар сольж гинжийг эвднэ.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    tc = totals[0] if totals else sum(r[1] for r in rows)
    td = totals[1] if totals else sum(r[2] for r in rows)
    balance = Decimal(opening)

    if fmt == "khan":
        a, b = sorted(period.split("-"))
        ws.append((
            "Хэвлэсэн огноо:", "12/05/2026", "Депозит дансны дэлгэрэнгүй хуулга", "Хэрэглэгч:", "ТЕСТ",
            "Интервал:", a.replace(".", "/"), "-", b.replace(".", "/"), "Валют:", "MNT", f"IBAN: MN460005{account}",
        ))
        ws.append(("Гүйлгээний огноо", "Салбар", "Эхний үлдэгдэл", "Кредит гүйлгээ", "Дебит гүйлгээ",
                   "Эцсийн үлдэгдэл", "Гүйлгээний утга", "Харьцсан данс"))
        for i, (dt, credit, debit, cp, desc) in enumerate(rows):
            start = balance
            balance = start + Decimal(str(credit)) - Decimal(str(debit))
            end = balance
            if closing is not None and i == len(rows) - 1:
                end = Decimal(str(closing).replace(",", ""))
            ws.append((dt, "5000", float(start), float(credit), -float(debit), float(end), desc, cp))
        ws.append(())
        ws.append(("Нийт дүн:", None, None, f"{tc:.2f}", f"{td:.2f}", None, None, None))
    else:
        body = []
        for dt, credit, debit, cp, desc in rows:
            balance += Decimal(str(credit)) - Decimal(str(debit))
            body.append((dt, "DIGITAL USER", credit, debit, 1, cp, float(balance), desc, None))
        closing_text = closing if closing is not None else f"{balance:,.2f}"
        ws.append((
            "Хэвлэсэн огноо: 2026/12/05", "Депозит дансны хуулга", "Харилцагч: ТЕСТ",
            f"Дансны дугаар: {account} MNT", f"Эхний үлдэгдэл: {Decimal(opening):,.2f}", "Битүүмж: 0",
            f"Хамрах хугацаа: {period}", f"Эцсийн үлдэгдэл: {closing_text}", "Боломжит үлдэгдэл: 0",
        ))
        for r in body:
            ws.append(r)
        ws.append(("Нийт:", None, tc, td, None, None, None, None, None))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
