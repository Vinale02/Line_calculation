"""Orchestration: parse source -> registry -> split -> write/clear template.

Used by the web app. Returns a preview structure and the generated .xlsm bytes.
"""
import io
import os
from datetime import date
from typing import Optional

import openpyxl

from .parser import parse_workbook
from .registry import Registry
from .spravochnik import load as load_spravochnik
from .split import split_line
from .template_writer import write_line, clear_line

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.environ.get("KONECHNAYA_TEMPLATE", os.path.join(BASE_DIR, "Конечная таблица.xlsm"))
REGISTRY_PATH = os.environ.get("KONECHNAYA_REGISTRY", os.path.join(BASE_DIR, "data", "test_registry.xlsx"))
SPRavochnik_STORE = os.path.join(BASE_DIR, "data", "spravochnik.json")


def _parse_date_set(values) -> set:
    return {date.fromisoformat(str(v)) for v in values if v}


def _preview_row(r) -> dict:
    return {
        "day": r.day.isoformat(),
        "kind": r.kind,
        "sku": r.order.sku if r.order else "",
        "plan": r.plan,
        "total": r.order_total,
        "note": r.note,
    }


def generate(
    source_bytes: bytes,
    week_start: date,
    week_end: date,
    to_days_by_line: Optional[dict] = None,
    registry_path: str = REGISTRY_PATH,
    template_path: str = TEMPLATE_PATH,
):
    """Build the weekly plan. Returns (preview, xlsm_bytes).

    preview is a list of {"line", "rows", "overflow"} dicts, one per template
    data sheet. Lines present in the source are split and written; lines with
    no orders are cleared (empty week).
    """
    to_days_by_line = to_days_by_line or {}

    src_wb = openpyxl.load_workbook(io.BytesIO(source_bytes), data_only=True)
    orders_by_line = parse_workbook(src_wb)

    reg = Registry(registry_path)
    reg.load()
    for orders in orders_by_line.values():
        for o in orders:
            total = reg.total_for(o.sku)
            o.registry_total = total if total is not None else o.plan

    spr = load_spravochnik()
    limits = spr["limits"]
    # _write_group matches order.consumer.lower() against these names.
    category_a_names = {name.strip().lower() for name in spr["category_a"]}

    tpl = openpyxl.load_workbook(template_path, keep_vba=True)

    preview = []
    skipped_source_lines = []
    data_sheets = [name for name in tpl.sheetnames if name != "справочник"]
    for line in data_sheets:
        ws = tpl[line]
        to_days = _parse_date_set(to_days_by_line.get(line, []))
        orders = orders_by_line.get(line) or []
        if orders:
            plan = split_line(orders, line, limits, to_days, week_start, week_end)
            write_line(ws, plan, week_start, week_end, category_a_names)
            preview.append({
                "line": line,
                "rows": [_preview_row(r) for r in plan.rows],
                "overflow": [
                    {"sku": o.sku,
                     "plan_date": o.plan_date.isoformat() if o.plan_date else None,
                     "plan": o.plan}
                    for o in plan.overflow
                ],
            })
        else:
            clear_line(ws, week_start, week_end, line)
            preview.append({"line": line, "rows": [], "overflow": []})

    for line in orders_by_line:
        if line not in data_sheets:
            skipped_source_lines.append(line)

    out = io.BytesIO()
    tpl.save(out)
    return preview, out.getvalue(), skipped_source_lines
