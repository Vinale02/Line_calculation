"""Split each line's weekly orders into daily rows.

Placement (user-confirmed): each order starts on its source-table Дата
(clamped into the week); it fills that day up to the day's capacity and the
remainder carries to the next non-ТО day.

Daily capacity (user-confirmed): the справочник limit is the max throughput of
a caliber per fixed shift. When a day spans a caliber transition, the capacity
is the volume-weighted average of the involved calibers' limits (fixed shift
split by volume). For a single-caliber day this equals that caliber's limit.

«--- ПЕРЕОСНАСТКА ---» is inserted when the caliber changes between
neighbouring orders; «ТО» rows are added on ТО days.

Orders that cannot be fully placed within the week are collected in
LinePlan.overflow and are NOT written to the output rows — the UI surfaces
them for manual handling.
"""
from datetime import date, timedelta
from typing import Optional

from .models import Order, SplitRow, LinePlan
from .spravochnik import limit_for

INF = float("inf")
EPS = 1e-6


def week_days(week_start: date, week_end: date) -> list[date]:
    """Return weekdays (Mon-Fri) in the week, skipping weekends."""
    out, d = [], week_start
    while d <= week_end:
        if d.weekday() < 5:  # Mon=0, Fri=4
            out.append(d)
        d += timedelta(days=1)
    return out


def _limit(limits: dict, line: str, cal: Optional[str]) -> float:
    lim = limit_for(limits, line, cal)
    return float(lim) if lim is not None else INF


def _blend_capacity(vols: dict[Optional[str], float], limits: dict, line: str) -> float:
    """Volume-weighted average of caliber limits (fixed shift split by volume)."""
    total = sum(vols.values())
    if total <= 0:
        return 0.0
    return sum((v / total) * _limit(limits, line, c) for c, v in vols.items())


def _round_plan(v: float) -> float:
    """Round to 2 decimals to kill float artifacts (23999.999... -> 24000.0)."""
    return round(v, 2)


def split_line(
    orders: list[Order],
    line: str,
    limits: dict,
    to_days: set[date],
    week_start: date,
    week_end: date,
) -> LinePlan:
    days = week_days(week_start, week_end)
    work_days = [d for d in days if d not in to_days]
    if not work_days:
        return LinePlan(line=line, sheet=line, rows=[])

    rows: list[SplitRow] = []
    overflow: list[Order] = []
    day_vol: dict[date, dict[Optional[str], float]] = {d: {} for d in days}

    prev_cal: Optional[str] = None
    for order in orders:
        cal = order.caliber
        rem = float(order.plan)
        start = order.plan_date or week_start
        if start < week_start:
            start = week_start
        if start > week_end:
            start = week_end
        idx = 0
        while idx < len(work_days) and work_days[idx] < start:
            idx += 1
        if idx >= len(work_days):
            overflow.append(order)
            continue

        # Buffer rows and day_vol deltas; commit only if the order is fully placed.
        buf_rows: list[SplitRow] = []
        buf_vol: dict[date, dict[Optional[str], float]] = {}
        placed_any = False
        di = idx
        while rem > EPS and di < len(work_days):
            d = work_days[di]
            eff = dict(day_vol[d])
            for c, v in buf_vol.get(d, {}).items():
                eff[c] = eff.get(c, 0.0) + v
            if not eff:
                cap = _limit(limits, line, cal)
            else:
                cap = _blend_capacity(eff, limits, line)
            if cap == 0:
                di += 1
                continue
            headroom = cap - sum(eff.values())
            if headroom <= EPS:
                di += 1
                continue
            take = min(rem, headroom)
            rem -= take
            sub = buf_vol.setdefault(d, {})
            sub[cal] = sub.get(cal, 0.0) + take
            if not placed_any:
                if prev_cal is not None and cal != prev_cal:
                    buf_rows.append(SplitRow(day=d, kind="reosnastka"))
                placed_any = True
                kind = "order"
            else:
                kind = "continuation"
            buf_rows.append(SplitRow(
                day=d,
                kind=kind,
                plan=_round_plan(take),
                order_total=order.registry_total if kind == "order" else None,
                order=order if kind == "order" else None,
                note=order.note if kind == "order" else "",
            ))
            di += 1

        if rem > EPS:
            overflow.append(order)
        else:
            rows.extend(buf_rows)
            for d, vols in buf_vol.items():
                for c, v in vols.items():
                    day_vol[d][c] = day_vol[d].get(c, 0.0) + v
            prev_cal = cal

    for d in sorted(to_days):
        if week_start <= d <= week_end:
            rows.append(SplitRow(day=d, kind="to"))

    return LinePlan(line=line, sheet=line, rows=rows, overflow=overflow)
