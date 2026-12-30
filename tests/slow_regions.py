"""The slow, plain way to find the closed spaces, as `bim/bimmodel/regions.py` had it until W1.420: every line tried against every other, in exact fractions.
It is the judge of the fast way: the same spaces, to the last digit.

    python tests/slow_regions.py SCRIPT.py ARGS...     runs any script of ours, and judges each search it makes on the way (real floors, outside git)
"""
from __future__ import annotations

import math
import runpy
import sys
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from bim.bimmodel import geometry as g
from bim.bimmodel import regions
from bim.bimmodel.regions import (
    JOIN_M,
    Region,
    Tag,
    XPt,
    _apart,
    _box,
    _cross,
    _dot,
    _edges,
    _float,
    _sides,
    _sub,
    _twice_area,
)


def slow_regions(bodies, segments, lines) -> list[Region]:
    halves = _halves(bodies, segments)
    while True:
        loops, loop_of = _trace(halves)
        outer = [i for i, loop in enumerate(loops) if _twice_area(loop) > 0]
        home = {i: i if i in outer else _around(loops, i, outer) for i in range(len(loops))}
        idle = [(a, b) for (a, b), tag in halves.items()
                if tag[0] == "line" and home[loop_of[(a, b)]] == home[loop_of[(b, a)]]]
        if not idle:
            break
        for half in idle:                                 # the same space on both sides: it divides nothing
            del halves[half]
    out = []
    for i in outer:
        mine = [loops[i]] + [loops[j] for j in range(len(loops)) if j != i and j not in outer and home[j] == i]
        area = float(sum(_twice_area(loop) for loop in mine)) / 2
        round_ = sum(math.dist(_float(a), _float(b)) for loop in mine for a, b, _ in loop)
        if 2 * area > JOIN_M * round_:
            out.append(Region(tuple(_edges(loop, lines) for loop in mine), area))
    return sorted(out, key=lambda r: min((p[1], p[0]) for p in r.points[0]))


def _halves(bodies, lines) -> dict[tuple[XPt, XPt], Tag]:
    """Every side of every body and every line, cut where another meets it, as directed pieces with empty space on
    their left; each with what it lies on. A line has empty space on both sides, so it gives both directions."""
    segs = [(p, pts[(i + 1) % len(pts)], None) for pts, _ in bodies for i, p in enumerate(pts)]
    segs += [(p, q, k) for k, (p, q) in enumerate(lines)]
    segs = [s for s in segs if s[0] != s[1]]
    boxes = [_box(p, q) for p, q, _ in segs]
    cuts: list[set[XPt]] = [{p, q} for p, q, _ in segs]
    for i, (p, q, _) in enumerate(segs):
        for j in range(i):
            if not _apart(boxes[i], boxes[j]):
                for x in _meet(p, q, *segs[j][:2]):
                    cuts[i].add(x)
                    cuts[j].add(x)
    solids = [(_box(*pts), pts, tags) for pts, tags in bodies]
    out: dict[tuple[XPt, XPt], Tag] = {}
    for (p, q, line), at in zip(segs, cuts, strict=True):
        d = _sub(q, p)
        run = sorted(at, key=lambda x, p=p, d=d: _dot(_sub(x, p), d))
        for a, b in pairwise(run):
            if (a, b) in out or (b, a) in out:
                continue
            left, right = _sides(a, b, solids)
            if left is None and right is not None:
                out[(a, b)] = right
            elif right is None and left is not None:
                out[(b, a)] = left
            elif line is not None and left is None and right is None:
                out[(a, b)] = out[(b, a)] = ("line", str(line), None)
    return out


def _meet(p: XPt, q: XPt, r: XPt, s: XPt) -> list[XPt]:
    """Where two segments meet: a point, or the ends of the stretch they share."""
    d, e, w = _sub(q, p), _sub(s, r), _sub(r, p)
    den = _cross(d, e)
    if den != 0:
        t, u = _cross(w, e) / den, _cross(w, d) / den
        return [(p[0] + d[0] * t, p[1] + d[1] * t)] if 0 <= t <= 1 and 0 <= u <= 1 else []
    if _cross(w, d) != 0:
        return []

    def on(x: XPt, a: XPt, b: XPt) -> bool:
        return 0 <= _dot(_sub(x, a), _sub(b, a)) <= _dot(_sub(b, a), _sub(b, a))
    return [x for x in (r, s) if on(x, p, q)] + [x for x in (p, q) if on(x, r, s)]


def _trace(halves: dict[tuple[XPt, XPt], Tag]):
    """The loops the pieces make, empty space on the left all along, and the loop each piece is in. At a point where
    several meet, the sharpest left turn: walls that touch at a point part the spaces on either side."""
    out_of: dict[XPt, list[XPt]] = defaultdict(list)
    for a, b in halves:
        out_of[a].append(b)

    def heading(a: XPt, b: XPt) -> float:
        d = _sub(b, a)
        return math.atan2(float(d[1]), float(d[0]))
    loops: list[list[tuple[XPt, XPt, Tag]]] = []
    loop_of: dict[tuple[XPt, XPt], int] = {}
    for first in halves:
        if first in loop_of:
            continue
        loop, (a, b) = [], first
        while (a, b) not in loop_of:
            loop_of[(a, b)] = len(loops)
            loop.append((a, b, halves[(a, b)]))
            back = heading(b, a)
            c = min(out_of[b], key=lambda c, b=b, a=a, back=back: (
                2 * math.pi if c == a else (back - heading(b, c)) % (2 * math.pi)))
            a, b = b, c
        loops.append(loop)
    return loops, loop_of


def _around(loops, i: int, outer: list[int]) -> int:
    """The outline a loop lies in: the smallest with its first corner inside; -1 for the space outside every wall."""
    inside = []
    corners = [a for a, _, _ in loops[i]]
    for j in outer:
        ring = [a for a, _, _ in loops[j]]
        free = next((p for p in corners if p not in ring), None)
        if free is not None and g.point_in(free, [ring]):  # type: ignore[arg-type, list-item]
            inside.append((_twice_area(loops[j]), j))
    return min(inside)[1] if inside else -1


class Judge:
    """Stands in for `regions._regions`: gives what the fast way gives, and keeps count of where the slow way differs."""

    def __init__(self) -> None:
        self.fast, self.searches, self.spaces, self.wrong = regions._regions, 0, 0, 0

    def __call__(self, bodies, segments, lines) -> list[Region]:
        got = self.fast(bodies, segments, lines)
        self.searches += 1
        self.spaces += len(got)
        self.wrong += repr(got) != repr(slow_regions(bodies, segments, lines))         # every digit, every edge, in order
        return got


if __name__ == "__main__":
    judge = regions._regions = Judge()
    sys.argv = sys.argv[1:]
    sys.path[:0] = [str(Path(sys.argv[0]).resolve().parent)]
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        print(f"JUDGE: {judge.searches} searches, {judge.spaces} spaces, {judge.wrong} searches differ")
