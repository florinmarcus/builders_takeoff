"""The ring of the outside walls by their bodies (design: architecture/design/bim-model-inside.md, "A ring by the walls' bodies").

Asked only where `rules.walls_close` refuses. It reads a drawing as a person does: walls that touch and go round shut a space,
also where one middle line steps to the next. It accepts nothing with a gap in it, and nothing that stands out of the ring.
Pure code, standard library.
"""
from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Edge, Line, Pt, Wall
from bim.bimmodel.regions import (
    REACH_M,
    Region,
    body_of,
    empty_regions,
    outside_edges,
)
from bim.bimmodel.rules import EPS, JOIN_M

TOUCH_M = 0.050              # two walls of a ring touch over at least this much: more than a corner point
NIB_M = 0.050                # a wall may stand out of the ring by this much, no more
CRUMB_M = 0.001              # a shorter piece of the way round comes from how joins are closed, and is no side
SHOWN_M = 0.030              # so much of the way round may lie on an inside wall that stands in a corner
BESIDE_M2 = 1.0              # a second shut space this large is asked about; a smaller one goes with the house
BESIDE_SHARE = 0.10          # one larger than this part of the house: nobody can say which is the house


@dataclass(frozen=True)
class Beside:
    """A shut space beside the house, such as an open porch: held as outside. `walls`: the outside walls round it alone."""
    area: float
    at: Pt
    walls: tuple[str, ...]
    outline: tuple[tuple[Pt, ...], ...]   # its corners, loop by loop


@dataclass(frozen=True)
class BodyRing:
    """The way round the house. `edges`: along the outer faces, in order, each with its outside wall. `inside`: the length round the space
    within. `joins`: each place on the way round where one wall goes over into the next and no two of their ends meet, so that it is the bodies that join
    there. `left_out`: outside walls that are no part of the ring; `corners`: inside walls that stand in a corner of it.
    `runs_in`: the outside walls of the ring that run on into the house past it, each with how far: that stretch is an inside wall's, and in no length here.
    `inner`: along the space within, each side with its outside wall, without those stretches: together `inside`."""
    edges: tuple[Edge, ...]
    inside: float
    space: float
    joins: tuple[Pt, ...] = ()
    beside: tuple[Beside, ...] = ()
    left_out: tuple[str, ...] = ()
    corners: tuple[str, ...] = ()
    runs_in: tuple[tuple[str, float], ...] = ()
    inner: tuple[Edge, ...] = ()

    @property
    def outer(self) -> float:
        return sum(math.dist(e.start, e.end) for e in self.edges)

    @property
    def middle(self) -> float:
        return (self.outer + self.inside) / 2

    @property
    def area(self) -> float:
        """Along the middle of the walls, as near as a mean of outside and inside gives it."""
        return (g.shoelace_area([e.start for e in self.edges]) + self.space) / 2


@dataclass(frozen=True)
class _Shut:
    """What the bodies shut: the space that is the house, the ways round from outside, and the outside walls that are still in the ring."""
    house: Region
    ways: list[tuple[Edge, ...]]
    walls: list[Wall]
    beside: tuple[Beside, ...]
    left_out: tuple[str, ...]


def body_ring(walls: Sequence[Wall], inside: Sequence[Wall]) -> BodyRing | str:
    """The ring, or in a few words why there is none. `inside`: the inside walls of the floor."""
    now, stubs = _met(list(walls), inside)
    shut = _house(now, stubs)
    if isinstance(shut, str):
        return shut
    names, house = {x.id for x in stubs}, shut.house
    runs_in = _runs_in(shut)
    if isinstance(runs_in, str):
        return runs_in
    if any(_along(shut.ways, i) > SHOWN_M + EPS for i in names):
        return "an inside wall stands where an outside wall should be"
    if fault := _only_a_point([*shut.walls, *stubs], (shut.ways[0], house.loops[0])):
        return fault
    within = sum(math.dist(e.start, e.end) for e in house.loops[0]) - 2 * sum(m for _, m in runs_in)
    edges = _plain(_owned(shut.ways[0], names))
    joins, corners = _joins(edges, {w.id: w for w in walls}), tuple(dict.fromkeys(x.id for x in stubs))
    return BodyRing(tuple(edges), within, house.area, joins, shut.beside, shut.left_out, corners, runs_in,
                    tuple(_inner(_owned(house.loops[0], names), {w.id: w for w in shut.walls}, runs_in, shut.house.loops)))


def _house(now: list[Wall], stubs: Sequence[Wall]) -> _Shut | str:
    """The largest space shut. A second one of BESIDE_M2 or more is beside the house, and goes with the walls round it alone; a smaller one is a
    pocket of the house, and the walls that part it off are in no ring. Each time a wall goes the spaces are found again."""
    beside: list[Beside] = []
    left_out: list[str] = []
    while True:
        solids = [*now, *stubs]
        spaces = sorted(empty_regions(solids), key=lambda r: r.area, reverse=True)
        if not spaces:
            return "they shut no space"
        house, rest = spaces[0], spaces[1:]
        if rest and rest[0].area > BESIDE_SHARE * house.area:
            return f"they shut two spaces, {house.area:.0f} and {rest[0].area:.0f} m2: which is the house?"
        ways = outside_edges(solids)
        out = {w.id: _along(ways, w.id) for w in now}
        gone: set[str] = set()
        for r in rest:
            on, home = _walls(r), _walls(house)
            if r.area >= BESIDE_M2:
                alone = {i for i in on - home if i in out}
                at = g.area_where([r.points], all)[1] or r.points[0][0]
                beside.append(Beside(r.area, at, tuple(sorted(alone)), tuple(map(tuple, r.points))))
                gone |= alone
            else:
                gone |= {i for i in on & home if i in out and out[i] <= JOIN_M}
        if not gone:
            break
        now = [w for w in now if w.id not in gone]
        left_out += sorted(gone)
    if len(ways) != 1 or len(house.loops) != 1:
        return "an outside wall stands apart from the others"
    if any(r.area >= BESIDE_M2 for r in rest):
        return "a shut space beside the house could not be told from it"
    return _Shut(house, ways, now, tuple(beside), tuple(left_out))


def _runs_in(shut: _Shut) -> tuple[tuple[str, float], ...] | str:
    """How far walls of the ring run on into the house past a corner of it: that stretch is an inside wall's. Or which wall stands out of the ring."""
    out = []
    for w in shut.walls:
        if _both_sides(w, shut.ways) > NIB_M:
            return f"{w.id} stands out of the ring"
        if (in_house := _both_sides(w, shut.house.loops)) > NIB_M:
            if _along(shut.ways, w.id) <= JOIN_M:
                return f"{w.id} stands in the house"
            out.append((w.id, in_house))
    return tuple(out)


def _inner(edges: Sequence[Edge], walls: Mapping[str, Wall], runs_in: Sequence[tuple[str, float]], loops: Sequence[Sequence[Edge]]) -> Iterator[Edge]:
    """The way round the space within, and of a wall that runs on into it only what has the space on one side."""
    cuts = {i: _stretches(walls[i], loops) for i, _ in runs_in}
    for e in edges:
        if e.id not in cuts or e.kind != "wall":
            yield e
            continue
        a, b = (_at(walls[e.id], p) for p in (e.start, e.end))
        stops = [a, *sorted((min(max(t, min(a, b)), max(a, b)) for s in cuts[e.id] for t in s), reverse=a > b), b]
        for s, t in zip(stops[::2], stops[1::2], strict=True):
            if s != t:
                p, q = (tuple(u + (v - u) * (x - a) / (b - a) for u, v in zip(e.start, e.end, strict=True)) for x in (s, t))
                yield replace(e, start=p, end=q)


def by_side(loop: Sequence[Edge]) -> dict[str, float]:
    """Of each wall, how much of this way round is its own: its face; and the end of a wall beside it that goes on in the line of that face, as where one
    wall stops at the side of the next. An end that goes on from no face is a step, and stays with the wall that makes it. Together: the whole way."""
    out: dict[str, float] = {}
    for e, own in zip(loop, sides(loop), strict=True):
        out[own] = out.get(own, 0.0) + math.dist(e.start, e.end)
    return out


def sides(loop: Sequence[Edge]) -> list[str]:
    """The wall whose side each piece of this way round is a part of (`by_side`)."""
    out = []
    for n, e in enumerate(loop):
        beside = (loop[n - 1], loop[(n + 1) % len(loop)])
        out.append(e.id if e.kind == "wall" else next((x.id for x in beside if x.kind == "wall" and x.id != e.id and _in_line(x, e)), e.id))
    return out


def _in_line(a: Edge, b: Edge) -> bool:
    d, e = g.sub(a.end, a.start), g.sub(b.end, b.start)
    return abs(g.cross(d, e)) <= 0.05 * math.hypot(*d) * math.hypot(*e) and g.dot(d, e) > 0             # about 3 degrees


def _only_a_point(walls: Sequence[Wall], loops: Sequence[Sequence[Edge]]) -> str | None:
    """Two neighbours on the way round that touch neither over a length nor through a third one."""
    by = {w.id: w for w in walls}
    for loop in loops:
        ids = [e.id for e in loop]
        for i, j in sorted({tuple(sorted((a, b))) for a, b in zip(ids, ids[1:] + ids[:1], strict=True) if a != b}):
            if not (_touch(by[i], by[j]) or any(_touch(by[i], by[k]) and _touch(by[k], by[j]) for k in by if k not in (i, j))):
                return f"{i} and {j} touch at a point only"
    return None


def _owned(edges: Sequence[Edge], stubs: set[str]) -> list[Edge]:
    """What shows of an inside wall in a corner goes with the outside wall before it."""
    first = next(n for n, e in enumerate(edges) if e.id not in stubs)
    out: list[Edge] = []
    for e in (*edges[first:], *edges[:first]):
        out.append(e if e.id not in stubs else replace(e, id=out[-1].id, kind="end", face=None))
    return out


def _joins(edges: Sequence[Edge], walls: Mapping[str, Wall]) -> tuple[Pt, ...]:
    """By the walls as held: a wall that was run on to the next one is such a place too."""
    def meet(a: Wall, b: Wall) -> bool:
        return any(math.dist(p, q) <= JOIN_M + EPS for p in (a.start, a.end) for q in (b.start, b.end))
    pairs = zip([edges[-1], *edges[:-1]], edges, strict=True)
    return tuple(e.start for before, e in pairs if before.id != e.id and not meet(walls[before.id], walls[e.id]))


def _plain(edges: Sequence[Edge]) -> list[Edge]:
    """The loop without its crumbs: each goes into the side before it."""
    kept = [e for e in edges if math.dist(e.start, e.end) > CRUMB_M]
    return [replace(e, end=kept[(n + 1) % len(kept)].start) for n, e in enumerate(kept)]


def _met(walls: list[Wall], inside: Sequence[Wall]) -> tuple[list[Wall], list[Wall]]:
    """Two outside walls that stop at one inside wall in their corner: the first runs on to the other where that is straight ahead and no
    further than the inside wall may show; else the inside wall's stretch between them stands in. Each gap has a wall drawn in it."""
    out, stubs = {w.id: w for w in walls}, []
    for x in inside:
        ends = [(w.id, k) for w in walls for k in (0, 1) if _gap(_cap(w, k), x) <= JOIN_M
                and not any(_gap(_cap(w, k), o) <= JOIN_M and _touch(w, o) for o in walls if o is not w)]
        if not ends:
            continue
        joined = False
        for i, k in ends:
            w = out[i]
            ahead = [d for o in walls if o.id != i and _apart(o, x) <= JOIN_M and (d := _ahead(w, k, o)) is not None and d <= SHOWN_M]
            if ahead:
                out[i], joined = _run_on(w, k, min(ahead) + REACH_M), True
        if not joined and len({i for i, _ in ends}) > 1:
            stubs.append(_stretch(x, [p for i, k in ends for p in _cap(out[i], k)]))
    return list(out.values()), stubs


def _cap(w: Wall, k: int) -> Line:
    return w.face_a[k], w.face_b[k]


def _sides(w: Wall) -> list[Line]:
    b = body_of(w)
    return [(p, b[(n + 1) % 4]) for n, p in enumerate(b)]


def _gap(seg: Line, w: Wall) -> float:
    return 0.0 if g.point_in(g.midpoint(*seg), [body_of(w)]) else min(g.segment_distance(seg, s) for s in _sides(w))


def _apart(w: Wall, o: Wall) -> float:
    return min(_gap(s, o) for s in _sides(w))


def _ahead(w: Wall, k: int, o: Wall) -> float | None:
    """How far straight ahead of the wall's end the other wall stands."""
    p, q = g.midpoint(*_cap(w, k)), g.midpoint(*_cap(w, 1 - k))
    n = math.dist(p, q)
    far = tuple(a + (a - b) / n for a, b in zip(p, q, strict=True))
    hits = [math.dist(p, x) for s in _sides(o) if (x := g.crossing_point((p, far), s)) is not None]
    return min(hits, default=None)


def _run_on(w: Wall, k: int, by: float) -> Wall:
    def line(f: Line) -> Line:
        p, q = f[k], f[1 - k]
        n = math.dist(p, q)
        new = tuple(a + (a - b) / n * by for a, b in zip(p, q, strict=True))
        return (new, q) if k == 0 else (q, new)
    return replace(w, face_a=line(w.face_a), face_b=line(w.face_b))


def _stretch(x: Wall, points: Sequence[Pt]) -> Wall:
    """The part of the inside wall beside these points, never past its own ends."""
    d = g.sub(x.end, x.start)
    long = math.hypot(*d)
    at = [min(long, max(0.0, g.dot(g.sub(p, x.start), d) / long)) for p in points]
    lo, hi = max(0.0, min(at) - JOIN_M), min(long, max(at) + JOIN_M)

    def cut(f: Line) -> Line:
        return tuple(tuple(a + (b - a) * t / long for a, b in zip(*f, strict=True)) for t in (lo, hi))
    return replace(x, face_a=cut(x.face_a), face_b=cut(x.face_b))


def _walls(r: Region) -> set[str]:
    return {e.id for loop in r.loops for e in loop if math.dist(e.start, e.end) > JOIN_M}


def _along(loops: Sequence[Sequence[Edge]], i: str) -> float:
    return sum(math.dist(e.start, e.end) for loop in loops for e in loop if e.id == i)


def _both_sides(w: Wall, loops: Sequence[Sequence[Edge]]) -> float:
    """How much of the wall has this one space on both its faces."""
    return sum(hi - lo for lo, hi in _stretches(w, loops))


def _stretches(w: Wall, loops: Sequence[Sequence[Edge]]) -> list[tuple[float, float]]:
    """Each stretch of it that has, from its start along face a."""
    def spans(face: str) -> list[tuple[float, float]]:
        return [tuple(sorted(_at(w, p) for p in (e.start, e.end))) for loop in loops for e in loop if (e.kind, e.id, e.face) == ("wall", w.id, face)]
    both = ((max(a[0], b[0]), min(a[1], b[1])) for a in spans("a") for b in spans("b"))
    return [(lo, hi) for lo, hi in both if hi > lo]


def _at(w: Wall, p: Pt) -> float:
    d = g.sub(w.face_a[1], w.face_a[0])
    return g.dot(g.sub(p, w.face_a[0]), d) / math.hypot(*d)


def _touch(w: Wall, o: Wall) -> bool:
    """The two bodies meet over more than a corner point: how long the patch is where one, a join larger all round, covers the other."""
    patch = body_of(o)
    if g.shoelace_area(patch) and sum(g.cross(p, patch[(n + 1) % 4]) for n, p in enumerate(patch)) < 0:
        patch = patch[::-1]
    mine = body_of(w)
    if sum(g.cross(p, mine[(n + 1) % 4]) for n, p in enumerate(mine)) < 0:
        mine = mine[::-1]
    for n, p in enumerate(mine):                              # cut the patch at each side of the wall, moved out by a join
        q = mine[(n + 1) % 4]
        long = math.dist(p, q)
        off = [g.cross(g.sub(q, p), g.sub(x, p)) / long + JOIN_M + REACH_M for x in patch]
        cut: list[Pt] = []
        for m, x in enumerate(patch):
            y, a, b = patch[(m + 1) % len(patch)], off[m], off[(m + 1) % len(patch)]
            if a >= 0:
                cut.append(x)
            if (a < 0) != (b < 0):
                cut.append(tuple(u + (v - u) * a / (a - b) for u, v in zip(x, y, strict=True)))
        patch = cut
        if len(patch) < 2:
            return False
    return max(math.dist(p, q) for p in patch for q in patch) >= TOUCH_M


__all__ = ["BESIDE_M2", "Beside", "BodyRing", "body_ring", "by_side", "sides"]
