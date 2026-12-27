"""Two readings of one house, line by line (design: architecture/design/quantities.md, "Two readings"). A line they do not agree on is a question."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel
from bim.bimmodel import geometry as g
from bim.joblist.lines import TOTAL, Line, is_listed, keyed, with_totals

DIFFER = "Our two readings of the sheet are more than 2% apart here. Which is right? Both numbers are on the line."
SAME = 0.02                               # of the first reading's quantity
SHARED = 0.5                              # two outlines are one room when they share over this much of each


@dataclass(frozen=True)
class Row:
    line: Line
    other: Line | None                    # doors of one size: all of them, clear or in doubt, in one line
    ours: float                           # what of the first reading stands against it: the line, or all its doors of that size

    @property
    def apart(self) -> float | None:
        """How far the second reading is off, as a share of the first; None: it has no such line."""
        return None if self.other is None else abs(self.other.quantity - self.ours) / self.ours

    @property
    def agrees(self) -> bool:
        return self.apart is not None and self.apart <= SAME + 1e-9


def pair_rooms(a: BimModel, b: BimModel) -> dict[str, str]:
    """The second reading's rooms: the first reading's room that stands in the same place."""
    out = {}
    for s in (r for r in b.rooms.values() if is_listed(r)):
        for r in (r for r in a.rooms.values() if r.storey == s.storey and is_listed(r)):
            shared = g.shared_area(r.points, s.points)
            if shared > SHARED * r.outline_area and shared > SHARED * s.outline_area:
                out[s.id] = r.id
    return out


def compare(one: Sequence[Line], two: Sequence[Line], rooms: dict[str, str]) -> tuple[list[Line], list[Row], list[Line]]:
    """The first reading's lines, each one the second does not bear out turned into a question; the rows compared; the second's lines the first lacks."""
    ours, theirs = _sizes(keyed(one)), _sizes(keyed(two, lambda r: rooms.get(r, f"other {r}")))
    rows = [Row(x, theirs.get(k[:3]), ours[k[:3]].quantity) for k, x in keyed(one).items()]
    apart = {r.line.key: r for r in rows if r.line.what == TOTAL and not r.agrees}
    out = []
    for r in rows:
        out.append(r.line if r.agrees else _doubted(r.line, r))
    return [_doubted(x, apart[x.key]) if x.key in apart else x for x in with_totals(out)], rows, [x for k, x in theirs.items() if k not in ours]


def _sizes(lines: dict[tuple, Line]) -> dict[tuple, Line]:
    """The lines without the split of doors into clear and in doubt: a reading is compared by how many it counts."""
    out: dict[tuple, Line] = {}
    for (*k, _), x in lines.items():
        had = out.get(tuple(k))
        out[tuple(k)] = replace(had, quantity=had.quantity + x.quantity, elements=(*had.elements, *x.elements)) if had else x
    return out


def _doubted(x: Line, r: Row) -> Line:
    found = "the second reading did not find it" if r.other is None else f"the second reading gave {r.other.quantity:.2f} {x.unit}" + (
        f" of this size, where this one has {r.ours:.0f}" if r.ours != r.line.quantity else "")
    return replace(x, basis=Basis.ASSUMED, how=f"{x.how}; {found}", questions=tuple(dict.fromkeys((*x.questions, DIFFER))))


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


__all__ = ["DIFFER", "Row", "changed", "compare", "pair_rooms"]
