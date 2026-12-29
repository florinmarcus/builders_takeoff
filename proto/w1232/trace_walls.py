"""Scratch (W1.232): a fresh AI session says what each found strip is, and traces the walls no finder found.

    python proto/w1232/trace_walls.py RUN_DIR [--model opus] [--prompt v2]

It sees the pictures only: not the count, no measured area. Writes trace.json and the raw answer beside it.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

PROMPTS = Path(__file__).parent / "prompts"          # a prompt changed is a new version, never an edit
NOW = "v2"                                           # v1: W1.232 to W1.241; v2: W1.242
LABELS = {"outside wall", "inside wall", "not a wall"}


def once(run: Path, prompt: str, model: str, name: str) -> dict:
    cmd = ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", "Read",
           "--model", model, "--output-format", "json", prompt]
    r = subprocess.run(cmd, cwd=run, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1700,
                       check=False)
    (run / f"{name}_raw.json").write_text(r.stdout)
    text = json.loads(r.stdout)["result"]
    got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    (run / f"{name}.json").write_text(json.dumps(got, indent=1))
    return got


def wrong(said: Mapping[str, str | None], ids: Iterable[str], words: set[str] | None = None, every: bool = True) -> str | None:
    """Why an answer is refused, with the ids, or None: an id not given, a word outside the set, or, of `every` id, one left out."""
    ids = set(ids)
    faults = {"ids missing": ids - set(said) if every else (), "ids unknown": set(said) - ids, "a word outside the set": [f"{i} {w!r}" for i, w in said.items() if words and w not in words]}
    return "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in faults.items() if v) or None


def ask(run: Path, prompt: str, model: str, name: str, refused: Callable[[dict], str | None]) -> dict:
    """An answer that is refused is asked for once more, with why; refused again, the step stops. The first stays as NAME_refused."""
    kept = {run / f"{name}{end}.json": run / f"{name}_refused{end}.json" for end in ("", "_raw")}
    for old in kept.values():
        old.unlink(missing_ok=True)
    got = once(run, prompt, model, name)
    if why := refused(got):
        print(f"{name}: asked twice, the first answer is refused: {why}")
        for now, old in kept.items():
            now.rename(old)
        got = once(run, f"{prompt}\n\nAn earlier answer to this was refused: {why}. Answer all of it again.", model, name)
        if why := refused(got):
            raise SystemExit(f"{name}: the answer is refused twice: {why}")
    return got


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--prompt", default=NOW)
    a = ap.parse_args()
    strips = [s["id"] for s in json.loads((a.run / "found.json").read_text())["strips"]]
    got = ask(a.run, (PROMPTS / f"trace_walls.{a.prompt}.md").read_text(), a.model, "trace", lambda x: wrong(x["H"], strips, LABELS, every=False))
    unsaid = [i for i in strips if i not in got["H"]]     # on a dense sheet ids hide under one another: no wall until said
    (a.run / "strips_not_labelled.json").write_text(json.dumps(unsaid))
    print(f"{len(unsaid)} of {len(strips)} strips not labelled, so not offered: {unsaid}")
    print(f"{got['H']}; {len(got['walls'])} walls and {len(got['piers'])} piers traced; doubts {len(got['doubts'])}")
