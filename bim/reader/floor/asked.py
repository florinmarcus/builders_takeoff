"""The record of the questions put to the AI: `ai.jsonl` in the folder of a reading (design: architecture/design/model-calls.md, "The record"). A line when
a question is put and one when its answer is there. No word of a sheet, no path outside the reading, and no money."""
from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

NAME, BEFORE = "ai.jsonl", "ai.json"      # BEFORE: what a reading begun up to W1.514 has in its place
GOOD, REFUSED, NOT_READ, BUSY = "good", "refused", "not read", "busy"
WRITES = threading.Lock()                 # two questions of one reading may end at once


def put(reading: Path, answer: Path, prompt: str, version: str, second: bool) -> str:
    """A question is put: `answer`, where its answer will stand; `prompt`, the prompt's file; `second`, asked once more as the first answer was refused.
    Gives the id of its line."""
    told = uuid.uuid4().hex[:12]
    at = answer.resolve().relative_to(reading).as_posix()
    _add(reading, {"id": told, "state": "put", "question": at, "prompt": prompt, "version": version, "second": second})
    return told


def came(reading: Path, told: str, how: str, by: Sequence[str], seconds: float, waits: Sequence[float]) -> None:
    """Its answer is there, or will not come. `seconds`: without the waits."""
    _add(reading, {"id": told, "state": "came", "how": how, "answered_by": list(by), "seconds": seconds, "waited": len(waits), "waited_seconds": sum(waits)})


def _add(reading: Path, fact: Mapping[str, object]) -> None:
    line = json.dumps({"time": datetime.now(UTC).isoformat(timespec="seconds")} | dict(fact))
    with WRITES, (reading / NAME).open("a+b") as f:
        if f.tell() and (f.seek(-1, 2), f.read(1))[1] != b"\n":                  # a line cut short when a run was stopped: this one starts its own
            line = "\n" + line
        f.write(f"{line}\n".encode())


def keep(passing: Path, reading: Path, name: str) -> None:
    """The record of a folder that is about to go, added to another: each question under this name, put and answered as it was."""
    if (at := passing / NAME).exists():
        for line in at.read_text(encoding="utf-8").splitlines():
            fact = json.loads(line)
            _add(reading, {**fact, **({"question": f"{name}/{fact['question']}"} if "question" in fact else {})})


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


def begun_by(reading: Path) -> set[str]:
    """The versions whose answers this reading stands on, by its record, old or new; none: it has none yet."""
    its = {x["version"] for x in questions(reading) if x.get("how") == GOOD}
    if (at := reading / BEFORE).exists():
        its.add(json.loads(at.read_text(encoding="utf-8"))["asked_for"])
    return its


__all__ = ["BEFORE", "BUSY", "GOOD", "NAME", "NOT_READ", "REFUSED", "begun_by", "came", "keep", "put", "questions"]
