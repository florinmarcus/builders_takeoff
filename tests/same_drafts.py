"""Does a change leave the draft as it was where nobody has answered? Every cell of the draft workbook of 43 houses drawn by code, saved from one checkout and laid beside another's
(W1.474, mark (d); design: architecture/design/questions.md, "What an answer does"). No test runs it: it needs two checkouts.

    PYTHONPATH=. python tests/same_drafts.py save before.json        # in each checkout, this file copied into the older one; about a minute
    python tests/same_drafts.py compare before.json after.json
"""
from __future__ import annotations

import json
import random
import sys
import tempfile
from pathlib import Path


def cells(draft, folder: Path, notes=()) -> list:
    import openpyxl

    from bim.draft import workbook
    book = openpyxl.load_workbook(workbook.write(draft, "Drawn", folder / "x.xlsx", notes))
    return [[ws.title, c.coordinate, c.value, c.fill.fgColor.rgb] for ws in book for row in ws.iter_rows() for c in row if c.value is not None]


def drafts() -> dict[str, list]:
    from bim.draft import takeoff as dr
    from bim.joblist import answers as an
    from bim.joblist import needs
    from tests import joblist_house as d
    from tests.test_joblist_answers import random_house
    from tests.test_run_parts import F, Fake, G, Job, house, tagged, wrong_size
    folder, out = Path(tempfile.mkdtemp()), {}
    for seed in range(40):
        pair, asks = random_house(random.Random(seed))
        w = an.work(pair, asks)
        out[f"random {seed}"] = cells(dr.draft(w.lines, needs.not_measured(w.lines, w.both[0].model.storeys) + needs.left_out(w.both[0]), w.both[0].doubts), folder)
    joined, slope = d.ground(), d.upper()
    joined["questions"] = [{"id": "Q1", "cause": "G1, an open line: where does it stand?", "elements": ["RG1", "RG2"]}]
    slope["rooms"]["R1"]["ceiling"] = "sloping or stepped"
    for name, floors in {"plain": house(), "sizes": {F: (wrong_size(), tagged(1, 1.5))}, "joined": {G: (joined, tagged(1, 1.5)), F: (slope, tagged(11, 1.5))}}.items():
        (home := folder / name).mkdir()
        job = Job(home, Fake(floors))
        job.look()
        done = job.go(no_answer=True)
        out[f"run {name}"] = cells(done.draft, folder, done.notes)
    return out


def compare(a: Path, b: Path) -> int:
    was, now = (json.loads(x.read_text()) for x in (a, b))
    apart = [k for k in {**was, **now} if was.get(k) != now.get(k)]
    print(f"{len(was)} drafts, {sum(map(len, was.values()))} cells; not the same: {', '.join(apart) or 'none'}")
    return bool(apart)


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["save", to]:
            Path(to).write_text(json.dumps(drafts()))
        case ["compare", a, b]:
            sys.exit(compare(Path(a), Path(b)))
        case _:
            sys.exit(__doc__)
