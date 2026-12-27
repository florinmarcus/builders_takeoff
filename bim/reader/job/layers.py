"""An outside wall drawn as several layers side by side, made one wall from the strips code found. Plain geometry in metres, no drawing and
no AI (design: architecture/design/bim-reader-job.md, "One wall of several layers").
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import JOIN_M, PARALLEL_DEG, THICK_M, TYPE_THICK_M
from bim.reader.job.settle import SHARE, Settled, Strip, settle

GAP_M = 0.160                 # the widest space between two layers (bim-reader.md, "leaf pairing")
ALONG = 0.8                   # two layers stand side by side along at least this part of the shorter one; of the longer one too, to be one wall
THICKEST_M = THICK_M[1]       # all the layers together: the most the BIM model takes for a new outside wall

INSIDE = "an inside wall stands between them"
ACROSS = "they lie on each other in part, so they may be one layer read twice"
AWAY = "the AI traced the same wall on other lines"
PART = "they stand side by side along a part of the longer one only"
THICK = "together they are thicker than an outside wall may be"


@dataclass(frozen=True)
class Unclear:
    """Strips side by side that may be one wall."""
    strips: tuple[str, ...]
    why: str


@dataclass(frozen=True)
class Layered:
    """`walls`: each with the strips it is made of."""
    walls: tuple[tuple[Strip, tuple[str, ...]], ...]
    unclear: tuple[Unclear, ...]


@dataclass(frozen=True)
class Joined:
    """`settled`: the strips once the walls of `layers` stand among them; `refused`: walls whose own shape the BIM model does not take."""
    settled: Settled
    layers: Layered
    refused: tuple[tuple[Strip, tuple[str, ...]], ...]


@dataclass
class _Layer:
    """Strips on the same two lines: where they stand across the longest strip, and along it."""
    lo: float
    hi: float
    strips: list[Strip]
    spans: list[tuple[float, float]] = field(default_factory=list)

    @property
    def start(self) -> float:
        return min(a for a, _ in self.spans)

    @property
    def end(self) -> float:
        return max(b for _, b in self.spans)

    @property
    def cover(self) -> float:
        return _length(self.spans)


def layered(outside: Sequence[Strip], inside: Sequence[Strip]) -> Layered:
    """`outside`: the found strips the AI calls an outside wall; `inside`: those it calls an inside one."""
    left, walls, unclear = sorted(outside, key=lambda s: -g.length(s.face_a)), [], []
    while left:
        base = left[0]
        wall = _wall(base, left)
        ids = tuple(s.id for x in wall for s in x.strips)
        left = [s for s in left if s.id not in ids]
        lo, hi = min(x.lo for x in wall), max(x.hi for x in wall)
        if any(hi - lo <= x.hi - x.lo + TYPE_THICK_M for x in wall):
            continue                                          # one layer, or others inside it
        if any(x.lo > lo and x.hi < hi and _together(wall[0], x) > 0 and not any(x.lo >= y.lo and x.hi <= y.hi for y in wall) for x in _layers(base, inside)):
            unclear.append(Unclear(ids, INSIDE))
        elif any(_across(x, y) for x, y in combinations(wall, 2)):
            unclear.append(Unclear(ids, ACROSS))
        elif any(_together(wall[0], x) < ALONG * max(y.cover for y in wall) for x in wall):
            unclear.append(Unclear(ids, PART))
        elif hi - lo > THICKEST_M:
            unclear.append(Unclear(ids, THICK))
        else:
            first, last = min(wall, key=lambda x: x.lo), max(wall, key=lambda x: x.hi)
            s0, s1 = _end([x.start for x in wall], hi - lo), -_end([-x.end for x in wall], hi - lo)
            walls.append((Strip(f"J{len(walls) + 1}", _face(base, first, s0, s1, min), _face(base, last, s0, s1, max)), ids))
    return Layered(tuple(walls), tuple(unclear))


def _wall(base: Strip, strips: Sequence[Strip]) -> list[_Layer]:
    """The layers side by side with the base's own, over the unbroken stretch it stands in: where every layer stops, at a window, the wall is parted."""
    strips = _unbroken(base, _layers(base, strips))
    while True:
        layers = _layers(base, strips)
        wall = [next(x for x in layers if base in x.strips)]
        while near := [x for x in layers if x not in wall and _gap(wall, x) <= GAP_M and _together(wall[0], x) >= ALONG * min(wall[0].cover, x.cover)]:
            wall.append(near[0])
        strips = _unbroken(base, wall)
        if len(strips) == sum(len(x.strips) for x in wall):
            return wall


def _unbroken(base: Strip, layers: Sequence[_Layer]) -> list[Strip]:
    """The strips that stand in one run with the base, a join apart at most, none further across than the thickest wall."""
    seen = [(s, span) for x in layers if x.lo < THICKEST_M and x.hi > -THICKEST_M for s, span in zip(x.strips, x.spans, strict=True)]
    lo, hi = next(span for s, span in seen if s is base)
    while True:
        run = [(a, b) for _, (a, b) in seen if b >= lo - JOIN_M and a <= hi + JOIN_M]
        grown = min(a for a, _ in run), max(b for _, b in run)
        if grown == (lo, hi):
            break
        lo, hi = grown
    return [s for s, (a, b) in seen if a >= lo and b <= hi]


def join(layers: Layered, pieces: Sequence[Strip], traces: Sequence[Strip], fits: Callable[[Strip], bool]) -> Joined:
    """The pieces and the AI's traces settled as on a floor with no layers; then the walls of layers against that result, never the result against itself
    again: a second settling can move what the first one left. Joined is only a wall that has a layer the traces left standing by itself, more than a scrap
    in a corner; only such strips are asked about. No trace gives way: where the AI traced the whole wall, that stands; a trace that runs into a joined wall
    stops at it. A joined wall that would have to move on to a trace's lines by more than a drawn line is asked about, not moved. `fits`: the BIM model
    takes a wall by itself."""
    done = settle(pieces, traces)
    alone = {p.id.split("/")[0] for p in done.pieces if g.length(p.face_a) > THICKEST_M}
    said = Layered(tuple(w for w in layers.walls if alone & {*w[1]}), tuple(u for u in layers.unclear if alone & {*u.strips}))
    refused = tuple(x for x in said.walls if not fits(x[0]))
    said = replace(said, walls=tuple(x for x in said.walls if x not in refused))
    stand = {s.id for s in done.traces}
    while said.walls:
        tried = settle([*done.pieces, *(replace(t, kept=True) for t in done.traces)], [w for w, _ in said.walls])
        away = [(w, ids) for w, ids in said.walls if any(_moved(t, w) for t in tried.traces if t.id.split("/")[0] == w.id)]
        if not away:
            each = [settle(tried.traces, [t]) for t in done.traces]
            done = Settled(tuple(p for p in tried.pieces if p.id not in stand), (*(t for x in each for t in x.traces), *tried.traces),
                           tuple(dict.fromkeys(pair for x in (done, tried, *each) for pair in x.gave_way)))
            break
        said = Layered(tuple(x for x in said.walls if x not in away), (*said.unclear, *(Unclear(ids, AWAY) for _, ids in away)))
    return Joined(done, said, refused)


def _moved(part: Strip, wall: Strip) -> bool:
    return any(g.distance_to_line(p, f) > TYPE_THICK_M for now, f in ((part.face_a, wall.face_a), (part.face_b, wall.face_b)) for p in now)


def _across(x: _Layer, y: _Layer) -> bool:
    """More than half of the thinner one's thickness is shared, as for one wall read twice, and neither is inside the other."""
    shared = min(x.hi, y.hi) - max(x.lo, y.lo)
    apart = (x.lo - y.lo) * (x.hi - y.hi) > 0 and min(abs(x.lo - y.lo), abs(x.hi - y.hi)) > TYPE_THICK_M
    return apart and shared > SHARE * min(x.hi - x.lo, y.hi - y.lo) and _together(x, y) > 0


def _layers(base: Strip, strips: Sequence[Strip]) -> list[_Layer]:
    """The strips that run along the base, those on the same two lines as one layer."""
    out: list[_Layer] = []
    for s in strips:
        if g.angle_between_deg(base.face_a, s.face_a) > PARALLEL_DEG:
            continue
        ps = [_seen(base, p) for p in (*s.face_a, *s.face_b)]
        lo, hi = sorted((ps[0][1] + ps[1][1], ps[2][1] + ps[3][1]))
        span = min(p[0] for p in ps), max(p[0] for p in ps)
        home = next((x for x in out if abs(x.lo - lo / 2) <= TYPE_THICK_M and abs(x.hi - hi / 2) <= TYPE_THICK_M), None)
        if home is None:
            out.append(home := _Layer(lo / 2, hi / 2, []))
        home.strips.append(s)
        home.spans.append(span)
    return out


def _seen(base: Strip, p: Pt) -> Pt:
    """Along the base's face a, and across it."""
    d, n, q = g.sub(base.face_a[1], base.face_a[0]), g.length(base.face_a), g.sub(p, base.face_a[0])
    return g.dot(q, d) / n, g.cross(d, q) / n


def _gap(wall: Sequence[_Layer], x: _Layer) -> float:
    return max(0.0, min(y.lo for y in wall) - x.hi, x.lo - max(y.hi for y in wall))


def _together(x: _Layer, y: _Layer) -> float:
    return _length([(max(a, c), min(b, d)) for a, b in x.spans for c, d in y.spans if min(b, d) > max(a, c)])


def _length(spans: Sequence[tuple[float, float]]) -> float:
    total, at = 0.0, float("-inf")
    for a, b in sorted(spans):
        total, at = total + max(0.0, b - max(a, at)), max(at, b)
    return total


def _end(starts: Sequence[float], thick: float) -> float:
    """Where the wall starts: at the first layer where all start in one corner, else where the last one does."""
    return min(starts) if max(starts) - min(starts) <= thick else max(starts)


def _face(base: Strip, x: _Layer, s0: float, s1: float, side) -> Line:
    """The layer's outer line, on the longest of its strips, from s0 to s1 along the base."""
    s = max(x.strips, key=lambda s: g.length(s.face_a))
    line = side((s.face_a, s.face_b), key=lambda f: _seen(base, f[0])[1] + _seen(base, f[1])[1])
    p, q = sorted(line, key=lambda p: _seen(base, p)[0])
    (a, _), (b, _) = _seen(base, p), _seen(base, q)

    def at(t: float) -> Pt:
        k = (t - a) / (b - a)
        return p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k
    return at(s0), at(s1)


__all__ = ["ACROSS", "AWAY", "INSIDE", "PART", "THICK", "THICKEST_M", "Joined", "Layered", "Unclear", "join", "layered"]
