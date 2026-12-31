"""Where a stair that starts on a floor ends on its plan: its outline up to its break line (W1.416; design: architecture/design/bim-reader-job.md, "Up to the break line"). A plan is
cut at a height: the steps below it are drawn solid, and past the break line they are dashed, dotted, or not drawn. Plain geometry in metres, y up, no AI."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.stairs import Stair, Word, _place

ONE_M = 0.25                  # every piece of one break line lies this near the straight line from end to end of it: its zigzag, or its two lines beside each other
REACH_M = 0.3                 # a break line stops this short of the side of its flight, or runs this far past it
OFF_M = 0.012                 # a line drawn this near a tread is that tread
PART_M = 0.3                  # a shorter piece of a tread, cut by the break line, says nothing
WHOLE = 0.6                   # solid: one piece drawn with no gap over this much of it; a rail or a nosing may hide the rest
MOST, FEW, LEAST = 0.75, 0.25, 2      # the steps drawn solid: so many of one side, no more than so many of the other, and two at least
BARB_M, BARB_DEG = (0.03, 0.45), (10, 75)     # the two short lines of an arrow's head


@dataclass(frozen=True)
class UpTo:
    """`outline`: the stair up to its break line; empty: the drawing does not tell. `climbs`: its numbers or its arrow say that it goes up to that line, so it starts here."""
    outline: tuple[Pt, ...] = ()
    climbs: bool = False


def up_to_cut(s: Stair, cuts: Sequence[Line], solid: Sequence[Line], words: Sequence[Word] = ()) -> UpTo:
    """`cuts`: the pieces of its break line; `solid`: the lines of the plan but for those of a path drawn dashed. A line drawn as loose dashes is many short pieces."""
    line = _chord(s, cuts)
    if line is None:
        return UpTo()
    sides = _halves(s.outline, line)
    shares = [_solid(s, side, solid) for side in sides]
    drawn = next((i for i in (0, 1) if shares[i][1] >= LEAST and shares[i][0] >= MOST and shares[1 - i][0] <= FEW), None)
    if drawn is None:
        return UpTo()
    ring = sides[drawn]
    return UpTo(tuple(ring), _climbs(s, ring, line, solid, words))


def _chord(s: Stair, cuts: Sequence[Line]) -> Line | None:
    """The break line, taken straight, from side to side of its own flight. None: no line, more than one, or one that does not cross a flight."""
    points = [p for c in cuts for p in c]
    if not points:
        return None
    a, b = max(((p, q) for p in points for q in points), key=lambda c: math.dist(*c))
    n = math.dist(a, b)
    if n < PART_M or any(abs(g.cross(g.sub(b, a), g.sub(p, a))) / n > ONE_M for p in points):
        return None
    v = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    on = (a[0] - v[0] * REACH_M, a[1] - v[1] * REACH_M), (b[0] + v[0] * REACH_M, b[1] + v[1] * REACH_M)
    at = sorted(math.dist(on[0], p) for e in pairwise((*s.outline, s.outline[0])) if (p := g.crossing_point(on, e)))
    mid = n / 2 + REACH_M
    if not g.point_in(g.midpoint(a, b), [list(s.outline)]) or not any(x < mid for x in at) or not any(x > mid for x in at):
        return None
    lo, hi = max(x for x in at if x < mid), min(x for x in at if x > mid)
    line = (on[0][0] + v[0] * lo, on[0][1] + v[1] * lo), (on[0][0] + v[0] * hi, on[0][1] + v[1] * hi)
    return line if _crosses(line, s) < 2 else None            # it runs along the flight, as an arrow does: a rail (W1.452)


def _halves(ring: Sequence[Pt], line: Line) -> tuple[list[Pt], list[Pt]]:
    """The two rings a line from side to side makes of one."""
    def edge(p: Pt) -> int:
        return min(range(len(ring)), key=lambda i: g.distance_to_segment(p, (ring[i], ring[(i + 1) % len(ring)])))
    (i, p), (j, q) = sorted(((edge(p), p) for p in line), key=lambda x: (x[0], math.dist(ring[x[0]], x[1])))
    return _clean([p, *ring[i + 1:j + 1], q]), _clean([q, *ring[j + 1:], *ring[:i + 1], p])


def _clean(ring: Sequence[Pt]) -> list[Pt]:
    return [p for k, p in enumerate(ring) if math.dist(p, ring[k - 1]) > 1e-6]


def _solid(s: Stair, ring: Sequence[Pt], solid: Sequence[Line]) -> tuple[float, int]:
    """The share of the steps on one side that are drawn solid there, and how many they are."""
    got = []
    for t in s.treads:
        n = math.dist(*t)
        v = (t[1][0] - t[0][0]) / n, (t[1][1] - t[0][1]) / n
        at = sorted({0.0, n, *(math.dist(t[0], p) for e in pairwise((*ring, ring[0])) if (p := g.crossing_point(t, e)))})
        for lo, hi in pairwise(at):
            m = t[0][0] + v[0] * (lo + hi) / 2, t[0][1] + v[1] * (lo + hi) / 2
            if hi - lo >= PART_M and (g.point_in(m, [list(ring)]) or _on_edge(m, ring)):
                got.append(any(b - a >= WHOLE * (hi - lo) for a, b in _pieces(t, v, lo, hi, solid)))
    return (sum(got) / len(got) if got else 0.0), len(got)


def _on_edge(p: Pt, ring: Sequence[Pt]) -> bool:
    """The first and the last step are sides of the outline."""
    return any(g.distance_to_segment(p, e) <= OFF_M for e in pairwise((*ring, ring[0])))


def _pieces(t: Line, v: Pt, lo: float, hi: float, solid: Sequence[Line]) -> list[tuple[float, float]]:
    out = []
    for d in solid:
        ends = [g.sub(p, t[0]) for p in d]
        if all(abs(g.cross(v, e)) <= OFF_M for e in ends):
            a, b = sorted(g.dot(v, e) for e in ends)
            out.append((max(a, lo), min(b, hi)))
    return out


def _climbs(s: Stair, ring: Sequence[Pt], line: Line, solid: Sequence[Line], words: Sequence[Word]) -> bool:
    """Three numbers in turn rise to the break line, or the arrow's head is at its end next to it; and nothing says "down"."""
    end = _place(s, g.midpoint(*line))
    here = [w for w in words if g.point_in(w.at, [list(ring)])]
    if any(w.text.strip(".").upper() in ("DN", "DOWN") for w in words if g.point_in(w.at, [list(s.outline)])):
        return False
    at = {int(w.text): abs(_place(s, w.at) - end) for w in here if w.text.strip().isdecimal() and len(w.text.strip()) <= 2}
    if any(0.5 <= at[n] - at[n + 1] <= 1.5 and 0.5 <= at[n + 1] - at[n + 2] <= 1.5 for n in at if {n + 1, n + 2} <= set(at)):
        return True
    if any(0.5 <= at[n + 1] - at[n] <= 1.5 for n in at if n + 1 in at):
        return False                                          # they rise the other way: it comes up here
    near = [d for d in solid if any(g.point_in(p, [list(ring)]) for p in d)]
    return any(g.point_in(tip, [list(ring)]) and _head(shaft, tip, back, near) and abs(_place(s, tip) - end) < abs(_place(s, back) - end) for shaft in near if _crosses(shaft, s) >= 2 for tip, back in (shaft, shaft[::-1]))


def _crosses(d: Line, s: Stair) -> int:
    return sum(bool(g.crossing_point(d, t)) and g.angle_between_deg(d, t) >= 55 for t in s.treads)


def _head(shaft: Line, tip: Pt, back: Pt, near: Sequence[Line]) -> bool:
    """Two short lines start at the tip and run back, one on each side of the shaft."""
    v, sides = g.sub(back, tip), set()
    for d in near:
        for p, q in (d, d[::-1]):
            if math.dist(p, tip) <= 0.02 and BARB_M[0] <= math.dist(p, q) <= BARB_M[1]:
                u = g.sub(q, p)
                if BARB_DEG[0] <= math.degrees(math.atan2(abs(g.cross(v, u)), g.dot(v, u))) <= BARB_DEG[1]:
                    sides.add(g.cross(v, u) > 0)
    return len(sides) == 2


__all__ = ["UpTo", "up_to_cut"]
