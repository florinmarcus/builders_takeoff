"""The one cut of a finished list into what is their work and the rest (W1.543; design: architecture/design/part-of-a-job.md). All that is worked out
before it is of the whole floor and knows of no part. It reads the lines and the BIM model, and changes neither."""
from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise

from bim.bimmodel import BimModel, Opening, Room, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist import spans as sp
from bim.joblist.held import Held

CRUMB_M = 0.005                           # m: a shorter stretch is a hair between two drawn lines
WHOLE_FLOOR = "; of the whole floor, rooms that are not yours too"
NO_ROOM = "; no room of this floor is yours, so its outside walls are here"
NOT_HERE = "; a wall with a room of yours on one side is not here but in your part, and another firm may count it for its own side"
INSIDE = (li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET)
OUTSIDE = (li.OUTSIDE_WALL, li.ROUND, *li.PARTED.values())


@dataclass(frozen=True)
class PartSaid:
    """What a person said of one floor: a place in each room that is not theirs, and one in each other room that they were shown. So a room found again
    in another shape is still known."""
    others: tuple[Pt, ...]
    theirs: tuple[Pt, ...]


def place(r: Room) -> Pt:
    """A place well inside a room."""
    return g.area_where([r.points], all)[1]


def others(rooms: Collection[Room], said: PartSaid) -> frozenset[str]:
    """The rooms that are not theirs: one of those places is in it, and none of theirs. What is one room now and was two, of which one is theirs, is theirs."""
    def has(r: Room, of: Collection[Pt]) -> bool:
        return any(g.point_in(p, r.points) for p in of)
    return frozenset(r.id for r in rooms if has(r, said.others) and not has(r, said.theirs))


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
class Part:
    """One floor for one of the two lists: theirs, or the `rest`. `others`: its rooms that are not theirs."""
    h: Held
    others: frozenset[str]
    rest: bool = False

    @property
    def nobodys(self) -> list[str]:
        return [i for i in self.h.model.rooms if not self.h.is_listed(i)]

    @cached_property
    def is_none(self) -> bool:
        """Whether no room listed on the floor is theirs: then all of it is of the rest, its outside walls too."""
        m = self.h.model
        on = {m.rooms[i].storey for i in self.others}
        return not any(r.storey in on and self.h.is_listed(i) and i not in self.others for i, r in m.rooms.items())

    def wall(self, w: Wall) -> tuple[sp.Span, ...]:
        """What of a wall this list counts. A stretch with no room beside it is theirs, unless the whole wall stands among other rooms."""
        theirs, other, _ = beside(self.h.model, w, self.others, self.nobodys)
        if theirs <= CRUMB_M or other <= CRUMB_M:             # it goes whole, to one of the two
            return sp.whole(w) if (theirs <= CRUMB_M < other) == self.rest else ()
        return self._where(w, (OTHER,) if self.rest else (THEIRS, BARE))

    def bare(self, w: Wall) -> tuple[sp.Span, ...]:
        """What of it has no room held on either side."""
        return self._where(w, (BARE,))

    def _where(self, w: Wall, kinds: Collection[int]) -> tuple[sp.Span, ...]:
        return sp.joined((a, b) for a, b, kind in _stretches(self.h.model, w, self.others, self.nobodys) if kind in kinds)

    def cuts(self, o: Opening) -> bool:
        """Whether an opening comes off the metres of its wall that are in this list: by where it stands, whoever the door is counted for. Two walls may stand
        back to back, and a door in the one looks through both."""
        w = self.h.model.walls[o.wall]
        if (here := self.wall(w)) in ((), sp.whole(w)):
            return bool(here)
        t = o.offset.number + (o.width.number or 0.0) / 2
        return self.rest == any(a <= t <= b and kind == OTHER for a, b, kind in _stretches(self.h.model, w, self.others, self.nobodys))

    def has(self, i: str) -> bool:
        """Whether a room, a wall, a door or a window is in this list, in part or whole. Of a thing between rooms: theirs where one of them is, or where no
        room is held."""
        m = self.h.model
        if self.is_none:
            return self.rest
        if i in m.rooms:
            return (i in self.others) == self.rest
        if i in m.walls:
            return bool(self.wall(m.walls[i])) if not m.walls[i].external else not self.rest
        near = pl.doorway(m, m.openings[i]) if i in m.openings else ()
        if d := m.lone_doors.get(i):
            near = pl.rooms_near(m, d.storey, d.middle, pl.BESIDE_M)
        of = [r for r in near if self.h.is_listed(r)]
        return (bool(of) and all(r in self.others for r in of)) == self.rest


@dataclass(frozen=True)
class Cut:
    """The two lists. `floors`: each floor that a person spoke of, as their part has it; none: all of it is theirs, and the list is as it was."""
    theirs: list[li.Line]
    rest: list[li.Line] = field(default_factory=list)
    floors: Mapping[str, Part] = field(default_factory=dict)


def floors_of(of: Mapping[str, Held], said: Mapping[str, PartSaid]) -> dict[str, Part]:
    """Each floor that has a room which is not theirs, as their part has it."""
    def not_theirs(st: str, h: Held) -> frozenset[str]:
        return others([r for r in h.model.rooms.values() if r.storey == st and h.is_listed(r.id)], said[st])
    return {st: Part(h, out) for st, h in of.items() if st in said and (out := not_theirs(st, h))}


def are_in_theirs(lines: Sequence[li.Line], floors: Mapping[str, Part]) -> bool:
    """Whether any of these lines of the whole floor has something in their list. A total says so only where no other line is among them: it has every room."""
    def is_(x: li.Line) -> bool:
        p = floors.get(x.storey)
        return p is None or (not p.is_none if x.what == li.TOTAL else _cut(x, p) is not None)
    return bool(lines) and (not floors or any(map(is_, [x for x in lines if x.what != li.TOTAL] or lines)))


def parted(lines: Sequence[li.Line], of: Mapping[str, Held], said: Mapping[str, PartSaid]) -> Cut:
    """`of`: the floors as held; `said`: what a person said of them. Every line goes to one list or is cut between the two; every total is added up again."""
    if not (floors := floors_of(of, said)):
        return Cut(list(lines))
    return Cut(_list(lines, floors), _list(lines, {st: replace(p, rest=True) for st, p in floors.items()}), floors)


def _list(lines: Sequence[li.Line], floors: Mapping[str, Part]) -> list[li.Line]:
    rest = any(p.rest for p in floors.values())
    own = [y for x in lines if x.what != li.TOTAL and (y := _cut(x, floors[x.storey]) if x.storey in floors else None if rest else x)]
    here, totals = {(x.storey, x.item) for x in own if x.room}, [x for x in lines if x.what == li.TOTAL]
    gone = [x for x in totals if x.storey != li.HOUSE and (x.storey, x.item) not in here]                    # with no such total here, the house's says it
    more = {item: [d for z in gone if z.item == item for d in z.own] for item in li.ROOM}
    totals = [replace(x, own=tuple(dict.fromkeys((*x.own, *more[x.item])))) if x.storey == li.HOUSE else x for x in totals]
    return li.with_totals([*own, *totals], () if rest else None)


def _cut(x: li.Line, p: Part) -> li.Line | None:
    """What one list has of a line of the whole floor; None: nothing."""
    if p.is_none:
        return None if not p.rest else replace(x, how=x.how + NO_ROOM) if x.item in OUTSIDE else x
    if x.room:
        return x if p.has(x.room) else None
    if x.item in INSIDE:
        return _walls(x, p)
    if x.unit == "nr" or x.item == li.DOORWAY:
        return _doors(x, p)
    return None if p.rest else replace(x, how=x.how + WHOLE_FLOOR)


def _doors(x: li.Line, p: Part) -> li.Line | None:
    """Doors and windows, counted, and the floor in the doorways."""
    m = p.h.model
    all_ = [i for i in x.elements if i not in m.walls]
    if len(here := [i for i in all_ if p.has(i)]) == len(all_):
        return x
    if not here:
        return None
    if x.item == li.DOORWAY:
        of = [m.openings[i] for i in here if m.openings[i].width.number is not None]
        much, walls = sum(o.width.number * m.walls[o.wall].thickness for o in of), dict.fromkeys(o.wall for o in of)
        return _with(x, p, much, (*here, *walls), f"{len(here)} of these {len(all_)} doors") if of else None
    return _with(x, p, x.quantity * len(here) / len(all_), here, f"{len(here)} of these {len(all_)}{_tags(m, here)}")


def _tags(m: BimModel, ids: Sequence[str]) -> str:
    of = [(m.openings.get(i) or m.lone_doors[i]).mark for i in ids]
    return f" ({', '.join(of)})" if all(of) else ""


def _walls(x: li.Line, p: Part) -> li.Line | None:
    """The metres of inside walls, or an area of theirs, by the stretches that are of this list."""
    m = p.h.model
    had = sp.of_line(m, x)
    here = {i: s for i, of in had.items() if (s := sp.common(of, p.wall(m.walls[i])))}
    if not here:
        return None
    long, all_ = sp.length(here), sp.length(had)
    bare = sum(much for i, s in here.items() if (much := sp.long(sp.common(s, p.bare(m.walls[i])))) > CRUMB_M)
    told = (f"; {bare:.2f} m with no room held beside it are in it" if bare else "") if not p.rest else NOT_HERE
    if all_ - long < CRUMB_M:
        return replace(x, how=x.how + told)
    words = f"{long:.2f} m of these {all_:.2f} m of wall"
    if x.item == li.INSIDE_WALL:
        return _with(x, p, long, tuple(here), words, told, sp.parts(m, here))
    area = li.parts_of_walls(m, here, [i for i in x.elements if i in m.openings and p.cuts(m.openings[i])])
    if x.item == li.WALL_GROSS:
        return _with(x, p, area.gross, tuple(here), words, told, sp.parts(m, here))
    words += f", less {area.off:.2f} m2 for {len(area.doors) - len(area.left_in)} opening(s)"
    got = _with(x, p, area.gross - area.off, (*here, *area.doors), words, told, sp.parts(m, here))
    return replace(got, doors=tuple(y for y in x.doors if y.id in area.doors))


def _with(x: li.Line, p: Part, much: float, elements: Sequence[str], words: str, more: str = "", spans: tuple = ()) -> li.Line:
    """A line that is cut: its doubts are those of the whole's, but for one that names things of that line and none of them here."""
    doubts = tuple(d for d in x.doubts if not set(d.about) & set(x.elements) or set(d.about) & set(elements))
    how = x.how
    for found in {d.found for d in x.doubts if d.found} - {d.found for d in doubts}:
        how = how.replace(f"; {found}", "")
    how += f"; {'not yours' if p.rest else 'of your part'}: {words}{more}"
    return replace(x, quantity=much, elements=tuple(elements), spans=spans, doubts=doubts, how=how)


def is_the_rests(p: Part, about: Collection[str]) -> bool:
    """Whether all that a doubt names is not their work. One that names a storey, nothing, or a thing we do not know may be about theirs."""
    m = p.h.model
    return bool(about) and all((i in m.rooms or i in m.walls or i in m.openings or i in m.lone_doors) and not p.has(i) for i in about)


__all__ = ["NOT_HERE", "NO_ROOM", "WHOLE_FLOOR", "Cut", "Part", "PartSaid", "are_in_theirs", "beside", "floors_of", "is_the_rests", "others",
           "parted", "place"]
