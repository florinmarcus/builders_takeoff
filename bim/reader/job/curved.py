"""A traced wall that no straight line gives, measured on two arcs drawn round one centre, and given as short straight walls end to end.
Plain geometry in paper mm, no drawing file and no AI (design: architecture/design/bim-reader-job.md, "Curved walls").
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import JOIN_M, THICK_INSIDE_M
from bim.reader.job.faces import END_MM, FACE_MM, MOST
from bim.reader.job.open_lines import DOORS_M

ROUND_MM = 0.05               # every joint of an arc lies this close to one circle
TOUCH_MM = 0.005              # pieces of one arc meet this close
TURN_DEG = 20.0               # two pieces of one arc turn by no more than this
PIECES = 4                    # as many pieces, all turning one way, are an arc
LEAST_M = 0.5                 # no wall is bent tighter than this: a tighter arc is a basin, a handrail's end, a letter
IN_LINE_DEG = 2.0             # a straight wall turning less than this off the arc's last piece goes straight on from it
SAG_M = JOIN_M / 2            # a straight piece leaves its arc by no more than half a join

Span = tuple[float, float]


@dataclass(frozen=True)
class Curved:
    """One curved wall: the traces it was found by, its straight pieces (face a on one arc, face b on the other), and the two radii in paper mm."""
    traces: tuple[str, ...]
    walls: tuple[tuple[Line, Line], ...]
    radii: tuple[float, float]


@dataclass(frozen=True)
class _Pair:
    """Two arcs round one centre, a wall's thickness apart, and the traces that run along them."""
    centre: Pt
    radii: tuple[float, float]
    traces: tuple[str, ...]
    off: float


def curved(traces: Mapping[str, tuple[Line, Line]], drawn: Sequence[Line], scale: float) -> list[Curved]:
    """`traces`: the two rough faces of each wall that no straight line gives. A trace names a pair of arcs, if there is one; the traces of one
    pair are one wall, or two with a way through between them (`_walls`), and the pair that most of them name is taken first. `drawn`: the page's lines, its curves cut into short pieces."""
    if not traces:
        return []
    mm, left, out = 1000 / scale, dict(traces), []
    rounds = [(c, _Arcs(c, drawn, JOIN_M * mm)) for c in _centres(drawn, LEAST_M * mm)]
    while pairs := [p for c, arcs in rounds for p in _pairs(c, arcs, left, mm)]:
        best = min(pairs, key=lambda p: (-len(p.traces), p.off, p.centre, p.radii))
        arcs = next(a for c, a in rounds if c == best.centre)
        out += [Curved(ids, walls, best.radii) for ids, walls in _walls(best, arcs, left, mm)]
        for i in best.traces:
            del left[i]
    return out


def run_together(walls: Sequence[tuple[Line, Line]], straight: Mapping[str, tuple[Line, Line]], reach: float
                 ) -> tuple[list[tuple[Line, Line]], dict[str, tuple[Line, Line]]]:
    """A curved wall that goes on as a straight one: at each end of it, the straight wall's end nearest to it, where the two faces of the one
    meet those of the other with no corner moved further than `reach`. Both walls then stop there, at the same two corners: every face
    stays on its own drawn line. Any unit, all alike. Gives the curved wall's pieces, and the straight walls that changed."""
    walls, moved = list(walls), {}
    for n, at in ((0, 0), (len(walls) - 1, 1)):
        tried = [(*one, i) for i, faces in straight.items() if (one := _corner(walls[n], at, moved.get(i, faces), reach))]
        if tried:
            _, walls[n], wall, i = min(tried, key=lambda t: (t[0], t[3]))
            moved[i] = wall
    return walls, moved


def _corner(one: tuple[Line, Line], at: int, two: tuple[Line, Line], reach: float) -> tuple[float, tuple[Line, Line], tuple[Line, Line]] | None:
    """Both walls run to where face meets face; in line with each other, the second runs to the first's end. And the furthest a corner moved."""
    turned = g.dot(g.sub(one[0][1], one[0][0]), g.sub(two[0][1], two[0][0])) < 0
    to = at if turned else 1 - at                             # the end of the second wall that looks at this end of the first
    best = None
    for crossed in (False, True):
        ends = []
        for f, h in zip(one, reversed(two) if crossed else two, strict=True):
            turns = g.angle_between_deg(f, h) > IN_LINE_DEG
            p = meet(f, h) if turns else _foot(f[at], h)
            ends.append((max(math.dist(p, f[at]), math.dist(p, h[to])), _with(f, at, p) if turns else f, _with(h, to, p)))
        far = max(e[0] for e in ends)
        if far <= reach and (best is None or far < best[0]):
            second = tuple(e[2] for e in ends)
            best = (far, tuple(e[1] for e in ends), second[::-1] if crossed else second)
    return best


def meet(s: Line, t: Line) -> Pt:
    """Where the two endless lines meet."""
    d, e = g.sub(s[1], s[0]), g.sub(t[1], t[0])
    k = g.cross(g.sub(t[0], s[0]), e) / g.cross(d, e)
    return (s[0][0] + d[0] * k, s[0][1] + d[1] * k)


def _foot(p: Pt, line: Line) -> Pt:
    d = g.sub(line[1], line[0])
    k = g.dot(g.sub(p, line[0]), d) / g.dot(d, d)
    return (line[0][0] + d[0] * k, line[0][1] + d[1] * k)


def _with(line: Line, at: int, p: Pt) -> Line:
    return (p, line[1]) if at == 0 else (line[0], p)


class _Arcs:
    """What is drawn round one centre: each piece that lies on a circle round it, as its radius and the angles it covers."""

    def __init__(self, centre: Pt, drawn: Sequence[Line], join: float):
        self.centre, self.join = centre, join
        self.on = sorted((r, s) for s in drawn if (r := self._lies(s)) is not None)

    def _lies(self, s: Line) -> float | None:
        a, b = (math.dist(self.centre, p) for p in s)
        if a < self.join or abs(a - b) > self.join or abs(math.dist(self.centre, g.midpoint(*s)) - a) > self.join:
            return None
        return (a + b) / 2

    def radii(self, near: float) -> list[float]:
        """The radii drawn within reach of a rough face's, one for each group a join apart."""
        out: list[list[float]] = []
        for r, _ in self.on:
            if abs(r - near) <= FACE_MM:
                if out and r - out[-1][0] <= self.join:
                    out[-1].append(r)
                else:
                    out.append([r])
        return [sum(x) / len(x) for x in out]

    def cover(self, r: float, at: float, gap: float = 0.0) -> list[Span]:
        """The angles drawn at this radius, from `at` on; holes up to `gap` mm long are no holes. Each piece is there once more a whole
        turn before and after, so that an arc runs on past the far side of the circle."""
        spans = [self.span(s, at) for q, s in self.on if abs(q - r) <= self.join]
        return _union(((a + turn, b + turn) for turn in (-2 * math.pi, 0.0, 2 * math.pi) for a, b in spans), gap / r)

    def angle(self, p: Pt) -> float:
        return math.atan2(p[1] - self.centre[1], p[0] - self.centre[0])

    def span(self, s: Line, at: float) -> Span:
        """The short way round from end to end."""
        a = _turned(self.angle(s[0]) - at)
        b = a + _turned(self.angle(s[1]) - self.angle(s[0]))
        return (min(a, b), max(a, b))

    def point(self, r: float, angle: float) -> Pt:
        return (self.centre[0] + r * math.cos(angle), self.centre[1] + r * math.sin(angle))


def _turned(angle: float) -> float:
    return (angle + math.pi) % (2 * math.pi) - math.pi


def _pairs(c: Pt, arcs: _Arcs, traces: Mapping[str, tuple[Line, Line]], mm: float) -> list[_Pair]:
    """Each pair of arcs a trace runs along, the inner first: which face the trace calls a says nothing."""
    found: dict[tuple[float, float], list[tuple[str, float]]] = {}
    for i, faces in traces.items():
        near = [arcs.radii(sum(math.dist(c, p) for p in f) / 2) for f in faces]
        if not any(_wall(ra, rb, mm) for ra in near[0] for rb in near[1]):
            continue
        a, b = (_beside(f, arcs) for f in faces)
        for r_a, off_a in a:
            for r_b, off_b in b:
                ra, rb = sorted((r_a, r_b))
                if _wall(ra, rb, mm):
                    key = next((k for k in found if abs(k[0] - ra) <= arcs.join and abs(k[1] - rb) <= arcs.join), (ra, rb))
                    if i not in (x for x, _ in found.get(key, ())):
                        found.setdefault(key, []).append((i, off_a + off_b))
    return [_Pair(c, k, tuple(i for i, _ in v), sum(o for _, o in v) / len(v)) for k, v in found.items()]


def _wall(ra: float, rb: float, mm: float) -> bool:
    return THICK_INSIDE_M[0] * mm <= abs(ra - rb) <= THICK_INSIDE_M[1] * mm


def _beside(face: Line, arcs: _Arcs) -> list[tuple[float, float]]:
    """The arcs the rough face runs along, each with how far off it is: drawn along more than half of the face."""
    ends = [math.dist(arcs.centre, p) for p in face]
    near = sum(ends) / 2
    if abs(ends[0] - ends[1]) > 2 * FACE_MM:
        return []
    at = arcs.angle(g.midpoint(*face))
    s0, s1 = arcs.span(face, at)
    return [(r, abs(r - near)) for r in arcs.radii(near)
            if sum(max(0.0, min(b, s1) - max(a, s0)) for a, b in arcs.cover(r, at)) > MOST * (s1 - s0)]


def _walls(pair: _Pair, arcs: _Arcs, traces: Mapping[str, tuple[Line, Line]], mm: float) -> list[tuple[tuple[str, ...], tuple[tuple[Line, Line], ...]]]:
    """The walls on this pair of arcs, each from end to end of what both draw beside its traces, with those traces. An opening no wider
    than two door leaves is in the wall; a wider one is a way through between two walls."""
    at = arcs.angle(g.midpoint(*traces[pair.traces[0]][0]))  # angles are counted from the first trace
    x, y = (arcs.cover(r, at, END_MM) for r in pair.radii)
    both = [(max(a, c), min(b, d)) for a, b in x for c, d in y if min(b, d) > max(a, c)]
    turns = (-2 * math.pi, 0.0, 2 * math.pi)                  # as in `cover`: everything there again a whole turn before and after
    mine = [(i, (a + t, b + t)) for i in pair.traces for a, b in [arcs.span(traces[i][0], at)] for t in turns]
    on = [s for s in both if any(_meet(s, t) for _, t in mine)]
    whole = _union(on, DOORS_M * mm / min(pair.radii))
    out, seen = [], set()
    for s0, s1 in sorted(whole, key=lambda s: abs(s[0] + s[1])):       # the outermost turns may be cut off: the middle one first
        ids = tuple(i for i in pair.traces if i not in seen and any(j == i and _meet(t, s) for j, t in mine for s in on if _meet(s, (s0, s1))))
        if ids:
            seen |= set(ids)
            out.append((ids, _pieces(pair.radii, arcs, at + s0, at + s1, mm)))
    return out


def _meet(s: Span, t: Span) -> bool:
    return min(s[1], t[1]) > max(s[0], t[0])


def _pieces(radii: tuple[float, float], arcs: _Arcs, s0: float, s1: float, mm: float) -> tuple[tuple[Line, Line], ...]:
    """The wall from one angle to the other, cut into equal straight pieces; no more than once round."""
    ra, rb = radii
    s1 = min(s1, s0 + 2 * math.pi)
    n = max(1, math.ceil((s1 - s0) / (2 * math.acos(1 - SAG_M * mm / max(ra, rb)))))
    cuts = [s0 + (s1 - s0) * k / n for k in range(n + 1)]
    return tuple(((arcs.point(ra, p), arcs.point(ra, q)), (arcs.point(rb, p), arcs.point(rb, q))) for p, q in pairwise(cuts))


def _centres(drawn: Sequence[Line], least: float) -> list[Pt]:
    """The centres of the arcs drawn: pieces end to end, all turning one way, on one circle."""
    out: list[Pt] = []
    run: list[Line] = []
    turn = 0.0
    for s in [*drawn, ((math.inf, math.inf), (math.inf, math.inf))]:
        if run and math.dist(run[-1][1], s[0]) <= TOUCH_MM:
            t = _turn(run[-1], s)
            if 0 < abs(t) <= TURN_DEG and t * turn >= 0:
                run.append(s)
                turn = t
                continue
        if len(run) >= PIECES and (c := _circle([run[0][0], *(x[1] for x in run)])) and math.dist(c, run[0][0]) >= least and not any(
                math.dist(c, o) <= ROUND_MM for o in out):
            out.append(c)
        run, turn = [s], 0.0
    return out


def _turn(s: Line, t: Line) -> float:
    d, e = g.sub(s[1], s[0]), g.sub(t[1], t[0])
    return math.degrees(math.atan2(g.cross(d, e), g.dot(d, e)))


def _circle(pts: Sequence[Pt]) -> Pt | None:
    """The centre of the circle through the first, the middle and the last point, when all the others lie on it. Drawn all the way round, or
    nearly, the last is back at the first: then through the points a third and two thirds along."""
    p, q, r = pts[0], pts[len(pts) // 2], pts[-1]
    if 2 * math.dist(p, r) < math.dist(p, q):
        q, r = pts[len(pts) // 3], pts[2 * len(pts) // 3]
    d, e = g.sub(q, p), g.sub(r, p)
    k = 2 * g.cross(d, e)
    if abs(k) < 1e-9:
        return None
    x, y = g.dot(d, d), g.dot(e, e)
    c = (p[0] + (e[1] * x - d[1] * y) / k, p[1] + (d[0] * y - e[0] * x) / k)
    return c if all(abs(math.dist(c, v) - math.dist(c, p)) <= ROUND_MM for v in pts) else None


def _union(spans: Iterable[Span], gap: float) -> list[Span]:
    out: list[Span] = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] <= max(gap, 1e-6):
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


__all__ = ["Curved", "curved", "run_together"]
