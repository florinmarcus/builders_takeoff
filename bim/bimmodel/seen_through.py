"""Whether an empty space between walls is inside the house: look through each wall round it (W1.491; design: architecture/design/quantities.md, "Is it
inside?"). And which inside walls look out of the house (W1.511, bim-model-inside.md). Geometry of the BIM model alone; nothing is held or measured by it."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Edge, Line, Pt, Room, Wall
from bim.bimmodel.regions import Region, body_of, empty_regions, open_spaces

OUTSIDE_M = 0.5          # this much of outer face round it, or more: it is outside (a guess: rules-register.md)
CRUMB_M = 0.05           # a part of a wall shorter than this looks nowhere: what two faces read a hair apart leave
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


def looks_out(walls: Sequence[Wall], rooms: Iterable[Room]) -> dict[str, tuple[Line, ...]]:
    """The inside walls of one storey of which a part may be outside wall, and those parts, each along the wall's middle line. There a room or any other space
    is held right behind one side; and straight out from the other nothing is, to the edge of the plan, or an outside wall is met on its outer face, with a
    room right behind it. A part under CRUMB_M is none."""
    shapes, bodies = [r.points for r in rooms if r.loops], [(w, body_of(w)) for w in walls]
    out = {}
    for w in (w for w in walls if not w.external):
        others = [(x, b) for x, b in bodies if x.id != w.id]
        if parts := sorted(x for way in (1, -1) for x in _out(w, way, others, shapes) if (x[1] - x[0]) * g.length((w.start, w.end)) >= CRUMB_M):
            out[w.id] = tuple((_at((w.start, w.end), a), _at((w.start, w.end), b)) for a, b in parts)
    return out


def _out(w: Wall, way: int, walls: Sequence[tuple[Wall, list[Pt]]], rooms: Sequence[Sequence[Sequence[Pt]]]) -> list[tuple[float, float]]:
    """From where to where, 0 to 1, the wall looks out on one of its two sides. By stretches, as `_behind`; one part goes on
    past the end of a partition that stands behind it."""
    axis, long = (w.start, w.end), g.length((w.start, w.end))
    along = (axis[1][0] - axis[0][0]) / long, (axis[1][1] - axis[0][1]) / long
    n = -along[1] * way, along[0] * way
    by = w.thickness / 2 + BEYOND_M
    near, far = (tuple((p[0] + n[0] * d, p[1] + n[1] * d) for p in axis) for d in (-by, by))
    loops = [*(b for _, b in walls), *(loop for shape in rooms for loop in shape)]
    ends = (g.dot(g.sub(p, axis[0]), along) / long for loop in loops for p in loop)
    sides = [side for loop in loops for side in zip(loop, [*loop[1:], loop[0]], strict=True)]
    cuts = sorted({0.0, 1.0, *(t for t in ends if 0 < t < 1), *(t for line in (near, far) for side in sides if (t := _crosses(line, side)) is not None)})
    out: list[tuple[float, float]] = []
    goes_on = False
    for t0, t1 in pairwise(cuts):
        t = (t0 + t1) / 2
        room, wall = (any(g.point_in(_at(near, t), x) for x in of) for of in (rooms, [[b] for _, b in walls]))
        is_open = (room or wall) and _is_open(_at(far, t), n, walls, rooms)
        if room and is_open:
            out[-1:] = [(out[-1][0], t1)] if goes_on else [*out[-1:], (t0, t1)]
        goes_on = is_open and (room or goes_on)
    return out


def _is_open(p: Pt, n: Pt, walls: Sequence[tuple[Wall, list[Pt]]], rooms: Sequence[Sequence[Sequence[Pt]]]) -> bool:
    """Whether a look from p that way leaves the house."""
    if any(g.point_in(p, [b]) for _, b in walls) or any(g.point_in(p, r) for r in rooms):
        return False
    met = [(min(at), max(at), w) for w, shape in (*((w, [b]) for w, b in walls), *((None, r) for r in rooms)) if (at := _met(p, n, shape))]
    if not met:
        return True
    _, through, first = min(met, key=lambda x: x[0])
    beyond = p[0] + n[0] * (through + BEYOND_M), p[1] + n[1] * (through + BEYOND_M)
    return first is not None and first.external and any(g.point_in(beyond, r) for r in rooms)


def _met(p: Pt, n: Pt, shape: Sequence[Sequence[Pt]]) -> list[float]:
    """How far from p, that way, each side of the shape is met."""
    out = []
    for loop in shape:
        for a, b in zip(loop, [*loop[1:], loop[0]], strict=True):
            s, off = g.sub(b, a), g.sub(a, p)
            turn = g.cross(n, s)
            if turn and 0 <= g.cross(off, n) / turn <= 1 and (far := g.cross(off, s) / turn) > 0:
                out.append(far)
    return out


def _at(line: Line, t: float) -> Pt:
    return line[0][0] + (line[1][0] - line[0][0]) * t, line[0][1] + (line[1][1] - line[0][1]) * t


def _crosses(line: Line, side: Line) -> float | None:
    """How far along the line, 0 to 1, the side crosses it; None: it does not, or runs beside it."""
    d, s, off = g.sub(line[1], line[0]), g.sub(side[1], side[0]), g.sub(side[0], line[0])
    if (turn := g.cross(d, s)) == 0:
        return None
    t, u = g.cross(off, s) / turn, g.cross(off, d) / turn
    return t if 0 < t < 1 and 0 <= u <= 1 else None


__all__ = ["BEYOND_M", "CRUMB_M", "INSIDE_M", "OUTSIDE_M", "Round", "looks_out", "round_space", "spaces_between"]
