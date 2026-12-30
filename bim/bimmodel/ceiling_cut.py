"""A room's outline cut once by the lines on its ceiling (design: architecture/design/bim-model-ceiling.md).

Pure code, standard library: a room's outline and lines in, pieces and edges out, or a refusal. No height, no area, and
nothing calls it yet. A line's end is moved here, by NEAR_M at most, and each move is told; nowhere else does nearness
decide anything. Points are exact fractions until the cut is given out, and the cutting is that of `regions.py`.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations, pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Edge, Pt, Refused
from bim.bimmodel.regions import _around, _cross, _dot, _halves, _meet, _sub, _trace, _twice_area

GRID = 1_000_000             # points come in on a grid of 1 / GRID m: a side drawn level is level
NEAR_M = Fraction(5, 100)    # a line's end is moved no farther
APART_M = Fraction(1, 10)    # a place where lines or walls meet is on a side, or at least this far from it
HAIR_M = Fraction(1, 1000)   # a line that passes a corner or a joint nearer than this goes through it
MOST_BITS = 1000             # an exact point grows with each slanted line that ends on another: about five in a row
STRAIGHT = 0.01              # two sides that turn less than this (a sine) meet in a joint, not a corner

CROSSED = "The room's outline crosses or touches itself.", "Offer the loops of a room held."

XPt = tuple[Fraction, Fraction]
Seg = tuple[XPt, XPt]


@dataclass(frozen=True)
class CeilingLine:
    """A line on the ceiling, on plan: where a slope starts, a ridge, a side of a dormer."""
    id: str
    start: Pt
    end: Pt


@dataclass(frozen=True)
class Moved:
    """An end of a line (`start` or `end`) put elsewhere than drawn: how far, and where it is now."""
    line: str
    at: str
    by: float
    to: Pt


@dataclass(frozen=True)
class CeilingEdge:
    """One straight side, held once. On its left, going from start to end, is always a piece; on its right another piece,
    or `wall`: what the room's outline names there."""
    id: str
    start: Pt
    end: Pt
    left: str
    right: str | None
    wall: Edge | None = None
    line: str | None = None


@dataclass(frozen=True)
class Piece:
    """A part of the ceiling: its outline, then a loop round each thing standing free in it. Each side is an edge's id, and
    whether it is walked from start to end. The piece is on the left all along."""
    id: str
    loops: tuple[tuple[tuple[str, bool], ...], ...]


@dataclass(frozen=True)
class CeilingCut:
    """`idle`: the lines that lie wholly on the outline or on other lines, so cut nothing new."""
    pieces: tuple[Piece, ...]
    edges: tuple[CeilingEdge, ...]
    moved: tuple[Moved, ...] = ()
    idle: tuple[str, ...] = ()

    def points(self, piece: str) -> list[list[Pt]]:
        """A piece's corners, loop by loop, read from its edges."""
        edge = {e.id: e for e in self.edges}
        loops = next(p.loops for p in self.pieces if p.id == piece)
        return [[edge[i].start if on else edge[i].end for i, on in loop] for loop in loops]


class _No(Exception):
    def __init__(self, rule: str, message: str, hint: str, lines: Iterable[str] = (), **numbers: float):
        self.refused = Refused(rule, message, numbers, tuple(dict.fromkeys(lines))[:5], hint)


def cut_ceiling(outline: Sequence[Sequence[Edge]], lines: Sequence[CeilingLine]) -> CeilingCut | Refused:
    """The ceiling of a room, cut once by all its lines. `outline`: the loops of a room held, the outer one first."""
    try:
        sides = _sides_of(outline)
        lines, drawn, turned = _drawn(lines)
        placing = _Placing(sides, lines, drawn)
        return _cut(sides, lines, drawn, turned, placing.all(), [placing.way(k) for k in range(len(lines))])
    except _No as no:
        return no.refused


# ---- what comes in ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Outline:
    segs: list[Seg]                  # the room on the left all along
    edges: list[Edge]
    corners: list[XPt]               # where it turns; a joint of two walls in one line is no corner
    shape: list[list[XPt]]


def _x(p: Pt) -> XPt:
    if not all(math.isfinite(v) for v in p):
        raise _No("bad-geometry", "A point is not a number.", "Give each point as x and y in metres.")
    return Fraction(round(p[0] * GRID), GRID), Fraction(round(p[1] * GRID), GRID)


def _f(p: XPt) -> Pt:
    return float(p[0]), float(p[1])


def _turn(pts: list[XPt]) -> Fraction:
    """Twice the area of a loop, above nought when it runs left about."""
    return sum((_cross(p, pts[(i + 1) % len(pts)]) for i, p in enumerate(pts)), Fraction(0))


def _sides_of(outline: Sequence[Sequence[Edge]]) -> _Outline:
    out = _Outline([], [], [], [])
    for n, loop in enumerate(outline):
        given = [(_x(e.start), e) for e in loop]
        given = [(p, e) for i, (p, e) in enumerate(given) if p != given[(i + 1) % len(given)][0]]         # a point given twice is one
        pts, edges = [p for p, _ in given], [e for _, e in given]
        turn = _turn(pts)
        if len(set(pts)) < 3 or turn == 0:
            raise _No("bad-geometry", "A loop of the room's outline has no area.", "Offer the loops of a room held.")
        if (turn > 0) != (n == 0):                      # the outer loop runs left about, the others right about
            pts = [pts[0], *reversed(pts[1:])]
            edges.reverse()
        out.shape.append(pts)
        for i, (p, e) in enumerate(zip(pts, edges, strict=True)):
            q = pts[(i + 1) % len(pts)]
            out.segs.append((p, q))
            out.edges.append(e)
            a, b = _sub(p, pts[i - 1]), _sub(q, p)
            if abs(_cross(a, b)) > STRAIGHT * math.hypot(*map(float, a)) * math.hypot(*map(float, b)):
                out.corners.append(p)
    if not out.segs:
        raise _No("bad-geometry", "The room has no outline.", "Offer the loops of a room held.")
    pts = [p for p, _ in out.segs]
    if len(set(pts)) < len(pts) or any(p not in s and _onto(p, s) == p for p in pts for s in out.segs):
        raise _No("bad-geometry", *CROSSED)             # not even at one point: that would be two pieces with no side between them
    return out


def _drawn(lines: Sequence[CeilingLine]) -> tuple[list[CeilingLine], list[Seg], list[bool]]:
    """The lines in an order of their own, by place, each from its lower left end, and whether that turned it: so one sheet
    gives one cut, however its lines come in."""
    ids = [x.id for x in lines]
    if twice := [i for i in ids if ids.count(i) > 1]:
        raise _No("bad-geometry", f"Two lines have the id {twice[0]}.", "Give each line an id of its own.", twice)
    ends = {x.id: (_x(x.start), _x(x.end)) for x in lines}
    order = sorted(lines, key=lambda x: (*sorted(ends[x.id]), x.id))
    return order, [tuple(sorted(ends[x.id])) for x in order], [ends[x.id][0] > ends[x.id][1] for x in order]  # type: ignore[misc]


# ---- where each end goes ------------------------------------------------------------------------------------

def _far2(p: XPt, q: XPt) -> Fraction:
    d = _sub(p, q)
    return _dot(d, d)


def _near(p: XPt, q: XPt) -> bool:
    return _far2(p, q) <= NEAR_M ** 2


def _onto(p: XPt, s: Seg) -> XPt:
    """The point of the segment nearest to p, exactly on it."""
    d = _sub(s[1], s[0])
    if d == (0, 0):
        return s[0]
    t = min(max(_dot(_sub(p, s[0]), d) / _dot(d, d), Fraction(0)), Fraction(1))
    return s[0][0] + d[0] * t, s[0][1] + d[1] * t


def _nearest(p: XPt, to: Iterable[XPt]) -> XPt | None:
    return min((q for q in to if _near(p, q)), key=lambda q: _far2(p, q), default=None)


@dataclass
class _Join:
    """Ends of lines that go to one place inside the room; `on`: the other lines near it."""
    at: XPt
    ends: list[tuple[int, int]]
    on: list[int] = field(default_factory=list)


class _Placing:
    """Where each line's two ends go, in the order of the design page's picture."""

    def __init__(self, outline: _Outline, lines: Sequence[CeilingLine], drawn: list[Seg]):
        self.outline, self.lines, self.drawn = outline, lines, drawn
        self.at: dict[tuple[int, int], XPt] = {}

    def all(self) -> list[Seg]:
        joins: list[_Join] = []
        for k, seg in enumerate(self.drawn):
            for n, p in enumerate(seg):
                if (q := self._on_outline(p)) is not None:
                    self.at[(k, n)] = q
                elif not g.point_in(p, self.outline.shape):  # type: ignore[arg-type]
                    raise self._no("line-outside", [k], "runs out of the room", "Is it a line of this room's ceiling? End it at the wall.")
                elif join := next((j for j in joins if _near(p, j.at)), None):
                    join.ends.append((k, n))
                else:
                    joins.append(_Join(p, [(k, n)]))
        for j in joins:
            mine = {k for k, _ in j.ends}
            j.on = [k for k, s in enumerate(self.drawn) if k not in mine and _near(j.at, _onto(j.at, s))]
            if not j.on and len(j.ends) < 2:
                raise self._no("line-loose", mine, "ends in the open", "Run it on to a wall or another line, or offer the line it should meet.")
        while joins:
            ready = [j for j in joins if all((k, n) in self.at for k in j.on for n in (0, 1))]
            if not ready:
                raise self._no("line-loose", [k for j in joins for k, _ in j.ends], "ends on a line that waits for it in turn", "End one of them at a wall or a corner.")
            for j in ready:
                self._settle(j)
            joins = [j for j in joins if j not in ready]
        placed = [(self.at[(k, 0)], self.at[(k, 1)]) for k in range(len(self.lines))]
        for k, (p, q) in enumerate(placed):
            if p == q:
                raise self._no("bad-geometry", [k], "has no length once its ends are placed", "Leave it out, or look at its ends again.")
        return placed

    def way(self, k: int) -> list[Seg]:
        """The line as it is cut, from end to end: through each corner or joint of the outline it all but touches."""
        s = p, q = self.at[(k, 0)], self.at[(k, 1)]
        by = {x for seg in self.outline.segs for x in seg if x not in s and _far2(x, _onto(x, s)) <= HAIR_M ** 2 and _onto(x, s) not in s}
        pts = [p, *sorted(by, key=lambda x: _dot(_sub(x, p), _sub(q, p))), q]
        return list(pairwise(pts))

    def _on_outline(self, p: XPt) -> XPt | None:
        if (corner := _nearest(p, self.outline.corners)) is not None:
            return corner
        if (q := _nearest(p, (_onto(p, s) for s in self.outline.segs))) is None:
            return None
        before = [x for x in self.at.values() if x not in self.outline.corners]
        return _nearest(p, before) or q

    def _settle(self, j: _Join) -> None:
        ways = [self.way(k) for k in j.on]
        final = [s for way in ways for s in way]
        to = _nearest(j.at, (x for v, w in combinations(ways, 2) for a in v for b in w for x in _meet(*a, *b)))
        if to is None and final:
            to = min((_onto(j.at, s) for s in final), key=lambda q: _far2(j.at, q))
        if to is not None and max(v.denominator.bit_length() for v in to) > MOST_BITS:
            raise self._no("line-chain", [j.ends[0][0], *j.on], "is the last of many slanted lines, each ending on the one before", "End one of them at a wall or a corner.")
        for k, n in j.ends:
            self.at[(k, n)] = to or j.at
            if not _near(self.drawn[k][n], self.at[(k, n)]):
                raise self._no("line-loose", [k, *j.on], "would have to be moved too far to meet the others", "Draw the ends that meet nearer to each other.")

    def _no(self, rule: str, ks: Iterable[int], what: str, hint: str) -> _No:
        ids = [self.lines[k].id for k in ks]
        return _No(rule, f"Line {ids[0]} {what}.", hint, ids, most_m=float(NEAR_M))


# ---- the cut ------------------------------------------------------------------------------------------------

def _cut(outline: _Outline, lines: Sequence[CeilingLine], drawn: list[Seg], turned: list[bool], placed: list[Seg], through: list[list[Seg]]) -> CeilingCut:
    first = len(outline.segs)                           # the pieces of line are numbered: the outline's sides, then the lines
    whose = [*range(first), *(first + k for k, way in enumerate(through) for _ in way)]
    halves = _halves([], [*outline.segs, *(s for way in through for s in way)])
    number = {half: whose[int(str(tag[1]))] for half, tag in halves.items()}
    loops, loop_of = _trace(halves)
    ways = [[(a, b) for a, b, _ in loop] for loop in loops]
    inner = _inner(outline, number)
    _sound(outline, inner)
    out = {loop_of[(b, a)] for a, b in inner}
    for i in out:
        for half in ways[i]:
            if number[half] >= first:
                k = lines[number[half] - first].id
                raise _No("line-outside", f"Line {k} runs out of the room between its ends.", "Stop it where it meets the outline.", [k])
    outer = [i for i in range(len(loops)) if i not in out and _twice_area(loops[i]) > 0]
    home = {i: i if i in outer else _around(loops, i, outer) for i in range(len(loops)) if i not in out}
    if any(i not in outer for i in home.values()) or sum(_twice_area(loops[i]) for i in home) != sum(_turn(p) for p in outline.shape):
        raise _No("bad-geometry", *CROSSED)
    for (a, b), k in number.items():
        if k >= first and home[loop_of[(a, b)]] == home[loop_of[(b, a)]]:
            raise _No("line-divides", f"Line {lines[k - first].id} has the same piece on both sides.", "Offer the line that closes the shape, or leave this one out.",
                      [lines[k - first].id])
    _far_apart(outline, lines, number, first)
    outer.sort(key=lambda i: min((p[1], p[0]) for p, _ in ways[i]))
    name = {i: f"P{n}" for n, i in enumerate(outer, 1)}
    edges, of = _edges(outline, lines, number, first, inner, lambda half: name[home[loop_of[half]]])
    pieces = tuple(Piece(name[i], tuple(tuple(of[h] for h in ways[j]) for j in [i, *(j for j in home if j != i and home[j] == i)])) for i in outer)
    used = {k - first for k in number.values() if k >= first}
    moved = tuple(Moved(lines[k].id, ("start", "end")[n != turned[k]], math.sqrt(_far2(seg[n], placed[k][n])), _f(placed[k][n]))
                  for k, seg in enumerate(drawn) for n in (0, 1) if seg[n] != placed[k][n])
    return CeilingCut(pieces, edges, moved, tuple(x.id for k, x in enumerate(lines) if k not in used))


def _sound(outline: _Outline, inner: set[Seg]) -> None:
    """Each side of the outline has the room on one side of it only, and all of it is there."""
    length = sum(math.sqrt(_far2(a, b)) for a, b in inner)
    if any((b, a) in inner for a, b in inner) or abs(length - sum(math.sqrt(_far2(a, b)) for a, b in outline.segs)) > 1 / GRID:
        raise _No("bad-geometry", *CROSSED)


def _inner(outline: _Outline, number: dict[Seg, int]) -> set[Seg]:
    """The pieces of the outline, walked with the room on the left."""
    out = set()
    for (a, b), k in number.items():
        if k < len(outline.segs):
            p, q = outline.segs[k]
            if _dot(_sub(b, a), _sub(q, p)) > 0:
                out.add((a, b))
    return out


def _far_apart(outline: _Outline, lines: Sequence[CeilingLine], number: dict[Seg, int], first: int) -> None:
    """Every place is on a side or APART_M from it, looked at inside the room and along its walls. The room's own corners and
    joints are not judged against its own walls, nor a place on a wall against the next wall in the same line."""
    ends: dict[XPt, set[str]] = {p: set() for s in outline.segs for p in s}
    for half, k in number.items():
        if k >= first:
            for p in half:
                ends.setdefault(p, set()).add(lines[k - first].id)
    corners = set(outline.corners)
    on_wall = {p for half, k in number.items() if k < first for p in half}
    for (a, b), k in number.items():
        if a > b and (b, a) in number:
            continue                                    # each side once
        for p, ids in ends.items():
            if k < first and (p in corners or not ids):
                continue
            q = _onto(p, (a, b))
            if not ids and p not in corners and q in on_wall:
                continue                                # a joint, and a line that ends beside it on the wall
            if p in corners and q in corners:
                continue                                # the room's own step
            gap2 = _far2(p, q)
            if gap2 == 0 or gap2 >= APART_M ** 2:
                continue
            if k < first and p in on_wall and abs(_cross(_sub(b, a), _sub(p, a))) <= STRAIGHT * float(APART_M) * math.sqrt(_far2(a, b)):
                continue
            mid = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            if any(_onto(mid, seg) == mid for seg in outline.segs) or g.point_in(mid, outline.shape):  # type: ignore[arg-type]
                gap, by = math.sqrt(gap2), [*sorted(ids), *([lines[k - first].id] if k >= first else [])]
                raise _No("places-close", f"A line ends or runs {gap * 1000:.0f} mm from a side it does not meet, near {_f(p)[0]:.2f}, {_f(p)[1]:.2f}.",
                          "Does it stand at that side? Then draw it there.", by, gap_m=gap, least_m=float(APART_M))


def _edges(outline: _Outline, lines: Sequence[CeilingLine], number: dict[Seg, int], first: int, inner: set[Seg], piece
           ) -> tuple[tuple[CeilingEdge, ...], dict[Seg, tuple[str, bool]]]:
    """Each edge once, and for each way along it: its id, and whether that way is from start to end."""
    edges: list[CeilingEdge] = []
    of: dict[Seg, tuple[str, bool]] = {}
    for (a, b), k in number.items():
        if (a, b) in of or (k < first and (a, b) not in inner):
            continue
        e = f"E{len(edges) + 1}"
        of[(a, b)], of[(b, a)] = (e, True), (e, False)
        if k < first:
            edges.append(CeilingEdge(e, _f(a), _f(b), piece((a, b)), None, wall=outline.edges[k]))
        else:
            edges.append(CeilingEdge(e, _f(a), _f(b), piece((a, b)), piece((b, a)), line=lines[k - first].id))
    return tuple(edges), of


__all__ = ["CeilingCut", "CeilingEdge", "CeilingLine", "Moved", "Piece", "cut_ceiling"]
