"""The score: our BIM model's walls against the original's, wall by wall (full circle, step 1).

Rules frozen 17 Dec 2026 before the first run (architecture/design/bim.md, "The score"); any change needs Florin's
yes, one change at a time. Plain code, standard library only, no AI.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

Pt = tuple[float, float]
PARALLEL_DEG = 5.0
APART_M = 0.300
OVERLAP_SHARE = 0.5
BANDS = ((0.10, "within 10%"), (0.25, "within 25%"), (0.50, "within 50%"))
OVER = "over 50%"
EPS = 1e-9


@dataclass(frozen=True)
class Axis:
    """One wall as the score sees it: its axis (metres, the original's plan frame) and thickness."""
    id: str
    start: Pt
    end: Pt
    thickness: float

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)


@dataclass(frozen=True)
class Pair:
    ours: str
    original: str
    length_ours: float
    length_original: float
    length_band: str
    thickness_ours: float
    thickness_original: float
    thickness_band: str

    @property
    def measured_wrong(self) -> bool:
        return self.length_band != BANDS[0][1] or self.thickness_band != BANDS[0][1]


@dataclass(frozen=True)
class Score:
    pairs: list[Pair]
    missed: list[str]          # original walls with no pair: found wrong
    invented: list[str]        # our walls with no pair: found wrong

    @property
    def headline(self) -> dict[str, int]:
        return {"original": len(self.pairs) + len(self.missed), "paired": len(self.pairs),
                "within_10": sum(not p.measured_wrong for p in self.pairs), "missed": len(self.missed),
                "invented": len(self.invented), "measured_wrong": sum(p.measured_wrong for p in self.pairs)}


def band(ours: float, original: float) -> str:
    """By number (design: bim.md, "The score"): abs(ours - original) / original."""
    off = abs(ours - original) / original
    return next((name for limit, name in BANDS if off <= limit + EPS), OVER)


# ---- the original's walls ------------------------------------------------------------------------------------

def _min_rect(poly: list[Pt]) -> tuple[Pt, float, float, float, float]:
    """(u, s0, s1, t0, t1): the minimum rectangle around poly, u along its long side, t along u turned left."""
    best = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        n = math.dist(a, b)
        if n < 1e-12:
            continue
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        s = [p[0] * u[0] + p[1] * u[1] for p in poly]
        t = [-p[0] * u[1] + p[1] * u[0] for p in poly]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best[0] - 1e-12:
            best = (area, u, min(s), max(s), min(t), max(t))
    _, u, s0, s1, t0, t1 = best
    if s1 - s0 < t1 - t0:                      # the other side is the long one: turn u left by 90 degrees
        u, s0, s1, t0, t1 = (-u[1], u[0]), t0, t1, -s1, -s0
    return u, s0, s1, t0, t1


def _meet(a: Axis, b: Axis) -> Pt | None:
    d = (a.end[0] - a.start[0], a.end[1] - a.start[1])
    e = (b.end[0] - b.start[0], b.end[1] - b.start[1])
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-12:
        return None
    k = ((b.start[0] - a.start[0]) * e[1] - (b.start[1] - a.start[1]) * e[0]) / den
    return (a.start[0] + d[0] * k, a.start[1] + d[1] * k)


def original_axes(walls: list[tuple[str, list[Pt]]]) -> list[Axis]:
    """The original's walls (id, outline seen from above): axis = the long midline of the minimum rectangle,
    thickness = its short side; then each axis runs between the points where it meets its two neighbours' axes
    (walls in order round the centre of all outlines): the joined-centreline length."""
    raw = []
    for wid, poly in walls:
        u, s0, s1, t0, t1 = _min_rect(list(poly))
        tm = (t0 + t1) / 2
        at = lambda s, u=u, tm=tm: (u[0] * s - u[1] * tm, u[1] * s + u[0] * tm)
        raw.append(Axis(wid, at(s0), at(s1), t1 - t0))
    if len(raw) < 3:
        return raw
    pts = [p for _, poly in walls for p in poly]
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    ring = sorted(raw, key=lambda a: math.atan2((a.start[1] + a.end[1]) / 2 - cy, (a.start[0] + a.end[0]) / 2 - cx))
    out = {}
    for k, a in enumerate(ring):
        before, after = _meet(a, ring[k - 1]), _meet(a, ring[(k + 1) % len(ring)])
        ends = [a.start, a.end]
        if before is not None:
            near = min(range(2), key=lambda i: math.dist(ends[i], before))
            ends[near] = before
        if after is not None:
            near = min(range(2), key=lambda i: math.dist(ends[i], after))
            ends[near] = after
        out[a.id] = Axis(a.id, ends[0], ends[1], a.thickness)
    return [out[a.id] for a in raw]


def our_axes(walls, shift: Pt) -> list[Axis]:
    """Our accepted walls (`bim.bimmodel.Wall`) moved into the original's frame by `shift` (metres)."""
    mv = lambda p: (p[0] + shift[0], p[1] + shift[1])
    return [Axis(w.id, mv(w.start), mv(w.end), w.thickness) for w in walls]


# ---- pairing -------------------------------------------------------------------------------------------------

def _angle(a: Axis) -> float:
    return math.degrees(math.atan2(a.end[1] - a.start[1], a.end[0] - a.start[0])) % 180.0


def _fit(o: Axis, r: Axis) -> float | None:
    """The distance between the axis lines when o and r may pair (parallel, close, overlapping), else None."""
    d = abs(_angle(o) - _angle(r)) % 180.0
    if min(d, 180.0 - d) > PARALLEL_DEG + EPS:
        return None
    u = ((r.end[0] - r.start[0]) / r.length, (r.end[1] - r.start[1]) / r.length)
    mid = ((o.start[0] + o.end[0]) / 2 - r.start[0], (o.start[1] + o.end[1]) / 2 - r.start[1])
    apart = abs(mid[0] * u[1] - mid[1] * u[0])
    if apart > APART_M + EPS:
        return None
    s = sorted((p[0] - r.start[0]) * u[0] + (p[1] - r.start[1]) * u[1] for p in (o.start, o.end))
    overlap = min(s[1], r.length) - max(s[0], 0.0)
    if overlap < OVERLAP_SHARE * min(o.length, r.length) - EPS:
        return None
    return apart


def score(ours: list[Axis], original: list[Axis]) -> Score:
    """Pair one to one, the closest pairs first (by axis distance, then ids); band each pair; list the misses."""
    fits = sorted((f, o.id, r.id) for o in ours for r in original if (f := _fit(o, r)) is not None)
    by_o, by_r = {a.id: a for a in ours}, {a.id: a for a in original}
    used_o, used_r, pairs = set(), set(), []
    for _, oid, rid in fits:
        if oid in used_o or rid in used_r:
            continue
        used_o.add(oid)
        used_r.add(rid)
        o, r = by_o[oid], by_r[rid]
        pairs.append(Pair(oid, rid, o.length, r.length, band(o.length, r.length), o.thickness, r.thickness,
                          band(o.thickness, r.thickness)))
    pairs.sort(key=lambda p: [a.id for a in original].index(p.original))
    return Score(pairs, [a.id for a in original if a.id not in used_r], [a.id for a in ours if a.id not in used_o])
