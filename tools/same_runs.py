"""What moved between two runs of a job (W1.550): each list and each question byte for byte, each draft cell by cell with its look.

    uv run python tools/same_runs.py BEFORE AFTER      # two folders with runs in them, as `proto/w1451/run.py` or `evals.replay` leaves them

Ends with 0 only where every file is in both, nothing moved, and there is a draft. What only the later draft has is told apart, as "only new" (W1.592): a
line of its first sheet, a sheet, a column of room numbers. A line that is gone or has other words moved. A run that stopped before its draft is named. A
reading's mark is a hash of its PDF, which a house drawn anew has anew: it is read over where the other side has it not, each where the run's own folders
have it. So is how long the run was at work, in the one line of the draft that says it, as no run takes as long as another. And the one line of the first
sheet that says which making of the draft it is, and when, is left out (W1.570). Nothing else is."""
from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import openpyxl
from openpyxl.cell.cell import Cell
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

KINDS = ("list.json", "house.json", "question.json", "*.xlsx")
STOPS = ("gate1", "gate2", "list", "draft")          # a folder that holds one of them is a run

TOOK = re.compile(r"(?<=^The house took )[^,]+(?=, )")          # `bim/run/worked.py`
EDITION = re.compile(r"Edition \d+, \d{1,2} [A-Z][a-z]{2} \d{4}, \d\d:\d\d\.")           # `bim/run/view.py`: a row by itself


HEADS = 3                                 # the row of a sheet's heads
ADDED = {"On the picture", "Rooms on the picture"}              # columns that a draft made before W1.587 has not


@dataclass(frozen=True)
class Book:
    """A workbook as it is compared. `first`: the rows of its first sheet, a note each, with the look of their cells. `cells`: of every other sheet, by its name,
    its row and its column; and by "sheet" its merged cells and widths. `columns`: those of `ADDED` that it has."""
    first: tuple[tuple, ...]
    cells: dict[str, dict]
    columns: frozenset[str]


def book(path: Path, but: frozenset[str] = frozenset()) -> Book:
    """`but`: the heads of columns that are read over, as the draft before had none."""
    first, *rest = openpyxl.load_workbook(path).worksheets
    notes = tuple(tuple(_look(c) for c in row if c.value is not None) for row in first.iter_rows())
    heads = {str(c.value) for s in rest for row in s.iter_rows(min_row=HEADS, max_row=HEADS) for c in row}
    out = {}
    for s in rest:
        _without(s, but)
        out[s.title] = {"sheet": (s.max_row, s.max_column, sorted(map(str, s.merged_cells.ranges)), {k: v.width for k, v in s.column_dimensions.items()}, s.sheet_state),
                        **{(c.row, c.column): _look(c) for row in s.iter_rows() for c in row}}
    return Book(tuple(x for x in notes if x and not (len(x) == 1 and isinstance(x[0][0], str) and EDITION.fullmatch(x[0][0]))), out, frozenset(heads & ADDED))


def _look(c: Cell) -> tuple:
    """A cell's value, its format, its fill, its font, its comment and its link."""
    return (TOOK.sub("(time)", c.value) if isinstance(c.value, str) else c.value, c.number_format, c.fill.fgColor.rgb, c.font.b, c.comment and c.comment.text,
            c.hyperlink and c.hyperlink.target)


def laid(a: Path, b: Path) -> tuple[list[str], list[str], int]:
    """Two drafts beside each other: what moved, and what only the later one has, each in words; and how many cells were looked at."""
    x, y = book(a), book(b)
    if new := y.columns - x.columns:                          # one that was there and is gone moves
        y = book(b, new)
    gone, more = Counter(x.first) - Counter(y.first), Counter(y.first) - Counter(x.first)
    moved = [f"a line of the first sheet is gone, or other: {_short(r)}" for r in gone]
    if not gone and [r for r in x.first if r in y.first] != [r for r in y.first if r in x.first]:
        moved.append("the lines of the first sheet stand in another order")
    moved += [f"the sheet is gone: {name}" for name in x.cells if name not in y.cells]
    for name in (n for n in x.cells if n in y.cells):
        p, q = x.cells[name], y.cells[name]
        if n := sum(p.get(c) != q.get(c) for c in p.keys() | q.keys()):
            moved.append(f"{n} cells not the same, on the sheet {name}")
    only = [*(f"the column '{n}'" for n in sorted(new)), *(f"the sheet '{n}'" for n in y.cells if n not in x.cells), *(f"on the first sheet: {_short(r)}" for r in more)]
    return moved, only, len(x.first) + sum(map(len, x.cells.values()))


def _short(row: tuple) -> str:
    words = " ".join(str(c[0]) for c in row)
    return words if len(words) <= 90 else f"{words[:90]} ..."


def _without(s: Worksheet, heads: frozenset[str]) -> None:
    """Takes these columns out of a sheet, and out of the widths and the merged rows, which openpyxl leaves as they were."""
    for at in [c.column for row in s.iter_rows(min_row=HEADS, max_row=HEADS) for c in row if c.value in heads]:
        wide, merged = {column_index_from_string(k): v.width for k, v in s.column_dimensions.items()}, list(s.merged_cells.ranges)
        for m in merged:
            s.unmerge_cells(str(m))
        s.delete_cols(at)
        for m in merged:
            s.merge_cells(start_row=m.min_row, end_row=m.max_row, start_column=m.min_col, end_column=m.max_col - (m.max_col >= at))
        s.column_dimensions.clear()
        for n, w in wide.items():
            if n != at:
                s.column_dimensions[get_column_letter(n - (n > at))].width = w


def marks(run: Path) -> dict[str, str]:
    """What stands for each mark of a run: whose it is."""
    return {p.name: f"(mark of {p.parent.name})" for p in (*run.glob("floors/*/*"), *run.glob("job/*")) if p.is_dir()}


def runs_in(at: Path) -> set[Path]:
    return {p.parent for of in STOPS for p in at.rglob(of) if p.is_dir()}


def files(at: Path, over: dict[str, str]) -> dict[str, Path]:
    """Each file that is compared, by its name with nothing in it that is read over."""
    out: dict[str, Path] = {}
    for p in sorted(p for kind in KINDS for p in at.rglob(kind)):
        if (name := plain(p.relative_to(at).as_posix(), over)) in out:
            sys.exit(f"Stopped: {name} stands twice in one folder, for two readings of one floor, and which goes beside which is not known")
        out[name] = p
    return out


def plain(text: str, over: dict[str, str]) -> str:
    for a, b in sorted(over.items(), key=lambda x: -len(x[0])):
        text = text.replace(a, b)
    return text


def main(before: Path, after: Path) -> int:
    its, theirs = ({k: v for run in runs_in(at) for k, v in marks(run).items()} for at in (before, after))
    over_a, over_b = ({str(at.resolve()): "", **{k: v for k, v in its_.items() if k not in others_}} for at, its_, others_ in ((before, its, theirs), (after, theirs, its)))
    a, b = files(before, over_a), files(after, over_b)
    runs, others = ({r.relative_to(at).as_posix() for r in runs_in(at)} for at in (before, after))
    bad = [f"in one alone: {k}" for k in sorted(a.keys() ^ b.keys())] + [f"a run in one alone: {r}" for r in sorted(runs ^ others)]
    books, seen, only = 0, 0, []
    for k in sorted(a.keys() & b.keys()):
        if k.endswith(".xlsx"):
            moved, new, n = laid(a[k], b[k])
            books, seen = books + 1, seen + n
            bad += [f"moved: {k}: {x}" for x in moved]
            only += [f"only new: {k}: {x}" for x in new]
        elif plain(a[k].read_text(encoding="utf-8"), over_a) != plain(b[k].read_text(encoding="utf-8"), over_b):
            bad.append(f"moved: {k}")
    none = [r for r in sorted(runs & others) if not any((before / r).glob("draft/**/*.xlsx"))]
    print("\n".join([*bad, *only, *(f"stopped before its draft, in both: {r}" for r in none),
                     f"{len(runs & others)} runs, {books} drafts with {seen} cells, {len(a.keys() & b.keys()) - books} lists and questions: {len(bad)} moved, {len(only)} only new"]))
    return int(bool(bad or not books))


if __name__ == "__main__":
    sys.exit(main(*map(Path, sys.argv[1:3])))
