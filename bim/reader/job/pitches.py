"""A slope's pitch: words printed on any sheet, or a slope line on a section or an elevation (design: architecture/design/reader-heights.md,
"Roofs"). Code finds and measures both; the AI says by id which belong to which slope. Never a usual pitch: with neither, there is none.
"""
from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel.elements import Basis
from bim.bimmodel.roof_rules import PITCH_DEG
from bim.reader.job.level_sheet import LevelSheet, TextItem
from bim.reader.job.roof_lines import RoofLine, roof_lines
from bim.reader.tolerances import TOL

PRINTED = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d+)?)\s*(?:°|º|˚|deg(?:ree)?s?\b)", re.IGNORECASE)
NUMBER, DEGREES = re.compile(r"\d{1,2}(?:[.,]\d+)?"), re.compile(r"(?:°|º|˚|deg(?:ree)?s?\.?)(?:\s+pitch)?", re.IGNORECASE)


@dataclass(frozen=True)
class Printed:
    id: str                   # P1, P2 ...
    pitch: float
    sheet: str
    page: int
    item: TextItem


@dataclass(frozen=True)
class SlopeLine:
    """A line on a section or an elevation at a roof's angle. It is a slope's pitch where that slope is seen end on: only the AI can say."""
    id: str                   # V1, V2 ...
    pitch: float
    sheet: str
    page: int
    line: RoofLine


@dataclass(frozen=True)
class PitchRead:
    number: float | None
    basis: Basis              # dimensioned, scaled, assumed (they do not agree) or missing
    how: str                  # what it was read from, with the sheet
    doubt: str = ""           # why it needs a question


def printed_pitches(sheets: Sequence[LevelSheet]) -> list[Printed]:
    found = [(float(n.replace(",", ".")), s, t) for s in sheets for t in s.texts for n in _numbers(t, s)]
    return [Printed(f"P{i}", n, s.drawing, s.page, t) for i, (n, s, t) in enumerate((f for f in found if PITCH_DEG[0] <= f[0] <= PITCH_DEG[1]), 1)]


def _numbers(t: TextItem, s: LevelSheet) -> list[str]:
    """The degrees a text says. A number and the word "degrees" on two lines, one over the other, are one text."""
    if not DEGREES.fullmatch(t.text):
        return [m.group(1) for m in PRINTED.finditer(t.text)]
    near = [(_gap(t, u), u.id, u.text) for u in s.texts if u.turned == t.turned and NUMBER.fullmatch(u.text)]
    return [text for gap, _, text in sorted(near)[:1] if gap <= t.height / 2]


def _gap(t: TextItem, u: TextItem) -> float:
    """The clear paper between two texts."""
    across = max(t.box[0] - u.box[2], u.box[0] - t.box[2], 0.0)
    return math.hypot(across, max(t.box[1] - u.box[3], u.box[1] - t.box[3], 0.0))


def slope_lines(sheets: Sequence[LevelSheet]) -> list[SlopeLine]:
    """Every joined line at a roof's angle, but for rows of hatching. An angle needs no scale: only that the paper is not stretched."""
    out = []
    for s in sheets:
        for ln in roof_lines(s.segments, shortest=TOL["roof_slope_line_mm"]):
            pitch = math.degrees(math.atan2(abs(ln.b[1] - ln.a[1]), abs(ln.b[0] - ln.a[0])))
            if not ln.course and PITCH_DEG[0] <= pitch <= PITCH_DEG[1]:
                out.append(SlopeLine(f"V{len(out) + 1}", pitch, s.drawing, s.page, ln))
    return out


def read_pitch(ids: Sequence[str], printed: Sequence[Printed], measured: Sequence[SlopeLine]) -> PitchRead:
    """The printed pitch first, else the measured one. Two that differ by more than `roof_pitch_agree_deg`: the first stands, as a guess."""
    words = [p for p in printed if p.id in ids]
    lines = sorted((v for v in measured if v.id in ids), key=lambda v: (-v.line.length, v.id))
    if not words and not lines:
        return PitchRead(None, Basis.MISSING, "", "no sheet given shows its pitch")
    seen = [(p.pitch, f"{p.pitch:g} printed on {p.sheet}") for p in words] + [(v.pitch, f"{v.pitch:.1f} measured on {v.sheet}") for v in lines]
    first, how = seen[0]
    off = [said for n, said in seen if abs(n - first) > TOL["roof_pitch_agree_deg"]]
    if off:
        return PitchRead(first, Basis.ASSUMED, how, f"{how}, but {off[0]}")
    return PitchRead(first, Basis.DIMENSIONED if words else Basis.SCALED, how)
