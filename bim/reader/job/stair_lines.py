"""Where a stair may stand on a floor plan, and every line in and near it with an id, for the AI to name (W1.326). Plain geometry in metres, y up; no AI.
Design: architecture/design/bim-reader-job.md, "Stairs and their openings". What the names are used for: `stair_labels.py`.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job import stairs

NEAR_M = 1.5                 # round the treads found: how far the lines are offered (a landing, and a tread or two past it)
TOGETHER_M = 0.4             # runs of treads this near each other are one place
ON_M = 0.005                 # pieces with both ends this near one line lie on it
GAP_M = 0.15                 # and go on as one line over a gap this wide: a dash, a label printed over it
SHUT_M = 0.03                # a wider gap that a long line runs through is a string between two flights: two lines
START_M = 0.01               # a shorter piece joins a line and starts none: its way is not certain
CELL_M = 0.25                # squares to find the lines near a line in
BESIDE_M = 0.3               # this near the treads found, a short line may be a scrap of a tread; further off it is not offered
SHORT_M, FAR_SHORT_M = 0.12, 0.5
CLOSE_M, CLOSE = 0.2, 4      # so many lines beside a line, this near and its own way: a hatch, or the layers of a wall
CLOSE_TREAD = 12             # beside a line as long as a tread is wide: a step has its nosing, its riser and a rail or a wall near it
PATTERN_M, PATTERN = (0.14, 0.45), 8          # so many lines this long, all as long as each other: a wall's filling
BEND_DEG = (0.5, 25.0)       # pieces end to end that bend this much from one to the next are one curve; less is a line that is not quite straight
CURVE_M = 0.4                # a shorter curve is not offered


@dataclass(frozen=True)
class Offered:
    id: str
    points: tuple[Pt, ...]               # two: a straight line; more: a curve

    @property
    def line(self) -> Line | None:
        return (self.points[0], self.points[1]) if len(self.points) == 2 else None


@dataclass(frozen=True)
class Place:
    """Where to look. `box`: the treads found, x0, y0, x1, y1; `lines`: every line in it and `NEAR_M` round it."""
    box: tuple[float, float, float, float]
    lines: tuple[Offered, ...]


def places(drawn: Sequence[Line]) -> list[Place]:
    """Every place where the step from one line to the next repeats like a flight's, a flight cut short counts too. It says where to look, not that a stair is there."""
    whole = rows(drawn)
    sheet = stairs._Sheet(whole)
    boxes = [_box([p for t in run for p in t]) for run in stairs._runs(sheet, short=True) if stairs._clear(run, sheet)]
    out: list[tuple[float, float, float, float]] = []
    while boxes:
        b = boxes.pop()
        near = [c for c in boxes if _apart(b, c) <= TOGETHER_M]
        if near:
            boxes = [c for c in boxes if c not in near] + [_box([p for c in (b, *near) for p in ((c[0], c[1]), (c[2], c[3]))])]
        else:
            out.append(b)
    return [Place(b, offered(drawn, b)) for b in sorted(out)]


def offered(drawn: Sequence[Line], box: tuple[float, float, float, float]) -> tuple[Offered, ...]:
    """The lines in the box and near it: curves whole, the pieces of one line as one, no hatch, no letters. L1 is the leftmost."""
    x0, y0, x1, y1 = box[0] - NEAR_M, box[1] - NEAR_M, box[2] + NEAR_M, box[3] + NEAR_M
    here = [s for s in drawn if any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in s)]
    bent, rest = curves(here)
    lines = [s for s in rows(rest) if math.dist(*s) >= (SHORT_M if _apart(box, _box(s)) <= BESIDE_M else FAR_SHORT_M)]
    if lines:
        sheet = stairs._Sheet(lines)
        lines = [s for s in lines if _beside(s, sheet) < (CLOSE_TREAD if math.dist(*s) >= stairs.WIDE_M[0] else CLOSE)]
        long = np.array([math.dist(*s) for s in lines])
        lines = [s for s, n in zip(lines, long, strict=True) if not PATTERN_M[0] <= n <= PATTERN_M[1] or np.count_nonzero(np.abs(long - n) <= ON_M) <= PATTERN]
    every = [tuple(s) for s in lines] + [c for c in bent if _long(c) >= CURVE_M]
    return tuple(Offered(f"L{i + 1}", c) for i, c in enumerate(sorted(every)))


def rows(drawn: Sequence[Line], gap: float = GAP_M, through: bool = False) -> list[Line]:
    """The pieces that lie on one line and follow each other are that line, longest first: dashes, a line drawn twice, one broken by a label. `gap`: the widest one bridged;
    `through`: also where a long line runs through it."""
    seen = {tuple(sorted((round(p[0], 3), round(p[1], 3)) for p in s)): s for s in drawn if math.dist(*s) >= stairs.TIP_M}
    pieces = sorted(seen.values(), key=lambda s: (-math.dist(*s), s))
    if not pieces:
        return []
    ends = np.array(pieces, float)
    free = np.ones(len(pieces), bool)
    cells: dict[tuple[int, int], list[int]] = {}
    for i, s in enumerate(pieces):
        for c in _cells(*s):
            cells.setdefault(c, []).append(i)
    long = stairs._Sheet([s for s in pieces if math.dist(*s) >= stairs.WIDE_M[0]])
    out = []
    for i, s in enumerate(pieces):
        if not free[i]:
            continue
        free[i] = False
        a, b = s
        while math.dist(a, b) >= START_M:                    # it grows from piece to piece, and what is on its line grows with it
            n = math.dist(a, b)
            u = (b[0] - a[0]) / n, (b[1] - a[1]) / n
            near = np.array(sorted({j for c in _cells(_on_from(a, u, -gap), _on_from(b, u, gap)) for j in cells.get(c, ()) if free[j]}), int)
            d = ends[near] - a
            off = np.abs(d @ np.array([-u[1], u[0]])).max(axis=1)
            at = np.sort(d @ np.array(u), axis=1)
            on = np.nonzero((off <= ON_M) & (at[:, 0] <= n + gap) & (at[:, 1] >= -gap))[0]
            lo, hi, a2, b2 = 0.0, n, a, b
            for j in on[np.argsort(np.maximum(at[on, 0] - n, -at[on, 1]))]:
                p, q = float(at[j, 0]), float(at[j, 1])
                hole = (hi, p) if p > hi else (q, lo) if q < lo else (0.0, 0.0)
                if hole[1] - hole[0] > gap or not through and hole[1] - hole[0] > SHUT_M and stairs._string_between((_on_from(a, u, hole[0]), _on_from(a, u, hole[1])), long):
                    continue
                free[near[j]] = False
                first, last = sorted(pieces[near[j]], key=lambda x: g.dot(g.sub(x, a), u))
                if p < lo:
                    lo, a2 = p, first
                if q > hi:
                    hi, b2 = q, last
            if hi - lo <= n + 1e-9:
                break
            a, b = a2, b2                                    # through the ends of the pieces: the first, a short dash, does not know the way well
        out.append((a, b))
    return out


def _on_from(p: Pt, u: Pt, by: float) -> Pt:
    return p[0] + u[0] * by, p[1] + u[1] * by


def _cells(a: Pt, b: Pt) -> set[tuple[int, int]]:
    """The squares of `CELL_M` a line runs through, and those beside it."""
    n = max(1, math.ceil(math.dist(a, b) / CELL_M * 2))
    on = {(int((a[0] + (b[0] - a[0]) * k / n) // CELL_M), int((a[1] + (b[1] - a[1]) * k / n) // CELL_M)) for k in range(n + 1)}
    return {(x + dx, y + dy) for x, y in on for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


def curves(drawn: Sequence[Line]) -> tuple[list[tuple[Pt, ...]], list[Line]]:
    """Pieces end to end, three or more, each bending on a little from the last: one curve. And the lines that are of none."""
    def key(p: Pt) -> tuple[int, int]:
        return round(p[0] / 0.002), round(p[1] / 0.002)
    pieces = sorted({tuple(sorted(s)) for s in drawn if math.dist(*s) > 1e-4})
    at: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for i, s in enumerate(pieces):
        for e in (0, 1):
            at.setdefault(key(s[e]), []).append((i, e))
    used: set[int] = set()

    def on(i: int, e: int) -> tuple[int, int] | None:
        """The piece that goes on from end `e` of piece `i`: the only one that bends little."""
        p, q = pieces[i][1 - e], pieces[i][e]
        way = math.atan2(q[1] - p[1], q[0] - p[0])
        found = []
        for j, f in at[key(q)]:
            if j != i and j not in used:
                r = pieces[j][1 - f]
                bend = abs((math.atan2(r[1] - q[1], r[0] - q[0]) - way + math.pi) % (2 * math.pi) - math.pi)
                if math.radians(BEND_DEG[0]) < bend <= math.radians(BEND_DEG[1]):
                    found.append((bend, j, 1 - f))
        return min(found)[1:] if found else None
    out = []
    for i in range(len(pieces)):
        if i in used:
            continue
        used.add(i)
        mine, pts = [i], list(pieces[i])
        for e in (1, 0):
            j, f = i, e
            while (step := on(j, f)) is not None:
                j, f = step
                used.add(j)
                mine.append(j)
                pts.insert(len(pts) if e else 0, pieces[j][f])
        if len(mine) >= 3:
            out.append(tuple(pts))
        else:
            used -= set(mine)
    return out, [s for i, s in enumerate(pieces) if i not in used]


def _beside(s: Line, sheet: stairs._Sheet) -> int:
    """How many other lines run its way beside it, near."""
    n = math.dist(*s)
    _, lo, hi, off = sheet.along(s, 2.0)
    over = np.minimum(hi, n) - np.maximum(lo, 0)
    return int(np.count_nonzero((over >= 0.5 * n) & (np.abs(off) <= CLOSE_M) & (np.abs(off) > 0.002)))


def _long(c: Sequence[Pt]) -> float:
    return sum(math.dist(p, q) for p, q in zip(c, c[1:], strict=False))


def _box(pts: Sequence[Pt]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _apart(a: tuple, b: tuple) -> float:
    return max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3], 0.0)


__all__ = ["Offered", "Place", "curves", "offered", "places", "rows"]
