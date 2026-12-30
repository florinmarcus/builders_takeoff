"""An outline as the BIM model takes it: its sides meet at their ends only (design: architecture/design/stair-holes.md, "One plain outline"). Plain geometry in metres; what it is the
outline of is the caller's. Standard library only."""
from __future__ import annotations

import math
from collections.abc import Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt

NEAR_M = 0.005               # nearer than this is one place: no floor lies in a neck so narrow
LEAST_M2 = 0.01              # what is left of a spur, and no place of its own

Ring = tuple[Pt, ...]


def simple(ring: Sequence[Pt], near: float = NEAR_M, least: float = LEAST_M2) -> list[Ring]:
    """The outline parted wherever it comes back to itself, the largest part first. A spur, out and back, leaves nothing; two places that meet in a point are two."""
    out: list[Ring] = []
    todo = [tuple(ring)]
    while todo:
        r = _apart(todo.pop(), near)
        if len(r) < 3:
            continue
        if (at := _touch(r, near)) is None:
            if g.shoelace_area(list(r)) >= least:
                out.append(r)
            continue
        i, j, p = at                                                # sides i and j come together at p: one way round between them, and the other
        todo += [(p, *r[i + 1:j + 1]), (p, *r[j + 1:], *r[:i + 1])]
    return sorted(out, key=lambda r: -g.shoelace_area(list(r)))


def _apart(r: Ring, near: float) -> Ring:
    """No corner in the same place as the one before it."""
    out: list[Pt] = []
    for p in r:
        if not out or math.dist(p, out[-1]) > near:
            out.append(p)
    while len(out) > 1 and math.dist(out[0], out[-1]) <= near:
        out.pop()
    return tuple(out)


def _touch(r: Ring, near: float) -> tuple[int, int, Pt] | None:
    """The first two sides, not neighbours, that come together, and where."""
    n = len(r)
    sides = [(r[i], r[(i + 1) % n]) for i in range(n)]
    for i, s in enumerate(sides):
        for j in range(i + 2, n - (i == 0)):
            t = sides[j]
            if g.segment_distance(s, t) <= near:
                return i, j, g.crossing_point(s, t) or min(((g.distance_to_segment(p, o), p) for p, o in ((s[0], t), (s[1], t), (t[0], s), (t[1], s))))[1]
    return None


__all__ = ["simple"]
