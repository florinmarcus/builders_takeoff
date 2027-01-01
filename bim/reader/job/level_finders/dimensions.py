"""VerticalDimensionFinder: a dimension mark turned upright: a line up the drawing, a tick, arrow head or dot at each
end, and a number beside its middle (design: architecture/design/reader-heights.md, "Level finders as built")."""
from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable
from dataclasses import dataclass

from bim.bimmodel import Basis, Source, Value
from bim.reader.job.level_finders.names import named_above
from bim.reader.job.level_finders.numbers import size_in
from bim.reader.job.level_finders.runs import ACROSS, UP, runs
from bim.reader.job.level_sheet import LevelSheet, TextItem
from bim.reader.job.levels import LevelCandidate
from bim.reader.tolerances import TOL


@dataclass(frozen=True)
class DimensionMark:
    text: TextItem
    metres: float
    lo: float                 # the span it measures, along the line, paper mm
    hi: float
    off: float                # from the line to the number's middle, paper mm


def _ends(sheet: LevelSheet, axis: int) -> list[tuple[float, float, float]]:
    """Every tick, arrow head and dot that can end a dimension line along `axis`: (across lo, across hi, along). A
    tick crosses the line at its middle; a stroke of an open head (or half a tick) and a filled head meet it at a point."""
    other, most, near = 1 - axis, TOL["dim_end_mm"], TOL["dim_touch_mm"]
    out = []
    for s in sheet.segments:
        across, along = abs(s.a[other] - s.b[other]), abs(s.a[axis] - s.b[axis])
        if across == 0 or max(across, along) > most or min(across, along) < TOL["dim_oblique"] * max(across, along):
            continue
        if min(across, along) >= TOL["dim_tick"] * max(across, along):
            mid = (s.a[other] + s.b[other]) / 2
            out.append((mid - near, mid + near, (s.a[axis] + s.b[axis]) / 2))
        out += [(p[other] - near, p[other] + near, p[axis]) for p in (s.a, s.b)]
    out += [(b.tip[other] - near, b.tip[other] + near, b.tip[axis]) for b in sheet.blobs]
    return sorted(out)


def ends_and_lines(sheet: LevelSheet, axis: int) -> tuple[list, list]:
    """What dimension marks are made of: everything that can end one, and every line along `axis`."""
    return _ends(sheet, axis), runs(sheet, axis, TOL["dim_gap_mm"])


def dimension_marks(sheet: LevelSheet, axis: int, size: Callable[[str], float | None] = size_in, by_heads: bool = False,
                    drawn: tuple[list, list] | None = None) -> list[DimensionMark]:
    """Every dimension mark along `axis` (UP: heights; ACROSS: widths). One number a part, the nearest its middle;
    a number belongs to one mark, the nearest line. `size`: what a text says as a length, in metres.
    `by_heads`: a line with an arrow head at both ends is measured between heads alone, whatever else crosses it.
    `drawn`: `ends_and_lines` of the sheet, where it is asked twice."""
    numbers = [(t, m) for t in sheet.texts
               if not t.sloping and (m := size(t.text)) is not None]
    if not numbers:
        return []
    other, slack = 1 - axis, TOL["dim_end_mm"]
    ends, lines = drawn or ends_and_lines(sheet, axis)
    starts = [e[0] for e in ends]
    best: dict[int, DimensionMark] = {}
    for run in lines:
        if run.length < TOL["dim_line_min_mm"]:
            continue
        near = [(t, m) for t, m in numbers if abs(t.centre[other] - run.at) <= _reach(t, axis)
                and run.lo - 2 * slack <= t.centre[axis] <= run.hi + 2 * slack]
        if not near:
            continue
        k = bisect_left(starts, run.at - 2 * slack)
        on = []
        while k < len(ends) and starts[k] <= run.at:
            if ends[k][1] >= run.at and run.lo - slack <= ends[k][2] <= run.hi + slack:
                on.append(ends[k][2])
            k += 1
        stops = _stops(sorted((by_heads and _heads(sheet, run, axis)) or on))
        for a, b in zip(stops, stops[1:]):
            at_part = [(abs(t.centre[axis] - (a + b) / 2), t.id, t, m) for t, m in near if a < t.centre[axis] < b]
            at_part = at_part or [(abs(t.centre[axis] - (a + b) / 2), t.id, t, m) for t, m in near
                                  if _past(t, m, a, b, axis, sheet.scale)]
            if not at_part:
                continue
            _, _, t, m = min(at_part, key=lambda i: i[:2])
            mark = DimensionMark(t, m, a, b, abs(t.centre[other] - run.at))
            if t.id not in best or mark.off < best[t.id].off:
                best[t.id] = mark
    return list(best.values())


def _heads(sheet: LevelSheet, run, axis: int) -> list[float]:
    """The tips of the arrow heads on this line, where one stands at each end of it; else none. A dot has no tip: its point is its middle."""
    other, slack = 1 - axis, TOL["dim_end_mm"]
    tips = [b.tip[axis] for b in sheet.blobs if abs(b.tip[other] - run.at) <= TOL["dim_touch_mm"] and run.lo - slack <= b.tip[axis] <= run.hi + slack
            and min(b.tip[axis] - b.box[axis], b.box[axis + 2] - b.tip[axis]) < 0.25 * (b.box[axis + 2] - b.box[axis])]
    return tips if tips and min(tips) <= run.lo + TOL["dim_same_mm"] and max(tips) >= run.hi - TOL["dim_same_mm"] else []


def _past(t: TextItem, metres: float, a: float, b: float, axis: int, scale: int | None) -> bool:
    """A number printed past a part too small for it: near the part's end, and the part measures what it says."""
    if not scale:
        return False
    away = max(a - t.box[axis + 2], t.box[axis] - b, 0.0)
    paper = (b - a) * scale / 1000
    return away <= TOL["dim_past"] * t.height and abs(paper - metres) <= max(TOL["dim_past_m"], 0.03 * metres)


def _reach(t: TextItem, axis: int) -> float:
    """How far a number's middle may be from its line: half its own depth across the line, and a gap."""
    return (t.box[3 - axis] - t.box[1 - axis]) / 2 + TOL["dim_text_gap"] * t.height


def _stops(on: list[float]) -> list[float]:
    """The ends on one line as places along it; marks that share a place (two head strokes, two heads back to back)
    are one stop."""
    groups: list[list[float]] = []
    for v in on:
        if groups and v - groups[-1][-1] <= TOL["dim_same_mm"]:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [(g[0] + g[-1]) / 2 for g in groups]


class VerticalDimensionFinder:
    id = "vertical_dimension"

    def find(self, sheet: LevelSheet) -> list[LevelCandidate]:
        widths = {m.text.id: m.off for m in dimension_marks(sheet, ACROSS)}
        levels = {number.id for number, _ in named_above(sheet)}
        return [LevelCandidate("V", m.lo, m.text.centre[0], Value(m.metres, Basis.DIMENSIONED),
                               Source(sheet.drawing, sheet.page, "a printed vertical dimension"), m.text.text,
                               m.text.id, m.hi)
                for m in dimension_marks(sheet, UP) if m.text.id not in levels and m.off < widths.get(m.text.id, float("inf"))]
