"""Heights on one elevation or section: the candidates the level finders give, and the differences between them.
Plain code, no AI: a printed number is the text item's own (design: architecture/design/bim-reader-job.md,
"5. Heights" and "Level finders as built").
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Protocol

from bim.bimmodel import Basis, Source, Value
from bim.reader.job.level_sheet import LevelSheet
from bim.reader.tolerances import TOL

KINDS = ("L", "V", "H")       # a level mark, a vertical dimension, a long level line


@dataclass(frozen=True)
class LevelCandidate:
    """One thing on the drawing a height can come from. `y` is its line; a dimension runs from `y` down to `y_low`."""
    kind: str
    y: float                  # paper mm
    x: float                  # paper mm: where its text (or its line) is, for the order of the ids
    value: Value | None       # the printed number in metres; None: a line with nothing printed
    source: Source
    printed: str = ""         # the text item, as printed
    text: int | None = None   # the text item's id on the page
    y_low: float | None = None
    id: str = ""


@dataclass(frozen=True)
class Difference:
    """The height from one level mark up to another on the same drawing, worked out from their two printed numbers."""
    upper: str
    lower: str
    value: Value
    agrees: bool | None       # with the paper distance at the drawing's scale; None: no scale


class LevelFinder(Protocol):
    id: str

    def find(self, sheet: LevelSheet) -> list[LevelCandidate]: ...


def find_levels(sheet: LevelSheet) -> list[LevelCandidate]:
    """Every finder runs; ids L1, V1, H1 ... from the top of the drawing down, then left to right."""
    from bim.reader.job.level_finders import LEVEL_FINDERS

    out = []
    found = [c for f in LEVEL_FINDERS for c in f.find(sheet)]
    for kind in KINDS:
        of_kind = sorted((c for c in found if c.kind == kind), key=lambda c: (c.y, c.x, c.text or 0))
        out += [replace(c, id=f"{kind}{n}") for n, c in enumerate(of_kind, 1)]
    return out


def differences(found: list[LevelCandidate], scale: int | None) -> list[Difference]:
    """Every pair of level marks where the higher one on the paper prints the higher number. A pair the paper does
    not bear out stays, marked: two marks to two datums, or a drawing not at its stated scale."""
    marks = [c for c in found if c.kind == "L"]
    out = []
    for i, up in enumerate(marks):
        for low in marks[i + 1:]:
            metres = float(Decimal(str(up.value.number)) - Decimal(str(low.value.number)))
            if metres <= 0 or low.y <= up.y:
                continue
            agrees = None
            if scale:
                paper = (low.y - up.y) * scale / 1000
                agrees = abs(paper - metres) <= max(TOL["level_agree_m"], TOL["printed_pct"] / 100 * metres)
            out.append(Difference(up.id, low.id, Value(metres, Basis.CALCULATED), agrees))
    return out
