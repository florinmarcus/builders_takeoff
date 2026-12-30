"""The BIM model's rules on a door that stands by itself, one function each (design: architecture/design/bim-model.md, "A door that stands by itself").

Each returns a `Refused` when it is broken, else None.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import (
    LEAVES,
    Basis,
    LoneDoor,
    LoneDoorIn,
    Opening,
    Refused,
    Wall,
)
from bim.bimmodel.rules import EPS, bad_geometry, basis_unanswered

ALONG_DEG = 10.0              # a wall runs along a door when they lean apart by no more
BESIDE_M = 0.12               # and both ends of the door are this near its faces, as a swing's are to the wall it shuts in
SAME_M = 0.3                  # two doors whose middles are this near are one


def bad_door_geometry(d: LoneDoorIn) -> Refused | None:
    """Every number finite, a leaf we know, a line with a length and a width above 0."""
    numbers = [c for p in d.shut for c in p] + [d.width.number or 0.0]
    if bad := [c for c in numbers if not math.isfinite(c)]:
        return bad_geometry("A door's number is not finite.", {"value": bad[0]}, "Measure the door again.")
    if d.leaf not in LEAVES:
        return bad_geometry(f"A door's leaf is one of {', '.join(LEAVES)}, not '{d.leaf}'.", {}, "Say 'not said' when the drawing does not show it.")
    if g.length(d.shut) <= EPS or d.width.number is None or d.width.number <= EPS:
        return Refused("opening-size", "A door that stands by itself has a width above 0.", {"width": d.width.number or 0.0}, (), "Measure its leaf again; with no width, ask and hold no door.")
    return None


def never_sure(d: LoneDoorIn, questions: Collection[str]) -> Refused | None:
    """Its width is assumed, with a question that was asked: where no wall is held, a door is never sure."""
    if d.width.basis is not Basis.ASSUMED:
        return Refused("lone-door-asked", f"A door with no wall held is assumed, not {d.width.basis.value}.", {}, (), "Ask whether there is a wall, and hold the door under that question.")
    return basis_unanswered([("door's width", d.width.basis, d.width.question)], questions)


def has_wall(d: LoneDoorIn, walls: Sequence[Wall]) -> Refused | None:
    """No wall held on its storey runs along it: a door in a wall is an opening."""
    for w in walls:
        reach = w.thickness / 2 + BESIDE_M
        if g.angle_between_deg(d.shut, (w.start, w.end)) <= ALONG_DEG and all(g.distance_to_segment(p, (w.start, w.end)) <= reach for p in d.shut):
            return Refused("lone-door-has-wall", f"Wall {w.id} runs along this door.", {}, (w.id,), "Add it as an opening in that wall, or ask.")
    return None


def door_there(d: LoneDoorIn, lone: Sequence[LoneDoor], openings: Sequence[Opening], walls: dict[str, Wall]) -> Refused | None:
    """No other door that stands by itself, and no opening in a wall, has its middle at this one's."""
    for o in (*lone, *openings):
        far = math.dist(d.middle, o.middle if isinstance(o, LoneDoor) else _middle(o, walls[o.wall]))
        if far <= SAME_M:
            return Refused("openings-overlap", f"{o.id} stands {far:.2f} m from this door.", {"apart": far}, (o.id,), "One door read twice?")
    return None


def _middle(o: Opening, w: Wall) -> tuple[float, float]:
    t = ((o.offset.number or 0.0) + (o.width.number or 0.0) / 2) / g.length((w.start, w.end))
    return w.start[0] + (w.end[0] - w.start[0]) * t, w.start[1] + (w.end[1] - w.start[1]) * t


__all__ = ["bad_door_geometry", "door_there", "has_wall", "never_sure"]
