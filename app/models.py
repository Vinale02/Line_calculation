"""Data model for the Конечная таблица generator."""
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Order:
    """One order parsed from the source table sheet."""
    sku: str
    extrusion: str
    execution: str
    consumer: str
    maket: str
    plan: float
    plan_date: Optional[date]
    note: str = ""
    caliber: Optional[str] = None
    registry_total: Optional[float] = None
    nomenklatura: str = ""
    tip_obrabotki: str = ""
    kontragent: str = ""
    potrobitel: str = ""
    category_a: bool = False


@dataclass
class SplitRow:
    """One output row in a line's daily plan."""
    day: date
    kind: str = "order"  # order | continuation | reosnastka | to
    plan: float = 0.0
    order_total: Optional[float] = None
    order: Optional[Order] = None
    note: str = ""


@dataclass
class LinePlan:
    line: str
    sheet: str
    rows: list[SplitRow] = field(default_factory=list)
    overflow: list[Order] = field(default_factory=list)
