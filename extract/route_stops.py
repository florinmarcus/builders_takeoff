"""Why the route stopped, as questions for the person (W1.50; extract.md, "The route end to end").

Fail early (Florin): a stage that refuses stops the run there. Its reasons become questions, never a silent accept:
written to OUT/route.stopped.json (the record) and, when BT_TRACE is set, one trace event for the live page
(ADR 0045, ADR 0071: the page reads trace.jsonl). A run that ends well removes an older route.stopped.json.

    {"schema": "route.stopped.v1", "stage": "test1", "exit": 4, "questions": ["...", ...]}

Plain code, no model. Questions name the gap in the drawings' own terms (a storey, a group, a sheet); no firm text
beyond what test 1 and the house already print.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from extract import trace

FILE = "route.stopped.json"
MODEL_ANSWER, KEYSET_FAILED, DRAFT_FAILED, REVIEW_FAILED = 3, 5, 6, 7     # route exit codes (2, 4: the house's own)
STATION = {"keyset": "house", "test1": "house", "house": "house", "draft": "draft", "review": "draft"}
SAY = {"keyset": "Stopped: the list of work did not pass its checks",
       "test1": "Stopped before measuring: the list of work misses things the drawings show",
       "house": "Stopped: the building model was refused",
       "draft": "Stopped: the draft take-off failed its check",
       "review": "Stopped: the review file was not written"}


def test1_questions(t1: dict) -> list[str]:
    """Each test 1 miss not accepted, as a question. A test 1 that could not run is one question."""
    if t1.get("error"):
        return [f"Test 1 could not run ({t1['error']}). The house needs a test 1 result: is the scan complete "
                "(pages.json, transcripts)?"]
    return [f"Test 1: {m}. Is this work on the job? If yes, the key set must list it; if not, accept it by name "
            "with a reason (--accept-test1)." for m in t1.get("unaccepted") or []]


def house_questions(failed: Path) -> list[str]:
    """Each problem of a refused house (house.failed.json `_meta.problems`), as a question."""
    try:
        problems = json.loads(failed.read_text(encoding="utf-8"))["_meta"]["problems"]
    except (OSError, ValueError, KeyError, TypeError):
        return [f"The house stage stopped with no house.failed.json at {failed}; see route.log."]
    return [f"The building model was refused: {p}. What do the drawings say?" for p in problems]


def keyset_questions(folder: Path) -> list[str]:
    """The key set's failed checks (problems.json), as questions; none written: see route.log."""
    try:
        problems = json.loads((folder / "problems.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [f"The key set was not frozen and wrote no problems.json in {folder}; see route.log."]
    return [f"The list of work failed a check: {p}." for p in problems]


def draft_questions(draft: Path) -> list[str]:
    """What the draft's key check found wrong (draft13/draft.json), as questions."""
    try:
        kc = json.loads(draft.read_text(encoding="utf-8"))["key_check"]
    except (OSError, ValueError, KeyError, TypeError):
        return [f"The draft stage wrote no draft at {draft}; see route.log."]
    out = [f"The draft's key check: {k} {kc[k]}." for k in ("unused", "twice", "wrong_level", "query_disagrees",
                                                               "assumed_unflagged") if kc.get(k)]
    return out or ["The draft's key check failed; see route.log."]


def stop(out: Path, stage: str, code: int, questions: list[str], job: str) -> int:
    """Record the stop (OUT/route.stopped.json), tell the live page, print the questions. Returns the exit code."""
    rec = {"schema": "route.stopped.v1", "job": job, "stage": stage, "exit": code,
           "t": datetime.now().astimezone().isoformat(timespec="seconds"), "questions": questions}
    (Path(out) / FILE).write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    t = trace.folder()
    if t:
        lo, _ = trace.SPAN[stage]
        trace.event(t, STATION[stage], lo, f"{SAY[stage]}: {len(questions)} question"
                    f"{'' if len(questions) == 1 else 's'} for you", state="stopped", questions=questions)
    print(f"{SAY[stage]} (exit {code}):")
    for q in questions[:20]:
        print("  - " + q)
    return code


def clear(out: Path) -> None:
    """The run ended well: an older stop no longer holds."""
    (Path(out) / FILE).unlink(missing_ok=True)
