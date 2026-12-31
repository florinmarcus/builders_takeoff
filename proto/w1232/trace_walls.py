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
TIME_S = 1700                                        # how long one call may take
LABELS = {"outside wall", "inside wall", "not a wall"}


class NotRead(Exception):
    """The call gave no answer that is one JSON object."""


def once(run: Path, prompt: str, model: str, name: str) -> dict:
    """One call, for `ask` alone: any other caller would stop with a traceback where the answer cannot be read."""
    cmd = ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", "Read",
           "--model", model, "--output-format", "json", prompt]
    saved, raw = run / f"{name}.json", run / f"{name}_raw.json"
    for old in (saved, raw):                                    # an answer of an earlier run never stands in for this one
        old.unlink(missing_ok=True)
    try:
        r = subprocess.run(cmd, cwd=run, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=TIME_S, check=False, encoding="utf-8")
    except subprocess.TimeoutExpired:
        raw.write_text("", encoding="utf-8")
        raise NotRead(f"the call failed: no answer in {TIME_S} seconds") from None
    except OSError as x:
        raw.write_text("", encoding="utf-8")
        raise NotRead(f"the call failed: it did not start ({type(x).__name__})") from None
    raw.write_text(r.stdout, encoding="utf-8")
    got = one_object(said(r.stdout, r.returncode))
    saved.write_text(json.dumps(got, indent=1), encoding="utf-8")
    return got


def said(printed: str, ended: int) -> str:
    """The text of the answer, out of what the call printed."""
    try:
        whole = json.loads(printed)
    except ValueError:
        whole = None
    if ended or (isinstance(whole, dict) and whole.get("is_error")):
        raise NotRead(f"the call failed (it ended with {ended})")
    if not isinstance(whole, dict) or not isinstance(whole.get("result"), str):
        raise NotRead("the call gave nothing that holds an answer")
    return whole["result"]


def one_object(text: str) -> dict:
    """The one JSON object of an answer; words round it with no brace are let be. Of two, code never takes one: which is meant is for the AI to say."""
    start = text.find("{")
    if start < 0:
        raise NotRead("no JSON object in the answer")
    try:
        got, end = json.JSONDecoder().raw_decode(text, start)
    except ValueError as x:
        raise NotRead(f"no JSON object that can be read in the answer ({x})") from None
    if set("{}") & set(text[end:]):
        raise NotRead("more than one JSON object in the answer, or a brace after it: give one object, with nothing after it")
    return got


def wrong(said: Mapping[str, str | None], ids: Iterable[str], words: set[str] | None = None, every: bool = True) -> str | None:
    """Why an answer is refused, with the ids, or None: an id not given, a word outside the set, or, of `every` id, one left out."""
    ids = set(ids)
    faults = {"ids missing": ids - set(said) if every else (), "ids unknown": set(said) - ids, "a word outside the set": [f"{i} {w!r}" for i, w in said.items() if words and w not in words]}
    return "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in faults.items() if v) or None


def lacks(*parts: str) -> Callable[[dict], str | None]:
    """For `ask`, where the answer has no ids to check: which of its parts are not there."""
    return lambda got: ", ".join(f"no {p!r}" for p in parts if p not in got) or None


def ask(run: Path, prompt: str, model: str, name: str, refused: Callable[[dict], str | None]) -> dict:
    """An answer that is refused, or cannot be read, is asked for once more, with why; a second fault stops the step. The first stays as NAME_refused."""
    kept = {run / f"{name}{end}.json": run / f"{name}_refused{end}.json" for end in ("", "_raw")}
    for old in kept.values():
        old.unlink(missing_ok=True)
    got, why = _tried(run, prompt, model, name, refused)
    if why:
        print(f"{name}: asked twice, the first answer is refused: {why}")
        for now, old in kept.items():
            if now.exists():
                now.rename(old)
        if got is None:                                         # nothing to keep but why; doors.py and openings.py count the calls by this file
            (run / f"{name}_refused.json").write_text(json.dumps({"not_read": why}, indent=1), encoding="utf-8")
        got, why = _tried(run, f"{prompt}\n\nAn earlier answer to this was refused: {why}. Answer all of it again.", model, name, refused)
        if why:
            raise SystemExit(f"{name}: the answer is refused twice: {why}")
    return got


def _tried(run: Path, prompt: str, model: str, name: str, refused: Callable[[dict], str | None]) -> tuple[dict | None, str | None]:
    """One call: the answer, where it could be read, and why it is refused."""
    try:
        got = once(run, prompt, model, name)
    except NotRead as x:
        return None, str(x)
    try:
        return got, refused(got)
    except (KeyError, TypeError, AttributeError, ValueError) as x:      # the check itself stumbles over it
        return got, f"not in the shape asked for ({type(x).__name__}: {x})"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--prompt", default=NOW)
    a = ap.parse_args()
    strips = [s["id"] for s in json.loads((a.run / "found.json").read_text(encoding="utf-8"))["strips"]]
    got = ask(a.run, (PROMPTS / f"trace_walls.{a.prompt}.md").read_text(encoding="utf-8"), a.model, "trace", lambda x: lacks("walls", "piers", "doubts")(x) or wrong(x["H"], strips, LABELS, every=False))
    unsaid = [i for i in strips if i not in got["H"]]     # on a dense sheet ids hide under one another: no wall until said
    (a.run / "strips_not_labelled.json").write_text(json.dumps(unsaid), encoding="utf-8")
    print(f"{len(unsaid)} of {len(strips)} strips not labelled, so not offered: {unsaid}")
    print(f"{got['H']}; {len(got['walls'])} walls and {len(got['piers'])} piers traced; doubts {len(got['doubts'])}")
