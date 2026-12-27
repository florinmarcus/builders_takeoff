"""Two readings of one house, line by line (design: architecture/design/quantities.md, "Two readings"). A line they do not agree on is a question."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, BimModel
from bim.bimmodel import geometry as g
from bim.joblist.lines import Line, is_listed, totals_again

DIFFER = "Our two readings of the sheet are more than 2% apart here. Which is right? Both numbers are on the line."
SAME = 0.02                               # of the first reading's quantity
SHARED = 0.5                              # two outlines are one room when they share over this much of each


@dataclass(frozen=True)
class Row:
    line: Line
    other: Line | None

    @property
    def apart(self) -> float | None:
        """How far the second reading is off, as a share of the first; None: it has no such line."""
        return None if self.other is None else abs(self.other.quantity - self.line.quantity) / self.line.quantity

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
    other = {(x.storey, x.item, rooms.get(x.room, f"other {x.room}") if x.room else x.what): x for x in two}
    rows = [Row(x, other.pop(x.key, None)) for x in one]
    out = []
    for r in rows:
        if r.agrees:
            out.append(r.line)
            continue
        found = "the second reading did not find it" if r.other is None else f"the second reading gave {r.other.quantity:.2f} {r.line.unit}"
        out.append(replace(r.line, basis=Basis.ASSUMED, how=f"{r.line.how}; {found}", questions=(*r.line.questions, DIFFER)))
    return totals_again(out), rows, list(other.values())


__all__ = ["DIFFER", "Row", "compare", "pair_rooms"]
