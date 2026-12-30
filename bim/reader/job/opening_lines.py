"""The level lines beside one opening on an elevation, and the sign that two of them close round a hole (design:
architecture/design/heights-off-elevations.md). Pixels in, rows and columns out; no AI, no metres but the scale.

`grey`: rows from the top, 0 black to 255 white, a drawing in lines and a pasted picture alike, the printed words left out.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
from numpy.typing import NDArray

Grey = NDArray[np.float64]

STEP = 6.0             # a level line: the middle of the strip changes by this much of 255 from one row to the next
APART_PX = 3           # two lines nearer than this are one
MIDDLE = 0.2           # the strip's middle leaves out this part of its width at each side
UPRIGHT = 24.0         # an upright: a change of this much from one side of a column to the other
WHOLE = 0.95           # it runs over this part of the way from head to foot, a tag printed over it left out
TAG_M = 0.35           # a tag hides no more of it than this in one piece
END_M = 0.03           # and it is there, with no gap, this near to each of them
OUT_M = 0.35           # uprights are looked for this far outside and inside the ticks
WIDTH_M = 0.2          # the frame is as wide as the plan's opening, within this: 0.1 m a side
LEAST_M, MOST_M = 0.3, 8.0   # a frame is no smaller either way, and no wider
ONE_M = 0.025          # uprights nearer than this are one; heads or feet farther apart than this are two


def level_lines(grey: Grey, left: float, right: float) -> tuple[float, ...]:
    """The rows, from the top, where the middle between two columns changes from dark to light or back."""
    w = right - left
    mid = grey[:, max(0, int(left + MIDDLE * w)):max(1, int(right - MIDDLE * w))].mean(1)
    change = np.abs(np.diff(np.convolve(np.pad(mid, 1, mode="edge"), np.ones(3) / 3, "valid")))
    rows: list[float] = []
    for i in range(len(change)):
        near = change[max(0, i - 2):i + 3]
        if change[i] < STEP or change[i] < near.max():
            continue
        at = i + 0.5 + float((near * (np.arange(len(near)) - min(i, 2))).sum() / near.sum())
        if not rows or at - rows[-1] >= APART_PX:
            rows.append(at)
    return tuple(rows)


def ring(grey: Grey, head: float, foot: float, left: float, right: float, m_per_px: float) -> tuple[float, float] | None:
    """The columns of the frame's two sides: of the uprights near each tick that run from the head line to the foot line, with no gap but
    one a printed tag can make, of the pairs as wide as the plan's
    opening the one nearest the ticks. None: there is none; or two frames stand there side by side, overlapping, with another head or
    foot. An outline inside another is one opening: a frame and the band round it."""
    top, end = round(head) + 1, round(foot) - 1
    out, tail = OUT_M / m_per_px, max(1, round(END_M / m_per_px))
    if end - top < 2 * tail:
        return None
    part = grey[top:end]
    edge = np.zeros(part.shape, bool)
    edge[:, 1:-1] = np.abs(part[:, 2:] - part[:, :-2]) >= UPRIGHT
    good = edge[:tail].all(0) & edge[-tail:].all(0)
    for c in np.flatnonzero(good):
        good[c] = _whole(edge[:, c], TAG_M / m_per_px)
    middle = (left + right) / 2
    near = [[c for c in _uprights(good, ONE_M / m_per_px) if abs(c - tick) <= out and (middle - c) * inside > 0] for tick, inside in ((left, 1), (right, -1))]
    fit = [(a, b) for a in near[0] for b in near[1] if abs(b - a - (right - left)) * m_per_px <= WIDTH_M]
    one = ONE_M / m_per_px
    rings = [(a, b, top_a, end_a) for a, b in fit for (top_a, end_a), (top_b, end_b) in [(_ends(grey, a, head, foot, one), _ends(grey, b, head, foot, one))]
             if abs(top_a - top_b) <= one and abs(end_a - end_b) <= one]
    for (a, b, top, end), (c, d, up, down) in combinations(rings, 2):
        nested = (a - c) * (b - d) <= 0
        if not nested and (abs(top - up) > one or abs(end - down) > one):
            return None
    return min(fit, key=lambda p: max(abs(p[0] - left), abs(p[1] - right)), default=None)


def _ends(grey: Grey, col: float, head: float, foot: float, one: float) -> tuple[int, int]:
    """Where an upright that runs from head to foot really ends, above and below."""
    lo, hi = max(1, round(col) - 2), min(grey.shape[1] - 1, round(col) + 3)
    there = (np.abs(grey[:, lo + 1:hi + 1] - grey[:, lo - 1:hi - 1]) >= UPRIGHT).any(1)
    top, end = round(head) + 1, round(foot) - 1
    while top > 0 and there[max(0, top - round(one)):top].any():
        top -= 1
    while end < len(there) and there[end:end + round(one)].any():
        end += 1
    return top, end


def _uprights(good: NDArray[np.bool_], one: float) -> list[float]:
    """The middles of the runs of columns that hold: a drawn line has two edges, so a run is one line."""
    runs: list[list[int]] = []
    for c in np.flatnonzero(good).tolist():
        if runs and c - runs[-1][-1] <= one:
            runs[-1].append(c)
        else:
            runs.append([c])
    return [(r[0] + r[-1]) / 2 for r in runs]


def _whole(there: NDArray[np.bool_], tag: float) -> bool:
    """One column from head to foot: all there but its longest gap, and that no longer than a tag."""
    at = np.flatnonzero(there)
    gap = int(np.diff(at).max()) - 1
    return gap <= tag and len(at) >= WHOLE * (len(there) - gap)


def frames(grey: Grey, m_per_px: float) -> list[tuple[float, float, float, float]]:
    """Upright frames on a whole elevation: left and right column, head and foot row. Two uprights with one head and one foot, each
    with no gap but one a printed tag can make. Many are no opening: `opening_side` asks which stand where the plan has one."""
    one, least, tag = max(1, round(ONE_M / m_per_px)), LEAST_M / m_per_px, TAG_M / m_per_px
    edge = np.zeros((grey.shape[0] + 2, grey.shape[1]), np.int8)
    edge[1:-1, 1:-1] = np.abs(grey[:, 2:] - grey[:, :-2]) >= UPRIGHT
    turn = np.diff(edge, axis=0)
    ups: list[tuple[int, int, int]] = []                              # column, head, foot
    for c in np.flatnonzero(edge.any(0)).tolist():
        starts, ends = np.flatnonzero(turn[:, c] == 1).tolist(), np.flatnonzero(turn[:, c] == -1).tolist()
        for i, (a, b) in enumerate(zip(starts, ends, strict=True)):
            if b - a >= least:
                ups.append((c, a, b))
            if i and a - ends[i - 1] <= tag and b - starts[i - 1] >= least and min(b - a, ends[i - 1] - starts[i - 1]) >= one:
                ups.append((c, starts[i - 1], b))
    lines: list[list[tuple[int, int, int]]] = []
    for u in sorted(ups):
        near = next((x for x in reversed(lines) if u[0] - x[-1][0] <= 2 and abs(u[1] - x[0][1]) <= one and abs(u[2] - x[0][2]) <= one), None)
        if near:
            near.append(u)
        else:
            lines.append([u])
    mid = [tuple(sum(v) / len(v) for v in zip(*x, strict=True)) for x in lines]
    out = []
    for i, (c, a, b) in enumerate(mid):
        for d, e, f in mid[i + 1:]:
            if LEAST_M <= (d - c) * m_per_px <= MOST_M and abs(a - e) <= one and abs(b - f) <= one:
                out.append((c, d, (a + e) / 2, (b + f) / 2))
    return out
