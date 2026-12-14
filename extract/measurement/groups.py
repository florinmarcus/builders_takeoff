"""House rules by NRM group (ADR 0068 step 1; moved from extract/keyed.py, where the draft judged the house).

- lost group: an NRM group with LOST_GROUP_MIN or more listed measured entries and no answer at all (no quantity,
  no question). A broken frame or call. The house is refused (validate.py).
- groups asked: such a group answered all with questions, no quantity. Not a problem (rule 4: a question is an
  answer); a record for the deep dive, reported in the draft's key check.
"""
from __future__ import annotations

from extract.keyset import is_item_entry

LOST_GROUP_MIN = 3    # a group of 1 or 2 entries with no answer is left to its lines; 3 or more with none is a lost group


def measured_entries_by_group(key_set: dict, nodes: dict[str, dict]) -> dict[str, list[str]]:
    """NRM group -> the ids of its listed measured entries (item entries left out)."""
    by: dict[str, list[str]] = {}
    for e in key_set.get("entries") or []:
        if e.get("outcome") != "listed" or is_item_entry(e):
            continue
        n = nodes.get(e.get("node")) or {}
        by.setdefault(n.get("group") or str(e.get("node")).split(".")[0], []).append(e["id"])
    return by


def entries_with_quantity(house: dict | None) -> set:
    return {q.get("entry") for q in (house or {}).get("quantities") or [] if isinstance(q.get("value"), (int, float))}


def entries_asked(house: dict | None) -> set:
    """Entries the house answered with a question (a result 'question', or a question on the entry): an answer."""
    h = house or {}
    return ({r.get("entry") for r in h.get("results") or [] if r.get("outcome") == "question"}
            | {q.get("entry") for q in h.get("questions") or [] if q.get("entry")})


def lost_groups(key_set: dict, house: dict | None, nodes: dict[str, dict]) -> list[dict]:
    """NRM groups the key set lists measured work in (listed entries, not items) where the house gave no answer at
    all, neither a quantity nor a question: a whole group lost. A group the house answered all with questions is not
    lost: its lines carry the questions (rule 4), and `groups_asked` names it. Groups of fewer than LOST_GROUP_MIN
    measured entries are left to their lines."""
    answered = entries_with_quantity(house) | entries_asked(house)
    return [{"group": g, "entries": len(ids)} for g, ids in sorted(measured_entries_by_group(key_set, nodes).items())
            if len(ids) >= LOST_GROUP_MIN and not any(i in answered for i in ids)]


def groups_asked(key_set: dict, house: dict | None, nodes: dict[str, dict]) -> list[dict]:
    """Groups of LOST_GROUP_MIN or more measured entries where the house gave no quantity, only questions: not a
    refusal, a record for the deep dive (rung 6: F-007 2.7 and 8.7, F-012 8.2, 'not dimensioned')."""
    got, lost = entries_with_quantity(house), {m["group"] for m in lost_groups(key_set, house, nodes)}
    return [{"group": g, "entries": len(ids)} for g, ids in sorted(measured_entries_by_group(key_set, nodes).items())
            if len(ids) >= LOST_GROUP_MIN and g not in lost and not any(i in got for i in ids)]
