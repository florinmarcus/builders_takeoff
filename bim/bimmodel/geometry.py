"""Plane geometry for the BIM model's checks. Pure functions, metres."""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from itertools import pairwise

from bim.bimmodel.elements import Line, Pt


def sub(a: Pt, b: Pt) -> Pt:
    return (a[0] - b[0], a[1] - b[1])


def dot(a: Pt, b: Pt) -> float:
    return a[0] * b[0] + a[1] * b[1]


def cross(a: Pt, b: Pt) -> float:
    return a[0] * b[1] - a[1] * b[0]


def length(line: Line) -> float:
    return math.dist(line[0], line[1])


def midpoint(a: Pt, b: Pt) -> Pt:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def angle_between_deg(a: Line, b: Line) -> float:
    """The angle between two lines' directions, 0 to 90 degrees."""
    u, v = sub(a[1], a[0]), sub(b[1], b[0])
    ang = math.degrees(math.atan2(abs(cross(u, v)), abs(dot(u, v))))
    return ang


def distance_to_line(p: Pt, line: Line) -> float:
    """Distance from p to the infinite line through `line`."""
    d = sub(line[1], line[0])
    return abs(cross(d, sub(p, line[0]))) / math.hypot(*d)


def distance_to_segment(p: Pt, seg: Line) -> float:
    a, b = seg
    d = sub(b, a)
    if dot(d, d) == 0:                                     # no length: a point
        return math.dist(p, a)
    t = max(0.0, min(1.0, dot(sub(p, a), d) / dot(d, d)))
    return math.dist(p, (a[0] + d[0] * t, a[1] + d[1] * t))


def segment_distance(s: Line, t: Line) -> float:
    """The shortest distance between two segments (0 when they cross)."""
    if crossing_point(s, t) is not None:
        return 0.0
    return min(distance_to_segment(s[0], t), distance_to_segment(s[1], t),
               distance_to_segment(t[0], s), distance_to_segment(t[1], s))


def crossing_point(s: Line, t: Line) -> Pt | None:
    """Where two segments meet, ends included; None when they are parallel or do not meet."""
    p, r = s[0], sub(s[1], s[0])
    q, w = t[0], sub(t[1], t[0])
    den = cross(r, w)
    if abs(den) < 1e-12:
        return None
    a = cross(sub(q, p), w) / den
    b = cross(sub(q, p), r) / den
    if -1e-9 <= a <= 1 + 1e-9 and -1e-9 <= b <= 1 + 1e-9:
        return (p[0] + r[0] * a, p[1] + r[1] * a)
    return None


def shoelace_area(poly: list[Pt]) -> float:
    """The area inside a closed polygon, either direction."""
    s = 0.0
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        s += a[0] * b[1] - b[0] * a[1]
    return abs(s) / 2


Shape = Sequence[Sequence[Pt]]      # one or more loops of corners; a point is inside when an odd number go round it


def point_in(p: Pt, shape: Shape) -> bool:
    inside = False
    for loop in shape:
        for i, a in enumerate(loop):
            b = loop[(i + 1) % len(loop)]
            if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]):
                inside = not inside
    return inside


def area_where(shapes: Sequence[Shape], wanted: Callable[[tuple[bool, ...]], bool]) -> tuple[float, Pt | None]:
    """The area of the plane where `wanted` says yes, given for each shape whether the place is inside it; and a point
    in the widest part of it (none when there is no such area). Cut into strips at every corner and every crossing:
    between two cuts no two sides cross, so each piece is a trapezoid measured at the strip's middle."""
    sides = [(k, loop[i], loop[(i + 1) % len(loop)]) for k, shape in enumerate(shapes) for loop in shape
             for i in range(len(loop))]
    cuts = {p[1] for _, a, b in sides for p in (a, b)}
    for i, (_, a, b) in enumerate(sides):
        for _, c, d in sides[:i]:
            if min(a[0], b[0]) <= max(c[0], d[0]) and min(c[0], d[0]) <= max(a[0], b[0]) and \
                    min(a[1], b[1]) <= max(c[1], d[1]) and min(c[1], d[1]) <= max(a[1], b[1]):
                p = crossing_point((a, b), (c, d))
                if p is not None:
                    cuts.add(p[1])
    ys = sorted(cuts)
    total, best, at = 0.0, 0.0, None
    for y0, y1 in pairwise(ys):
        y = (y0 + y1) / 2
        if not y0 < y < y1:
            continue
        hits = sorted((a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]), k) for k, a, b in sides
                      if (a[1] > y) != (b[1] > y))
        state = [False] * len(shapes)
        for (x0, k), (x1, _) in pairwise(hits):
            state[k] = not state[k]
            if x1 > x0 and wanted(tuple(state)):
                total += (x1 - x0) * (y1 - y0)
                if min(x1 - x0, y1 - y0) > best:
                    best, at = min(x1 - x0, y1 - y0), ((x0 + x1) / 2, y)
    return total, at


def shared_area(a: Shape, b: Shape) -> float:
    return area_where([a, b], all)[0]


def drawn_in(poly: Sequence[Pt], by: float) -> list[Pt]:
    """A convex polygon with every side moved in by `by`; empty when nothing is left."""
    s = sum(cross(a, poly[(i + 1) % len(poly)]) for i, a in enumerate(poly))
    pts = list(poly) if s > 0 else list(reversed(poly))
    out = list(pts)
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        d, n = sub(b, a), math.dist(a, b)
        if n < 1e-9:
            continue

        def depth(p: Pt, a: Pt = a, d: Pt = d, n: float = n) -> float:
            return cross(d, sub(p, a)) / n - by
        kept: list[Pt] = []
        for j, p in enumerate(out):
            q = out[(j + 1) % len(out)]
            dp, dq = depth(p), depth(q)
            if dp >= 0:
                kept.append(p)
            if (dp >= 0) != (dq >= 0):
                t = dp / (dp - dq)
                kept.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        out = kept
        if len(out) < 3:
            return []
    return out
