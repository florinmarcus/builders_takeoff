"""Two readings of one house, line by line (design: architecture/design/quantities.md, "Two readings"). A line is clear only when both readings bear it out."""
from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import BimModel
from bim.bimmodel import geometry as g
from bim.joblist import places as pl
from bim.joblist.doubts import DOORS, PERIMETER, ROOM, Doubt, text
from bim.joblist.held import is_listed
from bim.joblist.lines import TOTAL, WEAKEST, Line, doubted, keyed, total_of

SAME = 0.02                               # of the first reading's quantity
DOOR_M = 0.3                              # two doors this near each other are one
SHARED = 0.5                              # two outlines are one room when they share over this much of each


@dataclass(frozen=True)
class Row:
    line: Line
    other: Line | None                    # doors of one size: all of them, clear or in doubt, in one line
    ours: Line                            # what of the first reading stands against it: the line, or all its doors of that size

    @property
    def agrees(self) -> bool:
        return self.other is not None and abs(self.other.quantity - self.ours.quantity) <= SAME * abs(self.ours.quantity) + 1e-9


def pair_rooms(a: BimModel, b: BimModel) -> dict[str, str]:
    """The second reading's rooms and doors: the first reading's in the same place."""
    out = {}
    for s in (r for r in b.rooms.values() if is_listed(r)):
        for r in (r for r in a.rooms.values() if r.storey == s.storey and is_listed(r)):
            shared = g.shared_area(r.points, s.points)
            if shared > SHARED * r.outline_area and shared > SHARED * s.outline_area:
                out[s.id] = r.id
    for s in b.openings.values():
        near = {o.id: math.dist(pl.middle(a, o), pl.middle(b, s)) for o in a.openings.values() if o.storey == s.storey}
        if near and min(near.values()) < DOOR_M:
            out[s.id] = min(near, key=lambda i: near[i])
    return out


def compare(one: Sequence[Line], two: Sequence[Line], rooms: dict[str, str]) -> tuple[list[Line], list[Row], list[Line]]:
    """The first reading's lines with all that speaks against them in the second; the rows compared; the second's lines the first lacks."""
    ours, theirs = _sizes(keyed(one)), _sizes(keyed(two, lambda r: rooms.get(r, f"other {r}")))
    rows = [Row(x, theirs.get(k[:3]), ours[k[:3]]) for k, x in keyed(one).items()]
    on = {r.line.key: [*([] if r.agrees else [Doubt("differ", r.line.storey, text("differ"), found=_found(r))]), *_weaker(r, rooms)] for r in rows}
    extra = [x for k, x in theirs.items() if k not in ours]
    for x in (x for x in extra if x.what != TOTAL and not (x.item in DOORS and set(x.elements) <= set(rooms))):      # a door both hold, of another size, is no new one
        for t in total_of(one, x.storey, x.item) if x.item in ROOM else [y for y in one if (y.storey, y.item) == (x.storey, x.item)]:
            on[t.key].append(Doubt("only_second", x.storey, only_second(x)))
    return doubted(one, lambda x: on[x.key]), rows, extra


def only_second(x: Line) -> str:
    return text("only_second", f"{x.storey}, {x.item.lower()}, {x.what}, {x.quantity:.2f} {x.unit}")


def _weaker(r: Row, pairs: dict[str, str]) -> list[Doubt]:
    """All that the second reading doubts and this line does not say. A total gets its own: its lines' come with them. Doors: only of these doors."""
    if r.other is None:
        return []

    def bare(words: str) -> str:
        return re.sub(r"\d+\.\d+", "", words)                # a size read a little otherwise is no other doubt
    had, out = {bare(d.text) for d in (*r.line.doubts, *r.line.own)}, []
    for d in r.other.own if r.line.what == TOTAL else r.other.doubts:
        doors = {pairs[i] for i in d.about if i in pairs and i in r.other.elements} if r.line.item in DOORS else ()
        if d.moves(r.line.item) and bare(d.text) not in had and (not doors or doors & set(r.line.elements)):
            out.append(d.text)
    if r.line.item == PERIMETER and len({sum(e.startswith("O") for e in x.elements) for x in (r.line, r.other)}) > 1:
        out.append("it has another number of doors and open ways here.")
    if not out and r.other.known in WEAKEST[:3] and r.line.clear:
        out.append("it rests on something read by eye or not known.")
    return [Doubt("second", r.line.storey, text("second", x), (r.line.room,) if r.line.room else ()) for x in out]


def _sizes(lines: dict[tuple, Line]) -> dict[tuple, Line]:
    """The lines without the split of doors into clear and in doubt: a reading is compared by how many it counts."""
    out: dict[tuple, Line] = {}
    for (*k, _), x in lines.items():
        had = out.get(tuple(k))
        out[tuple(k)] = replace(had, quantity=had.quantity + x.quantity, elements=(*had.elements, *x.elements), doubts=(*had.doubts, *x.doubts)) if had else x
    return out


def _found(r: Row) -> str:
    return "the second reading did not find it" if r.other is None else f"the second reading gave {r.other.quantity:.2f} {r.line.unit}" + (
        f" of this size, where this one has {r.ours.quantity:.0f}" if r.ours.quantity != r.line.quantity else "")


def changed(before: Sequence[Line], after: Sequence[Line], rooms: dict[str, str]) -> list[tuple[Line | None, Line | None]]:
    """The lines two runs do not share, before and after: a number, a basis, or whether it is in the totals. `rooms`: the later run's rooms to the earlier's."""
    was, now = keyed(before), keyed(after, lambda r: rooms.get(r, f"new {r}"))
    out = []
    for k, x in now.items():
        turned = (*k[:3], not k[3])                           # doors whose doubt came or went are the same doors
        old = was.pop(k, None) or (was.pop(turned, None) if turned not in now else None)
        if old is None or (abs(old.quantity - x.quantity) > 0.005 or (old.basis, old.apart) != (x.basis, x.apart)):
            out.append((old, x))
    return out + [(x, None) for x in was.values()]


__all__ = ["Row", "changed", "compare", "only_second", "pair_rooms"]
