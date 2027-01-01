"""Where a window or an outside door may stand in a held wall: every stretch from jamb to jamb. Plain geometry in metres; the AI then says of each
stretch, by id, what it is, and code makes one opening of what stands together (design: architecture/design/reader-windows.md, "Windows and outside doors").
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.doors import Host

SQUARE_DEG = 30.0             # a jamb may be splayed by this much; a hatch leans more
PIECE_M = 0.025               # a shorter line is a piece of a curve or a hatch
TOGETHER_M = 0.06             # lines this near each other along the wall are one jamb: a rebate, a closer
ACROSS = 0.5                  # a jamb covers at least this part of the wall's thickness: a frame, a mullion or one leaf does not
PAST_M = 0.15                 # a line that runs this far past both faces is a grid or a dimension line
NARROW_M = 0.25               # no opening is narrower, and no wall between two: a sliver (a closer, a post) is no place and nobody says what it is
OVER = 0.5                    # two walls' stretches that lie over each other by more than this part of the shorter are one place


@dataclass(frozen=True)
class Place:
    """A stretch of a held wall, metres along its axis."""
    wall: str
    start: float
    end: float

    @property
    def width(self) -> float:
        return self.end - self.start


def places(walls: Sequence[Host], drawn: Sequence[Line]) -> list[Place]:
    """Every stretch between two jambs, wall by wall and along each, the solid ones too. A stretch that lies over one of a longer wall is left out."""
    out: list[Place] = []
    hosts = {w.id: w for w in walls}
    for w in sorted(walls, key=lambda w: -g.length(w.axis)):
        at = jambs(w, drawn)
        for a, b in pairwise(at):
            p = Place(w.id, a, b)
            if p.width >= NARROW_M and not any(_over(p, w, o, hosts[o.wall]) for o in out if o.wall != w.id):
                out.append(p)
    order = {w.id: n for n, w in enumerate(walls)}
    return sorted(out, key=lambda p: (order[p.wall], p.start))


def jambs(w: Host, drawn: Sequence[Line]) -> list[float]:
    """Where a line stands across the wall, metres along its axis, its two ends among them."""
    return [j[0] for j in _jambs(w, drawn)]


def widths(p: Place, w: Host, drawn: Sequence[Line]) -> tuple[float, float]:
    """The least and the most this opening may be wide as drawn: a splayed jamb is wider on one face, and the slivers beside it may be part of it."""
    at = _jambs(w, drawn)
    a = min(at, key=lambda j: abs(j[0] - p.start))
    b = min(at, key=lambda j: abs(j[0] - p.end))
    first = min(j[1] for j in at if a[0] - NARROW_M < j[0] <= a[0])
    last = max(j[2] for j in at if b[0] <= j[0] < b[0] + NARROW_M)
    return max(0.0, b[1] - a[2]), last - first


def _jambs(w: Host, drawn: Sequence[Line]) -> list[tuple[float, float, float]]:
    """Each jamb: where it stands, and from where to where its lines run along the wall."""
    axis = w.axis
    n, half = g.length(axis), g.distance_to_line(w.face_a[0], w.face_b) / 2
    ux, uy = (axis[1][0] - axis[0][0]) / n, (axis[1][1] - axis[0][1]) / n
    cross: list[tuple[float, float, float, float, float]] = []
    for p, q in drawn:
        if math.dist(p, q) < PIECE_M:
            continue
        (a, u), (b, v) = [((s[0] - axis[0][0]) * ux + (s[1] - axis[0][1]) * uy, (s[1] - axis[0][1]) * ux - (s[0] - axis[0][0]) * uy) for s in (p, q)]
        if max(a, b) < -TOGETHER_M or min(a, b) > n + TOGETHER_M or abs(b - a) > math.tan(math.radians(SQUARE_DEG)) * abs(v - u):
            continue
        lo, hi = sorted((u, v))
        if lo < -half - PAST_M and hi > half + PAST_M:
            continue
        lo, hi = max(lo, -half), min(hi, half)
        if hi - lo >= PIECE_M:
            cross.append(((a + b) / 2, lo, hi, min(a, b), max(a, b)))
    cross.sort()
    out = [(0.0, 0.0, 0.0)]
    for i, (at, *_) in enumerate(cross):
        here = []
        for c in cross[i:]:
            if c[0] - at > TOGETHER_M:
                break
            here.append(c)
        share = _length([(c[1], c[2]) for c in here]) / (2 * half)
        if share >= ACROSS:
            mid = max(here, key=lambda c: c[2] - c[1])[0]
            if TOGETHER_M < mid < n - TOGETHER_M and mid - out[-1][0] > 1e-6:
                out.append((mid, min(c[3] for c in here), max(c[4] for c in here)))
    return [*out, (n, n, n)]


def joined(kinds: Mapping[str, str], where: Mapping[str, Place]) -> list[tuple[str, tuple[str, ...], Place]]:
    """The openings: places of one kind that no wall parts, a sliver at most, are one. Each with its kind, the ids it is made of, and its whole stretch.
    A sliver may still be a pier: the tags tell (opening_tags.apart)."""
    out: list[tuple[str, tuple[str, ...], Place]] = []
    for i in sorted(kinds, key=lambda i: (where[i].wall, where[i].start)):
        p = where[i]
        if out and out[-1][0] == kinds[i] and out[-1][2].wall == p.wall and p.start - out[-1][2].end < NARROW_M:
            kind, ids, q = out[-1]
            out[-1] = (kind, (*ids, i), Place(p.wall, q.start, p.end))
        else:
            out.append((kinds[i], (i,), p))
    return out


def strip(ids: Sequence[str], where: Mapping[str, Place]) -> float:
    """The widest sliver between the places an opening is made of, metres: a post, or a pier between two."""
    return max((where[b].start - where[a].end for a, b in pairwise(ids)), default=0.0)


def beside(p: Pt, w: Host, at: Place) -> tuple[float, float]:
    """How far a point is past the stretch along its wall (0: beside it), and how far off the wall's body (0: in it)."""
    (a, b), n = w.axis, g.length(w.axis)
    along = g.dot(g.sub(p, a), g.sub(b, a)) / n
    off = abs(g.cross(g.sub(b, a), g.sub(p, a))) / n - g.distance_to_line(w.face_a[0], w.face_b) / 2
    return max(at.start - along, along - at.end, 0.0), max(off, 0.0)


def _over(p: Place, w: Host, o: Place, v: Host) -> bool:
    """The middle line of the shorter one lies in the body of the other over most of its length."""
    if p.width > o.width:
        p, w, o, v = o, v, p, w
    (a, b), n = w.axis, g.length(w.axis)
    looks = [(p.start + p.width * (i + 0.5) / 10) / n for i in range(10)]
    return sum(beside((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), v, o) == (0.0, 0.0) for t in looks) > OVER * len(looks)


def _length(spans: Sequence[tuple[float, float]]) -> float:
    whole, end = 0.0, -math.inf
    for a, b in sorted(spans):
        whole += max(0.0, b - max(a, end))
        end = max(end, b)
    return whole


__all__ = ["Place", "beside", "jambs", "joined", "places", "strip", "widths"]
