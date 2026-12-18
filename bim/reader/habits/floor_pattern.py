"""Habit floor_pattern, seam A (design: architecture/design/bim-reader.md, "The habits as built"): a floor or
material pattern of short dashes. Its dashes are lines of a wall weight, so the two-line finder would pair them as
walls. A line with `pattern_min` or more look-alikes within `pattern_radius_m` of its middle (the same angle to 1
degree, the same length to `pattern_len`) is a dash; wall faces, ends and corners never come in such crowds.
Detect: those dashes; apply: they are marked not a wall face (the ink stays for every other finder). The rule as W1.173 wrote it in TwoLineFinder, moved unchanged.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace

from bim.reader.candidates import Drawing, angle_of
from bim.reader.habits.runner import Evidence, box_of
from bim.reader.tolerances import TOL


class FloorPattern:
    id = "floor_pattern"
    flavour = "floor_pattern"
    seam = "A"
    media = ("vector",)
    after = ()

    def detect(self, d: Drawing) -> Evidence | None:
        weights = d.profile.wall_weights
        if not weights:
            return None
        band = TOL["weight_band"]
        lo = d.mm(TOL["thickness_m"][0])
        segs = d.vectors.segments
        lines = [k for k, s in enumerate(segs) if k not in d.not_faces and math.dist(s.a, s.b) >= lo
                 and any(w * (1 - band) <= s.width <= w * (1 + band) for w in weights)]
        dashes = _dashes([segs[k] for k in lines], d.mm(TOL["pattern_radius_m"]))
        if not dashes:
            return None
        marks = tuple(lines[i] for i in dashes)
        return Evidence(self.id, tuple(sorted({segs[k].path for k in marks})),
                        box_of(p for k in marks for p in (segs[k].a, segs[k].b)), marks)

    def apply(self, d: Drawing, ev: Evidence) -> Drawing:
        return replace(d, not_faces=d.not_faces | frozenset(ev.marks))


def _dashes(lines: list, radius: float) -> list[int]:
    """The indices of the lines that have `pattern_min` or more look-alikes within `radius` of their middle."""
    def mid(s):
        return ((s.a[0] + s.b[0]) / 2, (s.a[1] + s.b[1]) / 2)
    cells: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    keys = []
    for k, s in enumerate(lines):
        m = mid(s)
        key = (round(angle_of(s.a, s.b)) % 180, int(m[0] // radius), int(m[1] // radius))
        keys.append(key)
        cells[key].append(k)
    out = []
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
        if like >= TOL["pattern_min"]:
            out.append(k)
    return out


HABIT = FloorPattern()
