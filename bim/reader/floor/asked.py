"""The record of the questions put to the AI: `ai.jsonl` in the folder of a reading (design: architecture/design/model-calls.md, "The record"). A line when
a question is put and one when its answer is there. No word of a sheet, no path outside the reading, and no money."""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import uuid
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

NOT_TOLD = "not told"
NAME, BEFORE = "ai.jsonl", "ai.json"      # BEFORE: what a reading begun up to W1.514 has in its place
EARLIER = "asked before they were counted"
GOOD, REFUSED, NOT_READ, BUSY = "good", "refused", "not read", "busy"
WRITES = threading.Lock()                 # two questions of one reading may end at once


def put(reading: Path, answer: Path, prompt: str, version: str, second: bool, mark: str = "") -> str:
    """A question is put: `answer`, where its answer will stand; `prompt`, the prompt's file; `second`, asked once more as the first answer was refused;
    `mark`, of all that decides its answer (`marked`). Gives the id of its line."""
    told = uuid.uuid4().hex[:12]
    at = answer.resolve().relative_to(reading).as_posix()
    _add(reading, {"id": told, "state": "put", "question": at, "prompt": prompt, "version": version, "second": second, "mark": mark})
    return told


def came(reading: Path, told: str, how: str, by: Sequence[str], seconds: float, waits: Sequence[float], program: str = "",
         tokens_in: int | None = None) -> None:
    """Its answer is there, or will not come. `seconds`: without the waits; `program`: the version of the program that carried the question."""
    _add(reading, {"id": told, "state": "came", "how": how, "answered_by": list(by), "seconds": seconds, "waited": len(waits),
                   "waited_seconds": sum(waits), "program": program or NOT_TOLD, "tokens_in": NOT_TOLD if tokens_in is None else tokens_in})


def marked(command: Iterable[str], folder: Path) -> str:
    """One mark of all that decides an answer: the command with its words, version and flags, the effort this machine sets, and each picture's bytes."""
    effort = sorted(f"{k}={v}" for k, v in os.environ.items() if k.startswith("CLAUDE") and "EFFORT" in k)
    pictures = [(p.relative_to(folder).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(folder.rglob("*.png"))]
    return hashlib.sha256(json.dumps([list(command), effort, pictures]).encode()).hexdigest()


def is_answered(reading: Path, answer: Path, mark: str) -> bool:
    """Whether the last question at this very place of the single run's reading was the same to the last dot, and answered well.
    Never by the mark alone: two looks ask the same."""
    at = answer.resolve().relative_to(reading).as_posix()
    its = [x for x in questions(reading) if x.get("question") == at]
    return (reading / "steps.json").exists() and bool(its) and its[-1].get("how") == GOOD and its[-1].get("mark") == mark


def taken(reading: Path, answer: Path) -> None:
    """Said in the record, and no question: no call, no seconds."""
    _add(reading, {"state": "taken from before", "question": answer.resolve().relative_to(reading).as_posix()})


def _add(reading: Path, fact: Mapping[str, object]) -> None:
    line = json.dumps({"time": datetime.now(UTC).isoformat(timespec="seconds"), **fact})
    with WRITES:
        if not (reading / NAME).exists() and _uncounted(reading):
            line = json.dumps({"state": EARLIER}) + "\n" + line
        _append(reading / NAME, line)


def _append(at: Path, line: str) -> None:
    with at.open("a+b") as f:
        if f.tell() and (f.seek(-1, 2), f.read(1))[1] != b"\n":                  # a line cut short when a run was stopped: this one starts its own
            line = "\n" + line
        f.write(f"{line}\n".encode())


def is_short(reading: Path) -> bool:
    """Whether some of it was asked before questions were counted: answers are there, and no line of them."""
    return _uncounted(reading) if not (at := reading / NAME).exists() else f'"{EARLIER}"' in at.read_text(encoding="utf-8")


def _uncounted(reading: Path) -> bool:
    return (reading / BEFORE).exists() or any(reading.rglob("*_raw.json"))


def questions(reading: Path) -> list[dict]:
    """Each question put, in order, with what came of it; "how" is missing where nobody knows: the run was stopped."""
    out: dict[str, dict] = {}
    if (at := reading / NAME).exists():
        for line in at.read_text(encoding="utf-8").splitlines():
            try:
                fact = json.loads(line)
                out.setdefault(fact["id"], {}).update({k: v for k, v in fact.items() if k not in ("state", "time")})
            except (ValueError, KeyError, TypeError):         # cut short
                continue
    return list(out.values())


def programs(readings: Iterable[Path]) -> list[str]:
    """The versions of the program that the answers of these readings came through, the oldest first; "not told" last, where an answer does not say."""
    its = {x.get("program", NOT_TOLD) for at in readings for x in questions(at) if x.get("how") in (GOOD, REFUSED, NOT_READ)}
    return sorted(its, key=lambda x: (x == NOT_TOLD, [int(n) for n in re.findall(r"\d+", x)], x))


def begun_by(reading: Path) -> set[str]:
    """The versions whose answers this reading stands on, by its record, old or new; none: it has none yet."""
    its = {x["version"] for x in questions(reading) if x.get("how") == GOOD}
    if (at := reading / BEFORE).exists():
        its.add(json.loads(at.read_text(encoding="utf-8"))["asked_for"])
    return its


__all__ = ["BEFORE", "BUSY", "GOOD", "NAME", "NOT_READ", "NOT_TOLD", "REFUSED", "begun_by", "came", "is_answered",
           "is_short", "marked", "programs", "put", "questions", "taken"]
