"""Which elements of a floor are of the part that is theirs, and which of the rest (W1.543; design: architecture/design/part-of-a-job.md).
Reads the BIM model only."""
from __future__ import annotations

from collections.abc import Collection, Iterator
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TYPE_CHECKING

from bim.bimmodel import BimModel, Opening, Room, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist import places as pl

if TYPE_CHECKING:
    from bim.joblist.doubts import Doubt
    from bim.joblist.held import Held, Reading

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


def for_the_rest(r: Reading) -> Reading:
    """The same reading, for the list of what is not theirs. Of a floor that is all theirs that list has nothing."""
    return replace(r, part=replace(r.part or PartSaid((), ()), rest=True))


def place(r: Room) -> Pt:
    """A place well inside a room."""
    return g.area_where([r.points], all)[1]


def others(rooms: Collection[Room], said: PartSaid) -> set[str]:
    """The rooms that are not theirs: one of those places is in it, and none of theirs. What is one room now and was two, of which one is theirs, is theirs."""
    def has(r: Room, of: Collection[Pt]) -> bool:
        return any(g.point_in(p, r.points) for p in of)
    return {r.id for r in rooms if has(r, said.others) and not has(r, said.theirs)}


THEIRS, OTHER, BARE = range(3)


def _stretches(m: BimModel, w: Wall, not_theirs: Collection[str], but: Collection[str] = ()) -> Iterator[tuple[float, float, int]]:
    """A wall from end to end: from where to where one of their rooms stands on either side, only other rooms do, or none is held. `but`: as `beside` has it."""
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    on = []                                                   # (from, to, whether the room is theirs)
    for r in (r for r in m.rooms.values() if r.storey == w.storey and r.id not in but):
        for e in (e for loop in r.loops for e in loop if (e.kind, e.id) == ("wall", w.id)):
            lo, hi = sorted(min(max(g.dot(g.sub(p, w.start), u), 0.0), w.length) for p in (e.start, e.end))
            on.append((lo, hi, r.id not in not_theirs))
    for a, b in pairwise(sorted({0.0, w.length, *(x for y in on for x in y[:2])})):
        whose = {x[2] for x in on if x[0] <= a and b <= x[1]}
        yield a, b, THEIRS if True in whose else OTHER if whose else BARE


def beside(m: BimModel, w: Wall, not_theirs: Collection[str], but: Collection[str] = ()) -> tuple[float, float, float]:
    """The length of a wall in three: where one of their rooms stands on either side; where only other rooms do; and where no room is held on either.
    `but`: spaces that are nobody's, as a stair."""
    of = list(_stretches(m, w, not_theirs, but))
    return tuple(sum(b - a for a, b, kind in of if kind == k) for k in (THEIRS, OTHER, BARE))


@dataclass(frozen=True)
class Stretch:
    """Of one wall, what the list that is being made counts: `long` metres, `bare` of them with no room held on either side."""
    long: float
    bare: float = 0.0


def of_wall(h: Held, w: Wall) -> Stretch:
    """A stretch with no room beside it is theirs, unless the whole wall stands among other rooms."""
    if not h.others:
        return Stretch(0.0 if h.rest else w.length)
    theirs, other, bare = beside(h.model, w, h.others, _nobodys(h))
    if theirs <= CRUMB_M < other:                             # no room of theirs is beside it
        return Stretch(w.length if h.rest else 0.0)
    other = other if other > CRUMB_M else 0.0
    return Stretch(other) if h.rest else Stretch(w.length - other, bare if bare > CRUMB_M else 0.0)


def _nobodys(h: Held) -> list[str]:
    return [i for i in h.model.rooms if not h.is_listed(i)]


def is_cut_from(h: Held, o: Opening) -> bool:
    """Whether an opening comes off the metres of its wall that are in this list: by where it stands, whoever the door is counted for. Two walls may stand back
    to back, and a door in the one looks through both."""
    w = h.model.walls[o.wall]
    long = of_wall(h, w).long
    if not long or w.length - long <= CRUMB_M:
        return bool(long)
    t = o.offset.number + (o.width.number or 0.0) / 2
    return h.rest == any(a <= t <= b and kind == OTHER for a, b, kind in _stretches(h.model, w, h.others, _nobodys(h)))


def has_room(h: Held, room: str) -> bool:
    return (room in h.others) == h.rest


def is_the_rests(h: Held, about: Collection[str]) -> bool:
    """Whether all that a doubt names is not their work. One that names a storey, nothing, or a thing we do not know may be about theirs."""
    m = h.model

    def is_(i: str) -> bool:
        if i in m.walls:
            return not m.walls[i].external and not of_wall(h, m.walls[i]).long
        return i in h.others or i in m.openings and not has_opening(h, m.openings[i])
    return bool(about) and all(map(is_, about))


def doubts(h: Held) -> list[Doubt]:
    """Those that may be about their part."""
    return [d for d in h.doubts if not is_the_rests(h, d.about)]


def has_rooms(h: Held, rooms: Collection[str]) -> bool:
    """Of a thing between rooms: theirs where one of them is, or where no room is held."""
    of = [i for i in rooms if h.is_listed(i)]
    return (bool(of) and all(i in h.others for i in of)) == h.rest


def has_opening(h: Held, o: Opening) -> bool:
    return not (h.others or h.rest) or has_rooms(h, pl.doorway(h.model, o))


__all__ = ["NOT_HERE", "WHOLE_FLOOR", "PartSaid", "Stretch", "beside", "doubts", "for_the_rest", "has_opening", "has_room", "has_rooms", "is_cut_from",
           "is_the_rests", "of_wall", "others", "place"]
