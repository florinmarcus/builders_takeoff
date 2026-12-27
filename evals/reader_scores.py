"""Saved scores of the drawing reader, turned into records for evals/reader_compare.py (W1.269). A thin adapter: it scores
nothing again. It reads score.json (rooms, written by proto/w1236/score.py) and door_score.json (inside doors, written by
proto/w1254/score.py). Room names stand in those files; they are never copied: a record holds ids, true or false, and a count.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator, Mapping, Sequence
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
    with no flag. sure, found and checked (how many of its claims with no flag could be checked) are None when not told."""
    piece: str
    job: str
    floor: str
    item: str
    passed: bool | None
    wrong: int = 0
    sure: bool | None = None
    found: bool | None = None
    checked: int | None = None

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
        for name in ("sure", "found"):
            if getattr(self, name) is not None and not isinstance(getattr(self, name), bool):
                raise BadScores(f"{self.floor} {self.item}: {name} is not true, false or null")
        if self.sure and self.found is False:
            raise BadScores(f"{self.floor} {self.item}: sure and not found")
        if self.checked is not None:
            if not isinstance(self.checked, int) or self.checked < 0:
                raise BadScores(f"{self.floor} {self.item}: checked is not a count")
            if self.wrong > self.checked:
                raise BadScores(f"{self.floor} {self.item}: more wrong than could be checked")
            object.__setattr__(self, "checked", int(self.checked))

    @property
    def counted(self) -> bool:
        """An item of the count, asked about or not: a door with no printed width is one, whatever counts as a pass."""
        return self.passed is not None or self.found is not None


def _known(question: str, questions: tuple[str, ...]) -> None:
    if question not in questions:
        raise BadScores(f"what counts as a pass must be one of: {', '.join(questions)}")


def room_records(score: Mapping, question: str = "sure") -> list[Record]:
    """sure: held, not assumed, and not more than 10% out. found: held at all. Checked: held as sure where the sheet prints an
    area, or seen to be merged."""
    _known(question, ROOM_QUESTIONS)
    plan = score["plan"]
    if "merged_with_no_flag" not in score:
        raise BadScores(f"{plan}: scored before the scorer saw merged rooms (W1.250); score it again")
    wrong = set(score["held_out_with_no_flag"]) | {i for mates in score["merged_with_no_flag"].values() for i in mates}
    out = []
    for r in score["rows"]:
        if r["result"] not in ROOM_RESULTS:
            raise BadScores(f"{plan} {r['id']}: a room result this adapter does not know")
        sure, found, off = r["result"] == "held", r["result"] != "not held", r["id"] in wrong
        checked = off or (r["result"].startswith("held") and "off_percent" in r)
        told = (sure if question == "sure" else found, int(off), sure, found) if r["scored"] else (None, int(off), None, None)
        out.append(Record("rooms", job_of(plan), plan, r["id"], *told, int(checked)))
    return out


def door_records(score: Mapping, plan: str, question: str = "found") -> list[Record]:
    """found: in the right wall. sure: found, no doubt, size off a schedule. width: a printed width read within 10%.
    A false door has no counted id, so a floor's false doors with no flag are one count, on an item of their own. Checked: held
    with no doubt, and its size or its tag known from a schedule."""
    _known(question, DOOR_QUESTIONS)
    out = [Record("doors", job_of(plan), plan, "false-doors", None, score["false_no_flag"],
                  checked=score["false_no_flag"])]
    for r in score["rows"]:
        if r["size"] not in SIZES:
            raise BadScores(f"{plan} {r['id']}: a door size result this adapter does not know")
        passed = SIZES[r["size"]] if question == "width" else r[question]
        silent = (r["size"] == "wrong" or r.get("tag_right") is False) and not r["doubts"]
        checked = "doubts" in r and not r["doubts"] and (r["size"] in ("within 10%", "wrong") or r.get("tag_right") is not None)
        out.append(Record("doors", job_of(plan), plan, r["id"], passed, int(silent), r["sure"], r["found"], int(checked)))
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


def apart(readings: Sequence[str], side: str) -> list[str]:
    """Two readings of one side must be two readings: the same file, or the same content all through, is refused. Returns a
    warning for each pair with some floors the same, which two real readings of a small floor can be."""
    files = [files_of(r) for r in readings]
    content = [{f: hashlib.sha256(f.read_bytes()).hexdigest() for f in found} for found in files]
    careful = []
    for j in range(len(files)):
        for i in range(j):
            which = f"readings {i + 1} and {j + 1} {side}"
            if both := set(files[i]) & set(files[j]):
                raise BadScores(f"{which} share a file, {min(both)}: one reading is not two")
            a, b = (set(content[n].values()) for n in (i, j))
            if a <= b or b <= a:
                raise BadScores(f"{which} have the same content: one reading is not two")
            if same := sorted({plan_in(f) for f, digest in content[j].items() if digest in a}):
                careful.append(f"{which} have the same content for {', '.join(same)}: is one a copy?")
    return careful


def across(before: Sequence[str], after: Sequence[str]) -> list[str]:
    """What is the same on both sides, said and not refused: a change may honestly leave a floor alone, and a file given on the
    wrong side would hide what the change did."""
    old, new = ([_parts(r) for r in side] for side in (before, after))
    out = []
    for i, a in enumerate(new, 1):
        for j, b in enumerate(old, 1):
            same = sorted(name for name in a if a[name] == b.get(name))
            if same and len(same) == len(a):
                out.append(f"**Reading {i} after is identical to reading {j} before, all through: was the change run?**")
            elif same:
                out.append(f"Identical before and after, reading {j} before and reading {i} after: {', '.join(same)}.")
    return out


def _parts(reading: str) -> dict[str, str]:
    """The content of a reading, floor by floor: each scorer's file whole, a file of records by the records of each floor."""
    out: dict[str, str] = {}
    for file in files_of(reading):
        if file.name in (ROOMS, DOORS):
            out[f"{plan_in(file)} {'rooms' if file.name == ROOMS else 'doors'}"] = hashlib.sha256(file.read_bytes()).hexdigest()
            continue
        floors: dict[tuple[str, str, str], list[str]] = {}
        for r in records_in(file, ROOM_QUESTIONS[0], DOOR_QUESTIONS[0]):
            floors.setdefault((r.piece, r.job, r.floor), []).append(repr(r))
        out |= {f"{floor_name(job, floor)} {piece}": "".join(sorted(rows)) for (piece, job, floor), rows in floors.items()}
    return out


def floor_name(job: str, floor: str) -> str:
    """A plan id names its job. A file of records may call a floor "g" in every job."""
    return floor if floor.startswith(job) else f"{job} {floor}"


def plan_in(file: Path) -> str:
    if file.name == ROOMS:
        return json.loads(file.read_text(encoding="utf-8"))["plan"]
    return plan_of_doors(file) if file.name == DOORS else file.name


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
