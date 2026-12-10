"""Editable reference data: daily limits per (line, caliber) and category-A clients.

Stored as JSON inside the app (data/spravochnik.json). Defaults below were
extracted from the template's справочник sheet. Limits are keyed by caliber
range strings ("17", "19-20", "31-34", "35-85", "Ring").
"""
import json
import os
from typing import Optional

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
STORE_PATH = os.path.join(DATA_DIR, "spravochnik.json")

DEFAULT_LIMITS = {
    "K4S1": {"21-22": 117000, "23-24": 117000, "31-34": 106000},
    "K4S2": {"17": 90000, "18": 106000, "19-20": 117000, "21-22": 117000, "23-24": 117000},
    "K4S3": {"17": 90000, "18": 106000, "19-20": 117000, "21-22": 117000, "23-24": 117000},
    "K1S1": {"35-85": 86000},
    "K1S2": {"35-85": 86000, "Ring": 34000},
    "Кранц": {"Ring": 34000},
    "Hop1": {},
}

DEFAULT_CATEGORY_A = [
    "Брестский мясокомбинат ОАО",
    "Гродненский мясокомбинат ОАО",
    "Пинский мясокомбинат ОАО",
    "Волковысский мясокомбинат ОАО",
    "АБИ ПРОДАКТ АО",
    "Атяшевский МПК ООО",
    "ОМСКИЙ БЕКОН АО",
    "Царицыно ОАО",
    "TAN Trading Company",
    "Yoi-Boeki LLC",
    "Sinora Food Industries PLC",
    "Nicolaisen Casing & Packaging GmbH",
    "Kompo North America Inc.",
    "Мультипро",
    "СИБИРСКАЯ ПРОДОВОЛЬСТВЕННАЯ КОМПАНИЯ ООО",
    "Черкашин",
    "Мираторг",
]

DEFAULTS = {"limits": DEFAULT_LIMITS, "category_a": DEFAULT_CATEGORY_A}


def load() -> dict:
    if os.path.exists(STORE_PATH):
        with open(STORE_PATH, encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("limits", DEFAULT_LIMITS)
        data.setdefault("category_a", DEFAULT_CATEGORY_A)
        return data
    return json.loads(json.dumps(DEFAULTS))


def save(data: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(STORE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def limit_for(limits: dict, line: str, caliber: Optional[str]) -> Optional[float]:
    """Resolve the daily limit for a line and a caliber number/range."""
    line_limits = limits.get(line)
    if not line_limits or caliber is None:
        return None
    if caliber in line_limits:
        return float(line_limits[caliber])
    if "-" in str(caliber):
        lo, hi = str(caliber).split("-")
        return float(line_limits.get(str(caliber), 0)) or None
    try:
        n = int(float(caliber))
    except (TypeError, ValueError):
        return None
    for key, val in line_limits.items():
        if key == "Ring":
            continue
        if "-" in key:
            lo, hi = key.split("-")
            if int(lo) <= n <= int(hi):
                return float(val)
        elif int(key) == n:
            return float(val)
    return None


def is_category_a(category_a: list[str], consumer: str) -> bool:
    if not consumer:
        return False
    c = consumer.strip().lower()
    for name in category_a:
        if name.strip().lower() == c:
            return True
    return False
