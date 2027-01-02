"""The one cut of a finished list. It asks one thing of each line: where does it go? Into the draft, or aside, and why (W1.543, W1.571; design:
architecture/design/part-of-a-job.md), or into the draft as a new finish (W1.569; old-work.md). All that is worked out before it is of the whole floor
and knows of no part. It reads the lines and the BIM model, and changes neither."""
from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise

from bim.bimmodel import Basis, BimModel, Room, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist import spans as sp
from bim.joblist.held import Held
from bim.joblist.old_work import STAYS as AS_IT_IS
from bim.joblist.old_work import WorkSaid

CRUMB_M = 0.005                           # m: a shorter stretch is a hair between two drawn lines
WHOLE_FLOOR = "; of the whole floor, rooms that are not in this draft too"
NO_ROOM = "; no room of this floor is in the draft, so its outside walls are here"
YOURS, NOT_YOURS, NOT_HOME = ORDER = "of your part", "not yours", "not of this home"
# where a thing goes; one between two rooms goes to the first of theirs here, and so does one beside none
SAID_FIRST = (NOT_HOME, NOT_YOURS)        # of a room that was given two reasons the first holds
NOT_HERE = {NOT_YOURS: "; a wall with a room of yours on one side is not here but in your part, and another firm may count it for its own side",
            NOT_HOME: "; a wall with a room of the home on one side is not here but in the draft"}
STAYS = "stays as it is"                  # of a floor or a ceiling alone, where its room goes into the draft
REASONS = (NOT_YOURS, NOT_HOME, STAYS)    # why a line goes aside
OF_OLD_WORK = (li.FLOOR, li.CEILING)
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


def _stretches(m: BimModel, w: Wall, where: Mapping[str, str], but: Collection[str] = ()) -> Iterator[tuple[float, float, str]]:
    """A wall from end to end: from where to where, and where that goes by the rooms on its two sides; "": no room is held there. `where`: of each room that
    does not go into the draft. `but`: as `beside` has it."""
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    on = []                                                   # (from, to, where the room goes)
    for r in (r for r in m.rooms.values() if r.storey == w.storey and r.id not in but):
        for e in (e for loop in r.loops for e in loop if (e.kind, e.id) == ("wall", w.id)):
            lo, hi = sorted(min(max(g.dot(g.sub(p, w.start), u), 0.0), w.length) for p in (e.start, e.end))
            on.append((lo, hi, where.get(r.id, YOURS)))
    for a, b in pairwise(sorted({0.0, w.length, *(x for y in on for x in y[:2])})):
        yield a, b, _first([x[2] for x in on if x[0] <= a and b <= x[1]])


def _first(of: Collection[str], none: str = "") -> str:
    """Where a thing between rooms that go there goes itself."""
    return min(of, key=ORDER.index, default=none)


def beside(m: BimModel, w: Wall, not_theirs: Collection[str], but: Collection[str] = ()) -> tuple[float, float, float]:
    """The length of a wall in three: where one of their rooms stands on either side; where only other rooms do; and where no room is held on either.
    `but`: spaces that are nobody's, as a stair."""
    of = list(_stretches(m, w, dict.fromkeys(not_theirs, NOT_YOURS), but))
    return tuple(sum(b - a for a, b, to in of if to == k) for k in (YOURS, NOT_YOURS, ""))


@dataclass(frozen=True)
class Part:
    """One floor for one of the lists, `to`. `where`: of each room of it that does not go into the draft, where it goes."""
    h: Held
    where: Mapping[str, str]
    to: str = YOURS

    @property
    def others(self) -> frozenset[str]:
        return frozenset(self.where)

    @property
    def nobodys(self) -> list[str]:
        return [i for i in self.h.model.rooms if not self.h.is_listed(i)]

    @cached_property
    def goes(self) -> frozenset[str]:
        """Where the rooms of the floor go."""
        m = self.h.model
        on = {m.rooms[i].storey for i in self.where}
        return frozenset(self.where.get(i, YOURS) for i, r in m.rooms.items() if r.storey in on and self.h.is_listed(i))

    @property
    def is_none(self) -> bool:
        """Whether no room listed on the floor is theirs: then nothing of it is, its outside walls neither."""
        return YOURS not in self.goes

    @property
    def rest(self) -> bool:
        return self.to != YOURS

    def wall(self, w: Wall) -> tuple[sp.Span, ...]:
        """What of a wall this list counts. A stretch with no room beside it goes with the first of those that stand along the wall."""
        of = [(x, sp.joined((a, b) for a, b, to in self._along(w) if to == x)) for x in ORDER]
        of = [(x, its) for x, its in of if sp.long(its) > CRUMB_M] or [(_first(self.goes), ())]
        (main, _), *more = of
        if self.to == main:
            return sp.rest(w, [y for _, its in more for y in its])
        return dict(more).get(self.to, ())

    def bare(self, w: Wall) -> tuple[sp.Span, ...]:
        """What of it has no room held on either side."""
        return sp.joined((a, b) for a, b, to in self._along(w) if not to)

    def _along(self, w: Wall) -> Iterator[tuple[float, float, str]]:
        return _stretches(self.h.model, w, self.where, self.nobodys)

    def has(self, i: str) -> bool:
        """Whether a room, a wall, a door or a window is in this list, in part or whole. Of a thing between rooms: the first of where they go; where no room
        is held, that of the whole floor."""
        m = self.h.model
        if len(self.goes) == 1:
            return self.to in self.goes
        if i in m.rooms:
            return self.where.get(i, YOURS) == self.to
        if i in m.walls:
            return bool(self.wall(m.walls[i])) if not m.walls[i].external else self.to == _first(self.goes)
        near = pl.doorway(m, m.openings[i]) if i in m.openings else ()
        if d := m.lone_doors.get(i):
            near = pl.rooms_near(m, d.storey, d.middle, pl.BESIDE_M)
        return _first([self.where.get(r, YOURS) for r in near if self.h.is_listed(r)], _first(self.goes)) == self.to


@dataclass(frozen=True)
class Cut:
    """The lists: theirs, and what goes aside by its reason. `floors`: each floor that a person spoke of, as their part has it; none: all of it is theirs,
    and the list is as it was."""
    theirs: list[li.Line]
    aside: Mapping[str, list[li.Line]] = field(default_factory=dict)
    floors: Mapping[str, Part] = field(default_factory=dict)

    @property
    def rest(self) -> list[li.Line]:
        return [x for of in self.aside.values() for x in of]


Said = Mapping[str, Mapping[str, PartSaid]]                   # by floor, and there by the reason a room goes aside


def floors_of(of: Mapping[str, Held], said: Said) -> dict[str, Part]:
    """Each floor that has a room which goes aside, as their part has it."""
    def where(st: str, h: Held) -> dict[str, str]:
        rooms = [r for r in h.model.rooms.values() if r.storey == st and h.is_listed(r.id)]
        return {i: why for why in reversed(SAID_FIRST) if why in said[st] for i in others(rooms, said[st][why])}
    return {st: Part(h, out) for st, h in of.items() if st in said and (out := where(st, h))}


Of = tuple[str, str, str | None]                              # a line of a room: its storey, its item, the room


def staying(of: Mapping[str, Held], work: Mapping[str, WorkSaid]) -> frozenset[Of]:
    """The floors and ceilings that stay as they are, as a person said."""
    return frozenset((st, item, r.id) for st, said in work.items() for r in of[st].model.rooms.values() if r.storey == st
                     for item in OF_OLD_WORK if said.of(item, r) == AS_IT_IS)


def are_in_theirs(lines: Sequence[li.Line], floors: Mapping[str, Part], stays: Collection[Of] = ()) -> bool:
    """Whether any of these lines of the whole floor has something in their list. A total says so only where no other line is among them: it has every room."""
    def is_(x: li.Line) -> bool:
        if (x.storey, x.item, x.room) in stays:
            return False
        p = floors.get(x.storey)
        return p is None or (not p.is_none if x.what == li.TOTAL else _cut(x, p) is not None)
    return bool(lines) and (not (floors or stays) or any(map(is_, [x for x in lines if x.what != li.TOTAL] or lines)))


def parted(lines: Sequence[li.Line], of: Mapping[str, Held], said: Said, work: Mapping[str, WorkSaid] | None = None) -> Cut:
    """`of`: the floors as held; `said`: what a person said of them, and `work`, of their work where the old house stands. Every line goes to one list or is
    cut between them; every total is added up again."""
    floors = floors_of(of, said)
    lines = [_worked(x, of, floors, work) for x in lines] if work else lines
    marked = {why: its for why in REASONS if (its := [x for x in lines if x.aside == why])}          # said of that very line
    lines, is_worked = [x for x in lines if not x.aside], any(x.work for x in lines)
    if STAYS in marked:
        marked[STAYS] = li.with_totals([*marked[STAYS], *(x for x in lines if x.what == li.TOTAL)], ())
    if not floors:
        return Cut(_list(lines, {}) if is_worked else lines, marked)
    reasons = [why for why in ORDER[1:] if any(why in p.goes for p in floors.values())]
    aside = {why: _list(lines, {st: replace(p, to=why) for st, p in floors.items()}) for why in reasons}
    aside = {why: [*aside.get(why, ()), *marked.get(why, ())] for why in REASONS if why in aside or why in marked}
    return Cut(_list(lines, floors), aside, floors)


def _worked(x: li.Line, of: Mapping[str, Held], floors: Mapping[str, Part], work: Mapping[str, WorkSaid]) -> li.Line:
    """A floor or a ceiling of a room that goes into the draft, with what the work on it is, as a person said: to stay there, or aside as what stays."""
    if x.item not in OF_OLD_WORK or not x.room or x.storey not in work or (x.storey in floors and not floors[x.storey].has(x.room)):
        return x
    if not (kind := work[x.storey].of(x.item, of[x.storey].model.rooms[x.room])):
        return x
    how = f"{x.how}; {work[x.storey].words(x.item, kind)}"
    return replace(x, work=kind, aside=STAYS * (kind == AS_IT_IS), how=how, known=x.known if x.known in li.WEAKEST else Basis.SAID)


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
    if len(p.goes) == 1:                                      # all of it goes one way
        return None if p.to not in p.goes else replace(x, how=x.how + NO_ROOM) if x.item in OUTSIDE else x
    if x.room:
        return x if p.has(x.room) else None
    if x.item in INSIDE:
        return _walls(x, p)
    if x.unit == "nr" or x.item == li.DOORWAY:
        return _doors(x, p)
    return replace(x, how=x.how + WHOLE_FLOOR) if p.to == _first(p.goes) else None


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
    told = (f"; {bare:.2f} m with no room held beside it are in it" if bare else "") if not p.rest else NOT_HERE[p.to]
    if all_ - long < CRUMB_M:
        return replace(x, how=x.how + told)
    words = f"{long:.2f} m of these {all_:.2f} m of wall"
    if x.item == li.INSIDE_WALL:
        return _with(x, p, long, tuple(here), words, told, sp.parts(m, here))
    area = li.parts_of_walls(m, here)
    if x.item == li.WALL_GROSS:
        return _with(x, p, area.gross, tuple(here), words, told, sp.parts(m, here))
    words += f", {area.less}"
    got = _with(x, p, area.gross - area.off, (*here, *area.doors), words, told, sp.parts(m, here))
    return replace(got, doors=tuple(y for y in x.doors if y.id in area.doors))


def _with(x: li.Line, p: Part, much: float, elements: Sequence[str], words: str, more: str = "", spans: tuple = ()) -> li.Line:
    """A line that is cut: its doubts are those of the whole's, but for one that names things of that line and none of them here."""
    doubts = tuple(d for d in x.doubts if not set(d.about) & set(x.elements) or set(d.about) & set(elements))
    how = x.how
    for found in {d.found for d in x.doubts if d.found} - {d.found for d in doubts}:
        how = how.replace(f"; {found}", "")
    how += f"; {p.to}: {words}{more}"
    return replace(x, quantity=much, elements=tuple(elements), spans=spans, doubts=doubts, how=how)


def is_the_rests(p: Part, about: Collection[str]) -> bool:
    """Whether all that a doubt names is not their work. One that names a storey, nothing, or a thing we do not know may be about theirs."""
    m = p.h.model
    return bool(about) and all((i in m.rooms or i in m.walls or i in m.openings or i in m.lone_doors) and not p.has(i) for i in about)


__all__ = ["NOT_HERE", "NOT_HOME", "NOT_YOURS", "NO_ROOM", "ORDER", "STAYS", "WHOLE_FLOOR", "YOURS", "Cut", "Of", "Part", "PartSaid", "are_in_theirs",
           "beside", "floors_of", "is_the_rests", "others", "parted", "place", "staying"]
