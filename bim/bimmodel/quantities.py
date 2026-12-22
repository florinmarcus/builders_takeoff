"""Quantities read from the BIM model: plain code, read only (design: architecture/design/bim-model.md, "Storeys
and wall heights" and "Openings in walls").

Each answer is a `Value`: `calculated` from answered numbers; `assumed` (with the question) when an input is assumed;
`missing` (no number, with the question) when an input is missing. Metres and m2.
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel import rules
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import OPENING_KINDS, Basis, Pt, Source, Value


def wall_height(model: BimModel, wid: str) -> Value:
    """The wall's own height, else its storey's floor-to-floor height."""
    w = model.walls[wid]
    return w.height if w.height is not None else model.storeys[w.storey].height


def face_areas(model: BimModel, wid: str) -> tuple[Value, Value]:
    """Face a's and face b's area: the face's length as measured x the wall's height. A gable is not a rectangle:
    its area waits for roofs (eaves and ridge levels), so it raises ValueError rather than overstate it."""
    w = model.walls[wid]
    if w.spans == "gable":
        raise ValueError(f"{wid} is a gable: its face is not a rectangle; its area needs the eaves and ridge (roofs)")
    h = wall_height(model, wid)
    faces_basis = Value(0.0, w.basis, w.question)

    def area(face) -> Value:
        return _of([faces_basis, h], lambda: g.length(face) * h.number)
    return area(w.face_a), area(w.face_b)


def centre_line(model: BimModel, storey: str) -> Value:
    """The perimeter of the closed storey's loop of external wall axes."""
    loop = model.loop(storey)
    corners = [c for c, _ in loop]
    return _of(_walls_basis(model, loop), lambda: _perimeter(corners))


def outer_girth(model: BimModel, storey: str) -> Value:
    """The perimeter of the loop moved out by each wall's half thickness; the moved lines meet at the corners."""
    loop = model.loop(storey)
    walls = model.walls
    inputs = _walls_basis(model, loop) + [walls[i].thickness_value for _, i in loop]
    return _of(inputs, lambda: _perimeter(_outer(loop, {i: walls[i].thickness_value.number for _, i in loop})))


# ---- openings and net wall areas (W1.216) ------------------------------------------------------------------

@dataclass(frozen=True)
class WallAreas:
    """One wall: each face's gross area (face a, face b), the area of its openings, and each face's net area."""
    gross: tuple[Value, Value]
    openings: Value
    net: tuple[Value, Value]
    count: int                          # openings in the wall
    sources: tuple[Source, ...]         # the wall's source, then each opening's


@dataclass(frozen=True)
class AreaTotals:
    """Several walls, on each wall's mean face (the mean of its two faces: its axis length x its height)."""
    gross: Value
    openings: Value
    net: Value
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class OpeningTotals:
    count: dict[str, int]               # by kind: window, door
    area: dict[str, Value]              # by kind, m2
    perimeter: Value                    # all round every opening, m
    sources: tuple[Source, ...]


def opening_area(model: BimModel, oid: str) -> Value:
    """Width x height. An arched opening is its rectangle to the crown: assumed, with the arch's question."""
    o = model.openings[oid]
    return _of([o.width, o.height, *_shape(o)], lambda: o.width.number * o.height.number)


def opening_perimeter(model: BimModel, oid: str) -> Value:
    """All round the opening: twice its width plus twice its height. Arched: of its rectangle, assumed."""
    o = model.openings[oid]
    return _of([o.width, o.height, *_shape(o)], lambda: 2 * (o.width.number + o.height.number))


def wall_areas(model: BimModel, wid: str) -> WallAreas:
    """The wall's gross face areas, its openings' area and its net face areas: every opening in the wall is taken
    off each face in full. A gable raises ValueError, as `face_areas` does."""
    w = model.walls[wid]
    gross = face_areas(model, wid)
    held = [o for o in model.openings.values() if o.wall == wid]
    areas = [opening_area(model, o.id) for o in held]
    openings = _sum(areas)
    net = tuple(_of([f, openings], lambda f=f: f.number - openings.number) for f in gross)
    return WallAreas(gross, openings, net, len(held), _unique([w.source, *(o.source for o in held)]))


def total_wall_areas(model: BimModel, wall_ids: Iterable[str] | None = None) -> AreaTotals:
    """Gross, openings and net over the walls named (all walls when none are), on each wall's mean face. Which
    face of a wall is the outside one is not held yet, so there is no outer-face total (bim-model.md)."""
    ids = list(model.walls) if wall_ids is None else list(wall_ids)
    each = [wall_areas(model, i) for i in ids]
    gross = _sum([_of(list(a.gross), lambda a=a: (a.gross[0].number + a.gross[1].number) / 2) for a in each])
    openings = _sum([a.openings for a in each])
    net = _of([gross, openings], lambda: gross.number - openings.number)
    return AreaTotals(gross, openings, net, _unique([s for a in each for s in a.sources]))


def opening_totals(model: BimModel, wall_ids: Iterable[str] | None = None) -> OpeningTotals:
    """Count and area of openings by kind, and the length round all of them, in the walls named (all when none)."""
    ids = set(model.walls) if wall_ids is None else set(wall_ids)
    held = [o for o in model.openings.values() if o.wall in ids]
    count = {k: sum(1 for o in held if o.kind == k) for k in OPENING_KINDS}
    area = {k: _sum([opening_area(model, o.id) for o in held if o.kind == k]) for k in OPENING_KINDS}
    perimeter = _sum([opening_perimeter(model, o.id) for o in held])
    return OpeningTotals(count, area, perimeter, _unique([o.source for o in held]))


# ---- helpers ------------------------------------------------------------------------------------------------

def _walls_basis(model: BimModel, loop) -> list[Value]:
    walls = model.walls
    return [Value(0.0, walls[i].basis, walls[i].question) for _, i in loop]


def _of(inputs: list[Value], number) -> Value:
    """The answer's basis from its inputs: missing wins, then assumed; else calculated."""
    for basis in (Basis.MISSING, Basis.ASSUMED):
        hit = [v for v in inputs if v.basis is basis]
        if hit:
            q = next((v.question for v in hit if v.question is not None), None)
            return Value(None if basis is Basis.MISSING else number(), basis, q)
    return Value(number(), Basis.CALCULATED)


def _sum(values: list[Value]) -> Value:
    """The sum of the values, with the basis `_of` gives; nothing to add is a calculated 0."""
    return _of(values, lambda: sum(v.number for v in values))


def _shape(o) -> list[Value]:
    return [Value(0.0, Basis.ASSUMED, o.shape_question)] if o.shape == "arched" else []


def _unique(sources: list[Source]) -> tuple[Source, ...]:
    return tuple(dict.fromkeys(sources))


def _perimeter(poly: list[Pt]) -> float:
    return sum(math.dist(a, poly[(i + 1) % len(poly)]) for i, a in enumerate(poly))


def _outer(loop, thick: dict[str, float]) -> list[Pt]:
    """The loop's corners moved out: edge i (corner i to i + 1) moves out by its wall's half thickness."""
    corners = [c for c, _ in loop]
    n = len(corners)
    s = sum(g.cross(corners[i], corners[(i + 1) % n]) for i in range(n))
    edges = []
    for i, (p, wid) in enumerate(loop):
        q = corners[(i + 1) % n]
        dx, dy = g.sub(q, p)
        length = math.hypot(dx, dy)
        out = (dy / length, -dx / length) if s > 0 else (-dy / length, dx / length)
        h = thick[wid] / 2
        edges.append(((p[0] + out[0] * h, p[1] + out[1] * h), (dx, dy), out, h))
    pts: list[Pt] = []
    for i in range(n):
        (a, da, oa, ha), (b, db, ob, hb) = edges[i - 1], edges[i]
        c = corners[i]
        # a straight run (parallel within rule 4's 0.5 degrees): a step if the thicknesses differ, never a far corner
        if g.angle_between_deg(((0.0, 0.0), da), ((0.0, 0.0), db)) <= rules.PARALLEL_DEG + rules.EPS:
            pts += [(c[0] + oa[0] * ha, c[1] + oa[1] * ha), (c[0] + ob[0] * hb, c[1] + ob[1] * hb)]
            continue
        t = g.cross(g.sub(b, a), db) / g.cross(da, db)
        pts.append((a[0] + da[0] * t, a[1] + da[1] * t))
    return pts


__all__ = ["AreaTotals", "OpeningTotals", "WallAreas", "centre_line", "face_areas", "opening_area",
           "opening_perimeter", "opening_totals", "outer_girth", "total_wall_areas", "wall_areas", "wall_height"]
