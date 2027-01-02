"""The BIM model to the lines of a list (design: architecture/design/quantities.md, "What each line is"). Plain code, read only; it knows no measuring standard.

Every line names the elements it was read from, how, and the doubts that reach it. What was not found is no line, never a 0.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

from bim.bimmodel import (
    Basis,
    BimModel,
    Edge,
    LoneDoor,
    Opening,
    Room,
    Source,
    Value,
    Wall,
)
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel import rules
from bim.bimmodel.floor_said import ROUND_M2, said_floor_area
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.joblist import asks as ak
from bim.joblist import floor_said as fs
from bim.joblist import height_said as hs
from bim.joblist import no_floor as nf
from bim.joblist import old_walls as ow
from bim.joblist import openings as op
from bim.joblist import places as pl
from bim.joblist import spans as sp
from bim.joblist.doubts import (
    AREAS,
    DOORS,
    DOORWAY,
    KINDS,
    LINING,
    NEW_GROSS,
    NEW_LENGTH,
    NEW_NET,
    ROOM,
    SHARED_ROUND,
    SHARED_WALL,
    WALLS,
    WINDOW,
    Doubt,
    on_the_outside,
)
from bim.joblist.held import FLAT, IN_PART, SCRAP_M2, SLOPES, Held, is_listed
from bim.joblist.not_counted import Space, added_up, not_counted
from bim.joblist.old_work import FINISH
from bim.joblist.stairs import DRAWN
from bim.joblist.wall_types import SCREEN, STANDS, WORDS, Group, by_type

(FLOOR, CEILING, PERIMETER, ROOM_WALLS), (INSIDE_DOOR, OUTSIDE_DOOR), (INSIDE_WALL, OUTSIDE_WALL, ROUND), (WALL_GROSS, WALL_NET) = ROOM, DOORS, WALLS, AREAS
TOTAL, HOUSE = "All rooms listed", "Whole house"
TWO_DOORS = "two doors side by side, the size of each not read"
NO_LENGTH = 0.005                         # m: less than this is no skirting at all
WEAKEST = (Basis.MISSING, Basis.ASSUMED, Basis.BY_EYE, Basis.SAID)


@dataclass(frozen=True)
class HoleRule:
    """What a measuring standard says of the holes in an area, handed in by whoever knows one: whether a hole `stays` in the room's area, and its `words`."""
    words: str
    stays: Callable[[Room, Sequence[tuple[float, float]]], bool]


@dataclass(frozen=True)
class DoorIn:
    """A door, or an open way, in walls whose area is measured; `is_off`: it comes off that area. `storey`: two parts of the list may each have an O1."""
    id: str
    storey: str
    count: int                            # 2: two doors side by side
    is_way: bool
    is_off: bool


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
    left: tuple[Space, ...] = ()          # a floor or ceiling total: the spaces no line counts
    without: tuple[str, ...] = ()         # a house total: the floors that have nothing in it
    doors: tuple[DoorIn, ...] = ()        # an area of walls: the doors and open ways in them, off it or still in it
    of_part: bool = False                 # a total of their part of the job, as the rest is not their work (W1.543)
    of_it: ow.OfIt | None = None          # a length of walls: how much of it stands, is new, is not clear (`old_walls.on_lines`, once no length moves any more)
    made: str = ""                        # what its walls are made of, by the person who gave their type (W1.546)
    aside: str = ""                       # why it does not go into the draft, where a person said so of this very line (`scope.ORDER`, W1.571)
    work: str = ""                        # a floor or a ceiling of an altered house: what a person said the work is (`old_work.KINDS`, W1.569)
    typed: bool = False                   # inside walls: a person said which type they are, or that they are none (W1.572)
    lining: float = 0.0                   # of the walls to finish of a room: how many of its m2 lie on outside walls (W1.586)
    spans: tuple[tuple[str, tuple[sp.Span, ...]], ...] = ()          # of an inside wall that it does not hold whole: from where to where

    @property
    def is_finish(self) -> bool:
        """A new finish on what is there: in a total of its own."""
        return self.work == FINISH

    @property
    def is_least(self) -> bool:
        """A ceiling that slopes, or a total with one, where no other open doubt may make it smaller, as a hole that is not taken off (W1.522)."""
        open_ = [d for d in self.doubts if not d.settled and d.moves(self.item)]
        return self.item == CEILING and any(d.kind == "slopes" for d in open_) and all(d.kind in ONLY_MORE for d in open_)

    @property
    def still_in(self) -> tuple[str, ...]:
        """The doors and open ways that an area of walls still holds, as their size was not read."""
        return tuple(x.id for x in self.doors if not x.is_off)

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
        """What no other line of the list has: `keyed` raises when two share one. Doors as drawn have one name here, in doubt or not: another reading may
        doubt one that this one does not (W1.532)."""
        return self.storey, self.item, self.room or self.what.replace(AS_DRAWN, NOT_READ), self.doubt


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
    out = with_totals([x for st in h.model.storeys for x in (*_rooms(h, st, rule), *_doors(h, st), *_windows(h, st), *_doorways(h, st), *_walls(h, st))], not_counted(h))
    keyed(out)                                                # no two may share a key
    on: dict[tuple, list[Doubt]] = {}
    for d in h.doubts:
        for x in _reached(h, out, d):
            on.setdefault(x.key, []).append(d)
    return doubted(out, lambda x: [d for d in on.get(x.key, ()) if not (x.typed and d.kind == "type")])           # of a parted wall it is about what is left


ANYTHING = ("reader", "looked", "space")   # it may be about anything: we have no words of our own for it, or a wall may be missed there


def _reached(h: Held, lines: Sequence[Line], d: Doubt) -> list[Line]:
    """The lines a doubt reaches: those on its elements; and, where this may be missing from the item (`Kind.adds`), the storey's total, or every line of an
    item with none (W1.540). Where no line of a room's item holds it, its total does too, as do all lines for one that names nothing we hold or that
    may be about anything. One that an answer settled goes no further than its own lines, if it names anything."""
    out, late, k, held = [], [], KINDS[d.kind], _names_held(h.model, d)
    for item in dict.fromkeys((*k.changes, *k.adds, *k.named_on)):
        if item in (OUTSIDE_WALL, ROUND) and not on_the_outside(d, h.model.walls):
            continue                                          # W1.516: a question about a room is no doubt of the length round the house
        here = [x for x in lines if (x.storey, x.item) == (d.storey, item) and x.what != TOTAL]
        hit = [x for x in here if d.storey in d.about or set(d.about) & set(x.elements)]
        rooms, whole = [i for i in d.about if i in h.model.rooms], _none_missing(h, lines, d, item)
        out += hit
        if item in k.adds or not (hit or whole):
            gone = item in ROOM and rooms and not hit         # the room has no line here, and its total says why, answered or not
            sure = item in k.adds or item in ROOM or not held or d.kind in ANYTHING
            (out if sure else late).extend([] if held and d.settled and not gone else _missing_from(lines, d.storey, item))
    return out or late                                        # one that would stand nowhere stands where it might


def _none_missing(h: Held, lines: Sequence[Line], d: Doubt, item: str) -> bool:
    """Whether an item with no line of what a doubt is about misses none: it is a stair, or a door of the other kind."""
    family = next((f for f in (DOORS, WALLS, (*AREAS, *WALLS, *DOORS), (DOORWAY, *AREAS, *WALLS, *DOORS)) if item in f), (item,))
    rooms = [i for i in d.about if i in h.model.rooms]
    return bool(rooms) and all(not is_listed(h.model.rooms[i]) or (item == PERIMETER and no_skirting(h, i)) for i in rooms) or any(
        x.storey == d.storey and x.item in family and x.what != TOTAL and set(d.about) & set(x.elements) for x in lines)


def _names_held(m: BimModel, d: Doubt) -> bool:
    """Whether a doubt is about a thing that the list holds, and not about a whole storey, or about nothing we know."""
    return d.storey not in d.about and any(i in m.walls or i in m.openings or i in m.lone_doors or (i in m.rooms and is_listed(m.rooms[i])) for i in d.about)


def _missing_from(lines: Sequence[Line], st: str, item: str) -> list[Line]:
    """Where something this storey may be without would be: a total, or every line of an item that has none."""
    return total_of(lines, st, item) if item in ROOM else [x for x in lines if (x.storey, x.item) == (st, item)]


def total_of(lines: Sequence[Line], st: str, item: str) -> list[Line]:
    """The total something on this storey would add to: the storey's, or the house's when the storey has none."""
    return next(([x] for s in (st, HOUSE) for x in lines if (x.storey, x.item, x.what) == (s, item, TOTAL)), [])


def doubted(lines: Sequence[Line], found: Callable[[Line], Iterable[Doubt]]) -> list[Line]:
    """The one way to put doubts on lines. Every total follows its lines, and keeps its own."""
    out = []
    for x in lines:
        new = [d for d in dict.fromkeys(found(x)) if d not in (*x.doubts, *x.own)]
        out.append(x if not new else replace(x, own=(*x.own, *new)) if x.what == TOTAL else replace(x, doubts=(*x.doubts, *new), how="; ".join((x.how, *{(d.place or n, d.found): d.found for n, d in enumerate(new) if d.found}.values()))))
    return with_totals(out)


def with_totals(lines: Sequence[Line], left: Iterable[Space] | None = None) -> list[Line]:
    """The lines with their totals worked out anew: each storey's after its last room's line of that item, the house's at the end. `left`: the spaces no line counts; None: as the totals had them."""
    left = _once(s for x in lines for s in x.left) if left is None else tuple(left)
    own, had = [x for x in lines if x.what != TOTAL], {(x.storey, x.item, x.is_finish): x.own for x in lines if x.what == TOTAL}
    out, storeys = [], list(dict.fromkeys(x.storey for x in own))
    for st in storeys:
        here = [x for x in own if x.storey == st]
        out += [*(x for x in here if x.room), *_totals(st, [x for x in here if x.room], had, (), [s for s in left if s.storey == st]), *(x for x in here if not x.room)]
    return out + (_totals(HOUSE, [x for x in own if x.room], had, [x for x in out if x.what == TOTAL], left) if len(storeys) > 1 else [])


def _totals(st: str, rooms: Sequence[Line], had: dict, storeys: Sequence[Line], left: Sequence[Space]) -> list[Line]:
    """The totals of a storey or of the house. A new finish has its own (W1.569), and at first the doubts that the one total had: nobody knows of which
    they are."""
    out = []
    for is_finish in (False, True):
        own = {item: had.get((st, item, is_finish), had.get((st, item, False), ())) for item in ROOM}
        rooms_, storeys_ = ([x for x in of if x.is_finish is is_finish] for of in (rooms, storeys))
        out += [replace(x, work=FINISH * is_finish) for x in _added(st, rooms_, own, storeys_, left)]
    return out


def _added(st: str, rooms: Sequence[Line], had: dict[str, tuple[Doubt, ...]], storeys: Sequence[Line], left: Sequence[Space]) -> list[Line]:
    """The rooms added up, and how much of it was read by eye, is a question, or waits for an answer. A house takes its `storeys`' own doubts too."""
    out = []
    for item in ROOM:
        all_, own, of = [x for x in rooms if x.item == item], had[item], [x for x in storeys if x.item == item and x.own]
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
        aside = tuple(left) if item in (FLOOR, CEILING) else ()
        said += [f"not in it: {added_up(aside)}, named under 'Not measured'"] if aside else []
        said += ["a ceiling in it slopes or steps, which adds to it"] if item == CEILING and any(d.kind == "slopes" for d in doubts) else []
        said += [*(f"the {x.storey} total is a question of its own" for x in of), *(d.found for d in own if d.found), *(["more may be there"] if any(not d.found for d in own) else [])]
        late = tuple(d for x in all_ if x.apart for d in x.doubts if not KINDS[d.kind].guess)      # an answer may yet bring a room listed apart into it
        out.append(Line(st, item, TOTAL, sum(x.quantity for x in parts), unit, next((b for b in WEAKEST if any((Basis.SAID if x.basis is Basis.SAID else x.known) is b for x in parts)), Basis.CALCULATED),
                        _once(e for x in parts for e in x.elements), _once(s for x in parts for s in x.sources), "; ".join(said), doubts=_once((*doubts, *late)), own=own, left=aside, doors=_every_door(parts)))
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


AT_LEAST = "at least this much"
PART_MORE = "a part of it slopes or steps, which adds to this: how much was not read"
ALL_MORE = "it slopes or steps, which adds to this: how steep was not read"
ONLY_MORE = ("slopes", "ceiling", "drop")  # the doubts on a ceiling whose answer can only add to it


def _more(r: Room) -> str:
    """What the line of a ceiling that is not flat says, whoever saw it: it is never smaller than the plan under it (W1.522). Flat: nothing."""
    if r.ceiling != SLOPES:
        return ""
    return f"; {PART_MORE if r.ceiling_told and r.ceiling_told.source.how == IN_PART else ALL_MORE}"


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
        cut, said = nf.in_words(h, r, cut)
        lights, of = qty.lights_in_ceiling(m, r.id), {**m.holes, **m.ceiling_holes}

        def line(item: str, v: Value, unit: str, elements, sources, how: str, r=r, eyed=eyed, aside=aside, doors=(), lining=0.0) -> None:
            out[item].append(Line(st, item, called(h, r), v.number, unit, v.basis, elements, _once((r.source, *eyed, *sources)),
                                  how + ("; its doors and walls stay in their own counts" if aside else ""), r.id, aside, doors=doors, lining=lining))
        for item, v, holes, where, shape in ((FLOOR, qty.floor_area(m, r.id), cut, "the hole in it", "outline"), (CEILING, qty.ceiling_area(m, r.id), {**over, **lights}, "the hole in the floor above", "below")):
            stays = {i: off for i, off in holes.items() if rule and rule.stays(r, of[i].outline if i in lights else getattr(of[i], shape))}
            v = replace(v, number=v.number + sum(stays.values())) if stays else v
            if v.number < nf.LEAST.get(item in said, SCRAP_M2):
                continue                                      # all hole, or all open above: asked about, and named on the "not measured" page
            why = {i: "the roof light in it" if i in lights else "the stair drawn in it" if item == FLOOR and m.holes[i].source.how == DRAWN else where for i in holes}
            how = "area inside the walls" + (", part of them read by eye" if eyed else "") + ", scaled" + "".join(
                (f", {why[i]}, {off:.2f} m2, left in" if i in stays else f", less {off:.2f} m2 for {why[i]}") + (", read by eye" if of[i].basis is Basis.BY_EYE else "") for i, off in holes.items())
            how += said.get(item, "")
            how += f"; {rule.words}" if rule and holes else ""
            how += f"; the sheet prints {r.printed_area.number:.2f} m2, and inside the walls it is {r.outline_area:.2f} m2" if r.printed_area else ""
            if item == CEILING:
                how += f"; {r.ceiling}: " + {Basis.BY_EYE: "read by eye from a section", Basis.SAID: "said by the estimator"}.get(told.basis, "for now, until you answer") if told else "; taken as flat" if r.ceiling in FLAT else ""
                how += _more(r)
            line(item, v, "m2", (r.id, *holes), (*(of[i].source for i in holes), *([told.source] if told and item == CEILING else [])), how)
        if walls := room_walls(h, r.id):
            line(ROOM_WALLS, Value(walls.gross - walls.off, r.height.basis, r.height.question), "m2", (r.id, *_along(r), *walls.doors), (*h.high[r.id], *(m.openings[i].source for i in walls.doors)),
                 f"round the room along its walls, {r.height.number:.3f} m from floor to ceiling, {hs.known(h, (r.id,))[1]}{', though a drop or a slope is seen' if r.height.basis is Basis.ASSUMED else ''}, {_less(h, walls)}"
                 + _names(h, walls) + _one_look(h, walls.doors) + ("; windows are not read, so none is taken off" if st not in h.looked and any(m.walls[i].external for i in _along(r)) else ""),
                 doors=_doors_in(h, walls), lining=walls.lining)
        none = no_skirting(h, r.id)
        v, doors = skirting(h, r.id)
        if v.number is None or v.number < NO_LENGTH or (none and not none.waits):
            continue                                          # said on the "not measured" page
        aside = aside or none is not None
        line(PERIMETER, v, "m", (r.id, *_along(r), *doors), [m.openings[i].source for i in doors],
             f"round the room along its walls, less {len(doors)} door opening(s)" + (f"; for now in no total, until question {none.number} is answered" if none else ""), aside=aside)
    for r in fs.given(h, st):
        by, rest = m.floor_said[r.id].source, r.outline_area - said_floor_area(m.floor_said, r.id).number
        size = f"its outline is {r.outline_area:.2f} m2" + (f", and the other {rest:.2f} m2 counts as no floor" if rest > ROUND_M2 else "")
        v, over = said_floor_area(m.floor_said, r.id), qty.holes_in_ceiling(m, r.id)
        out[FLOOR].append(Line(st, FLOOR, called(h, r), v.number, "m2", v.basis, (r.id,), (by,), f"{by.how}; {size}; its skirting and walls are not measured", r.id))
        stay = {i for i in over if rule and rule.stays(r, m.holes[i].below)}
        if (c := qty.said_ceiling_area(m, r.id, stay)) and c.number >= OVERLAP_M2:
            full = qty.said_ceiling_area(m, r.id, over).number          # were nothing open above
            cut = [i for i in over if i not in stay] if c.number < full - ROUND_M2 else []
            less = ("the floor given there" if cut else "as large as the floor given there") if full <= v.number + ROUND_M2 else f"{full:.2f} m2 lie under a ceiling, as a hole in the space's own floor makes its ceiling no smaller"
            less += f", less {full - c.number:.2f} m2 that is open to the floor above" if cut else ""
            out[CEILING].append(Line(st, CEILING, called(h, r), c.number, "m2", c.basis, (r.id, *cut), _once((by, *(m.holes[i].source for i in cut))), f"{by.how}: {less}; {size}", r.id))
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
    high: float | None = None             # a room's ceiling: a door comes off up to it
    lining: float = 0.0                   # of a room's, less what comes off: how much of it lies on outside walls
    across: int = 0                       # of parts of walls: how many openings stand across the end of one

    @property
    def less(self) -> str:
        """What comes off, in words. Of a part with no opening in it, a hair may."""
        n, many = len(self.doors) - len(self.left_in), self.across > 1
        whose = "its share of the openings in this wall" if not n and self.off >= 0.01 else f"{n} opening(s)"
        what, them = f"{self.across} opening{'s stand' if many else ' stands'}", "them" if many else "it"
        across = f"; {what} across the end of a part: each part loses its own piece of {them}" if self.across else ""
        return f"less {self.off:.2f} m2 for {whose}{across}"


def room_walls(h: Held, room: str) -> Walls | None:
    """The walls of a room up to its ceiling, or to the top of a lower wall. None: no height was given, or no flat ceiling is over it."""
    m, r = h.model, h.model.rooms[room]
    high = r.height.number
    if high is None or r.ceiling not in FLAT or qty.ceiling_area(m, room).number < SCRAP_M2:
        return None
    drawn, off = _sides(h, room, windows=True)
    left = _unsized(m, off)
    on = [m.walls[e.id] if e.kind in ("wall", "end") else None for e in drawn]                # None: a pier, which is no wall held
    sides = [g.length((e.start, e.end)) * min(high, (w and w.height.number) or high) for e, w in zip(drawn, on, strict=True)]
    less = {i: long * min(high, m.openings[i].height.number) for i, long in off.items() if i not in left}
    lining = sum(x for x, w in zip(sides, on, strict=True) if w and w.external) - sum(x for i, x in less.items() if m.walls[m.openings[i].wall].external)
    return Walls(sum(sides), sum(less.values()), tuple(off), left, high, lining=lining)


def inside_walls(m: BimModel, ids: Iterable[str]) -> Walls:
    """One side of these inside walls, each along its middle x its height."""
    doors = tuple(o.id for o in m.openings.values() if o.wall in ids)
    got = qty.total_wall_areas(m, ids, left := _unsized(m, doors))
    return Walls(got.gross.number, got.deducted.number, doors, left)


def parts_of_walls(m: BimModel, of: sp.Spans) -> Walls:
    """The same of only so much of each wall. Of an opening that stands across the end of a part each part loses its own piece, and names it. The parts of a
    wall make up its gross and its net, and none is below zero. One with no size is still in the part that its middle stands in."""
    here, gross, net, across = set(), 0.0, 0.0, 0
    for i, spans in of.items():
        w, its = m.walls[i], [o for o in m.openings.values() if o.wall == i]
        left = _unsized(m, [o.id for o in its])
        sized = {o.id: sp.share(w, spans, o) for o in its if o.id not in left}
        here |= {o.id for o in its if (sp.holds(w, spans, o) if o.id in left else sized[o.id])}
        across += sum(0.0 < x < 1.0 for x in sized.values())
        all_ = qty.total_wall_areas(m, [i], left)
        whole = all_.gross.number, all_.gross.number - all_.deducted.number
        part = whole if sp.is_whole(w, spans) else _part(m, w, spans, whole, sized)
        gross, net = gross + part[0], net + part[1]
    doors = tuple(i for i in m.openings if i in here)
    off = gross - net if gross - net > sp.HAIR_M else 0.0
    return Walls(gross, off, doors, _unsized(m, doors), across=across)


def _part(m: BimModel, w: Wall, spans: Sequence[sp.Span], whole: tuple[float, float], sized: Collection[str]) -> tuple[float, float]:
    """The gross and the net of a part of a wall: of its gross as much as of its length, of its net as much as of its solid wall. So the parts make up both,
    whatever they are, and none is below zero. Solid is what the openings leave of the gross where they stand; a door may leave less than none there, as the
    faces of a wall may be shorter than its middle line, and then all the rest gives a hair (W1.580)."""
    (gross, net), long = whole, sp.long(spans) / w.length
    off = {i: qty.total_wall_areas(m, [w.id], [o.id for o in m.openings.values() if o.id != i]).deducted.number for i in sized}
    shared = (gross - net) / sum(off.values()) if sum(off.values()) else 0.0                # two that meet share a strip, which comes off once
    at = {i: sp.along(w, m.openings[i]) for i in sized}
    ends = sorted({0.0, w.length, *(t for s in (*spans, *at.values()) for t in s)})

    def solid(a: float, b: float) -> float:
        return max(0.0, (b - a) * (gross / w.length - sum(shared * off[i] / (d - c) for i, (c, d) in at.items() if c < (a + b) / 2 < d)))
    each = [(a, b, solid(a, b)) for a, b in pairwise(ends)]
    all_, mine = sum(x for *_, x in each), sum(x for a, b, x in each if any(c < (a + b) / 2 < d for c, d in spans))
    return gross * long, net * (mine / all_ if all_ > sp.HAIR_M else long)


def _unsized(m: BimModel, doors: Iterable[str]) -> tuple[str, ...]:
    return tuple(i for i in doors if None in (m.openings[i].width.number, m.openings[i].height.number))


def _every_door(parts: Iterable[Line]) -> tuple[DoorIn, ...]:
    return _once(y for x in parts for y in x.doors)


def _doors_in(h: Held, x: Walls) -> tuple[DoorIn, ...]:
    """The doors and open ways of these walls. A window is no part of it: it has a doubt of its own."""
    of = {i: h.model.openings[i] for i in x.doors}
    return tuple(DoorIn(i, o.storey, 1 + (i in h.two), o.kind != "door", i not in x.left_in) for i, o in of.items() if o.kind != "window")


def _less(h: Held, x: Walls) -> str:
    """What comes off, and what is still in it with the reason: the width of a door is mostly known, and its height not."""
    left = [y for y in _doors_in(h, x) if not y.is_off]
    what = "height" if all(h.model.openings[y.id].width.number is not None for y in left) else "size"
    counts = {name: sum(y.count for y in left if y.is_way == is_way) for name, is_way in (("door", False), ("open way", True))}
    kinds = [f"{n} {name}{'s' if n > 1 else ''}" for name, n in counts.items() if n]
    still = f"; the {what} of {' and '.join(kinds)} is not known, so {'it is' if sum(y.count for y in left) == 1 else 'they are'} still in it: too large" if left else ""
    return f"{x.less}{_by_answer(h, x)}{still}"


def _by_answer(h: Held, x: Walls) -> str:
    """How many of them come off at a height that a person gave; nothing where none does (W1.534)."""
    off = [y for y in _doors_in(h, x) if y.is_off]
    given: dict[str, int] = {}
    for y in off:
        if by := h.door_by.get(y.id):
            by += ", up to this ceiling" if x.high and h.model.openings[y.id].height.number > x.high + rules.EPS else ""
            given[by] = given.get(by, 0) + y.count
    read = sum(y.count for y in off if y.id not in h.door_by)
    return ": " + "; ".join((*(f"{n} {by}" for by, n in given.items()), *([f"{read} at the height read"] if read else []))) if given else ""


def _names(h: Held, x: Walls) -> str:
    """The windows that are still in the area, by name."""
    left = [op.called(h, i) for i in x.left_in if i in h.windows]
    return f"; not taken off, with no height we could use: {', '.join(left)}" if left else ""


def _one_look(h: Held, openings: Iterable[str]) -> str:
    """What a line says that rests on an opening found once: the two readings do not check it."""
    return "; its windows were looked for once: one reading, not two" if set(h.windows) & set(openings) else ""


def _doors(h: Held, st: str) -> list[Line]:
    """Doors with one leaf, size and fire rating are one line. The size is the leaf's; an outside door's is its hole's."""
    m, groups, asked = h.model, {}, {i for d in h.doubts for i in d.about}
    doors = {o: (m.walls[o.wall].external, TWO_DOORS if o.id in h.two else door_size(o)) for o in m.openings.values() if o.storey == st and o.kind == "door"}
    unsure = {its for o, its in doors.items() if o.id in asked}
    for o, its in doors.items():                              # one as drawn is not parted from those of its size that are in doubt
        groups.setdefault((*its, o.id in asked or o.id in h.as_drawn and its in unsure), []).append(o)
    out = []
    for (outside, size, doubt), doors in sorted(groups.items(), key=lambda x: x[0]):
        number = len(doors) * (2 if size == TWO_DOORS else 1)
        what = size if doubt or not h.as_drawn & {o.id for o in doors} else size.replace(NOT_READ, AS_DRAWN)
        out.append(Line(st, OUTSIDE_DOOR if outside else INSIDE_DOOR, what, number, "nr", Basis.CALCULATED, tuple(o.id for o in doors),
                        _once(o.source for o in doors), _counted(doors, size), doubt=doubt))
    return out + _lone_doors(h, st)


NOT_READ, AS_DRAWN = "as drawn: no printed size read", "width as drawn, no printed size read"           # of a door in doubt, and of one in none


def _counted(doors: Sequence[Opening], size: str) -> str:
    """How the doors of one line were counted, with their tags."""
    tags = [o.mark for o in doors if o.mark]
    if size == TWO_DOORS:
        whose = f"; a tag there is of one of the two, which one is not known: {', '.join(tags)}" if tags else ""
        return f"counted, two at each of {len(doors)} place{'s' * (len(doors) > 1)}{whose}"
    return "counted" + (f": {', '.join(tags)}" if len(tags) == len(doors) else "")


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
                 + ("; two doors side by side are one hole in it, as drawn" if h.two & {o.id for o in wide} else "")
                 + (f"; {late} more with no known width {'are' if late > 1 else 'is'} not in it" if late else ""))]


def door_size(o: Opening) -> str:
    """What a door's line calls it: leaf, size and fire rating. A height that a person gave for all doors is no reading of this one."""
    if o.height.basis is Basis.SAID:
        o = replace(o, height=Value(None, Basis.MISSING, o.height.question))
    def mm(w: Value, x: Value) -> str:
        if w.number is None:
            return "width not read" + (f", {x.number * 1000:.0f} mm high" if x.number is not None else "")
        return f"{w.number * 1000:.0f} x {x.number * 1000:.0f} mm" if x.number is not None else f"{w.number * 1000:.0f} mm wide, height not read"
    fire = "" if o.fire in ("not said", "none") else f", fire rating {o.fire}"
    if o.leaf_size is not None:
        leaf = {"pair": "pair, both leaves together ", "single": "single leaf ", "sliding": "sliding leaf "}.get(o.leaf, "leaf ")
        return leaf + mm(o.leaf_size.width, o.leaf_size.height) + fire
    printed = o.width.basis is Basis.SCHEDULE or (o.width.basis is Basis.ASSUMED and o.mark)      # assumed: printed for its tag, and in doubt; with no tag, a guess
    seen = "no printed size read" if o.width.number is None else NOT_READ if not printed else "as the schedule prints it" + ", in doubt" * (o.width.basis is Basis.ASSUMED)
    return f"opening {mm(o.width, o.height)}, {seen}{fire}"


# What a length of walls cannot tell apart, by whether it is of inside walls (W1.530; the count and the real mend: ticket 515)
SHARED = {False: "; a wall shared with a neighbour is counted in, if this floor has one",
          True: "; a wall between two houses of the same job is counted in, if there is one"}


PARTED = {OUTSIDE_WALL: SHARED_WALL, ROUND: SHARED_ROUND}             # by a person's word, at the end of a run (`sides.parted`, W1.531)


def _walls(h: Held, st: str) -> list[Line]:
    m = h.model
    walls, out = [w for w in m.walls.values() if w.storey == st], []

    groups = by_type(h, [w for w in walls if not w.external])
    for x in groups:
        out += _inside(h, st, x, _aside(groups))
    outside = [w for w in walls if w.external]
    if outside and m.is_closed(st):
        ring = [m.walls[i] for i in dict.fromkeys(i for _, i in m.loop(st))]
        by, how = _by_touch(h, st)
        out.append(_length(st, OUTSIDE_WALL, "all", ring, qty.centre_line(m, st).number, f"round the ring of outside walls, along the middle{how}", by))
        out.append(_length(st, ROUND, "all", ring, qty.outer_girth(m, st).number, f"round the outside face of the ring of outside walls{how}", by))
    elif outside:
        out.append(_length(st, OUTSIDE_WALL, "all", outside, sum(w.length for w in outside), f"the outside walls along the middle, added up as read: {_open(outside)}"))
    return out


def _length(st: str, item: str, what: str, of: Sequence[Wall], number: float, how: str, known: Basis | None = None, **more: object) -> Line:
    t = sorted(round(w.thickness * 1000) for w in of)
    drawn = f"thickness as drawn {t[0]} mm" + (f" to {t[-1]} mm" if t[0] != t[-1] else "")
    return Line(st, item, what, number, "m", known or _weakest(of), tuple(w.id for w in of), _once(w.source for w in of),
                f"{how}; openings not taken off; {drawn}{SHARED[item == INSIDE_WALL]}", **more)


MAY_CHANGE = "; a wall may change kind on its way: part it by metres"
MAY_BE_GLASS = "; glass may be in it: nobody said whether one of these walls is a glazed screen"
NO_AREA = {SCREEN: "; a glazed screen, by your answer: no area, as nobody gave its height, and the walls of the rooms beside it still hold it",
           STANDS: "; it stands already, by your answer: no work of yours, so it is in no area"}


def _aside(groups: Sequence[Group]) -> str:
    """What is in no area, as a person said that it is no partition of theirs."""
    of = [f"{much:.2f} m {words}" for name, words in ((SCREEN, "of glazed screen"), (STANDS, "that stand already"))
          if (much := sum(sp.length(x.of) for x in groups if x.name == name))]
    return f"; not in any area, as you said: {' and '.join(of)}" if of else ""


def _by_word(h: Held, x: Group) -> str:
    """What a person said of these walls, and that nobody spoke of glass in those that are new."""
    glass = MAY_BE_GLASS * (x.name not in WORDS and any(SCREEN not in h.spoken_of.get(h.model.walls[i].storey, {SCREEN}) for i in x.of))
    much = f"; {sum(sp.long(s) for _, s in parts):.2f} m of it is " if (parts := sp.parts(h.model, x.of)) else ""
    if not x.name:
        return (much and f"{much}what you left of walls that you parted") + glass
    whole = any(i in h.model.types_said for i in x.of)
    return NO_AREA.get(x.name, "; its type by your answer") + (much and f"{much}a part of a wall, as you gave it") + MAY_CHANGE * whole + glass


def _inside(h: Held, st: str, x: Group, aside: str) -> list[Line]:
    """The length and both areas of one group of inside walls. `aside`: what is in no area."""
    m, band, what, made, by_answer = h.model, [h.model.walls[i] for i in x.of], x.called, x.made, _by_word(h, x)
    parts, known, more = sp.parts(m, x.of), _weakest(band), {"made": made, "typed": bool(x.name)}
    known = Basis.SAID if parts and known not in WEAKEST else known                       # a person said where it is parted
    out = [_length(st, INSIDE_WALL, what, band, sp.length(x.of), f"each wall along its middle, added up{by_answer}", known, spans=parts, **more)]
    if x.name not in WORDS and (high := [w for w in band if w.height.number is not None]):
        ids, late = [w.id for w in high], [sp.long(x.of[w.id]) for w in band if w not in high]
        parts = sp.parts(m, of := {i: x.of[i] for i in ids})
        area = parts_of_walls(m, of) if parts else inside_walls(m, ids)
        basis, by = hs.known(h, ids)
        basis = Basis.SAID if parts and basis not in WEAKEST else basis
        how = (f"each wall along its middle x {' or '.join(f'{x:.3f}' for x in sorted({w.height.number for w in high}))} m high{_taken(h, high)}, {by}{by_answer}{aside}; one side; "
               + (f"{sum(late):.3f} m of this group waits for a height, not in it; " if late else ""))
        for item, number, words, doors, held in ((WALL_GROSS, area.gross, "openings not taken off", (), ()), (WALL_NET, area.gross - area.off, _less(h, area), area.doors, _doors_in(h, area))):
            sources = _once((*(w.source for w in high), *(s for i in ids for s in h.high[i]), *(m.openings[i].source for i in doors)))
            out.append(Line(st, item, what, number, "m2", basis, (*ids, *doors), sources, how + words, doors=held, spans=parts, **more))
    return out


def _taken(h: Held, high: Sequence[Wall]) -> str:
    """Where the heights of these walls are from, as far as no sheet prints them for the walls."""
    lifted, least = ({i for x in h.doubts if x.kind == kind and not (kind == "wall_two" and x.settled) for i in x.about} & {w.id for w in high} for kind in ("wall_door", "wall_two"))
    return (f"{', taken from the ceiling' if high[0].height.basis is Basis.ASSUMED else ''}"
            f"{', or from the highest one beside it: at least this high, as such a wall often goes on above' if least else ''}"
            f"{', or up to the head of a taller door' if lifted else ''}")


def _weakest(walls: Sequence[Wall]) -> Basis:
    return next((b for b in WEAKEST if any(w.basis is b for w in walls)), Basis.CALCULATED)


def _by_touch(h: Held, st: str) -> tuple[Basis | None, str]:
    """A ring that only the touch of its walls closes is assumed. Its lines say so, and which outside walls are not in them, whatever is answered (W1.505)."""
    if not (ring := h.model.body_ring(st)):
        return None, ""
    how = ", which touch all the way round and do not all meet end to end: see on the plan that they meet where the question has its rings"
    if long := [f"{h.model.walls[i].length:.2f} m" for i in ring[0].left_out]:
        how += f"; not in it, as no part of the way round: outside walls of {' and '.join(long)}"
    return Basis.ASSUMED, how


CHECK = "so the length may be too short or too long: measure it on the plan before you use it"


def _open(outside: Sequence[Wall]) -> str:
    """What an open ring lacks. Too short or too long: a wall may be missing, and one of a yard may be among them."""
    far = [far for _, far in rules.loose_ends(outside)]
    if not far:
        return f"they do not make one line round the house, {CHECK}"
    ends = f"{len(far)} of their ends meet no other" if len(far) > 1 else "one of their ends meets no other"
    wide = max((x for x in far if x is not None), default=None)
    return f"they do not all meet: {ends}{'' if wide is None else f', the widest {wide:.2f} m from the next'}, {CHECK}"


def _once(x: Iterable) -> tuple:
    return tuple(dict.fromkeys(x))


__all__ = ["CEILING", "DOORWAY", "FLOOR", "HOUSE", "INSIDE_DOOR", "INSIDE_WALL", "LINING", "NEW_GROSS", "NEW_LENGTH", "NEW_NET", "OUTSIDE_DOOR", "OUTSIDE_WALL", "PERIMETER", "ROOM_WALLS", "ROUND", "TOTAL", "WALL_GROSS", "WALL_NET", "WINDOW", "DoorIn", "HoleRule", "Line", "Walls", "ALL_MORE", "AT_LEAST", "PART_MORE", "called", "door_size", "doubted", "inside_walls", "keyed", "lines", "no_skirting", "room_walls", "skirting",
           "total_of", "with_totals"]
