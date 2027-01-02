"""Whether two runs of a job say the very same (W1.550): each list and each question byte for byte, each draft cell by cell with its look.

    uv run python tools/same_runs.py BEFORE AFTER      # two folders with runs in them, as `proto/w1451/run.py` or `evals.replay` leaves them

Ends with 0 only where every file is in both and the same, and there is a draft. A run that stopped before its draft is named. A reading's mark is a hash of its
PDF, which a house drawn anew has anew: it is read over where the other side has it not, each where the run's own folders have it. So is how long the run was
at work, in the one line of the draft that says it, as no run takes as long as another. And the one line of the first sheet that says which making of the draft it is, and
when, is left out (W1.570). Nothing else is."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl

KINDS = ("list.json", "house.json", "question.json", "*.xlsx")
STOPS = ("gate1", "gate2", "list", "draft")          # a folder that holds one of them is a run

TOOK = re.compile(r"(?<=^The house took )[^,]+(?=, )")          # `bim/run/worked.py`
EDITION = re.compile(r"Edition \d+, \d{1,2} [A-Z][a-z]{2} \d{4}, \d\d:\d\d\.")           # `bim/run/view.py`: a row by itself


def cells(path: Path) -> dict:
    """Every cell of a workbook: its value, its format, its fill, its font, its comment and its link; and each sheet's merged cells and widths."""
    out = {}
    for k, s in enumerate(openpyxl.load_workbook(path).worksheets):
        rows = [row for row in s.iter_rows() if k or not (isinstance(row[0].value, str) and EDITION.fullmatch(row[0].value) and all(c.value is None for c in row[1:]))]
        out[s.title, "sheet"] = (len(rows), s.max_column, sorted(map(str, s.merged_cells.ranges)), {k: v.width for k, v in s.column_dimensions.items()}, s.sheet_state)
        out |= {(s.title, n, c.column): (TOOK.sub("(time)", c.value) if isinstance(c.value, str) else c.value, c.number_format, c.fill.fgColor.rgb, c.font.b, c.comment and c.comment.text, c.hyperlink and c.hyperlink.target)
                for n, row in enumerate(rows, 1) for c in row}
    return out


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
    books = seen = 0
    for k in sorted(a.keys() & b.keys()):
        if k.endswith(".xlsx"):
            x, y = cells(a[k]), cells(b[k])
            books, seen = books + 1, seen + len(x)
            if n := sum(x.get(c) != y.get(c) for c in x.keys() | y.keys()):
                bad.append(f"{n} cells not the same: {k}")
        elif plain(a[k].read_text(encoding="utf-8"), over_a) != plain(b[k].read_text(encoding="utf-8"), over_b):
            bad.append(f"not the same: {k}")
    none = [r for r in sorted(runs & others) if not any((before / r).glob("draft/**/*.xlsx"))]
    print("\n".join([*bad, *(f"stopped before its draft, in both: {r}" for r in none),
                     f"{len(runs & others)} runs, {books} drafts with {seen} cells, {len(a.keys() & b.keys()) - books} lists and questions: {len(bad)} not the same"]))
    return int(bool(bad or not books))


if __name__ == "__main__":
    sys.exit(main(*map(Path, sys.argv[1:3])))
