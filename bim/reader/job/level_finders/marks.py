"""LevelMarkFinder: a text item that prints a level, tied to its line (design:
architecture/design/bim-reader-job.md, "Level finders as built")."""
from __future__ import annotations

from bim.bimmodel import Basis, Source, Value
from bim.reader.job.level_finders.dimensions import dimension_marks
from bim.reader.job.level_finders.names import level_lines, named_above
from bim.reader.job.level_finders.numbers import levels_in, whole_level_in
from bim.reader.job.level_finders.runs import ACROSS, UP, Run
from bim.reader.job.level_sheet import LevelSheet, TextItem
from bim.reader.job.levels import LevelCandidate
from bim.reader.tolerances import TOL


class LevelMarkFinder:
    id = "level_mark"

    def find(self, sheet: LevelSheet) -> list[LevelCandidate]:
        lines = level_lines(sheet)
        dimensions = None                  # worked out only when a bare number asks
        out = [self._mark(sheet, t, line, whole_level_in(t.text)) for t, line in named_above(sheet)]
        for t in sheet.texts:
            numbers, says_so = levels_in(t.text)
            if not numbers or t.turned:
                continue
            if not says_so:
                if dimensions is None:
                    dimensions = {m.text.id for axis in (ACROSS, UP) for m in dimension_marks(sheet, axis)}
                if t.id in dimensions:
                    continue
            line = _line_of(t, lines)
            if line is None:
                continue
            out += [self._mark(sheet, t, line, n) for n in numbers]
        return out

    @staticmethod
    def _mark(sheet: LevelSheet, t: TextItem, line: Run, metres: float) -> LevelCandidate:
        return LevelCandidate("L", line.at, t.centre[0], Value(metres, Basis.DIMENSIONED),
                              Source(sheet.drawing, sheet.page, "a printed level on its line"), t.text, t.id)


def _line_of(t: TextItem, lines: list[Run]) -> Run | None:
    """The line a level text sits on, under, or at the end of: the nearest up or down the page, within reach."""
    reach, beside = TOL["mark_reach"] * t.height, TOL["mark_beside"] * t.height
    near = [(abs(r.at - t.centre[1]), r.at, r.lo, r) for r in lines if abs(r.at - t.centre[1]) <= reach
            and r.lo - beside <= t.box[2] and t.box[0] <= r.hi + beside]
    return min(near, key=lambda n: n[:3])[3] if near else None
