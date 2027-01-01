"""Whether two runs of a job say the very same (W1.550): each list byte for byte, each draft cell by cell with its look, each answer's question too.

    uv run python tools/same_runs.py BEFORE AFTER      # two folders of runs, as `proto/w1451/run.py` or `evals.replay` leaves them; prints counts alone"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl

MARK = re.compile(r"(?<![0-9a-f])[0-9a-f]{10}(?![0-9a-f])")            # of a reading: a hash of its PDF, which a house drawn anew has anew
TEXT = ("list/**/*.json", "gate*/**/question.json")


def cells(path: Path) -> dict:
    """Every cell of a workbook: its value, its format, its fill, its font, its comment and its link; and each sheet's merged cells and widths."""
    out = {}
    for s in openpyxl.load_workbook(path).worksheets:
        out[s.title, "sheet"] = (s.dimensions, sorted(map(str, s.merged_cells.ranges)), {k: v.width for k, v in s.column_dimensions.items()}, s.sheet_state)
        out |= {(s.title, c.coordinate): (c.value, c.number_format, c.fill.fgColor.rgb, c.font.b, c.comment and c.comment.text, c.hyperlink and c.hyperlink.target)
                for row in s.iter_rows() for c in row}
    return out


def main(before: Path, after: Path) -> int:
    def found(at: Path) -> dict[str, Path]:
        return {MARK.sub("MARK", p.relative_to(at).as_posix()): p for of in (*TEXT, "draft/**/*.xlsx") for run in at.rglob("list") if run.is_dir() for p in run.parent.glob(of)}
    a, b = found(before), found(after)
    lost, files, seen, other = a.keys() ^ b.keys(), 0, 0, 0
    for k in sorted(a.keys() & b.keys()):
        if k.endswith(".xlsx"):
            x, y = cells(a[k]), cells(b[k])
            seen += len(x)
            other += sum(x.get(c) != y.get(c) for c in x.keys() | y.keys())
        else:
            files += 1
            x, y = (MARK.sub("MARK", p.read_text(encoding="utf-8").replace(str(at.resolve()), "")) for p, at in ((a[k], before), (b[k], after)))
            here = x != y
            other += here
            print(f"not the same: {k}") if here else None
    books = sum(k.endswith(".xlsx") for k in a)
    print(f"{books} drafts with {seen} cells, {files} lists and questions: {other} not the same; {len(lost)} files in one alone")
    return int(bool(other or lost or not books))


if __name__ == "__main__":
    sys.exit(main(*map(Path, sys.argv[1:3])))
