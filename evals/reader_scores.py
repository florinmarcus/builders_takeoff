"""Saved scores of the drawing reader, turned into records for evals/reader_compare.py (W1.269). A thin adapter: it scores
nothing again. It reads score.json (rooms, written by proto/w1236/score.py) and door_score.json (inside doors, written by
proto/w1254/score.py). Room names stand in those files; they are never copied: a record holds ids, true or false, and a count.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, fields
from pathlib import Path

ROOMS, DOORS = "score.json", "door_score.json"
PLAN = re.compile(r"([FB]-\d{3})_[\w.-]+")
JOB = re.compile(r"[FB]-\d{3}")
ID = re.compile(r"[\w.:-]{1,60}")
ROOM_RESULTS = {"held", "held, more than 10% out", "assumed", "not held"}
SIZES = {"within 10%": True, "wrong": False, "none held": False, "no size listed": None, "unclear, not scored": None}
ROOM_QUESTIONS, DOOR_QUESTIONS = ("sure", "found"), ("found", "sure", "width")


class BadScores(ValueError):
    """The saved scores cannot be compared; the message says which and why."""


@dataclass(frozen=True)
class Record:
    """One counted item in one reading. passed None: not scored, only watched for `wrong`, the number of things wrong at it
    with no flag."""
    piece: str
    job: str
    floor: str
    item: str
    passed: bool | None
    wrong: int = 0

    def __post_init__(self) -> None:
        for name in ("piece", "floor", "item"):
            value = getattr(self, name)
            if not isinstance(value, str) or not ID.fullmatch(value):
                raise BadScores(f"a record's {name} is not an id (letters, digits, _ . : -, at most 60)")
        if not isinstance(self.job, str) or not JOB.fullmatch(self.job):
            raise BadScores("a record's job is not an id like F-001 or B-001")
        if self.passed is not None and not isinstance(self.passed, bool):
            raise BadScores(f"{self.floor} {self.item}: passed is not true, false or null")
        if not isinstance(self.wrong, int) or self.wrong < 0:
            raise BadScores(f"{self.floor} {self.item}: wrong is not a count")
        object.__setattr__(self, "wrong", int(self.wrong))


def _known(question: str, questions: tuple[str, ...]) -> None:
    if question not in questions:
        raise BadScores(f"what counts as a pass must be one of: {', '.join(questions)}")


def room_records(score: Mapping, question: str = "sure") -> list[Record]:
    """sure: held, not assumed, and not more than 10% out. found: held at all."""
    _known(question, ROOM_QUESTIONS)
    plan = score["plan"]
    if "merged_with_no_flag" not in score:
        raise BadScores(f"{plan}: scored before the scorer saw merged rooms (W1.250); score it again")
    wrong = set(score["held_out_with_no_flag"]) | {i for mates in score["merged_with_no_flag"].values() for i in mates}
    out = []
    for r in score["rows"]:
        if r["result"] not in ROOM_RESULTS:
            raise BadScores(f"{plan} {r['id']}: a room result this adapter does not know")
        passed = r["result"] == "held" if question == "sure" else r["result"] != "not held"
        out.append(Record("rooms", job_of(plan), plan, r["id"], passed if r["scored"] else None, int(r["id"] in wrong)))
    return out


def door_records(score: Mapping, plan: str, question: str = "found") -> list[Record]:
    """found: in the right wall. sure: found, no doubt, size off a schedule. width: a printed width read within 10%.
    A false door has no counted id, so a floor's false doors with no flag are one count, on an item of their own."""
    _known(question, DOOR_QUESTIONS)
    out = [Record("doors", job_of(plan), plan, "false-doors", None, score["false_no_flag"])]
    for r in score["rows"]:
        if r["size"] not in SIZES:
            raise BadScores(f"{plan} {r['id']}: a door size result this adapter does not know")
        passed = SIZES[r["size"]] if question == "width" else r[question]
        silent = (r["size"] == "wrong" or r.get("tag_right") is False) and not r["doubts"]
        out.append(Record("doors", job_of(plan), plan, r["id"], passed, int(silent)))
    return out


def job_of(plan: str) -> str:
    m = PLAN.fullmatch(plan)
    if not m:
        raise BadScores("a plan id is not like F-001_ground")
    return m.group(1)


def plan_of_doors(file: Path) -> str:
    """door_score.json does not name its plan. Nearest first: the rooms' score.json in a folder above it, or a folder named
    by the plan id."""
    for folder in file.resolve().parents:
        if (folder / ROOMS).is_file():
            return json.loads((folder / ROOMS).read_text(encoding="utf-8"))["plan"]
        if PLAN.fullmatch(folder.name):
            return folder.name
    raise BadScores(f"{file}: which plan? Put it in the rooms' run folder, or in a folder named by its plan id")


def files_of(reading: str) -> list[Path]:
    """A reading: a folder, a pattern of folders ('BASE/*/r1'), or one file of records."""
    parts = Path(reading).parts
    fixed = next((n for n, part in enumerate(parts) if set(part) & set("*?")), None)    # the parts before the pattern
    found = [Path(reading)] if fixed is None else sorted(Path(*parts[:fixed]).glob(str(Path(*parts[fixed:]))))
    files = {f.resolve() for p in found for f in ([p] if p.is_file() else [*p.rglob(ROOMS), *p.rglob(DOORS)])}
    if not files:
        raise BadScores(f"{reading}: no {ROOMS}, {DOORS} or file of records there")
    return sorted(files)


def records_in(file: Path, rooms: str, doors: str) -> Iterator[Record]:
    data = json.loads(file.read_text(encoding="utf-8"))
    if file.name == ROOMS:
        yield from room_records(data, rooms)
    elif file.name == DOORS:
        yield from door_records(data, plan_of_doors(file), doors)
    else:
        known = {f.name for f in fields(Record)}
        if not isinstance(data, list) or any(not isinstance(r, dict) or not set(r) <= known for r in data):
            raise BadScores(f"{file}: not a list of records with {', '.join(sorted(known))} and nothing else")
        yield from (Record(**r) for r in data)


def read(reading: str, rooms: str = "sure", doors: str = "found") -> list[Record]:
    out: list[Record] = []
    for file in files_of(reading):
        try:
            out += records_in(file, rooms, doors)
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
            raise BadScores(f"{file}: not in the form the scorer writes ({type(e).__name__}: {e})") from e
    return out
