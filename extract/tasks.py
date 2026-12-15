"""A model task as a function (ADR 0064): render, ask, check, fix in the same session at most twice, else raise.

```
typed inputs ─► render prompt vN ─► store hit? ── yes ─► final answer
                                      │ no
                                      ▼
                             model.ask (new session)
                                      ▼
                    parse + check ── ok ─► store final, return typed answer
                         │ errors (fix 1 or 2)
                         ▼
                model.fix (same session: the errors, as plain text) ─► parse + check ...
                         │ still errors after 2, or no answer
                         ▼
                 raise ModelAnswerError: that job's stage fails, the error shown
```

Soft doubts (`soft`, W1.55) ride the fix turns with the errors; doubts alone never raise: after the last fix the
answer is returned and the caller asks a question.

The store (opt-in) keeps only the final, checked answer under the first prompt: the tech golden record (sha256 of
the prompt) or `--cache DIR` (`llm.answer_key`). Fix turns are inside `run_task` and never stored. Stateless between
tasks: every task starts a new session; a session is never used for a second task.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

MAX_FIXES = 2
FIX_HEAD = "Your answer is wrong. Fix every point below and give the whole answer again, in the same JSON form:"
FIX_STATELESS = "YOUR LAST ANSWER FAILED THESE CODE CHECKS. Answer again, whole, with every one fixed:"


class ModelAnswerError(RuntimeError):
    """A task's answer still failed its checks after the fixes, or no answer came. Never caught to go on quietly:
    the job's stage fails and shows it."""

    def __init__(self, task: str, errors: list[str], last: str = ""):
        self.task, self.errors, self.last = task, list(errors), last
        shown = "\n".join(f"- {e}" for e in self.errors[:20])
        more = f"\n- ... and {len(self.errors) - 20} more" if len(self.errors) > 20 else ""
        super().__init__(f"{task}: the model's answer is still wrong after {MAX_FIXES} fixes:\n{shown}{more}")


@dataclass
class Reply:
    text: str
    cost: float = 0.0
    seconds: float = 0.0
    session: str | None = None
    prompt: str = ""                    # the first prompt of the task (a stand-in with no session needs it)


class Store(Protocol):
    def get(self, prompt: str) -> str | None: ...
    def put(self, prompt: str, text: str) -> None: ...


class Model(Protocol):
    store: Store | None

    def ask(self, prompt: str) -> Reply: ...
    def fix(self, reply: Reply, message: str) -> Reply: ...


def fix_message(errors: list[str], limit: int = 150) -> str:
    return FIX_HEAD + "\n" + "\n".join(f"- {e}" for e in errors[:limit])


class CallModel:
    """A Model made from a plain `call(prompt) -> (text, cost, seconds)`: test fakes and stand-ins with no session.
    A fix is then one new call carrying the first prompt, the errors and the last answer."""

    def __init__(self, call: Callable, store: Store | None = None):
        self.call, self.store = call, store

    def ask(self, prompt: str) -> Reply:
        text, cost, secs = self.call(prompt)
        return Reply(str(text or ""), float(cost or 0.0), float(secs or 0.0), None, prompt)

    def fix(self, reply: Reply, message: str) -> Reply:
        lines = message.split("\n", 1)[1] if "\n" in message else ""
        last = reply.text
        try:
            from extract.llm import first_json
            got = first_json(reply.text)
            last = json.dumps(got, ensure_ascii=False) if got is not None else reply.text
        except Exception:  # noqa: BLE001 - the text as it came
            pass
        p = f"{reply.prompt}\n\n{FIX_STATELESS}\n{lines}\n\nYour last answer:\n{last}"
        text, cost, secs = self.call(p)
        return Reply(str(text or ""), float(cost or 0.0), float(secs or 0.0), None, reply.prompt)


def as_model(x) -> Model:
    """A Model as it is, or a plain call wrapped (CallModel)."""
    return x if hasattr(x, "ask") and hasattr(x, "fix") else CallModel(x)


class DirStore:
    """`--cache DIR`: the final answer per model and first prompt (llm.answer_key), the cached() file layout."""

    def __init__(self, folder: str | Path, model: str):
        self.root, self.model = Path(folder), model

    def _path(self, prompt: str) -> Path:
        from extract.llm import answer_key
        k = answer_key(self.model, prompt)
        return self.root / k[:2] / f"{k}.json"

    def get(self, prompt: str) -> str | None:
        p = self._path(prompt)
        if not p.exists():
            return None
        print(f"answer cache: hit {p.stem[:12]}", file=sys.stderr)
        return json.loads(p.read_text(encoding="utf-8"))["text"]

    def put(self, prompt: str, text: str) -> None:
        p = self._path(prompt)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"model": self.model, "text": text, "cost_usd": 0.0, "seconds": 0.0}),
                       encoding="utf-8")
        os.replace(tmp, p)


class ShaStore:
    """A dict keyed by sha256 of the prompt: the tech golden record (tests/tech_golden/l3)."""

    def __init__(self, record: dict):
        self.record = record

    @staticmethod
    def key(prompt: str) -> str:
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def get(self, prompt: str) -> str | None:
        return self.record.get(self.key(prompt))

    def put(self, prompt: str, text: str) -> None:
        self.record[self.key(prompt)] = text


def run_task(model, task: str, prompt: str, parse: Callable[[object], tuple[object, list[str]]],
             check: Callable[[object], list[str]] | None = None, log: Callable[[int, Reply], None] | None = None,
             max_fixes: int = MAX_FIXES, soft: Callable[[object], list[str]] | None = None):
    """The typed answer of one task. `parse(json object) -> (value, shape errors)`; `check(value) -> errors`. Up to
    `max_fixes` fixes in the task's own session, then ModelAnswerError. `log(attempt, reply)` sees every turn.
    `soft(value) -> doubts` (W1.55): sent in the fix turns beside the errors, but never fail the task: after the
    last fix, or on a stored answer, an answer with doubts only is returned (the caller turns them into questions)."""
    from extract.llm import first_json
    model = as_model(model)
    store = getattr(model, "store", None)

    def judge(text: str) -> tuple[object, list[str], list[str]]:
        obj = first_json(text or "")
        if not isinstance(obj, dict):       # W1.62: was a 2-tuple, so a reply with no JSON crashed the task
            return None, ["the answer holds no JSON object: give one JSON object, as the answer form shows"], []
        value, errs = parse(obj)
        if errs:
            return value, errs, []
        errs = list(check(value) if check else [])
        return value, errs, ([] if errs or soft is None else list(soft(value)))

    if store is not None:
        hit = store.get(prompt)
        if hit is not None:
            value, errs, _ = judge(hit)
            if not errs:
                if log:
                    log(0, Reply(hit, 0.0, 0.0, None, prompt))
                return value
    t0 = time.monotonic()
    reply = model.ask(prompt)
    reply.prompt = reply.prompt or prompt
    for attempt in range(max_fixes + 1):
        if log:
            log(attempt, reply)
        if not reply.text.strip():
            raise ModelAnswerError(task, ["no answer came (an API error, a timeout or a usage limit), "
                                          f"after {time.monotonic() - t0:.0f} s"])
        value, errs, doubts = judge(reply.text)
        if not errs and (not doubts or attempt == max_fixes):
            if store is not None:
                store.put(prompt, reply.text)
            return value
        if attempt == max_fixes:
            raise ModelAnswerError(task, errs, reply.text)
        reply = model.fix(reply, fix_message(errs + doubts))
        reply.prompt = reply.prompt or prompt
    raise AssertionError("unreachable")
