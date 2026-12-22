"""Quantities read from the BIM model: plain code, read only (design: architecture/design/bim-model.md, "Storeys
and wall heights").

Each answer is a `Value`: `calculated` from answered numbers; `assumed` (with the question) when an input is assumed;
`missing` (no number, with the question) when an input is missing. Metres and m2.
"""
from __future__ import annotations

import math

from bim.bimmodel import geometry as g
from bim.bimmodel import rules
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Basis, Pt, Value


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


__all__ = ["centre_line", "face_areas", "outer_girth", "wall_height"]
