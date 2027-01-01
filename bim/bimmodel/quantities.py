"""Quantities read from the BIM model: plain code, read only (design: architecture/design/bim-model.md, "Storeys
and wall heights" and "Openings in walls"; bim-model-inside.md, "The quantities").

Each answer is a `Value`: `calculated` from answered numbers; `assumed` (with the question) when an input is assumed;
`missing` (no number, with the question) when an input is missing. Metres and m2.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from bim.bimmodel import geometry as g
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.body_ring import by_side, owned
from bim.bimmodel.elements import (
    Edge,
    OPENING_KINDS,
    UNANSWERED,
    Basis,
    Line,
    Pt,
    Source,
    Value,
)
from bim.bimmodel.floor_said import (
    ROUND_M2,
    free_area,
    has_own_floor,
    holes_off,
    most_floor,
    said_floor_area,
)
from bim.bimmodel.wall_parts import Side, by_state


def wall_height(model: BimModel, wid: str) -> Value:
    """The wall's own height, else its storey's floor-to-floor height."""
    w = model.walls[wid]
    return w.height if w.height is not None else model.storeys[w.storey].height


def face_height(model: BimModel, wid: str) -> Value:
    """The height of the wall's face, foot to head: the wall's height, plus how far its foot is below its storey's
    floor level (W1.219). With no foot given it is the wall's height, the same `Value`."""
    w = model.walls[wid]
    h = wall_height(model, wid)
    if w.foot_below is None:
        return h
    return _of([h, w.foot_below], lambda: h.number + w.foot_below.number)


def face_areas(model: BimModel, wid: str) -> tuple[Value, Value]:
    """Face a's and face b's area: the face's length as measured x the face's height, foot to head. A gable is not
    a rectangle: its area waits for roofs (eaves and ridge levels), so it raises ValueError rather than overstate
    it."""
    w = model.walls[wid]
    if w.spans == "gable":
        raise ValueError(f"{wid} is a gable: its face is not a rectangle; its area needs the eaves and ridge (roofs)")
    h = face_height(model, wid)
    faces_basis = Value(0.0, w.basis, w.question)

    def area(face) -> Value:
        return _of([faces_basis, h], lambda: g.length(face) * h.number)
    return area(w.face_a), area(w.face_b)


def centre_line(model: BimModel, storey: str) -> Value:
    """The perimeter of the closed storey's loop of external wall axes."""
    loop = model.loop(storey)
    if by := model.body_ring(storey):                         # half way between the outside and the inside, steps in it
        return _of([*_walls_basis(model, loop), _asked(by[1])], lambda: by[0].middle)
    corners = [c for c, _ in loop]
    return _of(_walls_basis(model, loop), lambda: _perimeter(corners))


def outer_girth(model: BimModel, storey: str) -> Value:
    """The perimeter of the loop moved out by each wall's half thickness; the moved lines meet at the corners. For a ring by bodies: along
    the outer faces themselves, assumed."""
    loop, walls, by = model.loop(storey), model.walls, model.body_ring(storey)
    inputs = [*_walls_basis(model, loop), *(walls[i].thickness_value for _, i in loop), *([_asked(by[1])] if by else [])]
    return _of(inputs, lambda: _perimeter(outer_outline(model, storey)))


def outer_outline(model: BimModel, storey: str) -> list[Pt]:
    """The corners of the way round the outside of a closed storey, in order. A thickness given and not read raises TypeError: `outer_girth` says missing."""
    loop, by = model.loop(storey), model.body_ring(storey)
    return [e.start for e in by[0].edges] if by else [p for pair in _outer(loop, _thick(model.walls, loop)) for p in dict.fromkeys(pair)]


# ---- what of them stands, is new, is not clear (W1.529) ------------------------------------------------------

def walls_by_state(model: BimModel, ids: Iterable[str]) -> dict[str, float] | None:
    """Of these walls, each along its middle. None: of none of them is it known."""
    return by_state(model, [(i, model.walls[i].start, model.walls[i].end) for i in ids])


def centre_line_by_state(model: BimModel, storey: str, only: Iterable[str] | None = None) -> dict[str, float] | None:
    """Of `centre_line`: each side of the loop by its own wall. For a ring by bodies: half of each side of it, outside and inside. `only`: of these walls."""
    loop = model.loop(storey)
    if by := model.body_ring(storey):
        both = by_state(model, _of_walls([*_pieces(by[0].edges), *_pieces(by[0].inner)], only))
        return both and {k: m / 2 for k, m in both.items()}
    return by_state(model, _of_walls([(i, c, loop[(n + 1) % len(loop)][0]) for n, (c, i) in enumerate(loop)], only))


def outer_girth_by_state(model: BimModel, storey: str, only: Iterable[str] | None = None) -> dict[str, float] | None:
    """Of `outer_girth`: each side by its own wall, its corner with it; the step between two walls in
    one line, of two thicknesses, goes with the thicker one, whose end it is (as in `outer_wall_areas`). `only`: of these walls.
    None too where a thickness is missing: `outer_girth` has no number then."""
    loop = model.loop(storey)
    thick = _thick(model.walls, loop)
    if None in thick.values():
        return None
    if by := model.body_ring(storey):                         # its corners are on the outer faces already
        return by_state(model, _of_walls(_pieces(by[0].edges), only))
    corners, sides = _outer(loop, thick), []
    for n, (_, i) in enumerate(loop):
        before = loop[n - 1][1]
        sides.append((max(before, i, key=thick.get), *corners[n]))
        sides.append((i, corners[n][1], corners[(n + 1) % len(loop)][0]))
    return by_state(model, _of_walls(sides, only))


def _pieces(edges: Sequence[Edge]) -> list[Side]:
    return [(i, e.start, e.end) for i, e in owned(edges)]


def _of_walls(sides: Sequence[Side], only: Iterable[str] | None) -> list[Side]:
    its = None if only is None else set(only)
    return [x for x in sides if its is None or x[0] in its]


# ---- openings and net wall areas (W1.216) ------------------------------------------------------------------

@dataclass(frozen=True)
class WallAreas:
    """One wall. `gross`, `deducted` and `net` are pairs: face a, face b. `openings` is the whole area of the
    wall's openings; `deducted` is the part of it that lies on each face."""
    gross: tuple[Value, Value]
    openings: Value
    deducted: tuple[Value, Value]
    net: tuple[Value, Value]
    count: int                          # openings in the wall
    sources: tuple[Source, ...]         # the wall's source, then each opening's


@dataclass(frozen=True)
class AreaTotals:
    """Several walls, each on its mean face (the mean of its two faces: its axis length x its height)."""
    gross: Value
    openings: Value                     # the whole area of the walls' openings
    deducted: Value                     # the part taken off, on the mean face
    net: Value                          # gross less deducted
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


def wall_areas(model: BimModel, wid: str, left_in: Collection[str] = ()) -> WallAreas:
    """The wall's gross face areas, its openings' area, and each face's deduction and net area. An opening is taken
    off a face only where it lies on that face, between the wall's foot and head: a face mitred short at a corner
    is shorter than the wall's axis, so an opening as long as the wall takes less off it. Where two openings share the 10 mm `openings-overlap` allows,
    the shared strip comes off once. So a net area is never below 0. A gable raises ValueError, as `face_areas`
    does. `left_in`: openings the caller leaves in the wall, such as those with no size, and says so."""
    w = model.walls[wid]
    gross = face_areas(model, wid)
    h = wall_height(model, wid)
    foot = w.foot_below if w.foot_below is not None else Value(0.0, Basis.CALCULATED)
    held = [o for o in model.openings.values() if o.wall == wid and o.id not in left_in]
    openings = _sum([opening_area(model, o.id) for o in held])
    deducted, net = [], []
    for face, g_area in zip((w.face_a, w.face_b), gross, strict=True):
        lo, hi = _along(w, face)
        inputs = [v for o in held for v in (o.offset, o.sill, o.width, o.height, *_shape(o))]
        d = _of([*inputs, h, foot] if held else [], lambda lo=lo, hi=hi: _covered(
            [(_clip(o.offset.number, o.width.number, lo, hi),
              _clip(o.sill.number, o.height.number, -foot.number, h.number)) for o in held]))
        n = _of([g_area, d], lambda g_area=g_area, d=d: max(0.0, g_area.number - d.number))   # float noise only
        deducted.append(d)
        net.append(n)
    return WallAreas(gross, openings, (deducted[0], deducted[1]), (net[0], net[1]), len(held),
                     _unique([w.source, *(o.source for o in held)]))


def total_wall_areas(model: BimModel, wall_ids: Iterable[str] | None = None, left_in: Collection[str] = ()) -> AreaTotals:
    """Gross, openings, deducted and net over the walls named (all walls when none are), each wall on its mean
    face. The outer face of a closed floor: `outer_wall_areas`.
    A wall id not held raises KeyError."""
    ids = _held_walls(model, wall_ids)
    each = [wall_areas(model, i, left_in) for i in ids]
    gross = _sum([_mean(a.gross) for a in each])
    openings = _sum([a.openings for a in each])
    deducted = _sum([_mean(a.deducted) for a in each])
    net = _of([gross, deducted], lambda: gross.number - deducted.number)
    return AreaTotals(gross, openings, deducted, net, _unique([s for a in each for s in a.sources]))


def opening_totals(model: BimModel, wall_ids: Iterable[str] | None = None) -> OpeningTotals:
    """Count and area of openings by kind, and the length round all of them, in the walls named (all when none).
    Windows and doors are always listed, at 0 too; openings with neither (W1.254) once one is held.
    A wall id not held raises KeyError."""
    ids = set(_held_walls(model, wall_ids))
    held = [o for o in model.openings.values() if o.wall in ids]
    kinds = [k for k in OPENING_KINDS if k != "opening" or any(o.kind == k for o in held)]
    count = {k: sum(1 for o in held if o.kind == k) for k in kinds}
    area = {k: _sum([opening_area(model, o.id) for o in held if o.kind == k]) for k in kinds}
    perimeter = _sum([opening_perimeter(model, o.id) for o in held])
    return OpeningTotals(count, area, perimeter, _unique([o.source for o in held]))


# ---- the outer face of the outside walls (W1.331) -----------------------------------------------------------

@dataclass(frozen=True)
class OuterWall:
    """One wall of a closed floor, on its outer face. `height`: foot to where the wall stops."""
    id: str
    face: Line                          # the outer face as held
    length: Value                       # of the outside, with the small return where the wall beside it is thinner
    height: Value
    gross: Value                        # missing for a gable: no rectangle
    deducted: Value                     # openings held, as far as they lie on this face
    net: Value


@dataclass(frozen=True)
class OuterTotals:
    """The outside walls of one closed floor, in the order of its loop. `length` is the floor's `outer_girth`."""
    storey: str
    walls: tuple[OuterWall, ...]
    length: Value
    gross: Covered
    net: Covered                        # less the openings held; whether every opening was looked for is not known here
    sources: tuple[Source, ...]


def _mitred(loop, walls) -> list[tuple[str, Pt, Pt, float, list[Value]]]:
    """Each wall of a ring on middle lines: its outer face from corner to corner, its length and what that length rests on."""
    # a thickness given but not read: the measured one finds the other corners only, and every length it touches is missing
    ids, thick = [i for _, i in loop], {i: walls[i].thickness if t is None else t for i, t in _thick(walls, loop).items()}
    corners = _outer(loop, thick)
    n, out = len(ids), []
    for i, wid in enumerate(ids):
        (before, start), (end, after) = corners[i], corners[(i + 1) % n]
        prev, nxt = ids[i - 1], ids[(i + 1) % n]
        long = math.dist(start, end) + sum(math.dist(a, b) for a, b, other in ((before, start, prev), (end, after, nxt)) if thick[wid] > thick[other])          # a step is the thicker one's side
        out.append((wid, start, end, long, [v for x in (wid, prev, nxt) for v in (*_faces(walls[x]), walls[x].thickness_value)]))
    return out


def _shown(edges, walls, asked: Value) -> list[tuple[str, Pt, Pt, float, list[Value]]]:
    """Each wall of a ring by bodies, once: all of its outer face and its ends that shows; start and end are of the longest piece."""
    ids, n, out = [e.id for e in edges], len(edges), []
    for wid in dict.fromkeys(ids):
        mine = [k for k in range(n) if ids[k] == wid]
        near = dict.fromkeys(x for k in mine for x in (wid, ids[k - 1], ids[(k + 1) % n]))
        most = max((edges[k] for k in mine), key=lambda e: math.dist(e.start, e.end))
        out.append((wid, most.start, most.end, sum(math.dist(edges[k].start, edges[k].end) for k in mine),
                    [asked, *(v for x in near for v in (*_faces(walls[x]), walls[x].thickness_value))]))
    return out


def ring_parts(model: BimModel, storey: str) -> dict[str, tuple[float, float]]:
    """Of each wall on the way round a closed storey: its own part of the length along the middle, and of the length round the outside. Together
    they are both lengths. Of a ring by bodies an end that shows is a part of the side it stands in (`by_side`). An open storey raises KeyError."""
    loop, by = model.loop(storey), model.body_ring(storey)
    if by:
        inner = by_side(by[0].inner)
        return {i: ((outer + inner.get(i, 0.0)) / 2, outer) for i, outer in by_side(by[0].edges).items()}
    out: dict[str, tuple[float, float]] = {}
    long = [math.dist(c, loop[(n + 1) % len(loop)][0]) for n, (c, _) in enumerate(loop)]
    for middle, (i, *_, outer, _) in zip(long, _mitred(loop, model.walls), strict=True):
        was = out.get(i, (0.0, 0.0))
        out[i] = was[0] + middle, was[1] + outer
    return out


def way_round(model: BimModel, storey: str) -> tuple[list[tuple[str, Pt, Pt]], list[tuple[str, Pt, Pt]]] | None:
    """Where the length round the outside runs, piece by piece in order: the wall whose side it is, from, to. Together they are `outer_girth`, and by wall
    `ring_parts`. And where each of these walls shows in the rooms. None: an open storey, or a thickness that nobody read: there is no such length."""
    if not model.is_closed(storey) or outer_girth(model, storey).number is None:
        return None
    loop, by = model.loop(storey), model.body_ring(storey)
    if by:
        out, near = by[0].edges, by[0].inner
        return [(own, e.start, e.end) for own, e in owned(out)], [(e.id, e.start, e.end) for e in near if e.kind == "wall"]
    thick = _thick(model.walls, loop)
    corners, n, pieces, near = _outer(loop, thick), len(loop), [], []
    within = [_within(c, before, after) for c, before, after in _turns(loop, thick)]
    for k, (_, i) in enumerate(loop):
        before = loop[k - 1][1]
        pieces += [(max(before, i, key=thick.get), *corners[k]), (i, corners[k][1], corners[(k + 1) % n][0])]
        near.append((i, within[k][1], within[(k + 1) % n][0]))
    return [x for x in pieces if x[1] != x[2]], near


def outer_wall_areas(model: BimModel, storey: str) -> OuterTotals:
    """Each outside wall's outer face: length along the outside x foot to where the wall stops, less its openings. A top or a foot
    nobody read, and a gable, leave the wall out by name. An open storey raises KeyError."""
    loop, walls, by = model.loop(storey), model.walls, model.body_ring(storey)
    out, gross, net = [], [], []
    for wid, start, end, long, given in _shown(by[0].edges, walls, _asked(by[1])) if by else _mitred(loop, walls):
        length = _of(given, lambda long=long: long)
        w, height, middle = walls[wid], face_height(model, wid), g.midpoint(start, end)
        side = min((0, 1), key=lambda k, w=w, middle=middle: math.dist(middle, g.midpoint(*(w.face_a, w.face_b)[k])))
        if w.spans == "gable":
            area = off = left = Value(None, Basis.MISSING)
            why = lack = "a gable: no rectangle; " + ("its length is not known" if length.number is None else f"{long:.2f} m of wall under it")
        else:
            area = _of([length, height], lambda length=length, height=height: length.number * height.number)
            off = wall_areas(model, wid).deducted[side]
            left = _of([area, off], lambda area=area, off=off: max(0.0, area.number - off.number))
            why = "its top or its foot is not read" if length.number is not None else "its thickness, or that of a wall beside it, is not read"
            lack = why if area.number is None else "an opening with no size"
        out.append(OuterWall(wid, (w.face_a, w.face_b)[side], length, height, area, off, left))
        gross.append((wid, area, why))
        net.append((wid, left, lack))
    for wid in by[0].left_out if by else ():                  # a porch's, or round a pocket: held, and no part of the way round
        for each in (gross, net):
            each.append((wid, Value(None, Basis.MISSING), "an outside wall that is no part of the ring round the house"))
    sources = [s for i in dict.fromkeys(i for _, i in loop) for s in (walls[i].source, *(o.source for o in model.openings.values() if o.wall == i))]
    return OuterTotals(storey, tuple(out), outer_girth(model, storey), _cover(gross), _cover(net), _unique(sources))


# ---- partitions by type (W1.228) ----------------------------------------------------------------------------

@dataclass(frozen=True)
class LeftOut:
    """An element a total does not hold, and why."""
    id: str
    why: str
    question: str | None


@dataclass(frozen=True)
class Covered:
    """A total that says what it covers. While anything is left out it is printed as "at least", never as the total;
    with nothing covered it is missing, never 0."""
    total: Value
    covered: tuple[str, ...]
    left_out: tuple[LeftOut, ...]

    @property
    def is_whole(self) -> bool:
        return bool(self.covered) and not self.left_out


@dataclass(frozen=True)
class PartitionTotals:
    """The inside walls of one storey, type and status. `gross` is one side, on the mean face, openings left in."""
    storey: str
    type: str | None                    # None: type not given; never spread over the other types
    status: str | None                  # None: not said
    walls: tuple[str, ...]
    length: Covered                     # along the axis
    gross: Covered
    sources: tuple[Source, ...]


def partitions_by_type(model: BimModel) -> tuple[PartitionTotals, ...]:
    """Length and gross area of the inside walls by storey, type and status, in the order first held. An outside
    wall is no partition."""
    groups: dict[tuple[str, str | None, str | None], list[str]] = {}
    walls = model.walls
    for w in walls.values():
        if not w.external:
            groups.setdefault((w.storey, w.type, w.status), []).append(w.id)
    return tuple(PartitionTotals(
        storey, type_, status, tuple(ids),
        _cover([(i, _of(_faces(walls[i]), lambda i=i: walls[i].length), "length") for i in ids]),
        _cover([(i, *_gross(model, i)) for i in ids]),
        _unique([walls[i].source for i in ids])) for (storey, type_, status), ids in groups.items())


# ---- inside doors by size (W1.254) --------------------------------------------------------------------------

@dataclass(frozen=True)
class DoorTotals:
    """The doors in inside walls of one storey that share a printed size, leaf, fire rating and status."""
    storey: str
    size_of: str                        # "leaf" or "hole": whose printed size this is; "not printed": neither's
    width: float | None                 # metres, as printed
    height: float | None                # None: not printed
    leaf: str
    fire: str
    status: str | None                  # None: not said
    doors: tuple[str, ...]
    measured_widths: tuple[Value, ...]  # "not printed" only: each door's hole width as held
    sources: tuple[Source, ...]


def inside_doors_by_size(model: BimModel) -> tuple[DoorTotals, ...]:
    """The doors in inside walls, counted by storey, printed size, leaf, fire rating and status, in the order first
    held. The size is the leaf's where its width is printed, else the hole's where that is, else none: a width measured
    off the plan never makes a size group. Outside doors and openings with no door are not here."""
    groups: dict[tuple, list] = {}
    walls = model.walls
    for o in model.openings.values():
        if o.kind == "door" and not walls[o.wall].external:
            groups.setdefault((o.storey, *_printed_size(o), o.leaf, o.fire, o.status), []).append(o)
    return tuple(DoorTotals(*key, tuple(o.id for o in doors),
                            tuple(o.width for o in doors) if key[1] == "not printed" else (),
                            _unique([o.source for o in doors])) for key, doors in groups.items())


def _printed_size(o) -> tuple[str, float | None, float | None]:
    def printed(v: Value) -> float | None:
        return round(v.number, 3) if v.basis in (Basis.DIMENSIONED, Basis.SCHEDULE) else None

    if o.leaf_size is not None and printed(o.leaf_size.width) is not None:
        return "leaf", printed(o.leaf_size.width), printed(o.leaf_size.height)
    if printed(o.width) is not None:
        return "hole", printed(o.width), printed(o.height)
    return "not printed", None, None


# ---- floors and ceilings by room (W1.232) -------------------------------------------------------------------

@dataclass(frozen=True)
class RoomTotals:
    """The rooms of one storey. Linings are not held yet: each area is to the walls' faces."""
    storey: str
    rooms: tuple[str, ...]
    floor: Covered
    ceiling: Covered                    # flat ceilings only; the others are left out by name
    no_floor: tuple[str, ...]           # a stair or a void: neither floor nor ceiling
    sources: tuple[Source, ...]


def floor_area(model: BimModel, rid: str) -> Value:
    """The room's floor, m2: the area inside its outline less the holes cut in it. Assumed, with the question, when the outline or a wall
    it runs along is assumed, whatever the sheet prints; the printed area, assumed too, only where the room has no outline
    (bim-model-inside.md, "A print beside its space"). Where a person said how much of a room is floor,
    that, and no surer than the outline and the holes that come off beside it."""
    if rid in model.floor_said and has_own_floor(model.rooms[rid]):
        off = holes_off(model.rooms[rid], list(model.rooms.values()), [model.holes[i] for i in holes_in_floor(model, rid)])
        return _of([_outline(model, rid), *(Value(0.0, x.basis, x.question) for x in off), said := model.floor_said[rid].floor], lambda: said.number)
    return _area_less(model, rid, holes_in_floor(model, rid))


def floor_is_printed(model: BimModel, rid: str) -> bool:
    """Whether `floor_area` gives the area the sheet prints, not the one inside the outline: the source to name beside the number."""
    return _print_stands(model, rid)


def ceiling_area(model: BimModel, rid: str) -> Value:
    """The room's ceiling if it is flat, m2: as its floor, less the holes in the floor above and its own roof lights, and not the holes in its own floor. Its basis is no better
    than that of what told us it is flat."""
    area, told = _area_less(model, rid, holes_in_ceiling(model, rid), lights_in_ceiling(model, rid)), model.rooms[rid].ceiling_told
    if told is None or told.basis not in (*UNANSWERED, Basis.BY_EYE, Basis.SAID):
        return area
    return _of([area, Value(0.0, told.basis, told.question)], lambda: area.number)


def said_ceiling_area(model: BimModel, rid: str, stay: Collection[str] = ()) -> Value | None:
    """The ceiling over the floor a person gave in a space held with none, only where the person said that it has one. All of the space: its size less
    what another room covers and what is open to the floor above; a hole in its own floor stays in, as in `ceiling_area`. A part: as large as that floor, but no more than that.
    `stay`: the holes above that stay in (bim-model-inside.md, "Floor that a person gave")."""
    x, v = model.floor_said.get(rid), said_floor_area(model.floor_said, rid)
    if v is None or not x.has_ceiling:
        return None
    off = [model.holes[i] for i in holes_in_ceiling(model, rid) if i not in stay]
    closed = free_area(model.rooms[rid], list(model.rooms.values()), [], [h.below for h in off])
    whole = v.number >= most_floor(model, rid) - ROUND_M2
    if not whole and closed >= v.number - ROUND_M2:
        return v
    return _of([v, *(Value(0.0, h.basis, h.question) for h in off), *(Value(0.0, h.under.basis, h.under.question) for h in off)], lambda: closed)


def which_part_is_open(model: BimModel, rid: str) -> bool:
    """A person gave a part of the space as floor with a ceiling, and some of the space is open to the floor above: nobody knows whether the floor given lies there."""
    x = model.floor_said.get(rid)
    return bool(x and x.floor.number and x.has_ceiling and x.floor.number < most_floor(model, rid) - ROUND_M2 and holes_in_ceiling(model, rid))


def holes_in_floor(model: BimModel, rid: str) -> dict[str, float]:
    """The holes cut in the room's floor, and the m2 each takes off it."""
    r = model.rooms[rid]
    return _shared(r, {h.id: h.outline for h in model.holes.values() if h.storey in r.storeys})


def holes_in_ceiling(model: BimModel, rid: str) -> dict[str, float]:
    """The holes in the floor above that open over the room, and the m2 each takes off its ceiling."""
    r = model.rooms[rid]
    return _shared(r, {h.id: h.below for h in model.holes.values() if h.under and h.under.storey in r.storeys})


def lights_in_ceiling(model: BimModel, rid: str) -> dict[str, float]:
    """The roof lights held in the room's own ceiling, and the m2 each takes off it: not what a hole in the floor above has opened already."""
    r = model.rooms[rid]
    if not r.loops:
        return {}
    open_ = [[model.holes[i].below] for i in holes_in_ceiling(model, rid)]
    each = {h.id: g.area_where([r.points, [list(h.outline)], *open_], lambda s: s[0] and s[1] and not any(s[2:]))[0] for h in model.ceiling_holes.values() if h.room == rid}
    return {i: a for i, a in each.items() if a > 1e-4}


def _shared(r, outlines: dict[str, Iterable[Pt]]) -> dict[str, float]:
    each = {i: g.shared_area(r.points, [list(o)]) for i, o in outlines.items()} if r.loops else {}
    return {i: a for i, a in each.items() if a > 1e-4}


def _outline(model: BimModel, rid: str) -> Value:
    r = model.rooms[rid]
    along = dict.fromkeys(e.id for loop in r.loops for e in loop if e.kind in ("wall", "end"))
    return _of([Value(0.0, r.outline_basis, r.outline_question), *(v for i in along for v in _faces(model.walls[i]))], lambda: r.outline_area)


def _print_stands(model: BimModel, rid: str) -> bool:
    r = model.rooms[rid]
    return not r.loops and r.printed_area is not None and r.printed_area.number is not None


def _area_less(model: BimModel, rid: str, off: dict[str, float], lights: Mapping[str, float] = MappingProxyType({})) -> Value:
    r, outline, holes = model.rooms[rid], _outline(model, rid), [model.holes[i] for i in off]
    if _print_stands(model, rid):
        return Value(r.printed_area.number, Basis.ASSUMED, outline.question)
    cut = [Value(0.0, h.basis, h.question) for h in holes]
    if any(h.storey not in r.storeys for h in holes):         # over a ceiling: the place on this plan counts too
        cut += [Value(0.0, h.under.basis, h.under.question) for h in holes]
    cut += [Value(0.0, model.ceiling_holes[i].basis, model.ceiling_holes[i].question) for i in lights]
    return _of([outline, *cut], lambda: r.outline_area - sum(off.values()) - sum(lights.values()))


def rooms_by_storey(model: BimModel) -> tuple[RoomTotals, ...]:
    """Floor and ceiling area over the rooms of each storey, in the order first held. A room across two parts of a floor
    is counted once, on the storey it was offered on."""
    groups: dict[str, list] = {}
    for r in model.rooms.values():
        groups.setdefault(r.storey, []).append(r)
    out = []
    for storey, rooms in groups.items():
        has = [r for r in rooms if r.ceiling != "none"]
        floor = {r.id: floor_area(model, r.id) for r in has}
        out.append(RoomTotals(
            storey, tuple(r.id for r in rooms), _cover([(i, v, "no outline and no printed area") for i, v in floor.items()]),
            _cover([(r.id, ceiling_area(model, r.id), "no outline and no printed area") if r.ceiling == "flat" else
                    (r.id, Value(None, Basis.MISSING), f"ceiling {r.ceiling}") for r in has]),
            tuple(r.id for r in rooms if r.ceiling == "none"), _unique([r.source for r in rooms])))
    return tuple(out)


# ---- helpers ------------------------------------------------------------------------------------------------

def _faces(w) -> list[Value]:
    return [Value(0.0, w.basis, w.question)]


def _gross(model: BimModel, wid: str) -> tuple[Value, str]:
    """The wall's gross area on its mean face, and what is missing when it has none."""
    if model.walls[wid].spans == "gable":
        return Value(None, Basis.MISSING), "a gable: no rectangle"
    return _mean(face_areas(model, wid)), "height missing"


def _cover(each: list[tuple[str, Value, str]]) -> Covered:
    """The sum over the elements with a number; the others are named with why. Nothing to sum is missing, never 0."""
    if not each:
        return Covered(Value(None, Basis.MISSING), (), ())
    known = [(i, v) for i, v, _ in each if v.number is not None]
    out = tuple(LeftOut(i, why, v.question) for i, v, why in each if v.number is None)
    total = _sum([v for _, v in known]) if known else _of([v for _, v, _ in each], lambda: 0.0)
    return Covered(total, tuple(i for i, _ in known), out)


def _asked(question: str) -> Value:
    return Value(0.0, Basis.ASSUMED, question)


def _walls_basis(model: BimModel, loop) -> list[Value]:
    walls = model.walls
    return [Value(0.0, walls[i].basis, walls[i].question) for _, i in loop]


def _of(inputs: list[Value], number) -> Value:
    """The answer's basis from its inputs: missing wins, then assumed, read by eye, said; else calculated."""
    for basis in (Basis.MISSING, Basis.ASSUMED, Basis.BY_EYE, Basis.SAID):
        hit = [v for v in inputs if v.basis is basis]
        if hit:
            q = next((v.question for v in hit if v.question is not None), None)
            return Value(None if basis is Basis.MISSING else number(), basis, q)
    return Value(number(), Basis.CALCULATED)


def _sum(values: list[Value]) -> Value:
    """The sum of the values, with the basis `_of` gives; nothing to add is a calculated 0."""
    return _of(values, lambda: sum(v.number for v in values))


def _mean(pair: tuple[Value, Value]) -> Value:
    return _of(list(pair), lambda: (pair[0].number + pair[1].number) / 2)


def _held_walls(model: BimModel, wall_ids: Iterable[str] | None) -> list[str]:
    """The wall ids named, each once, in order (all when none); one not held raises KeyError, never a made-up
    zero."""
    walls = model.walls
    if wall_ids is None:
        return list(walls)
    if isinstance(wall_ids, str):
        raise KeyError(f"wall ids come as a list, not the one string {wall_ids!r}")
    ids = list(dict.fromkeys(wall_ids))
    for i in ids:
        if i not in walls:
            raise KeyError(f"wall {i} is not in the BIM model")
    return ids


def _along(w, face) -> tuple[float, float]:
    """Where the face lies along the wall's axis, metres from the wall's start (the axis when no face is kept)."""
    if face is None:
        return 0.0, w.length
    ux, uy = (w.end[0] - w.start[0]) / w.length, (w.end[1] - w.start[1]) / w.length
    s = sorted((p[0] - w.start[0]) * ux + (p[1] - w.start[1]) * uy for p in face)
    return s[0], s[1]


def _clip(start: float, size: float, lo: float, hi: float) -> tuple[float, float]:
    """The part of the run from `start`, `size` long, that lies between `lo` and `hi` (empty: both ends equal)."""
    a, b = max(start, lo), min(start + size, hi)
    return (a, max(a, b))


def _covered(rects: list[tuple[tuple[float, float], tuple[float, float]]]) -> float:
    """The area the rectangles cover together, m2: a strip two of them share counts once."""
    xs = sorted({x for (x0, x1), _ in rects for x in (x0, x1)})
    area = 0.0
    for x0, x1 in zip(xs, xs[1:], strict=False):
        spans = sorted(y for (a, b), y in rects if a <= x0 and b >= x1 and y[1] > y[0])
        up, top = 0.0, -math.inf
        for y0, y1 in spans:
            up += max(0.0, y1 - max(y0, top))
            top = max(top, y1)
        area += (x1 - x0) * up
    return area


def _shape(o) -> list[Value]:
    return [Value(0.0, Basis.ASSUMED, o.shape_question)] if o.shape == "arched" else []


def _unique(sources: list[Source]) -> tuple[Source, ...]:
    return tuple(dict.fromkeys(sources))


def _perimeter(poly: list[Pt]) -> float:
    return sum(math.dist(a, poly[(i + 1) % len(poly)]) for i, a in enumerate(poly))


def _thick(walls, loop) -> dict[str, float]:
    return {i: walls[i].thickness_value.number for _, i in loop}


def _outer(loop, thick: dict[str, float]) -> list[tuple[Pt, Pt]]:
    """The loop's corners moved out: edge i (corner i to i + 1) moves out by its wall's half thickness. For each corner, where the
    edge before it ends and where the next one starts: one point, but at a step."""
    return [_corner(*x) for x in _turns(loop, thick)]


def _turns(loop, thick: dict[str, float]) -> list[tuple[Pt, tuple[Pt, Pt, float], tuple[Pt, Pt, float]]]:
    """Each corner of the loop, with the edge before it and the one after: its direction, the way out, its half thickness."""
    corners = [c for c, _ in loop]
    n = len(corners)
    s = sum(g.cross(corners[i], corners[(i + 1) % n]) for i in range(n))
    edges = []
    for i, (p, wid) in enumerate(loop):
        q = corners[(i + 1) % n]
        dx, dy = g.sub(q, p)
        length = math.hypot(dx, dy)
        out = (dy / length, -dx / length) if s > 0 else (-dy / length, dx / length)
        edges.append(((dx / length, dy / length), out, thick[wid] / 2))
    return [(corners[i], edges[i - 1], edges[i]) for i in range(n)]


def _within(c: Pt, before: tuple[Pt, Pt, float], after: tuple[Pt, Pt, float]) -> tuple[Pt, Pt]:
    """Where two walls that meet at c end in the room: where their inner faces cross, or, nearly in line, each square to c."""
    (d, out, half), (e, other, half_) = before, after
    p, q = (tuple(x - n * h for x, n in zip(c, o, strict=True)) for o, h in ((out, half), (other, half_)))
    turn = g.cross(d, e)
    if abs(turn) < math.sin(math.radians(TURN_DEG)):
        return p, q
    t = g.cross(g.sub(q, p), e) / turn
    at = (p[0] + d[0] * t, p[1] + d[1] * t)
    return at, at


TURN_DEG = 20.0                       # outside walls that turn by so much make a true corner; by less they may be meant to run in line


def _corner(c: Pt, before: tuple[Pt, Pt, float], after: tuple[Pt, Pt, float]) -> tuple[Pt, Pt]:
    """Where two walls that meet at c end on the outside; each: its direction, the way out, its half thickness. Their outer lines cross there.
    But of two walls nearly in line and unlike in thickness the lines cross far from c. There the thicker wall ends square, a step, and it
    lies the nearer to c the more they are in line (W1.506)."""
    thick, thin = (before, after) if before[2] >= after[2] else (after, before)
    (along, out, half), (_, other, less) = thick, thin
    lean, cos = g.dot(along, other), g.dot(out, other)
    # how much the thicker one stands over the other's line at c: half x cos - less, free of rounding where the two are in line
    over = half - less - half * math.dist(out, other) ** 2 / 2

    def at(far: float, up: float) -> Pt:
        """So far along the thicker wall from c, and so far out from its middle line."""
        return c[0] + along[0] * far + out[0] * up, c[1] + along[1] * far + out[1] * up
    far = -over / lean if lean else 0.0                                         # where the lines cross
    turn = math.degrees(math.atan2(abs(lean), cos)) / TURN_DEG
    if over <= 0 or turn >= 1:                                                  # beyond both walls, or inside both; or a true corner
        return at(far, half), at(far, half)
    most = half * turn / (1 - turn)                                             # none in line, and no limit at a true corner: so nothing jumps
    far = max(-most, min(most, far))
    end, step = at(far, half), at(far, (less - far * lean) / cos)
    return (end, step) if thick is before else (step, end)


__all__ = ["way_round", "AreaTotals", "Covered", "LeftOut", "OpeningTotals", "OuterTotals", "OuterWall", "PartitionTotals", "RoomTotals", "WallAreas", "ceiling_area", "centre_line", "centre_line_by_state", "face_areas", "face_height", "floor_area", "holes_in_ceiling", "holes_in_floor",
           "opening_area", "opening_perimeter", "opening_totals", "outer_girth", "outer_girth_by_state", "outer_wall_areas", "partitions_by_type", "rooms_by_storey", "said_ceiling_area", "total_wall_areas", "wall_areas",
           "wall_height", "walls_by_state", "which_part_is_open"]
