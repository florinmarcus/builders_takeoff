"""The BIM model to the lines of a list (design: architecture/design/quantities.md, "What each line is"). Plain code, read only; it knows no measuring standard.

Every line names the elements it was read from, how, its basis and its questions. What was not found is no line, never a 0.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

from bim.bimmodel import Basis, BimModel, Opening, Room, Source, Value
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h

FLOOR, CEILING, PERIMETER = "Floor area", "Ceiling area", "Room perimeter less doors (for skirting)"
INSIDE_DOOR, OUTSIDE_DOOR = "Inside door", "Outside door"
INSIDE_WALL, OUTSIDE_WALL, ROUND = "Inside wall, length along the middle", "Outside wall, length along the middle", "Outside wall, length round the outside"
TOTAL, HOUSE = "All rooms listed", "Whole house"
QUESTION = (Basis.ASSUMED, Basis.MISSING)                     # a line of either is a question, and so is a total that holds it
BANDS_MM = (0, 60, 120, 200, 280)                             # inside walls grouped by drawn thickness, finishes included
IN_M = 0.03                                                   # this far in from a wall, a hole that runs along it has begun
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
    waits: tuple[int, ...] = ()           # the questions to the estimator it waits for, by number
    apart: bool = False                   # listed, and in no total
    doubt: bool = False                   # doors: the ones in doubt, a line of their own beside the clear ones of that size
    own: tuple[tuple[str, str], ...] = ()  # a total's own doubts, beyond its lines': what was found, and the question

    @property
    def clear(self) -> bool:
        """Measured by code or said by the estimator, and nothing we know speaks against it: not that anyone checked it. What was read by eye is
        not clear; nor is what waits for an answer."""
        return self.basis not in (*QUESTION, Basis.BY_EYE) and not self.waits

    @property
    def key(self) -> tuple[str, str, str, bool]:
        """What no other line of the list has: `keyed` raises when two share one."""
        return self.storey, self.item, self.room or self.what, self.doubt


def keyed(lines: Sequence[Line], room: Callable[[str], str] = str) -> dict[tuple[str, str, str, bool], Line]:
    """The lines by key, `room` naming each room as another reading does. Two with one key are an error: one would stand for the other."""
    out = {}
    for x in lines:
        key = replace(x, room=room(x.room)).key if x.room else x.key
        if key in out:
            raise ValueError(f"two lines of the list have one key: {key}")
        out[key] = x
    return out


def lines(m: BimModel, asks: Sequence[ak.Ask] = ()) -> list[Line]:
    """Every line, storey by storey, then the house's totals. `asks`: the questions put to the estimator, as the BIM model was built with."""
    out: list[Line] = []
    for st in m.storeys:
        listed = [r for r in m.rooms.values() if r.storey == st and is_listed(r)]
        out += _rooms(m, st, listed, asks) + _doors(m, st) + _walls(m, st)
    out = with_totals([_scaled(x, asks) for x in out])
    keyed(out)                                                # no two may share a key
    return out


def with_totals(lines: Sequence[Line]) -> list[Line]:
    """The lines with their totals worked out anew: each storey's after its last room's line of that item, the house's at the end. The one place
    where a total gets its state: the worst of its lines', joined with the doubts of its own it had."""
    own = [x for x in lines if x.what != TOTAL]
    had = {(x.storey, x.item): x.own for x in lines if x.what == TOTAL}
    out, storeys = [], list(dict.fromkeys(x.storey for x in own))
    for n, x in enumerate(own):
        out.append(x)
        after = own[n + 1] if n + 1 < len(own) else None
        if x.room is not None and (after is None or after.room is None or after.storey != x.storey):
            for item in (FLOOR, CEILING, PERIMETER):
                rooms = [y for y in own if y.item == item and y.storey == x.storey]
                out += [_total(x.storey, item, rooms, had.get((x.storey, item), ()))] if any(not y.apart for y in rooms) else []
    if len(storeys) > 1:
        for item in (FLOOR, CEILING, PERIMETER):
            rooms = [x for x in own if x.item == item]
            of = tuple((f"the {x.storey} total is a question of its own", c) for x in out if x.what == TOTAL and x.item == item for _, c in x.own)
            out += [_total(HOUSE, item, rooms, had.get((HOUSE, item), ()), of)] if any(not y.apart for y in rooms) else []
    return out


def doubted(lines: Sequence[Line], found: Callable[[Line], tuple[str, str] | None]) -> list[Line]:
    """The one way to doubt lines already made. `found`: what speaks against a line, and the question; None: nothing. Every total follows."""
    out = []
    for x in lines:
        if (f := found(x)) is None:
            out.append(x)
        elif x.what == TOTAL:
            out.append(replace(x, own=tuple(dict.fromkeys((*x.own, f)))))
        else:
            out.append(replace(x, basis=Basis.ASSUMED, how="; ".join(s for s in (x.how, f[0]) if s), questions=tuple(dict.fromkeys((*x.questions, f[1])))))
    return with_totals(out)


def is_listed(r: Room) -> bool:
    """A stair or void has no floor; a scrap under 0.25 m2 is no room. Both are questions."""
    return r.ceiling != "none" and (r.outline_area or 0.0) >= h.SCRAP_M2


def called(m: BimModel, r: Room) -> str:
    """The room's name as printed; two names: both. None: what else the sheet prints there."""
    if r.names:
        return " + ".join(r.names) + (" (one open space)" if len(r.names) > 1 else "")
    prints = _prints(m, r)
    return "Room with no name read" + (f' (sheet prints "{", ".join(prints)}")' if prints else "")


def _prints(m: BimModel, r: Room) -> tuple[str, ...]:
    """The texts the sheet prints in a room with no name read: what a question may call it by, as when the BIM model was built."""
    return next((h.texts_in(c) for c in _asked(m, r.id) if c.startswith(h.NO_NAME)), ())


def _asked(m: BimModel, *ids: str) -> list[str]:
    return [q.cause for q in m.questions.values() if set(ids) & set(q.elements)]


def _rooms(m: BimModel, st: str, rooms: Sequence[Room], asks: Sequence[ak.Ask]) -> list[Line]:
    out: dict[str, list[Line]] = {FLOOR: [], CEILING: [], PERIMETER: []}
    for r in rooms:
        area, name = qty.floor_area(m, r.id), called(m, r)
        if area.number is None:
            continue                                          # no outline: held, and asked about
        mine = {q.kind: q for q in asks if _about(m, r, q.rooms) or _parted(m, r, q)}
        texts = {q.text for q in asks}
        waits = {i: tuple(q.number for k, q in mine.items() if q.waits and i in ITEMS[k]) for i in out}
        asked = [c for c in _asked(m, r.id) if c not in NOT_ON_LINES and c not in (h.CEILING, h.OPEN_ABOVE, h.ALL_HOLE) and c not in texts]
        on = {FLOOR: [c for c in asked if not c.startswith(h.CEILING_HOLE)], CEILING: [c for c in asked if not c.startswith(h.FLOOR_HOLE)]}
        on[PERIMETER] = on[FLOOR]
        hole = {i: any(c.startswith((h.FLOOR_HOLE, h.CEILING_HOLE)) for c in on[i]) for i in out}
        along, seen = _along(r), _once(m.walls[i].source for i in _along(r) if m.walls[i].basis is Basis.BY_EYE)
        apart = mine.get(ak.APART)

        def line(item: str, number: float, unit: str, basis: Basis, elements, sources, how: str, causes=(), st=st, name=name, r=r, on=on, waits=waits, hole=hole, apart=apart, out_for_now=False) -> None:
            out[item].append(Line(st, item, name, number, unit, Basis.ASSUMED if hole[item] else basis, elements, _once(sources), how, tuple(dict.fromkeys([*on[item], *causes])),
                                  r.id, waits[item], out_for_now or (apart is not None and apart.choice == "apart")))
        by = "area inside the walls" + (", part of them read by eye" if seen else "") + ", scaled"
        cut, over = qty.holes_in_floor(m, r.id), qty.holes_in_ceiling(m, r.id)
        top = qty.ceiling_area(m, r.id)
        if area.number >= h.SCRAP_M2:
            line(FLOOR, area.number, "m2", area.basis, (r.id, *cut), (r.source, *seen, *(m.holes[i].source for i in cut)), by + _less(m, cut, "the hole in it"))
        told = r.ceiling_told
        drawn = told is not None and r.ceiling == "flat"
        basis = Basis.ASSUMED if not drawn else top.basis
        if top.number >= h.SCRAP_M2:
            line(CEILING, top.number, "m2", basis, (r.id, *over), (r.source, *seen, *([told.source] if told else []), *(m.holes[i].source for i in over)),
                 "area inside the walls" + _less(m, over, "the hole in the floor above") + "; " + _ceiling_said(r), () if drawn else (h.CEILING,) if r.ceiling in ("flat", "not said") else (SLOPES,))
        skirt = next((q for q in asks if q.kind == ak.SKIRTING), None)
        none = no_skirting(m, r, asks)
        if none and not none.waits:
            continue                                          # said on the "not measured" page
        v, doors = skirting(m, r.id)
        if v.number is not None:
            open_side = [c for c in (h.JOINED,) if c in asked]
            units = skirt is not None and _about(m, r, skirt.units)
            if units and skirt.waits:
                waits = {**waits, PERIMETER: (*waits[PERIMETER], skirt.number)}
            behind = units and skirt.choice == ak.CHOICES[ak.SKIRTING][2]
            beside = _beside(m, r, cut)
            line(PERIMETER, v.number, "m", Basis.ASSUMED if behind or beside else v.basis, (r.id, *along, *doors), (r.source, *seen, *(m.openings[d].source for d in doors)),
                 f"round the room along its walls, less {len(doors)} door opening(s)" + ("; the open side is left out" if open_side else "")
                 + (f"; for now in no total, until question {none.number} is answered" if none else ""),
                 [*(c for c in _asked(m, *doors) if c.startswith("Please check")), *([UNITS] if behind else []), *([f"About {beside:.1f} m of this length runs beside the hole in the floor. {AT_HOLE}"] if beside else [])], waits=waits, out_for_now=none is not None)
    return [x for item in out for x in out[item]]


ITEMS = {ak.SCALING: (FLOOR, CEILING, PERIMETER), ak.SKIRTING: (PERIMETER,), ak.APART: (FLOOR, CEILING, PERIMETER), ak.SPLIT: (FLOOR, CEILING, PERIMETER), ak.CEILING: (CEILING,)}
SLOPES = "This ceiling is not flat, so its area is more than the floor's. How steep is it?"
AT_HOLE = "Is there skirting along it, or a stair string or nothing?"
UNITS = "No skirting goes behind the kitchen units, and we do not measure the units yet: this length is too long by theirs."
SCALED_NO = "This was scaled, and the sheet is not to be scaled from. Please check this against the printed sizes."


def _about(m: BimModel, r: Room, refs) -> bool:
    known = r.names or _prints(m, r)
    return any(st == r.storey and eye.is_room(ref, known, r.points) for st, ref in refs)


def _parted(m: BimModel, r: Room, q: ak.Ask) -> bool:
    """The question is where this room was parted from the next: both parts stand on it."""
    return q.kind == ak.SPLIT and r.outline_question is not None and m.questions[r.outline_question].cause == q.text


def no_skirting(m: BimModel, r: Room, asks: Sequence[ak.Ask]) -> ak.Ask | None:
    """The question whose choice leaves this room's skirting out; the choice is a guess while it waits."""
    for q in asks:
        if _about(m, r, q.rooms) and ((q.kind == ak.SKIRTING and q.choice != "all") or (q.kind == ak.APART and q.choice == "in, no skirting")):
            return q
    return None


def _ceiling_said(r: Room) -> str:
    if r.ceiling_told is None:
        return "taken as flat: nothing on the sheet says otherwise"
    by = {Basis.BY_EYE: "read by eye from a section", Basis.SAID: "said by the estimator"}.get(r.ceiling_told.basis, "for now, until you answer")
    return f"{r.ceiling}: {by}"


def _less(m: BimModel, holes: dict[str, float], what: str) -> str:
    by = {Basis.BY_EYE: ", read by eye"}
    return "".join(f", less {off:.2f} m2 for {what}{by.get(m.holes[i].basis, '')}" for i, off in holes.items())


def _beside(m: BimModel, r: Room, holes) -> float:
    """How much of the room's walls runs along the holes in its floor, metres."""
    found = 0.0
    for e in (e for loop in r.loops for e in loop if e.kind not in ("open", "assumed")):
        long, d = g.length((e.start, e.end)), g.sub(e.end, e.start)
        u = d[0] / long, d[1] / long
        for ring in (m.holes[i].outline for i in holes):
            marks = sorted({0.0, long, *(min(long, max(0.0, g.dot(g.sub(p, e.start), u))) for p in ring)})
            for a, b in pairwise(marks):
                at = e.start[0] + u[0] * (a + b) / 2, e.start[1] + u[1] * (a + b) / 2
                found += (b - a) * any(g.point_in((at[0] - u[1] * w, at[1] + u[0] * w), [ring]) for w in (IN_M, -IN_M))
    return found


def _weaker(a: Basis, b: Basis) -> Basis:
    return next((x for x in (Basis.MISSING, Basis.ASSUMED, Basis.BY_EYE, Basis.SAID) if x in (a, b)), a)


def _scaled(x: Line, asks: Sequence[ak.Ask]) -> Line:
    """The estimator's word on scaling, put on every length and area."""
    q = next((q for q in asks if q.kind == ak.SCALING), None)
    if q is None or x.unit == "nr":
        return x
    if q.waits:
        x = replace(x, waits=tuple(sorted((*x.waits, q.number))))
    return x if q.choice == "yes" else replace(x, basis=Basis.ASSUMED, questions=(*x.questions, SCALED_NO))


def _total(st: str, item: str, rooms: Sequence[Line], own: tuple[tuple[str, str], ...] = (), of: tuple[tuple[str, str], ...] = ()) -> Line:
    """The rooms added up, and how much of it was read by eye, is a question, or waits for an answer. `own`: its own doubts; `of`: its storeys' own."""
    parts, unit = [x for x in rooms if not x.apart], rooms[0].unit

    def share(*bases: Basis) -> float:
        return sum(x.quantity for x in parts if x.basis in bases)
    basis = Basis.ASSUMED if own or of or share(*QUESTION) else next((b for b in (Basis.BY_EYE, Basis.SAID) if share(b)), Basis.CALCULATED)
    said = [f"the {len(parts)} rooms added up"]
    said += [f"{v:.2f} {unit} {name}" for name, v in (("is a question", share(*QUESTION)), ("was partly read by eye", share(Basis.BY_EYE)), ("rests on your answers", share(Basis.SAID))) if v]
    waits = sorted({n for x in rooms for n in x.waits})
    for n in waits:
        some = [x for x in parts if n in x.waits]
        said.append(f"question {n}: " + ("all of it waits" if len(some) == len(parts) else f"{sum(x.quantity for x in some):.2f} {unit} of it waits" if some else "waits, listed apart"))
    said += [f"not in it, listed apart: {x.what}, {x.quantity:.2f} {unit}" for x in rooms if x.apart]
    said += dict.fromkeys(f for f, _ in (*of, *own) if f)
    return Line(st, item, TOTAL, sum(x.quantity for x in parts), unit, basis, tuple(dict.fromkeys(e for x in parts for e in x.elements)),
                _once(s for x in parts for s in x.sources), "; ".join(said), tuple(dict.fromkeys([*(c for x in parts for c in x.questions), *(c for _, c in (*of, *own))])), waits=tuple(waits), own=own)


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
    basis = Basis.ASSUMED if guess else _weaker(Basis.CALCULATED, r.outline_basis if r.outline_basis in (Basis.BY_EYE, Basis.SAID) else Basis.CALCULATED)
    return (Value(whole - sum(o.width.number for o in doors), basis, guess[0] if guess else r.outline_question if basis is Basis.SAID else None),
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
                        tuple(c for c in _asked(m, *ids) if c not in NOT_ON_LINES), doubt=doubt))
    return out


def _doubted(m: BimModel, o: Opening) -> bool:
    size = o.leaf_size.width if o.leaf_size else o.width
    return size.basis in (Basis.ASSUMED, Basis.MISSING) or o.width.number is None or any(c.startswith("Please check") for c in _asked(m, o.id))


def _size(o: Opening) -> str:
    def mm(w: Value, x: Value) -> str:
        if w.number is None:
            return "width not read" + (f", {x.number * 1000:.0f} mm high" if x.number is not None else "")
        return f"{w.number * 1000:.0f} x {x.number * 1000:.0f} mm" if x.number is not None else f"{w.number * 1000:.0f} mm wide, height not printed"
    fire = "" if o.fire in ("not said", "none") else f", fire rating {o.fire}"
    if o.leaf_size is not None:
        leaf = {"pair": "pair, both leaves together ", "single": "single leaf ", "sliding": "sliding leaf "}.get(o.leaf, "leaf ")
        return leaf + mm(o.leaf_size.width, o.leaf_size.height) + fire
    seen = "as the schedule prints it" if o.width.basis is Basis.SCHEDULE else "no size printed" if o.width.number is None else "as drawn: no size printed"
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
    guess = Basis.ASSUMED if rough else _weaker(Basis.CALCULATED, next((b for b in (Basis.ASSUMED, Basis.BY_EYE) if any(w.basis is b for w in walls)), Basis.CALCULATED))
    return Line(st, item, what, number, "m", guess, ids, _once(w.source for w in walls), how,
                tuple(c for c in _asked(m, *ids) if c not in NOT_ON_LINES))


def _band(lo: int, hi: int | None) -> str:
    return f"{lo} mm thick and over" if hi is None else f"under {hi} mm thick" if not lo else f"{lo} to {hi} mm thick"


def _range(walls) -> str:
    t = sorted(round(w.thickness * 1000) for w in walls)
    return f"{t[0]} mm" if t[0] == t[-1] else f"{t[0]} to {t[-1]} mm"


def _once(sources) -> tuple[Source, ...]:
    return tuple(dict.fromkeys(sources))


__all__ = ["Line", "called", "doubted", "is_listed", "keyed", "lines", "no_skirting", "sides", "skirting", "with_totals"]
