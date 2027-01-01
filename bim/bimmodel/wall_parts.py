"""Which parts of a held wall stand already, are new, or are not clear, by the plan of the floor as it is now (W1.529, ticket 372;
design: architecture/design/bim-model-inside.md, "Which part of a wall stands").
The element, its check, its add, and the metres read from it. A record beside the wall: `Wall.status` is another thing,
which decides how thick a wall may be, and is never written here."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from bim.bimmodel import rules
from bim.bimmodel.elements import Accepted, Pt, Refused, Result, Source, Wall

if TYPE_CHECKING:
    from bim.bimmodel.bimmodel import BimModel

STANDS, NEW, UNCLEAR = STATES = ("stands", "new", "not clear")
MEET_M = 0.001                            # parts meet, and end where the wall ends, to the millimetre; a part is longer than that
ROUND_OFF_M = 1e-6

Side = tuple[str, Pt, Pt]                 # a wall's id, and the line that is measured along it


@dataclass(frozen=True)
class WallPart:
    """`start`, `end`: metres along the wall's axis, from its start."""
    start: float
    end: float
    state: str


@dataclass(frozen=True)
class WallPartsIn:
    """All of one wall, from its start to its end. `source`: the old sheet, and how it was laid over the new one."""
    wall: str
    parts: tuple[WallPart, ...]
    source: Source


def wall_parts_fit(x: WallPartsIn, w: Wall, held: Mapping[str, WallPartsIn]) -> Refused | None:
    """Once a wall, in known words, and the parts make up the wall: no gap, none twice, none past its ends."""
    def broken(message: str, numbers: dict[str, float], hint: str) -> Refused:
        return Refused("wall-parts", message, numbers, (w.id,), hint)
    if x.wall in held:
        return broken("The parts of this wall are held already.", {}, "A floor that is read again is another BIM model.")
    if odd := sorted({p.state for p in x.parts} - set(STATES)):
        return broken(f"A part is {odd[0]!r}; it is one of {', '.join(STATES)}.", {}, "What is not known is not clear.")
    if not x.parts or not all(math.isfinite(v) for p in x.parts for v in (p.start, p.end)):
        return broken("The wall has no parts, or one with no place.", {}, "Give the whole wall, from its start to its end.")
    at = 0.0
    for p in x.parts:
        if abs(p.start - at) > MEET_M:
            return broken(f"A part starts at {p.start:.3f} m, and the one before it ends at {at:.3f} m.",
                          {"start": p.start, "before": at}, "Each part starts where the one before it ends.")
        if p.end - p.start <= MEET_M:
            return broken(f"A part from {p.start:.3f} to {p.end:.3f} m has no length.", {"start": p.start, "end": p.end}, "Leave it out.")
        at = p.end
    if abs(at - w.length) > MEET_M:
        return broken(f"The parts end at {at:.3f} m, and the wall at {w.length:.3f} m.",
                      {"parts": at, "wall": w.length}, "The parts are laid on the wall as it is held, after its ends were moved.")
    return None


class WallPartAdds:
    _walls: dict[str, Wall]

    def _start_wall_parts(self) -> None:
        self._wall_parts: dict[str, WallPartsIn] = {}

    @property
    def wall_parts(self) -> dict[str, WallPartsIn]:
        """By wall. None of a floor: no old plan was laid over it, or it did not fit."""
        return dict(self._wall_parts)

    def add_wall_parts(self, x: WallPartsIn) -> Result:
        """After the storey's walls, closed or not: no wall, no length and no room changes by it."""
        refused = rules.source_missing(x.source)
        if refused:
            return refused
        if x.wall not in self._walls:
            return Refused("wall-unknown", f"No wall {x.wall} is held.", {}, (), "Add the wall first.")
        w = self._walls[x.wall]
        refused = wall_parts_fit(x, w, self._wall_parts)
        if refused:
            return refused
        ends = [0.0, *(p.end for p in x.parts[:-1]), w.length]          # each part starts at the very end of the one before, and the last ends with the wall
        self._wall_parts[x.wall] = WallPartsIn(x.wall, tuple(WallPart(a, b, p.state) for p, (a, b) in zip(x.parts, pairwise(ends), strict=True)), x.source)
        return Accepted(x.wall)


# ---- the metres of each -------------------------------------------------------------------------------------------------------------------------------

def by_state(model: BimModel, sides: Iterable[Side]) -> dict[str, float] | None:
    """How much of these lengths stands, is new, is not clear; together they are the lengths, to the last bit that counts.
    None: no part is held of any of these walls.
    A line that runs on past its wall's end, as the outside face does at a corner, goes with the part at that end;
    a wall with no parts among others is not clear."""
    sides, parts = list(sides), model.wall_parts
    if not any(i in parts for i, *_ in sides):
        return None
    out = dict.fromkeys(STATES, 0.0)
    for i, p, q in sides:
        for state, m in _split(model.walls[i], parts[i].parts if i in parts else (), p, q):
            out[state] += m
    return out


def _split(w: Wall, parts: Sequence[WallPart], p: Pt, q: Pt) -> list[tuple[str, float]]:
    """The line from p to q, which runs along the wall, by the wall's parts. Its last piece is the rest, so that the sum is the line."""
    total = math.dist(p, q)
    if not parts:
        return [(UNCLEAR, total)]
    u = ((w.end[0] - w.start[0]) / w.length, (w.end[1] - w.start[1]) / w.length)
    a, b = sorted((v[0] - w.start[0]) * u[0] + (v[1] - w.start[1]) * u[1] for v in (p, q))
    if b - a < ROUND_OFF_M:                                             # square to the wall, as a step at its end is: all of it is at one place
        here = next((x.state for x in parts if x.end > a), parts[-1].state)
        return [(here, total)]
    cuts = [a, *(min(max(x.end, a), b) for x in parts[:-1]), b]
    each = [y - x for x, y in pairwise(cuts)]
    at = next((n for n in range(len(each) - 1, -1, -1) if each[n] > 0), len(each) - 1)
    each[at] = total - sum(x for n, x in enumerate(each) if n != at)
    return [(x.state, m) for x, m in zip(parts, each, strict=True)]


__all__ = ["NEW", "STANDS", "STATES", "UNCLEAR", "Side", "WallPart", "WallPartAdds", "WallPartsIn", "by_state"]
