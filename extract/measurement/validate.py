"""The house's one validator (ADR 0067, ADR 0068 step 1): every house rule as a named function, `validate_house`
lists them. Domain code: no file, no model, no print. Contract: architecture/design/dictionary/stages/3-house.md.

```
validate_house(key_set, house, nodes, enums, facts) -> problems ([] = a valid house)
  ├─ validate_results   per result, per quantity, per tag, per change-log row (stages/3-house.md)
  ├─ numbers_grounded   every figure traced to a sheet, a frame figure or an assumption   (facts given)
  ├─ blind_sheets       no m, m2, m3 off a sheet with no scale and no figure (P138)       (facts given)
  ├─ legend_items       every legend item of an entry counted from a SYM- sheet is counted or asked (W1.92,
  │                     services.legend_items_uncounted; the fix turn named them first); an item of another
  │                     listed entry's node never counted here (W1.100, K35)                   (facts given)
  └─ lost_groups        no NRM group of 3+ measured entries with no answer at all (groups.py)
```

A house with problems is refused where it is built (`extract.house8.save`): `house.failed.json`, never
`house.json`. The draft trusts a `house.json`.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from extract.measurement.groups import lost_groups
from extract.measurement.services import legend_items_uncounted
from extract.measurement.walls import wall_problems


@dataclass(frozen=True)
class SheetFacts:
    """What the sheet rules read: facts per page ref, grounds (frame, wall runs, roof plans ...), and the page refs
    of the blind sheets (Drawings: `house8.blind_sheet`)."""
    sheets: dict
    grounds: dict
    blind_pages: frozenset = field(default_factory=frozenset)


MISSING_FIGURE = re.compile(r"\b(scale|dimension|size|length|width|depth|height|area|extent|figure|quantity|count|"
                            r"how (many|much|long|far|deep|wide)|not (drawn|shown|dimensioned)|no (drawing|plan))",
                            re.I)


def type_only(e: dict, questions: list[dict]) -> bool:
    """W1.59 C6: an entry kept as a question only because its type is open (wet or electric, the finish not named):
    not a usual item, not counted in another entry, and every question on it asks the type, or gives a reason that
    names no missing figure. Its quantity is on the drawings, so it is measured, the type to confirm (rule 4: a
    missing figure stays a question)."""
    if e.get("outcome") != "question" or e.get("counted_in") or (e.get("type") or {}).get("rung") == "usual":
        return False
    qs = [q for q in questions if q.get("entry") == e.get("id")]
    texts = [str(q.get("text") or "") for q in qs if q.get("kind") != "type"] + [str(e.get("reason") or "")]
    return bool(qs) and not any(MISSING_FIGURE.search(t) for t in texts) and \
        all(q.get("kind") in ("type", "other") for q in qs)


def to_measure(key_set: dict, nodes: dict[str, dict]) -> list[dict]:
    """Every listed entry on a real node (to_confirm ones included); never an `other` entry. An entry kept as a
    question for its type only (`type_only`) is measured too, as type to confirm (W1.59 C6)."""
    qs = key_set.get("questions") or []
    out = []
    for e in key_set.get("entries") or []:
        if not (nodes.get(e.get("node")) or {}).get("element"):
            continue
        if e.get("outcome") == "listed":
            out.append(e)
        elif type_only(e, qs):
            out.append(e | {"type": dict(e.get("type") or {}) | {"status": "to_confirm"}})
    return out


def catch_alls(key_set: dict, nodes: dict[str, dict]) -> list[dict]:
    """W1.59 C6: listed catch-all entries (an `other` node, no element) that hold schedule or legend rows: work the
    house never measures. Each must show as a code question, never pass silently."""
    return [e for e in key_set.get("entries") or [] if e.get("outcome") == "listed"
            and not (nodes.get(e.get("node")) or {}).get("element") and (e.get("rows") or e.get("legend"))]


def entry_order(i) -> tuple:
    """e2 before e10; other ids after."""
    m = re.fullmatch(r"e(\d+)", str(i))
    return (0, int(m.group(1))) if m else (1, str(i))


def level_problem(q: dict, e: dict, n: dict, storeys: list[str]) -> str | None:
    """A quantity at its node's `measured_at`: building and storey on the lists, layer the node's."""
    at, s, room = n.get("measured_at"), q.get("storey"), q.get("room")
    if q.get("building") not in (e.get("buildings") or []):
        return f"building {q.get('building')!r} is not one of the entry's {e.get('buildings')}"
    if s not in storeys:
        return f"storey {s!r} is not a storey of the enums"
    if q.get("layer", n.get("layer", "whole")) != n.get("layer", "whole"):
        return f"layer {q.get('layer')!r} is not the node's {n.get('layer')!r}"
    if at == "room" and (not room or s == "all"):
        return "a room-level entry needs storey and room on every quantity (code adds the storey total)"
    if at == "storey" and (room or s == "all"):
        return "a storey-level entry gives one quantity per storey, no room"
    if at in ("building", "job") and (room or s != "all"):
        return f"a {at}-level entry gives storey 'all' and no room"
    ks_storeys = e.get("storeys") or []
    if at in ("room", "storey") and ks_storeys and "all" not in ks_storeys and s not in ks_storeys:
        return f"storey {s!r} is not one of the entry's {ks_storeys} (send it to the change log)"
    return None


# ---------- rules on one result ----------

def result_on_listed_entry(r: dict, entries: dict, want: set) -> str | None:
    i = r.get("entry")
    if i in want:
        return None
    why = "is not a listed entry" if i in entries else "is no entry"
    return f"result for {i!r}: {why} (a quantity on no entry)"


def one_result_per_entry(r: dict, seen: dict) -> str | None:
    return f"{r.get('entry')}: two results" if r.get("entry") in seen else None


def outcome_on_list(r: dict, enums: dict) -> str | None:
    return None if r.get("outcome") in enums["house_outcomes"] else f"{r.get('entry')}: outcome {r.get('outcome')!r}"


def question_has_text(r: dict) -> str | None:
    return f"{r.get('entry')}: question with no text" if r.get("outcome") == "question" and not r.get("question") \
        else None


def every_listed_entry_has_a_result(want: set, results: dict) -> list[str]:
    return [f"{i}: listed entry with no result (measured or question)"
            for i in sorted(want - set(results), key=entry_order)]


# ---------- rules on one quantity ----------

def quantity_on_listed_entry(q: dict, want: set) -> str | None:
    return None if q.get("entry") in want else f"{q.get('id')}: on {q.get('entry')!r}, not a listed entry"


def quantity_means_measured(q: dict, results: dict) -> str | None:
    i = q.get("entry")
    return None if (results.get(i) or {}).get("outcome") == "measured" else \
        f"{q.get('id')}: entry {i} is not measured but has a quantity"


def quantity_has_sources(q: dict) -> str | None:
    return None if q.get("refs") and q.get("basis") else \
        f"{q.get('id')} ({q.get('entry')}): a quantity needs sources (refs) and how it was measured (basis)"


def quantity_computes(q: dict) -> str | None:
    return None if isinstance(q.get("value"), (int, float)) else \
        f"{q.get('id')} ({q.get('entry')}): expression does not compute: {q.get('expr')}"


def unit_is_the_entry(q: dict, e: dict, n: dict) -> str | None:
    return None if q.get("unit") == (e.get("unit") or n.get("unit")) else \
        f"{q.get('id')} ({q.get('entry')}): unit {q.get('unit')!r} not the entry's {e.get('unit')!r}"


def level_is_the_node(q: dict, e: dict, n: dict, storeys: list[str]) -> str | None:
    p = level_problem(q, e, n, storeys)
    return f"{q.get('id')} ({q.get('entry')}): {p}" if p else None


def one_quantity_per_key(q: dict, seen: set) -> str | None:
    k = (q.get("entry"), q.get("building"), q.get("storey"), q.get("room"), q.get("layer"))
    return f"{q.get('id')} ({q.get('entry')}): two quantities on one key {k[1:]}" if k in seen else None


# ---------- rules on the whole house ----------

def measured_has_a_quantity(results: dict, by_entry: dict) -> list[str]:
    return [f"{i}: measured with no quantity" for i, r in results.items()
            if r.get("outcome") == "measured" and not by_entry.get(i)]


def schedule_count(e: dict, key_set: dict) -> int | None:
    """W1.113 (K48): the entry's `expect_count`, or None when every row it holds is a legend row (a schedule of kind
    me_legend): a legend row names a kind of symbol, not one item, so the rows' sum is no count (F-012: 5 legend
    rows on 3 sheets gave 'the schedule 15' against 8 data outlets drawn). The symbols checks compare those
    (services.py). A key set with no schedule kinds (one call's part) keeps the expect_count."""
    kinds = {s.get("id"): s.get("kind") for s in key_set.get("schedules") or []}
    rows = e.get("rows") or []
    if rows and kinds and all(kinds.get(str(r).split(".")[0]) == "me_legend" for r in rows):
        return None
    return e.get("expect_count")


def count_is_the_schedule(want: set, entries: dict, results: dict, by_entry: dict, questions: list[dict],
                          key_set: dict | None = None) -> list[str]:
    """A count unlike the schedule's needs a count question."""
    asked = {(q.get("entry"), q.get("kind")) for q in questions}
    out = []
    for i in want:
        e = entries[i]
        want_n = schedule_count(e, key_set or {})
        if want_n is not None and (results.get(i) or {}).get("outcome") == "measured":
            got = sum(q.get("value") or 0 for q in by_entry.get(i, []))
            if abs(got - want_n) > 1e-6 and (i, "count") not in asked:
                out.append(f"{i}: count {got:g} is not the schedule's {want_n} and no count question")
    return out


def plan_tag_has_count_or_question(tags: list[dict]) -> list[str]:
    return [f"plan tag {t.get('tag')!r}: needs a count or a question" for t in tags
            if not t.get("tag") or not (isinstance(t.get("count"), (int, float)) or t.get("question"))]


def change_log_rows_complete(rows: list[dict]) -> list[str]:
    """Each row has stage, page, what, proposed node."""
    out = []
    for i, r in enumerate(rows):
        miss = [k for k in ("stage", "page", "what", "node") if not (r or {}).get(k)]
        if miss:
            out.append(f"change log row {i + 1}: no {', '.join(miss)}")
    return out


def validate_results(key_set: dict, house: dict, nodes: dict[str, dict], enums: dict) -> list[str]:
    """The house's rules on its results, quantities, tags and change log (stages/3-house.md). Also the per-call check
    of one call's answer (`house_calls.measure_entries`). Empty = pass."""
    out: list[str] = []
    entries = {e["id"]: e for e in key_set.get("entries") or []}
    want = {e["id"] for e in to_measure(key_set, nodes)}
    storeys = enums["storeys"]
    results: dict = {}
    for r in house.get("results") or []:
        p = result_on_listed_entry(r, entries, want)
        if p:
            out.append(p)
            continue
        out += [p for p in (one_result_per_entry(r, results), outcome_on_list(r, enums), question_has_text(r)) if p]
        results[r.get("entry")] = r
    out += every_listed_entry_has_a_result(want, results)
    by_entry = defaultdict(list)
    for q in house.get("quantities") or []:
        by_entry[q.get("entry")].append(q)
    seen: set = set()
    for q in house.get("quantities") or []:
        p = quantity_on_listed_entry(q, want)
        if p:
            out.append(p)
            continue
        e = entries[q["entry"]]
        n = nodes[e["node"]]
        out += [p for p in (quantity_means_measured(q, results), quantity_has_sources(q), quantity_computes(q),
                            unit_is_the_entry(q, e, n), level_is_the_node(q, e, n, storeys),
                            one_quantity_per_key(q, seen)) if p]
        seen.add((q.get("entry"), q.get("building"), q.get("storey"), q.get("room"), q.get("layer")))
    out += measured_has_a_quantity(results, by_entry)
    out += count_is_the_schedule(want, entries, results, by_entry, house.get("questions") or [], key_set)
    out += plan_tag_has_count_or_question(house.get("tags") or [])
    out += change_log_rows_complete(house.get("changelog") or [])
    return out


# ---------- rules that read the sheets ----------

MEASURED_UNITS = ("m", "m2", "m3")


def ground(house: dict, sheets: dict, grounds: dict) -> dict:
    """The old house's checks on these quantities and frame figures: cited sheets and dimension ids exist; numbers
    grounded. Returns {problems, ungrounded, uncited}."""
    from extract import house as H
    pseudo = {"quantities": [{"id": q["id"], "expr": q.get("expr") or "", "refs": q.get("refs")}
                             for q in house.get("quantities") or []]
              + [{"id": f["id"], "expr": f.get("expr"), "refs": f.get("refs")} for f in house.get("frame") or []],
              "assumptions": house.get("assumptions") or []}
    return H.check(pseudo, sheets, grounds)


def numbers_grounded(house: dict, facts: SheetFacts) -> list[str]:
    return ground(house, facts.sheets, facts.grounds)["problems"]


def blind_sheets(quantities: list[dict], blind_pages: frozenset | set) -> list[str]:
    """A measured quantity (m, m2, m3) whose every source is a sheet with no scale and no figure is a guess: a
    problem, so the call asks a question instead (AGENTS.md rule 4; P138). Counts need no scale; an assumption,
    a spec, a frame figure or a ground cited beside the sheet makes it not blind."""
    out = []
    for q in quantities:
        if not isinstance(q, dict) or str(q.get("unit")) not in MEASURED_UNITS:
            continue
        refs = [str(r).partition(":")[0] for r in q.get("refs") or []]
        if refs and all(s in blind_pages for s in refs):
            out.append(f"{q.get('id')}: measured off {', '.join(sorted(set(refs)))}, which print no scale and no "
                       f"figure: ask a question, or cite an assumption")
    return out


def lost_group_problems(key_set: dict, house: dict, nodes: dict[str, dict]) -> list[str]:
    return [f"NRM group {g['group']} lost: {g['entries']} measured entries and no answer at all (no quantity, no "
            f"question): a broken frame or call" for g in lost_groups(key_set, house, nodes)]


def validate_house(key_set: dict, house: dict, nodes: dict[str, dict], enums: dict,
                   facts: SheetFacts | None = None) -> list[str]:
    """Every house rule. Empty = a valid house. Without `facts` the sheet rules (grounding, blind sheets) are left
    out: a saved house rechecked with no scan folder (`house8.resettle`). W1.93: the internal walls against the code
    wall runs (`walls.wall_problems`: every thickness class covered, wall runs against the room perimeters, no
    internal run on an external wall entry)."""
    out = validate_results(key_set, house, nodes, enums)
    if facts is not None:
        out += numbers_grounded(house, facts)
        out += blind_sheets(house.get("quantities") or [], facts.blind_pages)
        out += [f"legend items: {f.text}" for f in legend_items_uncounted(key_set, house, facts.grounds)]
    return out + lost_group_problems(key_set, house, nodes) + wall_problems(key_set, house, nodes)
