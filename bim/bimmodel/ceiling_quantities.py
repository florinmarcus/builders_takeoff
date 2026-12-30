"""Areas read from a room's sloping ceiling: plain code, read only (design: architecture/design/bim-model-ceiling.md, "The areas"). Each answer is a
`Value`, as weak as its weakest input. What rests on a height nobody gave is missing, with its question; the rest of the room stands."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import ceiling_planes as pl
from bim.bimmodel import ceiling_rules, roof_quantities
from bim.bimmodel import geometry as g
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Basis, Opening, Pt, Value
from bim.bimmodel.roof_elements import Roof, RoofPart

NOTHING_DRAWN = ("open", "assumed")          # a side of a room with nothing on it


@dataclass(frozen=True)
class SideArea:
    """A room's side, or the piece of it under one part of the ceiling, from the floor up to the ceiling, m2."""
    start: Pt
    end: Pt
    kind: str                            # what is there: one of EDGE_KINDS
    id: str | None
    under: str | None                    # the part of the ceiling over it
    gross: Value
    openings: Value                      # what comes off: the part of each opening that is under the ceiling
    net: Value


@dataclass(frozen=True)
class CeilingTotals:
    """A room under a sloping ceiling, m2. Slope and flat stay two numbers. `without`: what the numbers leave out, and its question:
    a part of the ceiling with no height; in a ceiling closed in doubt the room or dormer not wholly read;
    each side of the room that has, for a piece of it, no height over it; a side with an opening of no size (its net only)."""
    slope: Value
    flat: Value
    gross: Value                         # of the room's sides
    openings: Value
    net: Value
    cheeks: Value                        # the upright sides of its dormers
    without: tuple[tuple[str, str | None], ...]


def ceiling_of(model: BimModel, rid: str) -> str | None:
    """The name of the room's sloping ceiling, when one is held."""
    return next((n for n, r in model.roofs.items() if r.room == rid), None)


def ceiling_totals(model: BimModel, name: str) -> CeilingTotals:
    """A closed ceiling only (raises ValueError else)."""
    roof, parts = _closed(model, name)
    known, unknown = [], []
    for p in pl.surfaces(parts):
        (unknown if _bad(p) else known).append(p)
    sides = room_sides(model, name)
    cheeks = [_cheek(model, name, p) for p in known if p.on]
    return CeilingTotals(
        *(_total(roof, [_part_area(model, roof, p) for p in known if p.kind == kind], [p for p in unknown if p.kind == kind], read=any(p.kind == kind for p in parts)) for kind in ("slope", "flat")),
        *(_total(roof, [getattr(s, what) for s in sides], []) for what in ("gross", "openings", "net")),
        _total(roof, cheeks, [p for p in unknown if p.on], read=any(p.on for p in parts) or not any(p.kind == "dormer" for p in parts)),
        (*((p.id, _bad(p).question) for p in unknown), *((i, roof.closed_with) for i in (ceiling_rules.off_cover(roof, parts) if roof.closed_with else ())),
         *dict.fromkeys((s.id or s.kind, s.gross.question) for s in sides if s.gross.number is None), *dict.fromkeys((s.id, s.net.question) for s in sides if s.net.number is None and s.gross.number is not None)))


def ceiling_true_area(model: BimModel, name: str) -> Value:
    """The whole ceiling: slopes and flats, a dormer's own among them, less the holes in the floor above. Missing where one part is, and while
    the ceiling is not closed."""
    if not model.roofs[name].closed:
        return Value(None, Basis.MISSING)
    roof, parts = _closed(model, name)
    each = [_bad(p) or _part_area(model, roof, p) for p in pl.surfaces(parts)]
    return _sum(each) if each else Value(None, Basis.MISSING, roof.closed_with)


def why_missing(model: BimModel, name: str) -> str:
    """Why `ceiling_true_area` has no number, for a list of what is left out."""
    return "a part of its ceiling has no height" if model.roofs[name].closed else "its sloping ceiling is not closed"


def room_sides(model: BimModel, name: str) -> tuple[SideArea, ...]:
    """Every side of the room with something on it, cut where the ceiling over it changes."""
    roof, parts = _closed(model, name)
    room, seen, walls = model.rooms[roof.room], pl.seen_in(model.rooms[roof.room].points, parts, pl.reach(roof.closed_with)), model.walls
    held = [o for o in model.openings.values()]
    late = [i for i in ceiling_rules.over_ceiling(room, parts, walls, held, roof.closed_with) if i not in dict(roof.cut)]
    if late:
        raise ValueError(f"{name} was closed before opening {late[0]}, which rises above it: nobody was asked")
    out = []
    for e in (e for loop in room.loops for e in loop if e.kind not in NOTHING_DRAWN):
        w = walls.get(e.id) if e.kind in ("wall", "end") else None
        base = [*_whole(roof), *([Value(0.0, w.basis, w.question)] if w else [])]
        on = [o for o in held if e.kind == "wall" and o.wall == e.id]
        for k in pl.stretches((e.start, e.end), parts, seen, seen):
            p = k.left or k.right
            if p is None or (bad := _bad(p)):
                none = bad if p is not None else Value(None, Basis.MISSING, roof.closed_with)
                out.append(SideArea(k.start, k.end, e.kind, e.id, p.id if p else None, none, none, none))
                continue
            z0, z1 = (max(0.0, pl.height_at(p, q)) for q in (k.start, k.end))
            inputs = [*base, *_part(p), *_bounded_by(parts, k)]
            gross = _value(inputs, (z0 + z1) / 2 * k.length)
            off = _openings(roof, w, on, k, z0, z1, inputs)
            out.append(SideArea(k.start, k.end, e.kind, e.id, p.id, gross, off, _value([gross, off], None if off.number is None else max(0.0, gross.number - off.number))))
    return tuple(out)


def _openings(roof: Roof, w, openings: Sequence[Opening], k: pl.Stretch, z0: float, z1: float, inputs: list[Value]) -> Value:
    """What the openings take off one stretch, each only up to the ceiling; a strip two of them share comes off once."""
    boxes, uses, cut = [], [], dict(roof.cut)
    for o in openings:
        values = [o.offset, o.sill, o.width, o.height]
        run = None if None in (o.offset.number, o.width.number) else ceiling_rules.opening_run(w, o, (k.start, k.end))
        if any(v.number is None for v in values) and (run or None in (o.offset.number, o.width.number)):
            return _value(values, None)
        if run:
            a, b = (math.dist(k.start, q) for q in run)
            boxes.append((a, b, max(0.0, o.sill.number), o.sill.number + o.height.number))
            uses += [*values, *([Value(0.0, Basis.ASSUMED, q) for q in (o.shape_question if o.shape == "arched" else None, cut.get(o.id)) if q])]
    return _value([*inputs, *uses], _under(boxes, z0, z1, k.length)) if boxes else Value(0.0, Basis.CALCULATED)


def _under(boxes: list[tuple[float, float, float, float]], z0: float, z1: float, n: float) -> float:
    """The area the boxes (from, to, foot, head) cover together under a straight line from `z0` to `z1` over `n`."""
    rise = (z1 - z0) / n
    cuts = {x for a, b, _, _ in boxes for x in (a, b)} | ({(z - z0) / rise for _, _, lo, hi in boxes for z in (lo, hi)} if abs(rise) > 1e-9 else set())
    xs = sorted(x for x in cuts if min(a for a, *_ in boxes) <= x <= max(b for _, b, *_ in boxes))
    area = 0.0
    for x0, x1 in zip(xs, xs[1:], strict=False):
        spans = sorted((lo, hi) for a, b, lo, hi in boxes if a <= (x0 + x1) / 2 <= b)
        ends = []
        for x in (x0, x1):
            top, up = 0.0, 0.0
            for lo, hi in spans:
                hi = min(hi, z0 + rise * x)
                up += max(0.0, hi - max(lo, top))
                top = max(top, hi)
            ends.append(up)
        area += sum(ends) / 2 * (x1 - x0)
    return area


def _cheek(model: BimModel, name: str, p: RoofPart) -> Value:
    """The upright area between a dormer's own part and the ceiling it stands in, along the dormer's outline."""
    roof, parts = _closed(model, name)
    room = model.rooms[roof.room].points
    dormer = next(d for d in parts if d.id == p.on)

    def beside(at: Pt) -> RoofPart | None:
        if g.point_in(at, [dormer.points]):
            return pl.part_at(parts, at, dormer.id, pl.reach(roof.closed_with))
        return pl.part_at(parts, at, None, pl.reach(roof.closed_with)) if g.point_in(at, room) else None
    each, uses = 0.0, [*_whole(roof), *_part(p), Value(0.0, dormer.basis, dormer.question)]
    for s in dormer.sides:
        for k in pl.stretches((s.start, s.end), parts, beside, beside):
            low = next((q for q in (k.left, k.right) if q is not None and q.on is None), None)
            if p not in (k.left, k.right) or not _inside(room, k):              # another part's side, or it stands against the wall
                continue
            if low is None:
                return Value(None, Basis.MISSING, roof.closed_with)              # the ceiling beside it was not read
            uses += _part(low)
            if _bad(low):
                return _bad(low)
            each += pl.over_zero(*(pl.height_at(p, q) - pl.height_at(low, q) for q in (k.start, k.end)), k.length)
    return _value(uses, each)


def _inside(room, k: pl.Stretch) -> bool:
    """Whether the room goes on, on both sides of the stretch."""
    (x, y), d = g.midpoint(k.start, k.end), g.sub(k.end, k.start)
    n = (d[1] / k.length * pl.GAP_M, -d[0] / k.length * pl.GAP_M)
    return g.point_in((x + n[0], y + n[1]), room) and g.point_in((x - n[0], y - n[1]), room)


def _part_area(model: BimModel, roof: Roof, p: RoofPart) -> Value:
    over = [h for h in model.holes.values() if h.under and h.under.storey in model.rooms[roof.room].storeys and g.shared_area([p.points], [h.below]) > 1e-4]
    area = roof_quantities.slope_area if p.kind == "slope" else roof_quantities.slope_plan_area
    v = area(model, p.id, [h.below for h in over])
    walls = [model.walls[i] for i in dict.fromkeys(e.id for loop in model.rooms[roof.room].loops for e in loop if e.kind in ("wall", "end"))]
    return _value([v, *_whole(roof), *(Value(0.0, w.basis, w.question) for w in walls), *_part(p), *(x for h in over for x in (Value(0.0, h.basis, h.question), Value(0.0, h.under.basis, h.under.question)))], v.number)


def _closed(model: BimModel, name: str) -> tuple[Roof, list[RoofPart]]:
    roof = model.roofs[name]
    if roof.room is None or not roof.closed:
        raise ValueError(f"{name} is not a closed ceiling: nothing says its parts cover the room")
    return roof, [p for p in model.roof_parts.values() if p.roof == name]


def _whole(roof: Roof) -> list[Value]:
    return [Value(0.0, roof.basis, roof.question), *([Value(0.0, Basis.ASSUMED, roof.closed_with)] if roof.closed_with else [])]


def _part(p: RoofPart) -> list[Value]:
    return [Value(0.0, p.basis, p.question), *pl.rests_on(p)]


def _bounded_by(parts: list[RoofPart], k: pl.Stretch) -> list[Value]:
    """The dormers whose outline says where the stretch begins or ends: a doubt on it is a doubt on the stretch."""
    return [Value(0.0, d.basis, d.question) for d in parts if d.kind == "dormer" and any(
        g.distance_to_segment(q, (s.start, s.end)) <= pl.GAP_M for q in (k.start, k.end) for s in d.sides)]


def _bad(p: RoofPart) -> Value | None:
    """The missing height or pitch that leaves a part with no number."""
    return next((v for v in pl.rests_on(p) if v.number is None), None)


def _total(roof: Roof, values: list[Value], unknown: list[RoofPart], read: bool = True) -> Value:
    """The sum of what is known. Nothing known where something is, or none read of a ceiling closed in doubt, is missing, not nought."""
    if not read and roof.closed_with:
        return Value(None, Basis.MISSING, roof.closed_with)
    known = [v for v in values if v.number is not None]
    lost = [v for v in values if v.number is None] + [b for p in unknown if (b := _bad(p))]
    return lost[0] if lost and not known else _value([*_whole(roof), *known], sum(v.number for v in known))


def _sum(values: list[Value]) -> Value:
    return _value(values, None if any(v.number is None for v in values) else sum(v.number for v in values))


def _value(inputs: list[Value], number: float | None) -> Value:
    weak = pl.weakest(inputs)
    return Value(None if weak is Basis.MISSING else number, weak or Basis.CALCULATED, pl.question_of(inputs, weak) if weak else None)


__all__ = ["CeilingTotals", "SideArea", "ceiling_of", "ceiling_totals", "ceiling_true_area", "room_sides", "why_missing"]
