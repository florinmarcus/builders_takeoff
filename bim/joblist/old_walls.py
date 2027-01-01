"""Which part of each wall of a floor stands by its old plan, from the reading to the list (W1.529; design: architecture/design/bim-model-old-walls.md,
"In the run and the draft"). Judged once, on the walls as the reading holds them, and kept by wall: an answer that takes a wall out takes its parts along."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from bim.bimmodel import BimModel, Source, WallPart, WallPartsIn
from bim.bimmodel.elements import Line, Wall
from bim.bimmodel.wall_parts import NEW, STANDS, UNCLEAR
from bim.reader.job import old_plan
from bim.reader.job.plan_lines import Lines

CLEAR_M = 0.001                           # under a millimetre that is not clear is none


@dataclass(frozen=True)
class OldWalls:
    """Of one floor. `why_not`: why old and new cannot be told apart there; then no wall has a part. `walls`: each by its two faces, as they are held."""
    source: Source
    why_not: str = ""
    walls: tuple[tuple[Line, Line, tuple[WallPart, ...]], ...] = ()


@dataclass(frozen=True)
class OfIt:
    """How much of a length stands, is new, is not clear, by the old plan on that sheet. Together they are the length."""
    stands: float
    new: float
    unclear: float
    source: Source

    @property
    def is_clear(self) -> bool:
        return self.unclear < CLEAR_M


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


def of_it(by: Mapping[str, float] | None, old: OldWalls | None) -> OfIt | None:
    """`by`: a length by state, as `quantities` has it; None: no part is held of its walls."""
    return OfIt(by[STANDS], by[NEW], by[UNCLEAR], old.source) if by and old else None


def saved(x: OldWalls) -> dict:
    s = x.source
    return {"source": [s.drawing, s.page, s.how], "why_not": x.why_not,
            "walls": [{"faces": [a, b], "parts": [[p.start, p.end, p.state] for p in parts]} for a, b, parts in x.walls]}


def read(got: Mapping) -> OldWalls:
    def line(of: Iterable[Sequence[float]]) -> Line:
        return tuple(tuple(p) for p in of)
    return OldWalls(Source(*got["source"]), got["why_not"],
                    tuple((*map(line, x["faces"]), tuple(WallPart(*p) for p in x["parts"])) for x in got["walls"]))


__all__ = ["CLEAR_M", "OfIt", "OldWalls", "hold", "laid", "of_it", "read", "saved"]
