"""HatchFinder: a wall drawn as a closed outline with hatch lines inside (design: bim-reader.md, "Row 1 as built")."""
from __future__ import annotations

import math

from bim.reader.candidates import Drawing, WallCandidate, angle_of
from bim.reader.finders.geometry import diff, inside, is_rect
from bim.reader.tolerances import TOL


class HatchFinder:
    id = "hatch"

    def find(self, d: Drawing) -> list[WallCandidate]:
        angles = d.profile.hatch_angles
        if not angles:
            return []
        wall_mm = d.mm(TOL["min_wall_m"])
        hatch = [s for s in d.vectors.segments if 0 < math.dist(s.a, s.b) < wall_mm
                 and min(diff(angle_of(s.a, s.b), a) for a in angles) <= TOL["hatch_deg"]]
        lo, hi = (d.mm(v) for v in TOL["thickness_m"])
        out = []
        for o in d.vectors.outlines:
            if not is_rect(o.corners):
                continue
            c = o.corners
            sides = [math.dist(c[0], c[1]), math.dist(c[1], c[2])]
            thick = min(sides)
            if not (lo <= thick <= hi):
                continue
            xs, ys = [p[0] for p in c], [p[1] for p in c]
            tol = TOL["inside_mm"]
            n = 0
            for s in hatch:
                if not (min(xs) - tol <= s.a[0] <= max(xs) + tol and min(ys) - tol <= s.a[1] <= max(ys) + tol):
                    continue
                if inside(s.a, c, tol) and inside(s.b, c, tol):
                    n += 1
                    if n >= TOL["hatch_min"]:
                        break
            if n < TOL["hatch_min"]:
                continue
            k = 0 if sides[0] >= sides[1] else 1           # faces: the long sides
            fa, fb = (c[k], c[k + 1]), (c[(k + 3) % 4], c[(k + 2) % 4])
            out.append(WallCandidate(f"hatch:{o.path}", self.id, "unknown", fa, fb, (o.path,), "hatch"))
        return out
