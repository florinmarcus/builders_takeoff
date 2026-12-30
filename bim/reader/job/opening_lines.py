"""The level lines beside one opening on an elevation, and the sign that two of them close round a hole (design:
architecture/design/heights-off-elevations.md). Pixels in, rows and columns out; no AI, no metres but the scale.

`grey`: rows from the top, 0 black to 255 white, a drawing in lines and a pasted picture alike, the printed words left out.
"""
from __future__ import annotations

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
    """The columns of the two uprights, one near each tick, that run from the head line to the foot line with no gap but
    one a printed tag can make; None: they do not, so the two lines do not close round a hole."""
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
    sides = []
    for tick, inside in ((left, 1), (right, -1)):
        cols = [int(c) for c in np.flatnonzero(good) if abs(c - tick) <= out and (middle - c) * inside > 0]
        if not cols:
            return None
        sides.append(min(cols) if inside > 0 else max(cols))
    return float(sides[0]), float(sides[1])


def _whole(there: NDArray[np.bool_], tag: float) -> bool:
    """One column from head to foot: all there but its longest gap, and that no longer than a tag."""
    at = np.flatnonzero(there)
    gap = int(np.diff(at).max()) - 1
    return gap <= tag and len(at) >= WHOLE * (len(there) - gap)
