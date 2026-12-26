"""The empty regions between wall bodies (design: architecture/design/bim-model-inside.md, "Rooms").

Pure code, standard library: walls in, regions out, each edge naming the wall face or wall end it lies on. The room
checks (`room_rules.py`) do not use this module, so they can catch its slips. Exact fractions on a 0.1 mm grid: no
tolerance decides which side of a line is a wall.

A gap up to 10 mm is a join. Anything wider stays open: the region runs through it, or leaks to the outside. A closing
line (`ClosingLine`) shuts a gap, and its edge says so: `open`, `assumed` or `other`.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Edge, Pt, Wall
from bim.bimmodel.rules import JOIN_M

GRID = 10_000                # points are snapped to 1 / GRID m
REACH_M = 0.0003             # an end run on to the body beside it goes this far in, more than the grid
AHEAD_M = 50.0               # free_ends looks this far ahead for the next wall

FIRST = {"wall": 0, "end": 1}        # two bodies on one side of a piece: the edge names a wall's face before its end

XPt = tuple[Fraction, Fraction]
Tag = tuple[str, str | None, str | None]       # an edge's kind, id and face


@dataclass(frozen=True)
class ClosingLine:
    """A line across a gap: `open` (rooms run into each other), `assumed` (code drew it, nobody read it), or `other`
    (something drawn there that is no wall held, such as a glazed screen; `id`: its candidate id)."""
    start: Pt
    end: Pt
    kind: str
    id: str | None = None


@dataclass(frozen=True)
class Pier:
    """A pier, a column or a boxing drawn and not held as a wall: its candidate id and its corners in order (a shape
    with no corner that turns inwards). Its sides are `other` edges."""
    id: str
    corners: tuple[Pt, ...]


@dataclass(frozen=True)
class Region:
    """An empty space closed all round: its outline, then a loop round each thing standing free in it."""
    loops: tuple[tuple[Edge, ...], ...]
    area: float

    @property
    def points(self) -> list[list[Pt]]:
        return [[e.start for e in loop] for loop in self.loops]


@dataclass(frozen=True)
class FreeEnd:
    """A wall end that touches no other wall, and the next wall straight ahead of it (none: nothing there)."""
    wall: str
    start: Pt
    ahead: str | None
    end: Pt | None
    length: float | None


def body_of(w: Wall) -> list[Pt]:
    """The wall's body on plan: face a, then face b back."""
    return [w.face_a[0], w.face_a[1], w.face_b[1], w.face_b[0]]


def region_at(regions: Iterable[Region], p: Pt) -> Region | None:
    return next((r for r in regions if g.point_in(p, r.points)), None)


def empty_regions(walls: Iterable[Wall], lines: Sequence[ClosingLine] = (), piers: Sequence[Pier] = ()
                  ) -> list[Region]:
    """Every space closed all round by wall bodies, piers and closing lines, in the order of their lowest left corner. The
    space outside the walls, and any space that runs into it, is no region. A line that divides nothing is left out; so
    is a slit 10 mm wide or less, which is a join."""
    walls = list(walls)
    solids = [body_of(w) for w in walls] + [list(p.corners) for p in piers]
    halves = _halves([_body(w, walls) for w in walls] + [
        _turned([_snap(p) for p in x.corners], [("other", x.id, None)] * len(x.corners)) for x in piers],
        [_line(c, solids) for c in lines])
    while True:
        loops, loop_of = _trace(halves)
        outer = [i for i, loop in enumerate(loops) if _twice_area(loop) > 0]
        home = {i: i if i in outer else _around(loops, i, outer) for i in range(len(loops))}
        idle = [(a, b) for (a, b), tag in halves.items()
                if tag[0] == "line" and home[loop_of[(a, b)]] == home[loop_of[(b, a)]]]
        if not idle:
            break
        for half in idle:                                 # the same space on both sides: it divides nothing
            del halves[half]
    out = []
    for i in outer:
        mine = [loops[i]] + [loops[j] for j in range(len(loops)) if j != i and j not in outer and home[j] == i]
        area = float(sum(_twice_area(loop) for loop in mine)) / 2
        round_ = sum(math.dist(_float(a), _float(b)) for loop in mine for a, b, _ in loop)
        if 2 * area > JOIN_M * round_:
            out.append(Region(tuple(_edges(loop, lines) for loop in mine), area))
    return sorted(out, key=lambda r: min((p[1], p[0]) for p in r.points[0]))


def free_ends(walls: Iterable[Wall]) -> list[FreeEnd]:
    """The wall ends that touch nothing: where a wall may be missed, read short, or a room open. Each says what stands
    straight ahead of it. It closes nothing."""
    walls = list(walls)
    out = []
    for w in walls:
        for at, back in ((0, 1), (1, 0)):
            cap = (w.face_a[at], w.face_b[at])
            if _gap(cap, w, walls)[0] <= JOIN_M:
                continue
            p, q = g.midpoint(*cap), g.midpoint(w.face_a[back], w.face_b[back])
            n = math.dist(p, q)
            far = (p[0] + (p[0] - q[0]) / n * AHEAD_M, p[1] + (p[1] - q[1]) / n * AHEAD_M)
            hits = []
            for o in walls:
                if o is not w:
                    body = body_of(o)
                    for i, a in enumerate(body):
                        x = g.crossing_point((p, far), (a, body[(i + 1) % 4]))
                        if x is not None:
                            hits.append((math.dist(p, x), o.id, x))
            d, i, x = min(hits, default=(None, None, None))
            out.append(FreeEnd(w.id, p, i, x, d))
    return out


# ---- bodies and lines on the grid ---------------------------------------------------------------------------

def _snap(p: Pt) -> XPt:
    return (Fraction(round(p[0] * GRID), GRID), Fraction(round(p[1] * GRID), GRID))


def _float(p: XPt) -> Pt:
    return (float(p[0]), float(p[1]))


def _gap(seg, w: Wall | None, walls: Sequence[Wall]) -> tuple[float, str | None]:
    """How far the segment is from the nearest other wall's body (0 when it touches or lies in it), and which."""
    best: tuple[float, str | None] = (math.inf, None)
    for o in walls:
        if o is not w:
            body = body_of(o)
            d = 0.0 if g.point_in(g.midpoint(*seg), [body]) else min(
                g.segment_distance(seg, (a, body[(i + 1) % 4])) for i, a in enumerate(body))
            best = min(best, (d, o.id))
    return best


def _on(back: Pt, p: Pt, by: float) -> Pt:
    n = math.dist(back, p)
    return (p[0] + (p[0] - back[0]) / n * by, p[1] + (p[1] - back[1]) / n * by)


def _body(w: Wall, walls: Sequence[Wall]) -> tuple[list[XPt], list[Tag]]:
    """The body's corners, counter-clockwise, and what each side is. An end 10 mm or less from another body runs on
    into it: that is a join."""
    a, b = list(w.face_a), list(w.face_b)
    for at, back in ((0, 1), (1, 0)):
        d, _ = _gap((w.face_a[at], w.face_b[at]), w, walls)
        if d <= JOIN_M:
            a[at] = _on(w.face_a[back], w.face_a[at], d + REACH_M)
            b[at] = _on(w.face_b[back], w.face_b[at], d + REACH_M)
    pts = [_snap(p) for p in (a[0], a[1], b[1], b[0])]
    tags: list[Tag] = [("wall", w.id, "a"), ("end", w.id, None), ("wall", w.id, "b"), ("end", w.id, None)]
    return _turned(pts, tags)


def _turned(pts: list[XPt], tags: list[Tag]) -> tuple[list[XPt], list[Tag]]:
    """The corners run counter-clockwise, each side keeping its tag."""
    if sum(_cross(p, pts[(i + 1) % len(pts)]) for i, p in enumerate(pts)) < 0:
        pts = [pts[0], *reversed(pts[1:])]
        tags = list(reversed(tags))
    return pts, tags


def _line(c: ClosingLine, solids: Sequence[Sequence[Pt]]) -> tuple[XPt, XPt]:
    def end(p: Pt, back: Pt) -> XPt:
        d = min((0.0 if g.point_in(p, [body]) else min(g.distance_to_segment(p, (a, body[(i + 1) % len(body)]))
                 for i, a in enumerate(body)) for body in solids), default=math.inf)
        return _snap(_on(back, p, d + REACH_M) if d <= JOIN_M else p)
    return end(c.start, c.end), end(c.end, c.start)


# ---- the plane cut up by them -------------------------------------------------------------------------------

def _sub(a: XPt, b: XPt) -> XPt:
    return (a[0] - b[0], a[1] - b[1])


def _cross(a: XPt, b: XPt) -> Fraction:
    return a[0] * b[1] - a[1] * b[0]


def _dot(a: XPt, b: XPt) -> Fraction:
    return a[0] * b[0] + a[1] * b[1]


def _box(*pts: XPt) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _apart(a, b) -> bool:
    return a[0] > b[2] or b[0] > a[2] or a[1] > b[3] or b[1] > a[3]


def _halves(bodies, lines) -> dict[tuple[XPt, XPt], Tag]:
    """Every side of every body and every line, cut where another meets it, as directed pieces with empty space on
    their left; each with what it lies on. A line has empty space on both sides, so it gives both directions."""
    segs = [(p, pts[(i + 1) % len(pts)], None) for pts, _ in bodies for i, p in enumerate(pts)]
    segs += [(p, q, k) for k, (p, q) in enumerate(lines)]
    segs = [s for s in segs if s[0] != s[1]]
    boxes = [_box(p, q) for p, q, _ in segs]
    cuts: list[set[XPt]] = [{p, q} for p, q, _ in segs]
    for i, (p, q, _) in enumerate(segs):
        for j in range(i):
            if not _apart(boxes[i], boxes[j]):
                for x in _meet(p, q, *segs[j][:2]):
                    cuts[i].add(x)
                    cuts[j].add(x)
    solids = [(_box(*pts), pts, tags) for pts, tags in bodies]
    out: dict[tuple[XPt, XPt], Tag] = {}
    for (p, q, line), at in zip(segs, cuts, strict=True):
        d = _sub(q, p)
        run = sorted(at, key=lambda x, p=p, d=d: _dot(_sub(x, p), d))
        for a, b in pairwise(run):
            if (a, b) in out or (b, a) in out:
                continue
            left, right = _sides(a, b, solids)
            if left is None and right is not None:
                out[(a, b)] = right
            elif right is None and left is not None:
                out[(b, a)] = left
            elif line is not None and left is None and right is None:
                out[(a, b)] = out[(b, a)] = ("line", str(line), None)
    return out


def _meet(p: XPt, q: XPt, r: XPt, s: XPt) -> list[XPt]:
    """Where two segments meet: a point, or the ends of the stretch they share."""
    d, e, w = _sub(q, p), _sub(s, r), _sub(r, p)
    den = _cross(d, e)
    if den != 0:
        t, u = _cross(w, e) / den, _cross(w, d) / den
        return [(p[0] + d[0] * t, p[1] + d[1] * t)] if 0 <= t <= 1 and 0 <= u <= 1 else []
    if _cross(w, d) != 0:
        return []

    def on(x: XPt, a: XPt, b: XPt) -> bool:
        return 0 <= _dot(_sub(x, a), _sub(b, a)) <= _dot(_sub(b, a), _sub(b, a))
    return [x for x in (r, s) if on(x, p, q)] + [x for x in (p, q) if on(x, r, s)]


def _sides(a: XPt, b: XPt, solids) -> tuple[Tag | None, Tag | None]:
    """What is solid just left and just right of the piece from a to b: the side of the body that lies there, a wall's
    face before its end, both before a pier; ("inside", ...) when the piece runs inside a body."""
    mid, d = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), _sub(b, a)
    left: list[Tag] = []
    right: list[Tag] = []
    for box, pts, tags in solids:
        if _apart((mid[0], mid[1], mid[0], mid[1]), box):
            continue
        side = [_cross(_sub(pts[(i + 1) % len(pts)], p), _sub(mid, p)) for i, p in enumerate(pts)]
        if any(c < 0 for c in side):
            continue
        on = [i for i, c in enumerate(side) if c == 0 and pts[i] != pts[(i + 1) % len(pts)]]
        if not on:
            return ("inside", None, None), ("inside", None, None)
        i = on[0]
        (left if _dot(_sub(pts[(i + 1) % len(pts)], pts[i]), d) > 0 else right).append(tags[i])
    return tuple(min(s, key=lambda t: FIRST.get(t[0], 2)) if s else None for s in (left, right))  # type: ignore[return-value]


def _trace(halves: dict[tuple[XPt, XPt], Tag]):
    """The loops the pieces make, empty space on the left all along, and the loop each piece is in. At a point where
    several meet, the sharpest left turn: walls that touch at a point part the spaces on either side."""
    out_of: dict[XPt, list[XPt]] = defaultdict(list)
    for a, b in halves:
        out_of[a].append(b)

    def heading(a: XPt, b: XPt) -> float:
        d = _sub(b, a)
        return math.atan2(float(d[1]), float(d[0]))
    loops: list[list[tuple[XPt, XPt, Tag]]] = []
    loop_of: dict[tuple[XPt, XPt], int] = {}
    for first in halves:
        if first in loop_of:
            continue
        loop, (a, b) = [], first
        while (a, b) not in loop_of:
            loop_of[(a, b)] = len(loops)
            loop.append((a, b, halves[(a, b)]))
            back = heading(b, a)
            c = min(out_of[b], key=lambda c, b=b, a=a, back=back: (
                2 * math.pi if c == a else (back - heading(b, c)) % (2 * math.pi)))
            a, b = b, c
        loops.append(loop)
    return loops, loop_of


def _twice_area(loop) -> Fraction:
    return sum((_cross(a, b) for a, b, _ in loop), Fraction(0))


def _around(loops, i: int, outer: list[int]) -> int:
    """The outline a loop lies in: the smallest with its first corner inside; -1 for the space outside every wall."""
    inside = []
    corners = [a for a, _, _ in loops[i]]
    for j in outer:
        ring = [a for a, _, _ in loops[j]]
        free = next((p for p in corners if p not in ring), None)
        if free is not None and g.point_in(free, [ring]):  # type: ignore[arg-type, list-item]
            inside.append((_twice_area(loops[j]), j))
    return min(inside)[1] if inside else -1


def _edges(loop, lines: Sequence[ClosingLine]) -> tuple[Edge, ...]:
    """The loop's pieces, those in one line on one thing put together."""
    first = next((k for k, (a, b, tag) in enumerate(loop) if not _runs_on(loop[k - 1], (a, b, tag))), 0)
    runs: list[list] = []
    for piece in loop[first:] + loop[:first]:
        if runs and _runs_on(runs[-1], piece):
            runs[-1][1] = piece[1]
        else:
            runs.append(list(piece))
    return tuple(Edge(_float(a), _float(b), lines[int(tag[1])].kind, lines[int(tag[1])].id) if tag[0] == "line" else
                 Edge(_float(a), _float(b), *tag) for a, b, tag in runs)


def _runs_on(before, piece) -> bool:
    return before[2] == piece[2] and _cross(_sub(before[1], before[0]), _sub(piece[1], piece[0])) == 0


__all__ = ["ClosingLine", "FreeEnd", "Pier", "Region", "body_of", "empty_regions", "free_ends", "region_at"]
