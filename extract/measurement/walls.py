"""Internal walls against the code wall runs (W1.93, NRM 1 2.7.1; causes.md C): plain code, no model.

The house used to take one thickness class of the wall runs per wall type and drop the rest (F-012: the 160 to 250
and over 250 mm runs, 27 m), and a thick internal wall could end up as external wall. Three rules:

```
wall runs (WR-<ref>, one sheet per storey)            house quantities (int_wall, m2, whole)
  internal run by class: up to 110 .. over 250          area / storey height = metres of internal wall
            │                                                       │
            └──── 1. cover: metres >= COVER_MIN x the run of ALL classes, per storey ────┘
                       short: the int call is sent back once, naming each class left out (class, metres, storey);
                       still short: a house problem (refused)
  room perimeters, frame girth ── 2. cross-check: run >= (1 - CROSS_GAP) x (perimeters - inside girth) / 2
                                     short: a code question naming the storey (wall runs missed walls; the model cannot fix them)
  external wall entries (m2) ──── 3. never on WR-: a run wall runs mark internal is never measured as external
```

Thresholds and their evidence: architecture/design/rules-register.md ("Internal walls against the wall runs").
"""
from __future__ import annotations

import re
from collections import defaultdict

COVER_MIN = 0.8      # house internal wall metres (area / height) against the wall runs' internal run, all classes
CROSS_GAP = 0.25     # wall runs' internal run under (perimeters - inside girth) / 2 by more than this: walls missed
MIN_CLASS_M = 1.0    # a class shorter than this is not named as left out (nibs, jambs)
CLASS_WORDS = {      # how a quantity's basis may name a wall runs class (extract/wallruns.py CLASSES)
    "up to 110": r"up to 110|<\s*110|under 110",
    "110 to 160": r"110\s*(?:to|-|–)\s*160",
    "160 to 250": r"160\s*(?:to|-|–)\s*250",
    "over 250": r"over 250|>\s*250|above 250",
}


def runs_by_storey(wall_runs: dict) -> dict[str, tuple[str, dict]]:
    """The wall runs sheet of each storey (WR-<ref>, never a room), the first one as the house's checks take it."""
    out: dict[str, tuple[str, dict]] = {}
    for k, v in sorted((wall_runs or {}).items()):
        if "/" in str(k) or not isinstance(v, dict) or not v.get("storey"):
            continue
        out.setdefault(v["storey"], (k, v))
    return out


def _heights(frame: list[dict]) -> tuple[dict, dict]:
    by_id, by_storey = {}, defaultdict(list)
    for f in frame or []:
        if f.get("kind") == "height" and isinstance(f.get("value"), (int, float)) and f["value"] > 0:
            by_id[f.get("id")] = f
            by_storey[f.get("storey")].append(f)
    return by_id, by_storey


def _height(q: dict, by_id: dict, by_storey: dict) -> float | None:
    """The storey height a wall quantity is divided by: the frame height it cites, else the storey's whole-building
    height, else the storey's tallest part."""
    cited = [by_id[r]["value"] for r in q.get("refs") or [] if r in by_id]
    if cited:
        return max(cited)
    fs = by_storey.get(q.get("storey")) or []
    whole = [f["value"] for f in fs if not f.get("part")]
    return max(whole or [f["value"] for f in fs]) if fs else None


def _wall_entries(ks: dict, nodes: dict) -> set[str]:
    return {e["id"] for e in ks.get("entries") or [] if e.get("outcome", "listed") == "listed"
            and (n := nodes.get(e.get("node")) or {}).get("faces") == "int_wall"
            and n.get("unit") == "m2" and n.get("layer") == "whole"}


def _named(cls: str, length: float, texts: list[str]) -> bool:
    words = re.compile(CLASS_WORDS.get(cls, re.escape(cls)), re.I)
    figs = {f"{length:.2f}", f"{length:.1f}", f"{length:g}"}
    figure = re.compile(r"(?<![\d.])(?:" + "|".join(re.escape(f) for f in figs) + r")(?![\d])")
    return any(words.search(t) or figure.search(t) for t in texts)


def cover_findings(ks: dict, nodes: dict, quantities: list[dict], results: list[dict], frame: list[dict],
                   wall_runs: dict) -> list[str]:
    """Rule 1: per storey, the house's internal wall metres (area / height) against the wall runs' internal run of
    every thickness class. Each finding names the storey, the sheet and each class left out with its metres."""
    mine = _wall_entries(ks, nodes)
    if not mine:
        return []
    outcome = {r.get("entry"): r.get("outcome") for r in results or []}
    if all(outcome.get(i) == "question" for i in mine):
        return []                                  # the house asked about every internal wall entry: no number to check
    by_id, by_storey = _heights(frame)
    got, texts = defaultdict(float), defaultdict(list)
    for q in quantities or []:
        if q.get("entry") not in mine or not isinstance(q.get("value"), (int, float)):
            continue
        h = _height(q, by_id, by_storey)
        if h:
            got[q.get("storey")] += q["value"] / h
        texts[q.get("storey")].append(f"{q.get('basis') or ''} {q.get('expr') or ''}")
    out = []
    for st, (ref, w) in sorted(runs_by_storey(wall_runs).items()):
        classes = {c: v for c, v in (w.get("internal_runs_m_by_class") or {}).items() if isinstance(v, (int, float))}
        run = w.get("internal_wall_run_m") or sum(classes.values())
        if not run or not by_storey.get(st) or got.get(st, 0) >= COVER_MIN * run:
            continue
        left = [(c, v) for c, v in sorted(classes.items()) if v >= MIN_CLASS_M and not _named(c, v, texts[st])]
        left = left or [(c, v) for c, v in sorted(classes.items()) if v >= MIN_CLASS_M]
        what = ", ".join(f"{c} mm {v:.1f} m" for c, v in left) or f"{run:.1f} m"
        out.append(f"internal walls on {st}: the house measures {got.get(st, 0):.1f} m (area / storey height of the "
                   f"internal wall entries) of the {run:.1f} m internal run {ref} gives over every thickness class, "
                   f"under {COVER_MIN:.0%}; not measured: {what} (storey {st}). Every internal run is an internal "
                   f"wall, whatever its thickness, a wall over 250 mm too, never an external wall: measure each class "
                   f"on the wall type it is (split by what the plan shows, else the main type and a question)")
    return out


def external_findings(ks: dict, nodes: dict, quantities: list[dict]) -> list[str]:
    """Rule 3: an external wall area (ext_wall, m2) citing the wall runs: they mark their runs internal (the external
    walls are the frame's girth and faces), so a wall they mark internal is never measured as external."""
    ents = {e["id"]: e for e in ks.get("entries") or []}
    out = []
    for q in quantities or []:
        n = nodes.get((ents.get(q.get("entry")) or {}).get("node")) or {}
        if n.get("faces") != "ext_wall" or n.get("unit") != "m2":
            continue
        wr = [r for r in q.get("refs") or [] if str(r).startswith("WR-")]
        if wr:
            out.append(f"{q.get('entry')} ({ents[q['entry']]['node']}) on {q.get('storey')} cites {', '.join(wr)}: the "
                       f"wall runs measure internal walls; a wall they mark internal is never an external wall: "
                       f"measure it on an internal wall entry, and the external wall from the frame's faces")
    return out


def cross_findings(frame: list[dict], wall_runs: dict) -> list[str]:
    """Rule 2: the wall runs' internal run of a storey against (sum of room perimeters - inside girth) / 2. Each
    internal wall has a room on both faces; the inside girth is the outer girth less 8 x the wall thickness
    (outline_gross - outline_inside = girth x thickness), for any square-cornered outline."""
    whole = defaultdict(dict)
    for f in frame or []:
        if (f.get("kind") in ("girth", "outline_gross", "outline_inside") and not f.get("part")
                and isinstance(f.get("value"), (int, float))):
            whole[(f.get("storey"), f.get("building"))][f["kind"]] = f["value"]
    out = []
    for st, (ref, w) in sorted(runs_by_storey(wall_runs).items()):
        per, run = w.get("room_perimeter_m"), w.get("internal_wall_run_m")
        blds = [v for (s, _), v in whole.items() if s == st and len(v) == 3 and v["girth"] > 0]
        if not per or run is None or not blds:
            continue
        inside = 0.0
        for v in blds:
            t = (v["outline_gross"] - v["outline_inside"]) / v["girth"]
            if not 0 < t < 1:
                break
            inside += v["girth"] - 8 * t
        else:
            est = (per - inside) / 2
            if est > 0 and run < (1 - CROSS_GAP) * est:
                out.append(f"wall runs on {st} ({ref}) find {run:.1f} m of internal wall; the room perimeters "
                           f"({per:.1f} m) less the inside girth of the external wall ({inside:.1f} m), halved, give "
                           f"{est:.1f} m: over {CROSS_GAP:.0%} short, the wall runs missed walls on {st}")
    return out


def wall_doubts(ks: dict, nodes: dict, quantities: list[dict], results: list[dict], frame: list[dict],
                wall_runs: dict) -> list[str]:
    """What one entries call is sent back for (once): rules 1 and 3 on its own quantities."""
    return (cover_findings(ks, nodes, quantities, results, frame, wall_runs)
            + external_findings(ks, nodes, quantities))


def wall_problems(ks: dict, house: dict, nodes: dict) -> list[str]:
    """Rules 1 and 3 on a whole house; each a problem (the house is refused, ADR 0068)."""
    wr = house.get("wall_runs") or {}
    q, frame = house.get("quantities") or [], house.get("frame") or []
    return ([f"W1.93 {p}" for p in cover_findings(ks, nodes, q, house.get("results") or [], frame, wr)]
            + [f"W1.93 {p}" for p in external_findings(ks, nodes, q)])


def wall_questions(house: dict) -> list[str]:
    """Rule 2 on a whole house: a code question per storey (never a refusal: the wall runs are code's reading, the
    house cannot mend them, and the job must still run)."""
    return cross_findings(house.get("frame") or [], house.get("wall_runs") or {})
