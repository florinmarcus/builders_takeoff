"""A level printed as two texts on one line: its name above the line, a bare whole number under it (design:
architecture/design/bim-reader-job.md, "Level finders as built"). Read by the level mark finder, and by the dimension
finder so the number is not taken for a height of the chain beside it."""
from __future__ import annotations

from bim.reader.job.level_finders.numbers import names_a_level, whole_level_in
from bim.reader.job.level_finders.runs import ACROSS, Run, runs
from bim.reader.job.level_sheet import LevelSheet, TextItem
from bim.reader.tolerances import TOL


def level_lines(sheet: LevelSheet) -> list[Run]:
    """Every line a level mark may sit on, the dashes of one line joined."""
    return [r for r in runs(sheet, ACROSS, TOL["dash_gap_mm"]) if r.length >= TOL["mark_line_min_mm"]]


def named_above(sheet: LevelSheet) -> list[tuple[TextItem, Run]]:
    """(the number's text, its line) for each number under a line whose name stands above it at the same left edge."""
    names = [t for t in sheet.texts if not t.turned and names_a_level(t.text)]
    if not names:
        return []
    out, lines = [], level_lines(sheet)
    for number in sheet.texts:
        if number.turned or whole_level_in(number.text) is None:
            continue
        h, y = number.height, number.centre[1]
        for name in names:
            if abs(name.box[0] - number.box[0]) > TOL["name_edge"] * h or not 0 < y - name.centre[1] <= TOL["mark_reach"] * h:
                continue
            between = [r for r in lines if name.centre[1] < r.at < y and r.lo <= number.box[0] and r.hi >= number.box[2]]
            if between:
                out.append((number, max(between, key=lambda r: (r.length, -r.at))))
                break
    return out
