"""Paper geometry the finders share: angles, rectangles, face pairs. Pure functions, paper mm."""
from __future__ import annotations

import math

from bim.reader.candidates import angle_of
from bim.reader.tolerances import TOL

Pt = tuple[float, float]
Line = tuple[Pt, Pt]


def diff(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def is_rect(c: tuple[Pt, ...]) -> bool:
    if len(c) != 4:
        return False
    for i in range(4):
        a, b, d = c[i - 1], c[i], c[(i + 1) % 4]
        if math.dist(a, b) < 1e-6:
            return False
        if diff(angle_of(b, a), angle_of(b, d)) < 90 - TOL["square_deg"]:
            return False
    return True


def inside(p: Pt, c: tuple[Pt, ...], tol: float = 0.0) -> bool:
    """p inside the convex outline c, or within tol of it."""
    sign = 0
    for a, b in zip(c, c[1:] + c[:1]):
        e = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(*e)
        cr = (e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0])) / n
        if abs(cr) <= tol:
            continue
        s = 1 if cr > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return True


def inside_polygon(p: Pt, c: tuple[Pt, ...]) -> bool:
    """Even-odd rule: p inside any simple polygon."""
    x, y, hit = p[0], p[1], False
    for a, b in zip(c, c[1:] + c[:1]):
        if (a[1] > y) != (b[1] > y):
            xc = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if xc > x:
                hit = not hit
    return hit


def face_pair(e: Line, f: Line, lo_mm: float, hi_mm: float, slack_mm: float) -> tuple[Line, Line, float] | None:
    """Two lines as the faces of one wall: parallel, lo..hi mm apart, overlapping along at least the overlap share
    of the shorter, and at least as long along as apart, less slack (a square corner piece is a wall piece).
    Returns the overlapping parts and the distance, else None."""
    if diff(angle_of(*e), angle_of(*f)) > TOL["parallel_deg"]:
        return None
    n = math.dist(*e)
    if n < 1e-9 or math.dist(*f) < 1e-9:
        return None
    u = ((e[1][0] - e[0][0]) / n, (e[1][1] - e[0][1]) / n)
    w = (-u[1], u[0])
    t = [((p[0] - e[0][0]) * w[0] + (p[1] - e[0][1]) * w[1]) for p in f]
    apart = abs(sum(t) / 2)
    if not (lo_mm <= apart <= hi_mm):
        return None
    se = sorted(((p[0] - e[0][0]) * u[0] + (p[1] - e[0][1]) * u[1]) for p in e)
    sf = sorted(((p[0] - e[0][0]) * u[0] + (p[1] - e[0][1]) * u[1]) for p in f)
    lo, hi = max(se[0], sf[0]), min(se[1], sf[1])
    overlap = hi - lo
    if overlap < TOL["overlap_share"] * min(se[1] - se[0], sf[1] - sf[0]) or overlap < apart - slack_mm:
        return None
    tf = sum(t) / 2
    at = lambda s, tt: (e[0][0] + u[0] * s + w[0] * tt, e[0][1] + u[1] * s + w[1] * tt)
    return ((at(lo, 0.0), at(hi, 0.0)), (at(lo, tf), at(hi, tf)), apart)
