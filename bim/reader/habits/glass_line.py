"""Habit glass_line, seam A (design: architecture/design/bim-reader.md, "The habits as built"): an outside wall drawn
as piers, its outer face line broken at every window, and each window's ink drawn near that face at a wall weight
(a sill line outside, frame stubs at the jambs, glass lines, an inner sill). The two-line finder pairs the face with
the nearest of those lines, so the wall is found as a thin glass band and its piers are lost (F-009).

Detect: face lines of the face weight (the heaviest wall weight with a line of wall length that is not the sheet's
border; lines, or the edges of outlines), in 2 or more pieces on one line
(each at least `glass_piece_m` long),
with gaps of a window's width (`glass_gap_m`) between them; in each gap, the lines parallel to the face, within
`glass_depth_m` of it, lying inside the gap (widened by `glass_edge_m` at each end for the frame stubs) and no longer
than it, at least `glass_ink_min` of them lighter than the face (a pier between two openings is drawn at the
face's weight): the window's ink. Apply: those lines are marked not a wall face (`Drawing.not_faces`); the ink stays.
"""
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import replace

from bim.reader.candidates import Drawing, angle_of
from bim.reader.habit_runner import Evidence, box_of
from bim.reader.tolerances import TOL


class GlassLine:
    id = "glass_line"
    flavour = "glass_lines"
    seam = "A"
    media = ("vector",)
    after = ("floor_pattern",)

    def detect(self, d: Drawing) -> Evidence | None:
        weights = d.profile.wall_weights
        if not weights:
            return None
        band = TOL["weight_band"]
        segs = d.vectors.segments
        same = d.mm(TOL["same_line_m"])
        lines: dict[int, tuple[int, float, float, float]] = {}       # index -> (angle, offset, s0, s1), paper mm
        for k, s in enumerate(segs):
            if k in d.not_faces or math.dist(s.a, s.b) <= 0:
                continue
            if not any(w * (1 - band) <= s.width <= w * (1 + band) for w in weights):
                continue
            f = _line(s.a, s.b, same)
            if f is not None:
                lines[k] = f
        heavy = _face_weight(d, weights)
        g0, g1 = (d.mm(v) for v in TOL["glass_gap_m"])
        edge, depth, piece = d.mm(TOL["glass_edge_m"]), d.mm(TOL["glass_depth_m"]), d.mm(TOL["glass_piece_m"])
        faces: dict[int, list[tuple[float, float, float]]] = defaultdict(list)    # angle -> (offset, s0, s1)
        for k, v in lines.items():
            if heavy * (1 - band) <= segs[k].width <= heavy * (1 + band) and v[3] - v[2] >= piece:
                faces[v[0]].append(v[1:])
        for o in d.vectors.outlines:               # a wall drawn as an outline: its edges are face pieces too
            if not heavy * (1 - band) <= o.width <= heavy * (1 + band):
                continue
            for p, q in zip(o.corners, o.corners[1:] + o.corners[:1]):
                f = _line(p, q, same)
                if f is not None and f[3] - f[2] >= piece:
                    faces[f[0]].append(f[1:])
        by_angle: dict[int, list[int]] = defaultdict(list)
        for k, v in lines.items():
            by_angle[v[0]].append(k)
        marks: set[int] = set()
        for ang, fs in faces.items():
            fs.sort()
            groups: list[list[tuple[float, float, float]]] = []
            for f in fs:
                if groups and abs(f[0] - groups[-1][-1][0]) <= same:
                    groups[-1].append(f)
                else:
                    groups.append([f])
            for g in groups:
                if len(g) < 2:
                    continue
                t = g[0][0]
                spans = _merged(sorted((f[1], f[2]) for f in g), same)
                for (_, a1), (b0, _) in itertools.pairwise(spans):
                    gap = b0 - a1
                    if not (g0 <= gap <= g1):
                        continue
                    ink = [j for j in by_angle[ang] if same < abs(lines[j][1] - t) <= depth
                           and lines[j][2] >= a1 - edge - same and lines[j][3] <= b0 + edge + same
                           and lines[j][3] - lines[j][2] <= gap + 2 * edge + same]
                    light = [j for j in ink if segs[j].width < heavy * (1 - band)]
                    if len(light) >= TOL["glass_ink_min"]:        # a window drawn in several light lines, not a pier
                        marks.update(ink)
        if not marks:
            return None
        m = tuple(sorted(marks))
        return Evidence(self.id, tuple(sorted({segs[k].path for k in m})),
                        box_of(p for k in m for p in (segs[k].a, segs[k].b)), m)

    def apply(self, d: Drawing, ev: Evidence) -> Drawing:
        return replace(d, not_faces=d.not_faces | frozenset(ev.marks))


def _face_weight(d: Drawing, weights: tuple[float, ...]) -> float:
    """The heaviest wall weight (or outline width: walls drawn as outlines) with a line of wall length that is not a
    border: a line longer than half the span of the whole drawing (a sheet frame drawn heavier) does not count."""
    band, wall = TOL["weight_band"], d.mm(TOL["min_wall_m"])
    pts = [p for s in d.vectors.segments for p in (s.a, s.b)] + [p for o in d.vectors.outlines for p in o.corners]
    span = max(max(p[0] for p in pts) - min(p[0] for p in pts), max(p[1] for p in pts) - min(p[1] for p in pts))

    def lengths(w: float):
        for s in d.vectors.segments:
            if w * (1 - band) <= s.width <= w * (1 + band):
                yield math.dist(s.a, s.b)
        for o in d.vectors.outlines:
            if w * (1 - band) <= o.width <= w * (1 + band):
                for p, q in zip(o.corners, o.corners[1:] + o.corners[:1]):
                    yield math.dist(p, q)
    drawn = sorted(set(weights) | {round(o.width, 3) for o in d.vectors.outlines}, reverse=True)   # walls as outlines
    return next((w for w in drawn if any(wall <= n <= span / 2 for n in lengths(w))), weights[0])


def _line(p, q, same: float) -> tuple[int, float, float, float] | None:
    """(angle to 1 degree, offset across, start, end along), paper mm; None when not straight along its angle."""
    if math.dist(p, q) <= 0:
        return None
    ang = round(angle_of(p, q)) % 180
    a = math.radians(ang)
    u, w = (math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))
    ta, tb = p[0] * w[0] + p[1] * w[1], q[0] * w[0] + q[1] * w[1]
    if abs(ta - tb) > same:
        return None
    sa, sb = p[0] * u[0] + p[1] * u[1], q[0] * u[0] + q[1] * u[1]
    return ang, (ta + tb) / 2, min(sa, sb), max(sa, sb)


def _merged(spans: list[tuple[float, float]], same: float) -> list[tuple[float, float]]:
    """Touching or overlapping pieces as one: what is left between them are the gaps."""
    out: list[list[float]] = []
    for a, b in spans:
        if out and a <= out[-1][1] + same:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


HABIT = GlassLine()
