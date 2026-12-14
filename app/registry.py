"""Read-only access to the orders registry (Реестр заказов).

Path comes from config (config.json / env REGISTRY_PATH). Only the sheet
«Реестр заказов»
is read; the key is column A (Серия SKU).
"""
import logging
from typing import Optional

import openpyxl

from . import config

logger = logging.getLogger(__name__)

REGISTRY_SHEET = "Реестр заказов"

# column indexes (1-based) in the registry
COL_SKU = 1
COL_CALIBER = 6
COL_TOTAL = 25      # Количество м.п. по заказу
COL_NOMENKLATURA = 26


class Registry:
    def __init__(self, path: Optional[str] = None):
        self.path = path or config.REGISTRY_PATH
        self._by_sku: dict[str, dict] = {}
        self._loaded = False

    def load(self) -> None:
        try:
            wb = openpyxl.load_workbook(self.path, data_only=True, read_only=True)
            try:
                ws = wb[REGISTRY_SHEET]
                by_sku: dict[str, dict] = {}
                first = True
                for row in ws.iter_rows(min_col=1, max_col=COL_NOMENKLATURA, values_only=True):
                    if first:
                        first = False
                        continue  # header row
                    sku = row[COL_SKU - 1]
                    if sku is None:
                        continue
                    key = str(sku).strip()
                    if not key:
                        continue
                    by_sku[key] = {
                        "caliber": row[COL_CALIBER - 1],
                        "total": row[COL_TOTAL - 1],
                        "nomenklatura": row[COL_NOMENKLATURA - 1],
                    }
            finally:
                wb.close()
        except Exception as exc:  # реестр отсутствует/не читается — генерируем без него
            logger.warning(
                "Реестр заказов не загружен (%s: %s) — генерируем без реестра, "
                "«Всего по заказу» возьмётся из плана исходной таблицы",
                type(exc).__name__, exc,
            )
            by_sku = {}
        self._by_sku = by_sku
        self._loaded = True

    def ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def lookup(self, sku: str) -> Optional[dict]:
        self.ensure_loaded()
        return self._by_sku.get(str(sku).strip())

    def total_for(self, sku: str) -> Optional[float]:
        rec = self.lookup(sku)
        if not rec:
            return None
        v = rec.get("total")
        if v is None:
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    def count(self) -> int:
        self.ensure_loaded()
        return len(self._by_sku)
