"""The outside sides of a floor, and those that a person said join a neighbour's house (W1.531; design:
architecture/design/run-questions.md, "A wall shared with a neighbour"). The outline does not change: a length of the outside walls is
told in lines that add up to it."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel, Wall
from bim.bimmodel import quantities as qty
from bim.bimmodel.elements import Pt
from bim.bimmodel.rules import JOIN_M
from bim.joblist import lines as li
from bim.joblist.runs import named, straight
from bim.joblist.scope import NOT_HOME, PartSaid


@dataclass(frozen=True)
class Side:
    """One straight run of outside walls. `place`: what an answer calls it, by all its walls as read, so that it is the same whether the outside walls
    close or not. `middle`, `outer`: its part of the floor's two lengths; `outer` is none on a floor whose outside walls stay open, and both are 0 where
    it is no part of the way round. `long`: the shorter of the two, as a part of the side can be no longer in either."""
    place: str
    at: Pt
    long: float
    walls: tuple[str, ...]
    middle: float
    outer: float | None


BEHIND = "on the sheet 'Not in this draft'. The house's own wall may stand behind it, and was not looked for"
Given = tuple[tuple[str, int, float | None], ...]          # sides, each by its place, with its number then, and how many metres of it; None: all of it


@dataclass(frozen=True)
class SharedSaid:
    """What a person said of one floor: each side that joins a neighbour's; no side: none does; None: nothing was said of that. `not_home`: those that are not
    of this home, as a porch or a garden wall, and `rooms`: which rooms are not (W1.571). `when`: date and time. Nothing of who answered is kept."""
    when: str
    sides: Given | None = ()
    not_home: Given = ()
    rooms: PartSaid | None = None


def sides_of(m: BimModel, st: str) -> tuple[Side, ...]:
    """In the order of the way round; those that are no part of it last."""
    walls = [w for w in m.walls.values() if w.storey == st and w.external]
    closed = m.is_closed(st)
    parts = qty.ring_parts(m, st) if closed else {w.id: (w.length, None) for w in walls}
    order = {i: n for n, i in reversed(list(enumerate(i for _, i in m.loop(st))))} if closed else {}
    out = [_side(run, parts, closed) for run in straight(walls)]
    return tuple(sorted(out, key=lambda s: (min(order.get(i, len(order)) for i in s.walls), s.place)))


def _side(run: Sequence[Wall], parts: dict[str, tuple[float, float | None]], closed: bool) -> Side:
    of = [parts.get(w.id, (0.0, 0.0)) for w in run]
    middle, outer = sum(x for x, _ in of), sum(y or 0.0 for _, y in of) if closed else None
    long = middle if outer is None else min(middle, outer)
    return Side(*named(run), long, tuple(w.id for w in run), middle, outer)


@dataclass(frozen=True)
class _Taken:
    """What comes off a length for some of its sides."""
    metres: float
    walls: tuple[str, ...]
    whole: frozenset[str]                 # of the walls, those of a side that was given whole
    words: str
    lost: str                             # of each that is not used, why


def _taken(x: li.Line, now: Mapping[str, Side], given: Given) -> _Taken:
    metres, walls, whole, words, lost = 0.0, [], [], [], []
    for place, number, part in given:
        s = now.get(place)
        mine = None if s is None else s.middle if x.item == li.OUTSIDE_WALL else s.outer
        if not mine:
            why = "no such side is held now" if s is None else "it is no part of this length"
            lost.append(f"; what you said of side {number} ({place}) is not used: {why}")
            continue
        take = mine if part is None else min(part, mine)
        metres += take
        walls += s.walls
        whole += s.walls if part is None else ()
        gave = "" if part is None else " of it, as you gave it"
        if part is not None and part > mine + JOIN_M:
            gave = f" (you gave {part:.2f} m of it, and no more than {mine:.2f} m is in this length)"
        words.append(f"side {number}, {take:.2f} m{gave}")
    return _Taken(metres, tuple(walls), frozenset(whole), " and ".join(words), "".join(lost))


def parted(x: li.Line, m: BimModel, said: SharedSaid) -> list[li.Line]:
    """A length of the outside walls; beside it the wall shared with a neighbour; and aside what is not of this home: together the length as it was. A side that
    is not held now moves nothing, and the line says so."""
    how, by = x.how if said.sides is None else x.how.replace(li.SHARED[False], ""), f"by your answer at the second stop, {said.when}"
    if said.sides == () and not said.not_home:
        return [replace(x, how=f"{how}; no side joins a neighbour's house, {by}")]
    now = {s.place: s for s in sides_of(m, x.storey)}
    joined, off = (_taken(x, now, given) for given in (said.sides or (), said.not_home))
    told = joined.lost + off.lost
    if not joined.walls and not off.walls:
        return [replace(x, how=x.how + told)]

    def its(y: _Taken, why: str, **more: object) -> list[li.Line]:
        known = Basis.SAID if x.known is Basis.CALCULATED else x.known
        source = tuple(dict.fromkeys(m.walls[i].source for i in y.walls))
        said_ = f"{y.words}: it {why}, {by}; off the length of the outside walls; that length is {how}"
        return [replace(x, quantity=y.metres, elements=y.walls, sources=source, known=known, how=said_, **more)] if y.walls else []
    less = f"; less {joined.metres:.2f} m shared with a neighbour, {by}: on a line of its own" if joined.walls else ""
    less += f"; less {off.metres:.2f} m that is not of this home, {by}: {BEHIND}" if off.walls else ""
    rest = tuple(i for i in x.elements if i not in joined.whole | off.whole)
    return [replace(x, quantity=x.quantity - joined.metres - off.metres, elements=rest, how=how + less + told),
            *its(joined, "joins a neighbour's house", item=li.PARTED[x.item]), *its(off, "is not of this home", aside=NOT_HOME)]


__all__ = ["SharedSaid", "Side", "parted", "sides_of"]
