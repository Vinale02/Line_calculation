"""Template writer for Конечная таблица.

Writes LinePlan data into the template workbook, preserving VBA, external
links, and formatting. Detects column scheme (K4 vs K1) from header row 5.
"""
from copy import copy
from datetime import date
from typing import Optional

from .models import LinePlan, Order, SplitRow


def _fmt_date(d: date) -> str:
    return d.strftime("%d.%m.%y")


def _line_display(line: str) -> str:
    """Fix Кранц bug: A3 should say the actual line name."""
    if line == "Кранц":
        return "Кранц"
    return line


def detect_scheme(ws) -> str:
    """Detect column scheme from header row 5. Returns 'K4' or 'K1'."""
    headers = [str(ws.cell(row=5, column=c).value or "").lower() for c in range(1, 15)]
    if "тип обработки" in " ".join(headers):
        return "K4"
    return "K1"


def find_itogo_row(ws) -> int:
    """Find the ИТОГО row by scanning column A for 'ИТОГО'."""
    for row in range(6, ws.max_row + 1):
        val = ws.cell(row=row, column=1).value
        if val and "итого" in str(val).lower():
            return row
    raise ValueError(f"ИТОГО row not found in sheet {ws.title}")


def _vlookup_formula(scheme: str, col: str, row: int) -> str:
    """Generate VLOOKUP formula for the given scheme and column."""
    if scheme == "K4":
        lookup = {"C": ("Z", 26), "D": ("K", 11), "E": ("I", 9), "F": ("L", 12), "G": ("M", 13)}
    else:  # K1
        lookup = {"C": ("Z", 26), "D": ("I", 9), "E": ("L", 12), "F": ("M", 13)}

    if col not in lookup:
        return ""
    end_col, index = lookup[col]
    return f"=VLOOKUP(B{row},'[1]Реестр заказов'!$A:${end_col},{index},FALSE)"


def _clear_and_unmerge(ws, itogo_row: int, scheme: str):
    """Clear values and unmerge cells in the data area (rows 6 to itogo_row-1)."""
    max_col = 10 if scheme == "K4" else 9

    # Unmerge all merges in the data area
    merges_to_remove = []
    for merge in ws.merged_cells.ranges:
        if merge.min_row >= 6 and merge.min_row < itogo_row:
            merges_to_remove.append(str(merge))
    for merge_str in merges_to_remove:
        ws.unmerge_cells(merge_str)

    # Clear values
    for row in range(6, itogo_row):
        for col in range(1, max_col + 1):
            ws.cell(row=row, column=col).value = None


def _adjust_rows(ws, itogo_row: int, new_count: int) -> int:
    """Adjust the number of data rows to match new_count. Returns new ИТОГО row.
    openpyxl does not shift merged ranges or row dimensions on insert/delete, so
    both are snapshotted below the ИТОГО row, removed, and re-added with the
    offset (row heights, hidden flags, and outline level stay aligned)."""
    old_count = itogo_row - 6
    if new_count == old_count:
        return itogo_row
    delta = new_count - old_count

    to_shift = []
    for m in list(ws.merged_cells.ranges):
        if m.min_row >= itogo_row:
            to_shift.append((m.min_row, m.min_col, m.max_row, m.max_col))
    for (r1, c1, r2, c2) in to_shift:
        ws.unmerge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)

    dims = ws.row_dimensions
    rd_shift = []
    for r in [r for r in dims if r >= itogo_row]:
        rd = dims[r]
        rd_shift.append((r, rd.ht, rd.hidden, rd.outlineLevel, rd.collapsed,
                         rd.thickBot, rd.thickTop,
                         copy(rd._style) if rd._style is not None else None))
        del dims[r]
    if delta < 0:
        for r in [r for r in dims if itogo_row + delta <= r < itogo_row]:
            del dims[r]

    if delta > 0:
        ws.insert_rows(itogo_row, delta)
    else:
        ws.delete_rows(itogo_row + delta, -delta)

    for (r1, c1, r2, c2) in to_shift:
        ws.merge_cells(start_row=r1 + delta, start_column=c1,
                       end_row=r2 + delta, end_column=c2)
    for (r, ht, hidden, outline, collapsed, thick_bot, thick_top, style) in rd_shift:
        rd = dims[r + delta]
        rd.ht = ht
        rd.hidden = hidden
        rd.outlineLevel = outline
        rd.collapsed = collapsed
        rd.thickBot = thick_bot
        rd.thickTop = thick_top
        if style is not None:
            rd._style = style
    return itogo_row + delta


def _capture_style(ws, row: int, scheme: str) -> dict[int, object]:
    """Capture cell styles from a template row (row 6) for reuse."""
    styles = {}
    max_col = 10 if scheme == "K4" else 9
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row, column=col)
        if cell._style is not None:
            styles[col] = copy(cell._style)
    return styles


def _group_rows(rows: list[SplitRow]) -> list[list[SplitRow]]:
    """Group rows: an order row starts a new group, continuation rows extend it.
    reosnastka and to are standalone single-row groups. Groups are sorted by
    their first row's day (stable), so multi-day orders stay contiguous."""
    groups: list[list[SplitRow]] = []
    current_group: list[SplitRow] = []
    for row in rows:
        if row.kind == "order":
            if current_group:
                groups.append(current_group)
            current_group = [row]
        elif row.kind == "continuation":
            current_group.append(row)
        else:  # reosnastka, to
            if current_group:
                groups.append(current_group)
                current_group = []
            groups.append([row])
    if current_group:
        groups.append(current_group)
    groups.sort(key=lambda g: g[0].day)
    return groups


def _write_group(
    ws,
    group: list[SplitRow],
    start_excel_row: int,
    scheme: str,
    category_a_names: set[str],
    styles: dict[int, object],
):
    """Write one group (order with continuations, or reosnastka/to) to the sheet."""
    max_col = 10 if scheme == "K4" else 9
    plan_col = 9 if scheme == "K4" else 8   # I for K4, H for K1
    total_col = 10 if scheme == "K4" else 9 # J for K4, I for K1
    note_col = 8 if scheme == "K4" else 7   # H for K4, G for K1

    first_row = group[0]
    excel_row = start_excel_row

    # Apply styles to all cells in the group
    for i in range(len(group)):
        r = excel_row + i
        for col in range(1, max_col + 1):
            if col in styles:
                ws.cell(row=r, column=col)._style = copy(styles[col])

    if first_row.kind == "reosnastka":
        ws.cell(row=excel_row, column=1).value = first_row.day
        ws.cell(row=excel_row, column=2).value = "--- ПЕРЕОСНАСТКА ---"
        if max_col > 2:
            ws.merge_cells(start_row=excel_row, start_column=2, end_row=excel_row, end_column=max_col)

    elif first_row.kind == "to":
        ws.cell(row=excel_row, column=1).value = first_row.day
        ws.cell(row=excel_row, column=2).value = "ТО"
        if max_col > 2:
            ws.merge_cells(start_row=excel_row, start_column=2, end_row=excel_row, end_column=max_col)

    elif first_row.kind == "order":
        order = first_row.order

        # First row: date, SKU, VLOOKUP formulas, note, total
        ws.cell(row=excel_row, column=1).value = first_row.day

        if order:
            ws.cell(row=excel_row, column=2).value = order.sku

            # VLOOKUP formulas for the appropriate columns
            vlookup_cols = ["C", "D", "E", "F", "G"] if scheme == "K4" else ["C", "D", "E", "F"]
            for col_letter in vlookup_cols:
                col_idx = ord(col_letter) - ord("A") + 1
                formula = _vlookup_formula(scheme, col_letter, excel_row)
                if formula:
                    ws.cell(row=excel_row, column=col_idx).value = formula

            # Примечание (category A + note)
            note_parts = []
            if order.category_a or (order.consumer and order.consumer.lower() in category_a_names):
                note_parts.append("А")
            if first_row.note:
                note_parts.append(first_row.note)
            if note_parts:
                ws.cell(row=excel_row, column=note_col).value = ", ".join(note_parts)

            # Всего по заказу (registry column Y value)
            if order.registry_total is not None:
                ws.cell(row=excel_row, column=total_col).value = order.registry_total

        # План for first row
        ws.cell(row=excel_row, column=plan_col).value = first_row.plan

        # Continuation rows: date + plan only (other cols merged with first)
        for i, cont_row in enumerate(group[1:], start=1):
            cont_excel_row = excel_row + i
            ws.cell(row=cont_excel_row, column=1).value = cont_row.day
            ws.cell(row=cont_excel_row, column=plan_col).value = cont_row.plan

        # Merge columns (except A and plan) across the group
        if len(group) > 1:
            end_excel_row = excel_row + len(group) - 1
            for col in range(2, max_col + 1):
                if col != plan_col:
                    ws.merge_cells(start_row=excel_row, start_column=col,
                                   end_row=end_excel_row, end_column=col)


def _write_itogo(ws, itogo_row: int, scheme: str):
    """Write the ИТОГО row: merge plan..total columns, write SUM formula."""
    plan_col = 9 if scheme == "K4" else 8   # I for K4, H for K1
    total_col = 10 if scheme == "K4" else 9 # J for K4, I for K1

    # Remove any existing merge on this row within plan..total (idempotent)
    for m in list(ws.merged_cells.ranges):
        if (m.min_row == itogo_row and m.max_row == itogo_row
                and m.min_col >= plan_col and m.max_col <= total_col):
            ws.unmerge_cells(str(m))

    ws.merge_cells(start_row=itogo_row, start_column=plan_col,
                   end_row=itogo_row, end_column=total_col)

    # SUM formula; if no data rows, write 0 instead of an invalid range
    plan_letter = chr(64 + plan_col)
    if itogo_row > 6:
        formula = f"=SUM({plan_letter}6:{plan_letter}{itogo_row - 1})"
    else:
        formula = 0
    ws.cell(row=itogo_row, column=plan_col).value = formula


def _update_header(ws, week_start: date, week_end: date, line: str):
    """Update A2 (period) and A3 (line name)."""
    ws.cell(row=2, column=1).value = (
        f"План производства участка гофрации с {_fmt_date(week_start)} по {_fmt_date(week_end)}"
    )
    ws.cell(row=3, column=1).value = f"Производственная линия: {_line_display(line)}"


def _expand_signatures(ws, itogo_row: int):
    """Unhide the signature block below ИТОГО so every signatory row shows."""
    for r in range(itogo_row + 1, ws.max_row + 1):
        ws.row_dimensions[r].hidden = False


def write_line(ws, plan: LinePlan, week_start: date, week_end: date, category_a_names: set[str]):
    """Write a LinePlan into the template worksheet.

    Steps: detect scheme -> capture styles -> clear data area -> adjust rows
    -> write grouped rows -> write ИТОГО -> update header.
    """
    scheme = detect_scheme(ws)
    itogo_row = find_itogo_row(ws)

    # Capture styles from template row 6 (before clearing values)
    styles = _capture_style(ws, 6, scheme)

    # Clear data area (values + unmerge)
    _clear_and_unmerge(ws, itogo_row, scheme)

    # Adjust row count to match new data
    new_itogo = _adjust_rows(ws, itogo_row, len(plan.rows))

    # Group and write rows
    groups = _group_rows(plan.rows)
    excel_row = 6
    for group in groups:
        _write_group(ws, group, excel_row, scheme, category_a_names, styles)
        excel_row += len(group)

    # Write ИТОГО
    _write_itogo(ws, new_itogo, scheme)

    # Update header
    _update_header(ws, week_start, week_end, plan.line)
    _expand_signatures(ws, new_itogo)


def clear_line(ws, week_start: date, week_end: date, line: str):
    """Clear the data area for a line with no orders (empty week).

    Keeps stamp, header, and signature blocks; empties rows 6..ИТОГО-1 and
    sets the ИТОГО plan cell to 0.
    """
    scheme = detect_scheme(ws)
    itogo_row = find_itogo_row(ws)
    _clear_and_unmerge(ws, itogo_row, scheme)
    plan_col = 9 if scheme == "K4" else 8
    ws.cell(row=itogo_row, column=plan_col).value = 0
    _update_header(ws, week_start, week_end, line)
    _expand_signatures(ws, itogo_row)
