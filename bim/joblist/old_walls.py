"""Which part of each wall of a floor stands by its old plan, from the reading to the list (W1.529; design: architecture/design/bim-model-old-walls.md,
"In the run and the draft"). Judged once, on the walls as the reading holds them, and kept by wall: an answer that takes a wall out takes its parts along."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TypeVar

from bim.bimmodel import BimModel, Source, WallPart, WallPartsIn
from bim.bimmodel import quantities as qty
from bim.bimmodel.elements import Line, Wall
from bim.bimmodel.wall_parts import NEW, STANDS, UNCLEAR, by_state
from bim.joblist import spans as sp
from bim.joblist.doubts import SHARED_ROUND, SHARED_WALL, WALLS
from bim.joblist.wall_types import STANDS as SAID
from bim.reader.job import old_plan
from bim.reader.job.old_plan import GRAIN_M
from bim.reader.job.plan_lines import Lines

L = TypeVar("L")                          # a line of the list: `lines.Line`, which holds an `OfIt`
INSIDE_WALL, _, ROUND = WALLS
LENGTHS = (*WALLS, SHARED_WALL, SHARED_ROUND)
CLEAR_M = 0.001                           # under a millimetre that is not clear is none
SAME = "the old plan and the new one show the same walls here: nothing new, or the wrong sheet"
NOT_CLEAR = "of {:.2f} m the old plan does not say whether it stands already, and it is counted as new"


@dataclass(frozen=True)
class OldWalls:
    """Of one floor. `why_not`: why old and new cannot be told apart there; then no wall has a part. `walls`: each by its two faces, as they are held."""
    source: Source
    why_not: str = ""
    walls: tuple[tuple[Line, Line, tuple[WallPart, ...]], ...] = ()

    @property
    def is_same(self) -> bool:
        """It fits, and no wall of the floor has a new part: nothing is new there, or it is the wrong sheet, as a copy of the new plan."""
        return not self.why_not and not any(p.state == NEW and p.end - p.start >= GRAIN_M - CLEAR_M for _, _, parts in self.walls for p in parts)


@dataclass(frozen=True)
class OfIt:
    """How much of a length stands, is new, is not clear, by the old plan on that sheet. Together they are the length."""
    stands: float
    new: float
    unclear: float
    source: Source
    is_same: bool = False                 # of its whole floor: `OldWalls.is_same`

    @property
    def doubt(self) -> str:
        """Why the question "Is all of this new work?" still bears on it. Empty: it does not."""
        return SAME if self.is_same else NOT_CLEAR.format(self.unclear) if self.unclear >= CLEAR_M else ""


def laid(walls: Sequence[Wall], new: Lines, old: Lines, source: Source) -> OldWalls:
    """`walls`: of one floor, as held. The two plans' lines are each in metres, in its own sheet's place."""
    got = old_plan.lay(walls, new, old)
    return OldWalls(source, got.why_not, tuple((w.face_a, w.face_b, got.parts[w.id]) for w in walls if w.id in got.parts))


def hold(model: BimModel, storey: str, old: OldWalls | None) -> None:
    """The parts of the walls of this floor that stand as they did when it was judged. Another one has none: it is not clear."""
    known = {(a, b): parts for a, b, parts in old.walls} if old else {}
    for w in [w for w in model.walls.values() if w.storey == storey and (w.face_a, w.face_b) in known]:
        got = model.add_wall_parts(WallPartsIn(w.id, known[w.face_a, w.face_b], old.source))
        if not got.accepted:                                  # the same wall, and its parts do not make it up: a fault of ours
            raise ValueError(f"{storey}, {w.id}: {got.message}")


def on_lines(lines: Sequence[L], of: Mapping[str, tuple[BimModel, OldWalls | None]], part: Mapping[str, int] | None = None) -> list[L]:
    """Each length of walls with how much of it stands, is new, is not clear: of the walls that the line still names, and only where the three make up the
    length it still has. Last of all, as an answer may take walls or metres off it, or put in the second reading's number. `of`: by storey.
    `part`: by storey, the number of a side of which a person gave only a part as shared: nobody knows which part of its walls that is."""
    out = []
    for x in lines:
        model, old = of.get(x.storey, (None, None))
        if x.item not in LENGTHS or not old or old.why_not:
            out.append(x)
            continue
        by = _by_state(model, x)
        if x.made == SAID:                           # a person's word holds over the old plan's
            new = by[NEW] if by else 0.0
            out.append(replace(x, how=f"{x.how}; by the old plan {new:.2f} m of it is new: your word holds") if new >= CLEAR_M else x)
            continue
        if by and abs(sum(by.values()) - x.quantity) < CLEAR_M:
            out.append(replace(x, of_it=OfIt(by[STANDS], by[NEW], by[UNCLEAR], old.source, old.is_same)))
        else:
            why = f"only a part of side {part[x.storey]} is shared" if x.item != INSIDE_WALL and x.storey in (part or ()) else \
                "this length is not made up of whole walls that the old plan was laid over"
            out.append(replace(x, how=f"{x.how}; not told apart by the old plan, as {why}"))
    return out


def _by_state(model: BimModel, x: L) -> dict[str, float] | None:
    if x.item == INSIDE_WALL:
        return by_state(model, sp.pieces(model, sp.of_line(model, x)))
    if not model.is_closed(x.storey):
        return qty.walls_by_state(model, x.elements)
    return (qty.outer_girth_by_state if x.item in (ROUND, SHARED_ROUND) else qty.centre_line_by_state)(model, x.storey, x.elements)


def saved(x: OldWalls) -> dict:
    s = x.source
    return {"source": [s.drawing, s.page, s.how], "why_not": x.why_not,
            "walls": [{"faces": [a, b], "parts": [[p.start, p.end, p.state] for p in parts]} for a, b, parts in x.walls]}


def read(got: Mapping) -> OldWalls:
    def line(of: Iterable[Sequence[float]]) -> Line:
        return tuple(tuple(p) for p in of)
    return OldWalls(Source(*got["source"]), got["why_not"],
                    tuple((*map(line, x["faces"]), tuple(WallPart(*p) for p in x["parts"])) for x in got["walls"]))


__all__ = ["CLEAR_M", "SAME", "OfIt", "OldWalls", "hold", "laid", "on_lines", "read", "saved"]
