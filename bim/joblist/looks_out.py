"""The inside walls of a storey that look out of the house, in words: for the question on outside walls that do not all meet (W1.511; design:
architecture/design/bim-model-inside.md, "An inside wall that looks out"). No number moves and no wall is turned."""
from __future__ import annotations

from dataclasses import dataclass

from bim.bimmodel import BimModel
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt, Wall
from bim.bimmodel.seen_through import CRUMB_M, looks_out

NAMED_M = 0.5                             # a shorter part is not named (a fit on known floors: rules-register.md)
OPENS = " On this storey we hold these as inside walls"      # the beginning of its words: what stands before is the question every open floor has


@dataclass(frozen=True)
class Named:
    words: str = ""                       # "" : none
    walls: tuple[str, ...] = ()
    at: tuple[Pt, ...] = ()               # the middle of each part


def named(m: BimModel, st: str) -> Named:
    """The longest part first, each with its length and the rooms beside it."""
    found = looks_out([w for w in m.walls.values() if w.storey == st], [r for r in m.rooms.values() if r.storey == st])
    of = sorted(((i, x) for i, parts in found.items() for x in parts if g.length(x) >= NAMED_M), key=lambda y: (-round(g.length(y[1]), 2), y[1]))
    if not of:
        return Named()
    said = "; ".join(f"{g.length(x):.2f} m beside {_beside(m, m.walls[i], x)}" for i, x in of)
    return Named(f"{OPENS}, and past them nothing of the house is read: {said}. Are they outside walls?",
                 tuple(dict.fromkeys(i for i, _ in of)), tuple(g.midpoint(*x) for _, x in of))


def _beside(m: BimModel, w: Wall, part: Line) -> str:
    """The rooms that stand along this part of the wall, by the names read."""
    def along(p: Pt) -> float:
        return g.dot(g.sub(p, w.start), g.sub(w.end, w.start)) / g.length((w.start, w.end))
    low, high = sorted(map(along, part))

    def shared(p: Pt, q: Pt) -> float:
        return min(high, max(along(p), along(q))) - max(low, min(along(p), along(q)))
    rooms = [r for r in m.rooms.values() if r.storey == w.storey
             and any(e.id == w.id and shared(e.start, e.end) > CRUMB_M for loop in r.loops for e in loop)]
    return " and ".join(dict.fromkeys(" + ".join(r.names) or "a space with no name read" for r in rooms)) or "a space with no name read"


__all__ = ["NAMED_M", "OPENS", "Named", "named"]
