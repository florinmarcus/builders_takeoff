"""A door drawn where no wall is held: a swing with its leaf, and no door of ours standing there (design: architecture/design/bim-reader-job.md,
"A door with no wall"). Plain geometry in metres. The AI then says of each, by id, what it is.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.doors import BESIDE_M, Host, Swing

MEET_M = 0.15                 # the leaves of a pair shut this near each other
IN_LINE_DEG = 10.0            # and lean apart by no more
SAME_WAY_DEG = 45.0           # a door that stands leans less than this from the shut leaf
THERE_M = 0.5                 # and is no further from its middle: a curve drawn twice, or a pair hung clear of its wall
SAME_M = 0.3                  # two whose middles are this near are one

DOOR, OUTSIDE, SCREEN, CUPBOARD, NOT, CANNOT = "inside door", "outside door", "screen or shower door", "cupboard door", "not a door", "cannot tell"
WORDS = frozenset({DOOR, OUTSIDE, SCREEN, CUPBOARD, NOT, CANNOT})
COUNTED = (DOOR, CUPBOARD)


@dataclass(frozen=True)
class Drawn:
    """A door as drawn: its leaf, or both of a pair, shut. `floor`: what each leaf passes over."""
    shut: Line
    leaves: int
    floor: tuple[tuple[Pt, ...], ...]

    @property
    def width(self) -> float:
        return g.length(self.shut)

    @property
    def middle(self) -> Pt:
        return g.midpoint(*self.shut)


def lone(found: Sequence[Swing], drawn: Sequence[Line], walls: Sequence[Host], standing: Sequence[Line], taken: Sequence[Swing] = ()) -> list[Drawn]:
    """The swings with a leaf drawn and no door at them, a pair as one. `standing`: the places where a door of ours stands, each along its wall;
    `taken`: their swings. A file may draw a leaf shut, and then its line says nothing of where the door is."""
    out: list[Drawn] = []
    hung = [(s, end) for s in found if s not in taken and (end := _shuts_at(s, drawn, walls)) is not None]
    for d in _pairs(hung):
        there = any(g.distance_to_segment(d.middle, p) <= THERE_M and g.angle_between_deg(d.shut, p) < SAME_WAY_DEG for p in standing)
        if not there and all(math.dist(d.middle, o.middle) > SAME_M for o in out):
            out.append(d)
    return out


def _shuts_at(s: Swing, drawn: Sequence[Line], walls: Sequence[Host]) -> Pt | None:
    """The end of its curve where the leaf shuts: the one it is not drawn open to. Drawn to both, the one whose line is nearer a held wall. None: no leaf."""
    opened = [e for e in s.ends if any(_is_leaf(x, s, e) for x in drawn)]
    if not opened:
        return None
    shut = [e for e in s.ends if e not in opened] or list(s.ends)
    return min(shut, key=lambda e: min((g.distance_to_segment(g.midpoint(s.hinge, e), w.axis) for w in walls), default=0.0))


def _is_leaf(x: Line, s: Swing, end: Pt) -> bool:
    return abs(g.length(x) - s.radius) <= BESIDE_M and min(max(math.dist(x[0], a), math.dist(x[1], b)) for a, b in ((s.hinge, end), (end, s.hinge))) <= BESIDE_M


def _pairs(hung: Sequence[tuple[Swing, Pt]]) -> list[Drawn]:
    """Each leaf, or two that shut against each other in line, hinges outward."""
    out, used = [], set()
    for i, (s, e) in enumerate(hung):
        if i in used:
            continue
        other = next((k for k in range(i + 1, len(hung)) if k not in used and _meet(s, e, *hung[k])), None)
        used |= {i, other}
        if other is None:
            out.append(Drawn((s.hinge, e), 1, ((s.hinge, *s.curve),)))
        else:
            t = hung[other][0]
            out.append(Drawn((s.hinge, t.hinge), 2, ((s.hinge, *s.curve), (t.hinge, *t.curve))))
    return out


def _meet(s: Swing, e: Pt, t: Swing, f: Pt) -> bool:
    return math.dist(e, f) <= MEET_M and g.angle_between_deg((s.hinge, e), (t.hinge, f)) <= IN_LINE_DEG and math.dist(s.hinge, t.hinge) > max(s.radius, t.radius) + MEET_M


def inside(d: Drawn, box: Collection[float], k: float) -> bool:
    """Whether it stands on this plan, by the plan's box in mm on the paper; `k` metres a mm."""
    x0, y0, x1, y1 = box
    return x0 <= d.middle[0] / k <= x1 and y0 <= -d.middle[1] / k <= y1


__all__ = ["CANNOT", "COUNTED", "CUPBOARD", "DOOR", "NOT", "OUTSIDE", "SCREEN", "WORDS", "Drawn", "inside", "lone"]
