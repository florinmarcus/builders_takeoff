"""Straight runs of walls, as a person points at one on a picture: by its number there, kept by its place (W1.531, W1.546; design:
architecture/design/run-questions.md, "A wall shared with a neighbour")."""
from __future__ import annotations

import math
from collections.abc import Sequence

from bim.bimmodel import Wall
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.bimmodel.rules import EPS, JOIN_M

SAME_THICK_M = 0.010                      # a run is cut where its thickness changes by more than this (a guess: rules-register.md)
IN_LINE_DEG = 2.0                         # and where it turns by more than this (a guess too)


def straight(walls: Sequence[Wall]) -> list[list[Wall]]:
    """Walls that go on from one another, in one line and as thick."""
    out: list[list[Wall]] = []
    for w in walls:
        with_it = [run for run in out if any(_goes_on(w, x) for x in run)]
        out = [run for run in out if run not in with_it] + [[w, *(x for run in with_it for x in run)]]
    return out


def _goes_on(a: Wall, b: Wall) -> bool:
    d, e = (g.sub(w.end, w.start) for w in (a, b))
    turn = math.degrees(math.asin(min(1.0, abs(g.cross(d, e)) / (math.hypot(*d) * math.hypot(*e)))))
    return abs(a.thickness - b.thickness) <= SAME_THICK_M + EPS and turn <= IN_LINE_DEG and any(
        math.dist(p, q) <= JOIN_M + EPS for p in (a.start, a.end) for q in (b.start, b.end))


def named(run: Sequence[Wall]) -> tuple[str, Pt]:
    """What an answer calls a run, by all its walls as read; and its middle."""
    a, b = max(((p, q) for w in run for x in run for p in (w.start, w.end) for q in (x.start, x.end)), key=lambda e: math.dist(*e))
    at = g.midpoint(a, b)
    return f"{sum(w.length for w in run):.2f} m at {at[0] + 0.0:.2f};{at[1] + 0.0:.2f}", at


__all__ = ["named", "straight"]
