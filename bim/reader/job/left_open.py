"""A gap at a wall's end that the AI calls "already closed" while it still stands open. Plain geometry in metres, no drawing and no AI
(design: architecture/design/bim-reader-job.md, "Gaps left open").
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.regions import Region, region_at
from bim.bimmodel.rules import JOIN_M, TYPE_THICK_M
from bim.reader.job.meets import is_none
from bim.reader.job.open_lines import BESIDE_M

Faces = tuple[Line, Line]


def left_open(gap: tuple[Pt, Pt | None], regions: Sequence[Region], solids: Sequence[Sequence[Pt]]) -> tuple[int, ...] | None:
    """`gap`: from the wall's end to the next wall straight ahead (None: nothing there); `solids`: the bodies held, walls and piers.
    None where something held closes the gap: a body fills it, or an edge runs along it. Else the places, in the list, of the spaces
    that run through it: the same space stands on both sides of the gap's line. An empty tuple: it is open outside every space."""
    a, b = gap
    if b is None:                                              # nothing ahead: the spaces the end itself stands in
        at = tuple(i for i, r in enumerate(regions) if g.point_in(a, r.points) or any(
            e.kind == "end" and g.distance_to_segment(a, (e.start, e.end)) <= JOIN_M for loop in r.loops for e in loop))
        return at or (None if any(_deep(a, s) for s in solids) else ())
    n = math.dist(a, b)
    if n <= 0:
        return None
    u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    sides = [(e.start, e.end) for r in regions for loop in r.loops for e in loop]
    sides += [side for s in solids for side in _sides(s)]
    cuts = sorted({0.0, n, *(math.dist(a, x) for s in sides if (x := g.crossing_point((a, b), s)))})
    through, is_open = set(), False
    for t0, t1 in pairwise(cuts):
        m = (a[0] + u[0] * (t0 + t1) / 2, a[1] + u[1] * (t0 + t1) / 2)
        if t1 - t0 <= JOIN_M or any(g.point_in(m, [s]) for s in solids):       # the BIM model calls so short a stretch a join
            continue
        left, right = (region_at(regions, (m[0] - u[1] * d, m[1] + u[0] * d)) for d in (BESIDE_M, -BESIDE_M))
        if left is right:
            is_open = True
            if left is not None:
                through.add(next(i for i, r in enumerate(regions) if r is left))
    return tuple(sorted(through)) if is_open else None


def _sides(body: Sequence[Pt]) -> list[Line]:
    return [(p, body[(k + 1) % len(body)]) for k, p in enumerate(body)]


def _deep(p: Pt, body: Sequence[Pt]) -> bool:
    """In the body, not at its side: the end was run on since, or a pier stands round it."""
    return g.point_in(p, [body]) and min(g.distance_to_segment(p, s) for s in _sides(body)) > JOIN_M


def end_at(place: Pt, walls: Mapping[str, Faces], reach: float) -> tuple[str, int, Line] | None:
    """The held wall's end at a gap seen before the ends were cut to fit: the wall, which end of it, and the line across it there. None when no end is left
    within the wall's thickness, and `reach`, of the place."""
    found = []
    for i, (a, b) in walls.items():
        b = b if _same_way(a, b) else b[::-1]
        found += [(math.dist(g.midpoint(a[k], b[k]), place), i, k, (a[k], b[k])) for k in (0, 1)
                  if math.dist(g.midpoint(a[k], b[k]), place) <= g.distance_to_line(b[0], a) + reach]
    return min(found)[1:] if found else None


def refused_at(wall: Faces, at: int, refused: Mapping[str, Faces], reach: float) -> str | None:
    """The refused wall that touches a held wall at its end `at` (0 or 1), or comes within `reach` of it: what most likely stands there. Its end is
    its last stretch, as long as it is thick. The nearest, by where the AI or the finder put its faces."""
    a, b = wall if _same_way(*wall) else (wall[0], wall[1][::-1])
    thick = g.distance_to_line(b[0], a)
    ends = [(f[at], _back(f, at, thick)) for f in (a, b)]
    stretch = (*ends[0], *reversed(ends[1]))
    near = {i: _apart(stretch, (*c, *(reversed(d) if _same_way(c, d) else d))) for i, (c, d) in refused.items()}
    return min((i for i in near if near[i] <= reach), key=lambda i: (near[i], -g.length(refused[i][0])), default=None)


def thicker(wall: Faces, held: Sequence[Faces]) -> bool:
    """A refused wall that lies in held ones is the whole wall round a held core, by more than one drawn line; else it is a held wall seen twice.
    One of no length is round nothing (W1.553)."""
    if is_none(wall):
        return False
    a, b = wall if _same_way(*wall) else (wall[0], wall[1][::-1])
    middle = g.midpoint(g.midpoint(a[0], b[0]), g.midpoint(a[1], b[1]))
    round_ = [g.distance_to_line(d[0], c) for c, d in held if g.point_in(middle, [(*c, *(reversed(d) if _same_way(c, d) else d))])]
    return bool(round_) and g.distance_to_line(b[0], a) > max(round_) + TYPE_THICK_M


def _back(face: Line, at: int, by: float) -> Pt:
    p, q = face[at], face[1 - at]
    k = min(1.0, by / g.length(face))
    return p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k


def in_a_corner(end: Line, others: Sequence[Sequence[Pt]]) -> bool:
    """One other held body lies along the wall's whole end: they meet, face to face, and nothing stands open."""
    return any(all(g.point_in(p, [body]) or min(g.distance_to_segment(p, s) for s in _sides(body)) <= JOIN_M for p in end) for body in others)


def _same_way(a: Line, b: Line) -> bool:
    return g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) > 0


def _apart(body: Sequence[Pt], other: Sequence[Pt]) -> float:
    if any(g.point_in(p, [y]) for x, y in ((body, other), (other, body)) for p in x):
        return 0.0
    return min(g.segment_distance(s, t) for s in _sides(body) for t in _sides(other))


__all__ = ["end_at", "in_a_corner", "left_open", "refused_at", "thicker"]
