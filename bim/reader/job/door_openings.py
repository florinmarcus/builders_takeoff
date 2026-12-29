"""Where a held wall has an opening whatever its door looks like: two jambs a door's width apart, and a sign that the wall is not whole between them
(design: architecture/design/bim-reader-job.md, "An opening between two jambs"). Plain geometry in metres. What stands there is evidence; the AI
then says of each place, by id, what it is.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line
from bim.reader.job.doors import (
    ALONG_DEG,
    BESIDE_M,
    BREAK_M,
    BROKEN,
    FACE_M,
    FRAME_M,
    RADIUS_M,
    Candidate,
    Host,
    Ink,
    Swing,
    _covered,
    _face_cover,
)

WIDE_M = (BREAK_M[0], 2 * (RADIUS_M[1] + FRAME_M))      # one narrow leaf; two of the widest with their frame
ACROSS_DEG = 10.0             # a jamb's line stands this square to the wall
PAST_M = 0.03                 # and ends this close to its faces: a frame stands proud; a line that goes further is another thing's
JAMB_M = 0.05                 # the lines of one jamb stand this close together along the wall
SLOT_M = 0.08                 # a jamb may be open this much: the slot a panel slides through
SLOT = 0.7                    # and no more than this of the wall
ENDS_M = 0.02                 # a panel's end, and a face's, are met this close
THIN_M = (0.012, 0.07)        # a panel, or a leaf, drawn as a bar is this thick
SAME_M = 0.004                # lines on one line, or that meet, are this close
GROUND_M = 0.2                # a box with its diagonal drawn, wider than this, is no stud
JOINED_M = 0.15               # what meets the free end of a leaf is no longer than this: the end of the bar, or a piece of its curve
LEAF = (0.75, 1.1)            # a leaf is this much of the opening's width
FILLED, EMPTY = 0.5, 0.05     # the wall's body is drawn over this much beside the opening, and over no more than this in it

Local = tuple[tuple[float, float], tuple[float, float]]


@dataclass(frozen=True)
class Opening:
    """From jamb to jamb, metres along the wall's axis, and what says that the wall is not whole there."""
    start: float
    end: float
    signs: tuple[str, ...]


def with_openings(walls: Sequence[Host], inside: Collection[str], found: Sequence[Candidate], swings: Sequence[Swing], drawn: Sequence[Line], ink: Ink) -> list[Candidate]:
    """The places found, and one for each opening none of them stands in. A break that is a part of one wider opening gives way to it."""
    out = []
    leaves = [s for s in drawn if RADIUS_M[0] <= g.length(s) <= RADIUS_M[1] and not any(_leaf_of(s, x) for x in swings)     # that one has its place
              and not any(_on_wall(s, w) for w in walls)]
    for w in walls:
        here = [c for c in found if c.wall == w.id]
        faces = _face_cover(w, ink)
        for o in openings(w, drawn, leaves, ink) if w.id in inside else ():
            in_it = [c for c in here if min(c.end, o.end) - max(c.start, o.start) > min(c.end - c.start, o.end - o.start) / 2]
            if all(c.how == "break" and c.end - c.start < (o.end - o.start) / 2 for c in in_it):
                here = [c for c in here if c not in in_it]
                here.append(Candidate(w.id, "opening", 0, o.start, o.end, (o.start, o.end), min(_covered(faces, o.start, o.end)) < BROKEN))
        out += sorted(here, key=lambda c: c.start)
    return out


def _leaf_of(s: Line, x: Swing) -> bool:
    """A line as long as the swing's leaf that runs from its hinge to an end of its curve, or beside that."""
    return abs(g.length(s) - x.radius) <= BESIDE_M and any(
        min(max(math.dist(s[0], a), math.dist(s[1], b)) for a, b in ((x.hinge, e), (e, x.hinge))) <= BESIDE_M for e in x.ends)


def _on_wall(s: Line, w: Host) -> bool:
    """A line drawn along a held wall, in it or at a face: the wall's own."""
    a, b = w.axis
    most = g.distance_to_line(w.face_a[0], w.face_b) / 2 + PAST_M
    return g.angle_between_deg(w.axis, s) <= ALONG_DEG and g.distance_to_segment(g.midpoint(*s), (a, b)) <= most


def openings(w: Host, drawn: Sequence[Line], leaves: Sequence[Line], ink: Ink) -> list[Opening]:
    """The stretches between two jambs that follow each other, as wide as a door, with a sign that they are open."""
    n = g.length(w.axis)
    thick = g.distance_to_line(w.face_a[0], w.face_b)
    near = thick / 2 + BESIDE_M
    lines, hung, about = _near(w, drawn, near), _near(w, leaves, near), _near(w, drawn, near + RADIUS_M[1])
    jambs = [(0.0, 0.0), *_jambs(lines, n, thick), (n, n)]
    faces = _face_cover(w, ink)
    out = []
    for (_, a), (b, _) in pairwise(jambs):
        if WIDE_M[0] <= b - a <= WIDE_M[1] and (signs := _signs(w, a, b, lines, hung, about, faces, thick, ink)):
            out.append(Opening(a, b, signs))
    return out


def _near(w: Host, drawn: Sequence[Line], far: float) -> list[Local]:
    """The lines that come this near the wall's axis, as (along, off it)."""
    (ax, ay), end = w.axis
    n = g.length(w.axis)
    ux, uy = (end[0] - ax) / n, (end[1] - ay) / n
    out = []
    for p, q in drawn:
        a, b = [((r[0] - ax) * ux + (r[1] - ay) * uy, (r[1] - ay) * ux - (r[0] - ax) * uy) for r in (p, q)]
        if max(a[0], b[0]) >= -BESIDE_M and min(a[0], b[0]) <= n + BESIDE_M and min(a[1], b[1]) <= far and max(a[1], b[1]) >= -far:
            out.append((a, b))
    return out


def _jambs(lines: Sequence[Local], n: float, thick: float) -> list[tuple[float, float]]:
    """Where lines square to the wall reach from face to face, but for a slot; each as the stretch its lines stand in."""
    most = thick / 2 + PAST_M
    lean = math.tan(math.radians(ACROSS_DEG))
    square = [((a[0] + b[0]) / 2, *sorted((a[1], b[1]))) for a, b in lines if abs(a[1] - b[1]) > 0 and abs(a[0] - b[0]) <= lean * abs(a[1] - b[1])]
    grounds = _grounds(lines)
    cuts = sorted(c for c in square if max(-c[1], c[2]) <= most and not _goes_through(c, square, thick) and not any(
        lo <= c[1] + SAME_M and c[2] <= hi + SAME_M and abs(c[0] - x) <= SAME_M for x, lo, hi in grounds))
    out: list[tuple[float, float]] = []
    for i, (at, _, _) in enumerate(cuts):
        group = []
        for c in cuts[i:]:
            if c[0] > at + JAMB_M:
                break
            group.append(c)
        if not _reaches([c[1:] for c in group], thick):
            continue
        a, b = max(0.0, at), min(n, group[-1][0])
        if out and a <= out[-1][1] + ENDS_M:
            out[-1] = out[-1][0], max(b, out[-1][1])
        elif a <= b:
            out.append((a, b))
    return out


def _goes_through(c: tuple[float, float, float], square: Sequence[tuple[float, float, float]], thick: float) -> bool:
    """A piece of a line that runs on past both faces, whole or in dashes, and does not stop at one: a grid line, or a dimension's."""
    on = [x for x in square if abs(x[0] - c[0]) <= SAME_M]
    return (min(x[1] for x in on) < -thick / 2 - PAST_M and max(x[2] for x in on) > thick / 2 + PAST_M
            and not any(abs(abs(v) - thick / 2) <= SAME_M for x in on for v in x[1:]))


def _grounds(lines: Sequence[Local]) -> list[tuple[float, float, float]]:
    """The two ends of each box a file draws as two triangles, wider than a jamb: the ground of a label, laid over the wall."""
    out = []
    for p, q in lines:
        lo, hi = sorted((p[1], q[1]))
        if abs(p[0] - q[0]) > GROUND_M and hi - lo > SAME_M and all(any(
                abs(a[0] - x) <= SAME_M and abs(b[0] - x) <= SAME_M and max(abs(min(a[1], b[1]) - lo), abs(max(a[1], b[1]) - hi)) <= SAME_M for a, b in lines) for x in (p[0], q[0])):
            out += [(p[0], lo, hi), (q[0], lo, hi)]
    return out


def _reaches(spans: Sequence[tuple[float, float]], thick: float) -> bool:
    slot = min(SLOT_M, SLOT * thick)
    at = -thick / 2
    edge = FACE_M
    for lo, hi in sorted(spans):
        if lo > at + edge:
            return False
        if hi > at:
            at, edge = hi, slot
    return at >= thick / 2 - FACE_M


def _signs(w: Host, a: float, b: float, lines: Sequence[Local], hung: Sequence[Local], about: Sequence[Local], faces, thick: float, ink: Ink) -> tuple[str, ...]:
    out = []
    if min(_covered(faces, a, b)) < BROKEN:
        out.append("a face is not drawn")
    if _panel(a, b, lines, thick):
        out.append("a panel ends in it")
    if _leaf(a, b, hung, about, thick):
        out.append("a leaf stands at a jamb")
    if _body(w, a, b, ink) <= EMPTY and min(_body(w, a - (b - a) / 2, a, ink), _body(w, b, b + (b - a) / 2, ink)) >= FILLED:
        out.append("the wall is filled beside it and empty in it")
    return tuple(out)


def _panel(a: float, b: float, lines: Sequence[Local], thick: float) -> bool:
    """A thin bar inside the wall and along it that comes in past one jamb and has its end before the other; the longer part is in its pocket."""
    for p, q in lines:
        at, (lo, hi) = (p[0] + q[0]) / 2, sorted((p[1], q[1]))
        if abs(p[0] - q[0]) > SAME_M or not THIN_M[0] <= hi - lo <= THIN_M[1] or max(-lo, hi) >= thick / 2 - SAME_M or not a + ENDS_M < at < b - ENDS_M:
            continue
        for way, jamb in ((-1, a), (1, b)):
            if all(any(abs(s[1] - v) <= SAME_M and abs(e[1] - v) <= SAME_M and abs(s[0] - at) <= SAME_M and (e[0] - jamb) * way > abs(at - jamb)
                       for x in lines for s, e in (x, x[::-1])) for v in (lo, hi)):
                return True
    return False


def _leaf(a: float, b: float, hung: Sequence[Local], about: Sequence[Local], thick: float) -> bool:
    """A leaf as long as the opening is wide, hung at a jamb and standing off the wall: a line with a free end, or a thin bar with its end closed.
    What lies on the leaf itself is the leaf drawn again, whichever way round, and no other line."""
    for p, q in hung:
        if LEAF[0] * (b - a) <= math.dist(p, q) <= LEAF[1] * (b - a):
            for s, e in ((p, q), (q, p)):
                if min(abs(s[0] - a), abs(s[0] - b)) <= BESIDE_M and abs(s[1]) <= thick / 2 + PAST_M < abs(e[1]):
                    others = [z for z in about if not all(g.distance_to_segment(v, (p, q)) <= SAME_M for v in z)]
                    on = [(x, y) for z in others for x, y in (z, z[::-1]) if math.dist(x, e) <= SAME_M]
                    if all(math.dist(x, y) <= JOINED_M for x, y in on):
                        return True
    return False


def _body(w: Host, a: float, b: float, ink: Ink) -> float:
    """How much of the wall's body is drawn over a stretch, on three lines between its faces; none where the wall is not."""
    n = g.length(w.axis)
    if a < 0 or b > n:
        return 0.0
    (fa, fb), looks = (w.face_a, w.face_b), 15
    seen = 0
    for i in range(looks):
        t = (a + (b - a) * (0.1 + 0.8 * (i + 0.5) / looks)) / n
        p, q = [(f[0][0] + (f[1][0] - f[0][0]) * t, f[0][1] + (f[1][1] - f[0][1]) * t) for f in (fa, fb)]
        seen += sum(ink((p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s)) for s in (0.35, 0.5, 0.65))
    return seen / (3 * looks)


__all__ = ["Opening", "openings", "with_openings"]
