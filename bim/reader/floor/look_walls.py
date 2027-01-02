"""The first look at the walls, a process of its own: the AI says what each strip that code found is, and traces the walls no finder found
(design: architecture/design/reader-walls.md, "Two looks").

    python -m bim.reader.floor.look_walls RUN_DIR [--model VERSION] [--prompt v2]          # from the repo's own folder

It sees the pictures only: not the count, no measured area. Writes trace.json and the raw answer beside it.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from bim import faults
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, lacks, wrong

NOW = "v2"                                           # v1: W1.232 to W1.241; v2: W1.242
SHAPE = {"H": {"*": str}, "walls": [dict], "piers": [dict], "doubts": list}              # of an answer, as `refused` counts on it
LABELS = {"outside wall", "inside wall", "not a wall"}


def to_ask(found: dict) -> list[str]:
    """The ids of the strips: each stands on the pictures, so the question lists none."""
    return [s["id"] for s in found["strips"]]


def refused(got: dict, strips: Sequence[str]) -> str | None:
    """Why the answer is refused, or None. A strip may be left out."""
    return lacks("walls", "piers", "doubts")(got) or wrong(got["H"], strips, LABELS, every=False)


def main(run: Path, model: str, version: str) -> None:
    strips, prompt = to_ask(json.loads((run / "found.json").read_text(encoding="utf-8"))), f"trace_walls.{version}.md"
    got = ask(run, (PROMPTS / prompt).read_text(encoding="utf-8"), model, "trace", lambda x: refused(x, strips), prompt, shape=SHAPE)
    unsaid = [i for i in strips if i not in got["H"]]     # on a dense sheet ids hide under one another: no wall until said
    (run / "strips_not_labelled.json").write_text(json.dumps(unsaid), encoding="utf-8")
    print(f"{len(unsaid)} of {len(strips)} strips not labelled, so not offered: {unsaid}")
    print(f"{got['H']}; {len(got['walls'])} walls and {len(got['piers'])} piers traced; doubts {len(got['doubts'])}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--prompt", default=NOW)
    a = ap.parse_args()
    with faults.command():
        main(a.run, a.model, a.prompt)
