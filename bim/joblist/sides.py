"""The outside sides of a floor, and those that a person said join a neighbour's house (W1.531; design: architecture/design/run.md, "A wall shared with a
neighbour"). The outline does not change: a length of the outside walls is told in two lines that add up to it."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.elements import Pt
from bim.bimmodel.rules import EPS, JOIN_M
from bim.joblist import lines as li

SAME_THICK_M = 0.010                      # a side is cut where its thickness changes by more than this (a guess: rules-register.md)
IN_LINE_DEG = 2.0                         # and where it turns by more than this (a guess too)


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


@dataclass(frozen=True)
class SharedSaid:
    """What a person said of one floor: each side that joins a neighbour's, by its place, with its number then, and how many metres of it do; None: all of
    it. No side: none does. `when`: date and time. Nothing of who answered is kept."""
    when: str
    sides: tuple[tuple[str, int, float | None], ...] = ()


def sides_of(m: BimModel, st: str) -> tuple[Side, ...]:
    """In the order of the way round; those that are no part of it last."""
    walls = [w for w in m.walls.values() if w.storey == st and w.external]
    closed = m.is_closed(st)
    parts = qty.ring_parts(m, st) if closed else {w.id: (w.length, None) for w in walls}
    order = {i: n for n, i in reversed(list(enumerate(i for _, i in m.loop(st))))} if closed else {}
    out = [_side(run, parts, closed) for run in _runs(walls)]
    return tuple(sorted(out, key=lambda s: (min(order.get(i, len(order)) for i in s.walls), s.place)))


def _side(run: Sequence[Wall], parts: dict[str, tuple[float, float | None]], closed: bool) -> Side:
    a, b = max(((p, q) for w in run for x in run for p in (w.start, w.end) for q in (x.start, x.end)), key=lambda e: math.dist(*e))
    at, read = g.midpoint(a, b), sum(w.length for w in run)
    of = [parts.get(w.id, (0.0, 0.0)) for w in run]
    middle, outer = sum(x for x, _ in of), sum(y or 0.0 for _, y in of) if closed else None
    long = middle if outer is None else min(middle, outer)
    return Side(f"{read:.2f} m at {at[0] + 0.0:.2f};{at[1] + 0.0:.2f}", at, long, tuple(w.id for w in run), middle, outer)


def _runs(walls: Sequence[Wall]) -> list[list[Wall]]:
    """Walls that go on from one another, in one line and as thick."""
    out: list[list[Wall]] = []
    for w in walls:
        with_it = [run for run in out if any(_goes_on(w, x) for x in run)]
        out = [run for run in out if run not in with_it] + [[w, *(x for run in with_it for x in run)]]
    return out


def _goes_on(a: Wall, b: Wall) -> bool:
    d, e = (g.sub(w.end, w.start) for w in (a, b))
    turn = math.degrees(math.asin(min(1.0, abs(g.cross(d, e)) / (math.hypot(*d) * math.hypot(*e)))))
    return abs(a.thickness - b.thickness) <= SAME_THICK_M + EPS and turn <= IN_LINE_DEG and any(
        math.dist(p, q) <= JOIN_M + EPS for p in (a.start, a.end) for q in (b.start, b.end))


def parted(x: li.Line, m: BimModel, said: SharedSaid) -> list[li.Line]:
    """A length of the outside walls, and beside it the wall shared with a neighbour: together the length as it was. A side that is not held now moves
    nothing, and the line says so."""
    how, by = x.how.replace(li.SHARED[False], ""), f"by your answer at the second stop, {said.when}"
    if not said.sides:
        return [replace(x, how=f"{how}; no side joins a neighbour's house, {by}")]
    now = {s.place: s for s in sides_of(m, x.storey)}
    metres, walls, words, lost = 0.0, [], [], []
    for place, number, part in said.sides:
        s = now.get(place)
        mine = None if s is None else s.middle if x.item == li.OUTSIDE_WALL else s.outer
        if not mine:
            why = "no such side is held now" if s is None else "it is no part of this length"
            lost.append(f"what you said of side {number} ({place}) is not used: {why}")
            continue
        take = mine if part is None else min(part, mine)
        metres += take
        walls += s.walls
        gave = "" if part is None else " of it, as you gave it"
        if part is not None and part > mine + JOIN_M:
            gave = f" (you gave {part:.2f} m of it, and no more than {mine:.2f} m is in this length)"
        words.append(f"side {number}, {take:.2f} m{gave}")
    told = "".join(f"; {y}" for y in lost)
    if not walls:
        return [replace(x, how=x.how + told)]
    whole = {i for place, _, part in said.sides if part is None and place in now for i in now[place].walls}
    source = tuple(dict.fromkeys(m.walls[i].source for i in walls))
    known = Basis.SAID if x.known is Basis.CALCULATED else x.known
    off = f"; less {metres:.2f} m shared with a neighbour, {by}: on a line of its own"
    return [replace(x, quantity=x.quantity - metres, elements=tuple(i for i in x.elements if i not in whole), how=how + off + told),
            replace(x, item=li.PARTED[x.item], quantity=metres, elements=tuple(walls), sources=source, known=known,
                    how=f"{' and '.join(words)}: it joins a neighbour's house, {by}; off the length of the outside walls; that length is {how}")]


__all__ = ["SharedSaid", "Side", "parted", "sides_of"]
