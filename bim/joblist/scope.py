"""Which elements of a floor are of the part that is theirs, and which of the rest (W1.543; design: architecture/design/part-of-a-job.md).
Reads the BIM model only."""
from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from bim.bimmodel import BimModel, Opening, Room, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist import places as pl
from bim.joblist.doubts import Doubt

if TYPE_CHECKING:
    from bim.joblist.held import Held

CRUMB_M = 0.005                           # m: a shorter stretch is a hair between two drawn lines
WHOLE_FLOOR = "; of the whole floor, rooms that are not yours too"
NOT_HERE = "; a wall with a room of yours on one side is not here but in your part, and another firm may count it for its own side"


@dataclass(frozen=True)
class PartSaid:
    """What a person said of one floor: a place in each room that is not theirs, and one in each other room that they were shown. So a room found again
    in another shape is still known. `rest`: the list is made for what is not theirs."""
    others: tuple[Pt, ...]
    theirs: tuple[Pt, ...]
    rest: bool = False


def place(r: Room) -> Pt:
    """A place well inside a room."""
    return g.area_where([r.points], all)[1]


def others(rooms: Collection[Room], said: PartSaid) -> set[str]:
    """The rooms that are not theirs: one of those places is in it, and none of theirs. What is one room now and was two, of which one is theirs, is theirs."""
    def has(r: Room, of: Collection[Pt]) -> bool:
        return any(g.point_in(p, r.points) for p in of)
    return {r.id for r in rooms if has(r, said.others) and not has(r, said.theirs)}


def beside(m: BimModel, w: Wall, not_theirs: Collection[str], but: Collection[str] = ()) -> tuple[float, float, float]:
    """The length of a wall in three: where one of their rooms stands on either side; where only other rooms do; and where no room is held on either.
    `but`: spaces that are nobody's, as a stair."""
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    on = []                                                   # (from, to, whether the room is theirs)
    for r in (r for r in m.rooms.values() if r.storey == w.storey and r.id not in but):
        for e in (e for loop in r.loops for e in loop if (e.kind, e.id) == ("wall", w.id)):
            lo, hi = sorted(min(max(g.dot(g.sub(p, w.start), u), 0.0), w.length) for p in (e.start, e.end))
            on.append((lo, hi, r.id not in not_theirs))
    out = [0.0, 0.0, 0.0]
    for a, b in pairwise(sorted({0.0, w.length, *(x for y in on for x in y[:2])})):
        whose = {x[2] for x in on if x[0] <= a and b <= x[1]}
        out[0 if True in whose else 1 if whose else 2] += b - a
    return tuple(out)


@dataclass(frozen=True)
class Stretch:
    """Of one wall, what the list that is being made counts: `long` metres, `bare` of them with no room held on either side."""
    long: float
    bare: float = 0.0


def of_wall(h: Held, w: Wall) -> Stretch:
    """A stretch with no room beside it is theirs, unless the whole wall stands among other rooms."""
    if not h.others:
        return Stretch(0.0 if h.rest else w.length)
    theirs, other, bare = beside(h.model, w, h.others, [i for i in h.model.rooms if not h.is_listed(i)])
    is_theirs = theirs > CRUMB_M or other <= CRUMB_M
    if h.rest:
        return Stretch(other if is_theirs and other > CRUMB_M else 0.0 if is_theirs else w.length)
    return Stretch(w.length - (other if other > CRUMB_M else 0.0), bare if bare > CRUMB_M else 0.0) if is_theirs else Stretch(0.0)


def has_room(h: Held, room: str) -> bool:
    return (room in h.others) == h.rest


def has_rooms(h: Held, rooms: Collection[str]) -> bool:
    """Of a thing between rooms: theirs where one of them is, or where no room is held."""
    of = [i for i in rooms if h.is_listed(i)]
    return (bool(of) and all(i in h.others for i in of)) == h.rest


def has_opening(h: Held, o: Opening) -> bool:
    return not (h.others or h.rest) or has_rooms(h, pl.doorway(h.model, o))


def is_cut_from(h: Held, o: Opening, long: float) -> bool:
    """Whether an opening comes off the `long` metres of its wall that this list has: always where that is the whole wall, whoever the door is counted for.
    Two walls back to back each have a room on one side only, and a door in one looks through both."""
    return h.model.walls[o.wall].length - long <= CRUMB_M or has_opening(h, o)


def has_doubt(h: Held, d: Doubt) -> bool:
    """Whether a doubt can bear on this list: one on rooms, walls and doors that are all of the other is none of it. One on anything else is on both."""
    m = h.model
    if not (h.others or h.rest) or not d.about or d.storey in d.about:
        return True
    return any(has_room(h, i) if i in m.rooms and h.is_listed(i) else has_opening(h, m.openings[i]) if i in m.openings
               else m.walls[i].external or of_wall(h, m.walls[i]).long > 0 if i in m.walls else True for i in d.about)


__all__ = ["NOT_HERE", "WHOLE_FLOOR", "PartSaid", "Stretch", "beside", "has_doubt", "has_opening", "has_room", "has_rooms", "is_cut_from", "of_wall", "others",
           "place"]
