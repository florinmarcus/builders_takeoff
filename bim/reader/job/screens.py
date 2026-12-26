"""Lines that could be a thin glass screen: drawn from wall to wall across a space in which the sheet names more than one room. Plain
geometry in metres; the AI then says of each, by id, whether it is one (design: architecture/design/bim-reader-job.md, "Glass screens").
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.regions import Region
from bim.reader.job.ends import SLIT_M
from bim.reader.job.open_lines import across

DOORS_M = 2.0                 # a hole in the line no wider than this: two door leaves of 1 m, open
THIN_M = 0.15                 # lines this near each other are the faces of one frame
FRAME_M = 0.2                 # a band of lines wider than this is no thin frame: a floor pattern, a hatch
SPACE_M = 0.3                 # a line nearer than this to the wall beside it, all along, cuts off no space
SHORT_M = 0.5                 # a line shorter than this closes no way through
SAME_LINE_M, SAME_LINE_DEG = 0.005, 1.0


@dataclass(frozen=True)
class Screen:
    """A line from wall to wall, down the middle of what is drawn; `thick`: how far its outermost lines are apart, m (0: one line)."""
    start: Pt
    end: Pt
    thick: float


def candidates(space: Sequence[Sequence[Pt]], drawn: Sequence[Line]) -> list[Screen]:
    """`space`: the outline of an empty space, and one round each thing standing free in it. Every straight line drawn across it that
    starts and ends at a side (within a slit), with no hole wider than two door leaves; lines near each other are one screen."""
    sides = [(p, loop[(i + 1) % len(loop)]) for loop in space for i, p in enumerate(loop)]
    crossing = [c for line in _runs(space, drawn) for c in _chords(line[0], space, sides) if _reaches(c, line[1]) and _cuts(c, space, sides)]
    out = []
    for band in _bands(crossing):
        first, last = band[0], band[-1]
        thick = abs(_side(g.midpoint(*last), first))
        if thick > FRAME_M:
            continue
        middle = _same_way(last, first)
        middle = (g.midpoint(first[0], middle[0]), g.midpoint(first[1], middle[1]))
        whole = [c for c in _chords(middle, space, sides) if g.distance_to_segment(g.midpoint(*middle), c) <= THIN_M]
        if whole:
            c = max(whole, key=g.length)
            out.append(Screen(c[0], c[1], thick))
    return sorted(out, key=lambda s: (-math.dist(s.start, s.end), s.start))


def one_side_unnamed(regions: Sequence[Region], named: Sequence[bool], screens: Collection[str]) -> dict[int, str]:
    """The spaces beside a screen (its edge id) where the sheet names no room on one side of it: the glass may stand inside a room."""
    out = {}
    for i, r in enumerate(regions):
        for e in sum(r.loops, ()):
            if e.id in screens:
                there = across(e, regions)
                if there is None or not (named[i] and named[there]):
                    out.setdefault(i, e.id)
    return out


def _runs(space, drawn: Sequence[Line]) -> list[tuple[Line, list[Line]]]:
    """The pieces drawn in the space, those on one line together."""
    lines: dict[tuple[int, int], list[Line]] = {}
    at = space[0][0]
    for s in drawn:
        if not g.point_in(g.midpoint(*s), space) or g.length(s) <= SAME_LINE_M:
            continue
        turn = math.degrees(math.atan2(s[1][1] - s[0][1], s[1][0] - s[0][0])) % 180
        off = _off(at, s)
        a, o = round(turn / SAME_LINE_DEG) % 180, round(off / SAME_LINE_M)
        key = next((k for da in (0, -1, 1) for do in (0, -1, 1) if (k := ((a + da) % 180, o + do)) in lines
                    and _on_one(lines[k][0], s)), None)
        if key is None:
            key = (a, o)
            while key in lines:                               # another line has the place: a key of its own
                key = (key[0], key[1] + 100000)
        lines.setdefault(key, []).append(s)
        if g.length(s) > g.length(lines[key][0]):             # the longest piece says where the line runs
            lines[key].insert(0, lines[key].pop())
    return [(pieces[0], pieces) for pieces in lines.values()]


def _on_one(line: Line, s: Line) -> bool:
    long, short = (line, s) if g.length(line) >= g.length(s) else (s, line)
    return all(g.distance_to_line(p, long) <= SAME_LINE_M for p in short)


def _off(p: Pt, s: Line) -> float:
    """How far the point is from the line, the same sign whichever way it was drawn."""
    d = g.sub(s[1], s[0])
    if (d[1], d[0]) < (0, 0):
        d = (-d[0], -d[1])
    return g.cross(d, g.sub(p, s[0])) / math.hypot(*d)


def _chords(line: Line, space, sides) -> list[Line]:
    """The stretches of the endless line that lie in the space, each from side to side."""
    d, n = g.sub(line[1], line[0]), g.length(line)
    u = (d[0] / n, d[1] / n)
    ts = []
    for p, q in sides:
        e = g.sub(q, p)
        across = g.cross(u, e)
        if abs(across) < 1e-9:
            continue
        s = g.cross(g.sub(p, line[0]), u) / across
        if -1e-9 <= s <= 1 + 1e-9:
            ts.append(g.cross(g.sub(p, line[0]), e) / across)
    ts.sort()
    out: list[tuple[float, float]] = []
    for a, b in zip(ts, ts[1:], strict=False):
        m = (a + b) / 2
        if b - a > 1e-6 and g.point_in((line[0][0] + u[0] * m, line[0][1] + u[1] * m), space):
            if out and a - out[-1][1] <= 1e-6:                # the line only touches a corner here
                out[-1] = (out[-1][0], b)
            else:
                out.append((a, b))
    return [((line[0][0] + u[0] * a, line[0][1] + u[1] * a), (line[0][0] + u[0] * b, line[0][1] + u[1] * b)) for a, b in out]


def _reaches(c: Line, pieces: Sequence[Line]) -> bool:
    n = g.length(c)
    if n < SHORT_M:
        return False
    u = (g.sub(c[1], c[0])[0] / n, g.sub(c[1], c[0])[1] / n)
    spans = sorted(tuple(sorted(g.dot(g.sub(p, c[0]), u) for p in s)) for s in pieces)
    spans = [(max(a, 0.0), min(b, n)) for a, b in spans if b > 0 and a < n]
    if not spans or spans[0][0] > SLIT_M:
        return False
    at = 0.0
    for a, b in spans:
        if a - at > DOORS_M:
            return False
        at = max(at, b)
    return n - at <= SLIT_M


def _cuts(c: Line, space, sides) -> bool:
    """There is space on both sides of it: somewhere along it the next wall is not right beside it."""
    n = g.length(c)
    d = g.sub(c[1], c[0])
    for way in (1, -1):
        v = (-d[1] / n * way * SPACE_M, d[0] / n * way * SPACE_M)
        clear = False
        for t in (0.1, 0.25, 0.5, 0.75, 0.9):
            p = (c[0][0] + d[0] * t, c[0][1] + d[1] * t)
            ray = (p, (p[0] + v[0], p[1] + v[1]))
            away = (p[0] + v[0] * 1e-3, p[1] + v[1] * 1e-3)
            clear |= g.point_in(away, space) and not any(g.crossing_point((away, ray[1]), s) for s in sides)
        if not clear:
            return False
    return True


def _bands(lines: Sequence[Line]) -> list[list[Line]]:
    """Lines side by side, each no further than a frame's faces from the next, in order across."""
    left, out = sorted(lines), []
    while left:
        band = [left.pop(0)]
        while near := [x for x in left if any(_beside(x, b) for b in band)]:
            band += near
            left = [x for x in left if x not in near]
        base = band[0]
        out.append(sorted(band, key=lambda x: _side(g.midpoint(*x), base)))
    return out


def _beside(a: Line, b: Line) -> bool:
    if g.angle_between_deg(a, b) > SAME_LINE_DEG or abs(_side(g.midpoint(*a), b)) > THIN_M:
        return False
    n, d = g.length(b), g.sub(b[1], b[0])
    s = sorted(g.dot(g.sub(p, b[0]), d) / n for p in a)
    return min(s[1], n) - max(s[0], 0.0) > min(n, g.length(a)) / 2


def _side(p: Pt, line: Line) -> float:
    d = g.sub(line[1], line[0])
    return g.cross(d, g.sub(p, line[0])) / math.hypot(*d)


def _same_way(a: Line, b: Line) -> Line:
    return a if g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) >= 0 else (a[1], a[0])


__all__ = ["Screen", "candidates", "one_side_unnamed"]
