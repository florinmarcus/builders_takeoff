"""The single run (W1.451): a job's drawings to a draft take-off, stopping only where a person decides. Design: architecture/design/run.md.

    python proto/w1451/run.py FOLDER RUN [--no-answer] [--read-again FLOOR] [--model VERSION]

FOLDER: the job's PDFs. RUN: where the run keeps its questions, readings, list and draft; outside this repo, as it holds a firm's drawings.
It stops at a gate and names the question's folder. Look at `question.json` and `picture.png` (and `walls.png`, where the question names it), write `answer.json` beside them, and start the same command again.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from bim import faults
from bim.reader.floor.ask import exact
from bim.run import gates
from bim.run import run as single
from bim.run.status import Status
from proto.w1451.steps import Scripts


def typed(words: list[str], windows: bool = os.name == "nt") -> str:
    """The command as a person types it: in PowerShell on Windows, else in a shell of Linux or a Mac."""
    return "& " + " ".join("'" + w.replace("'", "''") + "'" for w in words) + "  # in PowerShell" if windows else shlex.join(words)


def main() -> None:
    ap = argparse.ArgumentParser(description="A job's drawings to a draft take-off.")
    ap.add_argument("folder", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--no-answer", action="store_true", help="do not wait for what the job is, nor at the second and the third stop: the draft says that nobody confirmed the job, a floor nobody looked at is not measured, a doubt stays a mark")
    ap.add_argument("--read-again", metavar="FLOOR", help="a floor that could not be read, or its stairs: go on from the step that failed; "
                    "one that was read: read it anew, once")
    ap.add_argument("--model", type=exact, help="another full version of the AI, for the whole run")
    a = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")                  # a question holds words of the papers: a letter that the terminal lacks stops nothing
    folder, home = a.folder.resolve(), a.run.resolve()
    if not folder.is_dir():
        raise SystemExit(f"Stopped: there is no folder {folder}.")
    if ROOT == home or ROOT in home.parents or folder == home or folder in home.parents:
        raise SystemExit("Stopped: RUN must be outside this repo and outside FOLDER. It will hold the job's drawings.")
    home.mkdir(parents=True, exist_ok=True)
    with faults.log_to(home):
        _run(a, folder, home)


def _run(a: argparse.Namespace, folder: Path, home: Path) -> None:
    same = [sys.executable, str(Path(__file__).resolve()), str(folder), str(home), *(["--no-answer"] if a.no_answer else []), *(["--model", a.model] if a.model else [])]
    steps = Scripts(folder, a.model, lambda floor: typed([*same, "--read-again", floor]))
    if a.read_again and not steps.again(a.read_again, home / "floors"):
        raise SystemExit(f"Stopped: no floor {a.read_again!r} was read in this run, or it was read twice already: nothing to read again. "
                         "To go on with the run, start it without --read-again.")
    status = Status(home / single.STATUS)
    try:
        got = single.go(steps, home, a.no_answer, status)
    except faults.Stopped as e:
        raise SystemExit("\n".join(x for x in (f"Stopped: {e}", status.fault) if x)) from e
    if isinstance(got, single.Stop):
        print(f"\nThe run waits at {gates.STOP[got.gate]}. To answer, write answer.json beside each of these questions, then start it again:")
        for f in got.folders:
            print(f"  {f / gates.QUESTION}: {got.shown or json.loads((f / gates.QUESTION).read_text(encoding='utf-8'))['text']}")
    else:
        print(f"\nThe draft take-off: {got.path}\nIt is a draft for an estimator to check.")
        print(f"To see it in a browser: {got.view.with_name('index.html')}" if got.view else
              "The BIM model viewer's file could not be written, and the status file says why. The draft is not touched by that.")
    for what, why in steps.failed.items():
        print(f"\n{what} not read: {why}")
    print("\nThe clock:", *json.loads((home / "clock.json").read_text(encoding="utf-8"))["says"], sep="\n  ")
    if status.fault:
        print(f"\n{status.fault}")


if __name__ == "__main__":
    main()
