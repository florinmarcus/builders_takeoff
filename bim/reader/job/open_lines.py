"""How far an "open between rooms" line goes, and the wall an edge lies along. Plain geometry in metres, no drawing and no AI
(design: architecture/design/bim-reader-job.md, "Open lines and edges along a wall").
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Basis, Edge, Line, Pt, Wall
from bim.bimmodel.regions import (
    REACH_M,
    ClosingLine,
    Pier,
    Region,
    empty_regions,
    region_at,
)
from bim.bimmodel.room_rules import AREA_PCT, FIT_M, TOUCH_M
from bim.bimmodel.rules import PARALLEL_DEG

DOORS_M = 2.0                 # an opening in a wall is no wider than this: two door leaves of 1 m, open
GAPS = ("open", "other", "assumed")      # the edges a line across a gap makes
BESIDE_M = 0.01              # this far across an open edge is the space on its other side


@dataclass(frozen=True)
class Printed:
    """What the sheet prints inside a space: how many names, and the area to check it against, if any. `other`: a text or an area
    stands in it that code could not give to a name, so it may be a room of its own."""
    names: int
    area: float | None = None
    other: bool = False


@dataclass(frozen=True)
class Split:
    """An open line that nothing printed settles. Rooms are places in the list of spaces. `sides`: the rooms on both sides (one,
    where the other side is no closed space; more, where others end at the line); `marked`: those with nothing printed to check them. `whole`: the rooms joined
    to these by open lines, and `area` what they measure together, m2; none where another edge of theirs is not sure,
    or one of them does not fit its printed area."""
    line: str
    sides: tuple[int, ...]
    marked: tuple[int, ...]
    whole: tuple[int, ...]
    area: float | None


@dataclass(frozen=True)
class Opened:
    """`gone`: the stretches of lines taken away. `joined`: those of them that no printed area proves (W1.336, W1.349)."""
    regions: tuple[Region, ...]
    gone: tuple[Line, ...]
    joined: tuple[Line, ...] = ()


def open_lines(walls: Sequence[Wall], lines: Sequence[ClosingLine], piers: Sequence[Pier],
               printed: Callable[[Region], Printed], standing: Sequence[ClosingLine] = ()) -> Opened:
    """The spaces between the walls, once each line of ours that cuts a room is taken away there. `lines`: drawn by code from a wall's
    end; `standing`: those that something on the paper stands for, never taken.
    First what the sheet proves: the room alone does not fit its printed area, it and a nameless piece together do, and neither has
    another it would fit with. Then what no print settles (W1.336, W1.349): `_loose`."""
    lines, standing, gone, joined = list(lines), list(standing), [], []
    while True:
        regions = empty_regions(walls, [*lines, *standing], piers)
        said = [printed(r) for r in regions]
        whole = []
        for i, r in enumerate(regions):
            if said[i].names:
                continue
            said_open = [c for c in lines if c.kind == "open"]
            beside = [k for k, o in enumerate(regions) if k != i and said[k].names and said[k].area is not None
                      and not fits(o.area, said[k].area) and _shared(r, o, said_open)]
            whole += [(i, k) for k in beside if fits(regions[k].area + r.area, said[k].area)]
        sure = next(((i, k) for i, k in whole if sum(i == a or k == b for a, b in whole) == 1), None)
        proven = sure is not None
        if sure is None and (sure := _loose(regions, said, walls, lines)) is None:
            return Opened(tuple(regions), tuple(gone), tuple(joined))
        cut = [s for _, s in _shared(regions[sure[0]], regions[sure[1]], lines)]
        left = [piece for c in lines for piece in _without(c, cut)]
        if left == lines:                                     # nothing to take: never round again on the same lines
            return Opened(tuple(regions), tuple(gone), tuple(joined))
        gone += cut
        joined += [] if proven else cut
        lines = left


def _loose(regions: Sequence[Region], said: Sequence[Printed], walls: Sequence[Wall], lines: Sequence[ClosingLine]) -> tuple[int, int] | None:
    """Two spaces with nothing between them but a line of ours that closes no opening in a wall. Where the AI calls it open and what the two
    share of it is wider than any door, it never parts them, whatever is printed on either side (W1.349): a space ends at walls. Any other line goes only where no area
    is printed for either, and one of them has no name and nothing in it that could be one. A nameless space beside a room that is short
    of its printed area may be that room's: there it stays."""
    loose = [c for c in lines if not in_a_wall(c, walls)]
    beside = [[(k, c, math.dist(*s)) for k, o in enumerate(regions) if k != i for c, s in _shared(r, o, loose)] for i, r in enumerate(regions)]
    short = [s.area is not None and r.area < s.area and not fits(r.area, s.area) for r, s in zip(regions, said, strict=True)]
    for i, near in enumerate(beside):
        for k, c, wide in near:
            if c.kind == "open" and wide > DOORS_M + FIT_M:
                return i, k
            nameless = [n for n in (i, k) if not said[n].names and not said[n].other]
            if nameless and said[i].area is None and said[k].area is None and not any(short[m] for n in nameless for m, *_ in beside[n]):
                return i, k
    return None


def _shared(r: Region, o: Region, lines: Sequence[ClosingLine]) -> list[tuple[ClosingLine, Line]]:
    """The stretches of these lines with one space on one side and the other on the other. One edge of a space may have two spaces behind
    it, so it is not the edge that counts but what both have of it. Two ends that face each other give two lines, a hair apart: both count."""
    mine, theirs = ([e for e in sum(x.loops, ()) if e.kind in GAPS and any(_on(e, c) for c in lines)] for x in (r, o))
    out = []
    for e, f in ((e, f) for e in mine for f in theirs if max(g.distance_to_line(p, (e.start, e.end)) for p in (f.start, f.end)) <= BESIDE_M):
        for c in (c for c in lines if _on(e, c) or _on(f, c)):
            way = (c.start, c.end)
            (a0, a1), (b0, b1) = (sorted(_along(p, way) for p in (x.start, x.end)) for x in (e, f))
            if min(a1, b1) - max(a0, b0) > FIT_M / 10:
                out.append((c, (_point(way, max(a0, b0)), _point(way, min(a1, b1)))))
    return out


def in_a_wall(line: ClosingLine, walls: Sequence[Wall]) -> bool:
    """It closes an opening in a wall: no wider than two door leaves, and a wall ends at each end of it that runs its way."""
    way = (line.start, line.end)
    return math.dist(*way) <= DOORS_M and all(any(
        math.dist(p, g.midpoint(w.face_a[at], w.face_b[at])) <= w.thickness and g.angle_between_deg(way, w.face_a) <= PARALLEL_DEG
        for w in walls for at in (0, 1)) for p in way)


def _on(e: Edge, c: ClosingLine) -> bool:
    return max(g.distance_to_segment(p, (c.start, c.end)) for p in (e.start, e.end)) <= FIT_M / 10


def splits(regions: Sequence[Region], outlines: Sequence[Sequence[Sequence[Edge]]], walls: Sequence[Wall],
           printed: Callable[[Region], Printed]) -> tuple[Split, ...]:
    """Each open line on the edge of a room with no printed area: where it stands is a judgement, so what the room measures
    is one too. `outlines`: the same spaces' edges once those along a wall name it. Each open
    line needs its own id; one that lies along a wall all the way, or was taken away, is on no edge and is left out."""
    basis = {w.id: w.basis for w in walls}
    given = [printed(r).area for r in regions]
    beside: dict[str, set[int]] = {}
    for i, e in ((i, e) for i, loops in enumerate(outlines) for loop in loops for e in loop if e.kind == "open"):
        if not e.id:
            raise ValueError("an open line needs its own id: it is asked about by it")
        beside.setdefault(e.id, set()).add(i)
    unsure = {i for i, loops in enumerate(outlines) for loop in loops for e in loop if e.kind == "assumed" or (
        e.kind == "open" and across(e, regions) is None) or (
            e.kind in ("wall", "end") and basis[e.id or ""] is Basis.ASSUMED)}
    unsure |= {i for i, a in enumerate(given) if a is not None and not fits(regions[i].area, a)}
    out = []
    for line, at in beside.items():
        sides = tuple(sorted(at))
        marked = tuple(i for i in sides if given[i] is None)
        if not marked:
            continue
        whole = set(sides)
        while more := {i for rooms in beside.values() if whole & rooms for i in rooms} - whole:
            whole |= more
        out.append(Split(line, sides, marked, tuple(sorted(whole)),
                         None if whole & unsure else sum(regions[i].area for i in whole)))
    return tuple(out)


def fits(area: float, printed: float | None) -> bool:
    """The printed area says the space is the whole room."""
    return printed is not None and abs(area - printed) <= printed * AREA_PCT / 100


def across(e: Edge, regions: Sequence[Region]) -> int | None:
    """The space on the other side of an edge: a region's edges run with the region on their left."""
    m, d = g.midpoint(e.start, e.end), g.sub(e.end, e.start)
    n = math.hypot(*d)
    there = region_at(regions, (m[0] + d[1] / n * BESIDE_M, m[1] - d[0] / n * BESIDE_M))
    return None if there is None else next(i for i, r in enumerate(regions) if r is there)


def _without(c: ClosingLine, cut: Sequence[Line]) -> list[ClosingLine]:
    """What is left of an open line without the stretches of it that go. An end made by a cut runs on a little, past the line
    or the body it ends on: rounded to the grid it could fall short of it."""
    n, on = math.dist(c.start, c.end), []
    for s in cut:
        if max(g.distance_to_line(p, (c.start, c.end)) for p in s) <= FIT_M / 10:
            t0, t1 = sorted(_along(p, (c.start, c.end)) for p in s)
            if min(t1, n) - max(t0, 0.0) > FIT_M / 10:
                on.append((t0, t1))
    if not on:
        return [c]
    left, at = [], 0.0
    for t0, t1 in [*sorted(on), (n, n)]:
        if t0 - at > FIT_M:
            left.append(replace(c, start=_point((c.start, c.end), max(at - REACH_M, 0.0)),
                                end=_point((c.start, c.end), min(t0 + REACH_M, n))))
        at = max(at, t1)
    return left


def along_walls(loops: Sequence[Sequence[Edge]], walls: Sequence[Wall]) -> tuple[tuple[Edge, ...], ...]:
    """The same outline: a stretch of an edge that names no wall, but lies along a held wall's face or end, names that wall. An edge
    with no length to the BIM model (`TOUCH_M`: two walls' corners rounded to the grid) goes, and the next one starts at its start."""
    sides = [(s, kind, w.id, face) for w in walls for s, kind, face in (
        (w.face_a, "wall", "a"), (w.face_b, "wall", "b"), ((w.face_a[0], w.face_b[0]), "end", None),
        ((w.face_a[1], w.face_b[1]), "end", None))]
    return tuple(_no_scraps([piece for e in loop for piece in _named(e, sides)]) for loop in loops)


def _no_scraps(loop: Sequence[Edge]) -> tuple[Edge, ...]:
    out = list(loop)
    while len(out) > 3 and (n := next((n for n, e in enumerate(out) if math.dist(e.start, e.end) <= TOUCH_M), None)) is not None:
        after = (n + 1) % len(out)
        out[after] = replace(out[after], start=out[n].start)
        del out[n]
    return tuple(out)


def _named(e: Edge, sides) -> list[Edge]:
    if e.kind not in ("open", "assumed", "other"):
        return [e]
    line = (e.start, e.end)
    n = math.dist(*line)
    for side, kind, i, face in sides:
        if max(g.distance_to_line(p, side) for p in line) > FIT_M:
            continue
        t0, t1 = sorted(_along(p, line) for p in side)
        t0, t1 = max(t0, 0.0), min(t1, n)
        if t1 - t0 <= FIT_M:
            continue
        t0, t1 = 0.0 if t0 <= FIT_M / 10 else t0, n if n - t1 <= FIT_M / 10 else t1
        p, q = e.start if t0 == 0.0 else _point(line, t0), e.end if t1 == n else _point(line, t1)
        before = [] if t0 == 0.0 else _named(replace(e, end=p), sides)
        after = [] if t1 == n else _named(replace(e, start=q), sides)
        return [*before, Edge(p, q, kind, i, face), *after]
    return [e]


def _along(p: Pt, line: Line) -> float:
    return g.dot(g.sub(p, line[0]), g.sub(line[1], line[0])) / math.dist(*line)


def _point(line: Line, t: float) -> Pt:
    d, n = g.sub(line[1], line[0]), math.dist(*line)
    return (line[0][0] + d[0] / n * t, line[0][1] + d[1] / n * t)


__all__ = ["DOORS_M", "across", "Opened", "Printed", "Split", "along_walls", "in_a_wall", "open_lines", "splits"]
