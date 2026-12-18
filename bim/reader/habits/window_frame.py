"""Habit window_frame, seam B (design: architecture/design/bim-reader.md, "The habits as built"): a window's frame
drawn as two lines at a wall weight, from the wall's face part way in, across the opening. The finders read it as a
thin wall inside the real one. Detect: the finders' candidates (the items of seam B) in bands; a band lying inside
another band (parallel, between its faces, within its length), sharing one of its face lines, at most `frame_share`
of its thickness, at least `min_wall_m` long, and with `frame_gap` of its length over a gap between that band's own
candidates (an opening) is that wall's frame (the W1.176 rule, narrowed). Apply: the frame's candidates are dropped,
unless another band also holds them (a corner piece)."""
from __future__ import annotations

import math

from bim.reader.candidates import Drawing
from bim.reader.core.resolver import bands_of
from bim.reader.finders import FINDERS
from bim.reader.habits.runner import Evidence, box_of
from bim.reader.tolerances import TOL


class WindowFrame:
    id = "window_frame"
    flavour = "frame_lines"
    seam = "B"
    media = ("vector",)
    after = ("floor_pattern",)

    def detect(self, d: Drawing) -> Evidence | None:
        cands = [c for f in FINDERS for c in f.find(d)]       # the items of seam B, in their order
        bands = bands_of(cands, d.scale)
        by_id = {c.id: c for c in cands}
        same = TOL["same_line_m"]
        frames = []
        for f in bands:
            for w in bands:
                if w is f or not _inside(f, w, same):
                    continue
                if _uncovered(f, [by_id[i] for i in w.candidates], d.scale) >= TOL["frame_gap"] * f.length:
                    frames.append(f)
                    break
        if not frames:
            return None
        keep = {i for b in bands if b not in frames for i in b.candidates}    # a corner piece serves the wall too
        drop = {i for f in frames for i in f.candidates} - keep
        marks = tuple(k for k, c in enumerate(cands) if c.id in drop)
        pts = [p for k in marks for p in (*cands[k].face_a, *cands[k].face_b)]
        return Evidence(self.id, tuple(sorted({p for k in marks for p in cands[k].primitives})), box_of(pts), marks)

    def apply(self, items: list, ev: Evidence) -> list:
        drop = set(ev.marks)
        return [c for k, c in enumerate(items) if k not in drop]


def _m(p, scale: int) -> tuple[float, float]:
    return (p[0] * scale / 1000.0, -p[1] * scale / 1000.0)


def _inside(f, w, same: float) -> bool:
    """f parallel to w, between w's faces, sharing one of them, thinner, and within w's length."""
    if abs(f.u[0] * w.u[0] + f.u[1] * w.u[1]) < math.cos(math.radians(TOL["parallel_deg"])):
        return False
    sign = 1.0 if f.w[0] * w.w[0] + f.w[1] * w.w[1] > 0 else -1.0
    t0, t1 = sorted((f.t0 * sign, f.t1 * sign))
    shares = abs(t0 - w.t0) <= same or abs(t1 - w.t1) <= same
    return (shares and t0 >= w.t0 - same and t1 <= w.t1 + same and t1 - t0 <= TOL["frame_share"] * w.thickness
            and f.length >= TOL["min_wall_m"]
            and f.s0 >= w.s0 - same and f.s1 <= w.s1 + same)


def _span(c, u, scale: int) -> tuple[float, float]:
    s = [q[0] * u[0] + q[1] * u[1] for q in (_m(p, scale) for p in (*c.face_a, *c.face_b))]
    return min(s), max(s)


def _uncovered(f, own: list, scale: int) -> float:
    """How much of f's length lies where none of the wall's own candidates runs."""
    spans = sorted(_span(c, f.u, scale) for c in own)
    left, at = 0.0, f.s0
    for a, b in spans:
        if b <= at:
            continue
        if a > at:
            left += min(a, f.s1) - at
        at = max(at, b)
        if at >= f.s1:
            break
    return left + max(0.0, f.s1 - at)


HABIT = WindowFrame()
