"""The drawn lines of a roof plan, one id each (design: architecture/design/bim-reader-job.md, "Roofs"). Plain code, no AI.

A roof's side is often drawn as many short pieces: dashes, a line broken at every tile course, a wavy tile edge. Pieces that run on in one
another are one line here, with one id. Paper mm, as `level_sheet.py` gives them.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from bim.reader.sheet_vectors import Segment
from bim.reader.tolerances import TOL

Pt = tuple[float, float]


@dataclass(frozen=True)
class RoofLine:
    a: Pt
    b: Pt
    pieces: int               # how many drawn pieces it was joined from
    drawn: float              # the share of its length that has ink
    course: bool = False      # one of a row of evenly spaced lines: tiles, boards. It has no id of its own to pick
    id: str = ""

    @property
    def length(self) -> float:
        return math.dist(self.a, self.b)


def roof_lines(segments: Iterable[Segment], prefix: str = "L", shortest: float | None = None) -> list[RoofLine]:
    """Every line at least `shortest` paper mm long (`roof_line_mm`), numbered down the page; a shorter one too where its end meets a long one's end:
    a small hip, the step in an eaves."""
    least = TOL["roof_line_mm"] if shortest is None else shortest
    whole = chain(join(segments))
    long = [ln for ln in whole if ln.length >= least]
    if shortest is None:
        ends = [p for ln in long for p in (ln.a, ln.b)]
        long += [ln for ln in whole if TOL["roof_short_mm"] <= ln.length < least and any(math.dist(p, q) <= TOL["roof_end_mm"] for p in (ln.a, ln.b) for q in ends)]
    found = mark_courses(long)
    found.sort(key=lambda ln: (round(ln.a[1]), round(ln.a[0]), ln.a, ln.b))
    return [replace(ln, id=f"{prefix}{i}") for i, ln in enumerate(found, 1)]


# ---- pieces that lie on one straight line -----------------------------------------------------------------------

def join(segments: Iterable[Segment]) -> list[RoofLine]:
    """Pieces on one line with gaps of no more than `roof_gap_mm`, made one. The longest piece leads: its direction is the surest."""
    pieces = sorted({_from_left(s.a, s.b) for s in segments if math.dist(s.a, s.b) >= TOL["roof_scrap_mm"]}, key=lambda p: (-math.dist(*p), p))
    near = _Cells(pieces)
    used: set[int] = set()
    out = []
    for i, (a, b) in enumerate(pieces):
        if i in used or math.dist(a, b) < TOL["roof_lead_mm"]:
            continue
        used.add(i)
        out.append(_grown(a, b, pieces, near, used))
    return out


def _grown(a: Pt, b: Pt, pieces: Sequence[tuple[Pt, Pt]], near: _Cells, used: set[int]) -> RoofLine:
    n = math.dist(a, b)
    u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    spans, lo, hi, gap = [(0.0, n)], 0.0, n, TOL["roof_gap_mm"]
    grew = True
    while grew:
        grew = False
        for end, way in ((lo, -1), (hi, 1)):
            reach = [(a[0] + u[0] * (end + way * k * near.size), a[1] + u[1] * (end + way * k * near.size)) for k in range(-1, int(gap / near.size) + 2)]
            for j in sorted(near.at(reach) - used):
                span = _on_line(pieces[j], a, u)
                if span is None or span[0] > hi + gap or span[1] < lo - gap:
                    continue
                used.add(j)
                spans.append(span)
                grew = grew or span[0] < lo or span[1] > hi
                lo, hi = min(lo, span[0]), max(hi, span[1])
    ink, past = 0.0, -math.inf
    for s, e in sorted(spans):
        ink += max(0.0, e - max(s, past))
        past = max(past, e)
    return RoofLine((a[0] + u[0] * lo, a[1] + u[1] * lo), (a[0] + u[0] * hi, a[1] + u[1] * hi), len(spans), ink / (hi - lo))


def _on_line(piece: tuple[Pt, Pt], a: Pt, u: Pt) -> tuple[float, float] | None:
    """Where a piece lies along the line, or None when it is off it or turned from it."""
    (t0, o0), (t1, o1) = (_along(p, a, u) for p in piece)
    if max(abs(o0), abs(o1)) > TOL["roof_off_mm"] or abs(o1 - o0) > max(TOL["roof_turn_mm"], abs(t1 - t0) * TOL["roof_turn"]):
        return None
    return min(t0, t1), max(t0, t1)


class _Cells:
    """Which pieces pass near a point: a grid of small squares."""
    size = 2.0

    def __init__(self, pieces: Sequence[tuple[Pt, Pt]]) -> None:
        self._held: dict[tuple[int, int], set[int]] = defaultdict(set)
        for i, (a, b) in enumerate(pieces):
            n = int(math.dist(a, b) / self.size) + 1
            for k in range(n + 1):
                self._held[self._cell((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))].add(i)

    def _cell(self, p: Pt) -> tuple[int, int]:
        return int(p[0] // self.size), int(p[1] // self.size)

    def at(self, points: Iterable[Pt]) -> set[int]:
        out: set[int] = set()
        for p in points:
            x, y = self._cell(p)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    out |= self._held.get((x + dx, y + dy), set())
        return out


# ---- a wavy or slightly bent side -------------------------------------------------------------------------------

def chain(lines: Sequence[RoofLine]) -> list[RoofLine]:
    """Lines that meet end to end and hardly turn, made one, end to end: a tile edge drawn as a wave."""
    held: list[RoofLine | None] = list(lines)
    joined = True
    while joined:
        joined = False
        ends = defaultdict(set)
        for i, ln in enumerate(held):
            for p in (ln.a, ln.b) if ln else ():
                ends[_corner(p)].add(i)
        for i in range(len(held)):
            while (ln := held[i]) and (best := _next_piece(i, ln, held, ends)):
                j, whole = best
                held[i], held[j] = whole, None
                for p in (whole.a, whole.b):
                    ends[_corner(p)].add(i)
                joined = True
    return [ln for ln in held if ln]


def _corner(p: Pt) -> tuple[int, int]:
    return round(p[0] / TOL["roof_touch_mm"]), round(p[1] / TOL["roof_touch_mm"])


def _next_piece(i: int, ln: RoofLine, held: Sequence[RoofLine | None], ends: dict) -> tuple[int, RoofLine] | None:
    best = None
    for near, far in ((ln.b, ln.a), (ln.a, ln.b)):
        x, y = _corner(near)
        for j in sorted({j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in ends.get((x + dx, y + dy), ())} - {i}):
            m = held[j]
            for p, q in ((m.a, m.b), (m.b, m.a)) if m else ():
                if math.dist(near, p) <= TOL["roof_touch_mm"] and _runs_on(far, near, p, q) and (best is None or m.length > held[best[0]].length):
                    a, b = _from_left(far, q)
                    ink = (ln.drawn * ln.length + m.drawn * m.length) / (ln.length + m.length)
                    best = (j, RoofLine(a, b, ln.pieces + m.pieces, ink))
    return best


def _runs_on(far: Pt, near: Pt, p: Pt, q: Pt) -> bool:
    """far-near then p-q is one line: it hardly turns, and both inner ends lie close to far-q."""
    whole = math.dist(far, q)
    if whole < max(math.dist(far, near), math.dist(p, q)):
        return False
    u = ((q[0] - far[0]) / whole, (q[1] - far[1]) / whole)
    turn = abs(math.degrees(math.atan2(near[1] - far[1], near[0] - far[0]) - math.atan2(q[1] - p[1], q[0] - p[0])))
    return min(turn, 360 - turn) <= TOL["roof_bend_deg"] and max(abs(_along(z, far, u)[1]) for z in (near, p)) <= TOL["roof_bend_mm"]


# ---- rows of tiles and boards -----------------------------------------------------------------------------------

def mark_courses(lines: Sequence[RoofLine]) -> list[RoofLine]:
    """Marks the lines that stand in a row, the same step to two neighbours on both sides. One that ends where another way's line ends is a
    side after all: the last course is often the eaves."""
    marked = [replace(ln, course=_in_a_row(ln, lines)) for ln in lines]
    ends = [(p, ln) for ln in marked if not ln.course for p in (ln.a, ln.b)]
    return [replace(ln, course=False) if ln.course and any(
        math.dist(p, q) <= TOL["roof_end_mm"] and _sine(ln, m) > 0.1 for p in (ln.a, ln.b) for q, m in ends) else ln for ln in marked]


def _in_a_row(ln: RoofLine, lines: Sequence[RoofLine]) -> bool:
    n, step = ln.length, TOL["roof_course_mm"]
    u = ((ln.b[0] - ln.a[0]) / n, (ln.b[1] - ln.a[1]) / n)
    beside = []
    for m in lines:
        if m is ln:
            continue
        (t0, o0), (t1, o1) = _along(m.a, ln.a, u), _along(m.b, ln.a, u)
        off = (o0 + o1) / 2
        if 0.3 <= abs(off) <= 3 * step and abs(o1 - o0) <= 0.006 * m.length + 0.02 and min(max(t0, t1), n) - max(min(t0, t1), 0.0) >= 0.5 * min(n, m.length):
            beside.append(off)

    def one_at(d: float) -> bool:
        return any(abs(off - d) <= max(0.02 * abs(d), 0.06) for off in beside)
    return any(0 < d <= step and one_at(-d) and one_at(2 * d) and one_at(-2 * d) for d in beside)


def _sine(ln: RoofLine, m: RoofLine) -> float:
    return abs((ln.b[0] - ln.a[0]) * (m.b[1] - m.a[1]) - (ln.b[1] - ln.a[1]) * (m.b[0] - m.a[0])) / (ln.length * m.length)


def _along(p: Pt, a: Pt, u: Pt) -> tuple[float, float]:
    """How far along the line from `a` in the direction `u`, and how far off it."""
    x, y = p[0] - a[0], p[1] - a[1]
    return x * u[0] + y * u[1], y * u[0] - x * u[1]


def _from_left(a: Pt, b: Pt) -> tuple[Pt, Pt]:
    return (a, b) if a <= b else (b, a)
