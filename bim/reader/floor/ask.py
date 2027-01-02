"""Asking the AI, the one place of the floor's reading: a fresh session for each question, its answer a file that code checks (design:
architecture/design/model-calls.md, "The floor's reading").
"""
from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from ai.caller import Call, call, command
from bim.faults import Refused
from bim.reader.floor import asked

PROMPTS = Path(__file__).parent / "prompts"          # a prompt changed is a new version, never an edit
AI = "claude-opus-5-6"                               # the one version every step asks; another one is a commit of its own, and an evaluation (ADR 0225)
EXACT = re.compile(r"claude-[a-z]+-\d[\d-]*")         # a full version; a family name alone gives whatever is newest that day


class NotRead(Refused):
    """The call gave no answer that is one JSON object."""


class Busy(Refused):
    """The AI was busy after the last wait too. No second try of a refused answer: none was given."""


def exact(name: str) -> str:
    """For `--model`: a full version, never a family name."""
    if not EXACT.fullmatch(name):
        raise argparse.ArgumentTypeError(f"{name!r} is no full version of the AI. A family name gives another one from one day to the next, "
                                         f"with no evaluation: give the full one, such as {AI!r}")
    return name


def once(run: Path, prompt: str, model: str, name: str, took: Callable[[Call], None] = lambda _: None) -> dict:
    """One call, for `ask` alone: any other caller would stop with a traceback where the answer cannot be read.
    `took`: told what the call was, whatever came of it."""
    saved, raw = run / f"{name}.json", run / f"{name}_raw.json"
    for old in (saved, raw):                                    # an answer of an earlier run never stands in for this one
        old.unlink(missing_ok=True)
    took(r := call(run, prompt, model))
    raw.write_text(r.printed, encoding="utf-8")
    if r.busy:
        raise Busy(r.was_busy)
    if r.fault:
        raise NotRead(f"the call failed: {r.fault}")
    text = said(r.printed, r.ended)
    if (by := answered_by(r.printed)) != [model]:
        raise NotRead(f"answered by {' and '.join(by)}, and {model} was asked for" if by else
                      f"the answer does not say which version of the AI gave it, and {model} was asked for")
    got = one_object(text)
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


def answered_by(printed: str) -> list[str]:
    """The versions that gave an answer, as the call itself reports them."""
    try:
        return sorted(json.loads(printed).get("modelUsage") or {})
    except (ValueError, AttributeError):
        return []


def one_object(text: str) -> dict:
    """The one JSON object of an answer; words round it with no brace are let be. Of two, code never takes one: which is meant is for the AI to say."""
    start = text.find("{")
    if start < 0:
        raise NotRead("no JSON object in the answer")
    try:
        got, end = json.JSONDecoder().raw_decode(text, start)
    except ValueError as x:
        raise NotRead(f"no JSON object that can be read in the answer ({x})") from x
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


def fits(got: object, shape: object) -> bool:
    """Whether an answer has the shape that its check counts on, all that it was asked for and the check looks at. `shape`: a type, or some of them;
    a list of one shape, for each of its things; a dict of shapes by their names, where "*" is every name and "K?" one that may not be there."""
    if isinstance(shape, list):
        return isinstance(got, list) and all(fits(x, shape[0]) for x in got)
    if not isinstance(shape, dict):
        return isinstance(got, shape)
    return isinstance(got, dict) and all(
        all(fits(x, of) for x in got.values()) if name == "*" else fits(got[name.rstrip("?")], of) if name.rstrip("?") in got else name.endswith("?")
        for name, of in shape.items())


def _why(got: dict, refused: Callable[[dict], str | None], shape: object) -> str | None:
    """Why an answer is refused. A check that trips over one of another shape refuses it; one that trips over an answer as it was asked for is a fault of
    ours, and goes on up: the AI is not to blame, and is not asked again."""
    try:
        return refused(got)
    except (KeyError, TypeError, AttributeError, ValueError) as x:
        if fits(got, shape):
            raise
        return f"not in the shape asked for ({type(x).__name__}: {x})"


def ask(run: Path, prompt: str, model: str, name: str, refused: Callable[[dict], str | None], file: str,
        told: Path | None = None, shape: object = dict) -> dict:
    """An answer that is refused, or cannot be read, is asked for once more, with why; a second fault stops the step. The first stays as NAME_refused.
    `file`: the prompt's own, for the reading's record (`asked.py`); a reading begun by another version does not go on.
    `told`: of a question in a passing folder, the name it has in the record, which stands two folders up from it.
    `shape`: what `refused` counts on (`fits`); an answer that has it and still makes the check trip is a fault of ours."""
    folder = _reading(run)
    if others := _begun_by(folder) - {model}:
        raise Refused(f"{name}: this reading was begun by {' and '.join(sorted(others))}, and {model} is asked for now: "
                      "one reading is never by two versions of the AI. Ask for the first one, or read the floor afresh")
    mark, record, place = asked.marked(command(prompt, model), run), told.parents[1] if told else folder, told or run / name
    if (got := _from_before(folder, run / name, mark, lambda x: _why(x, refused, shape))) is not None:
        return got
    kept = {run / f"{name}{end}.json": run / f"{name}_refused{end}.json" for end in ("", "_raw")}
    for old in kept.values():
        old.unlink(missing_ok=True)
    try:
        got, why = _tried(run, prompt, model, name, lambda x: _why(x, refused, shape), record, lambda: asked.put(record, place, file, model, False, mark))
        if why:
            print(f"{name}: asked twice, the first answer is refused: {why}")
            for now, old in kept.items():
                if now.exists():
                    now.rename(old)
            if got is None:                                     # nothing to keep but why; doors.py and openings.py count the calls by this file
                (run / f"{name}_refused.json").write_text(json.dumps({"not_read": why}, indent=1), encoding="utf-8")
            got, why = _tried(run, f"{prompt}\n\nAn earlier answer to this was refused: {why}. Answer all of it again.", model, name,
                              lambda x: _why(x, refused, shape), record,
                              lambda: asked.put(record, place, file, model, True, mark))
    except Busy as x:                                           # no answer was refused: nothing is wrong but the hour
        raise Busy(f"{name}: {x}. The same start may well do later") from x
    if why:
        raise Refused(f"{name}: the answer is refused twice: {why}")
    return got


def _from_before(folder: Path, answer: Path, mark: str, refused: Callable[[dict], str | None]) -> dict | None:
    """In the single run, the good answer to this very question, kept when a later one of its step stopped it, if it passes the check of today."""
    if not asked.is_answered(folder, answer, mark):
        return None
    try:
        got = json.loads(answer.with_name(f"{answer.name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):                               # gone, or cut short: it is asked afresh
        return None
    if refused(got):
        return None
    asked.taken(folder, answer)
    return got


def _reading(run: Path) -> Path:
    """The folder of the whole reading of a floor: in the single run the one with `steps.json`; by hand, the step's own."""
    run = run.resolve()
    return next((p for p in (run, *run.parents) if (p / "steps.json").exists()), run)


def _begun_by(folder: Path) -> set[str]:
    """The version this reading asks, or, where it was begun before there was a record, those that gave its answers."""
    if its := asked.begun_by(folder):
        return its
    raws = [p for p in folder.rglob("*_raw.json") if not p.name.endswith("_refused_raw.json") and p.with_name(p.name.replace("_raw.json", ".json")).exists()]
    return {v for p in raws for v in answered_by(p.read_text(encoding="utf-8"))}


def _tried(run: Path, prompt: str, model: str, name: str, refused: Callable[[dict], str | None], record: Path,
           put: Callable[[], str]) -> tuple[dict | None, str | None]:
    """One question put and recorded: the answer, where it could be read, and why it is refused."""
    told, calls, how = put(), [], asked.NOT_READ
    try:
        why = refused(got := once(run, prompt, model, name, calls.append))
        how = asked.REFUSED if why else asked.GOOD
        return got, why
    except NotRead as x:
        return None, str(x)
    except Busy:
        how = asked.BUSY
        raise
    finally:
        for r in calls:                                         # none: stopped by hand while it ran
            asked.came(record, told, how, answered_by(r.printed), r.seconds, r.waits, r.program, r.tokens_in)


__all__ = ["AI", "PROMPTS", "NotRead", "answered_by", "ask", "exact", "lacks", "wrong"]
