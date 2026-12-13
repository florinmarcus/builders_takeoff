"""Dictionary 2.4 (W1.34, E61): one item, one node. Unit twins merge into the node in NRM 1's unit. Plain code.

The build made a node per unit a line was written in: a threshold in m and in nr, a lintel in nr, m and item. NRM 1
sets the unit of an item, so the unit is not a type. Twins: same element, same type, same layer, same id stem
(the id less its unit suffix). The kept node's unit:

```
twins ──► the element's rule card unit, when a twin has it
      └─► else a part NRM 1 measures by length (linear: copings, trays, closers, sills, ridges, flashings, boards,
          sealant, ductwork) in m; a discrete part (lintels, vents, ties, steel members) in nr
      └─► else the one twin that is not a lump sum (item)
```

The other twins go; `merged` maps each old id to the kept one, so a key set or placement holding an old id moves by
lookup. A firm line in another unit stays on the node and is a known unit gap (test 2 reports it).

    python -m extract.dictmerge            # writes dictionary.v2.json as version 2.4, prints the counts
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from extract import keyset as K

RULES = K.DICTIONARY.with_name("nrm1-rules.v1.json")
UNIT = re.compile(r"_(m|m2|m3|nr|item|week|t)$")
LINEAR = re.compile(r"coping|tray|closer|sill|ridge|hip|flashing|board|sealant|ductwork|cast_stone|fibrous|paint|"
                    r"boxing|skirting|threshold")
DISCRETE = re.compile(r"lintel|vent|ties|steel|padstone")


def stem(nid: str) -> str:
    return UNIT.sub("", nid)


def twins(dic: dict) -> dict[tuple, list[dict]]:
    g = defaultdict(list)
    for gr in dic["groups"]:
        for e in gr["elements"]:
            for n in e["nodes"]:
                g[(e["nrm"], stem(n["id"]), json.dumps(n["type"], sort_keys=True), n.get("layer"))].append(n)
    return {k: v for k, v in g.items() if len({n["unit"] for n in v}) > 1}


def keep_unit(element: str, nodes: list[dict], card: dict) -> str | None:
    units = [n["unit"] for n in nodes]
    s = stem(nodes[0]["id"])
    if card.get(element) in units:
        return card[element]
    if LINEAR.search(s) and "m" in units:
        return "m"
    if DISCRETE.search(s) and "nr" in units:
        return "nr"
    rest = [u for u in dict.fromkeys(units) if u != "item"]
    return rest[0] if len(rest) == 1 else None


def merge(dic: dict, cards: dict) -> tuple[dict, dict[str, str], int]:
    """(dictionary 2.4, old id -> kept id, twin groups left apart)."""
    out = json.loads(json.dumps(dic))
    moved, apart, also = {}, 0, defaultdict(set)
    for (el, _, typ, _), ns in twins(dic).items():
        if set(json.loads(typ).values()) <= {"unspecified"}:
            continue                                   # the element's general nodes, one per unit and item (v2.1)
        u = keep_unit(el, ns, cards)
        if not u:
            apart += 1
            continue
        kept = next(n for n in ns if n["unit"] == u)
        for n in ns:
            if n["id"] != kept["id"]:
                moved[n["id"]] = kept["id"]
                also[kept["id"]].add(n["unit"])
    for gr in out["groups"]:
        for e in gr["elements"]:
            e["nodes"] = [n for n in e["nodes"] if n["id"] not in moved]
            for n in e["nodes"]:
                if also.get(n["id"]):
                    n["also_units"] = sorted(also[n["id"]])  # the twins' units: a second quantity may use them
    out["merged"] = dict(sorted((dic.get("merged") or {}).items())) | moved
    out["version"] = "2.4"
    out["about"] += (" v2.4: one item, one node: unit twins (same element, type, layer and id stem) merged into the "
                     "node in NRM 1's unit (rule card, else length for linear parts, count for discrete parts); "
                     "`merged` maps each old id to the kept one; `also_units` keeps the twins' units for a second quantity (E61).")
    return out, moved, apart


def canon(dic: dict, nid: str | None) -> str | None:
    """A node id as dictionary 2.4 holds it."""
    m = dic.get("merged") or {}
    while nid in m:
        nid = m[nid]
    return nid


def main(argv: list[str] | None = None) -> int:
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    if dic.get("version") == "2.4":
        print("already 2.4")
        return 0
    cards = {c["code"]: c["unit"] for c in json.loads(RULES.read_text(encoding="utf-8"))["cards"]}
    new, moved, apart = merge(dic, cards)
    K.DICTIONARY.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"2.4: {len(moved)} nodes merged into their twins; {apart} twin groups left apart")
    return 0


if __name__ == "__main__":
    sys.exit(main())


def remap_keyset(ks: dict, dic: dict, inp: dict | None = None) -> list[str]:
    """Rebuild rule `merge`: entries and questions on an old id move to the kept node, in its unit. Two entries of
    one building on one node fold into one: the listed one (else the first) keeps its id and takes the other's
    rows, codes and legend items; the other goes, and what pointed at it points at the kept one."""
    nodes = K.dict_nodes(dic)
    changed, held, gone = [], {}, {}
    order = sorted(ks["entries"], key=lambda e: e.get("outcome") != "listed")
    for e in order:
        new = canon(dic, e["node"])
        if new != e["node"]:
            e["node"], e["unit"] = new, nodes[new]["unit"]
            changed.append(e["id"])
        for b in e.get("buildings") or []:
            k = held.get((new, b))
            if k and k is not e:
                k["rows"] = list(dict.fromkeys((k.get("rows") or []) + (e.get("rows") or [])))
                t, nt = k.setdefault("type", {}), e.get("type") or {}
                t["codes"] = sorted(set(t.get("codes") or []) | set(nt.get("codes") or []))
                if e.get("legend"):
                    k["legend"] = (k.get("legend") or []) + e["legend"]
                gone[e["id"]] = k["id"]
                break
            held[(new, b)] = e
    ks["entries"] = [e for e in ks["entries"] if e["id"] not in gone]
    for e in ks["entries"]:
        if e.get("counted_in") in gone:
            e["counted_in"] = gone[e["counted_in"]]
    ks["questions"] = [q for q in ks.get("questions") or [] if q.get("entry") not in gone]
    for n, q in enumerate(ks["questions"], 1):
        q["id"], q["node"] = f"q{n}", canon(dic, q.get("node"))
    if inp:
        K.fill_counts(ks, inp["rows"])
    return changed + [f"{a} into {b}" for a, b in gone.items()]


# ---------- dictionary 2.5 (E66): legend items with no node ----------

NEW_25 = {  # element -> nodes, our own words; NRM 1 cited by element number only
    "5.12.1": [{"id": "comms.call_point_nr", "type": {"material": "call_point"}, "layer": "whole", "unit": "nr",
                "faces": "none", "measured_at": "storey", "line_at": "building",
                "what": "manual fire alarm call point, break glass, each"}],
    "5.12.3": [{"id": "control.wireless_gateway_nr", "type": {}, "layer": "whole", "unit": "nr", "faces": "none",
                "measured_at": "storey", "line_at": "building",
                "what": "wireless hub or gateway linking a lighting or building control system, each"}],
}
AKA_25 = {  # node -> other words a drawing uses for the same item
    "comms.data_outlet_nr": ["telecom", "telephone"],
    "lighting.downlight_nr": ["recessed", "directional", "spotlight"],
    "lighting.pendant_point_nr": ["bayonet", "lampholder"],
    "lighting.door_switch_nr": ["microswitch"],
    "aircon.indoor_unit_nr": ["air conditioning", "air conditioner"],
    "heating.wet_ufh_m2": ["underfloor heating"],
}


def to_25(dic: dict) -> dict:
    """2.4 -> 2.5: two nodes and `aka` words, for the services legend items that matched no node (E66)."""
    out = json.loads(json.dumps(dic))
    for g in out["groups"]:
        for e in g["elements"]:
            ids = {n["id"] for n in e["nodes"]}
            for n in NEW_25.get(e["nrm"], []):
                if n["id"] not in ids:
                    e["nodes"].append(dict(n))
                    if n["type"] and n["type"] not in (e.get("types") or []):
                        e.setdefault("types", []).append(dict(n["type"]))
            for n in e["nodes"]:
                if n["id"] in AKA_25:
                    n["aka"] = AKA_25[n["id"]]
    out["version"] = "2.5"
    out["about"] += (" v2.5: nodes for a manual call point and a control gateway; `aka`, other words a drawing uses "
                     "for a node's item, read by the legend match (E66).")
    return out
