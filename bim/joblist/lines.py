"""The BIM model to the lines of a list (design: architecture/design/quantities.md, "What each line is"). Plain code, read only; it knows no measuring standard.

Every line names the elements it was read from, how, its basis and its questions. What was not found is no line, never a 0.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel, Opening, Room, Source, Value
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.joblist import held as h

FLOOR, CEILING, PERIMETER = "Floor area", "Ceiling area", "Room perimeter less doors (for skirting)"
INSIDE_DOOR, OUTSIDE_DOOR = "Inside door", "Outside door"
INSIDE_WALL, OUTSIDE_WALL, ROUND = "Inside wall, length along the middle", "Outside wall, length along the middle", "Outside wall, length round the outside"
TOTAL, HOUSE = "All rooms listed", "Whole house"
BANDS_MM = (0, 60, 120, 200, 280)                             # inside walls grouped by drawn thickness, finishes included
BESIDE_M = (0.05, 0.1, 0.2, 0.3)                              # how far off a wall's face a door looks for the room it opens to
NOT_ON_LINES = (h.LEVEL, h.STATUS, h.SCALE, h.FINISH)         # questions about the whole house: said once, not on every line


@dataclass(frozen=True)
class Line:
    storey: str
    item: str
    what: str                             # the room, size or band
    quantity: float
    unit: str
    basis: Basis
    elements: tuple[str, ...]
    sources: tuple[Source, ...]
    how: str
    questions: tuple[str, ...] = ()       # causes, in plain words
    room: str | None = None               # the room it is about, so two readings can be paired by place

    @property
    def sure(self) -> bool:
        return self.basis not in (Basis.ASSUMED, Basis.MISSING)

    @property
    def key(self) -> tuple[str, str, str]:
        return self.storey, self.item, self.room or self.what


def lines(m: BimModel) -> list[Line]:
    """Every line, storey by storey, then the house's totals."""
    out: list[Line] = []
    for st in m.storeys:
        listed = [r for r in m.rooms.values() if r.storey == st and is_listed(r)]
        out += _rooms(m, st, listed) + _doors(m, st) + _walls(m, st)
    if len(m.storeys) > 1:
        for item in (FLOOR, CEILING):
            each = [x for x in out if x.item == item and x.room is None]
            if each:
                out.append(_total(HOUSE, item, each, [x for x in out if x.item == item and x.room is not None]))
    return out


def totals_again(lines: Sequence[Line]) -> list[Line]:
    """The totals, once some of the rooms' lines have become questions: what of a total is sure is said anew. A total's own question stays."""
    out = []
    for x in lines:
        if x.what == TOTAL:
            rooms = [r for r in lines if r.item == x.item and r.room is not None and x.storey in (r.storey, HOUSE)]
            new = _total(x.storey, x.item, rooms, rooms)
            own = tuple(c for c in x.questions if c not in new.questions)
            x = replace(new, quantity=x.quantity, basis=Basis.ASSUMED if own else new.basis, questions=(*new.questions, *own))
        out.append(x)
    return out


def is_listed(r: Room) -> bool:
    """A stair or void has no floor; a scrap under 0.25 m2 is no room. Both are questions."""
    return r.ceiling != "none" and (r.outline_area or 0.0) >= h.SCRAP_M2


def called(m: BimModel, r: Room) -> str:
    """The room's name as printed; two names: both. None: what else the sheet prints there."""
    if r.names:
        return " + ".join(r.names) + (" (one open space)" if len(r.names) > 1 else "")
    prints = next((c.split('"')[1] for c in _asked(m, r.id) if c.startswith(h.NO_NAME) and '"' in c), None)
    return "Room with no name read" + (f' (sheet prints "{prints}")' if prints else "")


def _asked(m: BimModel, *ids: str) -> list[str]:
    return [q.cause for q in m.questions.values() if set(ids) & set(q.elements)]


def _rooms(m: BimModel, st: str, rooms: Sequence[Room]) -> list[Line]:
    out: dict[str, list[Line]] = {FLOOR: [], CEILING: [], PERIMETER: []}
    for r in rooms:
        asked = [c for c in _asked(m, r.id) if c not in NOT_ON_LINES and c != h.CEILING]
        area, name = qty.floor_area(m, r.id), called(m, r)
        if area.number is None:
            continue                                          # no outline: held, and asked about
        along = _along(r)
        out[FLOOR].append(Line(st, FLOOR, name, area.number, "m2", area.basis, (r.id,), (r.source,), "area inside the walls, scaled", tuple(asked), r.id))
        out[CEILING].append(Line(st, CEILING, name, area.number, "m2", area.basis if r.ceiling == "flat" else Basis.ASSUMED, (r.id,), (r.source,),
                                 "taken as the floor area: nothing on the sheet says otherwise", tuple(asked) + (() if r.ceiling == "flat" else (h.CEILING,)), r.id))
        v, doors = skirting(m, r.id)
        if v.number is not None:
            open_side = [c for c in (h.JOINED,) if c in asked]
            out[PERIMETER].append(Line(st, PERIMETER, name, v.number, "m", v.basis, (r.id, *along, *doors), (r.source, *(m.openings[d].source for d in doors)),
                                       f"round the room along its walls, less {len(doors)} door opening(s)" + ("; the open side is left out" if open_side else ""),
                                       tuple(dict.fromkeys(asked + [c for c in _asked(m, *doors) if c.startswith("Please check")])), r.id))
    totals = [_total(st, item, out[item], out[item]) for item in out if out[item]]
    return [x for item in out for x in out[item]] + totals


def _total(st: str, item: str, parts: Sequence[Line], rooms: Sequence[Line]) -> Line:
    sure = sum(x.quantity for x in rooms if x.sure)
    basis = Basis.CALCULATED if all(x.sure for x in parts) else Basis.ASSUMED
    said = f"the {len(rooms)} rooms added up" + ("" if basis is not Basis.ASSUMED or not sure else f"; {sure:.2f} {parts[0].unit} of it is sure")
    return Line(st, item, TOTAL, sum(x.quantity for x in parts), parts[0].unit, basis, tuple(dict.fromkeys(e for x in parts for e in x.elements)),
                _once(s for x in parts for s in x.sources), said, tuple(dict.fromkeys(c for x in parts for c in x.questions)))


def _along(r: Room) -> tuple[str, ...]:
    return tuple(dict.fromkeys(e.id for loop in r.loops for e in loop if e.kind in ("wall", "end")))


def sides(m: BimModel, o: Opening) -> tuple[str | None, str | None]:
    """The room on each side of an opening."""
    w = m.walls[o.wall]
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    at = o.offset.number + (o.width.number or 0.0) / 2
    p = (w.start[0] + u[0] * at, w.start[1] + u[1] * at)
    out = []
    for way in (1, -1):
        spots = [(p[0] - u[1] * way * (w.thickness / 2 + d), p[1] + u[0] * way * (w.thickness / 2 + d)) for d in BESIDE_M]
        out.append(next((r.id for q in spots for r in m.rooms.values() if r.storey == o.storey and is_listed(r) and r.loops and g.point_in(q, r.points)), None))
    return out[0], out[1]


def skirting(m: BimModel, rid: str) -> tuple[Value, tuple[str, ...]]:
    """Round the room along walls and boxings, less the hole of each door and open way in them; and those openings. A side with no wall is left out."""
    r = m.rooms[rid]
    doors = [o for o in m.openings.values() if o.storey == r.storey and o.kind != "window" and o.wall in _along(r) and rid in sides(m, o)]
    if any(o.width.number is None for o in doors):
        return Value(None, Basis.MISSING, m.rooms[rid].outline_question), tuple(o.id for o in doors)
    whole = sum(g.length((e.start, e.end)) for loop in r.loops for e in loop if e.kind not in ("open", "assumed"))
    guess = [q for b, q in ((r.outline_basis, r.outline_question), *((o.width.basis if o.width.basis is Basis.ASSUMED else o.offset.basis,
                                                                      o.width.question or o.offset.question) for o in doors)) if b is Basis.ASSUMED]
    return (Value(whole - sum(o.width.number for o in doors), Basis.ASSUMED if guess else Basis.CALCULATED, guess[0] if guess else None),
            tuple(o.id for o in doors))


def _doors(m: BimModel, st: str) -> list[Line]:
    """Doors with one leaf, size and fire rating are one line. The size is the leaf's; an outside door's is its hole's."""
    groups: dict[tuple, list[Opening]] = {}
    for o in m.openings.values():
        if o.storey == st and o.kind == "door":
            groups.setdefault((m.walls[o.wall].external, _size(o), _doubted(m, o)), []).append(o)
    out = []
    for (outside, size, doubt), doors in sorted(groups.items(), key=lambda x: x[0]):
        ids = tuple(o.id for o in doors)
        out.append(Line(st, OUTSIDE_DOOR if outside else INSIDE_DOOR, size, len(doors), "nr", Basis.ASSUMED if doubt else Basis.CALCULATED, ids,
                        _once(o.source for o in doors), "counted" + (f": {', '.join(o.mark for o in doors)}" if all(o.mark for o in doors) else ""),
                        tuple(c for c in _asked(m, *ids) if c not in NOT_ON_LINES)))
    return out


def _doubted(m: BimModel, o: Opening) -> bool:
    size = o.leaf_size.width if o.leaf_size else o.width
    return size.basis in (Basis.ASSUMED, Basis.MISSING) or any(c.startswith("Please check") for c in _asked(m, o.id))


def _size(o: Opening) -> str:
    def mm(w: Value, x: Value) -> str:
        return f"{w.number * 1000:.0f} x {x.number * 1000:.0f} mm" if x.number is not None else f"{w.number * 1000:.0f} mm wide, height not printed"
    fire = "" if o.fire in ("not said", "none") else f", fire rating {o.fire}"
    if o.leaf_size is not None:
        leaf = {"pair": "pair, both leaves together ", "single": "single leaf ", "sliding": "sliding leaf "}.get(o.leaf, "leaf ")
        return leaf + mm(o.leaf_size.width, o.leaf_size.height) + fire
    seen = "as the schedule prints it" if o.width.basis is Basis.SCHEDULE else "as drawn: no size printed"
    return f"opening {mm(o.width, o.height)}, {seen}{fire}"


def _walls(m: BimModel, st: str) -> list[Line]:
    out = []
    walls = [w for w in m.walls.values() if w.storey == st]
    for lo, hi in zip(BANDS_MM, (*BANDS_MM[1:], None), strict=True):
        band = [w for w in walls if not w.external and lo <= round(w.thickness * 1000, 6) and (hi is None or round(w.thickness * 1000, 6) < hi)]
        if band:
            out.append(_length(m, st, INSIDE_WALL, _band(lo, hi), band, sum(w.length for w in band), "each wall along its middle, added up; door openings not taken off; "
                               + f"thickness as drawn {_range(band)}", False))
    outside = [w for w in walls if w.external]
    if outside and m.is_closed(st):
        ring = [m.walls[i] for i in dict.fromkeys(i for _, i in m.loop(st))]
        for item, v, how in ((OUTSIDE_WALL, qty.centre_line(m, st), "round the ring of outside walls, along the middle"),
                             (ROUND, qty.outer_girth(m, st), "round the outside face of the ring of outside walls")):
            out.append(_length(m, st, item, "all", ring, v.number, f"{how}; openings not taken off; thickness as drawn {_range(ring)}", False))
    elif outside:
        out.append(_length(m, st, OUTSIDE_WALL, "all", outside, sum(w.length for w in outside),
                           f"the outside walls read, added up: they do not all meet; openings not taken off; thickness as drawn {_range(outside)}", True))
    return out


def _length(m: BimModel, st: str, item: str, what: str, walls, number: float, how: str, rough: bool) -> Line:
    ids = tuple(w.id for w in walls)
    guess = rough or any(w.basis is Basis.ASSUMED for w in walls)
    return Line(st, item, what, number, "m", Basis.ASSUMED if guess else Basis.CALCULATED, ids, _once(w.source for w in walls), how,
                tuple(c for c in _asked(m, *ids) if c not in NOT_ON_LINES))


def _band(lo: int, hi: int | None) -> str:
    return f"{lo} mm thick and over" if hi is None else f"under {hi} mm thick" if not lo else f"{lo} to {hi} mm thick"


def _range(walls) -> str:
    t = sorted(round(w.thickness * 1000) for w in walls)
    return f"{t[0]} mm" if t[0] == t[-1] else f"{t[0]} to {t[-1]} mm"


def _once(sources) -> tuple[Source, ...]:
    return tuple(dict.fromkeys(sources))


__all__ = ["Line", "called", "is_listed", "lines", "sides", "skirting", "totals_again"]
