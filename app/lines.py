"""Match source table sheet names to template line names.

The parser reads sheet names from the source workbook as-is, but a line's sheet
name is not stable between files: the last line arrives as «НОР1» in some
sources while the template spells it «Hop1». Names are compared through
``fold`` — case, non-breaking spaces and zero-width characters, Cyrillic
lookalikes of Latin letters — and LINE_ALIASES covers genuinely different
names, so a variant resolves to the same line instead of losing the week.
"""
from __future__ import annotations

import re
import unicodedata

#: Renames applied before folding: source sheet name -> template line name.
LINE_ALIASES: dict[str, str] = {"НОР1": "Hop1"}

#: Cyrillic letters that read as their Latin lookalikes.
_CONFUSABLE = {
    "а": "a", "в": "b", "е": "e", "к": "k", "м": "m", "н": "h",
    "о": "o", "р": "p", "с": "c", "т": "t", "у": "y", "х": "x",
    "і": "i", "ј": "j", "ѕ": "s", "ё": "e",
}

_ZERO_WIDTH = re.compile("[\u200b-\u200f\u2028\u2029\ufeff]")
_SPACES = re.compile(r"\s+")


def fold(name: str) -> str:
    """Canonical comparison key for a line name."""
    text = unicodedata.normalize("NFC", str(name or ""))
    text = _ZERO_WIDTH.sub("", text.replace("\u00a0", " "))
    text = _SPACES.sub(" ", text).strip()
    return "".join(_CONFUSABLE.get(ch, ch) for ch in text.lower())


def resolve(source_sheets, template_sheets):
    """Map source sheet names onto template line names.

    Exact names win; a name matching no template is retried through
    ``LINE_ALIASES`` and then through a unique folded match. A sheet that still
    matches nothing keeps its own key, so the caller can report it as a line
    outside the template. Returns ``(resolved, renames)``.
    """
    templates = list(template_sheets)
    known = set(templates)
    folded: dict[str, list[str]] = {}
    for sheet in templates:
        folded.setdefault(fold(sheet), []).append(sheet)
    aliases = {fold(src): dst for src, dst in LINE_ALIASES.items() if dst in known}

    resolved: dict = {}
    pending: dict = {}
    for sheet, orders in source_sheets.items():
        if sheet in known:
            resolved[sheet] = orders
        else:
            pending[sheet] = orders

    renames: dict[str, str] = {}
    for sheet, orders in pending.items():
        key = fold(sheet)
        target = aliases.get(key)
        if target is None:
            candidates = folded.get(key, [])
            target = candidates[0] if len(candidates) == 1 else None
        if target is None or target in resolved:
            resolved[sheet] = orders
        else:
            resolved[target] = orders
            renames[sheet] = target
    return resolved, renames
