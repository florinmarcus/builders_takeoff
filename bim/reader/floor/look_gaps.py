"""The look at the gaps, a process of its own: the AI says by id what stands in each gap between the walls held; ids and words only, never a number
(design: architecture/design/reader-walls.md, "Two looks").

    python -m bim.reader.floor.look_gaps RUN_DIR [--model VERSION] [--before RUN_DIR]          # from the repo's own folder

It goes after build.py, which then runs again, and writes its words into words.json. `--before`: after a look again (W1.242), a gap that has not moved
keeps the word it had, and only the others are asked about.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from bim import faults
from bim.reader.floor import words
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, fits, wrong
from bim.reader.floor.pictures import units

PROMPT = PROMPTS / "gaps.v2.md"                           # v1: up to W1.246, worded for one plan of B-002; v2: W1.249
SHAPE = {"G?": {"*": dict}}


def listed(gaps: Sequence[dict], k: float) -> str:
    """Each gap with its id and its two ends on the pictures. `k`: metres in a paper mm."""
    return "\n".join(f"- {x['id']}: from {units(x['start'], k)} to " + (units(x["end"], k) if x["end"] else "nothing ahead") for x in gaps)


def refused(got: dict, gaps: Sequence[dict]) -> str | None:
    """Why the answer is refused, or None: every gap asked about, and no other."""
    if not fits(got, SHAPE):                                 # the ids alone may be right, each with a bare word
        return "not in the shape asked for"
    return wrong(got.get("G", {}), (x["id"] for x in gaps))


def main(run: Path, model: str, before: Path | None) -> None:
    gaps = json.loads((run / "gaps.json").read_text(encoding="utf-8"))["gaps"]
    k = json.loads((run / "found.json").read_text(encoding="utf-8"))["scale"] / 1000
    had = words.kept(before, gaps, "gaps")
    new = [x for x in gaps if x["id"] not in had]
    question = PROMPT.read_text(encoding="utf-8") + "\n" + listed(new, k)
    got = ask(run, question, model, "gap_words", lambda x: refused(x, new), PROMPT.name, shape=SHAPE)["G"] if new else {}
    got |= had
    words.put(run, {"G": {x["id"]: {**got[x["id"]], "at": x["start"]} for x in gaps}})
    words.tell(had, new, got)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--before", type=Path)
    a = ap.parse_args()
    with faults.command():
        main(a.run, a.model, a.before)
