"""The lines of a plan, found by the way they run and where they lie (W1.529; design: architecture/design/bim-model-inside.md, "Which part of a wall stands").
Metres, y up, as the BIM model has its walls."""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterator, Sequence
from itertools import pairwise
from pathlib import Path

from bim.bimmodel.elements import Line, Pt

NEAR_M = 0.05                             # the same line on both plans, where it lies this near
WIDE_M = 0.15                             # how far a line is looked for when it is told how far off a plan lies
CROWD_M = 0.5                             # lines this near beside a wall may lie under its faces by chance
TURNED = 3.0                              # degrees: lines within this run the same way
TINY_M = 0.02                             # shorter is no line: a letter, a dot
SLACK_M = 0.02                            # a line counts this far past its ends


class Lines:
    """`all`: each line of the plan that is no dot."""

    def __init__(self, lines: Sequence[Line]) -> None:
        self.all = [(a, b) for a, b in lines if math.dist(a, b) > TINY_M]
        self._ways: dict[float, dict[int, list[tuple[float, float, float, float]]]] = {}

    def off(self, p: Pt, angle: float, most: float = NEAR_M) -> float | None:
        """How far the nearest line that runs this way past `p` lies across it, with its sign; None: none within `most`."""
        best = min(self._past(p, angle), key=abs, default=None)
        return best if best is not None and abs(best) <= most else None

    def crowd(self, p: Pt, angle: float, but: float) -> int:
        """How many lines run this way beside `p`, two a centimetre apart as one, but for those nearer to it than `but`: a wall's own."""
        return len({round(d, 2) for d in self._past(p, angle, CROWD_M) if but < abs(d) <= CROWD_M})

    def _past(self, p: Pt, angle: float, reach: float = 0.0) -> Iterator[float]:
        u = unit(_tenth(angle))
        t, d = along(u, p), across(u, p)
        for k in range(math.floor((d - reach) * 4), math.floor((d + reach) * 4) + 1):
            for t0, t1, d0, d1 in self._way(angle).get(k, ()):
                if t0 - SLACK_M <= t <= t1 + SLACK_M:
                    yield d0 + (d1 - d0) * max(0.0, min(1.0, (t - t0) / (t1 - t0))) - d

    def _way(self, angle: float) -> dict[int, list[tuple[float, float, float, float]]]:
        """Those that run this way, by strips of a quarter metre across it: each as (from, to) along it, and how far across it lies at either end."""
        angle = _tenth(angle)
        if angle not in self._ways:
            u, by = unit(angle), defaultdict(list)
            for a, b in self.all:
                if apart(way(a, b), angle) <= TURNED:
                    (t0, d0), (t1, d1) = sorted((along(u, p), across(u, p)) for p in (a, b))
                    for k in range(math.floor((min(d0, d1) - WIDE_M) * 4), math.floor((max(d0, d1) + WIDE_M) * 4) + 1):
                        by[k].append((t0, t1, d0, d1))
            self._ways[angle] = by
        return self._ways[angle]


def _tenth(angle: float) -> float:
    return round(angle % 180, 1) % 180


def unit(angle: float) -> Pt:
    return math.cos(math.radians(angle)), math.sin(math.radians(angle))


def along(u: Pt, p: Pt) -> float:
    return u[0] * p[0] + u[1] * p[1]


def across(u: Pt, p: Pt) -> float:
    return u[0] * p[1] - u[1] * p[0]


def way(a: Pt, b: Pt) -> float:
    """The way a line runs, 0 to 180 degrees."""
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180


def apart(a: float, b: float) -> float:
    return min((a - b) % 180, (b - a) % 180)


def inside(a: Pt, b: Pt, box: Sequence[float]) -> Line | None:
    """The part of a line that lies in the box: a wall may be drawn in one line with the house next door's."""
    t0, t1, d = 0.0, 1.0, (b[0] - a[0], b[1] - a[1])
    for i in (0, 1):
        if not d[i]:
            if not box[i] <= a[i] <= box[i + 2]:
                return None
            continue
        enters, leaves = sorted(((box[i] - a[i]) / d[i], (box[i + 2] - a[i]) / d[i]))
        t0, t1 = max(t0, enters), min(t1, leaves)
    return ((a[0] + d[0] * t0, a[1] + d[1] * t0), (a[0] + d[0] * t1, a[1] + d[1] * t1)) if t0 < t1 else None


def of_sheet(pdf: Path, page: int, box_mm: Sequence[float], scale: float) -> Lines:
    """The lines that a PDF page draws in a plan's box. `page`: 1 for the first. A page that is a picture has none."""
    import pymupdf

    from bim.reader.floor.texts import displayed
    from bim.reader.sheet_vectors import read_vectors
    vec, k = read_vectors(pdf, page - 1), scale / 1000
    with pymupdf.open(pdf) as doc:
        show = displayed(doc[page - 1])
        edges = [(s.a, s.b) for s in vec.segments] + [x for o in vec.outlines for x in pairwise((*o.corners, o.corners[0]))]
        parts = [x for a, b in edges if (x := inside(show(a), show(b), box_mm))]
    return Lines([((a[0] * k, -a[1] * k), (b[0] * k, -b[1] * k)) for a, b in parts])


__all__ = ["NEAR_M", "TURNED", "WIDE_M", "Lines", "across", "along", "apart", "inside", "of_sheet", "unit", "way"]
