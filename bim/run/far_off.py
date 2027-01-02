"""A floor whose walls span more ground than a check can lay out, as one wall line was read as running far off the plan: it is not measured, and the draft
says why (W1.554; design: architecture/design/run.md, "A wall far off the plan"). Nothing is cut off or mended."""
from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import median

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt, Wall
from bim.bimmodel.regions import body_of
from bim.joblist.held import Held
from bim.joblist.lines import called

MOST_M2 = 10_000                          # as 100 by 100 m (a guess: rules-register.md)
MARGIN_M = 1.0                            # round all of it, as the check by a flood has


def ground(bodies: Sequence[Sequence[Pt]]) -> float:
    """The level box round them all, with its margin, m2."""
    sides = [[p[k] for s in bodies for p in s] for k in (0, 1)]
    return math.prod(max(x) - min(x) + 2 * MARGIN_M for x in sides) if bodies else 0.0


def why_not(h: Held, floor: str) -> str:
    """Why this floor is not measured, with the wall that runs furthest from the middle of the others; empty: it is not too wide."""
    walls = [w for w in h.model.walls.values() if w.storey == floor]
    if ground([body_of(w) for w in walls]) <= MOST_M2:
        return ""
    middle = tuple(median(p[k] for w in walls for p in (w.start, w.end)) for k in (0, 1))
    far = max(walls, key=lambda w: max(math.dist(middle, p) for p in (w.start, w.end)))
    return (f"One of its walls runs far off the plan: an {'outside' if far.external else 'inside'} wall{_by(h, far, middle)} was read as "
            f"{g.length((far.start, far.end)):,.0f} m long. No floor can be measured with it, and nothing was cut off. "
            "If this floor's scale is right, that is a fault of ours, and this run's status file has it. Another reading may come out the same")


def _by(h: Held, w: Wall, middle: Pt) -> str:
    """The named room nearest to the wall's near end, to find it on the sheet."""
    end = min((w.start, w.end), key=lambda p: math.dist(middle, p))
    rooms = [r for r in h.model.rooms.values() if r.storey == w.storey and r.names]
    near = min(rooms, key=lambda r: min(g.distance_to_segment(end, (e.start, e.end)) for loop in r.loops for e in loop), default=None)
    return f" by the {called(h, near)}" if near else ""


__all__ = ["MOST_M2", "ground", "why_not"]
