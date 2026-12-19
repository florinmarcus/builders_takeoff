"""The resolver (L1 core, closed; design: architecture/design/bim-reader.md, "Today: the outline is given"): every
finder's candidates in as bands; for each side of the given outline, the band that is that side's wall. The core no
longer decides what the building is. Pure functions; values from tolerances.json.

Frame: metres on the sheet, origin its top-left corner, y up.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from bim.reader.candidates import WallCandidate
from bim.reader.tolerances import TOL

Pt = tuple[float, float]


@dataclass(frozen=True)
class Band:
    """One wall as the resolver sees it: direction u, normal w, faces at t0 < t1, extent s0..s1, and its evidence."""
    id: str
    u: Pt
    w: Pt
    t0: float
    t1: float
    s0: float
    s1: float
    finders: frozenset[str]
    candidates: tuple[str, ...]

    @property
    def thickness(self) -> float:
        return self.t1 - self.t0

    @property
    def length(self) -> float:
        return self.s1 - self.s0

    def at(self, s: float, t: float) -> Pt:
        return (self.u[0] * s + self.w[0] * t, self.u[1] * s + self.w[1] * t)

    def corners(self, grow: float = 0.0) -> list[Pt]:
        s0, s1, t0, t1 = self.s0 - grow, self.s1 + grow, self.t0 - grow, self.t1 + grow
        return [self.at(s0, t0), self.at(s1, t0), self.at(s1, t1), self.at(s0, t1)]


@dataclass(frozen=True)
class External:
    band: Band
    outer: float               # the t of its outer face
    inner: float


# ---- geometry ------------------------------------------------------------------------------------------------

def _angle(u: Pt) -> float:
    return math.degrees(math.atan2(u[1], u[0])) % 180.0


def _diff(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _canon(u: Pt) -> Pt:
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        return (-u[0], -u[1])
    return u


def _frame(points: list[Pt], u: Pt) -> tuple[Pt, Pt, float, float, float, float]:
    w = (-u[1], u[0])
    s = [p[0] * u[0] + p[1] * u[1] for p in points]
    t = [p[0] * w[0] + p[1] * w[1] for p in points]
    return u, w, min(s), max(s), min(t), max(t)


def _clip(subject: list[Pt], clip: list[Pt]) -> list[Pt]:
    """Sutherland-Hodgman: the part of convex `subject` inside convex `clip` (counter-clockwise)."""
    out = subject
    for a, b in zip(clip, clip[1:] + clip[:1]):
        if not out:
            break
        inp, out = out, []
        def side(p, a=a, b=b):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        for k, p in enumerate(inp):
            q = inp[k - 1]
            sp, sq = side(p), side(q)
            if sp >= 0:
                if sq < 0:
                    out.append(_cross(q, p, sq, sp))
                out.append(p)
            elif sq >= 0:
                out.append(_cross(q, p, sq, sp))
    return out


def _cross(q: Pt, p: Pt, sq: float, sp: float) -> Pt:
    k = sq / (sq - sp)
    return (q[0] + (p[0] - q[0]) * k, q[1] + (p[1] - q[1]) * k)


def _area(poly: list[Pt]) -> float:
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))) / 2


def _ccw(poly: list[Pt]) -> list[Pt]:
    s = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))
    return poly if s >= 0 else list(reversed(poly))


def _to_m(p: Pt, scale: int) -> Pt:
    return (p[0] * scale / 1000.0, -p[1] * scale / 1000.0)


def bands_of(cands: list[WallCandidate], scale: int) -> list[Band]:
    """Merge candidates whose two face lines agree into one band; a near-square one joins every band it fits, in
    either direction (a corner piece belongs to both walls)."""
    clear, unsure = [], []
    for c in cands:
        pts = [_to_m(p, scale) for p in (*c.face_a, *c.face_b)]
        d = (pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
        n = math.hypot(*d)
        if n < 1e-9:
            continue
        u = _canon((d[0] / n, d[1] / n))
        f = _frame(pts, u)
        long, thick = f[3] - f[2], f[5] - f[4]
        (clear if thick <= 0 or long / thick >= TOL["clear_dir"] else unsure).append((c, pts, u))
    raw: list[list] = []          # [u, w, t0, t1, s0, s1, finders, ids]

    def fits(b, f) -> bool:
        return (_diff(_angle(f[0]), _angle(b[0])) <= TOL["parallel_deg"]
                and abs(f[4] - b[2]) <= TOL["same_line_m"] and abs(f[5] - b[3]) <= TOL["same_line_m"])

    def add(c, f, hit):
        if hit is None:
            raw.append([f[0], f[1], f[4], f[5], f[2], f[3], {c.finder}, [c.id]])
        else:
            b = raw[hit]
            b[4], b[5] = min(b[4], f[2]), max(b[5], f[3])
            b[6].add(c.finder)
            b[7].append(c.id)

    key = lambda x: (round(_angle(x[2]), 3), round(min(p[0] for p in x[1]), 6), round(min(p[1] for p in x[1]), 6))
    for c, pts, u in sorted(clear, key=key):
        f = _frame(pts, u)
        add(c, f, next((i for i, b in enumerate(raw) if fits(b, f)), None))
    for c, pts, u in sorted(unsure, key=key):
        hits = 0
        for d in (u, _canon((-u[1], u[0]))):          # a corner piece belongs to both walls that meet there
            f = _frame(pts, d)
            for i in [i for i, b in enumerate(raw) if fits(b, f)]:
                add(c, f, i)
                hits += 1
        if not hits:
            add(c, _frame(pts, u), None)
    return [Band(f"B{i + 1}", b[0], b[1], b[2], b[3], b[4], b[5], frozenset(b[6]), tuple(b[7]))
            for i, b in enumerate(raw)]


# ---- the walls on the given outline ----------------------------------------------------------------------------

def _signed_area(points: list[Pt]) -> float:
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(points, points[1:] + points[:1])) / 2


def walls_on_outline(sides: list[tuple[Pt, Pt]], bands: list[Band]) -> list[External | None]:
    """For each side of the given outline (in order round the building), the band that is its wall: parallel to the
    side, one face on the side's line (within `outline_on_m`), its body inside the building, overlapping the side;
    of those, the one whose inner face runs along most of the side (an inner face only across an opening covers
    less); a tie: the thicker, then the lower id. None: no band on that side."""
    inward = 1.0 if _signed_area([a for a, _ in sides]) >= 0 else -1.0       # counter-clockwise: inside is on the left
    on, par = TOL["outline_on_m"], math.cos(math.radians(TOL["parallel_deg"]))
    out: list[External | None] = []
    for a, b in sides:
        n = math.dist(a, b)
        if n < 1e-9:
            out.append(None)
            continue
        d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        left = (-d[1] * inward, d[0] * inward)                                   # the side's inward normal
        best = None
        for band in bands:
            if abs(d[0] * band.u[0] + d[1] * band.u[1]) < par:
                continue
            ta, tb = (p[0] * band.w[0] + p[1] * band.w[1] for p in (a, b))
            t = (ta + tb) / 2
            if abs(band.t0 - t) <= on:
                outer, inner = band.t0, band.t1
            elif abs(band.t1 - t) <= on:
                outer, inner = band.t1, band.t0
            else:
                continue
            if (inner - outer) * (band.w[0] * left[0] + band.w[1] * left[1]) <= 0:
                continue                                                          # its body lies outside
            sa, sb = sorted(p[0] * band.u[0] + p[1] * band.u[1] for p in (a, b))
            cover = min(sb, band.s1) - max(sa, band.s0)
            if cover <= 0:
                continue
            key = (round(cover, 6), round(band.thickness, 6), -int(band.id[1:]))
            if best is None or key > best[0]:
                best = (key, External(band, outer, inner))
        out.append(best[1] if best else None)
    return out
