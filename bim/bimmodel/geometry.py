"""Plane geometry for the BIM model's checks. Pure functions, metres."""
from __future__ import annotations

import math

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
