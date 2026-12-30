"""Four-sided boxes drawn on a plan, crossed or plain, whole or dashed: a void, a roof light, a hatch, a machine. It says where a box is and never what it is; who
uses it asks the AI. Plain geometry in metres, no AI (design: architecture/design/stair-holes.md, "The one finder of boxes").
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job import stair_lines
from bim.reader.job.second_space import crosses

NEAR_M = 0.15                # pieces of one line this near each other are looked at together first; it bridges nothing by itself
TOUCH_M = 0.03               # two pieces this near are one stretch
TIMES = 3                    # a gap that comes so often along one line is how that line is dashed
ALIKE_M, ALIKE = 0.01, 0.1   # two gaps are alike within this, or this share of the gap
WIDEST_MM = 7.0              # on paper: a wider gap is no dash's
BREAK_M = 0.5                # a break in a line that goes on: a tag, or its circle, stands on it. It is not drawn there, but it is one line
ON_M = 0.01                  # as far off a line as its own pieces, and the box's four corners from where they should be, twice
BEND_M = 0.002               # one straight line is drawn no further off itself
TRIES = 16                   # so many places along a bent row are tried, two by two, for the straight lines in it
TURN_DEG = 1.0               # two lines that run one way
SHARE_SIDE, SHARE_CROSS = 0.75, 0.6           # so much of each side, and of each diagonal, is drawn
SQUARE_M = 0.5               # squares to find the lines near a line in
SLANT_DEG = 5.0              # diagonals that cross at less are of no box: too narrow
SQUARE_DEG = 1.0             # its corners are square
NARROW_M = 0.25              # no side is shorter
SHORT_M = 0.12               # a shorter run of dashes starts no line of a box: a letter, a scrap
PIECES = 2.5                 # on average more stretches than this on a line: it is dashed. A whole line with a tag on it has two

WHOLE, DASHED = "whole", "dashed"


@dataclass(frozen=True)
class Box:
    """`corners` in order round it. `sides`, `cross`: how they are drawn, whole or dashed; None: not drawn. One of the two is always drawn."""
    corners: tuple[Pt, Pt, Pt, Pt]
    sides: str | None
    cross: str | None

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.corners))


def boxes(drawn: Sequence[Line], least_m2: float, scale: float) -> list[Box]:
    """Every box of `least_m2` or more, from the lowest left. Crossed: the four sides and both diagonals are drawn, for the most part; or the two diagonals alone, each as one
    whole line. Plain: four sides that end on one another. `scale`: 50 for 1:50; it says how wide a gap between dashes can be."""
    bent, rest = stair_lines.curves(drawn)
    pieces = rest + [s for c in bent for s in pairwise(c) if math.dist(*s) >= SHORT_M]      # a round thing that touches a side: its short chords are no part of that line
    if not pieces:
        return []
    ink = _Ink(pieces, WIDEST_MM * scale / 1000, math.sqrt(2 * least_m2))
    found = _crossed(ink, least_m2)
    found += [b for s, t in crosses(drawn, least_m2) if min(math.dist(s[0], t[0]), math.dist(t[0], s[1])) >= NARROW_M - ON_M and not _held(b := Box((s[0], t[0], s[1], t[1]), None, WHOLE), found)]
    found += [b for b in _plain(ink, least_m2) if not _held(b, found)]
    return sorted(found, key=lambda b: min((round(p[1], 3), round(p[0], 3)) for p in b.corners))


class _Ink:
    """The lines as drawn (`pieces`); the same with every break of up to `BREAK_M` bridged (`long`); and with only its own dashes joined (`runs`, `gaps`: how wide each one's
    gaps are, 0 for a whole line). How a line is dashed is read off the line: one gap, again and again."""

    def __init__(self, pieces: Sequence[Line], widest: float, diagonal: float) -> None:
        self.pieces = _Lines(pieces)
        near = [s for s in stair_lines.rows(pieces, NEAR_M) if math.dist(*s) >= SHORT_M]
        long = stair_lines.rows(near, BREAK_M, through=True)
        long += [x for s in long for x in self._straight(s)]
        on = [self.pieces.on(*s, TOUCH_M) for s in long]
        own = [_dash(x, widest) for x in on]
        styles = sorted({round(x, 3) for x in own if x})
        runs, self.gaps = [], []
        for s, gap in zip(long, own, strict=True):
            n = math.dist(*s)
            more = _at(s, -2 * n), _at(s, 3 * n)                                 # its own dashes may go on past its end: another row, of marks at a slant, took them
            for (lo, hi), g_ in _joined(self.pieces.on(*more, TOUCH_M), [gap] if gap else styles):        # too few dashes to say: as another line of the sheet is dashed
                if hi - lo >= SHORT_M and lo < 3 * n and hi > 2 * n:
                    runs.append((_at(more, lo), _at(more, hi)))
                    self.gaps.append(g_)
        self.runs = _Lines(runs)
        self.long = _Lines([s for s in long if math.dist(*s) >= 0.75 * diagonal])       # the only use of these is as a diagonal

    def _straight(self, s: Line) -> list[Line]:
        """Where not all that lies under a row is on one straight line: the two lines that most of it is on. Marks of something else, at a slant, may lie in a row with a part of a
        side, and pull the row off it."""
        n = math.dist(*s)
        u = np.array([(s[1][0] - s[0][0]) / n, (s[1][1] - s[0][1]) / n])
        v, some = np.array([-u[1], u[0]]), self.pieces.near(*s)
        some = some[np.abs(self.pieces.u[some] @ v) <= math.sin(math.radians(SLANT_DEG))]        # no end of a line that only meets it
        d = np.concatenate([self.pieces.a[some], self.pieces.b[some]]) - s[0]
        at = np.stack([d @ u, d @ v], axis=1)
        at = at[(at[:, 0] >= -ON_M) & (at[:, 0] <= n + ON_M) & (np.abs(at[:, 1]) <= ON_M)]
        at, out = at[np.argsort(at[:, 0])], []
        while len(at) >= 2 * TIMES and len(out) < 2 and (out or np.abs(at[:, 1]).max() > BEND_M):
            few = at[np.linspace(0, len(at) - 1, min(len(at), TRIES)).astype(int)]
            i, j = np.triu_indices(len(few), 1)
            i, j = (k[few[j, 0] - few[i, 0] >= SHORT_M] for k in (i, j))
            if not len(i):
                break
            way = (few[j, 1] - few[i, 1]) / (few[j, 0] - few[i, 0])
            on = np.abs(at[:, 1] - few[i, 1][:, None] - way[:, None] * (at[:, 0] - few[i, 0][:, None])) <= BEND_M / 2
            best = on[int(np.argmax(on.sum(axis=1)))]
            a, b = (np.array(s[0]) + p[0] * u + p[1] * v for p in (at[best][0], at[best][-1]))
            out.append(((float(a[0]), float(a[1])), (float(b[0]), float(b[1]))))
            at = at[~best]
        return [x for x in out if math.dist(*x) >= SHORT_M]

    def share(self, a: Pt, b: Pt) -> float:
        """How much of the line from a to b is drawn, a dash's gaps counted as drawn."""
        return sum(q - p for p, q in self.runs.on(a, b, 0.0)) / math.dist(a, b)

    def how(self, lines: Sequence[Line]) -> str:
        return DASHED if sum(len(self.pieces.on(a, b, 0.002)) for a, b in lines) > PIECES * len(lines) else WHOLE


def as_drawn(lines: Sequence[Line], drawn: Sequence[Line], scale: float, past: float) -> list[tuple[bool, list[Line]]]:
    """For each of these lines, on what is drawn: whether it is dashed, and its unbroken stretches, up to `past` metres beyond its ends."""
    if not lines or not drawn:
        return [(False, []) for _ in lines]
    ink, whole = _Lines(drawn), [(_at(s, -past), _at(s, math.dist(*s) + past)) for s in lines]
    on = [ink.on(*s, TOUCH_M) for s in whole]
    own = [_dash(ink.on(*s, TOUCH_M), WIDEST_MM * scale / 1000) for s in lines]
    styles = {x for x in own if x}

    def dashed(i: int) -> bool:                              # too few dashes to say: as another of these lines is dashed
        gaps = [r - q for (_, q), (r, _) in pairwise(ink.on(*lines[i], TOUCH_M))]
        return bool(own[i]) or bool(gaps) and all(any(_alike(x, y) for x in styles) for y in gaps)
    return [(dashed(i), [(_at(s, lo), _at(s, hi)) for lo, hi in on[i]]) for i, s in enumerate(whole)]


def _dash(on: Sequence[tuple[float, float]], widest: float) -> float:
    """The gap that comes `TIMES` or more along the line, the most often first; 0: none. It is no wider than most of the dashes are long: else they are marks in a row."""
    gaps = [r - q for (_, q), (r, _) in pairwise(on)]
    long = sorted(q - p for p, q in on)[len(on) // 2] if on else 0.0
    times, most = max(((sum(_alike(x, y) for y in gaps), -x) for x in gaps if x <= min(widest, long + ALIKE_M)), default=(0, 0.0))
    same = [y for y in gaps if _alike(-most, y)]
    return sum(same) / len(same) if times >= TIMES else 0.0


def _alike(x: float, y: float) -> bool:
    return abs(x - y) <= max(ALIKE_M, ALIKE * x)


def _joined(on: Sequence[tuple[float, float]], styles: Sequence[float]) -> list[tuple[tuple[float, float], float]]:
    """The stretches with those one dash's gap apart put together, each with that gap."""
    out: list[tuple[tuple[float, float], float]] = []
    for lo, hi in on:
        if out:
            (first, last), had = out[-1]
            gap = next((x for x in styles if _alike(x, lo - last) and had in (0.0, x)), 0.0)
            if gap and max(last - first, hi - lo) >= gap - ALIKE_M:
                out[-1] = (first, hi), gap
                continue
        out.append(((lo, hi), 0.0))
    return out


def _at(s: Line, by: float) -> Pt:
    n = math.dist(*s)
    return s[0][0] + (s[1][0] - s[0][0]) * by / n, s[0][1] + (s[1][1] - s[0][1]) * by / n


def _squares(a: Pt, b: Pt) -> set[tuple[int, int]]:
    n = max(1, math.ceil(math.dist(a, b) / SQUARE_M * 2))
    return {(int((a[0] + (b[0] - a[0]) * k / n) // SQUARE_M), int((a[1] + (b[1] - a[1]) * k / n) // SQUARE_M)) for k in range(n + 1)}


class _Lines:
    def __init__(self, lines: Sequence[Line]) -> None:
        self.lines = list(lines)
        ends = np.array(self.lines, float).reshape(-1, 2, 2)
        self.a, self.b = ends[:, 0], ends[:, 1]
        d = self.b - self.a
        self.n = np.hypot(d[:, 0], d[:, 1])
        self.u = d / np.maximum(self.n, 1e-9)[:, None]
        way = np.degrees(np.arctan2(self.u[:, 1], self.u[:, 0])) % 180
        self.by_way = np.argsort(way)
        self.ways = way[self.by_way]

        self.cells: dict[tuple[int, int], list[int]] | None = None

    def along(self, w: np.ndarray) -> np.ndarray:
        """The lines that run this way, by number."""
        at, out = math.degrees(math.atan2(w[1], w[0])) % 180, []
        for lap in (-180, 0, 180):
            lo, hi = np.searchsorted(self.ways, (at + lap - TURN_DEG, at + lap + TURN_DEG))
            out.append(self.by_way[lo:hi])
        return np.concatenate(out)

    def near(self, a: Pt, b: Pt) -> np.ndarray:
        """The lines that may lie by the one from a to b, by number: found in squares, as a sheet has tens of thousands."""
        if self.cells is None:
            self.cells = {}
            for i, s in enumerate(self.lines):
                for c in _squares(*s):
                    self.cells.setdefault(c, []).append(i)
        return np.array(sorted({i for x, y in _squares(a, b) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for i in self.cells.get((x + dx, y + dy), ())}), int)

    def on(self, a: Pt, b: Pt, join: float) -> list[tuple[float, float]]:
        """The stretches of the line from a to b that lie under these lines, in metres from a; those `join` apart or less are one."""
        n = math.dist(a, b)
        u = np.array([(b[0] - a[0]) / n, (b[1] - a[1]) / n])
        v = np.array([-u[1], u[0]])
        some = self.near(a, b)
        p, q = self.a[some] - a, self.b[some] - a
        under = np.nonzero((np.abs(p @ v) <= ON_M) & (np.abs(q @ v) <= ON_M))[0]
        at = np.sort(np.stack([p[under] @ u, q[under] @ u], axis=1), axis=1)
        out: list[tuple[float, float]] = []
        for lo, hi in sorted((max(float(x), 0.0), min(float(y), n)) for x, y in at):
            if hi <= lo:
                continue
            if out and lo <= out[-1][1] + join:
                out[-1] = out[-1][0], max(out[-1][1], hi)
            else:
                out.append((lo, hi))
        return out


def _crossed(ink: _Ink, least: float) -> list[Box]:
    """From each pair of lines that cross, as diagonals, outwards: the first four sides, all as far from the middle as a box with those diagonals has them."""
    long, out = ink.long, []
    ways = np.degrees(np.arctan2(long.u[:, 1], long.u[:, 0])) % 180
    for i, s in enumerate(long.lines):
        for j in _meeting(long, ways, i):
            if (x := g.crossing_point(s, long.lines[j])) is None:
                continue
            u, v = long.u[i], long.u[j]
            if float(u @ v) < 0:
                v = -v
            e, f = (u + v) / np.linalg.norm(u + v), (u - v) / np.linalg.norm(u - v)
            cos, sin = float(u @ e), float(u @ f)
            far = min(max(math.dist(x, p) for p in t) for t in (s, long.lines[j])) + NEAR_M
            for r in _radii(ink, np.array(x), e, f, cos, sin, far):
                if 2 * r * min(cos, sin) < NARROW_M - ON_M or 4 * r * r * cos * sin < least:
                    continue
                corners = tuple((float(x[0] + r * w[0]), float(x[1] + r * w[1])) for w in (-u, -v, u, v))
                sides, cross = [*pairwise((*corners, corners[0]))], [(corners[0], corners[2]), (corners[1], corners[3])]
                if all(ink.share(*c) >= SHARE_SIDE for c in sides) and all(ink.share(*c) >= SHARE_CROSS for c in cross):
                    out.append(Box(corners, ink.how(sides), ink.how(cross)))
                    break
    return sorted((b for k, b in enumerate(out) if not _held(b, out[:k])), key=lambda b: b.area)


def _meeting(long: _Lines, ways: np.ndarray, i: int) -> list[int]:
    """The later lines that cross line i, and not at a slant under `SLANT_DEG`."""
    n = np.array([-long.u[i][1], long.u[i][0]])
    p, q = long.a[i + 1:], long.b[i + 1:]
    v = np.stack([-long.u[i + 1:, 1], long.u[i + 1:, 0]], axis=1)
    over = ((p - long.a[i]) @ n) * ((q - long.a[i]) @ n) <= 1e-9
    under = np.einsum("ij,ij->i", long.a[i] - p, v) * np.einsum("ij,ij->i", long.b[i] - p, v) <= 1e-9
    return [i + 1 + int(k) for k in np.nonzero(over & under & (np.abs((ways[i + 1:] - ways[i] + 90) % 180 - 90) >= SLANT_DEG))[0]]


def _radii(ink: _Ink, x: np.ndarray, e: np.ndarray, f: np.ndarray, cos: float, sin: float, far: float) -> list[float]:
    """How far from the middle the corners may be: where a line runs along each of the two ways, on both sides, all giving one distance."""
    runs, found = ink.runs, []
    for way, across, reach in ((e, f, sin), (f, e, cos)):
        on = runs.along(way)
        r = (((runs.a[on] + runs.b[on]) / 2 - x) @ across) / reach
        for z in (r[r > 0], -r[r < 0]):
            found.append(np.sort(z[z <= far]))
            if not len(found[-1]):
                return []
    first = found[0]
    best = [first]
    for z in found[1:]:                                       # the nearest of each way to each distance of the first
        k = np.searchsorted(z, first)
        low, high = z[np.maximum(k - 1, 0)], z[np.minimum(k, len(z) - 1)]
        best.append(np.where(np.abs(low - first) <= np.abs(high - first), low, high))
    fits = np.all([np.abs(b - first) <= 2 * ON_M for b in best], axis=0)
    out: list[float] = []
    for r in np.mean(best, axis=0)[fits]:
        if not out or r - out[-1] > ON_M / 2:
            out.append(float(r))
    return out


def _plain(ink: _Ink, least: float) -> list[Box]:
    """Four lines, each ending where the next one does."""
    ok = [k for k, s in enumerate(ink.runs.lines) if math.dist(*s) >= NARROW_M - ON_M - 2 * ink.gaps[k]]
    lines, gaps = [ink.runs.lines[k] for k in ok], [ink.gaps[k] for k in ok]
    at: dict[tuple[int, int], list[tuple[int, int]]] = {}
    cell = max([TOUCH_M, *gaps]) * 1.5 + TOUCH_M
    for i, s in enumerate(lines):
        for k in (0, 1):
            at.setdefault((int(s[k][0] // cell), int(s[k][1] // cell)), []).append((i, k))

    def short(i: int, j: int) -> float:
        """How far from each other two dashed sides may stop at their corner."""
        return TOUCH_M + 1.5 * max(gaps[i], gaps[j])

    def turns(i: int, k: int) -> list[tuple[int, int]]:
        """The lines square to line i that end where its end k is."""
        p = lines[i][k]
        cx, cy = int(p[0] // cell), int(p[1] // cell)
        return [(j, m) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j, m in at.get((cx + dx, cy + dy), ())
                if j != i and math.dist(p, lines[j][m]) <= short(i, j) and abs(g.angle_between_deg(lines[i], lines[j]) - 90) <= SQUARE_DEG]
    found: list[tuple[Box, frozenset[int]]] = []
    seen: set[frozenset[int]] = set()
    for i in range(len(lines)):
        for j, m in turns(i, 1):
            for k, n in turns(j, 1 - m):
                if k <= i or g.angle_between_deg(lines[i], lines[k]) > TURN_DEG:
                    continue
                for o, z in turns(k, 1 - n):
                    if (key := frozenset((i, j, k, o))) in seen or o == j or math.dist(lines[o][1 - z], lines[i][0]) > short(i, o):
                        continue
                    seen.add(key)
                    round_ = [lines[y] for y in (i, j, k, o)]
                    corners = tuple(_meet(p, q) for p, q in zip([round_[-1], *round_[:-1]], round_, strict=True))
                    if any(c is None for c in corners):
                        continue
                    sides = [*pairwise((*corners, corners[0]))]
                    if min(math.dist(*c) for c in sides) < NARROW_M - ON_M or g.shoelace_area(list(corners)) < least or any(ink.share(*c) < SHARE_SIDE for c in sides):
                        continue
                    box = Box(corners, ink.how(sides), None)       # type: ignore[arg-type]
                    found.append((box, key))
    out: list[Box] = []
    kept: list[frozenset[int]] = []
    for box, key in sorted(found, key=lambda x: x[0].area):      # two boxes near each other do not borrow a side: of those with three sides in common, the smallest
        if not any(len(key & other) == 3 for other in kept) and not _held(box, out):
            out.append(box)
            kept.append(key)
    return out


def _meet(s: Line, t: Line) -> Pt | None:
    """Where the two lines meet, run on as far as they must."""
    d, e, w = g.sub(s[1], s[0]), g.sub(t[1], t[0]), g.sub(t[0], s[0])
    den = g.cross(d, e)
    return None if abs(den) < 1e-12 else (s[0][0] + d[0] * (k := g.cross(w, e) / den), s[0][1] + d[1] * k)


def _held(b: Box, found: Sequence[Box]) -> bool:
    """The same four corners, whichever comes first."""
    return any(all(min(math.dist(p, q) for q in o.corners) <= 5 * ON_M for p in b.corners) for o in found)


__all__ = ["DASHED", "WHOLE", "Box", "boxes"]
