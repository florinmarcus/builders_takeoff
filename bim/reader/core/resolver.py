"""The resolver (L1 core, closed): every finder's candidates in, the external walls to offer out, in the order the outer ring is
walked (design: architecture/design/bim-reader.md, "Row 1 as built"). Pure functions; values from tolerances.json.

Frame: metres on the sheet, origin its top-left corner, y up.
"""
from __future__ import annotations

import math
from collections import deque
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


@dataclass
class Resolved:
    walk: list[External]       # in the order the outer ring is walked
    closed: bool               # the walk came back to its start
    rest: list[External]       # external walls the walk did not reach
    bands: int
    losers: list[dict]
    disagree: list[str]        # candidate ids of a tie: a question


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


def _seg_dist(a: Pt, b: Pt, c: Pt, d: Pt) -> float:
    def pt_seg(p, x, y):
        dx, dy = y[0] - x[0], y[1] - x[1]
        n2 = dx * dx + dy * dy
        t = 0.0 if n2 == 0 else max(0.0, min(1.0, ((p[0] - x[0]) * dx + (p[1] - x[1]) * dy) / n2))
        return math.dist(p, (x[0] + dx * t, x[1] + dy * t))
    return min(pt_seg(a, c, d), pt_seg(b, c, d), pt_seg(c, a, b), pt_seg(d, a, b))


def _poly_dist(p: list[Pt], q: list[Pt]) -> float:
    if _clip(_ccw(p), _ccw(q)):
        return 0.0
    return min(_seg_dist(a, b, c, d) for a, b in zip(p, p[1:] + p[:1]) for c, d in zip(q, q[1:] + q[:1]))


# ---- bands ---------------------------------------------------------------------------------------------------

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


def largest_group(bands: list[Band]) -> list[Band]:
    """Bands within group_m of each other are one group; the one with the most wall length is the building."""
    n = len(bands)
    parent = list(range(n))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    polys = [b.corners() for b in bands]
    for i in range(n):
        for j in range(i + 1, n):
            if root(i) != root(j) and _poly_dist(polys[i], polys[j]) <= TOL["group_m"]:
                parent[root(i)] = root(j)
    groups: dict[int, list[Band]] = {}
    for i, b in enumerate(bands):
        groups.setdefault(root(i), []).append(b)
    return max(groups.values(), key=lambda g: (sum(b.length for b in g), -min(int(b.id[1:]) for b in g)))


# ---- the outer ring --------------------------------------------------------------------------------------------

class Ring:
    """The outside of the union of the bands, on a grid: cells reached from the box's edge without crossing a band."""

    def __init__(self, bands: list[Band]):
        cell, grow, margin = TOL["ring_cell_m"], TOL["ring_grow_m"], TOL["ring_margin_m"]
        pts = [p for b in bands for p in b.corners()]
        self.x0, self.y0 = min(p[0] for p in pts) - margin, min(p[1] for p in pts) - margin
        self.nx = int((max(p[0] for p in pts) + margin - self.x0) / cell) + 1
        self.ny = int((max(p[1] for p in pts) + margin - self.y0) / cell) + 1
        self.cell = cell
        wall = bytearray(self.nx * self.ny)
        step = cell / 2
        for b in bands:
            ns, nt = int((b.length + 2 * grow) / step) + 1, int((b.thickness + 2 * grow) / step) + 1
            for i in range(ns + 1):
                s = b.s0 - grow + min(i * step, b.length + 2 * grow)
                for j in range(nt + 1):
                    t = b.t0 - grow + min(j * step, b.thickness + 2 * grow)
                    k = self._k(b.at(s, t))
                    if k is not None:
                        wall[k] = 1
        out = bytearray(self.nx * self.ny)
        q = deque()
        for ix in range(self.nx):
            for iy in (0, self.ny - 1):
                q.append(iy * self.nx + ix)
        for iy in range(self.ny):
            for ix in (0, self.nx - 1):
                q.append(iy * self.nx + ix)
        while q:
            k = q.popleft()
            if out[k] or wall[k]:
                continue
            out[k] = 1
            ix, iy = k % self.nx, k // self.nx
            if ix > 0:
                q.append(k - 1)
            if ix < self.nx - 1:
                q.append(k + 1)
            if iy > 0:
                q.append(k - self.nx)
            if iy < self.ny - 1:
                q.append(k + self.nx)
        self.out = out

    def _k(self, p: Pt) -> int | None:
        ix, iy = int((p[0] - self.x0) / self.cell), int((p[1] - self.y0) / self.cell)
        if 0 <= ix < self.nx and 0 <= iy < self.ny:
            return iy * self.nx + ix
        return None

    def outside(self, p: Pt) -> bool:
        k = self._k(p)
        return k is None or bool(self.out[k])

    def share(self, b: Band, t: float, outward: float) -> float:
        """The share of points just beyond the face at t (on the outward side) that are outside."""
        probe = TOL["ring_grow_m"] + TOL["ring_probe_m"]
        inset = 2 * self.cell
        n = max(5, int((b.length - 2 * inset) / self.cell))
        pts = [b.at(b.s0 + inset + (b.length - 2 * inset) * (i + 0.5) / n, t + outward * probe) for i in range(n)]
        return sum(self.outside(p) for p in pts) / len(pts)

    def outer_face(self, b: Band, centre: Pt) -> tuple[float, float] | None:
        """(outer t, inner t) when one face lies on the ring, else None. Both faces outside (an open building):
        the face farther from the centre of all bands."""
        lo, hi = self.share(b, b.t0, -1.0), self.share(b, b.t1, 1.0)
        need = TOL["ring_share"]
        if max(lo, hi) < need:
            return None
        if lo >= need and hi >= need:
            tc = centre[0] * b.w[0] + centre[1] * b.w[1]
            return (b.t0, b.t1) if abs(b.t0 - tc) >= abs(b.t1 - tc) else (b.t1, b.t0)
        return (b.t0, b.t1) if lo >= hi else (b.t1, b.t0)


# ---- clashes ---------------------------------------------------------------------------------------------------

def _printed_match(b: Band, overalls: list[tuple[bool, float]]) -> bool:
    vertical = abs(b.u[1]) > abs(b.u[0])
    return any(v == vertical and abs(b.length - o) <= o * TOL["printed_pct"] / 100 for v, o in overalls)


def settle_clashes(bands: list[Band], ring: Ring, overalls: list[tuple[bool, float]]
                   ) -> tuple[list[Band], list[dict], list[str]]:
    """Parallel bands whose rectangles overlap disagree: ranked by (a) finders agreeing, (b) a printed overall
    matching, (c) on the outer ring; the first difference decides; a tie drops both and asks."""
    polys = {b.id: _ccw(b.corners()) for b in bands}
    keep = {b.id: b for b in bands}
    centre = centre_of(bands)
    losers, disagree = [], []
    for i, a in enumerate(bands):
        for b in bands[i + 1:]:
            if a.id not in keep or b.id not in keep:
                continue
            if _diff(_angle(a.u), _angle(b.u)) > TOL["parallel_deg"]:
                continue
            inter = _clip(polys[a.id], polys[b.id])
            if not inter or _area(inter) <= TOL["clash_m2"]:
                continue
            ka = (len(a.finders), _printed_match(a, overalls), ring.outer_face(a, centre) is not None)
            kb = (len(b.finders), _printed_match(b, overalls), ring.outer_face(b, centre) is not None)
            names = ("finders agreeing", "printed overall matching", "outer ring")
            first = next((k for k in range(3) if ka[k] != kb[k]), None)
            if first is None:
                for x in (a, b):
                    del keep[x.id]
                    losers.append(_loser(x, "tie with " + (b if x is a else a).id + ": a question"))
                    disagree += list(x.candidates)
                continue
            win, lose = (a, b) if ka[first] > kb[first] else (b, a)
            del keep[lose.id]
            losers.append(_loser(lose, f"lost to {win.id} on {names[first]}"))
    return [b for b in bands if b.id in keep], losers, disagree


def centre_of(bands: list[Band]) -> Pt:
    pts = [p for b in bands for p in b.corners()]
    return ((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2, (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2)


def _loser(b: Band, reason: str) -> dict:
    return {"band": b.id, "finder": "+".join(sorted(b.finders)), "candidates": list(b.candidates),
            "thickness": round(b.thickness, 4), "length": round(b.length, 4), "reason": reason}


# ---- the walk ----------------------------------------------------------------------------------------------------

def _end(b: Band, s: float) -> tuple[Pt, Pt]:
    return b.at(s, b.t0), b.at(s, b.t1)


def walk(ext: list[External]) -> tuple[list[External], bool, list[External]]:
    """From the external band lowest on the sheet, along its far end to the band touching it, on round the ring."""
    if not ext:
        return [], False, []
    polys = {e.band.id: e.band.corners() for e in ext}
    centre = lambda e: e.band.at((e.band.s0 + e.band.s1) / 2, (e.band.t0 + e.band.t1) / 2)
    start = min(ext, key=lambda e: (round(centre(e)[1], 6), round(centre(e)[0], 6)))
    order, seen, prev, cur, at_s1 = [start], {start.band.id}, None, start, True
    closed = False
    while True:
        b = cur.band
        a0, a1 = _end(b, b.s1 if at_s1 else b.s0)
        near = []
        for e in ext:
            if e is cur or e is prev:
                continue
            d = min(_seg_dist(a0, a1, c, dd) for c, dd in zip(polys[e.band.id], polys[e.band.id][1:]
                                                               + polys[e.band.id][:1]))
            if d <= TOL["walk_touch_m"]:
                near.append((round(d, 9), e.band.id, e))
        if not near:
            break
        nxt = min(near)[2]
        if nxt is start:
            closed = True
            break
        if nxt.band.id in seen:
            break
        nb = nxt.band
        d0 = min(_seg_dist(*_end(nb, nb.s0), *_end(b, s)) for s in (b.s0, b.s1))
        d1 = min(_seg_dist(*_end(nb, nb.s1), *_end(b, s)) for s in (b.s0, b.s1))
        at_s1 = d0 <= d1                      # it touches at s0: carry on from its s1 end
        order.append(nxt)
        seen.add(nb.id)
        prev, cur = cur, nxt
    return order, closed, [e for e in ext if e.band.id not in seen]


def resolve(cands: list[WallCandidate], scale: int, overalls: list[tuple[bool, float]]) -> Resolved:
    """Candidates (paper mm) -> bands -> the largest group -> clashes settled -> the outer ring -> the walk."""
    bands = bands_of(cands, scale)
    if not bands:
        return Resolved([], False, [], 0, [], [])
    group = largest_group(bands)
    kept, losers, disagree = settle_clashes(group, Ring(group), overalls)
    if not kept:
        return Resolved([], False, [], len(bands), losers, disagree)
    ring = Ring(kept)
    centre = centre_of(kept)
    ext = []
    for b in kept:
        f = ring.outer_face(b, centre)
        if f is not None:
            ext.append(External(b, f[0], f[1]))
    order, closed, rest = walk(ext)
    return Resolved(order, closed, rest, len(bands), losers, disagree)
