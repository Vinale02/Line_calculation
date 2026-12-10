"""Parse the source table («Исходная таблица») into Order objects per sheet/line."""
import re
from datetime import date, datetime
from typing import Optional

from .models import Order

CALIBER_INT_RE = re.compile(r"(?<![\d.])\d+(?![\d.])")


def parse_caliber(extrusion: str) -> Optional[str]:
    """Extract the caliber token from the Экструзия string."""
    if not extrusion:
        return None
    s = str(extrusion)
    if "ring" in s.lower():
        return "Ring"
    for tok in CALIBER_INT_RE.findall(s):
        n = int(tok)
        if 10 <= n <= 99:
            return tok
    return None


def _to_float(v) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "").replace("\u00a0", "")
    if not s:
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def _to_date(v) -> Optional[date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_sheet(ws) -> list[Order]:
    """Parse one source sheet into orders. Header row 1; data from row 2.

    Columns: A=SKU, B=Экструзия, C=Исполнение, D=Потребитель, E=Макет,
    F=План, G=Дата, H=свободная пометка. Rows without a SKU are skipped
    (this drops the trailing total row).
    """
    orders: list[Order] = []
    for r in range(2, ws.max_row + 1):
        sku = ws.cell(r, 1).value
        if sku is None or str(sku).strip() == "":
            continue
        extrusion = ws.cell(r, 2).value
        execution = ws.cell(r, 3).value
        consumer = ws.cell(r, 4).value
        maket = ws.cell(r, 5).value
        plan = _to_float(ws.cell(r, 6).value)
        plan_date = _to_date(ws.cell(r, 7).value)
        note = ws.cell(r, 8).value
        orders.append(Order(
            sku=str(sku).strip(),
            extrusion=str(extrusion).strip() if extrusion else "",
            execution=str(execution).strip() if execution else "",
            consumer=str(consumer).strip() if consumer else "",
            maket=str(maket).strip() if maket is not None else "",
            plan=plan or 0.0,
            plan_date=plan_date,
            note=str(note).strip() if note else "",
            caliber=parse_caliber(extrusion),
        ))
    return orders


def parse_workbook(wb) -> dict[str, list[Order]]:
    """Return {sheet_name: [Order, ...]} for every sheet in the source workbook."""
    return {name: parse_sheet(wb[name]) for name in wb.sheetnames}
