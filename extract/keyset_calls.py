"""The key set's model tasks as typed functions (ADR 0064). The caller passes a KeySetJob and typed values and gets
typed answers; prompts, rendering, parsing and the answer's shape checks live here (extract.tasks.run_task: fixes in
the task's own session, at most 2, then ModelAnswerError).

```
KeySetJob(inputs, dictionary, job, prompt version)
   ├─ find_buildings(kj)                      -> list[Building]
   ├─ list_items(kj, part, buildings)         -> KeySetAnswer      sheets part: pages x NRM group part (v2)
   ├─ type_rows(kj, part, buildings)          -> KeySetAnswer      a batch of schedules and their rows
   ├─ items_from_specs(kj, part, buildings)   -> KeySetAnswer      a batch of spec items
   ├─ whole_key_set(kj)                       -> list[KeySetAnswer] v1: one call, or its stages in turn
   └─ patch_key_set(kj, key_set, problems)    -> KeySetAnswer      the job-wide check's failures, as a patch
```
The answers are the JSON the prompt asks for, typed (TypedDict), so the code after them (merge, rules, check) is
unchanged.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TypedDict

from extract import keyset as K
from extract.tasks import Reply, run_task


class Building(TypedDict, total=False):
    id: str
    aliases: list[str]
    uses: list[str]


class EntryType(TypedDict, total=False):
    status: str
    codes: list[str]
    axes: dict
    rung: str | None
    page: str | None
    label: str | None
    mark: str | None


class Entry(TypedDict, total=False):
    id: str
    node: str
    group: str
    element: str
    type: EntryType
    locator: dict | None
    buildings: list[str]
    storeys: list[str]
    rooms: list[str]
    rows: list[str]
    outcome: str
    flags: list[str]
    unit: str
    reason: str | None
    page: str | None
    expect_count: int | None


class Question(TypedDict, total=False):
    entry: str | None
    kind: str
    text: str
    page: str | None


class Schedule(TypedDict, total=False):
    id: str
    kind: str
    reason: str | None


class KeySetAnswer(TypedDict, total=False):
    buildings: list[Building]
    schedules: list[Schedule]
    entries: list[Entry]
    questions: list[Question]
    remove: list[str]


@dataclass
class KeySetJob:
    """One job's key set inputs (extract.keyset.keyset_inputs), the dictionary, the job id and the prompt version.
    `log` gets one row per model turn (calls.json)."""
    inputs: dict
    dictionary: dict
    job: str
    prompt: Path = K.PROMPT
    model_name: str = ""
    log: list[dict] = field(default_factory=list)
    _plan: tuple | None = None

    def _templates(self) -> tuple[str, dict[str, str]]:
        if self._plan is None:
            first, rest = K.split_prompts(self.inputs, self.dictionary, self.job, self.prompt)
            self._plan = (first, dict(rest))
        return self._plan

    def parts(self) -> list[str]:
        """The v2 calls after the buildings call, in order: sheets1a.., rows1.., specs1.."""
        return list(self._templates()[1])

    def turn(self, name: str | None, chars: int) -> Callable[[int, Reply], None]:
        sha = hashlib.sha256(self.prompt.read_text(encoding="utf-8").encode("utf-8")).hexdigest()

        def log(attempt: int, r: Reply) -> None:
            self.log.append({"attempt": attempt, "chars": chars, "cost_usd": r.cost, "seconds": round(r.seconds, 1),
                             "model": self.model_name, "prompt_sha256": sha} | ({"call": name} if name else {}))
        return log


# ---------- the answer's shape (what the code after it needs; the job-wide rules are K.check_keyset) ----------

LISTS = ("buildings", "schedules", "entries", "questions", "remove")


def _shape(obj: dict) -> tuple[KeySetAnswer, list[str]]:
    errs = []
    for k in LISTS:
        if k in obj and obj[k] is not None and not isinstance(obj[k], list):
            errs.append(f"`{k}` must be a list")
    for i, e in enumerate(obj.get("entries") or []):
        if not isinstance(e, dict) or not isinstance(e.get("node"), str) or not e.get("node"):
            errs.append(f"entries[{i}] must be an object with a `node` id from the dictionary")
    for i, b in enumerate(obj.get("buildings") or []):
        if not isinstance(b, dict) or not b.get("id"):
            errs.append(f"buildings[{i}] must be an object with an `id`")
    for k in ("schedules", "questions"):
        for i, x in enumerate(obj.get(k) or []):
            if not isinstance(x, dict):
                errs.append(f"{k}[{i}] must be an object")
    return obj, errs           # type: ignore[return-value]


def _buildings(obj: dict) -> tuple[list[Building], list[str]]:
    ans, errs = _shape(obj)
    if not errs and not ans.get("buildings"):
        errs = ["`buildings` is empty: give every building of the job, and `site`"]
    return list(ans.get("buildings") or []), errs


def _ask(model, kj: KeySetJob, task: str, prompt: str, name: str | None, parse=_shape):
    return run_task(model, task, prompt, parse, log=kj.turn(name, len(prompt)))


# ---------- the functions ----------

def find_buildings(model, kj: KeySetJob) -> list[Building]:
    """v2: the job's buildings, from the pages without notes and no dictionary."""
    return _ask(model, kj, f"{kj.job} key set: buildings", kj._templates()[0], "buildings", _buildings)


def _part(model, kj: KeySetJob, part: str, buildings: list[Building]) -> KeySetAnswer:
    p = kj._templates()[1][part].replace("BUILDINGS", K._j(buildings))
    return _ask(model, kj, f"{kj.job} key set: {part}", p, part)


def list_items(model, kj: KeySetJob, part: str, buildings: list[Building]) -> KeySetAnswer:
    """v2 `sheets` part: every drawing page of its share, the dictionary groups of its NRM group part."""
    assert part.startswith("sheets"), part
    return _part(model, kj, part, buildings)


def type_rows(model, kj: KeySetJob, part: str, buildings: list[Building]) -> KeySetAnswer:
    """v2 `rows` part: a batch of schedules and their rows (every drawing page, no notes), each row on an entry."""
    assert part.startswith("rows"), part
    return _part(model, kj, part, buildings)


def items_from_specs(model, kj: KeySetJob, part: str, buildings: list[Building]) -> KeySetAnswer:
    """v2 `specs` part: a batch of spec items; only the entries they add or type."""
    assert part.startswith("specs"), part
    return _part(model, kj, part, buildings)


def answer_part(model, kj: KeySetJob, part: str, buildings: list[Building]) -> KeySetAnswer:
    """The v2 part by its name: list_items, type_rows or items_from_specs."""
    fn = list_items if part.startswith("sheets") else type_rows if part.startswith("rows") else items_from_specs
    return fn(model, kj, part, buildings)


def whole_key_set(model, kj: KeySetJob) -> list[KeySetAnswer]:
    """v1: one call when it fits, else the drawings stage, then rows and specs batches told its buildings."""
    ps = K.prompts(kj.inputs, kj.dictionary, kj.job)
    first = _ask(model, kj, f"{kj.job} key set (v1)", ps[0], None)
    answers = [first]
    blist = K._j(first.get("buildings") or [])
    for i, p in enumerate(ps[1:], 1):
        answers.append(_ask(model, kj, f"{kj.job} key set (v1) stage {i + 1}", p.replace("BUILDINGS", blist), None))
    return answers


def patch_key_set(model, kj: KeySetJob, key_set: dict, problems: list[str], attempt: int) -> KeySetAnswer:
    """The job-wide check's failures (K.check_keyset, across every part's answer), answered as a patch: entries
    replaced or added by id, `remove` ids, schedules, buildings and questions."""
    p = K.patch_prompt(key_set, problems, kj.inputs, kj.dictionary, kj.job, kj.prompt)

    def log(a: int, r: Reply) -> None:
        kj.turn("patch", len(p))(attempt + a, r)
    return run_task(model, f"{kj.job} key set: patch {attempt}", p, _shape, log=log)
