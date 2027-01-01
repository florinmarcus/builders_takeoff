"""Scratch (W1.232): a fresh AI session says what each found strip is, and traces the walls no finder found.

    python proto/w1232/trace_walls.py RUN_DIR [--model VERSION] [--prompt v2]

It sees the pictures only: not the count, no measured area. Writes trace.json and the raw answer beside it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, lacks, wrong

NOW = "v2"                                           # v1: W1.232 to W1.241; v2: W1.242
LABELS = {"outside wall", "inside wall", "not a wall"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--prompt", default=NOW)
    a = ap.parse_args()
    strips = [s["id"] for s in json.loads((a.run / "found.json").read_text(encoding="utf-8"))["strips"]]
    got = ask(a.run, (PROMPTS / f"trace_walls.{a.prompt}.md").read_text(encoding="utf-8"), a.model, "trace", lambda x: lacks("walls", "piers", "doubts")(x) or wrong(x["H"], strips, LABELS, every=False), f"trace_walls.{a.prompt}.md")
    unsaid = [i for i in strips if i not in got["H"]]     # on a dense sheet ids hide under one another: no wall until said
    (a.run / "strips_not_labelled.json").write_text(json.dumps(unsaid), encoding="utf-8")
    print(f"{len(unsaid)} of {len(strips)} strips not labelled, so not offered: {unsaid}")
    print(f"{got['H']}; {len(got['walls'])} walls and {len(got['piers'])} piers traced; doubts {len(got['doubts'])}")
