"""The step of the grid a sheet's lines are drawn on (W1.354): the noise in every length measured on that sheet.

A PDF printer rounds each line's ends to a fixed grid, so a face lies up to half a step off, and a thickness, one face to
the other, up to one step. Plain code. Design: architecture/design/bim-reader-job.md, "The step of a sheet's grid".
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from bim.reader.sheet_vectors import Segment

ROUNDED_MM = 0.0001          # `sheet_vectors` rounds a point to this: two values this close are one
FEW = 50                     # fewer gaps than this between neighbouring line ends: no step is told from so little
ALIKE_MM = 0.0011            # gaps this close are the same gap
OFF_MM = 0.0006              # a gap this near a whole number of steps lies on the grid
FINEST_MM = 0.005            # a finer step cannot be told from the rounding, and is no noise that matters
SHARE = 0.80                 # at least this much of the gaps lie on the grid, or it is no grid


def grid_step(segments: Iterable[Segment]) -> float | None:
    """The step in paper mm: the commonest gap between neighbouring line ends, across and up the sheet together, when nearly
    all the gaps are whole numbers of it. None: no such step, so nobody may lean on one."""
    ends = [p for s in segments for p in (s.a, s.b)]
    gaps = []
    for way in (0, 1):
        at = sorted({p[way] for p in ends})
        gaps += [b - a for a, b in zip(at, at[1:]) if b - a > 2 * ROUNDED_MM]
    if len(gaps) < FEW:
        return None
    common = Counter(round(x, 3) for x in gaps).most_common(1)[0][0]
    alike = [x for x in gaps if abs(x - common) <= ALIKE_MM]
    step = sum(alike) / len(alike) if alike else 0.0
    if step < FINEST_MM:
        return None
    return step if sum(abs(x - step * round(x / step)) <= OFF_MM for x in gaps) >= SHARE * len(gaps) else None
