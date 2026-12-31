"""The next free number, so no one counts by hand (W1.1). IDs are never reused.

  python tools/next_id.py adr      # next decisions/NNNN
  python tools/next_id.py p        # next parking-lot P number (header, the file, git history)
  python tools/next_id.py w [N]    # next ticket in area N (or of each area): the epics, the work plan, their history
                                   # and every commit subject (an ID used in a commit is taken)"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LISTS = ("requirements/epics.md", "requirements/workplan.md")          # where tickets are, and where they were (ADR 0216)


def _history(path: str, pattern: str) -> set[int]:
    try:
        log = subprocess.run(["git", "log", "-p", "--", path], cwd=ROOT, capture_output=True, text=True,
                             timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {int(n) for n in re.findall(pattern, log, re.M)}


def next_adr() -> str:
    nums = [int(p.name[:4]) for p in (ROOT / "decisions").glob("[0-9][0-9][0-9][0-9]-*.md")]
    return f"{max(nums, default=0) + 1:04d}"


def next_p() -> str:
    text = (ROOT / "requirements" / "parking-lot.md").read_text()
    head = re.search(r"Next free: P(\d+)", text)
    seen = {int(n) for n in re.findall(r"^\| P(\d+) \|", text, re.M)}
    seen |= _history("requirements/parking-lot.md", r"^[-+]\| P(\d+) \|")
    return f"P{max([int(head.group(1)) if head else 1] + [n + 1 for n in seen])}"


def _subjects() -> str:
    """Every commit subject on every branch: an item ID used in a commit is taken, even if the plan never named it."""
    try:
        return subprocess.run(["git", "log", "--all", "--format=%s"], cwd=ROOT, capture_output=True, text=True,
                              timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def next_w(area: str | None = None) -> str:
    pairs = {(int(a), int(n)) for name in LISTS for a, n in re.findall(r"\bW(\d+)\.(\d+)", (ROOT / name).read_text())}
    pairs |= {(int(a), int(n)) for a, n in
              re.findall(r"^[-+].*?\bW(\d+)\.(\d+)", subprocess.run(
                  ["git", "log", "-p", "--", *LISTS], cwd=ROOT, capture_output=True,
                  text=True).stdout, re.M)}
    pairs |= {(int(a), int(n)) for a, n in re.findall(r"^W(\d+)\.(\d+)", _subjects(), re.M)}   # W1.156: used in a commit
    areas = sorted({a for a, _ in pairs}) if area is None else [int(area)]
    return " ".join(f"W{a}.{max([n for b, n in pairs if b == a], default=0) + 1}" for a in areas)


if __name__ == "__main__":
    kind = sys.argv[1] if len(sys.argv) > 1 else ""
    if kind == "adr":
        print(next_adr())
    elif kind == "p":
        print(next_p())
    elif kind == "w":
        print(next_w(sys.argv[2] if len(sys.argv) > 2 else None))
    else:
        print(__doc__)
        sys.exit(1)
