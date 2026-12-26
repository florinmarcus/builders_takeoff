"""Straight runs across or up a drawing: pieces of one line joined (a dash-dot line may be many short lines). Shared
geometry of the level finders."""
from __future__ import annotations

from dataclasses import dataclass

from bim.reader.job.level_sheet import LevelSheet
from bim.reader.tolerances import TOL

ACROSS, UP = 0, 1             # which axis a run goes along: x or y


@dataclass(frozen=True)
class Run:
    at: float                 # its place on the other axis, paper mm
    lo: float
    hi: float

    @property
    def length(self) -> float:
        return self.hi - self.lo


def runs(sheet: LevelSheet, axis: int, gap: float) -> list[Run]:
    """Lines square to the page within `run_slope_mm`, joined where they lie on one line at most `gap` mm apart."""
    other = 1 - axis
    pieces = sorted((round((s.a[other] + s.b[other]) / 2, 2), min(s.a[axis], s.b[axis]), max(s.a[axis], s.b[axis]))
                    for s in sheet.segments if abs(s.a[other] - s.b[other]) <= TOL["run_slope_mm"]
                    and abs(s.a[axis] - s.b[axis]) > TOL["run_slope_mm"])
    rows: list[list] = []
    for p in pieces:
        if rows and p[0] - rows[-1][0][0] <= TOL["run_same_mm"]:
            rows[-1].append(p)
        else:
            rows.append([p])
    out = []
    for row in rows:
        at, lo, hi = row[0][0], None, None
        for _, a, b in sorted(row, key=lambda p: (p[1], p[2])):
            if hi is not None and a - hi <= gap:
                hi = max(hi, b)
                continue
            if hi is not None:
                out.append(Run(at, lo, hi))
            lo, hi = a, b
        out.append(Run(at, lo, hi))
    return out
