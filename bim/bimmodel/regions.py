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
HAIR = Fraction(1, 1_000_000)
FLAT = "it has no thickness"
AHEAD_M = 50.0               # free_ends looks this far ahead for the next wall

ROUND = "round"              # open_spaces: the id of the line pulled round everything held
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


class NoBody(ValueError):
    """A shape offered as a pier that no space can be told beside. `id`: which, for whoever can go on without it."""

    def __init__(self, i: str, why: str):
        super().__init__(f"{i} is no body beside which a space can be told: {why}.")
        self.id = i


def no_body(corners: Sequence[Pt]) -> str | None:
    """Why these corners in order are no body that stands on a floor: no area on the grid, or a corner turned inwards by more than the grid may do (W1.563)."""
    pts, _ = _turned([_snap(p) for p in corners], [("other", None, None)] * len(corners))
    for k, p in enumerate(pts):
        before, after = pts[k - 1], pts[(k + 1) % len(pts)]
        d, by = _sub(after, before), _cross(_sub(p, before), _sub(after, p))
        if by < 0 and by * by > _dot(d, d) * Fraction(REACH_M) ** 2:
            return "its sides cross, or a corner of it is turned inwards"
    return FLAT if sum(_cross(p, pts[(i + 1) % len(pts)]) for i, p in enumerate(pts)) == 0 else None


def region_at(regions: Iterable[Region], p: Pt) -> Region | None:
    return next((r for r in regions if g.point_in(p, r.points)), None)


def empty_regions(walls: Iterable[Wall], lines: Sequence[ClosingLine] = (), piers: Sequence[Pier] = ()
                  ) -> list[Region]:
    """Every space closed all round by wall bodies, piers and closing lines, in the order of their lowest left corner. The
    space outside the walls, and any space that runs into it, is no region. A line that divides nothing is left out; so
    is a slit 10 mm wide or less, which is a join."""
    walls = list(walls)
    solids = [body_of(w) for w in walls] + [list(p.corners) for p in piers]
    return _regions(_bodies(walls, piers), [_line(c, solids) for c in lines], lines)


def outside_edges(walls: Iterable[Wall]) -> list[tuple[Edge, ...]]:
    """The way round everything that hangs together, seen from outside: a loop for each group of bodies that touch, each edge
    naming the wall face or end it lies on. What stands inside another group's closed space is none."""
    halves = _halves(_bodies(list(walls), ()), [])
    loops, _ = _trace(halves)
    outer = [i for i, loop in enumerate(loops) if _twice_area(loop) > 0]
    return [_edges(loop, ()) for i, loop in enumerate(loops) if i not in outer and _around(loops, i, outer) == -1]


def open_spaces(walls: Iterable[Wall], piers: Sequence[Pier] = ()) -> list[Region]:
    """The spaces that would be closed but for one or a few gaps, inside the building or not. Code draws the tightest line
    round everything held, as a string pulled round it: what it closes off is open. Each such space is then cut at the
    shortest straight line that leaves most of it on one side, so a strip outside the walls falls away; what is cut off
    is a space too, and is looked at the same way. Each gap is an `open` edge. One space may be several rooms."""
    bodies = _bodies(list(walls), piers)
    ring = _pulled_round([p for pts, _ in bodies for p in pts])
    segments = list(zip(ring, ring[1:] + ring[:1], strict=True))
    lines = [ClosingLine(_float(a), _float(b), "open", ROUND) for a, b in segments]
    done: set[tuple[Pt, Pt]] = set()
    while True:
        found = [r for r in _regions(bodies, segments, lines) if any(e.kind == "open" for e in r.loops[0])]
        cuts = {c for r in found if (c := _cut(r))} - done
        if not cuts:
            return found
        done |= cuts
        for p, q in sorted(cuts):                          # from corner to corner, and just into the body at each
            for a, b in ((_on(q, p, REACH_M), p), (p, q), (q, _on(p, q, REACH_M))):
                segments.append((_snap(a), _snap(b)))
                lines.append(ClosingLine(a, b, "open"))


def _bodies(walls: Sequence[Wall], piers: Sequence[Pier]) -> list[tuple[list[XPt], list[Tag]]]:
    """A pier with no thickness takes no space, and is none; any other shape that is no body is refused (W1.563)."""
    out = [_body(w, walls) for w in walls]
    for x in piers:
        why = no_body(x.corners)
        if why and why != FLAT:
            raise NoBody(x.id, why)
        if not why:
            out.append(_proper(*_turned([_snap(p) for p in x.corners], [("other", x.id, None)] * len(x.corners))))
    return out


def _pulled_round(points: Iterable[XPt]) -> list[XPt]:
    """The corners of the smallest shape with no corner turned inwards that holds every point."""
    pts = sorted(set(points))
    out: list[XPt] = []
    for run in (pts, pts[::-1]):
        part: list[XPt] = []
        for p in run:
            while len(part) > 1 and _cross(_sub(part[-1], part[-2]), _sub(p, part[-2])) <= 0:
                part.pop()
            part.append(p)
        out += part[:-1]
    return out


def _cut(r: Region) -> tuple[Pt, Pt] | None:
    """The shortest line between two corners that keeps most of the space (half or more) away from its widest gap on the
    line pulled round; none when no line is shorter than that gap. A corner the way round passes twice is one point: no cut."""
    loop = r.loops[0]
    round_ = [i for i, e in enumerate(loop) if e.id == ROUND]
    if not round_:
        return None
    k = max(round_, key=lambda i: math.dist(loop[i].start, loop[i].end))
    pts = [e.start for e in loop[k + 1:] + loop[:k + 1]]  # the way round from the gap's one end to the other
    sides, whole = list(pairwise(pts)), g.shoelace_area(pts)
    best, cut = math.dist(pts[0], pts[-1]), None
    for i, p in enumerate(pts):
        for j in range(i + 2, len(pts)):
            q = pts[j]
            if p != q and math.dist(p, q) < best and 2 * g.shoelace_area(pts[i:j + 1]) >= whole and g.point_in(
                    g.midpoint(p, q), [pts]) and all(
                    {i, j} & {n, n + 1} or g.crossing_point((p, q), s) is None for n, s in enumerate(sides)):
                best, cut = math.dist(p, q), (p, q)
    return cut


def _regions(bodies, segments: Sequence[tuple[XPt, XPt]], lines: Sequence[ClosingLine]) -> list[Region]:
    halves = _halves(bodies, segments)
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
    if _turns_inwards([a[0], a[1], b[1], b[0]]):
        a, b = (a, _level(b, a)) if math.dist(*a) >= math.dist(*b) else (_level(a, b), b)
    pts = [_snap(p) for p in (a[0], a[1], b[1], b[0])]
    tags: list[Tag] = [("wall", w.id, "a"), ("end", w.id, None), ("wall", w.id, "b"), ("end", w.id, None)]
    return _proper(*_turned(pts, tags))


def _turns_inwards(body: Sequence[Pt]) -> bool:
    turns = [g.cross(g.sub(body[(i + 1) % 4], p), g.sub(body[(i + 2) % 4], body[(i + 1) % 4])) for i, p in enumerate(body)]
    return min(turns) < 0 < max(turns)


def _level(short: Sequence[Pt], sound: Sequence[Pt]) -> list[Pt]:
    """A short face that leans as little as the BIM model lets it may still cross the long one where it is run on, and no space can be told beside such a
    body (W1.563). So for the body alone it runs the way the long one runs, at its own average distance."""
    d, at = g.sub(sound[1], sound[0]), sound[0]
    n2 = g.dot(d, d)
    off = sum(g.cross(d, g.sub(p, at)) for p in short) / 2 / n2
    return [(at[0] + d[0] * s - d[1] * off, at[1] + d[1] * s + d[0] * off) for s in (g.dot(g.sub(p, at), d) / n2 for p in short)]


def _proper(pts: list[XPt], tags: list[Tag]) -> tuple[list[XPt], list[Tag]]:
    """A corner that the run on, or the grid, turned inwards by a hair is set on the line between its neighbours, and a
    millionth of that line outwards (W1.563): `_sides` needs bodies with no corner turned inwards."""
    for k, p in enumerate(pts):
        before, after = pts[k - 1], pts[(k + 1) % len(pts)]
        d = _sub(after, before)
        if _cross(_sub(p, before), _sub(after, p)) < 0:
            f = _dot(_sub(p, before), d) / _dot(d, d)
            pts[k] = before[0] + d[0] * f + d[1] * HAIR, before[1] + d[1] * f - d[0] * HAIR
    return pts, tags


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
    """The loop's pieces, those in one line on one thing put together. One shorter than the grid is none: its two ends are one point, where two bodies' corners
    lie a hair apart, and the next piece starts where it started (W1.417)."""
    first = next((k for k, (a, b, tag) in enumerate(loop) if not _runs_on(loop[k - 1], (a, b, tag))), 0)
    runs: list[list] = []
    for piece in loop[first:] + loop[:first]:
        if runs and _runs_on(runs[-1], piece):
            runs[-1][1] = piece[1]
        else:
            runs.append(list(piece))
    while len(runs) > 3 and (n := next((n for n, (a, b, _) in enumerate(runs) if _dot(d := _sub(b, a), d) < Fraction(1, GRID ** 2)), None)) is not None:
        runs[(n + 1) % len(runs)][0] = runs[n][0]
        del runs[n]
    return tuple(Edge(_float(a), _float(b), lines[int(tag[1])].kind, lines[int(tag[1])].id) if tag[0] == "line" else
                 Edge(_float(a), _float(b), *tag) for a, b, tag in runs)


def _runs_on(before, piece) -> bool:
    return before[2] == piece[2] and _cross(_sub(before[1], before[0]), _sub(piece[1], piece[0])) == 0


__all__ = ["FLAT", "ClosingLine", "FreeEnd", "NoBody", "Pier", "Region", "body_of", "empty_regions", "free_ends", "no_body", "open_spaces",
           "outside_edges", "region_at"]
