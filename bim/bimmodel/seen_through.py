"""Whether an empty space between walls is inside the house: look through each wall round it (W1.491; design:
architecture/design/quantities.md, "Is it inside?"). Geometry of the BIM model alone; nothing is held or measured by it."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Edge, Line, Pt, Room, Wall
from bim.bimmodel.regions import Region, empty_regions, open_spaces

OUTSIDE_M = 0.5          # this much of outer face round it, or more: it is outside (a guess: rules-register.md)
INSIDE_M = 1.0           # else this much of inside wall, or more: it is inside (a guess too)
BEYOND_M = 0.05          # a room is looked for this far behind the wall's other face


@dataclass(frozen=True)
class Round:
    """Metres of wall face round a space, by what they say of it. `inside`: a face of an inside wall. `outside`: of an outside wall with a held room behind it. `nothing`: of one with none."""
    inside: float
    outside: float
    nothing: float

    @property
    def is_inside(self) -> bool:
        """The outer face decides first: one line wrongly read as an inside wall lets no yard in."""
        return self.outside < OUTSIDE_M and self.inside >= INSIDE_M


def spaces_between(walls: Sequence[Wall]) -> tuple[Region, ...]:
    """Every empty space between the walls of one storey, closed all round or open by a gap. Slow on a large storey: work it out once and hand it on."""
    return (*empty_regions(walls), *open_spaces(walls))


def round_space(spaces: Iterable[Region], walls: Iterable[Wall], rooms: Iterable[Room], at: Pt) -> Round | None:
    """What the walls say of the empty space at this point, all of one storey; `spaces`: those between these walls. None: none of them is there."""
    held, shapes = {w.id: w for w in walls}, [r.points for r in rooms if r.loops]
    space = next((r for r in spaces if g.point_in(at, r.points)), None)
    if space is None:
        return None
    inside = outside = nothing = 0.0
    for e in (e for loop in space.loops for e in loop if e.kind == "wall"):
        w, long = held[e.id], g.length((e.start, e.end))
        behind = _behind(e, w, shapes) * long if w.external and long else 0.0
        if w.external:
            outside, nothing = outside + behind, nothing + long - behind
        else:
            inside += long
    return Round(inside, outside, nothing)


def _behind(e: Edge, w: Wall, rooms: Sequence[Sequence[Sequence[Pt]]]) -> float:
    """How much of this side, 0 to 1, has a room behind the wall. By stretches: a wall may have a room behind one part of it and the open air behind the rest."""
    near, far = (w.face_a, w.face_b) if e.face == "a" else (w.face_b, w.face_a)
    through = g.sub(g.midpoint(*far), g.midpoint(*near))
    along = g.sub(e.end, e.start)
    long = g.length((e.start, e.end))
    n = (-along[1] / long, along[0] / long)
    deep = g.dot(through, n)
    by = deep + (BEYOND_M if deep > 0 else -BEYOND_M)
    line = tuple((p[0] + n[0] * by, p[1] + n[1] * by) for p in (e.start, e.end))
    cuts = sorted({0.0, 1.0, *(t for shape in rooms for loop in shape for side in zip(loop, [*loop[1:], loop[0]], strict=True) if (t := _crosses(line, side)) is not None)})
    return sum(t1 - t0 for t0, t1 in pairwise(cuts) if any(g.point_in(_at(line, (t0 + t1) / 2), shape) for shape in rooms))


def _at(line: Line, t: float) -> Pt:
    return line[0][0] + (line[1][0] - line[0][0]) * t, line[0][1] + (line[1][1] - line[0][1]) * t


def _crosses(line: Line, side: Line) -> float | None:
    """How far along the line, 0 to 1, the side crosses it; None: it does not, or runs beside it."""
    d, s, off = g.sub(line[1], line[0]), g.sub(side[1], side[0]), g.sub(side[0], line[0])
    if (turn := g.cross(d, s)) == 0:
        return None
    t, u = g.cross(off, s) / turn, g.cross(off, d) / turn
    return t if 0 < t < 1 and 0 <= u <= 1 else None


__all__ = ["BEYOND_M", "INSIDE_M", "OUTSIDE_M", "Round", "round_space", "spaces_between"]
