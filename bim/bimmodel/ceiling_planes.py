"""The planes of a room's sloping ceiling: how high each part is at a place, and which part is over it (design: architecture/design/bim-model-ceiling.md).

Plain geometry on the roof's own parts, metres; a height is above the room's floor. A part with a height or a pitch missing has none.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import UNANSWERED, Basis, Line, Pt, Value
from bim.bimmodel.roof_elements import HeightAt, RoofPart, RoofPartIn
from bim.bimmodel.roof_rules import fall

APART_M = 0.3               # two heights that give a pitch are at least this far apart down the slope
BESIDE_M = 0.01             # how far to one side of a line to look for the part there
GAP_M = 0.03                # two parts, or a part and a wall, with no more than this between them are side by side


def with_pitch(p: RoofPartIn) -> RoofPartIn:
    """The slope with the pitch its heights give, when it came with none. Sure heights first; the two farthest apart. Raises nothing:
    `plane-heights` has seen that there are two."""
    if p.kind != "slope" or p.pitch is not None:
        return p
    pair = _farthest(p, [h for h in p.heights if h.height.basis not in UNANSWERED]) or _farthest(p, p.heights)
    if pair is None:
        return p
    run, a, b = pair
    weak = weakest([a.height, b.height])
    if weak is Basis.MISSING:
        return replace(p, pitch=Value(None, Basis.MISSING, question_of([a.height, b.height], weak)))
    pitch = math.degrees(math.atan((a.height.number - b.height.number) / run))
    return replace(p, pitch=Value(pitch, weak or Basis.CALCULATED, question_of([a.height, b.height], weak)))


def _farthest(p: RoofPartIn, heights: Sequence[HeightAt]) -> tuple[float, HeightAt, HeightAt] | None:
    """Two heights, the upper line first, and how far down the slope the one is from the other."""
    f = fall(p)
    down = sorted(heights, key=lambda h: g.dot(g.midpoint(*h.line), f)) if f else []
    if len(down) < 2:
        return None
    run = g.dot(g.sub(g.midpoint(*down[-1].line), g.midpoint(*down[0].line)), f)
    return (run, down[0], down[-1]) if run >= APART_M else None


def weakest(values: Sequence[Value]) -> Basis | None:
    return next((b for b in (Basis.MISSING, Basis.ASSUMED, Basis.BY_EYE, Basis.SAID) if any(v.basis is b for v in values)), None)


def question_of(values: Sequence[Value], basis: Basis | None) -> str | None:
    return next((v.question for v in values if v.basis is basis and v.question is not None), None)


def rests_on(p: RoofPartIn) -> list[Value]:
    """What the part's height at any place is worked out from: one height, a sure one before another, and a slope's pitch."""
    at = _known(p)
    return [*([at.height] if at else []), *([p.pitch] if p.pitch is not None else [])]


def _known(p: RoofPartIn) -> HeightAt | None:
    return min(p.heights, key=lambda h: (h.height.number is None, h.height.basis in UNANSWERED), default=None)


def height_at(p: RoofPartIn, at: Pt) -> float | None:
    """How high the part is at a place on plan. None: a height or the pitch is missing."""
    one = _known(p)
    if one is None or one.height.number is None or (p.kind == "slope" and (p.pitch is None or p.pitch.number is None)):
        return None
    if p.kind != "slope":
        return one.height.number
    return one.height.number - math.tan(math.radians(p.pitch.number)) * g.dot(g.sub(at, g.midpoint(*one.line)), fall(p))


def surfaces(parts: Sequence[RoofPart]) -> list[RoofPart]:
    """The parts a ceiling is made of: slopes and flats, not the dormers that carry some of them."""
    return [p for p in parts if p.kind in ("slope", "flat")]


def _off(p: RoofPart, at: Pt) -> float:
    return min(g.distance_to_segment(at, (s.start, s.end)) for s in p.sides)


def part_at(parts: Sequence[RoofPart], at: Pt, on: str | None, within: float) -> RoofPart | None:
    """The slope or flat over a place, of the ceiling itself (`on` none) or of one dormer. In a gap the cover check lets by, the nearest one, if it is
    no farther than `within`: a gap never gives a place to another ceiling, or to none."""
    own = [p for p in surfaces(parts) if p.on == on]
    if hit := next((p for p in own if g.point_in(at, [p.points])), None):
        return hit
    off, near = min(((_off(p, at), i) for i, p in enumerate(own)), default=(math.inf, None))
    return own[near] if near is not None and off <= within else None


def reach(question: str | None) -> float:
    """How far off the nearest part may be. A ceiling closed with no question is covered, but for small gaps: any distance. One closed in doubt may have a
    large part unread, and no plane runs on into it."""
    return math.inf if question is None else GAP_M


def seen_in(room: Sequence[Sequence[Pt]], parts: Sequence[RoofPart], within: float):
    """What one sees looking up at a place in the room: a dormer's own ceiling where there is a dormer, also one
    drawn a little short of the wall. None outside the room, and where no part is
    held `within` that distance."""
    def seen(at: Pt) -> RoofPart | None:
        if not g.point_in(at, room):
            return None
        dormer = next((d for d in parts if d.kind == "dormer" and (g.point_in(at, [d.points]) or _off(d, at) <= GAP_M)), None)
        return part_at(parts, at, dormer.id if dormer else None, within)
    return seen


@dataclass(frozen=True)
class Stretch:
    """A piece of a line that lies under one part (`left`), with one part (`right`) across it; none where there is nothing."""
    start: Pt
    end: Pt
    left: RoofPart | None
    right: RoofPart | None

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)


def stretches(line: Line, parts: Sequence[RoofPart], left, right) -> list[Stretch]:
    """The line cut where the part beside it changes. `left` and `right` say which part is at a place just off the line on that side."""
    n = g.length(line)
    if n < 1e-6:
        return []
    d = (g.sub(line[1], line[0])[0] / n, g.sub(line[1], line[0])[1] / n)
    ts = {0.0, n}
    for p in parts:
        for s in p.sides:
            m = math.dist(s.start, s.end)
            e = (g.sub(s.end, s.start)[0] / m * GAP_M, g.sub(s.end, s.start)[1] / m * GAP_M)
            hit = g.crossing_point(line, (g.sub(s.start, e), (s.end[0] + e[0], s.end[1] + e[1])))
            for q in (hit, s.start, s.end):
                if q is not None and g.distance_to_line(q, line) <= GAP_M:
                    ts.add(min(n, max(0.0, g.dot(g.sub(q, line[0]), d))))
    out: list[Stretch] = []
    for a, b in pairwise(sorted(ts)):
        if b - a < 1e-6:
            continue
        x, y = line[0][0] + d[0] * (a + b) / 2, line[0][1] + d[1] * (a + b) / 2
        l_, r_ = left((x - d[1] * BESIDE_M, y + d[0] * BESIDE_M)), right((x + d[1] * BESIDE_M, y - d[0] * BESIDE_M))
        start, end = ((line[0][0] + d[0] * t, line[0][1] + d[1] * t) for t in (a, b))
        if out and out[-1].left is l_ and out[-1].right is r_:
            out[-1] = replace(out[-1], end=end)
        else:
            out.append(Stretch(start, end, l_, r_))
    return out


def nothing(_: Pt) -> None:
    return None


def over_zero(a: float, b: float, run: float) -> float:
    """The area between a straight line from `a` to `b` over `run` and nought, where it is above nought."""
    if a <= 0 and b <= 0:
        return 0.0
    if a >= 0 and b >= 0:
        return (a + b) / 2 * run
    top = max(a, b)
    return top * top / abs(a - b) / 2 * run
