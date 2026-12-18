"""TwoLineFinder: a wall drawn as two parallel lines of the sheet's wall weight (design: bim-reader.md). A line with
many look-alikes close by (same angle, same length: `pattern_*` in tolerances.json) is a pattern's dash, not a face."""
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
        lines = _not_pattern(lines, d.mm(TOL["pattern_radius_m"]))
        by_angle = defaultdict(list)
        for k, s in enumerate(lines):
            by_angle[round(angle_of(s.a, s.b)) % 180].append(k)
        slack = d.mm(TOL["same_line_m"])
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
                    if (k, side) not in nearest or _closer(apart, fa, nearest[(k, side)], slack):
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


def _closer(apart: float, face: tuple, best: tuple, slack: float) -> bool:
    """Nearer, or as near (to `same_line_m`) with a longer overlap: a face's other face beats the next wall's end
    that lies on the same line."""
    b_apart, _, (b_face, _, _) = best
    if apart < b_apart - slack:
        return True
    return abs(apart - b_apart) <= slack and math.dist(*face) > math.dist(*b_face) + slack


def _not_pattern(lines: list, radius: float) -> list:
    """Drop each line that has `pattern_min` or more look-alikes within `radius` of its middle: the same angle (to
    1 degree) and the same length (to `pattern_len`). Wall faces, ends and corners never come in such crowds."""
    def mid(s):
        return ((s.a[0] + s.b[0]) / 2, (s.a[1] + s.b[1]) / 2)
    cells: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    keys = []
    for k, s in enumerate(lines):
        m = mid(s)
        key = (round(angle_of(s.a, s.b)) % 180, int(m[0] // radius), int(m[1] // radius))
        keys.append(key)
        cells[key].append(k)
    keep = []
    for k, s in enumerate(lines):
        a, cx, cy = keys[k]
        m, n = mid(s), math.dist(s.a, s.b)
        like = 0
        for da in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in cells.get(((a + da) % 180, cx + dx, cy + dy), ()):
                        if j == k:
                            continue
                        t = lines[j]
                        if (abs(math.dist(t.a, t.b) - n) <= TOL["pattern_len"] * n
                                and math.dist(mid(t), m) <= radius):
                            like += 1
        if like < TOL["pattern_min"]:
            keep.append(s)
    return keep
