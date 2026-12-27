"""How two sheets of one floor line up: a shift, from the labels both print (grid lines, room numbers), then checked and trued on the walls. No fit, no
shift: nothing is carried from one to the other (design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import math
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt

VOTE_M = 0.15                 # labels printed for one thing on both sheets give shifts this close
LABELS = 3                    # labels that must agree, each way,
TRIES = 6                     # the shifts most labels agree on are tried on the walls, this many each way,
CLEAR = 1.5                   # and the best lays this many times as much wall on drawn lines as any other
REPEAT = 4                    # a text printed more often than this on a sheet names no place
ROUND = 0.25                  # labels count on the plan and this part of its longer side round it: the grid's, not the title block's
STRAY = 0.02                  # this part of the walls' ends may lie anywhere: a wall read wrong
STEP_M = 0.005
ON_M = 0.010                  # a wall's face and the line drawn for it, once trued
SQUARE_DEG = 1.0
SHARE = 0.5                   # more than this part of the wall faces must be drawn on the other sheet
LONG_M = 0.5

Label = tuple[str, Pt]


@dataclass(frozen=True)
class Fit:
    """`shift`: from the first sheet to the second, metres. `labels`: how many agree across and up. `share`: the part of the first sheet's wall
    faces, where the second sheet draws the floor, that have a line drawn on them there. `why`: why there is no fit."""
    ok: bool
    shift: Pt
    labels: tuple[int, int]
    share: float
    why: str = ""


def fit(labels: Sequence[Label], faces: Sequence[Line], labels2: Sequence[Label], drawn2: Sequence[Line]) -> Fit:
    """`faces`: the wall faces held from the first sheet; `drawn2`: every line of the second. Both in metres at the sheet's own scale, the
    same way up; sheets turned against each other do not fit."""
    if not faces:
        return Fit(False, (0.0, 0.0), (0, 0), 0.0, "no walls are held")
    ends = [sorted(p[i] for s in faces for p in s) for i in (0, 1)]
    cut = round(STRAY * len(ends[0]))
    lo, hi = [e[cut] for e in ends], [e[-1 - cut] for e in ends]
    by = ROUND * max(hi[0] - lo[0], hi[1] - lo[1])
    labels = [(t, p) for t, p in labels if all(lo[i] - by <= p[i] <= hi[i] + by for i in (0, 1))]
    votes = [_votes(labels, labels2, i) for i in (0, 1)]
    if not all(votes):
        return Fit(False, (0.0, 0.0), (0, 0), 0.0, "fewer than three labels agree")
    long = [f for f in faces if g.length(f) >= LONG_M]
    tried = sorted((_on_walls(long, labels2, drawn2, across, up) for across in votes[0] for up in votes[1]), key=lambda f: -f.share)
    best = tried[0]
    other = next((f.share for f in tried[1:] if math.dist(f.shift, best.shift) > 2 * VOTE_M), 0.0)
    if best.share <= SHARE:
        return replace(best, ok=False, why=f"only {best.share:.0%} of the walls are drawn there")
    if best.share < CLEAR * other:
        return replace(best, ok=False, why=f"{best.share:.0%} of the walls are drawn there, and {other:.0%} at another place")
    return best


def _on_walls(long: Sequence[Line], labels2: Sequence[Label], drawn2: Sequence[Line], across, up) -> Fit:
    """The fit with these two votes: walls up the sheet true the shift across, level walls the shift up."""
    rough = (across[0], up[0])
    spots = [p for t, p in labels2 if t in across[1] | up[1]]
    box = [(min(p[i] for p in spots), max(p[i] for p in spots)) for i in (0, 1)]
    got = []
    for i in (0, 1):
        here = [f for f in long if g.angle_between_deg(f, ((0, 0), (0, 1) if i == 0 else (1, 0))) <= SQUARE_DEG
                and all(box[j][0] - LONG_M <= g.midpoint(*f)[j] + rough[j] <= box[j][1] + LONG_M for j in (0, 1))]
        got.append(_trued(here, drawn2, i, rough))
    return Fit(True, (got[0][0], got[1][0]), (len(across[1]), len(up[1])), min(got[0][1], got[1][1]))


def _votes(one: Sequence[Label], two: Sequence[Label], i: int) -> list[tuple[float, set[str]]]:
    """The shifts along axis `i` that most labels agree on, best first, each with its labels."""
    places = []
    for labels in (one, two):
        at: dict[str, list[float]] = defaultdict(list)
        for t, p in labels:
            at[t].append(p[i])
        places.append({t: ps for t, ps in at.items() if len(ps) <= REPEAT})
    shifts = sorted((q - p, t) for t in places[0].keys() & places[1].keys() for p in places[0][t] for q in places[1][t])
    groups = []
    for n, (s, _) in enumerate(shifts):
        near = shifts[n:bisect_right(shifts, (s + VOTE_M, "\uffff"))]
        groups.append((near[len(near) // 2][0], {t for _, t in near}))
    out: list[tuple[float, set[str]]] = []
    for v in sorted(groups, key=lambda v: -len(v[1])):
        if len(v[1]) >= LABELS and len(out) < TRIES and all(abs(v[0] - o[0]) > 2 * VOTE_M for o in out):
            out.append(v)
    return out


def _trued(faces: Sequence[Line], drawn2: Sequence[Line], i: int, rough: tuple[float, float]) -> tuple[float, float]:
    """The shift along axis `i` near the rough one that lays most wall length on drawn lines, and that part of the length."""
    j = 1 - i
    whole = sum(g.length(f) for f in faces)
    if whole == 0:
        return rough[i], 0.0
    lines: dict[int, list[tuple[float, float, float]]] = defaultdict(list)
    for a, b in drawn2:
        if abs(a[i] - b[i]) <= ON_M / 2 and abs(a[j] - b[j]) > ON_M:
            at = (a[i] + b[i]) / 2
            lines[round(at / ON_M)].append((at, *sorted((a[j], b[j]))))
    best = (-1.0, 0.0, rough[i])
    n = round(2 * VOTE_M / STEP_M)
    for step in range(-n, n + 1):
        s, on = rough[i] + step * STEP_M, 0.0
        for f in faces:
            at = g.midpoint(*f)[i] + s
            lo, hi = sorted(p[j] + rough[j] for p in f)
            key = round(at / ON_M)
            spans = sorted((max(a, lo - VOTE_M), min(b, hi + VOTE_M)) for c in (key - 1, key, key + 1) for x, a, b in lines[c]
                           if abs(x - at) <= ON_M and b > lo and a < hi)
            end = lo - VOTE_M
            for a, b in spans:
                on += max(0.0, b - max(a, end))
                end = max(end, b)
        best = max(best, (round(min(on / whole, 1.0), 6), -abs(step), s))
    return best[2], best[0]


__all__ = ["Fit", "fit"]
