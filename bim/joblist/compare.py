"""Two readings of one house, line by line (design: architecture/design/quantities.md, "Two readings"). A line is clear only when both readings bear it out."""
from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel, Opening
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.joblist import places as pl
from bim.joblist.doubts import (
    A_DOOR,
    DOORS,
    DOORWAY,
    OUTSIDE_WALL,
    PERIMETER,
    ROOM,
    ROUND,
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

SAME = 0.02                               # of the first reading's quantity
LEAST = {"m2": 0.05, "m": 0.05}           # and at least this much: 10 mm, as far as two walls may be off and still meet, on each side of a space (questions.md)
DOOR_M = 0.3                              # two doors this near each other are one
RING = 0.01                               # two readings' lengths round a storey further apart than this: asked (W1.398, a guess)
RING_OFF_M, RING_LEAST_M, RING_STEP_M = 0.05, 0.3, 0.1        # they part where one lies this far off the other, for at least this long, looked at in such steps
RING_NEAR_M, RING_PLACES = 0.5, 3         # two stretches as near as this are one place; so many places are named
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
    near = sorted((off, s.id, o.id) for s in b.openings.values() for o in a.openings.values() if o.storey == s.storey and (off := math.dist(pl.middle(a, o), pl.middle(b, s))) < DOOR_M)
    for _, s, o in near:                                      # the nearest two first: each door stands for one other
        if s not in out and o not in out.values():
            out[s] = o
    return out


def same_shape(one: Sequence[tuple[float, float]], other: Sequence[tuple[float, float]]) -> bool:
    """Two outlines that share over half of each."""
    shared = g.shared_area([one], [other])
    return shared > SHARED * g.shared_area([one], [one]) and shared > SHARED * g.shared_area([other], [other])


def doors_apart(a: Held, b: Held) -> None:
    """Every door the two readings do not both have, with one tag and size: a doubt on that door, in the first reading's table."""
    pairs = pair_rooms(a.model, b.model)
    theirs = {o: s for s, o in pairs.items()}
    for o in [o for o in a.model.openings.values() if o.kind == "door"]:
        if why := _other_door(a.model, o, b.model, b.model.openings.get(theirs.get(o.id, ""))):
            a.note(o.storey, "door", about=(o.id, *pl.doorway(a.model, o)), said=text("door", f"our second reading {why}"))
    for o in [o for o in b.model.openings.values() if o.kind == "door"]:
        ours = a.model.openings.get(pairs.get(o.id, ""))
        if ours is None or ours.kind != "door":
            a.lost(o.storey, "outside_door_lost" if b.model.walls[o.wall].external else "inside_door_lost",
                   f"Our second reading found {f'door {o.mark}' if o.mark else 'a door with no tag'} here, {door_size(o)}, and the first did not. It is not counted.",
                   about=[pairs[r] for r in pl.doorway(b.model, o) if r in pairs], at=pl.middle(b.model, o))


def _other_door(a: BimModel, x: Opening, b: BimModel, y: Opening | None) -> str:
    """What the second reading has where the first has this door; "" when it has the same."""
    if y is None:
        return "did not find it"
    if y.kind != "door":
        return "has an open way there, with no door in it"
    other = b.walls[y.wall].external
    return " and ".join([*[f"gives it {f'tag {y.mark}' if y.mark else 'no tag'}"] * (x.mark != y.mark), *[f"has it as {door_size(y)}"] * (door_size(x) != door_size(y)),
                         *[f"has it in an {'outside' if other else 'inside'} wall"] * (a.walls[x.wall].external != other)])


@dataclass(frozen=True)
class RingsApart:
    """The two readings' ways round one storey, too far apart to be both right."""
    first: float
    second: float
    where: str
    walls: tuple[str, ...]                # the first reading's, where they part
    at: tuple[float, float]


def rings_apart(a: BimModel, b: BimModel, called: Callable[[str], str] = str) -> dict[str, RingsApart]:
    """By storey closed in both readings: their outer lengths where these are over 1% apart, and where the two ways part. A reading whose ring is shut and wrong
    looks as sure as a right one; this is what tells (W1.398). `called`: a room's name."""
    out = {}
    for st in (st for st in a.storeys if a.is_closed(st) and st in b.storeys and b.is_closed(st)):
        one, two = (qty.outer_girth(m, st).number for m in (a, b))
        if one is None or two is None or abs(one - two) <= RING * one:
            continue
        ways = [qty.outer_outline(m, st) for m in (a, b)]
        runs, others = _parting(ways[0], ways[1]), _parting(ways[1], ways[0])
        places = []                                           # (first's length there, second's, a point)
        for long, p in runs:
            near = min(others, key=lambda x: math.dist(x[1], p), default=None)
            if near and math.dist(near[1], p) <= max(long, near[0]) / 2 + RING_NEAR_M:
                others.remove(near)
                places.append((long, near[0], p))
            else:
                places.append((long, 0.0, p))
        places = sorted([*places, *((0.0, long, p) for long, p in others)], key=lambda x: -abs(x[0] - x[1])) or [(0.0, 0.0, ways[0][0])]
        ids = [i for *_, p in places for i in _wall_near(a, st, p)]

        where = [f"at the {_part_of([q for w in ways for q in w], p)} of the plan{_beside(a, st, p, called)}: {x:.2f} m and {y:.2f} m" for x, y, p in places[:RING_PLACES]]
        out[st] = RingsApart(one, two, f"The first goes {one:.2f} m round, the second {two:.2f} m. They part {'; '.join(where)}{', and at smaller places' if len(places) > RING_PLACES else ''}.", tuple(dict.fromkeys(ids)), places[0][2])
    return out


def _part_of(of: Sequence[tuple[float, float]], p: tuple[float, float]) -> str:
    """Which part of the plan a place is in, by thirds."""
    words = []
    for k, names in ((1, ("bottom", "top")), (0, ("left", "right"))):
        low, high = min(q[k] for q in of), max(q[k] for q in of)
        words += [names[0]] * (p[k] < low + (high - low) / 3) + [names[1]] * (p[k] > high - (high - low) / 3)
    return " ".join(words) or "middle"


def _beside(m: BimModel, st: str, p: tuple[float, float], called: Callable[[str], str]) -> str:
    """The nearest room with a name."""
    rooms = [r for r in m.rooms.values() if r.storey == st and r.loops and r.names]
    r = min(rooms, key=lambda r: min(g.distance_to_segment(p, (e.start, e.end)) for loop in r.loops for e in loop), default=None)
    return f", by {called(r.id)}" if r else ""


def _parting(way: Sequence[tuple[float, float]], other: Sequence[tuple[float, float]]) -> list[tuple[float, tuple[float, float]]]:
    """The stretches of one way round that lie off the other: the length of each, and its middle point."""
    steps = []
    for p, q in zip(way, [*way[1:], way[0]], strict=True):
        n = max(1, math.ceil(math.dist(p, q) / RING_STEP_M))
        for k in range(n):
            a, b = (tuple(u + (v - u) * (k + d) / n for u, v in zip(p, q, strict=True)) for d in (0, 1))
            m = g.midpoint(a, b)
            steps.append((math.dist(a, b), m, min(g.distance_to_segment(m, s) for s in zip(other, [*other[1:], other[0]], strict=True)) > RING_OFF_M))
    if all(off for *_, off in steps):
        return [(sum(d for d, *_ in steps), steps[0][1])]
    first = next(n for n, (*_, off) in enumerate(steps) if not off)
    out, run = [], []
    for step in (*steps[first:], *steps[:first], (0.0, steps[first][1], False)):
        if step[2]:
            run.append(step)
        elif run:
            long, so_far = sum(d for d, *_ in run), 0.0
            for d, m, _ in run:
                so_far += d
                if so_far >= long / 2:
                    break
            out.append((long, m))
            run = []
    return [x for x in out if x[0] > RING_LEAST_M]


def _wall_near(m: BimModel, st: str, p: tuple[float, float]) -> tuple[str, ...]:
    walls = [w for w in m.walls.values() if w.storey == st and w.external]
    return (min(walls, key=lambda w: g.distance_to_segment(p, (w.start, w.end))).id,) if walls else ()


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
            name: Callable[[str], str] = str, doorways: Mapping[str, tuple[float, float]] | None = None, rings: Mapping[str, RingsApart] | None = None) -> tuple[list[Line], list[Row], list[Line]]:
    """The first reading's lines with all that speaks against them in the second; the rows compared; the second's lines the first lacks. `put`: the answer on
    a doubt, and whether it chose the second reading's number; `name`: a room's lasting name;
    `doorways`: what `doorways_apart` found; `rings`: what `rings_apart` found: one question for both lengths of the outside walls.
    Doors get no doubt here for being apart: `doors_apart` has put it on each door before."""
    ours, theirs = _sizes(keyed(one)), _sizes(keyed(two, lambda r: rooms.get(r, f"other {r}")))
    rows = [Row(x, theirs.get(k[:3]), ours[k[:3]], (doorways or {}).get(x.storey) if x.item == DOORWAY else None) for k, x in keyed(one).items()]
    on: dict[tuple, list[Doubt]] = {r.line.key: [] for r in rows}
    took: dict[tuple, float] = {}                             # the second reading's number, by an answer
    decided: list[Row] = []
    differ: list[tuple[Row, Doubt]] = []
    for r in sorted(rows, key=lambda r: r.line.what == TOTAL):        # a total last: what an answer decided in its rooms is no difference of its own
        ring = (rings or {}).get(r.line.storey) if r.line.item in (OUTSIDE_WALL, ROUND) and r.other else None
        x, where = r.line, name(r.line.room) if r.line.room else f"{r.line.item}, {r.line.what}"
        d, second = put(Doubt("rings_apart", x.storey, text("rings_apart", ring.where), ring.walls, found=_found(r), place=f"rings_apart|{x.storey}", at=ring.at)) if ring else put(Doubt("differ", x.storey, text("differ"), (x.room,) if x.room else (), found=_found(r), place=_of_its_rooms(r, differ) or differ_place(x, name))) if (
            x.item not in DOORS and (not r.agrees or r.slight)) else (None, False)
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
    extra = [x for k, x in theirs.items() if k not in ours]
    for x in (x for x in extra if x.what != TOTAL and x.item not in A_DOOR):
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
    """All that the second reading doubts and this line does not say. A total gets its own: its lines' come with them. Doors: only of these doors."""
    if r.other is None:
        return []
    said = (*r.line.doubts, *r.line.own)
    had, places, out = {bare(d.text): d.text for d in said if not d.settled}, {d.place for d in said if d.place}, []
    about, own = (r.line.room,) if r.line.room else (), []
    for d in r.other.own if r.line.what == TOTAL else r.other.doubts:
        doors = {pairs[i] for i in d.about if i in pairs and i in r.other.elements} if r.line.item in A_DOOR else ()
        if not d.about_item(r.line.item) or (doors and not doors & set(r.line.elements)) or (d.place in places and (d.settled or bare(d.text) in had)):
            continue
        if bare(d.text) in had:                               # the same words of another place: the line says them once, and the place is asked about too
            if d.place:
                out.append(replace(d, kind="second", of=d.asks, storey=r.line.storey, text=had[bare(d.text)], about=about))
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


__all__ = ["Row", "changed", "compare", "differ_place", "doors_apart", "doorways_apart", "only_second", "pair_rooms", "rings_apart", "same_shape"]
