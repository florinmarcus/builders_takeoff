"""External walls and dimension strings of one storey, from a firm-style sheet's vectors (drawing reader).

Hatched shapes -> one band per wall -> external walls (on the outer hull) -> faces run to the corners -> candidates
the BIM model validator can take; number rows -> dimension strings. Plain code, no AI. Rules fixed before the code:
architecture/design/bim-reader.md, "From a firm-style sheet into the BIM model validator". Frame: metres on the
sheet, origin its top-left corner, y up.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from bim.bimmodel import Basis, DimensionString, Refused, Source, Value, WallIn
from bim.reader.scale import scale_of
from bim.reader.sheet_vectors import Outline, SheetVectors

Pt = tuple[float, float]
Line = tuple[Pt, Pt]
SQUARE_DEG = 0.5
HATCH_DEG = 2.0
HATCH_MIN = 3
INSIDE_MM = 0.1
PARALLEL_DEG = 0.5
SAME_LINE_M = 0.010
ON_HULL_M = 0.010
THICK_M = (0.05, 1.0)
CLEAR_DIR = 1.5               # long side / short side at or over this: the shape's own direction
ROW_MM = 0.5
NO_SCALE = "no scale on the drawing"          # causes of a drawing the reader stops on: each a question
NO_TITLE = "no drawing title"
NO_WALLS = "no external walls found"
TIER_MM = 20.0


@dataclass(frozen=True)
class Band:
    """One wall seen on the sheet: its direction u, the normal w, its two face offsets t0 < t1 and its extent."""
    u: Pt
    w: Pt
    t0: float
    t1: float
    s0: float
    s1: float

    @property
    def thickness(self) -> float:
        return self.t1 - self.t0


@dataclass
class Candidate:
    id: str
    look: object              # Callable[[int, Refused | None], WallIn | None]
    thickness: float
    outer: Line
    inner: Line
    printed_length: float | None


@dataclass
class Found:
    scale: int | None
    scale_how: str
    shapes: int
    walls: int
    candidates: list[Candidate]
    dimensions: list[DimensionString]
    problem: str | None = None  # why the drawing stops here (a question's cause), or None


# ---- geometry ------------------------------------------------------------------------------------------------

def _angle(d: Pt) -> float:
    return math.degrees(math.atan2(d[1], d[0])) % 180.0


def _diff(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _is_rect(c: tuple[Pt, ...]) -> bool:
    if len(c) != 4:
        return False
    for i in range(4):
        a, b, d = c[i - 1], c[i], c[(i + 1) % 4]
        if _diff(_angle((a[0] - b[0], a[1] - b[1])), _angle((d[0] - b[0], d[1] - b[1]))) < 90 - SQUARE_DEG:
            return False
        if math.dist(a, b) < 1e-6:
            return False
    return True


def _inside(p: Pt, c: tuple[Pt, ...]) -> bool:
    """p inside the convex outline c, or within INSIDE_MM of it."""
    sign = 0
    for a, b in zip(c, c[1:] + c[:1]):
        e = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(*e)
        cr = (e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0])) / n
        if abs(cr) <= INSIDE_MM:
            continue
        s = 1 if cr > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return True


def hatched_shapes(vec: SheetVectors) -> list[Outline]:
    """Closed rectangles holding 3 or more lines at 45 or 135 degrees, both ends inside."""
    hatch = [s for s in vec.segments
             if min(_diff(_angle((s.b[0] - s.a[0], s.a[1] - s.b[1])), a) for a in (45.0, 135.0)) <= HATCH_DEG]
    out = []
    for o in vec.outlines:
        if not _is_rect(o.corners):
            continue
        xs, ys = [p[0] for p in o.corners], [p[1] for p in o.corners]
        box = (min(xs) - INSIDE_MM, min(ys) - INSIDE_MM, max(xs) + INSIDE_MM, max(ys) + INSIDE_MM)
        n = 0
        for s in hatch:
            if not (box[0] <= s.a[0] <= box[2] and box[1] <= s.a[1] <= box[3]):
                continue
            if _inside(s.a, o.corners) and _inside(s.b, o.corners):
                n += 1
                if n >= HATCH_MIN:
                    out.append(o)
                    break
    return out


def _to_m(p: Pt, scale: int) -> Pt:
    return (p[0] * scale / 1000.0, -p[1] * scale / 1000.0)


def _frame(c: list[Pt], u: Pt) -> tuple[Pt, Pt, float, float, float, float]:
    w = (-u[1], u[0])
    s = [p[0] * u[0] + p[1] * u[1] for p in c]
    t = [p[0] * w[0] + p[1] * w[1] for p in c]
    return u, w, min(s), max(s), min(t), max(t)


def _canon(u: Pt) -> Pt:
    """One direction per line: x positive, or straight up."""
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        return (-u[0], -u[1])
    return u


def _sides(c: list[Pt]) -> tuple[Pt, Pt, float, float]:
    """(long direction, short direction, long, short) of a rectangle."""
    a = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    b = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    la, lb = math.hypot(*a), math.hypot(*b)
    ua, ub = _canon((a[0] / la, a[1] / la)), _canon((b[0] / lb, b[1] / lb))
    return (ua, ub, la, lb) if la >= lb else (ub, ua, lb, la)


def bands_of(shapes: list[Outline], scale: int) -> list[Band]:
    """Group hatched shapes into walls: parallel, on the same two face lines. A near-square shape (a short piece
    between two openings) joins the band it fits in either direction."""
    rects = [[_to_m(p, scale) for p in o.corners] for o in shapes]
    clear, unsure = [], []
    for c in rects:
        u, v, long, short = _sides(c)
        (clear if long / short >= CLEAR_DIR else unsure).append((c, u, v))
    bands: list[Band] = []

    def fits(b: Band, f) -> bool:
        u, _, _, _, t0, t1 = f
        return (_diff(_angle(u), _angle(b.u)) <= PARALLEL_DEG and abs(t0 - b.t0) <= SAME_LINE_M
                and abs(t1 - b.t1) <= SAME_LINE_M)

    def join(b: Band, f) -> Band:
        return Band(b.u, b.w, b.t0, b.t1, min(b.s0, f[2]), max(b.s1, f[3]))

    for c, u, _ in sorted(clear, key=lambda x: (round(_angle(x[1]), 3), min(p[0] for p in x[0]),
                                                 min(p[1] for p in x[0]))):
        f = _frame(c, u)
        for i, b in enumerate(bands):
            if fits(b, f):
                bands[i] = join(b, f)
                break
        else:
            bands.append(Band(f[0], f[1], f[4], f[5], f[2], f[3]))
    for c, u, v in sorted(unsure, key=lambda x: (min(p[0] for p in x[0]), min(p[1] for p in x[0]))):
        for d in (u, v):
            f = _frame(c, d)
            hit = next((i for i, b in enumerate(bands) if fits(b, f)), None)
            if hit is not None:
                bands[hit] = join(bands[hit], f)
                break
        else:
            f = _frame(c, u)
            bands.append(Band(f[0], f[1], f[4], f[5], f[2], f[3]))
    return [b for b in bands if THICK_M[0] <= b.thickness <= THICK_M[1]]


def _corners(b: Band) -> list[Pt]:
    at = lambda s, t: (b.u[0] * s + b.w[0] * t, b.u[1] * s + b.w[1] * t)
    return [at(b.s0, b.t0), at(b.s1, b.t0), at(b.s1, b.t1), at(b.s0, b.t1)]


def _hull(points: list[Pt]) -> list[Pt]:
    pts = sorted({(round(x, 6), round(y, 6)) for x, y in points})
    if len(pts) <= 2:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    lo, hi = half(pts), half(list(reversed(pts)))
    return lo[:-1] + hi[:-1]


def _on_hull(p: Pt, h: list[Pt]) -> bool:
    for a, b in zip(h, h[1:] + h[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2))
        if math.dist(p, (a[0] + dx * t, a[1] + dy * t)) <= ON_HULL_M:
            return True
    return False


def _meet(p: Pt, d: Pt, q: Pt, e: Pt) -> Pt | None:
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    k = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * k, p[1] + d[1] * k)


# ---- dimension rows ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Row:
    vertical: bool
    at: float                  # paper mm: y of a horizontal row, x of a vertical one
    values: tuple[int, ...]    # in order along the row
    along: tuple[float, ...]


def _rows(vec: SheetVectors) -> list[_Row]:
    rows: list[list] = []
    for n in sorted(vec.numbers, key=lambda n: (n.vertical, n.centre[0] if n.vertical else n.centre[1],
                                                 n.centre[1] if n.vertical else n.centre[0])):
        at = n.centre[0] if n.vertical else n.centre[1]
        for r in rows:
            if r[0] == n.vertical and abs(r[1] - at) <= ROW_MM:
                r[2].append(n)
                break
        else:
            rows.append([n.vertical, at, [n]])
    out = []
    for vertical, at, ns in rows:
        ns.sort(key=lambda n: n.centre[1] if vertical else n.centre[0])
        out.append(_Row(vertical, at, tuple(n.value for n in ns),
                        tuple(n.centre[1] if vertical else n.centre[0] for n in ns)))
    return out


def dimension_pairs(vec: SheetVectors, centre_mm: Pt) -> list[tuple[_Row, _Row]]:
    """(chain row, overall row) pairs: a row of 2 or more beside a single number farther out, within 20 mm."""
    rows = _rows(vec)
    pairs = []
    for chain in rows:
        if len(chain.values) < 2:
            continue
        mid = centre_mm[0] if chain.vertical else centre_mm[1]
        best = None
        for one in rows:
            if one.vertical != chain.vertical or len(one.values) != 1:
                continue
            gap = abs(one.at - chain.at)
            farther = abs(one.at - mid) > abs(chain.at - mid)
            within = min(chain.along) - TIER_MM <= one.along[0] <= max(chain.along) + TIER_MM
            if gap <= TIER_MM and farther and within and (best is None or gap < best[0]):
                best = (gap, one)
        if best:
            pairs.append((chain, best[1]))
    return pairs


# ---- candidates ----------------------------------------------------------------------------------------------

def candidates_of(vec: SheetVectors, storey: str) -> Found:
    scale, how = scale_of(vec.texts)
    shapes = hatched_shapes(vec)
    if scale is None:
        return Found(None, how, len(shapes), 0, [], [], NO_SCALE)
    if not vec.title.strip():
        return Found(scale, how, len(shapes), 0, [], [], NO_TITLE)
    bands = bands_of(shapes, scale)
    if not bands:
        return Found(scale, how, len(shapes), 0, [], [], NO_WALLS)
    hull = _hull([p for b in bands for p in _corners(b)])
    ext = []
    for b in bands:
        c = _corners(b)
        if _on_hull(c[0], hull) and _on_hull(c[1], hull):
            ext.append((b, b.t0, b.t1))            # outer face t0
        elif _on_hull(c[2], hull) and _on_hull(c[3], hull):
            ext.append((b, b.t1, b.t0))
    cx = sum(p[0] for p in hull) / len(hull)
    cy = sum(p[1] for p in hull) / len(hull)

    def mid_angle(e):
        b = e[0]
        s, t = (b.s0 + b.s1) / 2, (b.t0 + b.t1) / 2
        return math.atan2(b.u[1] * s + b.w[1] * t - cy, b.u[0] * s + b.w[0] * t - cx)
    if not ext:
        return Found(scale, how, len(shapes), len(bands), [], [], NO_WALLS)
    ext.sort(key=mid_angle)
    source = Source(vec.title, 1,
                    f"faces of the hatched wall shapes, scaled at 1:{scale}; corners where face lines meet")

    def line(b: Band, t: float) -> tuple[Pt, Pt]:
        return (b.w[0] * t, b.w[1] * t), b.u

    corners_out, corners_in = [], []
    n = len(ext)
    for k in range(n):
        (b, to, ti), (b2, to2, ti2) = ext[k], ext[(k + 1) % n]
        po, d = line(b, to)
        qo, e = line(b2, to2)
        pi, _ = line(b, ti)
        qi, _ = line(b2, ti2)
        corners_out.append(_meet(po, d, qo, e))
        corners_in.append(_meet(pi, d, qi, e))
    # dimension strings, and each side's overall
    centre_mm = (cx * 1000.0 / scale, -cy * 1000.0 / scale)
    dims, overall_at = [], []
    for chain, one in dimension_pairs(vec, centre_mm):
        dims.append(DimensionString(storey, Value(one.values[0] / 1000.0, Basis.DIMENSIONED),
                                    tuple(Value(v / 1000.0, Basis.DIMENSIONED) for v in chain.values), source))
        at_m = one.at * scale / 1000.0 * (1 if one.vertical else -1)
        overall_at.append((one.vertical, at_m, one.values[0] / 1000.0))
    cands = []
    for k, (b, to, ti) in enumerate(ext):
        start_o, end_o = corners_out[k - 1], corners_out[k]
        start_i, end_i = corners_in[k - 1], corners_in[k]
        at = lambda s, t, b=b: (b.u[0] * s + b.w[0] * t, b.u[1] * s + b.w[1] * t)
        drawn_o, drawn_i = (at(b.s0, to), at(b.s1, to)), (at(b.s0, ti), at(b.s1, ti))
        vertical = abs(b.u[1]) > abs(b.u[0])
        outer_at = (at(0, to)[0] if vertical else at(0, to)[1])
        printed = None
        near = [o for o in overall_at if o[0] == vertical and abs(o[1] - outer_at) <= TIER_MM * scale / 1000.0 + 2]
        if near:
            near.sort(key=lambda o: abs(o[1] - outer_at))
            tp, tn = ext[k - 1][0].thickness, ext[(k + 1) % n][0].thickness
            printed = near[0][2] - (tp + tn) / 2
        full = None not in (start_o, end_o, start_i, end_i)
        if full and math.dist(start_o, end_o) < math.dist(*drawn_o) / 2:
            full = False
        cands.append(Candidate(f"C{k + 1}", _looker(storey, source, (start_o, end_o) if full else drawn_o,
                                                     (start_i, end_i) if full else drawn_i, drawn_o, drawn_i,
                                                     printed),
                               b.thickness, (start_o, end_o) if full else drawn_o,
                               (start_i, end_i) if full else drawn_i, printed))
    return Found(scale, how, len(shapes), len(bands), cands, dims)


def _looker(storey: str, source: Source, outer: Line, inner: Line, drawn_o: Line, drawn_i: Line,
            printed: float | None):
    """The rounds of look-again (design: 'Look again'): faces to the corners with the printed length; then without
    the printed length, or the faces as drawn; then the faces as drawn without the printed length."""
    def wall(o: Line, i: Line, with_print: bool) -> WallIn:
        pl = Value(printed, Basis.CALCULATED) if with_print and printed is not None else None
        return WallIn(storey=storey, face_a=o, face_b=i, external=True, source=source, basis=Basis.SCALED,
                      printed_length=pl)

    def look(rnd: int, refused: Refused | None) -> WallIn | None:
        if rnd == 1:
            return wall(outer, inner, True)
        if rnd == 2:
            if refused is not None and refused.rule == "printed-length":
                return wall(outer, inner, False)
            return wall(drawn_o, drawn_i, True)
        return wall(drawn_o, drawn_i, False)
    return look
