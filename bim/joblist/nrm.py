"""What of NRM the list goes by (design: architecture/design/quantities.md, "NRM"; measuring.md, "Holes in floors and ceilings"). Item to NRM 1 section, by number only: no code
where the item does not surely map. And NRM 2's rule on holes, handed to the list, which knows no standard itself."""
from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

from bim.bimmodel import Room
from bim.bimmodel import geometry as g
from bim.joblist import lines as li

NRM1 = {li.INSIDE_DOOR: "2.8.1", li.OUTSIDE_DOOR: "2.6.2", li.WALL_GROSS: "2.7.1", li.ROOM_WALLS: "3.1.1", li.STAIRCASE: "2.4.1"}      # 2.7.1 leaves openings in; less them has no NRM 1 code

SMALL_M2, EDGE_M = 1.0, 0.010             # a hole no larger stays in; one this near a side of the room is at its edge: as near as two walls that meet


def _stays(r: Room, hole: Sequence[tuple[float, float]]) -> bool:
    """1 m2 or less, all of the hole and not this room's share, and at no side of the room."""
    if g.shoelace_area(list(hole)) > SMALL_M2 + 1e-6:
        return False
    return all(g.segment_distance((e.start, e.end), s) > EDGE_M for loop in r.loops for e in loop for s in pairwise((*hole, hole[0])))


HOLES = li.HoleRule("NRM 2 3.2.1 and section 28: a hole of 1 m2 or less inside the area stays in, any other comes off", _stays)


def section(line: li.Line) -> str | None:
    return NRM1.get(line.item)


__all__ = ["HOLES", "section"]
