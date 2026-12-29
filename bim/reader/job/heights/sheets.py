"""Which of a job's sheets can hold ceiling heights, by the titles they print (design: architecture/design/heights.md, "Which sheets"). No AI."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from bim.reader.job.heights.printed import (
    CEILING_PLAN,
    CEILING_WORD,
    LONGEST,
    SAYS,
    SECTION,
    heights_in,
)
from bim.reader.job.level_sheet import LevelSheet, TextItem

NAME = r"[A-Z]{1,2}(?:\s?[-–]\s?[A-Z]{1,2}['’]?)?"
BEFORE = r"(?:(?:proposed|existing|ga|general|arrangement|overall|cross|long|longitudinal|building|house|plans?|elevations?|and|&)\s+){0,4}"
SECTION_TITLE = re.compile(rf"(?i:{BEFORE}sections?)(?:\s+{NAME}(?:\s*(?:,|&|and)\s*{NAME})*|(?i:\s*-?\s*sheet\s*\d+(?:\s*of\s*\d+)?))")
SECTIONS_ALONE = re.compile(rf"(?!sections?$){BEFORE}sections?", re.IGNORECASE)       # "GA Sections"; the word alone is a cut mark
CEILING_TITLE = re.compile(r"(?!.*\b(?:refer|see|to|for|on|per)\b)(?:.*\bceiling plans?|(?:(?:proposed|ground|first|second|third|floor|basement|loft|attic|gf|ff|sf|1st|2nd|3rd)\s+)*rcp)(?:\s*[-:,(].*)?", re.IGNORECASE)
EXISTING = re.compile(r"\bexisting\b", re.IGNORECASE)
TITLE_WORDS = 6
STOREYS = {-1: r"basement|lower\s+ground", 0: r"(?<!lower )ground|gf", 1: r"first|1st|ff", 2: r"second|2nd|sf", 3: r"third|3rd|tf"}
SAME_LINES = 0.9


@dataclass(frozen=True)
class Left:
    sheet: str
    page: int
    why: str


def sheet_kind(sheet: LevelSheet) -> tuple[str | None, str]:
    """What the sheet is for heights, and why: the title that says so; or None, and why not."""
    short = [t.text.strip() for t in sheet.texts if len(t.text.split()) <= TITLE_WORDS]
    old = ""
    for kind, titles in ((CEILING_PLAN, [w for w in short if CEILING_TITLE.fullmatch(w)]), (SECTION, [w for w in short if SECTION_TITLE.fullmatch(w) or SECTIONS_ALONE.fullmatch(w)])):
        new = [w for w in titles if not EXISTING.search(w)]
        if new:
            return kind, new[0]
        old = old or (titles[0] if titles else "")
    if old:
        return None, f"existing building: {old!r}"
    said = next((t.text for t in sheet.texts if len(t.text.split()) <= LONGEST and CEILING_WORD.search(t.text) and heights_in(t.text)), None)
    if said:
        return SAYS, said
    return None, "no section, ceiling plan or ceiling height printed" if sheet.texts else "code cannot read it: no text on the page"


def storeys_in(words: str) -> set[int]:
    return {n for n, said in STOREYS.items() if re.search(rf"\b(?:{said})\b", words, re.IGNORECASE)}


def storeys_named(sheet: LevelSheet) -> set[int]:
    """The storeys a ceiling plan's title names, the line above and under it read with it. Ground is 0. None named: it may be any."""
    out: set[int] = set()
    for t in sheet.texts:
        if len(t.text.split()) <= TITLE_WORDS and CEILING_TITLE.fullmatch(t.text.strip()):
            out |= storeys_in(" ".join(o.text for o in sheet.texts if o is t or _stacked(o, t)))
    return out


def _stacked(a: TextItem, b: TextItem) -> bool:
    """Two lines of one title: one over the other, of one size, sharing their left edge or their middle."""
    gap = max(a.box[1] - b.box[3], b.box[1] - a.box[3])
    return (gap <= b.height and abs(a.height - b.height) <= 0.2 * b.height and a.turned == b.turned
            and min(abs(a.box[0] - b.box[0]), abs(a.centre[0] - b.centre[0])) <= b.height)


def copy_of(a: LevelSheet, b: LevelSheet) -> bool:
    """One sheet twice: nearly the same lines, one title, and the same heights printed."""
    return _alike(a, b) and _heights(a) == _heights(b) and _titled(a) == _titled(b)


def near_copies(used: Sequence[tuple[str, LevelSheet]]) -> list[tuple[str, str]]:
    """The ids of each two sheets with nearly the same lines and other heights: two issues of one sheet, most likely. Which is the later is not known."""
    return [(i, j) for n, (i, a) in enumerate(used) for j, b in used[n + 1:] if _alike(a, b) and _heights(a) != _heights(b) and _titled(a) == _titled(b)]


def _titled(s: LevelSheet) -> tuple[str | None, str, frozenset[int]]:
    kind, title = sheet_kind(s)
    return kind, "" if kind == SAYS else title, frozenset(storeys_named(s))       # a sheet that says a height has no title of its own


def _alike(a: LevelSheet, b: LevelSheet) -> bool:
    """They share nine of ten of the larger page's lines. Under that both sheets stay."""
    x, y = ({t.text for t in s.texts} for s in (a, b))
    return bool(x and y) and len(x & y) >= SAME_LINES * max(len(x), len(y))


def _heights(s: LevelSheet) -> list[float]:
    return sorted(n for t in s.texts if len(t.text.split()) <= LONGEST for n in heights_in(t.text))


def choose(pages: Sequence[LevelSheet]) -> tuple[list[tuple[LevelSheet, str, str]], list[Left]]:
    """(sheet, kind, title) for each that may hold heights; and those left out, each with why."""
    used: list[tuple[LevelSheet, str, str]] = []
    left = []
    for p in pages:
        kind, why = sheet_kind(p)
        if kind is None:
            left.append(Left(p.drawing, p.page, why))
        elif twin := next((u for u, _, _ in used if copy_of(p, u)), None):
            left.append(Left(p.drawing, p.page, f"a copy of {twin.drawing}, page {twin.page}"))
        else:
            used.append((p, kind, why))
    return used, left
