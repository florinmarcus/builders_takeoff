"""What a printed level and a printed dimension look like as text. The number is the text's own, turned into metres:
a decimal is metres, a whole number (or one to half a millimetre, 2412.5) is millimetres."""
from __future__ import annotations

import re
from decimal import Decimal

SIGN = r"[+\-\u2212\u00b1]"
WORDS = r"(?:F\.?F\.?L|S\.?S\.?L|F\.?G\.?L|T\.?O\.?S|A\.?O\.?D|R\.?L|LEVEL|LVL|DATUM|EAVES|RIDGE|PARAPET)\.?"
FREE = r"(?<![\w.,:/])"
END = r"(?![\w.,:/%\u00b0]*[\w:/%\u00b0])(?!\s*(?:x|\u00d7|W/|kN|mm|min|max|%|\u00b0))"
DECIMAL = r"\d{1,3}\.\d{2,3}"

SIGNED = re.compile(rf"{FREE}({SIGN}\s?{DECIMAL})\s?m?{END}", re.IGNORECASE)
NAMED = re.compile(rf"\b{WORDS}\s*[:=]?\s*({SIGN}?\s?{DECIMAL})\s?m?{END}", re.IGNORECASE)
NAMED_AFTER = re.compile(rf"{FREE}({SIGN}?\s?{DECIMAL})\s?m?\s+{WORDS}", re.IGNORECASE)
NAMED_MM = re.compile(rf"\b{WORDS}\s*[:=]?\s*({SIGN}?\s?\d{{3,6}}|{SIGN}\s?0){END}", re.IGNORECASE)
STOREY = re.compile(rf"\bLEVEL\s*[\-\u2212]?\d{{1,2}}\s*[:=]\s*({SIGN}?\s?{DECIMAL})\s?m?{END}", re.IGNORECASE)
NAME = re.compile(rf"\b(?:{WORDS}|HEIGHT)(?!\w)", re.IGNORECASE)
WHOLE = re.compile(rf"^{SIGN}?\s?\d{{1,6}}$")
BARE = re.compile(rf"^({DECIMAL})\s?m?$", re.IGNORECASE)
LIMIT = r"(?:min|max)\.?"
SIZE = re.compile(rf"^(?:{LIMIT}\s?)?(?:(\d{{1,3}}(?:,\d{{3}})+|\d{{2,5}}|\d{{3,5}}\.\d)\s?(?:mm)?|(\d{{1,2}}\.\d{{2,3}})\s?m?)"
                  rf"(?:\s?{LIMIT}(?:/{LIMIT})?)?$", re.IGNORECASE)
SHORT = re.compile(r"^(\d{1,2}\.\d)\s?m$", re.IGNORECASE)                # "10.5m": a length to 0.1 m


def _metres(digits: str) -> float:
    clean = digits.replace("\u2212", "-").replace("\u00b1", "").replace("+", "").replace(",", "").replace(" ", "")
    n = Decimal(clean)
    return float(n if "." in clean and len(clean.split(".")[1]) > 1 else n / 1000)


def levels_in(text: str) -> tuple[list[float], bool]:
    """The levels a text item prints, in metres, and whether the text itself says so (a sign or a level word). A bare
    number says nothing: only its line can make it a level."""
    found: dict[int, float] = {}
    for rule in (SIGNED, NAMED, NAMED_AFTER, NAMED_MM, STOREY):
        for m in rule.finditer(text):
            found.setdefault(m.end(1), _metres(m.group(1)))
    if found:
        return [found[k] for k in sorted(found)], True
    m = BARE.match(text)
    return ([_metres(m.group(1))], False) if m else ([], False)


def names_a_level(text: str) -> bool:
    """The text names a level and prints no number of its own: "First Floor FFL", "Door Head Height"."""
    return bool(NAME.search(text)) and not levels_in(text)[0]


def whole_level_in(text: str) -> float | None:
    """A whole number alone in its text, in metres. Only a name on the line above it can make it a level."""
    return _metres(text) if WHOLE.match(text) else None


def size_in(text: str) -> float | None:
    """The one dimension a text item prints, in metres, or None."""
    m = SIZE.match(text)
    return _metres(m.group(1) or m.group(2)) if m else None


def length_in(text: str) -> float | None:
    """A dimension as the scale check reads it: `size_in`, and "10.5m" too. The level finders do not: a height to 0.1 m is no height to build to."""
    m = SHORT.match(text)
    return float(m.group(1)) if m else size_in(text)


def rounding(text: str) -> float:
    """How far the true length may be from the printed one, in metres."""
    return 0.05 if SHORT.match(text) else 0.005 if re.search(r"\.\d\d\s?m?$", text, re.IGNORECASE) else 0.0005
