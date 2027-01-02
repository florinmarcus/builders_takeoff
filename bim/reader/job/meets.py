"""Walls that end at one point: each face runs to where it meets the face of the wall beside it, and no face leaves its drawn line.
Plain geometry, any unit (design: architecture/design/reader-walls.md, "Slanted walls meet").
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from itertools import combinations

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt

IN_LINE_DEG = 2.0             # two walls turning less than this off each other go straight on, one from the other
NO_LENGTH = 1e-9              # two ends nearer than this are one point: it is the rounding of our own sums
Faces = tuple[Line, Line]
End = tuple[str, int]


def slanted(measured: Mapping[str, Faces], reach: float, ended: Mapping[str, Faces] | None = None) -> dict[str, Faces]:
    """The walls, with each group of ends that stand within `reach` of each other met face to face, when one of the walls there is neither
    in line with another nor square to it, and no corner moves further than `reach`. A group that would need more is tried in pairs, the
    nearest first. Two walls that already share both corners are a corner already; what else ends there is no part of it. `ended`: where the walls
    were said to end, before any end was cut at a line or a side: from there the reach counts. An end that meets nothing stays as measured."""
    now, done = dict(measured), set()
    walls = measured if ended is None else {i: tuple(tuple(_foot(p, f) for p in said) for f, said in zip(faces, ended[i], strict=True)) for i, faces in measured.items()}
    near = sorted((d, a, b) for a, b in combinations([(i, k) for i in walls for k in (0, 1)], 2)
                  if a[0] != b[0] and (d := g.segment_distance(_cap(walls, a), _cap(walls, b))) <= reach)
    groups = [grp for grp in _groups([(a, b) for _, a, b in near]) if len(grp) > 2]
    for group in (*groups, *((a, b) for _, a, b in near)):
        if done & set(group) or len({i for i, _ in group}) < len(group) or not _turns([walls[i] for i, _ in group]):
            continue
        if any(_shared(walls, a, b, reach) for a, b in combinations(group, 2)):
            done |= set(group)
            continue
        if met := meeting([(walls[i], k) for i, k in group], reach):
            for (i, k), corner in zip(group, met[1], strict=True):
                now[i] = tuple(ending(f, k, p) for f, p in zip(now[i], corner, strict=True))
            done |= set(group)
    return now


def meeting(ends: Sequence[tuple[Faces, int]], reach: float) -> tuple[float, list[tuple[Pt, Pt]]] | None:
    """The two corners of each wall's end where all these ends meet: seen from the point they share, each wall's left face cuts the right
    face of the next one round. Two walls in line: the second takes the first's corners. And the furthest a corner moved; None: further
    than `reach`, three with two of them in line, or two that lie along each other or well aside."""
    round_ = sorted(range(len(ends)), key=lambda n: _heading(*ends[n]))
    corners: dict[tuple[int, int], Pt] = {}
    for n, m in zip(round_, round_[1:] + round_[:1], strict=True):
        (one, k), (two, j) = ends[n], ends[m]
        f, h = _left(one, k), 1 - _left(two, j)
        if g.angle_between_deg(one[f], two[h]) > IN_LINE_DEG:
            corners[n, f] = corners[m, h] = meet(one[f], two[h])
        elif len(ends) > 2 or g.dot(_away(one, k), _away(two, j)) > 0:
            return None
        else:
            (a, fa), (b, fb) = sorted(((n, f), (m, h)))
            corners[a, fa] = ends[a][0][fa][ends[a][1]]
            corners[b, fb] = _foot(corners[a, fa], ends[b][0][fb])
            if math.dist(corners[a, fa], corners[b, fb]) > reach:
                return None
    far = max(math.dist(p, ends[n][0][f][ends[n][1]]) for (n, f), p in corners.items())
    return (far, [(corners[n, 0], corners[n, 1]) for n in range(len(ends))]) if far <= reach else None


def meet(s: Line, t: Line) -> Pt:
    """Where the two endless lines meet."""
    d, e = g.sub(s[1], s[0]), g.sub(t[1], t[0])
    k = g.cross(g.sub(t[0], s[0]), e) / g.cross(d, e)
    return (s[0][0] + d[0] * k, s[0][1] + d[1] * k)


def ending(line: Line, at: int, p: Pt) -> Line:
    return (p, line[1]) if at == 0 else (line[0], p)


def is_none(faces: Faces) -> bool:
    """A wall with a face of no length: both its ends were run to one point, and nothing can be measured along it (W1.553)."""
    return any(g.length(f) < NO_LENGTH for f in faces)


def no_meeting(s: Line, t: Line) -> bool:
    """The two endless lines meet nowhere: they run the same way, or one of them has no length (W1.553)."""
    return g.cross(g.sub(s[1], s[0]), g.sub(t[1], t[0])) == 0


def _foot(p: Pt, line: Line) -> Pt:
    d = g.sub(line[1], line[0])
    k = g.dot(g.sub(p, line[0]), d) / g.dot(d, d)
    return (line[0][0] + d[0] * k, line[0][1] + d[1] * k)


def _away(faces: Faces, at: int) -> Pt:
    """The way the wall runs from this end."""
    return g.sub(faces[0][1 - at], faces[0][at])


def _heading(faces: Faces, at: int) -> float:
    x, y = _away(faces, at)
    return math.atan2(y, x)


def _left(faces: Faces, at: int) -> int:
    """Which of its faces is on the left, looking along the wall from this end."""
    return 1 if g.cross(_away(faces, at), g.sub(faces[1][at], faces[0][at])) > 0 else 0


def _cap(walls: Mapping[str, Faces], end: End) -> Line:
    return walls[end[0]][0][end[1]], walls[end[0]][1][end[1]]


def _turns(walls: Sequence[Faces]) -> bool:
    return any(IN_LINE_DEG < g.angle_between_deg(a[0], b[0]) < 90 - IN_LINE_DEG for a, b in combinations(walls, 2))


def _shared(walls: Mapping[str, Faces], a: End, b: End, reach: float) -> bool:
    """Both corners are the same two points already."""
    met = meeting([(walls[a[0]], a[1]), (walls[b[0]], b[1])], reach)
    return met is not None and met[0] < 1e-6


def _groups(pairs: Sequence[tuple[End, End]]) -> list[tuple[End, ...]]:
    out: list[set[End]] = []
    for a, b in pairs:
        mine = [s for s in out if a in s or b in s]
        out = [s for s in out if s not in mine] + [{a, b}.union(*mine)]
    return [tuple(sorted(s)) for s in out]


__all__ = ["IN_LINE_DEG", "ending", "is_none", "meet", "meeting", "no_meeting", "slanted"]
