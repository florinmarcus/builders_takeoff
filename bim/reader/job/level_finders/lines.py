"""LevelLineFinder: a long line across the drawing (ground, a floor, eaves, a parapet), with no number of its own
(design: architecture/design/bim-reader-job.md, "Level finders as built")."""
from __future__ import annotations

from bim.bimmodel import Source
from bim.reader.job.level_finders.runs import ACROSS, Run, runs
from bim.reader.job.level_sheet import LevelSheet
from bim.reader.job.levels import LevelCandidate
from bim.reader.tolerances import TOL


class LevelLineFinder:
    id = "level_line"

    def find(self, sheet: LevelSheet) -> list[LevelCandidate]:
        least = TOL["level_line_share"] * (sheet.box[2] - sheet.box[0])
        lines = [r for r in runs(sheet, ACROSS, TOL["dash_gap_mm"]) if r.length >= least]
        return [LevelCandidate("H", r.at, r.lo, None, Source(sheet.drawing, sheet.page, "a long level line"))
                for r in _not_in_a_pattern(lines)]


def _not_in_a_pattern(lines: list[Run]) -> list[Run]:
    """Without the lines of a pattern (brick courses, boarding): `pattern_min` or more, evenly spaced."""
    lines = sorted(lines, key=lambda r: (r.at, r.lo))
    drop: set[int] = set()
    start = 0
    for k in range(1, len(lines) + 1):
        even = k < len(lines) and (k - start < 2 or abs((lines[k].at - lines[k - 1].at)
                                                        - (lines[start + 1].at - lines[start].at))
                                   <= TOL["run_same_mm"] * 2)
        if even:
            continue
        if k - start >= TOL["pattern_min"]:
            drop |= set(range(start, k))
        start = k - 1
    return [r for i, r in enumerate(lines) if i not in drop]
