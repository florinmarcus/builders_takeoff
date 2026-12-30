"""The BIM model to the lines of a list (design: architecture/design/quantities.md, "What each line is"). Plain code, read only; it knows no measuring standard.

Every line names the elements it was read from, how, and the doubts that reach it. What was not found is no line, never a 0.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import (
    Basis,
    BimModel,
    Edge,
    LoneDoor,
    Opening,
    Room,
    Source,
    Value,
)
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.joblist import asks as ak
from bim.joblist import openings as op
from bim.joblist import places as pl
from bim.joblist.doubts import (
    AREAS,
    DOORS,
    DOORWAY,
    KINDS,
    OUTSIDE_AREAS,
    ROOM,
    WALLS,
    WINDOW,
    Doubt,
)
from bim.joblist.held import FLAT, FROM_CEILING, SCRAP_M2, Held, is_listed

(FLOOR, CEILING, PERIMETER, ROOM_WALLS), (INSIDE_DOOR, OUTSIDE_DOOR), (INSIDE_WALL, OUTSIDE_WALL, ROUND), (WALL_GROSS, WALL_NET) = ROOM, DOORS, WALLS, AREAS
OUTSIDE_GROSS, OUTSIDE_NET = OUTSIDE_AREAS
TOTAL, HOUSE = "All rooms listed", "Whole house"
NO_LENGTH = 0.005                         # m: less than this is no skirting at all
WEAKEST = (Basis.MISSING, Basis.ASSUMED, Basis.BY_EYE, Basis.SAID)


@dataclass(frozen=True)
class HoleRule:
    """What a measuring standard says of the holes in an area, handed in by whoever knows one: whether a hole `stays` in the room's area, and its `words`."""
    words: str
    stays: Callable[[Room, Sequence[tuple[float, float]]], bool]


@dataclass(frozen=True)
class Line:
    storey: str
    item: str
    what: str                             # the room, size or band
    quantity: float
    unit: str
    known: Basis                          # how the number is known, apart from what is in doubt
    elements: tuple[str, ...]
    sources: tuple[Source, ...]
    how: str
    room: str | None = None               # the room it is about, so two readings can be paired by place
    apart: bool = False                   # listed, and in no total
    doubt: bool = False                   # doors: the ones in doubt, a line of their own beside the clear ones of that size
    doubts: tuple[Doubt, ...] = ()        # all that reach it, and the questions that only name it
    own: tuple[Doubt, ...] = ()           # a total's own, beyond its lines'

    @property
    def basis(self) -> Basis:
        """The one place a line's state is decided: a doubt that can change its item makes it a question; one that an answer settled, no better than said; else
        it is as known. What was only assumed always has a doubt that says why: with all of them settled it is said."""
        if any(d.moves(self.item) and KINDS[d.kind].guess for d in self.doubts):
            return Basis.ASSUMED
        told = any(d.settled and d.about_item(self.item) for d in self.doubts)
        return Basis.SAID if told and self.known not in (Basis.MISSING, Basis.BY_EYE) else self.known

    @property
    def clear(self) -> bool:
        """Measured by code or said by the estimator, and no doubt reaches it: not that anyone checked it."""
        return self.basis not in WEAKEST[:3] and not self.waits

    @property
    def questions(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(d.text for d in self.doubts if d.waits is None and not d.settled))

    @property
    def waits(self) -> tuple[int, ...]:
        """The questions to the estimator it waits for, by number."""
        return tuple(sorted({d.waits for d in self.doubts if d.waits is not None}))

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


def lines(h: Held, rule: HoleRule | None = None) -> list[Line]:
    """Every line, storey by storey, then the house's totals, each with the doubts that reach it. No `rule`: every hole comes off."""
    out = with_totals([x for st in h.model.storeys for x in (*_rooms(h, st, rule), *_doors(h, st), *_windows(h, st), *_doorways(h, st), *_walls(h, st), *_outside(h, st))])
    keyed(out)                                                # no two may share a key
    on: dict[tuple, list[Doubt]] = {}
    for d in h.doubts:
        for x in _reached(h, out, d):
            on.setdefault(x.key, []).append(d)
    return doubted(out, lambda x: on.get(x.key, ()))


def _reached(h: Held, lines: Sequence[Line], d: Doubt) -> list[Line]:
    """The lines a doubt reaches: those on its elements; and where it finds none, or more may be there, the storey's total, or every line of an item with none."""
    out, k = [], KINDS[d.kind]
    for item in dict.fromkeys((*k.changes, *k.adds, *k.named_on)):
        here = [x for x in lines if (x.storey, x.item) == (d.storey, item) and x.what != TOTAL]
        hit = [x for x in here if d.storey in d.about or set(d.about) & set(x.elements)]
        family = next((f for f in (DOORS, WALLS, (*AREAS, *WALLS, *DOORS), (DOORWAY, *AREAS, *WALLS, *DOORS), (*OUTSIDE_AREAS, *AREAS, *WALLS, *DOORS)) if item in f), (item,))
        rooms = [i for i in d.about if i in h.model.rooms]
        settled = (rooms and all(not is_listed(h.model.rooms[i]) or (item == PERIMETER and no_skirting(h, i)) for i in rooms)) or (item in OUTSIDE_AREAS and any(i in h.model.openings for i in d.about)) or any(
            x.storey == d.storey and x.item in family and x.what != TOTAL and set(d.about) & set(x.elements) for x in lines)      # no line of it, and none is missing: a stair, or a door of the other kind
        if item in k.adds or (not hit and not settled):
            hit += total_of(lines, d.storey, item) if item in ROOM else here
        out += hit
    return out


def total_of(lines: Sequence[Line], st: str, item: str) -> list[Line]:
    """The total something on this storey would add to: the storey's, or the house's when the storey has none."""
    return next(([x] for s in (st, HOUSE) for x in lines if (x.storey, x.item, x.what) == (s, item, TOTAL)), [])


def doubted(lines: Sequence[Line], found: Callable[[Line], Iterable[Doubt]]) -> list[Line]:
    """The one way to put doubts on lines. Every total follows its lines, and keeps its own."""
    out = []
    for x in lines:
        new = [d for d in dict.fromkeys(found(x)) if d not in (*x.doubts, *x.own)]
        out.append(x if not new else replace(x, own=(*x.own, *new)) if x.what == TOTAL else replace(x, doubts=(*x.doubts, *new), how="; ".join((x.how, *(d.found for d in new if d.found)))))
    return with_totals(out)


def with_totals(lines: Sequence[Line]) -> list[Line]:
    """The lines with their totals worked out anew: each storey's after its last room's line of that item, the house's at the end."""
    own, had = [x for x in lines if x.what != TOTAL], {(x.storey, x.item): x.own for x in lines if x.what == TOTAL}
    out, storeys = [], list(dict.fromkeys(x.storey for x in own))
    for st in storeys:
        here = [x for x in own if x.storey == st]
        out += [*(x for x in here if x.room), *_totals(st, [x for x in here if x.room], had, ()), *(x for x in here if not x.room)]
    return out + (_totals(HOUSE, [x for x in own if x.room], had, [x for x in out if x.what == TOTAL]) if len(storeys) > 1 else [])


def _totals(st: str, rooms: Sequence[Line], had: dict, storeys: Sequence[Line]) -> list[Line]:
    """The rooms added up, and how much of it was read by eye, is a question, or waits for an answer. A house takes its `storeys`' own doubts too."""
    out = []
    for item in ROOM:
        all_, own, of = [x for x in rooms if x.item == item], had.get((st, item), ()), [x for x in storeys if x.item == item and x.own]
        parts = [x for x in all_ if not x.apart]
        if not parts:
            continue
        unit, doubts = parts[0].unit, tuple(dict.fromkeys(d for ds in (*(x.doubts for x in parts), *(x.own for x in of), own) for d in ds))
        said = [f"the {len(parts)} rooms added up"]
        for bases, name in ((WEAKEST[:2], "is a question"), ((Basis.BY_EYE,), "was partly read by eye"), ((Basis.SAID,), "rests on your answers")):
            if some := sum(x.quantity for x in parts if x.basis in bases):
                said.append(f"{some:.2f} {unit} {name}")
        for n in sorted({n for x in all_ for n in x.waits}):
            some = [x for x in parts if n in x.waits]
            said.append(f"question {n}: " + ("all of it waits" if len(some) == len(parts) else f"{sum(x.quantity for x in some):.2f} {unit} of it waits" if some else "waits, listed apart"))
        said += [f"not in it, listed apart: {x.what}, {x.quantity:.2f} {unit}" for x in all_ if x.apart]
        said += [*(f"the {x.storey} total is a question of its own" for x in of), *(d.found for d in own if d.found), *(["more may be there"] if any(not d.found for d in own) else [])]
        late = tuple(d for x in all_ if x.apart for d in x.doubts if not KINDS[d.kind].guess)      # an answer may yet bring a room listed apart into it
        out.append(Line(st, item, TOTAL, sum(x.quantity for x in parts), unit, next((b for b in WEAKEST if any((Basis.SAID if x.basis is Basis.SAID else x.known) is b for x in parts)), Basis.CALCULATED),
                        _once(e for x in parts for e in x.elements), _once(s for x in parts for s in x.sources), "; ".join(said), doubts=_once((*doubts, *late)), own=own))
    return out


def called(h: Held, r: Room) -> str:
    """The room's name as printed; two names: both. None: as an answer names it, or what else the sheet prints there."""
    m = h.model
    if r.id in h.names:
        return h.names[r.id]
    if r.names:
        return " + ".join(r.names) + (" (one open space)" if len(r.names) > 1 else "")
    prints = m.questions[r.names_question].cause.partition('The sheet prints "')[2].rpartition('" there.')[0]
    return "Room with no name read" + (f' (sheet prints "{prints.replace(chr(34), "")}")' if prints else "")


def no_skirting(h: Held, room: str) -> ak.Ask | None:
    """The question whose choice leaves this room's skirting out: an answer before a guess that waits for one."""
    out = [q for q in h.asks if room in h.asked[q.number][0] and ((q.kind == ak.SKIRTING and q.choice != "all") or (q.kind == ak.APART and q.choice == "in, no skirting"))]
    return min(out, key=lambda q: q.waits, default=None)


def _rooms(h: Held, st: str, rule: HoleRule | None) -> list[Line]:
    m, out = h.model, {item: [] for item in ROOM}
    for r in (r for r in m.rooms.values() if r.storey == st and is_listed(r)):
        aside = any(q.kind == ak.APART and q.choice == "apart" and r.id in h.asked[q.number][0] for q in h.asks)
        eyed = tuple(m.walls[i].source for i in _along(r) if m.walls[i].basis is Basis.BY_EYE)
        cut, over, told = qty.holes_in_floor(m, r.id), qty.holes_in_ceiling(m, r.id), r.ceiling_told

        def line(item: str, v: Value, unit: str, elements, sources, how: str, r=r, eyed=eyed, aside=aside) -> None:
            out[item].append(Line(st, item, called(h, r), v.number, unit, v.basis, elements, _once((r.source, *eyed, *sources)),
                                  how + ("; its doors and walls stay in their own counts" if aside else ""), r.id, aside))
        for item, v, holes, where, shape in ((FLOOR, qty.floor_area(m, r.id), cut, "the hole in it", "outline"), (CEILING, qty.ceiling_area(m, r.id), over, "the hole in the floor above", "below")):
            stays = {i: off for i, off in holes.items() if rule and rule.stays(r, getattr(m.holes[i], shape))}
            v = replace(v, number=v.number + sum(stays.values())) if stays else v
            if v.number < SCRAP_M2:
                continue                                      # all hole, or all open above: asked about, and named on the "not measured" page
            how = "area inside the walls" + (", part of them read by eye" if eyed else "") + ", scaled" + "".join(
                (f", {where}, {off:.2f} m2, left in" if i in stays else f", less {off:.2f} m2 for {where}") + (", read by eye" if m.holes[i].basis is Basis.BY_EYE else "") for i, off in holes.items())
            how += f"; {rule.words}" if rule and holes else ""
            how += f"; the sheet prints {r.printed_area.number:.2f} m2, and inside the walls it is {r.outline_area:.2f} m2" if r.printed_area else ""
            if item == CEILING:
                how += f"; {r.ceiling}: " + {Basis.BY_EYE: "read by eye from a section", Basis.SAID: "said by the estimator"}.get(told.basis, "for now, until you answer") if told else "; taken as flat"
            line(item, v, "m2", (r.id, *holes), (*(m.holes[i].source for i in holes), *([told.source] if told and item == CEILING else [])), how)
        if walls := room_walls(h, r.id):
            line(ROOM_WALLS, Value(walls.gross - walls.off, r.height.basis, r.height.question), "m2", (r.id, *_along(r), *walls.doors), (*h.high[r.id], *(m.openings[i].source for i in walls.doors)),
                 f"round the room along its walls, {r.height.number:.3f} m from floor to ceiling, read by eye{', though a drop or a slope is seen' if r.height.basis is Basis.ASSUMED else ''}, {_less(walls)}"
                 + _names(h, walls) + _one_look(h, walls.doors) + ("; windows are not read, so none is taken off" if st not in h.looked and any(m.walls[i].external for i in _along(r)) else ""))
        none = no_skirting(h, r.id)
        v, doors = skirting(h, r.id)
        if v.number is None or v.number < NO_LENGTH or (none and not none.waits):
            continue                                          # said on the "not measured" page
        aside = aside or none is not None
        line(PERIMETER, v, "m", (r.id, *_along(r), *doors), [m.openings[i].source for i in doors],
             f"round the room along its walls, less {len(doors)} door opening(s)" + (f"; for now in no total, until question {none.number} is answered" if none else ""), aside=aside)
    return [x for item in out for x in out[item]]


def _along(r: Room) -> tuple[str, ...]:
    return _once(e.id for loop in r.loops for e in loop if e.kind in ("wall", "end"))


def skirting(h: Held, room: str) -> tuple[Value, tuple[str, ...]]:
    """Round the room along walls and boxings, less each door's and open way's hole on every side of the room it opens to; and those openings. A side with
    nothing drawn on it, and a glass screen, is left out."""
    m, r, (drawn, off) = h.model, h.model.rooms[room], _sides(h, room)
    if any(m.openings[i].width.number is None for i in off):
        return Value(None, Basis.MISSING, r.outline_question), tuple(off)
    bare = pl.along_holes(m, r, qty.holes_in_floor(m, room)) if room in h.bare else 0.0      # the estimator said that none runs there
    return Value(sum(g.length((e.start, e.end)) for e in drawn) - sum(off.values()) - bare, r.outline_basis), tuple(off)


def _sides(h: Held, room: str, windows: bool = False) -> tuple[list[Edge], dict[str, float]]:
    """The sides of a room with something drawn on them, no glass screen; and each door and open way, with the length it takes off them. `windows`: those too."""
    m, r = h.model, h.model.rooms[room]
    return ([e for loop in r.loops for e in loop if e.kind not in pl.BARE and (r.storey, e.id) not in h.screens],
            {o.id: x[room] for o in m.openings.values() if o.storey == r.storey and (windows or o.kind != "window") and room in (x := pl.doorway(m, o))})


@dataclass(frozen=True)
class Walls:
    """The area of some walls, m2: all of it, what the openings of known size take off, and all of those, with the ones left in."""
    gross: float
    off: float
    doors: tuple[str, ...]
    left_in: tuple[str, ...]


def room_walls(h: Held, room: str) -> Walls | None:
    """The walls of a room up to its ceiling, or to the top of a lower wall. None: no height was given, or no flat ceiling is over it."""
    m, r = h.model, h.model.rooms[room]
    high = r.height.number
    if high is None or r.ceiling not in FLAT or qty.ceiling_area(m, room).number < SCRAP_M2:
        return None
    drawn, off = _sides(h, room, windows=True)
    left = _unsized(m, off)
    tops = [min(high, (e.kind in ("wall", "end") and m.walls[e.id].height.number) or high) for e in drawn]
    return Walls(sum(g.length((e.start, e.end)) * top for e, top in zip(drawn, tops, strict=True)),
                 sum(long * min(high, m.openings[i].height.number) for i, long in off.items() if i not in left), tuple(off), left)


def inside_walls(m: BimModel, ids: Iterable[str]) -> Walls:
    """One side of these inside walls, each along its middle x its height."""
    doors = tuple(o.id for o in m.openings.values() if o.wall in ids)
    got = qty.total_wall_areas(m, ids, left := _unsized(m, doors))
    return Walls(got.gross.number, got.deducted.number, doors, left)


def _unsized(m: BimModel, doors: Iterable[str]) -> tuple[str, ...]:
    return tuple(i for i in doors if None in (m.openings[i].width.number, m.openings[i].height.number))


def _less(x: Walls) -> str:
    return f"less {x.off:.2f} m2 for {len(x.doors) - len(x.left_in)} opening(s)" + (f", and less {len(x.left_in)} opening(s) of unknown size, still in it" if x.left_in else "")


def _names(h: Held, x: Walls) -> str:
    """The windows that are still in the area, by name."""
    left = [op.called(h, i) for i in x.left_in if i in h.windows]
    return f"; not taken off, with no height we could use: {', '.join(left)}" if left else ""


def _one_look(h: Held, openings: Iterable[str]) -> str:
    """What a line says that rests on an opening found once: the two readings do not check it."""
    return "; its windows were looked for once: one reading, not two" if set(h.windows) & set(openings) else ""


def _doors(h: Held, st: str) -> list[Line]:
    """Doors with one leaf, size and fire rating are one line. The size is the leaf's; an outside door's is its hole's."""
    m, groups = h.model, {}
    for o in (o for o in m.openings.values() if o.storey == st and o.kind == "door"):
        item = OUTSIDE_DOOR if m.walls[o.wall].external else INSIDE_DOOR
        groups.setdefault((item == OUTSIDE_DOOR, door_size(o), any(o.id in d.about for d in h.doubts)), []).append(o)
    return [Line(st, OUTSIDE_DOOR if outside else INSIDE_DOOR, size, len(doors), "nr", Basis.CALCULATED, tuple(o.id for o in doors), _once(o.source for o in doors),
                 "counted" + (f": {', '.join(o.mark for o in doors)}" if all(o.mark for o in doors) else ""), doubt=doubt) for (outside, size, doubt), doors in sorted(groups.items(), key=lambda x: x[0])] + _lone_doors(h, st)


def _lone_doors(h: Held, st: str) -> list[Line]:
    """The doors held with no wall, by leaf and drawn width: counted with the inside doors, never sure (W1.377)."""
    groups: dict[str, list[LoneDoor]] = {}
    for d in (d for d in h.model.lone_doors.values() if d.storey == st):
        groups.setdefault(f"{'pair, both leaves together' if d.leaf == 'pair' else 'single leaf'} {d.width.number * 1000:.0f} mm wide as drawn, no wall held", []).append(d)
    return [Line(st, INSIDE_DOOR, what, len(doors), "nr", Basis.ASSUMED, tuple(d.id for d in doors), _once(d.source for d in doors),
                 "counted, with no wall held where it stands, so it comes off no wall and no skirting" + (f": {', '.join(d.mark for d in doors)}" if all(d.mark for d in doors) else ""), doubt=True)
            for what, doors in sorted(groups.items())]


def _windows(h: Held, st: str) -> list[Line]:
    """Windows of one size are one line, with their tags; those in doubt apart. Looked for once, so read by eye at best."""
    groups: dict[tuple, list[Opening]] = {}
    for o in (h.model.openings[i] for i in h.windows if h.model.openings[i].storey == st):
        groups.setdefault((window_size(h, o), any(o.id in d.about for d in h.doubts)), []).append(o)
    return [Line(st, WINDOW, size, len(of), "nr", Basis.BY_EYE, tuple(o.id for o in of), _once(o.source for o in of),
                 "counted" + (f": {', '.join(o.mark for o in of)}" if all(o.mark for o in of) else "") + _one_look(h, h.windows), doubt=doubt) for (size, doubt), of in sorted(groups.items())]


def window_size(h: Held, o: Opening) -> str:
    """`door_size`; a window with no whole size stands by its tag, or its place."""
    high = h.printed.get(o.id, o.height)
    size = door_size(replace(o, height=high))
    return f"{op.called(h, o.id)}: {size}" if None in (o.width.number, high.number) else size


def _doorways(h: Held, st: str) -> list[Line]:
    """The floor under the inside doors, face to face of their walls. It is in no room and no total: which room's finish runs through is on no sheet we read."""
    m = h.model
    doors = [o for o in m.openings.values() if o.storey == st and o.kind == "door" and not m.walls[o.wall].external]
    wide = [o for o in doors if o.width.number is not None]
    if not wide:
        return []                                             # no inside door, or none with a width: said on the "not measured" page
    walls, late = [m.walls[i] for i in dict.fromkeys(o.wall for o in wide)], len(doors) - len(wide)
    return [Line(st, DOORWAY, "all", sum(o.width.number * m.walls[o.wall].thickness for o in wide), "m2", next((b for b in WEAKEST if any(b in (o.width.basis, m.walls[o.wall].basis) for o in wide)), Basis.CALCULATED),
                 (*(o.id for o in doors), *(w.id for w in walls)), _once((*(o.source for o in wide), *(w.source for w in walls))),
                 f"{len(wide)} inside door{'s' * (len(wide) > 1)}, each its hole's width by its wall's thickness as drawn; in no room's floor and in no total: which room's finish runs through is not known"
                 + (f"; {late} more with no known width {'are' if late > 1 else 'is'} not in it" if late else ""))]


def door_size(o: Opening) -> str:
    """What a door's line calls it: leaf, size and fire rating."""
    def mm(w: Value, x: Value) -> str:
        if w.number is None:
            return "width not read" + (f", {x.number * 1000:.0f} mm high" if x.number is not None else "")
        return f"{w.number * 1000:.0f} x {x.number * 1000:.0f} mm" if x.number is not None else f"{w.number * 1000:.0f} mm wide, height not read"
    fire = "" if o.fire in ("not said", "none") else f", fire rating {o.fire}"
    if o.leaf_size is not None:
        leaf = {"pair": "pair, both leaves together ", "single": "single leaf ", "sliding": "sliding leaf "}.get(o.leaf, "leaf ")
        return leaf + mm(o.leaf_size.width, o.leaf_size.height) + fire
    printed = o.width.basis is Basis.SCHEDULE or (o.width.basis is Basis.ASSUMED and o.mark)      # assumed: printed for its tag, and in doubt; with no tag, a guess
    seen = "no printed size read" if o.width.number is None else "as drawn: no printed size read" if not printed else "as the schedule prints it" + ", in doubt" * (o.width.basis is Basis.ASSUMED)
    return f"opening {mm(o.width, o.height)}, {seen}{fire}"


def _walls(h: Held, st: str) -> list[Line]:
    m = h.model
    walls, out = [w for w in m.walls.values() if w.storey == st], []

    def line(item: str, what: str, of, number: float, how: str) -> None:
        t = sorted(round(w.thickness * 1000) for w in of)
        out.append(Line(st, item, what, number, "m", next((b for b in WEAKEST if any(w.basis is b for w in of)), Basis.CALCULATED), tuple(w.id for w in of), _once(w.source for w in of),
                        f"{how}; openings not taken off; thickness as drawn {t[0]} mm" + (f" to {t[-1]} mm" if t[0] != t[-1] else "")))
    for what in map(pl.wall_group, (x / 1000 for x in pl.BANDS_MM)):
        if band := [w for w in walls if not w.external and pl.wall_group(w.thickness) == what]:
            lifted, least = ({i for x in h.doubts if x.kind == kind and not (kind == "wall_two" and x.settled) for i in x.about} for kind in ("wall_door", "wall_two"))
            line(INSIDE_WALL, what, band, sum(w.length for w in band), "each wall along its middle, added up")
            if high := [w for w in band if w.height.number is not None]:
                area, late = inside_walls(m, ids := [w.id for w in high]), [w.length for w in band if w not in high]
                how = (f"each wall along its middle x {' or '.join(f'{x:.3f}' for x in sorted({w.height.number for w in high}))} m high"
                       f"{', taken from the ceiling' if high[0].height.basis is Basis.ASSUMED else ''}{', or from the highest one beside it: at least this high, as such a wall often goes on above' if least & set(ids) else ''}{', or up to the head of a taller door' if lifted & set(ids) else ''}, read by eye; one side; "
                       + (f"{sum(late):.3f} m of this group waits for a height, not in it; " if late else ""))
                for item, number, said, doors in ((WALL_GROSS, area.gross, "openings not taken off", ()), (WALL_NET, area.gross - area.off, _less(area), area.doors)):
                    out.append(Line(st, item, out[-1].what, number, "m2", Basis.BY_EYE, (*ids, *doors), _once((*(w.source for w in high), *(s for i in ids for s in h.high[i]), *(m.openings[i].source for i in doors))), how + said))
    outside = [w for w in walls if w.external]
    if outside and m.is_closed(st):
        ring = [m.walls[i] for i in dict.fromkeys(i for _, i in m.loop(st))]
        line(OUTSIDE_WALL, "all", ring, qty.centre_line(m, st).number, "round the ring of outside walls, along the middle")
        line(ROUND, "all", ring, qty.outer_girth(m, st).number, "round the outside face of the ring of outside walls")
    elif outside:
        line(OUTSIDE_WALL, "all", outside, sum(w.length for w in outside), "the outside walls read, added up: they do not all meet")
    return out


@dataclass(frozen=True)
class Outside:
    """The outside walls of a storey, m2. `net`: less the openings held; it waits while one of them, `unsized`, has no size."""
    walls: tuple[str, ...]
    gross: qty.Covered
    net: qty.Covered
    unsized: tuple[str, ...]


def outside_areas(h: Held, st: str, only: Sequence[str] = ()) -> Outside | None:
    """On the outer face where the ring closes; else, or for `only` some of them, each wall along its middle. None: no outside wall."""
    m = h.model
    walls = tuple(only) or (_once(i for _, i in m.loop(st)) if m.is_closed(st) else tuple(w.id for w in m.walls.values() if w.storey == st and w.external))
    if not walls:
        return None
    if m.is_closed(st) and not only:
        got = qty.outer_wall_areas(m, st, h.steps)
        gross, net = got.gross, got.net
    else:
        gross, net = qty.open_wall_areas(m, walls, h.steps)
    return Outside(walls, gross, net, tuple(o.id for o in m.openings.values() if o.wall in gross.covered and (o.wall not in net.covered or None in (o.width.number, o.height.number))))


def unsized_names(h: Held, ids: Sequence[str]) -> str:
    """How many openings have no size, and which."""
    return f"{len(ids)} opening{'s' * (len(ids) > 1)}: {', '.join(h.model.openings[i].mark or 'one with no tag' for i in ids)}" if ids else ""


def _outside(h: Held, st: str) -> list[Line]:
    """The area of the outside walls: openings left in, and less them. No height for any wall: no line."""
    m, x = h.model, outside_areas(h, st)
    if x is None or x.gross.total.number is None:
        return []
    in_, closed = x.gross.covered, m.is_closed(st)
    long, lower = {i: m.walls[i].length for i in x.walls}, {i: sum(s.bare) / 2 for i, s in h.steps.items()}
    if closed:
        ring = qty.outer_wall_areas(m, st, h.steps).walls
        long, lower = {y.id: y.length.number or long[y.id] for y in ring}, {y.id: y.lower for y in ring}
    high: dict[tuple[float, str], float] = {}                 # metres of wall, by height and where that is from
    for i in in_:
        bare = lower.get(i, 0.0)
        for metres, tall, says in ((long[i] - bare, qty.face_height(m, i).number, h.tops.get(i, "")), *([(bare, h.steps[i].height.number, FROM_CEILING)] if bare else [])):
            high[tall, says] = high.get((tall, says), 0.0) + metres
    why: dict[str, list[float]] = {}
    for w in x.gross.left_out:
        why.setdefault("a door or a window in it is taller than the height read" if w.id in h.too_tall else w.why.partition(":")[0], []).append(long[w.id])
    how = (("each wall on its outer face, corner to corner: " if closed else "each outside wall read, along its middle, added up, as they do not all meet: ")
           + " and ".join(f"{metres:.2f} m x {tall:.3f} m high{f', {says}, read by eye' if says else ''}" for (tall, says), metres in sorted(high.items(), key=lambda y: -y[1]))
           + "; no gable above that height is in it" + "".join(f"; not in it: {len(of)} wall{'s' * (len(of) > 1)}, {sum(of):.2f} m, {said}" for said, of in why.items()))
    held, sources = tuple(o.id for o in m.openings.values() if o.wall in in_), (*(m.walls[i].source for i in in_), *(s for i in in_ for s in h.high.get(i, ())))
    walls, none_held = {m.walls[i].basis for i in x.walls}, _none_held(h, st, {i: long[i] for i in in_})
    out = [Line(st, OUTSIDE_GROSS, "all", x.gross.total.number, "m2", _seen(x.gross.total.basis, walls), in_, _once(sources),
                f"{how}; openings not taken off" + (f"; the area less them waits for the size of {unsized_names(h, x.unsized)}{none_held}" if x.unsized else ""))]
    if not x.unsized:
        off = x.gross.total.number - x.net.total.number
        out.append(Line(st, OUTSIDE_NET, "all", x.net.total.number, "m2", _seen(x.net.total.basis, {*walls, *(v.basis for i in held for v in (m.openings[i].offset, m.openings[i].width, m.openings[i].height))}), (*in_, *held), _once((*sources, *(m.openings[i].source for i in held))), f"{how}; " + (f"less {off:.2f} m2 for {len(held)} opening(s) held" if held else "no opening is held in it") + none_held))
    return out


def _none_held(h: Held, st: str, long: Mapping[str, float]) -> str:
    """What no number shows: an opening found and held in no wall, and the walls that have none. By their lengths; a wall has none only if the storey was looked at and nothing found is left without a place."""
    left = any(d.storey == st and OUTSIDE_NET in (adds := KINDS[d.kind].adds) and OUTSIDE_GROSS not in adds for d in h.doubts)
    bare = [long[i] for i in long if not any(o.wall == i for o in h.model.openings.values())]
    walls = f"in {len(bare)} wall{'s' * (len(bare) > 1)}, {sum(bare):.2f} m, no opening is held"
    if not left and st in h.looked:
        return f"; {walls}, by one look" if bare else ""
    why = "something found or asked about on this storey is held in no wall, and is not taken off" if left else "the windows of this storey were not looked for"
    return f"; {why}" + (f"; {walls}, and one may stand there" if bare else "")


def _seen(basis: Basis, others: Collection[Basis]) -> Basis:
    """A height taken from a ceiling was read by eye too: an answer to where the wall stops makes it no better than that. With another input assumed (a wall, a door's size),
    the number stays assumed, whatever is said of the height. A door's foot at the floor is no such input: every one is taken so."""
    return Basis.BY_EYE if basis is Basis.ASSUMED and Basis.ASSUMED not in others else basis


def _once(x: Iterable) -> tuple:
    return tuple(dict.fromkeys(x))


__all__ = ["CEILING", "DOORWAY", "FLOOR", "HOUSE", "INSIDE_DOOR", "INSIDE_WALL", "OUTSIDE_DOOR", "OUTSIDE_GROSS", "OUTSIDE_NET", "OUTSIDE_WALL", "PERIMETER", "ROOM_WALLS", "ROUND", "TOTAL", "WALL_GROSS", "WALL_NET", "WINDOW", "HoleRule", "Line", "Outside", "Walls", "called", "door_size", "doubted", "inside_walls", "keyed", "lines", "no_skirting", "outside_areas", "room_walls", "skirting", "total_of", "unsized_names", "with_totals"]
