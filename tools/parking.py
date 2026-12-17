"""The parking lot's ship list and its weekly sweep (W1.37, ADR 0069). Plain code, no model.

  python tools/parking.py                  # the ship rows in order: what a session picks up after the blockers
  python tools/parking.py --stale [--weeks N]   # later rows whose line has not changed in git for N weeks (4):
                                                # drop candidates for the weekly sweep

Row priorities and the cap of 10 ship rows are checked by the commit gate (tools/gates.py, parking_problem).
Age is the git blame date of the row's line; commits named in .git-blame-ignore-revs (a whole-table reformat)
are skipped, so they do not reset the clock."""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from gates import PARKING, parking_rows  # noqa: E402

IGNORE_REVS = ".git-blame-ignore-revs"


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split(" | ")]


def ship_list(text: str) -> list[tuple[str, str, str]]:
    """(ID, area, gap) of the ship rows, in table order."""
    ships = {i for i, p in parking_rows(text) if p == "ship"}
    out = []
    for line in text.split("\n## Dropped", 1)[0].splitlines():
        c = cells(line)
        if len(c) >= 4 and c[0] in ships:
            out.append((c[0], c[2], c[3]))
    return out


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8")


def _ignore_args(root: Path) -> list[str]:
    """--ignore-rev for each commit in .git-blame-ignore-revs that exists here (an unknown one would fail blame)."""
    f = root / IGNORE_REVS
    if not f.is_file():
        return []
    args = []
    for ln in f.read_text().splitlines():
        rev = ln.split("#", 1)[0].strip()
        if rev and _git(root, "cat-file", "-e", f"{rev}^{{commit}}").returncode == 0:
            args += ["--ignore-rev", rev]
    return args


def line_times(root: Path) -> dict[str, int]:
    """Row ID -> author time (unix seconds) of the commit that last changed that row's line."""
    r = _git(root, "blame", "--line-porcelain", *_ignore_args(root), "--", PARKING)
    if r.returncode != 0:
        raise RuntimeError(f"git blame failed: {r.stderr.strip()[:200]}")
    times, t = {}, 0
    for ln in r.stdout.splitlines():
        if ln.startswith("author-time "):
            t = int(ln.split()[1])
        elif ln.startswith("\t"):
            c = cells(ln[1:])
            if c and c[0].startswith("P") and c[0][1:].isdigit():
                times.setdefault(c[0], t)                  # the open table comes first; Dropped rows come later
    return times


def stale(root: Path, weeks: int = 4, now: float | None = None) -> list[tuple[str, int]]:
    """(ID, age in days) of later rows unchanged for `weeks` weeks or more, oldest first."""
    text = (root / PARKING).read_text(encoding="utf-8")
    later = [i for i, p in parking_rows(text) if p == "later"]
    times = line_times(root)
    now = time.time() if now is None else now
    ages = [(i, int((now - times[i]) // 86400)) for i in later if i in times]
    return sorted([a for a in ages if a[1] >= weeks * 7], key=lambda a: -a[1])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stale", action="store_true", help="list later rows unchanged for --weeks weeks")
    ap.add_argument("--weeks", type=int, default=4)
    a = ap.parse_args(argv)
    if a.stale:
        rows = stale(ROOT, a.weeks)
        print(f"{len(rows)} later rows unchanged for {a.weeks}+ weeks (drop unless someone argues for them):")
        for i, days in rows:
            print(f"  {i}  {days} days")
        return 0
    print(ship_text(ship_list((ROOT / PARKING).read_text(encoding="utf-8"))))
    return 0


def ship_text(rows: list[tuple[str, str, str]]) -> str:
    """The ship rows, numbered; with none, says so and what to do (W1.156: it printed nothing)."""
    if not rows:
        return ("no ship rows: nothing is approved to pick up from the parking lot. Work from your brief "
                "(requirements/briefs/, the work plan); a gap you find goes in as a new row (next or later).")
    return "\n".join(f"{n:2}. {i} [{area}] {gap[:150]}" for n, (i, area, gap) in enumerate(rows, 1))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
