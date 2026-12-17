"""TwoLineFinder: a wall drawn as two parallel lines of the sheet's wall weight (design: bim-reader.md)."""
from __future__ import annotations

import math
from collections import defaultdict

from bim.reader.candidates import Drawing, WallCandidate, angle_of
from bim.reader.finders.geometry import face_pair
from bim.reader.tolerances import TOL


class TwoLineFinder:
    id = "two-line"

    def find(self, d: Drawing) -> list[WallCandidate]:
        weights = d.profile.wall_weights
        if not weights:
            return []
        band = TOL["weight_band"]
        lo, hi = (d.mm(v) for v in TOL["thickness_m"])
        lines = [s for s in d.vectors.segments if math.dist(s.a, s.b) >= lo
                 and any(w * (1 - band) <= s.width <= w * (1 + band) for w in weights)]
        by_angle = defaultdict(list)
        for k, s in enumerate(lines):
            by_angle[round(angle_of(s.a, s.b)) % 180].append(k)
        nearest: dict[tuple[int, int], tuple[float, int, tuple]] = {}   # (line, side) -> (apart, other, pair)
        for k, s in enumerate(lines):
            b = round(angle_of(s.a, s.b)) % 180
            for nb in ((b - 1) % 180, b, (b + 1) % 180):
                for j in by_angle[nb]:
                    if j == k:
                        continue
                    got = face_pair((s.a, s.b), (lines[j].a, lines[j].b), lo, hi, d.mm(TOL["same_line_m"]))
                    if got is None:
                        continue
                    fa, fb, apart = got
                    n = math.dist(s.a, s.b)
                    u = ((s.b[0] - s.a[0]) / n, (s.b[1] - s.a[1]) / n)
                    side = 1 if (fb[0][0] - fa[0][0]) * -u[1] + (fb[0][1] - fa[0][1]) * u[0] > 0 else -1
                    if (k, side) not in nearest or apart < nearest[(k, side)][0]:
                        nearest[(k, side)] = (apart, j, got)
        out, done = [], set()
        for (k, side), (_, j, (fa, fb, _)) in sorted(nearest.items()):
            back = [v for (kk, sd), v in nearest.items() if kk == j and v[1] == k]
            if not back or (min(k, j), max(k, j)) in done:
                continue
            done.add((min(k, j), max(k, j)))
            out.append(WallCandidate(f"two-line:{lines[k].path}+{lines[j].path}", self.id, "unknown", fa, fb,
                                     (lines[k].path, lines[j].path), f"two lines {lines[k].width:.2f} mm"))
        return out
