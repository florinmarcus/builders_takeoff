"""What stands beside, under or along what, by place and not by id (design: architecture/design/quantities.md, "By place"). Metres; reads the BIM model only."""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from itertools import pairwise

from bim.bimmodel import BimModel, Opening, Room, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel import rules

BESIDE_M = 0.3                            # how far off a wall's face the room a hole opens to may start
SAME_PLACE_M, CORNERS = 0.025, 4          # two storeys are laid over each other when this many corners of their outside walls agree this well
UNDER_M2 = 0.05                           # two outlines that share less only touch
BANDS_MM = (0, 60, 120, 200, 280)                             # inside walls grouped by drawn thickness, finishes included
ROOF_M = 1.0                              # a storey this much smaller than the one below, both ways, may stand inside the roof
IN_M = 0.03                               # this far in from a wall, a hole that runs along it has begun
STEP_M = 0.25                             # an outside wall is looked at this often along its length: does the storey above stand over it?
ACROSS_M = (0.05, -0.05, 0.15, -0.15, 0.3, -0.3)          # and this far to each side: the storey above may be set back or stand out a little
BARE = ("open", "assumed")                # a side with nothing drawn on it: no skirting


def wall_group(thick: float) -> str:
    """The group of the list an inside wall stands in, by its thickness in metres."""
    lo, hi = next(x for x in pairwise((*BANDS_MM, 1e9)) if x[0] <= round(thick * 1000, 6) < x[1])
    return f"{lo} mm thick and over" if hi == 1e9 else f"{lo} to {hi} mm thick" if lo else f"under {hi} mm thick"


def rooms_near(m: BimModel, st: str, at: Sequence[float], reach: float) -> tuple[str, ...]:
    """The rooms a place stands in, or within `reach` of."""
    return tuple(r.id for r in m.rooms.values() if r.storey == st and (
        g.point_in(tuple(at), r.points) or any(g.distance_to_segment(tuple(at), (e.start, e.end)) <= reach for loop in r.loops for e in loop)))


def faced(m: BimModel, w: Wall, lo: float, hi: float) -> dict[str, float]:
    """The rooms a hole in a wall opens to, `lo` to `hi` along it, and how much of each room's skirting it takes: on each way out of the wall the
    nearest side it meets, whatever wall that side runs along. One room on both ways loses it twice."""
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    out: dict[str, float] = {}
    for n in ((-u[1], u[0]), (u[1], -u[0])):
        met = []                                              # (how far out, from, to, room, whether skirting runs there)
        for r in (r for r in m.rooms.values() if r.storey == w.storey):
            for e in (e for loop in r.loops for e in loop):
                a, b = sorted(g.dot(g.sub(p, w.start), u) for p in (e.start, e.end))
                a, b, off = max(a, lo), min(b, hi), g.dot(g.sub(g.midpoint(e.start, e.end), w.start), n)
                if b - a < 0.01 or abs(g.dot(g.sub(e.end, e.start), n)) > 0.05 * g.length((e.start, e.end)) or not 0 <= off <= w.thickness / 2 + BESIDE_M:
                    continue
                s = (a + b) / 2
                if g.point_in(tuple(w.start[i] + u[i] * s + n[i] * (off + 0.005) for i in (0, 1)), r.points):       # the room begins there, and does not end
                    met.append((off, a, b, r.id, e.kind not in BARE))
        met.sort()
        took: dict[tuple[str, bool], float] = {}
        for a, b in pairwise(sorted({lo, hi, *(x for y in met for x in y[1:3])})):
            first = next((x for x in met if x[1] <= a and b <= x[2]), None)
            if first:
                took[first[3:]] = took.get(first[3:], 0.0) + b - a
        if took:                                              # a door is placed to a few centimetres: what runs past the room's corner is still its hole
            most = max(took, key=lambda k: took[k])
            took[most] += hi - lo - sum(took.values())
        for (room, skirting), long in took.items():
            out[room] = out.get(room, 0.0) + long * skirting
    return out


def doorway(m: BimModel, o: Opening) -> dict[str, float]:
    """`faced`, of an opening held. With no width known it is looked for round its place."""
    wide = o.width.number
    return faced(m, m.walls[o.wall], *((o.offset.number, o.offset.number + wide) if wide else (o.offset.number - 0.1, o.offset.number + 0.1)))


def middle(m: BimModel, o: Opening) -> tuple[float, float]:
    """Where an opening held stands."""
    w = m.walls[o.wall]
    t = (o.offset.number + (o.width.number or 0.0) / 2) / w.length
    return tuple(p + (q - p) * t for p, q in zip(w.start, w.end, strict=True))


def under(m: BimModel, shift: tuple[float, float] | None, low: str, r: Room | None = None, at: Sequence[float] | None = None) -> tuple[str, ...]:
    """The rooms of the storey below that a room, or a place, stands over."""
    if shift is None or (r is None and at is None):
        return ()
    below = [x for x in m.rooms.values() if x.storey == low]
    if at is not None:
        return tuple(x.id for x in below if g.point_in((at[0] + shift[0], at[1] + shift[1]), x.points))
    moved = [[(p[0] + shift[0], p[1] + shift[1]) for p in loop] for loop in r.points]
    return tuple(x.id for x in below if g.shared_area(moved, x.points) > UNDER_M2)


def shift_down(m: BimModel, st: str, low: str) -> tuple[float, float] | None:
    """What to add to a place on one storey's plan to stand on the same place of the storey below: the move that lays most corners of the outside
    walls on each other. None: too few agree, or two moves do as well."""
    return lay(*([p for w in m.walls.values() if w.storey == s and w.external for face in (w.face_a, w.face_b) for p in face] for s in (st, low)))


def lay(upper: Iterable[Sequence[float]], lower: Iterable[Sequence[float]]) -> tuple[float, float] | None:
    """`shift_down`, of the corners of two storeys' outside walls."""
    a, b = (list(dict.fromkeys((round(x, 3), round(y, 3)) for x, y in of)) for of in (upper, lower))
    cells: dict[tuple[int, int], list] = {}
    for p in a:
        for q in b:
            d = g.sub(q, p)
            cells.setdefault((round(d[0] / SAME_PLACE_M), round(d[1] / SAME_PLACE_M)), []).append((p, d))

    def near(c: tuple[int, int]) -> list:
        return [x for i in (-1, 0, 1) for j in (-1, 0, 1) for x in cells.get((c[0] + i, c[1] + j), ())]
    count = {c: len({p for p, _ in near(c)}) for c in cells}
    best = max(count, key=lambda c: (count[c], len(cells[c])), default=None)
    if best is None or count[best] < CORNERS or any(n == count[best] and max(abs(c[0] - best[0]), abs(c[1] - best[1])) > 3 for c, n in count.items()):
        return None
    moves = [d for _, d in near(best)]
    return sum(d[0] for d in moves) / len(moves), sum(d[1] for d in moves) / len(moves)


def bare(face: Sequence[Sequence[float]], over: Sequence[Sequence[Sequence[tuple[float, float]]]], sliver: float) -> list[tuple[float, float]]:
    """The stretches of a wall's face, from where to where along it, with none of the outlines `over` them: those of the storey above, laid over this one. One no longer than `sliver` is a corner's."""
    a, b = face
    long = math.dist(a, b)
    u = (b[0] - a[0]) / long, (b[1] - a[1]) / long

    def under_one(t: float) -> bool:
        return any(g.point_in((a[0] + u[0] * t - u[1] * n, a[1] + u[1] * t + u[0] * n), loops) for n in ACROSS_M for loops in over)

    def edge(lo: float, hi: float) -> float:
        was = under_one(lo)
        while hi - lo > 0.0001:
            lo, hi = ((lo + hi) / 2, hi) if under_one((lo + hi) / 2) is was else (lo, (lo + hi) / 2)
        return (lo + hi) / 2
    many = max(2, math.ceil(long / STEP_M))
    at = [long * (k + 0.5) / many for k in range(many)]
    marks = [0.0, *(edge(x, y) for x, y in pairwise(at) if under_one(x) is not under_one(y)), long]
    first = under_one(at[0])
    return [(x, y) for n, (x, y) in enumerate(pairwise(marks)) if (first is (n % 2 == 1)) and y - x > sliver]


def smaller_both_ways(m: BimModel, st: str, low: str) -> bool:
    """Whether a storey is smaller than the one below by over `ROOF_M` both along that one's longest outside wall and across it, over the outside faces.
    The two plans need not be laid on each other. A storey set back one way only is not (W1.400)."""
    here, below = ([w for w in m.walls.values() if w.storey == s and w.external] for s in (st, low))
    if not here or not below:
        return False
    w = max(below, key=lambda x: x.length)
    u = g.sub(w.end, w.start)
    u = u[0] / w.length, u[1] / w.length

    def size(walls: list, way: tuple[float, float]) -> float:
        at = [g.dot(p, way) for x in walls for face in (x.face_a, x.face_b) for p in face]
        return max(at) - min(at)
    return all(size(below, way) - size(here, way) > ROOF_M + rules.EPS for way in (u, (-u[1], u[0])))


def along_holes(m: BimModel, r: Room, holes: Iterable[str]) -> float:
    """How much of the room's walls runs along holes in its floor."""
    found = 0.0
    for e in (e for loop in r.loops for e in loop if e.kind not in BARE):
        long, d = g.length((e.start, e.end)), g.sub(e.end, e.start)
        u = d[0] / long, d[1] / long
        for ring in (m.holes[i].outline for i in holes):
            marks = sorted({0.0, long, *(min(long, max(0.0, g.dot(g.sub(p, e.start), u))) for p in ring)})
            for a, b in pairwise(marks):
                at = e.start[0] + u[0] * (a + b) / 2, e.start[1] + u[1] * (a + b) / 2
                found += (b - a) * any(g.point_in((at[0] - u[1] * w, at[1] + u[0] * w), [ring]) for w in (IN_M, -IN_M))
    return found


__all__ = ["BARE", "along_holes", "bare", "doorway", "faced", "lay", "middle", "rooms_near", "shift_down", "smaller_both_ways", "under", "wall_group"]
