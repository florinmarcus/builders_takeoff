"""A wall with a line drawn along one side only: its other side is the straight edge of its hatch. Plain geometry in paper mm, no drawing file and
no AI (design: architecture/design/bim-reader-job.md, "Walls with a hatch and no line behind it").
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import THICK_EXISTING_M
from bim.reader.job.faces import COVER, END_MM, FACE_MM, GRAIN_MM, foot, one_line

STROKES = 8                   # fewer strokes that end on one line are no hatch's edge
LEAN_DEG = 15.0               # a stroke leans at least this much from the wall, and from square across it
WAYS, WAY_DEG = 2, 3.0        # a hatch is drawn in one or two directions, each this steady
APART = 3.0                   # strokes further apart than this many times the usual are not one stretch of hatch
MOST = 0.5                    # the hatch lies along more than this part of the wall: a door may take the rest


@dataclass(frozen=True)
class Hatched:
    """A traced wall measured on its drawn line and its hatch's edge, its two faces as the trace gave them. `edge`: which of the two is the hatch's (0 or 1)."""
    faces: tuple[Line, Line]
    edge: int


def hatched(face_a: Line, face_b: Line, drawn: Sequence[Line], scale: float) -> Hatched | None:
    """The traced wall, one face on a drawn line and the other where its hatch's strokes all end. A trace thinner than any wall is its lining: the wall is then
    lining and hatch together. None when there is no such hatch, when a line is drawn at its edge, or when a lining has one on both its sides."""
    mm, two = 1000 / scale, (face_a, face_b)
    apart = abs(g.cross(_way(face_a), g.sub(g.midpoint(*face_b), face_a[0])))
    lining = apart < THICK_EXISTING_M[0] * mm
    found = []
    for k in (0, 1):                                          # which face is the drawn one
        side = 1.0 if g.cross(_way(two[k]), g.sub(g.midpoint(*two[1 - k]), two[k][0])) > 0 else -1.0
        away = _moved(two[k], side * THICK_EXISTING_M[1] * mm)
        line = one_line(two[k], away, drawn, scale)
        if line is None:
            continue
        line = foot(two[k][0], line), foot(two[k][1], line)
        depth = _edge(line, side, drawn, mm)
        if depth is None or not lining and abs(depth - apart) > FACE_MM:
            continue
        edge = _moved(line, side * depth)
        found.append(Hatched((line, edge) if k == 0 else (edge, line), 1 - k))
    return found[0] if len(found) == 1 else None


def _way(line: Line) -> Pt:
    n = g.length(line)
    return (line[1][0] - line[0][0]) / n, (line[1][1] - line[0][1]) / n


def _moved(line: Line, by: float) -> Line:
    """The line moved to its left."""
    u = _way(line)
    a, b = ((p[0] - u[1] * by, p[1] + u[0] * by) for p in line)
    return a, b


def _edge(line: Line, side: float, drawn: Sequence[Line], mm: float) -> float | None:
    """How far from the wall's drawn line its hatch stops: the strokes run from the line, or the lining on it, to one depth, along most of the wall."""
    u, n = _way(line), g.length(line)
    least, most = (t * mm for t in THICK_EXISTING_M)

    def seen(p: Pt) -> Pt:
        q = g.sub(p, line[0])
        return g.dot(q, u), side * g.cross(u, q)
    strokes, along = [], []
    for p, q in drawn:
        near, far = sorted((seen(p), seen(q)), key=lambda x: x[1])
        lean = math.degrees(math.atan2(far[1] - near[1], abs(far[0] - near[0])))
        if lean < LEAN_DEG:
            along.append((near, far))
        elif lean <= 90 - LEAN_DEG and -GRAIN_MM <= near[1] < least and least <= far[1] <= most and -END_MM <= far[0] <= n + END_MM:
            strokes.append((far, lean if far[0] > near[0] else 180 - lean))
    if not strokes:
        return None
    depth = max((s[0][1] for s in strokes), key=lambda t: sum(abs(s[0][1] - t) <= GRAIN_MM for s in strokes))
    band = [s for s in strokes if abs(s[0][1] - depth) <= GRAIN_MM]
    if len(band) < STROKES or len(band) <= len(strokes) / 2 or not _few_ways([a for _, a in band]):
        return None
    if sum(max(0.0, min(n, max(a[0], b[0])) - max(0.0, min(a[0], b[0]))) for a, b in along
           if max(abs(a[1] - depth), abs(b[1] - depth)) <= FACE_MM) >= COVER * n:
        return None                                           # a line is drawn there: that is the face, and what it lacks is not a hatch's to give
    at: list[float] = []                                      # strokes that meet at the edge, as in a zigzag, end at one place
    for s in sorted(p[0] for p, _ in band):
        if not at or s - at[-1] > GRAIN_MM:
            at.append(s)
    steps = [b - a for a, b in zip(at, at[1:], strict=False)]
    if not steps:
        return None
    usual = median(steps)
    if sum(s for s in steps if s <= APART * usual) <= MOST * n:
        return None
    return median(p[1] for p, _ in band)


def _few_ways(leans: Sequence[float]) -> bool:
    left, ways = sorted(leans), 0
    while left:
        ways += 1
        left = [a for a in left if a - left[0] > WAY_DEG]
    return ways <= WAYS
