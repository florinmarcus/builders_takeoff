"""A traced wall with a straight line along one face and an arc along the other, as round a stair boxed in square: each face measured on what is
drawn along it, held as short pieces end to end. Plain geometry in paper mm, no drawing file and no AI (design:
architecture/design/bim-reader-job.md, "Walls curved on one face").
"""
from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import JOIN_M, STEADY_M, THICK_EXISTING_M, UNEVEN_PCT
from bim.reader.job.curved import LEAST_M, TURN_DEG, Arcs, beside, centres, turned, union
from bim.reader.job.faces import END_MM, ONE_LINE_MM, foot, one_line
from bim.reader.job.meets import meet

STEP_MM = 0.02                # how finely the depth between the two faces is followed along the wall
PIECE_M = 0.025               # how far the depth may run on in one piece; of a thin wall, by the share of it that the BIM model holds
SHORT_M = 1.5 * JOIN_M        # no piece is shorter: the BIM model takes no face of a join's length

Faces = tuple[Line, Line]


@dataclass(frozen=True)
class Boxed:
    """One wall: the traces it was found by, and its pieces, face a on the straight line, face b along the arc at the piece's average depth."""
    traces: tuple[str, ...]
    walls: tuple[Faces, ...]


@dataclass(frozen=True)
class _One:
    trace: str
    line: Line
    arcs: Arcs
    r: float
    span: tuple[float, float]                                 # along the line, from the first point of it


def boxed_in(traces: Mapping[str, Faces], lines: Sequence[Line], drawn: Sequence[Line], held: Sequence[Faces], scale: float) -> list[Boxed]:
    """`traces`: the two rough faces of each wall that neither two lines nor two arcs give. `lines`: the page's straight lines; `drawn`: those and its
    curves cut into short pieces; `held`: the faces of the walls measured so far, curved ones too. An arc is a wall's face only when it goes over smoothly
    into the face of a held wall at both its ends: a door's swing and the end of a bath do not."""
    if not traces:
        return []
    mm, found = 1000 / scale, []
    rounds = [Arcs(c, drawn, JOIN_M * mm) for c in centres(drawn, LEAST_M * mm)]
    for i, (a, b) in traces.items():
        near = [(off, one) for face, other in ((a, b), (b, a)) if (line := one_line(face, other, lines, scale))
                for arcs in rounds for r, off in beside(other, arcs) if _goes_on(arcs, r, other, held)
                and (one := _One(i, line, arcs, r, _along(line, face)))]
        if near:
            found.append(min(near, key=lambda n: n[0])[1])
    out, left = [], sorted(found, key=lambda o: o.span)
    while left:
        first = left.pop(0)
        mine = [first]
        for o in list(left):
            if o.arcs is first.arcs and abs(o.r - first.r) <= o.arcs.join and _same(o.line, first.line, o.arcs.join):
                at = _along(first.line, o.line)
                k = -1.0 if g.dot(g.sub(o.line[1], o.line[0]), g.sub(first.line[1], first.line[0])) < 0 else 1.0
                span = tuple(sorted(((at[0] if k > 0 else at[1]) + k * o.span[0], (at[0] if k > 0 else at[1]) + k * o.span[1])))
                mine.append(_One(o.trace, first.line, first.arcs, first.r, span))
                left.remove(o)
        for run in _runs(sorted(mine, key=lambda o: o.span)):
            if walls := _pieces(run, lines, held, mm):
                out.append(Boxed(tuple(i for i in traces if i in {o.trace for o in run}), walls))
    return out


def _runs(mine: Sequence[_One]) -> list[list[_One]]:
    """Traces end to end are one wall."""
    out: list[list[_One]] = []
    for o in mine:
        if out and o.span[0] - max(x.span[1] for x in out[-1]) <= END_MM:
            out[-1].append(o)
        else:
            out.append([o])
    return out


def _same(s: Line, t: Line, join: float) -> bool:
    return all(g.distance_to_line(p, t) <= join for p in s)


def _along(line: Line, other: Line) -> tuple[float, float]:
    """Where the other line's ends stand along this one."""
    n = g.length(line)
    a, b = sorted(g.dot(g.sub(p, line[0]), g.sub(line[1], line[0])) / n for p in other)
    return a, b


def _goes_on(arcs: Arcs, r: float, rough: Line, held: Sequence[Faces]) -> bool:
    """The arc drawn beside the rough face, followed to both its ends: each stands on a held wall's face that runs the same way there."""
    at = arcs.angle(g.midpoint(*rough))
    run = next(((s, t) for s, t in arcs.cover(r, at) if s <= 0.0 <= t), None)
    if run is None or run[1] - run[0] >= 2 * math.pi - END_MM / r:
        return False
    sides = [f for wall in held for f in wall]

    def smooth(angle: float) -> bool:
        p, along = arcs.point(r, at + angle), (-math.sin(at + angle), math.cos(at + angle))
        return any(g.distance_to_segment(p, f) <= END_MM and g.angle_between_deg(f, (p, (p[0] + along[0], p[1] + along[1]))) <= TURN_DEG for f in sides)
    return smooth(run[0]) and smooth(run[1])


def _pieces(run: Sequence[_One], lines: Sequence[Line], held: Sequence[Faces], mm: float) -> tuple[Faces, ...]:
    """The wall cut wherever its depth has changed by more than an uneven wall's may, each piece at the average depth of its own stretch and
    longer than a join. Where the arc is too far off to be a face, just short of the held wall it runs up to, the last piece runs on to it."""
    line, arcs, r = run[0].line, run[0].arcs, run[0].r
    n = g.length(line)
    u = ((line[1][0] - line[0][0]) / n, (line[1][1] - line[0][1]) / n)
    near, far = g.dot(g.sub(arcs.centre, line[0]), u), g.cross(u, g.sub(arcs.centre, line[0]))
    side = 1.0 if far > 0 else -1.0

    def on(s: float, t: float) -> Pt:
        return (line[0][0] + u[0] * s - u[1] * t, line[0][1] + u[1] * s + u[0] * t)

    def depth(s: float) -> float | None:
        """From the line to the near side of the circle."""
        h = r * r - (s - near) ** 2
        return abs(far) - math.sqrt(h) if h > 0 else None
    middle = (run[0].span[0] + max(o.span[1] for o in run)) / 2
    at = arcs.angle(on(middle, side * (depth(middle) or 0.0)))
    turns = next(((a, b) for a, b in arcs.cover(r, at, END_MM) if a <= 0.0 <= b), (0.0, 0.0))

    def both_drawn(s: float, t: float) -> bool:
        """From s to t along the line, the line and the arc are drawn, over holes no wider than a trace's end reach."""
        lo, hi = sorted((s, t))
        there = union(((p, q) for x in lines if _same(x, line, ONE_LINE_MM) for p, q in [_along(line, x)]), END_MM)
        if not any(p <= lo + END_MM and hi - END_MM <= q for p, q in there):
            return False
        d = depth(t)
        return d is not None and turns[0] - END_MM / r <= turned(arcs.angle(on(t, side * d)) - at) <= turns[1] + END_MM / r
    s0, s1 = (_to_the_next(s, way, line, held, both_drawn) for s, way in ((run[0].span[0], -1), (max(o.span[1] for o in run), 1)))
    steps = max(1, round((s1 - s0) / STEP_MM))
    out: list[list[tuple[float, float, float]]] = []
    for k in range(steps):
        a, b = (s0 + (s1 - s0) * (k + j) / steps for j in (0, 1))
        d = depth((a + b) / 2)
        if d is None or not THICK_EXISTING_M[0] * mm <= d <= THICK_EXISTING_M[1] * mm:
            continue
        goes_on = out and a - out[-1][-1][1] < STEP_MM
        if goes_on and (abs(d - out[-1][0][2]) <= max(STEADY_M * mm, min(PIECE_M * mm, out[-1][0][2] * UNEVEN_PCT / 100)) or a - out[-1][0][0] <= SHORT_M * mm):
            out[-1].append((a, b, d))
        else:
            out.append([(a, b, d)])
    if len(out) > 1 and out[-1][-1][1] - out[-1][0][0] <= SHORT_M * mm and out[-1][0][0] - out[-2][-1][1] < STEP_MM:      # a last scrap goes with the piece before it
        last = out.pop()
        out[-1] += last
    walls = []
    for i, piece in enumerate(out):
        a, b, d = piece[0][0], piece[-1][1], side * sum(p[2] for p in piece) / len(piece)
        a, b = s0 if i == 0 and a - s0 <= END_MM else a, s1 if i == len(out) - 1 and s1 - b <= END_MM else b
        if b - a > JOIN_M * mm:
            walls.append(((on(a, 0.0), on(b, 0.0)), (on(a, d), on(b, d))))
    return tuple(walls)


def _to_the_next(s: float, way: int, line: Line, held: Sequence[Faces], both_drawn: Callable[[float, float], bool]) -> float:
    """The wall's end moved to the nearest held wall it runs up to, as far as both its faces are drawn: to the further of the two corners of that wall's
    end, so that no slit is left, or to its side."""
    found = []
    for wall in held:
        for k in (0, 1):
            other = min((0, 1), key=lambda j: math.dist(wall[1][j], wall[0][k]))
            cap = (wall[0][k], wall[1][other])
            if min(g.distance_to_line(p, line) for p in cap) <= END_MM:
                at = sorted((_place(line, p) for p in cap), key=lambda x: x * way)
                found.append((at[0], at[1]))
        for f in wall:
            if g.angle_between_deg(f, line) > 90 - TURN_DEG:
                p = meet(line, f)
                if g.distance_to_segment(p, f) <= END_MM:
                    found.append((_place(line, p),) * 2)
    ahead = [(near, far) for near, far in found if abs(near - s) <= END_MM and abs(far - s) <= END_MM or (near - s) * way > 0 and both_drawn(s, near)]
    return min(ahead, key=lambda x: abs(x[0] - s))[1] if ahead else s


def _place(line: Line, p: Pt) -> float:
    q = foot(p, line)
    return g.dot(g.sub(q, line[0]), g.sub(line[1], line[0])) / g.length(line)


__all__ = ["Boxed", "boxed_in"]
