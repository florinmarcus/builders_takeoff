"""Ask or measure, the same in every run (W1.114, cause K49): two plain-code rules after the house calls, so one run
never asks what the other measured from the same drawings, or the question is the same in both. Domain code: no file, no model, no print.

W1.109 (F-012, same inputs twice): r1 asked "board plus skim overlaps e267 (board) and e100 (skim)" and left the
wall finish out (R67, R71, R72 not found), r2 measured 611 m2; r1 asked for shower screens, cold and waste points
and counted one shower tray, r2 counted them per drawn shower room (R104, R105, R134, R136).

```
A. layers of one build-up (layer_carry)
   an entry asked, its question names an overlap or a double count with entries of the SAME element and the SAME
   faces (dictionary: element, faces, layer), a sibling measured in m2
     ──► the entry is a layer of that build-up: measured on the same area. Code copies the sibling's quantities
         (largest total; refs, expr, storey, room as they are), layer = the entry's own; the question goes
         (kept on the result as `was_asked`). Different elements (a partition's board, a wall finish) never.

B. implied counts, one per counted parent (implied_findings; ADR 0079 IMPLIED): a check, never a count
   PER_PARENT row: companion node <- parent nodes, per storey (a tray per shower valve, a screen per tray,
   a cold point per water fitting, a waste point per fitting with a waste)
   a listed companion entry covering the storey, parents counted there (nr) more than the companion
   (W1.120: a companion listed in the building on other storeys only: sent back to ask, naming the storey)
     ──► sent back once to the call (house_calls, `implied_doubts`) naming the parents and the rooms with none;
         still short, a code question (house8, kind `implied_count`). Code never writes the count (rule 4: the
         one-per-parent rows T1, T2 are guesses). `unless` nodes counted in a room take that room out.
```

Idempotent: a house already carried changes no more (the copied entry is measured). B's code questions are by `code`,
dropped and made again by `resettle`.
`layer_doubts` is the same test as A, as send-back text for the call that asked (house_calls, once).
Thresholds and evidence: architecture/design/rules-register.md ("Ask or measure, the same in every run").
"""
from __future__ import annotations

import re
from collections import defaultdict

CARRY_BY = "code-carry"           # quantities and log lines written here
OVERLAP = re.compile(r"overlap|double[- ]?count|count(?:ed|ing)? (?:it )?twice|counted in\b|twice over", re.I)
ENTRY_ID = re.compile(r"\be\d+\b")
WATER_FITTINGS = ("sanitary.basin_nr", "sanitary.bath_nr", "sanitary.sink_nr", "sanitary.wc_nr",
                  "sanitary.wc_wall_hung_nr", "sanitary.shower_valve_nr", "sanitary.level_shower_nr")
SHOWER_KINDS = ("sanitary.shower_valve_nr", "sanitary.level_shower_nr")     # one shower, counted on either node
# (companion, parents, unless in the same room, rule): in this order, so a tray filled here gets its screen
PER_PARENT = (
    ("sanitary.shower_tray_nr", ("sanitary.shower_valve_nr",),
     ("sanitary.level_shower_nr", "sanitary.wet_room_former_nr"), "W1.114 T1: a shower stands on a tray, unless "
                                                                   "the room is a wet room"),
    ("san_anc.shower_screen_nr", ("sanitary.shower_tray_nr",), (), "I13: a shower tray is closed by a screen"),
    ("cold_water.point_nr", WATER_FITTINGS, (), "I10: each water fitting is fed by a cold water point"),
    ("foul_ag.waste_point_nr", tuple(n for n in WATER_FITTINGS if not n.startswith("sanitary.wc")), (),
     "W1.114 T2: each fitting with a waste discharges at a waste point (a WC goes to the soil branch)"),
)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _norm(s) -> str:
    t = re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()
    return re.sub(r"\ben ?suite\b", "en suite", t)


def _in_building(e: dict, building) -> bool:
    bs = e.get("buildings") or []
    return not bs or building in bs or "all" in bs


def _covers(e: dict, building, storey) -> bool:
    bs, ss = e.get("buildings") or [], e.get("storeys") or []
    return (not bs or building in bs or "all" in bs) and (not ss or storey in ss or "all" in ss)


def _layered(n: dict) -> bool:
    return n.get("unit") == "m2" and n.get("faces") not in (None, "", "none") and n.get("layer") not in (None, "whole")


def same_build_up(a: dict, b: dict) -> bool:
    """Two nodes are layers of one build-up on one surface: one NRM element, one faces mark, both layered (m2)."""
    return (a.get("id") != b.get("id") and _layered(a) and _layered(b) and a.get("element") == b.get("element")
            and a.get("faces") == b.get("faces"))


def _index(ks: dict, house: dict):
    entries = {e["id"]: e for e in ks.get("entries") or [] if e.get("outcome", "listed") == "listed"}
    res = {r.get("entry"): r for r in house.get("results") or []}
    qs_by = defaultdict(list)
    for q in house.get("quantities") or []:
        if not q.get("check"):
            qs_by[q.get("entry")].append(q)
    return entries, res, qs_by


def overlap_siblings(ks: dict, nodes: dict, house: dict) -> list[tuple[str, list[str]]]:
    """(asked entry, its measured siblings in one build-up) for each entry rule A applies to."""
    entries, res, qs_by = _index(ks, house)
    out = []
    for i, e in entries.items():
        r = res.get(i) or {}
        text = str(r.get("question") or "")
        if r.get("outcome") != "question" or not OVERLAP.search(text):
            continue
        n = nodes.get(e.get("node")) or {}
        sib = [s for s in dict.fromkeys(ENTRY_ID.findall(text)) if s != i and s in entries
               and same_build_up(n, nodes.get(entries[s].get("node")) or {})
               and (res.get(s) or {}).get("outcome") == "measured"
               and any(q.get("unit") == "m2" and _num(q.get("value")) for q in qs_by.get(s, []))]
        if sib:
            out.append((i, sib))
    return out


def layer_doubts(ks: dict, nodes: dict, house: dict) -> list[str]:
    """Rule A as send-back text: the call measures the layer itself on the sibling's area."""
    return [f"{i}: asked as an overlap with {', '.join(sib)}, but these are layers of one build-up (one element, one "
            f"surface: dictionary layer marks). Layers are measured on the same area, never left out to avoid a "
            f"double count: measure {i} on the area of {sib[0]} (same rooms, same walls), citing the same sources"
            for i, sib in overlap_siblings(ks, nodes, house)]


def layer_carry(ks: dict, nodes: dict, house: dict) -> list[str]:
    """Rule A: copy the largest sibling layer's quantities onto the asked layer. Returns log lines."""
    entries, res, qs_by = _index(ks, house)
    log = []
    for i, sib in overlap_siblings(ks, nodes, house):
        e, n = entries[i], nodes.get(entries[i].get("node")) or {}

        def total(s):
            return sum(q["value"] for q in qs_by.get(s, []) if q.get("unit") == "m2" and _num(q.get("value")))
        src = max(sib, key=lambda s: (total(s), -sib.index(s)))
        sn = nodes.get(entries[src].get("node")) or {}
        new = []
        for q in qs_by.get(src, []):
            if q.get("unit") != "m2" or not _num(q.get("value")) or not _covers(e, q.get("building"), q.get("storey")):
                continue
            new.append({"id": f"{i}.k{len(new) + 1}", "entry": i, "node": e.get("node"),
                        "building": q.get("building"), "storey": q.get("storey"), "room": q.get("room"),
                        "layer": n.get("layer"), "unit": "m2", "expr_in": q.get("expr_in"), "expr": q.get("expr"),
                        "value": q["value"], "refs": list(q.get("refs") or []),
                        "basis": f"same area as {q.get('id')} ({sn.get('layer')} layer of one build-up): "
                                 f"{q.get('basis') or ''}".strip(), "by": CARRY_BY})
        if not new:
            continue
        r = res[i]
        r.update(outcome="measured", was_asked=r.get("question"), question=None, carried_by=CARRY_BY)
        house["quantities"] = (house.get("quantities") or []) + new
        house["questions"] = [x for x in house.get("questions") or [] if not (x.get("entry") == i
                                                                             and x.get("kind") == "measure")]
        log.append(f"{i}: layer of {src}'s build-up, {len(new)} quantities, {sum(q['value'] for q in new):.1f} m2 "
                   f"(was asked: overlap)")
    return log


def _room_named(room: str, qs: list[dict]) -> bool:
    k = _norm(room)
    if not k:
        return False
    for q in qs:
        if _norm(q.get("room")) == k:
            return True
        words = " | ".join([_norm(q.get("basis"))] + [_norm(str(x).rpartition("/")[2]) for x in q.get("refs") or []])
        if re.search(rf"(^|\s){re.escape(k)}(\s|$)", words):
            return True
    return False


def _fittings(qs: list[dict], node_of: dict) -> float:
    """How many fittings the parent counts give: one shower is one fitting however many shower nodes count it (a
    level shower and its valve, F-007), so per room the shower kinds give their largest count, not their sum."""
    plain, shower = 0.0, defaultdict(float)
    for q in qs:
        n = node_of.get(q.get("entry"))
        if n in SHOWER_KINDS:
            k = (_norm(q.get("room")), n)
            shower[k] += q["value"]
        else:
            plain += q["value"]
    rooms = defaultdict(float)
    for (room, _), v in shower.items():
        rooms[room] = max(rooms[room], v)
    return plain + sum(rooms.values())


def implied_findings(ks: dict, nodes: dict, house: dict) -> list[tuple[str, str]]:
    """Rule B: (companion entry, text) for each listed companion whose counts on a storey fall short of its counted
    parents there. Never a number written: the text names the parents and the rooms no companion count names."""
    entries, res, qs_by = _index(ks, house)
    node_of = {i: e.get("node") for i, e in entries.items()}
    counts = [q for qs in qs_by.values() for q in qs if q.get("unit") == "nr" and _num(q.get("value"))]
    out = []
    for comp, parents, unless, why in PER_PARENT:
        listed = [e for e in entries.values() if e.get("node") == comp]
        if not listed:
            continue
        par = [q for q in counts if node_of.get(q.get("entry")) in parents and q["value"] > 0]
        wet = {(q.get("building"), q.get("storey"), _norm(q.get("room"))) for q in counts
               if node_of.get(q.get("entry")) in unless and q["value"] > 0 and q.get("room")}
        par = [q for q in par if (q.get("building"), q.get("storey"), _norm(q.get("room"))) not in wet]
        mine = [q for q in counts if node_of.get(q.get("entry")) == comp]
        by_storey = defaultdict(list)
        for q in par:
            by_storey[(q.get("building"), q.get("storey"))].append(q)
        for (b, st), pq in sorted(by_storey.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
            e = next((x for x in listed if _covers(x, b, st)), None)
            n_par = _fittings(pq, node_of)
            if e is None:                          # W1.120 (K52): listed, but on another storey only: say so
                e = next((x for x in listed if _in_building(x, b)), None)
                if e is not None and n_par > 0:
                    pn = ", ".join(sorted({str(node_of.get(q.get("entry"))).split(".", 1)[1] for q in pq}))
                    rooms = ", ".join(dict.fromkeys(str(q.get("room")) for q in pq if q.get("room"))) or "none named"
                    out.append((e["id"], f"{e['id']} ({comp}) {b} {st}: {n_par:g} {pn} counted on {st} (rooms: "
                                         f"{rooms}); the key set lists {comp.split('.', 1)[1]} on "
                                         f"{e.get('storeys')} only, so no entry can count it on {st}. {why} (ADR "
                                         f"0079 implied): ask naming the storey and the rooms; the inventory "
                                         f"misses it there; never a count the drawings do not show"))
                continue
            have = [q for q in mine if q.get("building") == b and q.get("storey") == st]
            n_have = sum(q["value"] for q in have)
            if n_have >= n_par:
                continue
            rooms = [r for r in dict.fromkeys(str(q.get("room")) for q in pq if q.get("room"))
                     if not _room_named(r, have)]
            pnames = ", ".join(f"{sum(q['value'] for q in pq if node_of.get(q.get('entry')) == n):g} "
                               f"{n.split('.', 1)[1].removesuffix('_nr')}" for n in parents
                               if any(node_of.get(q.get("entry")) == n for q in pq))
            asked = (res.get(e["id"]) or {}).get("outcome") == "question"
            out.append((e["id"], f"{e['id']} ({comp}) {b} {st}: {pnames} counted, {n_have:g} {comp.split('.', 1)[1]} "
                                 f"{'(asked)' if asked else 'counted'}"
                                 + (f"; rooms with none: {', '.join(rooms)}" if rooms else "")
                                 + f". {why} (ADR 0079 implied): count it per drawn room from the plans, naming the "
                                   f"room and citing its refs, or ask naming the rooms; never a count the drawings "
                                   f"do not show"))
    return out


def implied_doubts(ks: dict, nodes: dict, house: dict) -> list[str]:
    """Rule B as send-back text for the call that holds the companion (house_calls, once)."""
    return [t for _, t in implied_findings(ks, nodes, house)]


def carry(ks: dict, nodes: dict, house: dict) -> list[str]:
    """Rule A (the only rule that writes quantities); the log lines go on house['_meta']['carried'] (house8)."""
    return layer_carry(ks, nodes, house)
