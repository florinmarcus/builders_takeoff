"""A gap at a wall's end that the AI calls "already closed" while it still stands open. Plain geometry in metres, no drawing and no AI
(design: architecture/design/bim-reader-job.md, "Gaps left open").
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.regions import Region, region_at
from bim.bimmodel.rules import JOIN_M
from bim.reader.job.open_lines import BESIDE_M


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


__all__ = ["left_open"]
