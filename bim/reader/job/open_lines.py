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
from bim.bimmodel.room_rules import AREA_PCT, FIT_M

BESIDE_M = 0.01              # this far across an open edge is the space on its other side


@dataclass(frozen=True)
class Printed:
    """What the sheet prints inside a space: how many names, and the area to check it against, if any."""
    names: int
    area: float | None = None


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
    """`gone`: the stretches of open lines taken away."""
    regions: tuple[Region, ...]
    gone: tuple[Line, ...]


def open_lines(walls: Sequence[Wall], lines: Sequence[ClosingLine], piers: Sequence[Pier],
               printed: Callable[[Region], Printed]) -> Opened:
    """The spaces between the walls, once each open line that cuts a nameless piece off a room the sheet gives an area for
    is taken away there. Only the printed area can say so: the room alone does not fit it, the two together do, and neither
    the room nor the piece has another it would fit with."""
    lines, gone = list(lines), []
    while True:
        regions = empty_regions(walls, lines, piers)
        said = [printed(r) for r in regions]
        whole = []
        for i, r in enumerate(regions):
            if said[i].names:
                continue
            beside = {k: e for e in sum(r.loops, ()) if e.kind == "open"
                      and (k := across(e, regions)) is not None and k != i
                      and said[k].names and said[k].area is not None and not fits(regions[k].area, said[k].area)}
            whole += [(i, k) for k in beside if fits(regions[k].area + r.area, said[k].area)]
        sure = next(((i, k) for i, k in whole if sum(i == a or k == b for a, b in whole) == 1), None)
        if sure is None:
            return Opened(tuple(regions), tuple(gone))
        cut = [(e.start, e.end) for loop in regions[sure[0]].loops for e in loop
               if e.kind == "open" and across(e, regions) == sure[1]]
        gone += cut
        lines = [piece for c in lines for piece in _without(c, cut)]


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
    if c.kind != "open":
        return [c]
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
    """The same outline, no point moved: a stretch of an edge that names no wall, but lies along a held wall's face or end,
    names that wall."""
    sides = [(s, kind, w.id, face) for w in walls for s, kind, face in (
        (w.face_a, "wall", "a"), (w.face_b, "wall", "b"), ((w.face_a[0], w.face_b[0]), "end", None),
        ((w.face_a[1], w.face_b[1]), "end", None))]
    return tuple(tuple(piece for e in loop for piece in _named(e, sides)) for loop in loops)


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


__all__ = ["across", "Opened", "Printed", "Split", "along_walls", "open_lines", "splits"]
