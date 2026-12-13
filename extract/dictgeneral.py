"""Dictionary v2.1: one general node per NRM 1 element, from the rule cards, not from any job (W1.34, ADR 0057, build.md).

```
nrm1-rules.v1.json cards + nrm1-map.v1.json + v2's elements  (groups 9 to 13 left out: prelims, overheads, risks)
   │ code: per element, a general node of type 'unspecified' on every axis, in the card's unit, and one in 'item'
   │       (an element with no card: its nodes' most common unit); an element with no node gets a name from the card
   ▼
dictionary.v2.json, version 2.1 (same checks: schema, text leak)
   │ then, optional: lines the build left on other are placed once more on the frozen v2.1 (extract/dictcover.py)
   ▼
OUT (laptop): placements, coverage before and after
```

A line of an element can then land on a typed node or the element's general node; only prelims, provisional sums,
options, notes and headings stay on other.

    python -m extract.dictgeneral [--run RUN --union U --model opus]   (no --run: add the nodes only)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from extract import dictbuild as B
from extract import dictionary as DI

RULES = DI.METHOD / "nrm1-rules.v1.json"
FACES = {"1.1.1": "foundation", "1.1.2": "foundation", "1.1.3": "slab", "2.2": "floor", "2.3.1": "roof",
         "2.3.2": "roof", "2.3.4": "roof_edge", "2.3.5": "opening", "2.5.1": "ext_wall", "2.5.4": "ceiling",
         "2.6": "opening", "2.7.1": "int_wall", "2.8": "opening", "3.1": "wall_lining", "3.2": "floor",
         "3.3": "ceiling"}
HOW = {"m": "length", "m2": "area", "m3": "volume", "nr": "counted", "t": "weight in tonnes", "kg": "weight",
       "item": "one sum", "week": "by the week"}


def cards() -> dict[str, dict]:
    """Element code -> {name, unit}: the rule cards first, then the map's elements (first name wins)."""
    out: dict[str, dict] = {}
    for c in json.loads(RULES.read_text(encoding="utf-8"))["cards"]:
        if c["code"].count(".") == 2:
            out.setdefault(c["code"], {"name": c["element"], "unit": c["unit"]})
    for code, name in B.element_names().items():
        if code.count(".") == 2:
            out.setdefault(code, {"name": name, "unit": None})
    return out


def _faces(el: str) -> str:
    return FACES.get(el) or FACES.get(DI.group_of(el)) or "none"


def _prefix(e: dict, name: str) -> str:
    if e.get("nodes"):
        return e["nodes"][0]["id"].split(".")[0]
    out = ""
    for w in re.findall(r"[a-z]+", name.lower()):
        if w in ("and", "of", "the", "or", "to", "up"):
            continue
        if out and len(out) + 1 + len(w) > 24:
            break
        out = f"{out}_{w}" if out else w
    return out


def add_general(dic: dict, version: str = "2.1") -> tuple[dict, dict[str, int]]:
    """v2 -> v2.1: a general node per element and unit; returns the new dictionary and the count added per group."""
    dic = json.loads(json.dumps(dic))
    groups = {g["nrm"]: g for g in dic["groups"]}
    els = {e["nrm"]: e for g in dic["groups"] for e in g["elements"]}
    card = cards()
    ids = {n["id"] for n in DI.nodes(dic)}
    added: Counter = Counter()
    for code in sorted(set(card) | set(els), key=lambda c: [int(x) for x in c.split(".")]):
        g = DI.group_of(code)
        if B.NO_NODES.match(code):
            continue
        grp = groups.setdefault(g, {"nrm": g, "name": B.GROUPS.get(g, g), "other": f"{g}.other", "elements": []})
        if code not in els:
            els[code] = {"nrm": code, "name": card[code]["name"], "axes": ["material"], "types": [], "nodes": []}
            grp["elements"].append(els[code])
        e = els[code]
        units = [card.get(code, {}).get("unit")
                 or Counter(n["unit"] for n in e["nodes"]).most_common(1)[0][0], "item"]
        pre = _prefix(e, e["name"])
        typ = {ax: "unspecified" for ax in e["axes"]}
        for u in dict.fromkeys(units):
            if any(n["unit"] == u and n["type"] == typ and (typ or n["id"].endswith(f".general_{u}"))
                   for n in e["nodes"]):
                continue                                  # the element already has its general node in this unit
            nid = f"{pre}.general_{u}"
            if nid in ids:                                # two elements share a word (5.6.3, 5.6.4): add the code
                nid = f"{pre}_{code.replace('.', '_')}.general_{u}"
            item = u == "item"
            e["nodes"].append({"id": nid, "type": dict(typ), "layer": "whole", "unit": u, "faces": _faces(code),
                               "measured_at": "job" if item else "storey", "line_at": "job" if item else "building",
                               "what": f"{e['name']}, type not given, {HOW[u]}"[:120]})
            ids.add(nid)
            added[g] += 1
        if typ not in e["types"] and any(n["type"] == typ for n in e["nodes"]):
            e["types"].append(dict(typ))
    for g in groups.values():
        g["elements"].sort(key=lambda e: [int(x) for x in e["nrm"].split(".")])
    dic["groups"] = sorted(groups.values(), key=lambda g: [int(x) for x in g["nrm"].split(".")])
    dic["version"] = version
    dic["about"] = dic["about"].split(" v2.1:")[0] + (
        " v2.1: every NRM 1 element of the rule cards and the map has a general node (type 'unspecified', the card's "
        "unit, and 'item'), added by code from the cards, not from any job (extract/dictgeneral.py).")
    return dic, dict(added)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", type=Path, help="the build's OUT folder (items.json, placements.json)")
    ap.add_argument("--union", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    base = json.loads((a.run / "dictionary.v2.json").read_text(encoding="utf-8")) if a.run else DI.load()
    dic, added = add_general(base)
    problems = DI.check_schema(dic)
    union = json.loads(a.union.read_text(encoding="utf-8")) if a.union else []
    leak = DI.check_text_leak(dic, [ln["text"] for ln in union if ln.get("side") == "firm"]) if union else []
    print(f"general nodes added {sum(added.values())}: {added}; nodes now {len(DI.nodes(dic))}")
    print(f"checks {problems[:10]}; leak {leak[:10]}")
    if problems or leak:
        return 1
    if a.run and union:
        from extract import dictcover as C
        from extract import llm
        its = json.loads((a.run / "items.json").read_text(encoding="utf-8"))
        placed = json.loads((a.run / "placements.json").read_text(encoding="utf-8"))
        by_uid = {u: placed[iid] for iid, it in its.items() for u in it["uids"]}
        before, _ = C.report([ln for ln in union if ln["side"] == "firm"], by_uid)
        lost = [ln for ln in union if by_uid[ln["uid"]].endswith("other")
                and not B.NO_NODES.match(B.element_of(ln.get("code")))]
        again = C.place(dic, lost, a.run / "general", llm.claude_call(a.model, 3.0, 900), 150, a.workers)
        after_uid = by_uid | {u: n for u, n in again.items() if not n.endswith("other")}
        after, others = C.report([ln for ln in union if ln["side"] == "firm"], after_uid)
        (a.run / "general").mkdir(exist_ok=True)
        (a.run / "general" / "placements.json").write_text(json.dumps(after_uid, indent=0), encoding="utf-8")
        (a.run / "general" / "coverage.json").write_text(json.dumps({"before": before, "after": after,
                                                                      "other": others}, indent=1), encoding="utf-8")
        held = Counter(after_uid.values())
        print(json.dumps({j: [before[j]["share"], after[j]["share"]] for j in before}))
        print(f"general nodes holding a line: {sum(1 for n in DI.nodes(dic) if '.general_' in n['id'] and held[n['id']])}")
        if any((after[j]["share"] or 0) < (before[j]["share"] or 0) for j in before):
            print("coverage dropped: not written")
            return 1
    DI.DICTIONARY.write_text(json.dumps(dic, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {DI.DICTIONARY}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
