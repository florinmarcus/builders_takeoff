"""Step 2 helpers: make version N+1 of a review file from the builder's answers (W1.14, ADR 0004 decisions 2, 7).

Plain code, standard library only, no file paths (ADR 0006). Every helper adds; nothing earlier is overwritten.
Start with `next_version(doc, saved_at)`, apply the builder's answers to the copy, then run `validate` and
`compare_versions` (or `check_folder` on the saved folder). See architecture/design/review-takeoff.md.
"""
from __future__ import annotations

import copy
from typing import Any

from .review import CHANGE_FIELDS, DIMENSIONS, SECTION_IDS, effective_line

LEVEL_ORDER = {"missing": 0, "partial": 1, "good": 2}


class Step2Error(ValueError):
    """An answer cannot be recorded as asked (unknown line, question or section, or a bad value)."""


# ---------------------------------------------------------------- reading

def weakest(section: dict) -> str | None:
    """The weakest of the four confidence levels, or None for a section that does not apply."""
    if section["status"] != "applies":
        return None
    return min((section["confidence"][d]["level"] for d in DIMENSIONS), key=LEVEL_ORDER.__getitem__)


def review_order(doc: dict) -> list[tuple[str, str]]:
    """(section id, weakest level) for every section that applies: missing first, then partial, then good.

    Build order is kept within each level.
    """
    found = [(s["id"], weakest(s)) for s in doc["sections"] if s["status"] == "applies"]
    return sorted(found, key=lambda p: LEVEL_ORDER[p[1]])


def open_questions(doc: dict) -> list[dict]:
    return [q for q in doc["questions"] if not q["answers"]]


def find_line(doc: dict, ref: str) -> tuple[dict, dict]:
    for sec in doc["sections"]:
        for line in sec["lines"]:
            if line["ref"] == ref:
                return sec, line
    raise Step2Error(f"no line {ref}")


def _section(doc: dict, section_id: str) -> tuple[int, dict]:
    for n, sec in enumerate(doc["sections"], start=1):
        if sec["id"] == section_id:
            return n, sec
    raise Step2Error(f"no section {section_id!r}; sections are: {', '.join(SECTION_IDS)}")


# ---------------------------------------------------------------- writing version N+1

def next_version(doc: dict, saved_at: str) -> dict:
    """A copy of doc as version N+1, made by step 2. Apply the builder's answers to the copy."""
    new = copy.deepcopy(doc)
    new["version"] = doc["version"] + 1
    new["saved_at"] = saved_at
    new["made_by"] = "step2"
    return new


def change_line(doc: dict, ref: str, field: str, now: Any, why: str) -> dict:
    """Record a builder change on a line: was (the value as it stands), now, why. Returns the change.

    A quantity the builder gives also makes the basis `builder`: `builder_basis` adds that change at the end,
    and `apply` calls it for you.
    """
    if field not in CHANGE_FIELDS:
        raise Step2Error(f"field must be one of {', '.join(CHANGE_FIELDS)}")
    if not isinstance(why, str) or not why.strip():
        raise Step2Error("why must say, in the builder's words, why it changed")
    _, line = find_line(doc, ref)
    current = effective_line(line)
    was = current["removed"] if field == "removed" else (
        current["source"][field] if field in ("how_measured", "basis") else current[field])
    if was == now and type(was) is type(now):
        raise Step2Error(f"line {ref}: {field} is already {now!r}")
    change = {"version": doc["version"], "field": field, "was": was, "now": now, "why": why.strip()}
    line["changes"].append(change)
    return change


def builder_basis(doc: dict) -> list[str]:
    """Every line whose quantity the builder changed in this version gets basis `builder`, if it is not already.

    The why is the quantity change's why. Returns the refs changed.
    """
    done = []
    for sec in doc["sections"]:
        for line in sec["lines"]:
            mine = [c for c in line["changes"] if c["version"] == doc["version"] and c["field"] == "quantity"]
            basis = effective_line(line)["source"]["basis"]
            if mine and basis != "builder":
                line["changes"].append({"version": doc["version"], "field": "basis", "was": basis,
                                        "now": "builder", "why": mine[-1]["why"]})
                done.append(line["ref"])
    return done


def remove_line(doc: dict, ref: str, why: str) -> dict:
    return change_line(doc, ref, "removed", True, why)


def answer(doc: dict, question_id: str, text: str) -> dict:
    """Add the builder's answer to a question (the question itself is never changed)."""
    if not text.strip():
        raise Step2Error("an answer needs some text")
    for q in doc["questions"]:
        if q["id"] == question_id:
            item = {"version": doc["version"], "text": text.strip()}
            q["answers"].append(item)
            return item
    raise Step2Error(f"no question {question_id}")


def add_line(doc: dict, section_id: str, description: str, quantity: float, unit: str, how_measured: str,
             drawing: str | None = None, page: int | None = None) -> dict:
    """A new line the builder adds, at the end of its section, basis `builder`. Returns the line."""
    if page is not None and drawing is None:
        raise Step2Error("a page needs its drawing; give the drawing too, or leave the page out")
    n, sec = _section(doc, section_id)
    if sec["status"] != "applies":
        raise Step2Error(f"section {section_id} is not applicable; a builder line cannot go there in v0")
    used = [int(line["ref"].split(".")[1]) for line in sec["lines"]]
    line = {"ref": f"{n}.{max(used, default=0) + 1}", "description": description, "quantity": quantity,
            "unit": unit, "source": {"how_measured": how_measured, "basis": "builder"}, "origin": "builder",
            "added_in_version": doc["version"], "changes": []}
    if drawing is not None:
        line["source"]["drawing"] = drawing
        if page is not None:
            line["source"]["page"] = page
    sec["lines"].append(line)
    return line


def add_note(doc: dict, section_id: str, text: str) -> dict:
    if not text.strip():
        raise Step2Error("a note needs some text")
    _, sec = _section(doc, section_id)
    note = {"text": text.strip(), "added_in_version": doc["version"]}
    sec["notes"].append(note)
    return note


def ask(doc: dict, section_id: str, text: str, line_ref: str | None = None) -> dict:
    """A new question raised in step 2 (for something the builder cannot answer now)."""
    _section(doc, section_id)
    if line_ref is not None:
        sec, _ = find_line(doc, line_ref)
        if sec["id"] != section_id:
            raise Step2Error(f"line {line_ref} is not in section {section_id}")
    nums = [int(q["id"][1:]) for q in doc["questions"]]
    q = {"id": f"Q{max(nums, default=0) + 1}", "section": section_id, "text": text.strip(),
         "asked_in_version": doc["version"], "answers": []}
    if line_ref is not None:
        q["line_ref"] = line_ref
    doc["questions"].append(q)
    return q


# ---------------------------------------------------------------- a list of actions (what the skill writes)

ACTIONS = ("change", "remove", "answer", "add_line", "note", "ask")


def apply(doc: dict, actions: list[dict]) -> list[str]:
    """Apply actions to a version made by next_version. Returns problems; empty means all applied.

    If there are problems, some actions may already be applied: do not save that doc; fix and start again.

    change:   {"do": "change", "ref": "5.1", "field": "quantity", "now": 50.2, "why": "..."}
    remove:   {"do": "remove", "ref": "15.2", "why": "..."}
    answer:   {"do": "answer", "question": "Q3", "text": "..."}
    add_line: {"do": "add_line", "section": "preliminaries", "description": "...", "quantity": 3, "unit": "nr",
               "how_measured": "...", "drawing": "D1" (optional), "page": 1 (optional)}
    note:     {"do": "note", "section": "roof", "text": "..."}
    ask:      {"do": "ask", "section": "roof", "text": "...", "line_ref": "7.1" (optional)}
    """
    problems = []
    if not isinstance(actions, list):
        return ["the answers must be a list of actions"]
    for i, a in enumerate(actions, start=1):
        try:
            do = a.get("do")
            if do == "change":
                change_line(doc, a["ref"], a["field"], a["now"], a["why"])
            elif do == "remove":
                remove_line(doc, a["ref"], a["why"])
            elif do == "answer":
                answer(doc, a["question"], a["text"])
            elif do == "add_line":
                add_line(doc, a["section"], a["description"], a["quantity"], a["unit"], a["how_measured"],
                         a.get("drawing"), a.get("page"))
            elif do == "note":
                add_note(doc, a["section"], a["text"])
            elif do == "ask":
                ask(doc, a["section"], a["text"], a.get("line_ref"))
            else:
                raise Step2Error(f"do must be one of {', '.join(ACTIONS)}")
        except KeyError as e:
            problems.append(f"action {i} ({a.get('do')}): {e.args[0]} is missing")
        except (Step2Error, TypeError, AttributeError) as e:
            problems.append(f"action {i} ({a.get('do') if isinstance(a, dict) else a!r}): {e}")
    if not problems:
        builder_basis(doc)
    return problems

