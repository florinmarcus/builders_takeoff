"""An open piece of floor beside or between the flights of a stair, or a void: it takes its outline off the floor of the room it is drawn in, assumed and asked
(design: architecture/design/stair-holes.md, "Where the metres go"). Metres; what the holes step saved, no AI."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt

DRAWN = "the open space as drawn on this plan"
HERE = 0.9                                # a hole read by eye that covers this much of a piece has it off already
SAME = 0.5                                # two readings' pieces that share this much of the smaller are one piece
LIFT = " If a lift stands here, there is no floor either way: say lift."


@dataclass(frozen=True)
class Piece:
    """One place as the holes step found it. `off`: it comes off; else `against` says why it is only asked about. `beside`: it stands beside a stair."""
    id: str
    outline: tuple[Pt, ...]
    off: bool
    against: str = ""
    beside: bool = False

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.outline))

    def said(self, off: bool, why: str = "", answered: bool = False) -> str:
        """The words of its question."""
        where = f"{self.area:.2f} m2 {'beside the steps' if self.beside else 'here'}"
        if answered:
            return f"{where}: open to the room below, or floor?"
        if off:
            return f"Taken off this floor: {where}, which looks open to the room below. Is it?{LIFT}"
        return f"Not taken off, so this area may be too big: {where} may be open to the room below, but {why or self.against}. Is it open?{LIFT}"


def pieces(saved: Iterable[Mapping]) -> tuple[Piece, ...]:
    """The places of one plan, from `holes.json` as `proto/w1232/holes.py` writes it."""
    return tuple(Piece(x["id"], tuple(tuple(p) for p in x["outline"]), x["off"], x["against"], x["beside"]) for x in saved)


def pair(a: Mapping[tuple[str, str], tuple[Pt, ...]], b: Mapping[tuple[str, str], tuple[Pt, ...]]) -> dict[tuple[str, str], str]:
    """Each piece of the second reading, as (storey, id), to the name of the first reading's in the same place; one that has none there has a name of its own."""
    out: dict[tuple[str, str], str] = {}
    for (st, i), ring in b.items():
        near = {j: g.shared_area([list(ring)], [list(x)]) / min(g.shoelace_area(list(ring)), g.shoelace_area(list(x))) for (at, j), x in a.items() if at == st and j not in {v for k, v in out.items() if k[0] == st}}
        best = max(near, key=lambda j: near[j], default="")
        out[st, i] = best if best and near[best] >= SAME else f"2:{i}"
    return out


__all__ = ["DRAWN", "HERE", "Piece", "pair", "pieces"]
