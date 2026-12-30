"""Stairs on one floor plan, found by their treads: a run of drawn lines where the step from one to the next repeats, then round a corner about the
tread's inner end. Plain geometry in metres, y up, no AI (W1.320). By itself its outlines were not good enough: `stair_labels.py` measures the lines the AI
names, and uses the places, the signs and the outline from here (design: architecture/design/bim-reader-job.md, "Stairs and their openings").
"""
from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.second_space import GOING_M, GOINGS

WIDE_M = (0.6, 2.0)           # a tread, side to side
OFF_M, OFF_DEG = 0.015, 6.0   # how far a line may lie from where the step before says it is: a straight flight may start to turn
SEED_DEG = 12.0               # the most one step of a curved flight turns
END_M = 0.06                  # a line that ends this near where the tread should end ends it there
TOUCH_M = 0.03                # a line cut short, or one that runs on, reaches the side this near
SHORT = 0.1                   # of the width: the least a cut line leaves of a tread
GAP_M = 0.15                  # pieces of one line this near each other are one line: a dash, a label printed over it
TIP_M = 0.005                 # shorter than this is no piece of a line
ON_M = 0.006                  # pieces this near one line are on it
CLUTTER = 0.25                # more of the goings than this with a line along their middle: a hatch
PIVOT_M = 0.35                # round a corner: how far the next line may start from the tread's inner end (a post stands there)
TURN_DEG = (10.0, 100.0)
CORNER_M = 0.06               # a winder's end this near the square corner's sides lies on them
LANE_DEG = 80.0               # turned lines at a stair's end that add up to less than this are a cut line or an arrow
WINDER_DEG = 60.0             # turned more than this in one step: a landing, no winder
RAIL_M = (0.045, 0.35)        # a line this far from a lone riser, along it: a wall or a handrail, so it is no riser
NEAR_M = 0.3                  # a flight's lines may run on this far past the walls round it
RISERS = 36                   # Approved Document K: a stair of more has a turn in it
WORD = re.compile(r"\b(stairs?|staircase|steps|risers?|up|down|dn)\b|\bst\.? ?\d", re.IGNORECASE)

ARROW, NUMBERS, SAYS, TURNS = "an arrow runs along it", "step numbers are printed on it", "the sheet's word is printed on it", "it turns a corner"
RUNS_ON, GRID, LONG = "the same lines run on past its side", "lines run the other way across it too", "more risers than a stair without a turn may have"


@dataclass(frozen=True)
class Word:
    text: str
    at: Pt


@dataclass(frozen=True)
class Step:
    """How a tread line is reached from the one before: `go`, a going; `turn`, about its inner end, on the left (0) or the right (1)."""
    kind: str
    inner: int = 0
    deep: float = 0.0                     # of a half landing


@dataclass(frozen=True)
class Stair:
    treads: tuple[Line, ...]              # each from the left side to the right, looking along the stair
    steps: tuple[Step, ...]               # one fewer
    outline: tuple[Pt, ...]
    well: tuple[Pt, ...]                  # between two flights beside each other; empty: none
    signs: tuple[str, ...] = ()
    against: tuple[str, ...] = ()

    @property
    def sure(self) -> bool:
        return bool(self.signs) and not self.against

    @property
    def flights(self) -> list[tuple[Line, ...]]:
        """The runs of goings between the corners."""
        out: list[list[Line]] = [[self.treads[0]]]
        for s, t in zip(self.steps, self.treads[1:], strict=True):
            if s.kind == "go":
                out[-1].append(t)
            else:
                out.append([t])
        return [tuple(f) for f in out if len(f) > GOINGS]

    @property
    def middle(self) -> Pt:
        return g.midpoint(*self.treads[len(self.treads) // 2])

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.outline))


@dataclass
class _Sheet:
    """The lines as arrays, so that one look over all of them is quick."""
    lines: list[Line]
    a: np.ndarray = field(init=False)
    b: np.ndarray = field(init=False)
    way: np.ndarray = field(init=False)
    long: np.ndarray = field(init=False)
    solid: int = 0                        # so many of them, the first ones, are drawn in one piece

    def __post_init__(self) -> None:
        both = np.array(self.lines, float).reshape(-1, 2, 2)
        self.a, self.b = both[:, 0], both[:, 1]
        d = self.b - self.a
        self.long = np.hypot(d[:, 0], d[:, 1])
        self.way = d / np.maximum(self.long, 1e-9)[:, None]

    def along(self, p: Line, deg: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Of the lines within `deg` of `p`'s way: which, how far from `p`'s start each begins and ends along it, and how far its middle part beside `p` lies off it (left above 0)."""
        n = math.dist(*p)
        u = np.array(g.sub(p[1], p[0])) / n
        v = np.array([-u[1], u[0]])
        near = np.nonzero(np.abs(self.way @ v) <= math.sin(math.radians(deg)))[0]
        a, b = self.a[near] - p[0], self.b[near] - p[0]
        sa, sb, oa, ob = a @ u, b @ u, a @ v, b @ v
        turn = sa > sb
        lo, hi, ol, oh = np.where(turn, sb, sa), np.where(turn, sa, sb), np.where(turn, ob, oa), np.where(turn, oa, ob)
        mid = (np.clip(lo, 0, n) + np.clip(hi, 0, n)) / 2
        off = ol + (oh - ol) * (mid - lo) / np.maximum(hi - lo, 1e-9)
        return near, lo, hi, off


def find(drawn: Sequence[Line], words: Sequence[Word] = ()) -> list[Stair]:
    """Every stair, and everything drawn like one: `sure` says which. Most treads first."""
    whole, solid = joined(drawn)
    sheet = _Sheet(whole, solid)
    runs = sorted((r for r in _runs(sheet) if _clear(r, sheet)), key=lambda r: (-len(r), -sum(map(g.length, r))))
    out: list[Stair] = []
    for run in runs:
        if any(sum(_holds(s, t) for t in run) * 2 > len(run) for s in out):
            continue
        treads, steps = _grown(run, sheet)
        outline, well = _outline(treads, steps)
        if _crosses(outline):
            treads, steps = run, [Step("go")] * (len(run) - 1)
            outline, well = _outline(treads, steps)
        s = Stair(tuple(treads), tuple(steps), tuple(outline), tuple(well))
        out.append(Stair(s.treads, s.steps, s.outline, s.well, _signs(s, drawn, words), _against(s, sheet)))
    return [s for i, s in enumerate(out) if not any(sum(_holds(o, t) for t in s.treads) * 2 > len(s.treads) for o in out[:i])]


def clear_of(space: g.Shape, drawn: Sequence[Line]) -> float | None:
    """How much of a space no drawn flight takes, m2; none when no flight is found in it (W1.404)."""
    xs, ys = ([p[k] for p in space[0]] for k in (0, 1))
    lo, hi = (min(xs) - NEAR_M, min(ys) - NEAR_M), (max(xs) + NEAR_M, max(ys) + NEAR_M)
    here = [s for s in drawn if all(a <= c <= b for p in s for a, c, b in zip(lo, p, hi, strict=True))]
    taken = [g.shared_area(space, [list(s.outline)]) for s in find(here) if sum(g.point_in(g.midpoint(*t), space) for t in s.treads) * 2 > len(s.treads)]
    whole = g.shoelace_area(list(space[0])) - sum(g.shoelace_area(list(hole)) for hole in space[1:])
    return max(0.0, whole - sum(taken)) if taken else None


def joined(drawn: Sequence[Line]) -> tuple[list[Line], int]:
    """The lines as drawn, and how many; after them one more for every row of pieces end to end on one line: dashes, or a line broken by a label. Not over a gap that a
    side line runs through: those are the treads of two flights with a string between them."""
    seen = {tuple(sorted((round(p[0], 3), round(p[1], 3)) for p in s)): s for s in reversed(drawn)}      # a line drawn twice is one
    pieces = sorted(s for s in seen.values() if math.dist(*s) >= TIP_M)
    long = _Sheet([p for p in pieces if math.dist(*p) >= WIDE_M[0]])
    ends: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for i, s in enumerate(pieces):
        for e in (0, 1):
            ends.setdefault((int(s[e][0] // GAP_M), int(s[e][1] // GAP_M)), []).append((i, e))
    home = list(range(len(pieces)))

    def top(i: int) -> int:
        while home[i] != i:
            home[i] = home[home[i]]
            i = home[i]
        return i
    for i, s in enumerate(pieces):
        n = math.dist(*s)
        for e in (0, 1):                                      # what goes on from this end, straight ahead
            p, u = s[e], ((s[e][0] - s[1 - e][0]) / n, (s[e][1] - s[1 - e][1]) / n)
            c = int(p[0] // GAP_M), int(p[1] // GAP_M)
            for j, f in (x for dx in (-1, 0, 1) for dy in (-1, 0, 1) for x in ends.get((c[0] + dx, c[1] + dy), ())):
                q, r = pieces[j][f], pieces[j][1 - f]
                gap = g.dot(g.sub(q, p), u)
                if j == i or top(i) == top(j) or not -0.002 <= gap <= GAP_M or g.dot(g.sub(r, q), u) <= 0 or n < math.dist(q, r) or max(
                        abs(g.cross(u, g.sub(q, p))), abs(g.cross(u, g.sub(r, p)))) > ON_M:
                    continue
                if gap <= 0.03 or not _string_between((p, q), long):
                    home[top(j)] = top(i)
    solid = len(pieces)
    rows: dict[int, list[Pt]] = {}
    for i, s in enumerate(pieces):
        rows.setdefault(top(i), []).extend(s)
    for pts in (r for r in rows.values() if len(r) > 2):
        a = min(pts)
        b = max(pts, key=lambda p: math.dist(a, p))
        a = max(pts, key=lambda p: math.dist(b, p))
        if WIDE_M[0] <= math.dist(a, b) and all(g.distance_to_line(p, (a, b)) <= ON_M for p in pts):
            pieces.append((min(a, b), max(a, b)))
    return pieces, solid


def _string_between(gap: Line, sheet: _Sheet) -> bool:
    """A line of a flight's length runs across the gap, square to it."""
    m, d = g.midpoint(*gap), g.sub(gap[1], gap[0])
    n = math.hypot(*d)
    across = (m[0] - d[1] / n * 0.01, m[1] + d[0] / n * 0.01), (m[0] + d[1] / n * 0.01, m[1] - d[0] / n * 0.01)
    if not sheet.lines:
        return False
    _, lo, hi, off = sheet.along(across, 20)
    return bool(np.any((lo <= 0) & (hi >= 0.02) & (np.abs(off) < n / 2)))


# ---- a flight: the step repeats ------------------------------------------------------------------------------

def _runs(sheet: _Sheet, short: bool = False) -> list[list[Line]]:
    """Every longest run of treads: each pair of lines that could be a going, and on from it both ways for as long as the step repeats. `short`: the first
    goings may have a line cut short in them too, for a look at where a stair may stand."""
    some = [s for s, n in zip(sheet.lines, sheet.long, strict=True) if WIDE_M[0] <= n <= WIDE_M[1]]
    cells: dict[tuple[int, int], list[int]] = {}
    for i, s in enumerate(some):
        m = g.midpoint(*s)
        cells.setdefault((int(m[0] // GOING_M[1]), int(m[1] // GOING_M[1])), []).append(i)
    used: set[tuple[int, int]] = set()
    out = []
    for i, s in enumerate(some):
        m = g.midpoint(*s)
        c = int(m[0] // GOING_M[1]), int(m[1] // GOING_M[1])
        for j in (j for x in range(-2, 3) for y in range(-2, 3) for j in cells.get((c[0] + x, c[1] + y), ()) if j > i):
            if (i, j) in used or not (pair := _pair(s, some[j])):
                continue
            run = _on(pair, sheet, short=short)
            run = _turned(_on(_turned(run), sheet, short=short))
            if len(run) > GOINGS:
                out.append(run)
                keys = [_nearest(t, some, cells) for t in run]
                used |= {(min(p, q), max(p, q)) for p, q in pairwise(keys) if p is not None and q is not None}
    return out


def _nearest(t: Line, some: Sequence[Line], cells: dict) -> int | None:
    m = g.midpoint(*t)
    c = int(m[0] // GOING_M[1]), int(m[1] // GOING_M[1])
    near = [i for x in (-1, 0, 1) for y in (-1, 0, 1) for i in cells.get((c[0] + x, c[1] + y), ()) if math.dist(g.midpoint(*some[i]), m) < 0.02]
    return min(near, key=lambda i: math.dist(g.midpoint(*some[i]), m), default=None)


def _pair(s: Line, t: Line) -> list[Line] | None:
    """Two lines that could be one going apart, each from the left side to the right."""
    if g.dot(g.sub(s[1], s[0]), g.sub(t[1], t[0])) < 0:
        t = t[1], t[0]
    a, b = g.midpoint(*s), g.midpoint(*t)
    if not GOING_M[0] - OFF_M <= math.dist(a, b) <= GOING_M[1] + OFF_M or g.angle_between_deg(s, t) > SEED_DEG:
        return None
    if not 0.85 <= g.length(s) / g.length(t) <= 1 / 0.85 or 90 - g.angle_between_deg(s, (a, b)) > SEED_DEG:
        return None
    if g.cross(g.sub(b, a), g.sub(s[1], s[0])) > 0:           # its second end is on the left of the way on
        s, t = (s[1], s[0]), (t[1], t[0])
    return [s, t]


def _turned(run: Sequence[Line]) -> list[Line]:
    """The same run walked the other way."""
    return [(t[1], t[0]) for t in reversed(run)]


def _on(run: Sequence[Line], sheet: _Sheet, first: float | None = None, short: bool = False) -> list[Line]:
    """The run and the treads after it, for as long as the step before repeats. `first`: with one tread only, straight on by this going."""
    run = list(run)
    while len(run) <= 2 * RISERS:
        last = run[-1]
        if len(run) > 1:
            p = _moved(run[-2], last)
        elif first is not None:
            v = _ahead(last)
            p = tuple((q[0] + v[0] * first, q[1] + v[1] * first) for q in last)
        else:
            break
        if (got := _there(p, sheet, g.length(last), whole=first is None and not short and len(run) <= GOINGS)) is None:
            break
        run.append(got)
    return run


def _ahead(t: Line) -> Pt:
    """The way on from a tread, square to it."""
    d, n = g.sub(t[1], t[0]), g.length(t)
    return -d[1] / n, d[0] / n


def _moved(s: Line, t: Line) -> Line:
    """Where the step from `s` to `t` carries `t`."""
    turn = math.atan2(g.cross(g.sub(s[1], s[0]), g.sub(t[1], t[0])), g.dot(g.sub(s[1], s[0]), g.sub(t[1], t[0])))
    c, z = math.cos(turn), math.sin(turn)

    def by(p: Pt) -> Pt:
        return c * p[0] - z * p[1], z * p[0] + c * p[1]
    a, b = g.midpoint(*s), g.midpoint(*t)
    go = by(g.sub(b, a))
    mid = b[0] + go[0], b[1] + go[1]
    k = min(max(g.length(t) / g.length(s), 0.92), 1.08) / 2   # a curved flight may widen as it goes
    half = by((g.sub(t[1], t[0])[0] * k, g.sub(t[1], t[0])[1] * k))
    return (mid[0] - half[0], mid[1] - half[1]), (mid[0] + half[0], mid[1] + half[1])


def _there(p: Line, sheet: _Sheet, wide: float, whole: bool = False) -> Line | None:
    """The tread drawn where `p` says one should be. A line that stops short, by a cut line, and one that runs on past a side, must stand closer to
    the place, and the tread is as wide as `p`. `whole`: neither will do, the run is too short yet to say how wide the stair is."""
    n = math.dist(*p)
    near, lo, hi, off = sheet.along(p, OFF_DEG)
    over = np.minimum(hi, n) - np.maximum(lo, 0)
    best = None
    for i in np.nonzero((np.abs(off) <= OFF_M) & (over >= SHORT * n))[0]:
        a, b, o = float(lo[i]), float(hi[i]), abs(float(off[i]))
        ends = abs(a) <= END_M, abs(b - n) <= END_M
        if not all(ends):
            on = min(a, n - b) < -END_M                       # past a side: the line covers the whole tread
            across = a <= TOUCH_M and b >= n - TOUCH_M
            beside = min(a, n - b) >= -TOUCH_M and (a <= TOUCH_M or b >= n - TOUCH_M or abs(a + b - n) <= 2 * TOUCH_M or over[i] >= 0.6 * n)
            if whole or o > OFF_M / 2 or not (across if on else beside):
                continue
        rank = (all(ends), min(float(over[i]), 0.9 * n), -o)
        if best is None or rank > best[0]:
            best = rank, near[i], ends
    if best is None:
        return None
    _, i, ends = best
    s, t = sheet.lines[i]
    if g.dot(g.sub(t, s), g.sub(p[1], p[0])) < 0:
        s, t = t, s
    u = g.sub(t, s)

    def on(q: Pt) -> Pt:
        k = g.dot(g.sub(q, s), u) / g.dot(u, u)
        return s[0] + u[0] * k, s[1] + u[1] * k
    got = s if ends[0] else on(p[0]), t if ends[1] else on(p[1])
    return got if 0.75 * wide <= math.dist(*got) <= 1.3 * wide else None


def _clear(run: Sequence[Line], sheet: _Sheet) -> bool:
    """Next to nothing is drawn along the middle of the goings: else the lines are a hatch or a fill."""
    busy = 0
    for s, t in pairwise(run):
        p = g.midpoint(s[0], t[0]), g.midpoint(s[1], t[1])
        n, gap = math.dist(*p), math.dist(g.midpoint(*s), g.midpoint(*t))
        _, lo, hi, off = sheet.along(p, SEED_DEG / 2)
        busy += bool(np.any((np.minimum(hi, n) - np.maximum(lo, 0) >= 0.6 * n) & (np.abs(off) <= 0.25 * gap)))
    return busy <= CLUTTER * (len(run) - 1)


# ---- round a corner: the next line turns about the inner end --------------------------------------------------

def _grown(run: list[Line], sheet: _Sheet) -> tuple[list[Line], list[Step]]:
    """The run carried on round the corners at both its ends."""
    treads, steps = run, [Step("go")] * (len(run) - 1)
    for _ in range(2):
        more, how = _round(treads[-1], sheet, _going(run), g.length(run[0]), {_key(t) for t in treads})
        treads, steps = [*treads, *more], [*steps, *how]
        treads, steps, run = _turned(treads), [Step(s.kind, 1 - s.inner, s.deep) for s in reversed(steps)], _turned(run)
    return treads, steps


def _going(run: Sequence[Line]) -> float:
    return sum(math.dist(g.midpoint(*s), g.midpoint(*t)) for s, t in pairwise(run)) / (len(run) - 1)


def _key(t: Line) -> tuple[int, int]:
    m = g.midpoint(*t)
    return round(m[0] / 0.05), round(m[1] / 0.05)


def _round(last: Line, sheet: _Sheet, going: float, wide: float, had: set, turned: float = 0.0, inner: int | None = None, depth: int = 0) -> tuple[list[Line], list[Step]]:
    """What follows a flight's last tread round a corner: the way with the most treads. `turned`: how far the lines since the flight have turned."""
    best: tuple[list[Line], list[Step]] = ([], [])
    if depth > 8:
        return best
    for side in (0, 1) if inner is None else (inner,):
        for t, by in _turns(last, side, sheet, wide):
            if _key(t) in had or turned + by > 190:
                continue
            seen, total = had | {_key(t)}, turned + by
            on = _along(t, sheet, going, wide)
            seen |= {_key(x) for x in on}
            if by > WINDER_DEG and turned:
                continue                                      # a landing comes after a flight, not after a winder
            if by > WINDER_DEG and len(on) < 2:               # a landing, and no flight after it
                if by >= LANE_DEG and not best[0] and _riser(last, t, side, sheet):
                    best = [t], [Step("turn", side)]
                continue
            if on:                                            # a flight again, and perhaps one more corner
                more, how = _round(on[-1], sheet, going, wide, seen, 0.0, None, depth + 1) if depth < 8 else ([], [])
                got = [t, *on, *more], [Step("turn", side), *[Step("go")] * len(on), *how]
            else:
                more, how = _round(t, sheet, going, wide, seen, total, side, depth + 1)
                got = [t, *more], [Step("turn", side), *how]
                if not more and total < LANE_DEG:
                    continue
            if len(got[0]) > len(best[0]):
                best = got
        half, deep = _half(last, side, sheet, going, wide) if not turned else ([], 0.0)
        if len(half) > len(best[0]) and not any(_key(t) in had for t in half):
            best = half, [Step("turn", side, deep), *[Step("go")] * (len(half) - 1)]
    return best


def _turns(last: Line, side: int, sheet: _Sheet, wide: float) -> list[tuple[Line, float]]:
    """The lines that start near the tread's inner end and are turned on about it, the least turned first."""
    p, o = last[side], last[1 - side]
    out = []
    for i in np.nonzero((sheet.long >= 0.7 * wide) & (sheet.long <= 1.7 * wide) & (np.minimum(np.hypot(*(sheet.a - p).T), np.hypot(*(sheet.b - p).T)) <= PIVOT_M))[0]:
        a, b = sheet.lines[i]
        q, far = (a, b) if math.dist(a, p) <= math.dist(b, p) else (b, a)
        w, d = g.sub(o, p), g.sub(far, q)
        by = math.degrees(math.atan2(g.cross(w, d), g.dot(w, d))) * (1 if side == 0 else -1)      # on is to the left about the left end
        v = _ahead(last)
        if TURN_DEG[0] <= by <= TURN_DEG[1] and g.dot(g.sub(q, p), v) >= -0.1 and g.dot(g.sub(far, p), v) > 0.1:
            out.append(((q, far) if side == 0 else (far, q), by))
    return sorted(out, key=lambda x: (round(x[1]), math.dist(x[0][side], p)))[:6]


def _along(t: Line, sheet: _Sheet, going: float, wide: float) -> list[Line]:
    """The treads straight on from a line just turned to: the going is a new one, near the old."""
    best: list[Line] = []
    near, lo, hi, off = sheet.along(t, 2.5)
    n = math.dist(*t)
    fits = (off >= max(GOING_M[0] - OFF_M, 0.8 * going)) & (off <= min(GOING_M[1] + OFF_M, 1.25 * going)) & (np.abs(lo) <= 0.15) & (np.abs(hi - n) <= 0.15)
    for step in sorted({round(float(x), 2) for x in off[fits]}):
        got = _on([t], sheet, step)[1:]
        if len(got) > len(best):
            best = got
    return best


def _half(last: Line, side: int, sheet: _Sheet, going: float, wide: float) -> tuple[list[Line], float]:
    """The flight beside this one, going back, whose first tread is in line with the last: a half landing between them, and how deep it is. Three goings or more."""
    d = g.sub(last[side], last[1 - side])
    n = g.length(last)
    u = d[0] / n, d[1] / n
    best: list[Line] = []
    for gap in np.arange(0.0, 0.41, 0.05):
        a = last[side][0] + u[0] * gap, last[side][1] + u[1] * gap
        b = a[0] + u[0] * wide, a[1] + u[1] * wide
        p = (a, b) if side == 0 else (b, a)                   # walked the other way, its inner end is still on that side
        if (first := _there(p, sheet, wide)) and math.dist(first[side], a) <= 0.05:
            got = [first, *_along(first, sheet, going, wide)]
            if len(got) > max(GOINGS, len(best)):
                best = got
    deep = _landing(last, best[0], side, sheet) if best else None
    return (best, deep) if deep else ([], 0.0)


def _landing(s: Line, t: Line, side: int, sheet: _Sheet) -> float | None:
    """How deep the half landing past two treads in line is: to the nearest line drawn right across both. None: none is."""
    far = _behind(s, t, side, sheet)
    return min((d for d, over, _ in far if over >= 0.7), default=None)


def _behind(s: Line, t: Line, side: int, sheet: _Sheet) -> list[tuple[float, float, bool]]:
    """What is drawn behind the landing past two treads in line: how far, how much of the landing's width the longest line there covers, and whether the lines there, one or
    pieces round a window, run from side to side of it."""
    p = (s[1 - side], t[1 - side]) if side else (t[1 - side], s[1 - side])
    n, wide = math.dist(*p), g.length(s)
    if n < 1e-6:
        return []
    if g.dot(_ahead(p), _ahead(s)) < 0:
        p = p[1], p[0]
    _, lo, hi, off = sheet.along(p, OFF_DEG)
    lo, hi = np.maximum(lo, 0.0), np.minimum(hi, n)
    fits = (off >= 0.5 * wide) & (off <= 2 * wide) & (hi > lo)
    out = []
    for i in np.nonzero(fits)[0]:
        on = fits & (np.abs(off - off[i]) <= CORNER_M)
        across = lo[on].min() <= CORNER_M and hi[on].max() >= n - CORNER_M and _covered(zip(lo[on].tolist(), hi[on].tolist(), strict=True)) >= 0.7 * n
        out.append((float(off[i]), float(hi[i] - lo[i]) / n, bool(across)))
    return out


def _riser(last: Line, t: Line, side: int, sheet: _Sheet) -> bool:
    """The line across the corner is one riser after a landing: drawn in one piece, the landing closed on its two other sides, and no line beside it as
    a wall or a handrail has."""
    if not any(_key(sheet.lines[i]) == _key(t) for i in np.nonzero(np.abs(sheet.long[:sheet.solid] - g.length(t)) < 0.001)[0]):
        return False
    outer, far = last[1 - side], t[1 - side]
    corner = g.crossing_point((outer, _plus(outer, _ahead(last), 9.0)), (far, _plus(far, _ahead(t), -9.0)))
    if corner is None or not 0.7 <= math.dist(outer, corner) / g.length(t) <= 1.3:
        return False
    for side_line in ((outer, corner), (far, corner)):
        n = math.dist(*side_line)
        _, lo, hi, off = sheet.along(side_line, OFF_DEG)
        if not np.any((np.minimum(hi, n) - np.maximum(lo, 0) >= 0.8 * n) & (np.abs(off) <= CORNER_M)):
            return False
    n = math.dist(*t)
    _, lo, hi, off = sheet.along(t, OFF_DEG)
    return not np.any((np.minimum(hi, n) - np.maximum(lo, 0) >= 0.7 * n) & (np.abs(off) >= RAIL_M[0]) & (np.abs(off) <= RAIL_M[1]))


def _plus(p: Pt, v: Pt, by: float) -> Pt:
    return p[0] + v[0] * by, p[1] + v[1] * by


# ---- its outline ----------------------------------------------------------------------------------------------

def _outline(treads: Sequence[Line], steps: Sequence[Step], sheet: _Sheet | None = None) -> tuple[list[Pt], list[Pt]]:
    """The corners round the stair, and round the well between two flights that turn back. `sheet`: what is drawn there, which may say that a corner is square."""
    sides: list[list[Pt]] = [[treads[0][0]], [treads[0][1]]]
    well: list[Pt] = []
    k = 0
    while k < len(steps):
        if steps[k].kind == "go":
            for s in (0, 1):
                sides[s].append(treads[k + 1][s])
            k += 1
            continue
        end = k
        while end < len(steps) and steps[end].kind == "turn" and steps[end].inner == steps[k].inner:
            end += 1
        inner, group = steps[k].inner, treads[k:end + 1]
        sides[inner].append(group[-1][inner])                 # the winders' own inner ends stand at the post
        sides[1 - inner] += _outer([t[1 - inner] for t in group], group[0], group[-1], steps[k].deep, sheet)
        if _bend(group) > 135:                                # it turns back: a well as long as the shorter flight
            well = _well(treads, steps, k, end, inner)
        k = end
    return _tidy([*sides[0], *reversed(sides[1])]), well


def _bend(group: Sequence[Line]) -> float:
    """How far the way on turns from the first of these treads to the last, degrees."""
    ways = [g.sub(t[1], t[0]) for t in group]
    return sum(math.degrees(math.acos(max(-1.0, min(1.0, g.dot(a, b) / math.hypot(*a) / math.hypot(*b))))) for a, b in pairwise(ways))


def _corners_drawn(treads: Sequence[Line], steps: Sequence[Step], sheet: _Sheet) -> bool:
    """The outer side round every corner is shown: a winder ends on the square corner's sides, or lines are drawn along them; round an arc, a curve is drawn along it."""
    k = 0
    while k < len(steps):
        end = k
        while end < len(steps) and steps[end].kind == "turn" and steps[end].inner == steps[k].inner:
            end += 1
        if end == k:
            k += 1
            continue
        group, o = treads[k:end + 1], 1 - steps[k].inner
        path = [group[0][o], *_outer([t[o] for t in group], group[0], group[-1], steps[k].deep, sheet)]
        between = [t[o] for t in group[1:-1]]
        on = between and len(path) <= 4 and all(min(g.distance_to_segment(p, s) for s in pairwise(path)) <= CORNER_M for p in between)
        arc = len(path) > 4                                    # its pieces are short, and each must be drawn: a short side of a square corner need not
        if not on and not steps[k].deep and not all(_drawn(s, sheet, short=not arc) for s in pairwise(path)):
            return False
        k = end
    return True


def _drawn(s: Line, sheet: _Sheet, short: bool = True) -> bool:
    """Lines run along this side for most of it. `short`: a side of 120 mm or less counts as drawn."""
    n = math.dist(*s)
    if n <= CORNER_M * 2 and short or n < 1e-6:
        return True
    _, lo, hi, off = sheet.along(s, 12 if n < 0.5 else OFF_DEG)
    on = sorted((max(float(a), 0.0), min(float(b), n)) for a, b, o in zip(lo, hi, off, strict=True) if abs(o) <= CORNER_M and b > 0 and a < n)
    return _covered(on) >= 0.8 * n


def _covered(spans: Iterable[tuple[float, float]]) -> float:
    got, at = 0.0, 0.0
    for a, b in sorted(spans):
        got, at = got + max(0.0, b - max(a, at)), max(at, b)
    return got


def _outer(ends: Sequence[Pt], first: Line, last: Line, deep: float, sheet: _Sheet | None = None) -> list[Pt]:
    """The outer side round a corner, after its first point: square where the ends lie on the square corner, or where lines are drawn along it; else an arc through them."""
    u, w = _ahead(first), _ahead(last)
    a, b = ends[0], ends[-1]
    if g.dot(u, w) < -0.7:                                    # back the way it came: two corners
        deep = deep or max((g.dot(g.sub(p, a), u) for p in ends[1:-1]), default=math.dist(*first))
        square = [_plus(a, u, deep), _plus(b, u, deep - g.dot(g.sub(b, a), u))]
    else:
        c = g.crossing_point(_through(a, u), _through(b, w))
        square = [c] if c else []
    path = [a, *square, b]
    if square and (all(min(g.distance_to_segment(p, s) for s in pairwise(path)) <= CORNER_M for p in ends[1:-1]) or sheet and all(_drawn(s, sheet) for s in pairwise(path))):
        return path[1:]
    out: list[Pt] = []
    for i, (p, q) in enumerate(pairwise(ends)):
        third = ends[i + 2] if i + 2 < len(ends) else ends[i - 1] if i else None
        out += [*(_arc(p, q, third) if third else ()), q]
    return out


def _through(p: Pt, v: Pt) -> Line:
    return _plus(p, v, -9.0), _plus(p, v, 9.0)


def _arc(p: Pt, q: Pt, r: Pt) -> list[Pt]:
    """Three points between `p` and `q` on the circle through all three."""
    d = 2 * (p[0] * (q[1] - r[1]) + q[0] * (r[1] - p[1]) + r[0] * (p[1] - q[1]))
    if abs(d) < 1e-6:
        return []
    s = [x[0] ** 2 + x[1] ** 2 for x in (p, q, r)]
    c = ((s[0] * (q[1] - r[1]) + s[1] * (r[1] - p[1]) + s[2] * (p[1] - q[1])) / d, (s[0] * (r[0] - q[0]) + s[1] * (p[0] - r[0]) + s[2] * (q[0] - p[0])) / d)
    a, b = (math.atan2(x[1] - c[1], x[0] - c[0]) for x in (p, q))
    by = (b - a + math.pi) % (2 * math.pi) - math.pi
    size = math.dist(p, c)
    return [(c[0] + size * math.cos(a + by * k / 4), c[1] + size * math.sin(a + by * k / 4)) for k in (1, 2, 3)]


def _well(treads: Sequence[Line], steps: Sequence[Step], k: int, end: int, inner: int) -> list[Pt]:
    """Between the two flights, from the corner back to the end of the shorter one."""
    i, j = k, end
    while i > 0 and j < len(steps) and steps[i - 1].kind == "go" and steps[j].kind == "go":
        i, j = i - 1, j + 1
    ring = _tidy([t[inner] for t in treads[i:j + 1]])
    return ring if len(ring) > 2 and g.shoelace_area(ring) > 0.01 and not _crosses(ring) else []


def _tidy(ring: Sequence[Pt]) -> list[Pt]:
    """The ring without the points that say nothing: twice the same, or on a straight side."""
    pts = [p for i, p in enumerate(ring) if math.dist(p, ring[i - 1]) > 0.002]
    moved = True
    while moved and len(pts) > 3:
        moved = False
        for i, p in enumerate(pts):
            a, b = pts[i - 1], pts[(i + 1) % len(pts)]
            if math.dist(a, b) > 0.002 and g.distance_to_segment(p, (a, b)) < 0.003:
                del pts[i]
                moved = True
                break
    return pts


def _crosses(ring: Sequence[Pt]) -> bool:
    n = len(ring)
    sides = [(ring[i], ring[(i + 1) % n]) for i in range(n)]
    return n < 3 or any(j - i not in (1, n - 1) and g.segment_distance(sides[i], sides[j]) == 0 for i in range(n) for j in range(i + 1, n))


def _holds(s: Stair, t: Line) -> bool:
    return g.point_in(g.midpoint(*t), [list(s.outline)])


# ---- what says it is one, and what says it is not --------------------------------------------------------------

def _signs(s: Stair, drawn: Sequence[Line], words: Sequence[Word]) -> tuple[str, ...]:
    out = []
    if _arrow(s, drawn):
        out.append(ARROW)
    here = [w for w in words if g.point_in(w.at, [list(s.outline)])]
    if _numbered(s, here):
        out.append(NUMBERS)
    if any(WORD.search(w.text) for w in here):
        out.append(SAYS)
    if _corner(s):
        out.append(TURNS)
    return tuple(out)


def _corner(s: Stair) -> bool:
    """Two flights, or a flight and three lines that turn on after it: two winders and what follows them."""
    turns = sum(x.kind == "turn" for x in s.steps)
    return len(s.flights) > 1 or turns >= 3


def _arrow(s: Stair, drawn: Sequence[Line]) -> bool:
    """A line, or a curve of pieces end to end, that crosses three treads in turn, inside the sides, and stays in the stair."""
    x0, y0, x1, y1 = (f(p[k] for p in s.outline) for f, k in ((min, 0), (min, 1), (max, 0), (max, 1)))
    room = GOING_M[1] + 0.05
    near = [d for d in drawn if all(x0 - room <= p[0] <= x1 + room and y0 - room <= p[1] <= y1 + room for p in d) and math.dist(*d) > 0.05]
    crossed: list[set[int]] = []
    for d in near:
        hit = set()
        for i, t in enumerate(s.treads):
            if (x := g.crossing_point(t, d)) and 0.15 <= math.dist(t[0], x) / g.length(t) <= 0.85 and g.angle_between_deg(t, d) >= 55:
                hit.add(i)
        crossed.append(hit)
    some = [i for i, h in enumerate(crossed) if h]
    for i in some:                                            # pieces end to end, bending little, are one curve
        whole, todo, seen = set(crossed[i]), [i], {i}
        while todo:
            a = near[todo.pop()]
            for j in some:
                if j not in seen and g.angle_between_deg(a, near[j]) <= 20 and min(math.dist(p, q) for p in a for q in near[j]) <= 0.01:
                    seen.add(j)
                    todo.append(j)
                    whole |= crossed[j]
        if any({k, k + 1, k + 2} <= whole for k in whole):
            return True
    return False


def _numbered(s: Stair, here: Sequence[Word]) -> bool:
    """Three whole numbers one after the other, printed one tread after the other."""
    at: dict[int, list[float]] = {}
    for w in here:
        if re.fullmatch(r"\d{1,2}", w.text.strip()):
            at.setdefault(int(w.text), []).append(_place(s, w.at))
    return any(0.5 <= (b - a) * way <= 1.5 and 0.5 <= (c - b) * way <= 1.5
               for n in at for a in at[n] for b in at.get(n + 1, ()) for c in at.get(n + 2, ()) for way in (1, -1))


def _place(s: Stair, p: Pt) -> float:
    """How far along the stair a point is, counted in treads: 2.5 is halfway from the third line to the fourth."""
    i = min(range(len(s.treads)), key=lambda k: g.distance_to_segment(p, s.treads[k]))
    t = s.treads[i]
    off = g.dot(g.sub(p, t[0]), _ahead(t))
    j = min(max(i + (1 if off > 0 else -1), 0), len(s.treads) - 1)
    going = math.dist(g.midpoint(*t), g.midpoint(*s.treads[j])) if j != i else GOING_M[0]
    return i + max(-0.5, min(0.5, off / going))


def _against(s: Stair, sheet: _Sheet) -> tuple[str, ...]:
    out = []
    own = {_key(t) for t in s.treads}
    past = [0, 0]
    for t in s.treads:
        n = math.dist(*t)
        near, lo, hi, off = sheet.along(t, 1.0)
        for side, beyond in ((0, (hi <= 0.02) & (hi >= -0.25) & (hi - lo >= 0.3)), (1, (lo >= n - 0.02) & (lo <= n + 0.25) & (hi - lo >= 0.3))):
            past[side] += any(_key(sheet.lines[near[i]]) not in own for i in np.nonzero(beyond & (np.abs(off) <= 0.01))[0])
        through = (lo < -0.3) & (hi > n / 2), (hi > n + 0.3) & (lo < n / 2)
        for side in (0, 1):
            past[side] += bool(np.any(through[side] & (np.abs(off) <= 0.01)))
    if max(past) >= max(3, 0.6 * len(s.treads)):
        out.append(RUNS_ON)
    if any(_grid(f, sheet) for f in s.flights):
        out.append(GRID)
    if any(len(f) > RISERS for f in s.flights):
        out.append(LONG)
    return tuple(out)


def _grid(flight: Sequence[Line], sheet: _Sheet) -> bool:
    """Two lines or more from end to end of the flight, inside its sides, about a tread's width of tile apart."""
    p = g.midpoint(*flight[0]), g.midpoint(*flight[-1])
    n, wide = math.dist(*p), g.length(flight[0])
    if n < 1e-6:
        return False
    _, lo, hi, off = sheet.along(p, 3)
    at = sorted(float(x) for x in off[(np.minimum(hi, n) - np.maximum(lo, 0) >= 0.8 * n) & (np.abs(off) <= 0.38 * wide)])
    return any(b - a >= GOING_M[0] - OFF_M for a, b in pairwise(at))


__all__ = ["ARROW", "GRID", "LONG", "NUMBERS", "RUNS_ON", "SAYS", "TURNS", "Stair", "Step", "Word", "find", "joined"]
