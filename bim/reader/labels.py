"""The drawing expert's answers, checked by code (design: architecture/design/bim-reader.md, "The drawing expert labels
every candidate"). Pure functions; the AI never runs here.

An answer is JSON: {"labels": {"C1": "outside wall", ...}, "missed_here": ["t04", ...]}. Labels come from a closed
set; every id of the job is answered once; no number anywhere except inside an id or a tile id.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from bim.reader.tolerances import TOL

OUTSIDE, INSIDE, NOT_A_WALL = "outside wall", "inside wall", "not a wall"
LABELS = (OUTSIDE, INSIDE, NOT_A_WALL)
DISAGREE = "the drawing expert and the checker disagree"
MISSED = "a wall the code did not propose (missed here)"
SAMPLE_EVERY = 5
THICK_M = (0.100, 0.600)            # the BIM model validator's thickness (bim-model.md, check 2)
DIGIT = re.compile(r"\d")
ID = re.compile(r"^C\d+$")
TILE = re.compile(r"^t\d+$")


@dataclass
class Checked:
    labels: dict[str, str] = field(default_factory=dict)
    missed: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _numbers(v, path: str, out: list[str]) -> None:
    """Every number in the answer outside an id: a number is the code's to make, never the AI's."""
    if isinstance(v, bool):
        out.append(f"{path}: a number or flag, not a label")
    elif isinstance(v, (int, float)):
        out.append(f"{path}: a number ({v}); the drawing expert gives no numbers")
    elif isinstance(v, str):
        if not (ID.match(v) or TILE.match(v)) and DIGIT.search(v):
            out.append(f"{path}: a number in the text {v!r}")
    elif isinstance(v, dict):
        for k, x in v.items():
            if not (ID.match(str(k)) or TILE.match(str(k))) and DIGIT.search(str(k)):
                out.append(f"{path}: a number in the key {k!r}")
            _numbers(x, f"{path}.{k}", out)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            _numbers(x, f"{path}[{i}]", out)


def check_answer(answer, ids: list[str], tiles: list[str]) -> Checked:
    """The answer's labels and missed tiles, or the problems that refuse it (each a reason to ask again)."""
    got = Checked()
    if isinstance(answer, str):
        try:
            answer = json.loads(answer)
        except json.JSONDecodeError as e:
            got.problems.append(f"not JSON: {e.msg}")
            return got
    if not isinstance(answer, dict):
        got.problems.append("the answer is not a JSON object")
        return got
    labels = answer.get("labels")
    if not isinstance(labels, dict):
        got.problems.append("no labels: give {\"labels\": {id: label}}")
        return got
    extra = sorted(set(answer) - {"labels", "missed_here"})
    for k in extra:
        _numbers(answer[k], k, got.problems)
    known = set(ids)
    for k, v in labels.items():
        if k not in known:
            got.problems.append(f"unknown id {k!r}")
        elif v not in LABELS:
            got.problems.append(f"{k}: label {v!r} not in the set {list(LABELS)}")
        else:
            got.labels[k] = v
    for k in ids:
        if k not in labels:
            got.problems.append(f"{k}: not answered")
    missed = answer.get("missed_here", [])
    if not isinstance(missed, list):
        got.problems.append("missed_here: give a list of tile ids")
        missed = []
    for t in missed:
        if t not in tiles:
            got.problems.append(f"missed_here: unknown tile {t!r}")
        elif t not in got.missed:
            got.missed.append(t)
    return got


def sample_ids(ids: list[str]) -> list[str]:
    """Every fifth id, in id order: C5, C10 ..."""
    return [i for i in ids if int(i[1:]) % SAMPLE_EVERY == 0]


def _overlap(p: list, q: list) -> float:
    from bim.reader.core.resolver import _area, _ccw, _clip
    inter = _clip(_ccw([tuple(x) for x in p]), _ccw([tuple(x) for x in q]))
    return _area(inter) if inter else 0.0


def doubtful(labels: dict[str, str], info: dict[str, dict]) -> set[str]:
    """Ids a fresh checker must see: outside but outside the validator's thickness; outside and overlapping another
    outside one; not a wall but found by two or more finders."""
    out = set()
    outside = [i for i, v in labels.items() if v == OUTSIDE and i in info]
    for i in outside:
        if not (THICK_M[0] <= info[i]["thickness"] <= THICK_M[1]):
            out.add(i)
    for k, i in enumerate(outside):
        for j in outside[k + 1:]:
            if _overlap(info[i]["poly"], info[j]["poly"]) > TOL["clash_m2"]:
                out.update((i, j))
    for i, v in labels.items():
        if v == NOT_A_WALL and i in info and info[i]["finders"] >= 2:
            out.add(i)
    return out


def disagreements(expert: dict[str, str], checker: dict[str, str]) -> list[str]:
    """Ids the checker labelled differently, in id order."""
    return sorted((i for i, v in checker.items() if i in expert and expert[i] != v), key=lambda i: int(i[1:]))


def questions_of(disagree: list[str], missed: list[str]) -> list[tuple[str, tuple[str, ...]]]:
    """(cause, ids) of the grouped questions: one for the disagreements, one for the missed tiles."""
    out = []
    if disagree:
        out.append((DISAGREE, tuple(disagree)))
    if missed:
        out.append((MISSED, tuple(missed)))
    return out
