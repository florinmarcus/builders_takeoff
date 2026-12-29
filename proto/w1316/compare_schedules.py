"""Scratch (W1.316): the door schedule reader of two checkouts, side by side on the same schedules. No AI call.

    python proto/w1316/compare_schedules.py OLD_DIR NEW_DIR SCHEDULE.pdf ... [--all] [--columns COLUMNS.json]

Prints each row whose hole, leaves or doubts differ, then the headings the new reader would ask the AI about. "CHANGED SIZE": a size the old reader gave is another
one now, or gone; there must be none. `--all`: every row of the new reader too. `--columns`: a `columns.json` of doors.py, so that its answers count.
What it prints is the firm's: keep it out of git.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

READ = """
import inspect, json, sys
from pathlib import Path
from bim.reader.job.door_schedule import read_pages
from bim.reader.job.door_sheet import read_door_sheets
said, out = json.loads(sys.argv[1]), {}
new = "said" in inspect.signature(read_pages).parameters
for f in sys.argv[2:]:
    pages, asked = [(s.words, s.rules) for s in read_door_sheets(Path(f))], {}
    rows = read_pages(pages, said.get(Path(f).name, {}), asked) if new else read_pages(pages)
    out[f] = {"asked": [x["heading"] for x in asked.values()], "rows": {m: {"hole_w": r.hole_w, "hole_h": r.hole_h, "leaves": r.leaves,
              "why": "; ".join(x for x in (r.unread, *getattr(r, "notes", ())) if x)} for m, r in rows.items()}}
print(json.dumps(out))
"""
KINDS = {"structural opening": "hole", "door leaf": "leaf"}


def start(where: Path, said: dict, files: list[str]) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", READ, json.dumps(said), *files], cwd=where, env={**os.environ, "PYTHONPATH": str(where)}, stdout=subprocess.PIPE, text=True)


def read(run: subprocess.Popen) -> dict:
    out, _ = run.communicate()
    if run.returncode:
        raise SystemExit("one of the two readers stopped, see above")
    return json.loads(out)


def show(r: dict | None) -> str:
    def mm(v: float | None) -> str:
        return "-" if v is None else f"{v * 1000:g}"
    return "no row" if r is None else f"hole {mm(r['hole_w'])} x {mm(r['hole_h'])}, leaves {' + '.join(f'{mm(w)} x {mm(h)}' for w, h in r['leaves']) or '-'}, {r['why'] or 'no doubt'}"


def lost(a: dict | None, b: dict | None) -> bool:
    """A size of the old reader that the new one gives otherwise."""
    return a is not None and any(a[k] not in (None, []) and (b is None or a[k] != b[k]) for k in ("hole_w", "hole_h", "leaves"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--columns", type=Path)
    z = ap.parse_args()
    said: dict[str, dict[str, str]] = {}
    for x in json.loads(z.columns.read_text())["C"].values() if z.columns else ():
        said.setdefault(x["schedule"], {})[x["heading"]] = KINDS.get(x["what"], "")
    files = [str(Path(f).resolve()) for f in z.files]
    old, new = map(read, [start(d.resolve(), said, files) for d in (z.old, z.new)])             # both at once
    bad = 0
    for f in files:
        a, b = old[f]["rows"], new[f]["rows"]
        marks = [m for m in dict.fromkeys((*a, *b)) if a.get(m) != b.get(m)]
        wrong = [m for m in marks if lost(a.get(m), b.get(m))]
        bad += len(wrong)
        print(f"\n{f}: {len(a)} rows before, {len(b)} now; {len(marks)} differ, {len(wrong)} with a CHANGED SIZE")
        for m in marks:
            print(f"  {m}{'  CHANGED SIZE' if m in wrong else ''}\n    old: {show(a.get(m))}\n    new: {show(b.get(m))}")
        if z.all:
            print("  every row now:", *(f"    {m}: {show(r)}" for m, r in b.items()), sep="\n")
        for h in new[f]["asked"]:
            print(f'  the AI is asked about: "{h}"')
    print(f"\nsizes changed: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
