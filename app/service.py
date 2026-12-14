"""Orchestration: parse source -> registry -> split -> write/clear template.

Used by the web app. Returns a preview structure and the generated .xlsm bytes.
"""
import io
import os
import re
import zipfile
from datetime import date
from typing import Optional

import openpyxl

from .lines import resolve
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
    """Build the weekly plan.

    Returns (preview, xlsm_bytes, skipped_source_lines, line_renames).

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
    orders_by_line, line_renames = resolve(orders_by_line, data_sheets)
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
    return preview, _repair_external_links(out.getvalue()), skipped_source_lines, line_renames


_EXT_LINK_PART = "xl/externalLinks/externalLink1.xml"
_EXT_LINK_RELS = "xl/externalLinks/_rels/externalLink1.xml.rels"


def _repair_external_links(data: bytes) -> bytes:
    """Re-anchor the workbook external link after an openpyxl re-save.

    The template reaches the orders registry (``[1]Реестр заказов``) through an
    external workbook part. openpyxl keeps ``<externalBook r:id="rId1">`` inside
    externalLink1.xml but collapses the relationship file to a single
    ``externalLinkPath`` entry under a different id (rId2), leaving rId1 dangling.
    Excel then reports externalLink1.xml as unreadable and repairs the file.
    We rewrite the rels so its path relationship carries exactly the id that
    externalBook references, optionally pointing it at a UNC target."""
    target = os.environ.get("KONECHNAYA_LINK_TARGET")
    try:
        zin = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return data
    names = set(zin.namelist())
    if _EXT_LINK_PART not in names or _EXT_LINK_RELS not in names:
        return data
    link = zin.read(_EXT_LINK_PART).decode("utf-8", "replace")
    m = re.search(r'<externalBook\b[^>]*\br:id="([^"]+)"', link)
    if not m:
        return data
    want = m.group(1)
    rels = zin.read(_EXT_LINK_RELS).decode("utf-8", "replace")
    rel_tags = re.findall(r"<Relationship\b[^>]*/>", rels)
    path_tags = [t for t in rel_tags if "/externalLinkPath" in t]
    if not path_tags or any(f'Id="{want}"' in t for t in path_tags):
        return data
    first = path_tags[0]
    new = re.sub(r'\bId="[^"]*"', f'Id="{want}"', first, count=1)
    if target:
        if not target.startswith("file:"):
            target = "file:///" + target.replace(" ", "%20")
        new = re.sub(r'\bTarget="[^"]*"', f'Target="{target}"', new, count=1)
    new_rels = rels.replace(first, new, 1)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            payload = new_rels.encode("utf-8") if item.filename == _EXT_LINK_RELS else zin.read(item.filename)
            zout.writestr(item, payload)
    return out.getvalue()
