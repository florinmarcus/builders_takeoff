"""What a person said at gate 2 of the spaces on no floor line, into the BIM model (W1.470; design: architecture/design/quantities.md, "Floor that a person gave").
Nothing about who answered is kept."""
from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, FloorSaidIn, Room, Source, Value
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.floor_said import most_floor, own_hole
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.joblist import places as pl
from bim.joblist.doubts import told

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading


@dataclass(frozen=True)
class FloorAnswer:
    """`place`: the space, by its size and where it lies, as `place_of` names it: never by a number of ours. `m2` None: all of it; 0: none. `ceiling` None: not said. `when`: date and time."""
    place: str
    m2: float | None
    ceiling: bool | None
    when: str


PLACE = re.compile(r"\d+\.\d\d m2 at -?\d+\.\d\d;-?\d+\.\d\d")      # as `place_of` writes it


def place_of(r: Room) -> str:
    x, y = g.area_where([r.points], all)[1]
    return f"{r.outline_area:.2f} m2 at {x:.2f};{y:.2f}"


def called(r: Room) -> str:
    return f"{' + '.join(r.names) or 'a space with no name read'}, {r.outline_area or 0:.2f} m2"


def _found(h: Held, st: str) -> dict[str, Room]:
    """The storey's spaces held with no floor, scraps apart, by place."""
    return {place_of(r): r for r in (h.model.rooms[i] for i in h.no_floor) if r.storey == st}


def whole(h: Held, r: Reading) -> set[str]:
    """The spaces said to be all floor. Such a one opens nothing below, so it is no place where the storey's floor may be open."""
    found = _found(h, r.storey) if r.floor_said else {}
    ids = {found[a.place].id for a in r.floor_said if a.m2 is None and a.place in found}
    h.open_up = [x for x in h.open_up if x[1] not in ids]
    return ids


def hold(h: Held, r: Reading) -> None:
    """Each answer into the BIM model, once the storey's holes are held: what they cover comes off "all". One whose space is not there as it was read then is not used, and said."""
    st, m, found = r.storey, h.model, _found(h, r.storey) if r.floor_said else {}
    for a in r.floor_said:
        if (room := found.get(a.place)) is None:
            h.note(st, "no_effect", said=f"What a person said at the second stop, {a.when}, of a space of {a.place} is not used: no space that is left out lies there now.")
            continue
        most = most_floor(m, room.id)
        m2 = most if a.m2 is None else a.m2
        if a.m2 is None and most < OVERLAP_M2:                # else we would write down a "none" that nobody said
            h.note(st, "no_effect", said=f"A person said at the second stop, {a.when}, that all of {called(room)} is floor. It adds nothing: another room or hole covers all of it.")
            continue
        words = _words(room, a, m2)
        q = h.question(f"How much of this space is floor: {called(room)}, {a.place.partition(' m2 ')[2]}?", st, room.id)
        m.answer(q, f"{words}. Given at the second stop, {a.when}.")
        got = m.say_floor(FloorSaidIn(room.id, Value(m2, Basis.SAID, q), Source(r.sheet, r.page, f"typed by you at the second stop, {a.when}"), a.ceiling))
        if not got.accepted:
            h.refused.append(f"{st} {room.id}: {got.rule}: {got.message}")
            h.note(st, "no_effect", said=f"What a person said at the second stop, {a.when}, of {called(room)} is not used: {got.message}")
            continue
        h.doubts = [told(d, words, True) if d.kind == "stair" and room.id in d.about else d for d in h.doubts]
        if not m2:
            continue
        h.note(st, "said_walls", about=(room.id,))
        if a.ceiling is None:
            h.note(st, "said_ceiling", about=(room.id,))
        if a.m2 is not None and (hole := own_hole(room, m.holes.values())) and hole.under:
            h.note(hole.under.storey, "said_part", about=[i for i in pl.under(m, hole.under.shift, hole.under.storey, room) if h.is_listed(i) or has_ceiling(h, i)])


def has_ceiling(h: Held, i: str) -> bool:
    """A space whose floor a person gave, with a ceiling: what is open above may take some of it."""
    x = h.model.floor_said.get(i)
    return bool(x and x.floor.number and x.has_ceiling)


def under_open_floor(h: Held) -> None:
    """Last, when the holes of the storey above are held."""
    for i in h.model.floor_said:
        if qty.which_part_is_open(h.model, i):
            h.note(h.model.rooms[i].storey, "said_open", about=(i,))


def _words(r: Room, a: FloorAnswer, m2: float) -> str:
    if not m2:
        return f"No floor in {called(r)}"
    much = f"All of {called(r)}, is floor" + (f", less what is covered there already: {m2:.2f} m2" if m2 < (r.outline_area or 0) - 0.005 else "") if a.m2 is None else f"{m2:.2f} m2 of {called(r)}, is floor"
    return much + {None: "", True: ", and it has a ceiling", False: ", and it has no ceiling"}[a.ceiling]


def given(h: Held, st: str) -> Collection[Room]:
    """The spaces of a storey whose floor, or a part of it, a person gave."""
    return [h.model.rooms[i] for i, x in h.model.floor_said.items() if x.floor.number and h.model.rooms[i].storey == st and not h.is_listed(i)]


__all__ = ["PLACE", "FloorAnswer", "called", "given", "has_ceiling", "hold", "place_of", "under_open_floor", "whole"]
