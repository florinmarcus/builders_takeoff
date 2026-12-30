"""A wall's two faces measured on the page's drawn lines, each face on one line, stretch by stretch. Plain geometry in paper mm,
no drawing file and no AI (design: architecture/design/bim-reader-job.md, "Faces on one drawn line").
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import PARALLEL_DEG, STEADY_M, THICK_INSIDE_M, TYPE_THICK_M

FACE_MM = 1.2                 # a rough face snaps to a drawn line this close on paper
PLASTER_MM = 0.7              # a found strip's face moves out to a line drawn along it this close: its plaster
END_MM = 1.6                  # a line starts where another stops when this close along the run
ALONG_DEG = 1.5               # a drawn line that runs along a rough face, at most this far out of its direction
GRAIN_MM = 0.1                # a rough face is given to this grain, so a short one may be turned by it
ONE_LINE_MM = 0.02            # pieces are one drawn line when both their ends lie this close to it
DOT_MM = 0.001                # a drawn piece shorter than this is a dot, with no direction
THIN_MM = 0.6                 # two faces closer than this are not a wall's
COVER = 0.05                  # a line covers at least this part of a rough face, which may be nearly all door
PLASTER_COVER = 0.4
# A stub up to TYPE_THICK_M nearer than a line that covers much more is not the face.
# A face steps by more than STEADY_M (less is no step) and at most TYPE_THICK_M, one drawn line: more is a pier or another wall.
MOST = 0.5                    # "much more": more than twice as much; past a step, more than half of what is left


@dataclass(frozen=True)
class _Drawn:
    """One drawn line beside a face, seen along it: where it covers the face, and its offset (t = at + lean * s)."""
    spans: tuple[tuple[float, float], ...]
    at: float
    lean: float

    def t(self, s: float) -> float:
        return self.at + self.lean * s

    @property
    def cover(self) -> float:
        return self.between(-math.inf, math.inf)

    def between(self, s0: float, s1: float) -> float:
        return sum(max(0.0, min(b, s1) - max(a, s0)) for a, b in self.spans)

    def beside(self, longest: _Drawn, n: float) -> _Drawn:
        """The lines of one wall are parallel: a line drawn along a part of it takes the longest one's direction, when that
        moves none of its own ends by more than the drawing's grain. So a short line, run on, does not lean.
        One drawn from end to end of the face (`n` long) is not run on: it keeps its own direction (W1.373)."""
        s0, s1 = self.spans[0][0], self.spans[-1][1]
        if (s0 <= END_MM and n - s1 <= END_MM) or abs(longest.lean - self.lean) * (s1 - s0) / 2 > ONE_LINE_MM:
            return self
        return _Drawn(self.spans, self.t((s0 + s1) / 2) - longest.lean * (s0 + s1) / 2, longest.lean)

    def turned(self, n: float) -> _Drawn:
        """Seen from the other end of the run."""
        return _Drawn(tuple((n - b, n - a) for a, b in reversed(self.spans)), self.t(n), -self.lean)


class _Run:
    """A rough face as an axis: s along it, t to its left."""

    def __init__(self, face: Line):
        d, self.n, self.at = g.sub(face[1], face[0]), g.length(face), face[0]
        self.u = (d[0] / self.n, d[1] / self.n)

    def seen(self, p: Pt) -> Pt:
        q = g.sub(p, self.at)
        return g.dot(q, self.u), g.cross(self.u, q)

    def on(self, s: float, t: float) -> Pt:
        return (self.at[0] + self.u[0] * s - self.u[1] * t, self.at[1] + self.u[1] * s + self.u[0] * t)

    def line(self, d: _Drawn) -> Line:
        return self.on(0.0, d.t(0.0)), self.on(self.n, d.t(self.n))


def faces(face_a: Line, face_b: Line, drawn: Sequence[Line], scale: float) -> list[tuple[Line, Line]]:
    """The rough wall as measured walls end to end, one for each stretch between steps; empty when a face has no drawn line.
    The two rough faces run the same way."""
    runs = [_Run(face_a), _Run(face_b)]
    parts = []
    for run, other in zip(runs, (face_b, face_a), strict=True):
        found = _stretches(run, other, drawn, 1000 / scale)
        if not found:
            return []
        parts.append(found)
    # the second face's cuts, in the first one's run
    cuts_b = [runs[0].seen(runs[1].on(s, 0.0))[0] for s, _ in parts[1][1:]]
    cuts: list[float] = []
    for c in sorted([s for s, _ in parts[0][1:]] + cuts_b):
        if END_MM < c < runs[0].n - END_MM and (not cuts or c - cuts[-1] > END_MM):   # the other face may run on past this one
            cuts.append(c)
    stops = [0.0, *cuts, runs[0].n]
    out = []
    for i, (s0, s1) in enumerate(pairwise(stops)):
        mid = (s0 + s1) / 2
        la = runs[0].line(_at(parts[0], mid))
        lb = runs[1].line(_at(parts[1], runs[1].seen(runs[0].on(mid, 0.0))[0]))
        ends = []
        for k, s, last in ((0, s0, i == 0), (1, s1, i == len(stops) - 2)):
            pa = foot(face_a[k] if last else runs[0].on(s, 0.0), la)
            ends.append((pa, foot(face_b[k] if last else pa, lb)))
        out.append(((ends[0][0], ends[1][0]), (ends[0][1], ends[1][1])))
    return out


def one_line(face: Line, other: Line, drawn: Sequence[Line], scale: float) -> Line | None:
    """One rough face alone, on the one drawn line along it from end to end; none when there is no line, or when it steps."""
    run = _Run(face)
    found = _stretches(run, other, drawn, 1000 / scale)
    return run.line(found[0][1]) if len(found) == 1 else None


def moved_out(face: Line, other: Line, drawn: Sequence[Line], scale: float) -> Line:
    """A found strip's face, moved out to the plaster line drawn along it; the face itself when there is none. A line that runs on past
    both ends of the wall, by more than any wall is thick, is no plaster: a site's boundary, say (W1.379)."""
    run = _Run(face)
    out = -1.0 if run.seen(other[0])[1] > 0 else 1.0
    mid, same = run.n / 2, STEADY_M * 1000 / scale              # pieces that close are one place, as for a steady thickness
    lines = [d for d in _lines(run, drawn, PLASTER_MM) if out * d.t(mid) > same]
    if lines:
        along = _along(run, drawn)
        start, stop = _wall_line(run, along)
        through = THICK_INSIDE_M[1] * 1000 / scale              # a face runs on through a wall that crosses its end, however thick
        lines = [d for d in lines if not ((ends := _run_on(d, along))[0] < start - through and ends[1] > stop + through)]
    places = [[d for d in lines if 0 <= out * (d.t(mid) - e.t(mid)) <= same] for e in lines]     # from e outwards
    places = [p for p in places if _union(s for d in p for s in d.spans) >= PLASTER_COVER * run.n]
    if not places:
        return face
    place = max(places, key=lambda p: out * sum(d.t(mid) * d.cover for d in p) / sum(d.cover for d in p))
    line = run.line(max(place, key=lambda d: d.cover))
    return foot(face[0], line), foot(face[1], line)


def foot(p: Pt, line: Line) -> Pt:
    d = g.sub(line[1], line[0])
    k = g.dot(g.sub(p, line[0]), d) / g.dot(d, d)
    return (line[0][0] + d[0] * k, line[0][1] + d[1] * k)


def _along(run: _Run, drawn: Sequence[Line]) -> list[tuple[Pt, Pt]]:
    """Every line of the page that runs the way the face runs, however far off, seen along the face."""
    seen = (sorted((run.seen(p), run.seen(q))) for p, q in drawn)
    return [(p, q) for p, q in seen if q[0] - p[0] > DOT_MM and math.degrees(math.atan2(abs(q[1] - p[1]), q[0] - p[0])) <= ALONG_DEG]


def _wall_line(run: _Run, along: Sequence[tuple[Pt, Pt]]) -> tuple[float, float]:
    """From where to where the wall's own line is drawn, over its openings."""
    mine = [(p[0], q[0]) for p, q in along if max(abs(p[1]), abs(q[1])) <= ONE_LINE_MM]
    return min([0.0, *(a for a, _ in mine)]), max([run.n, *(b for _, b in mine)])


def _run_on(line: _Drawn, along: Sequence[tuple[Pt, Pt]]) -> tuple[float, float]:
    """From where to where a line is drawn, with all that goes on from its ends, end to end."""
    lo, hi = line.spans[0][0], line.spans[-1][1]
    mine = [(p, q) for p, q in along if q[0] >= lo and p[0] <= hi and max(abs(p[1] - line.t(p[0])), abs(q[1] - line.t(q[0]))) <= ONE_LINE_MM]
    if not mine:
        return lo, hi
    first, last, moved = min(p for p, _ in mine), max(q for _, q in mine), True
    while moved:
        moved = False
        for p, q in along:
            if q[0] > last[0] and math.dist(p, last) <= ONE_LINE_MM:
                last, moved = q, True
            if p[0] < first[0] and math.dist(q, first) <= ONE_LINE_MM:
                first, moved = p, True
    return first[0], last[0]


def _at(parts: list[tuple[float, _Drawn]], s: float) -> _Drawn:
    return [d for start, d in parts if start <= s or start == parts[0][0]][-1]


def _stretches(run: _Run, other: Line, drawn: Sequence[Line], mm: float) -> list[tuple[float, _Drawn]]:
    """`mm`: a metre on paper. The face's drawn line, and past each end of it the line it steps to: (where it starts, the line) along the run."""
    lines = _lines(run, drawn, 2 * FACE_MM)
    mid = run.n / 2
    near = [d for d in lines if abs(d.t(mid)) <= FACE_MM and d.cover >= COVER * run.n
            and g.distance_to_line(other[0], run.line(d)) > THIN_MM]
    if not near:
        return []
    first = abs(min(near, key=lambda d: abs(d.t(mid))).t(mid))
    beside = [d for d in near if abs(d.t(mid)) <= first + TYPE_THICK_M * mm]
    most = max(d.cover for d in beside)
    face = min((d for d in beside if d.cover >= MOST * most), key=lambda d: abs(d.t(mid)))
    out = -1.0 if run.seen(other[0])[1] > 0 else 1.0
    before, start = [], 0.0
    for stop, d in reversed(_steps(face.turned(run.n), [d.turned(run.n) for d in lines], out, run.n, mm)):
        before.append((start, d.turned(run.n)))
        start = run.n - stop
    return [*before, (start, face), *_steps(face, lines, out, run.n, mm)]


def _steps(face: _Drawn, lines: list[_Drawn], out: float, n: float, mm: float) -> list[tuple[float, _Drawn]]:
    """The lines the face steps to, going on along the run. The next one starts where the face stops for good, does not run
    beside it, covers most of what is left, and is the outermost that does. Each with the place of the step."""
    steps: list[tuple[float, _Drawn]] = []
    start = face.spans[0][0]
    while n - (stop := face.spans[-1][1]) > END_MM:
        following = [d for d in lines if any(abs(a - stop) <= END_MM for a, _ in d.spans)
                     and d.between(start, stop) <= END_MM and d.between(stop, n) > MOST * (n - stop)
                     and STEADY_M * mm < abs(d.t(stop) - face.t(stop)) <= TYPE_THICK_M * mm]
        if not following:
            break
        face, start = max(following, key=lambda d: out * d.t(stop)), stop
        steps.append((stop, face))
    return steps


def _lines(run: _Run, drawn: Sequence[Line], reach: float) -> list[_Drawn]:
    """The drawn lines along the run, each put together from its pieces: longest piece first, then the nearest that fits."""
    pieces = set()
    for p, q in drawn:
        (s0, t0), (s1, t1) = sorted((run.seen(p), run.seen(q)))
        if s1 <= 0 or s0 >= run.n or s1 - s0 <= DOT_MM:
            continue
        lean = (t1 - t0) / (s1 - s0)
        a, b = max(s0, 0.0), min(s1, run.n)
        if math.degrees(math.atan(abs(lean))) > ALONG_DEG or _crosses(lean, b - a):
            continue
        if abs(t0 + lean * ((a + b) / 2 - s0)) <= reach:
            pieces.add(tuple(round(v, 4) for v in (s0, t0, s1, t1)))
    pool, out = sorted(pieces, key=lambda p: (p[0] - p[2], p)), []
    while pool:
        mine = [pool.pop(0)]
        at, lean = _fit(mine)
        while True:
            fits = [p for p in pool if abs(p[1] - at - lean * p[0]) <= ONE_LINE_MM and abs(p[3] - at - lean * p[2]) <= ONE_LINE_MM]
            if not fits:
                break
            lo, hi = min(p[0] for p in mine), max(p[2] for p in mine)
            near = min(fits, key=lambda p: (max(p[0] - hi, lo - p[2], 0.0), p[0] - p[2], p))
            mine.append(near)
            pool.remove(near)
            at, lean = _fit(mine)
        spans: list[tuple[float, float]] = []
        for s0, _, s1, _ in sorted(mine):
            a, b = max(s0, 0.0), min(s1, run.n)
            if spans and a <= spans[-1][1]:
                spans[-1] = (spans[-1][0], max(spans[-1][1], b))
            else:
                spans.append((a, b))
        if not _crosses(lean, spans[-1][1] - spans[0][0]):
            out.append(_Drawn(tuple(spans), at, lean))
    longest = max(out, key=lambda d: d.cover, default=None)
    return [d.beside(longest, run.n) for d in out] if longest else out


def _crosses(lean: float, along: float) -> bool:
    """A line that leaves the face's direction by more than the face's own grain can explain."""
    return math.degrees(math.atan(abs(lean))) > PARALLEL_DEG and abs(lean) * along > GRAIN_MM


def _union(spans: Iterable[tuple[float, float]]) -> float:
    total, end = 0.0, -math.inf
    for a, b in sorted(spans):
        total, end = total + max(0.0, b - max(a, end)), max(end, b)
    return total


def _fit(pieces: list[tuple[float, ...]]) -> tuple[float, float]:
    """The straight line through the pieces' ends, each counted by its piece's length: a stub does not turn a long face."""
    pts = [(s, t, p[2] - p[0]) for p in pieces for s, t in ((p[0], p[1]), (p[2], p[3]))]
    w = sum(k for _, _, k in pts)
    ms, mt = sum(s * k for s, _, k in pts) / w, sum(t * k for _, t, k in pts) / w
    lean = sum(k * (s - ms) * (t - mt) for s, t, k in pts) / sum(k * (s - ms) ** 2 for s, _, k in pts)
    return mt - lean * ms, lean
