"""Two readings of one house, line by line (design: architecture/design/quantities.md, "Two readings"). A line is clear only when both readings bear it out."""
from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel, Opening
from bim.bimmodel import geometry as g
from bim.joblist import places as pl
from bim.joblist.doubts import (
    DOORS,
    ONE_BY_ONE,
    WINDOW,
    DOORWAY,
    PERIMETER,
    ROOM,
    STAIRCASE,
    Doubt,
    text,
)
from bim.joblist.held import Held, is_listed
from bim.joblist.lines import (
    HOUSE,
    TOTAL,
    WEAKEST,
    Line,
    door_size,
    doubted,
    keyed,
    total_of,
)
from bim.joblist.questions import DONT_KNOW, bare
from bim.joblist.stairs_apart import as_second, said_already

SAME = 0.02                               # of the first reading's quantity
LEAST = {"m2": 0.05, "m": 0.05}           # and at least this much: 10 mm, as far as two walls may be off and still meet, on each side of a space (questions.md)
DOOR_M = 0.3                              # two doors this near each other are one
SHARED = 0.5                              # two outlines are one room when they share over this much of each


@dataclass(frozen=True)
class Row:
    line: Line
    other: Line | None                    # doors of one size: all of them, clear or in doubt, in one line
    ours: Line                            # what of the first reading stands against it: the line, or all its doors of that size
    alike: tuple[float, float] | None = None                  # the floor in the doorways, by both readings, of what no question on a door explains: `doorways_apart`

    @property
    def pair(self) -> tuple[float, float] | None:
        """The two numbers laid beside each other. None: the second reading has none."""
        return self.alike or (None if self.other is None else (self.ours.quantity, self.other.quantity))

    @property
    def second(self) -> float:
        """What the line is by the second reading: the floor in the doorways keeps what a question on a door is about."""
        return self.other.quantity if self.alike is None else self.line.quantity + self.alike[1] - self.alike[0]

    @property
    def agrees(self) -> bool:
        return self.pair is not None and _near(self.pair[1], replace(self.ours, quantity=self.pair[0]))

    @property
    def slight(self) -> bool:
        """Over 2% apart, and by too little to matter."""
        return self.agrees and abs(self.pair[1] - self.pair[0]) > SAME * abs(self.pair[0]) + 1e-9


def _near(other: float, ours: Line) -> bool:
    return other == ours.quantity if ours.unit == "nr" else abs(other - ours.quantity) <= max(SAME * abs(ours.quantity), LEAST.get(ours.unit, 0.0)) + 1e-9


def differ_place(x: Line, name: Callable[[str], str]) -> str:
    return f"differ|{x.storey}|{name(x.room) if x.room else f'{x.item}, {x.what}'}"


def pair_rooms(a: BimModel, b: BimModel, listed: bool = True) -> dict[str, str]:
    """The second reading's rooms and doors: the first reading's in the same place. Not only the `listed` ones: stairs and scraps too."""
    out = {}
    for s in (r for r in b.rooms.values() if is_listed(r) or not listed):
        for r in (r for r in a.rooms.values() if r.storey == s.storey and (is_listed(r) or not listed)):
            shared = g.shared_area(r.points, s.points)
            if shared > SHARED * r.outline_area and shared > SHARED * s.outline_area:
                out[s.id] = r.id
    near = sorted((off, s.id, o.id) for s in b.openings.values() for o in a.openings.values() if o.storey == s.storey and "window" not in (o.kind, s.kind) and (off := math.dist(pl.middle(a, o), pl.middle(b, s))) < DOOR_M)
    near += sorted((off, s.id, o.id) for s in b.lone_doors.values() for o in a.lone_doors.values() if o.storey == s.storey and (off := math.dist(o.middle, s.middle)) < DOOR_M)
    doors = [[*((o.storey, i, pl.middle(m, o), False) for i, o in m.openings.items() if o.kind == "door"), *((o.storey, i, o.middle, True) for i, o in m.lone_doors.items())] for m in (a, b)]
    near += sorted((off, s, o) for st, s, q, by_itself in doors[1] for sto, o, p, too in doors[0] if st == sto and by_itself != too and (off := math.dist(p, q)) < DOOR_M)      # last: in a wall in one reading, by itself in the other
    for _, s, o in near:                                      # the nearest two first: each door stands for one other. Windows: `openings.pair_windows`
        if s not in out and o not in out.values():
            out[s] = o
    return out


def same_shape(one: Sequence[tuple[float, float]], other: Sequence[tuple[float, float]]) -> bool:
    """Two outlines that share over half of each."""
    shared = g.shared_area([one], [other])
    return shared > SHARED * g.shared_area([one], [one]) and shared > SHARED * g.shared_area([other], [other])


def doors_apart(a: Held, b: Held) -> None:
    """Every door the two readings do not both have, with one tag and size: a doubt on that door, in the first reading's table. One that went from a reading
    with a wall said to be none was found there: that reading asks about it, and nothing here says that it was not (W1.426)."""
    pairs = pair_rooms(a.model, b.model)
    theirs = {o: s for s, o in pairs.items()}
    for x in a.model.lone_doors.values():
        if not _door_at(b.model, x.storey, x.middle) and not _went(b, x.storey, x.middle, x.mark):
            a.note(x.storey, "lone_door", about=(x.id,), said="Our second reading did not find this door, and we hold no wall here. Is there a door?")
    for x in b.model.lone_doors.values():
        if not _door_at(a.model, x.storey, x.middle) and not _went(a, x.storey, x.middle, x.mark):
            a.lost(x.storey, "inside_door_lost", "Our second reading found a door here with no wall held, and the first did not. It is not counted.", at=x.middle)
    for o in [o for o in a.model.openings.values() if o.kind == "door"]:
        if theirs.get(o.id) not in b.model.openings and _lone_at(b.model, o.storey, pl.middle(a.model, o)):
            continue                                          # there, with no wall held: the same door
        other = b.model.openings.get(theirs.get(o.id, ""))
        if why := "has it in what you said is no wall" if other is None and _went(b, o.storey, pl.middle(a.model, o), o.mark) else _other_door(a.model, o, b.model, other):
            a.note(o.storey, "door", about=(o.id, *pl.doorway(a.model, o)), said=text("door", f"our second reading {why}"))
    for o in [o for o in b.model.openings.values() if o.kind == "door"]:
        ours = a.model.openings.get(pairs.get(o.id, ""))
        if (ours is None or ours.kind != "door") and not _lone_at(a.model, o.storey, pl.middle(b.model, o)) and not _went(a, o.storey, pl.middle(b.model, o), o.mark):
            a.lost(o.storey, "outside_door_lost" if b.model.walls[o.wall].external else "inside_door_lost",
                   f"Our second reading found {f'door {o.mark}' if o.mark else 'a door with no tag'} here, {door_size(o)}, and the first did not. It is not counted.",
                   about=[pairs[r] for r in pl.doorway(b.model, o) if r in pairs], at=pl.middle(b.model, o))


def _went(h: Held, st: str, at: tuple[float, float], tag: str | None) -> bool:
    """A door stood there until its wall was said to be none: anywhere in that wall's thickness, as the other reading may have a thin one there. Two different tags are two doors."""
    return any(x.wall_m and x.storey == st and math.dist(x.at, at) < DOOR_M + x.wall_m / 2 and (x.tag == tag or None in (x.tag, tag)) for x in h.taken)


def _lone_at(m: BimModel, st: str, at: tuple[float, float]) -> bool:
    """A door held with no wall stands there."""
    return any(d.storey == st and math.dist(d.middle, at) < DOOR_M for d in m.lone_doors.values())


def _door_at(m: BimModel, st: str, at: tuple[float, float]) -> bool:
    return _lone_at(m, st, at) or any(o.storey == st and o.kind == "door" and math.dist(pl.middle(m, o), at) < DOOR_M for o in m.openings.values())


def _other_door(a: BimModel, x: Opening, b: BimModel, y: Opening | None) -> str:
    """What the second reading has where the first has this door; "" when it has the same."""
    if y is None:
        return "did not find it"
    if y.kind != "door":
        return "has an open way there, with no door in it"
    other = b.walls[y.wall].external
    return " and ".join([*[f"gives it {f'tag {y.mark}' if y.mark else 'no tag'}"] * (x.mark != y.mark), *[f"has it as {door_size(y)}"] * (door_size(x) != door_size(y)),
                         *[f"has it in an {'outside' if other else 'inside'} wall"] * (a.walls[x.wall].external != other)])


def doorways_apart(a: BimModel, b: BimModel, pairs: Mapping[str, str]) -> dict[str, tuple[float, float]]:
    """By storey, the floor in the doorways as each reading has it, without what a question on a door explains (`doors_apart`): a door in one reading only, and
    the width of one whose width is asked about. What is left is the walls' thickness, or a hole read wider that nobody asks about at its door."""
    theirs = {o: s for s, o in pairs.items()}
    out: dict[str, tuple[float, float]] = {}
    for st in a.storeys:
        ours, second, here = 0.0, 0.0, [o for o in b.openings.values() if o.storey == st and _width(b, o)]
        for x in (x for x in a.openings.values() if x.storey == st and x.kind == "door"):
            y = b.openings.get(theirs.get(x.id, ""))
            if y is None or y.kind != "door":
                continue                                      # asked about at the door
            wide, other = _width(a, x), _width(b, y)
            if wide and other:
                ours += wide * a.walls[x.wall].thickness
                second += (other if _asked_width(x) == _asked_width(y) else wide) * b.walls[y.wall].thickness
            elif wide and not here and not b.walls[y.wall].external:
                ours += wide * a.walls[x.wall].thickness      # no width read, and so no line there to carry that question
            elif other and a.walls[x.wall].external:
                second += other * b.walls[y.wall].thickness   # its question is on the outside door, and does not reach this line
        out[st] = ours, second
    return out


def _width(m: BimModel, o: Opening) -> float | None:
    """The hole's width of an inside door, where it is known."""
    return o.width.number if o.kind == "door" and not m.walls[o.wall].external else None


def _asked_width(o: Opening) -> float | None:
    """The width a door's size is told by, in a question too: its leaf's where one was read."""
    return (o.leaf_size.width if o.leaf_size else o.width).number


def as_it_is(d: Doubt) -> tuple[Doubt, bool]:
    """No answers."""
    return d, False


def compare(one: Sequence[Line], two: Sequence[Line], rooms: dict[str, str], put: Callable[[Doubt], tuple[Doubt, bool]] = as_it_is,
            name: Callable[[str], str] = str, doorways: Mapping[str, tuple[float, float]] | None = None) -> tuple[list[Line], list[Row], list[Line]]:
    """The first reading's lines with all that speaks against them in the second; the rows compared; the second's lines the first lacks. `put`: the answer on
    a doubt, and whether it chose the second reading's number; `name`: a room's lasting name;
    `doorways`: what `doorways_apart` found.
    Doors, windows and staircases get no doubt here for being apart: `doors_apart`, `openings.windows_apart` and `stairs_apart` have put it on each before.
    A staircase is met by its place (`as_second`), never by its line's words."""
    ours, theirs = _sizes(keyed(one)), _sizes(keyed(two, lambda r: rooms.get(r, f"other {r}")))
    rows = [Row(x, as_second(x, two, rooms), x) if x.item == STAIRCASE else Row(x, theirs.get(k[:3]), ours[k[:3]], (doorways or {}).get(x.storey) if x.item == DOORWAY else None) for k, x in keyed(one).items()]
    on: dict[tuple, list[Doubt]] = {r.line.key: [] for r in rows}
    took: dict[tuple, float] = {}                             # the second reading's number, by an answer
    decided: list[Row] = []
    differ: list[tuple[Row, Doubt]] = []
    for r in sorted(rows, key=lambda r: r.line.what == TOTAL):        # a total last: what an answer decided in its rooms is no difference of its own
        x, where = r.line, name(r.line.room) if r.line.room else f"{r.line.item}, {r.line.what}"
        d, second = put(Doubt("differ", x.storey, text("differ"), (x.room,) if x.room else (), found=_found(r), place=_of_its_rooms(r, differ) or differ_place(x, name))) if (
            x.item not in (*DOORS, WINDOW, STAIRCASE) and (not r.agrees or r.slight)) else (None, False)
        if d and (not r.slight or d.answer not in ("", DONT_KNOW.words)) and not (x.what == TOTAL and _rest_agrees(r, decided)):       # a slight one is not asked about; an answer to it holds
            if second and (r.other is None or x.what == TOTAL):
                d = replace(d, settled=False)                 # no one number to take
            elif second:
                took[x.key] = r.second
            if d.settled:
                decided.append(r)
            differ.append((r, d))
            on[x.key].append(d)
        on[x.key] += [put(d)[0] if d.kind == "second" and not d.of else d for d in _weaker(r, rooms, where)]
    extra = [x for k, x in theirs.items() if k not in ours and x.item != STAIRCASE]
    for x in (x for x in extra if x.what != TOTAL and x.item not in ONE_BY_ONE):
        d = put(Doubt("only_second", x.storey, only_second(x), place=f"only_second|{x.storey}|{x.item}, {name(x.room) if x.room else x.what}"))[0]
        for t in total_of(one, x.storey, x.item) if x.item in ROOM else [y for y in one if (y.storey, y.item) == (x.storey, x.item)]:
            on[t.key].append(d)
    return doubted([replace(x, quantity=took.get(x.key, x.quantity)) for x in one], lambda x: on[x.key]), rows, extra


def _of_its_rooms(r: Row, differ: Sequence[tuple[Row, Doubt]]) -> str:
    """A total that is off by its rooms alone has no question of its own: it is asked about where the first of them is, one with no answer yet before the others."""
    if r.line.what != TOTAL or not _rest_agrees(r, [x for x, _ in differ]):
        return ""
    return min(((bool(d.answer), n, d.place) for n, (x, d) in enumerate(differ) if x.line.what != TOTAL and x.line.item == r.line.item and r.line.storey in (x.line.storey, HOUSE)
                and not d.settled), default=(False, 0, ""))[2]


def _rest_agrees(r: Row, decided: Sequence[Row]) -> bool:
    """A total: whether it is within reach once the lines an answer decided are left out."""
    of = [d for d in decided if d.line.what != TOTAL and d.line.item == r.line.item and not d.line.apart and d.other and r.line.storey in (d.line.storey, HOUSE)]
    off = sum(d.other.quantity - d.line.quantity for d in of)
    return bool(of) and r.other is not None and _near(r.other.quantity - off, r.ours)


def only_second(x: Line) -> str:
    return text("only_second", f"{x.storey}, {x.item.lower()}, {x.what}, {x.quantity:.2f} {x.unit}")


def _weaker(r: Row, pairs: dict[str, str], where: str) -> list[Doubt]:
    """All that the second reading doubts and this line does not say. A total gets its own: its lines' come with them. Doors and windows: only of these."""
    if r.other is None:
        return []
    said = (*r.line.doubts, *r.line.own)
    had, places, out = {bare(d): d.text for d in said if not d.settled}, {d.place for d in said if d.place}, []
    about, own = (r.line.room,) if r.line.room else (), []
    for d in r.other.own if r.line.what == TOTAL else r.other.doubts:
        doors = {pairs[i] for i in d.about if i in pairs and i in r.other.elements} if r.line.item in ONE_BY_ONE else ()
        if r.line.item == STAIRCASE and said_already(d, said):
            continue
        if not d.about_item(r.line.item) or (doors and not doors & set(r.line.elements)) or (d.place in places and (d.settled or bare(d) in had)):
            continue
        if bare(d) in had:                               # the same words of another place: the line says them once, and the place is asked about too
            if d.place:
                out.append(replace(d, kind="second", of=d.asks, storey=r.line.storey, text=had[bare(d)], about=about))
        else:
            if d.waits:
                own.append(d.text)
                continue
            out.append(replace(d, kind="second", of=d.asks, storey=r.line.storey, text=text("second", d.text), about=about, waits=None))
    if r.line.item == PERIMETER and len({sum(e.startswith("O") for e in x.elements) for x in (r.line, r.other)}) > 1:
        own.append("it has another number of doors and open ways here.")
    if not out and not own and r.other.basis is not Basis.SAID and r.other.known in WEAKEST[:3] and r.line.clear:
        own.append("it rests on something read by eye or not known.")
    return out + [Doubt("second", r.line.storey, text("second", x), about, place=f"second|{r.line.storey}|{where}|{x}") for x in own]


def _sizes(lines: dict[tuple, Line]) -> dict[tuple, Line]:
    """The lines without the split of doors into clear and in doubt: a reading is compared by how many it counts."""
    out: dict[tuple, Line] = {}
    for (*k, _), x in lines.items():
        had = out.get(tuple(k))
        out[tuple(k)] = replace(had, quantity=had.quantity + x.quantity, elements=(*had.elements, *x.elements), doubts=(*had.doubts, *x.doubts)) if had else x
    return out


def _found(r: Row) -> str:
    return "the second reading did not find it" if r.other is None else f"the second reading gave {r.second:.2f} {r.line.unit}" + (
        ", with the doors that differ as the first has them" if abs(r.second - r.other.quantity) > 0.005 else "")


def changed(before: Sequence[Line], after: Sequence[Line], rooms: dict[str, str], clear: bool = False) -> list[tuple[Line | None, Line | None]]:
    """The lines two runs do not share, before and after: a number, a basis, or whether it is in the totals; with `clear`, also whether it waits for an answer.
    `rooms`: the later run's rooms to the earlier's."""
    was, now = keyed(before), keyed(after, lambda r: rooms.get(r, f"new {r}"))
    out = []
    for k, x in now.items():
        turned = (*k[:3], not k[3])                           # doors whose doubt came or went are the same doors
        old = was.pop(k, None) or (was.pop(turned, None) if turned not in now else None)
        if old is None or (abs(old.quantity - x.quantity) > 0.005 or (old.basis, old.apart) != (x.basis, x.apart)) or (clear and old.clear != x.clear):
            out.append((old, x))
    return out + [(x, None) for x in was.values()]


__all__ = ["Row", "changed", "compare", "differ_place", "doors_apart", "doorways_apart", "only_second", "pair_rooms", "same_shape"]
