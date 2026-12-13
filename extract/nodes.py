"""The data dictionary and the job key set (W1.34, ADR 0055).

```
dictionary.v1.json (NRM group > element > node > storey > layer, fixed enums)
        │  scan, right after the house
        ▼
RUN-OUT/keyset.json (frozen): every node of the dictionary, each with an outcome
        measured     instances: a map measure, house ids, or elements, with values and sources
        question     the house has the thing but no number for it
        not_on_job   nothing in the house for it, and why
        │
        ├─► draft: code writes one line per measured instance (the writer gives words and questions only)
        └─► firm lines tagged onto the same nodes (or '<group>.other')
query(rows, node) gives the quantity and its sources at any stage.
```
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from extract import keys as KY
from extract import measures as M

DICTIONARY = KY.MAP.with_name("dictionary.v1.json")   # v1 holds the house `source` patterns of this v12 route; enums from v2 (KY)
TOTAL = re.compile(r"(^|_)(total|gross|all)(_|$)")


def load(path: Path | None = None) -> dict:
    return json.loads((path or DICTIONARY).read_text(encoding="utf-8"))


def nodes(dic: dict | None = None) -> list[dict]:
    """The dictionary's nodes, flat, each with its group and element."""
    out = []
    for g in (dic or load())["groups"]:
        for e in g["elements"]:
            for n in e["nodes"]:
                out.append(n | {"group": g["nrm"], "element": e["nrm"], "element_name": e["name"]})
    return out


def other_node(code: str) -> str | None:
    """'2.3.2 Roof coverings' -> '2.3.other'; None when the text names no NRM 1 group."""
    m = re.match(r"\s*(\d+)(?:\.(\d+))?", str(code or ""))
    if not m:
        return None
    return f"{m.group(1)}.{m.group(2)}.other" if m.group(2) else f"{m.group(1)}.other"


def _template_rx(t: str) -> re.Pattern:
    rx = re.escape(t)
    for ph in ("t", "f", "e"):
        rx = rx.replace(re.escape("{" + ph + "}"), "(?P<" + ph + ">[a-z0-9]+)")
    return re.compile(rx)


def _storey(s) -> str:
    from extract.keyed import storey_word
    return storey_word(s)


def keyset(house: dict, ms: dict[str, dict] | None = None, dic: dict | None = None, job: str | None = None) -> dict:
    """The job key set: every dictionary node with an outcome. A house id or element is given to one node only (the
    first that matches, in dictionary order); a node's total is dropped when its parts are there."""
    dic = dic or load()
    ms = ms if ms is not None else (M.measures(house) if M.check(house)["vocab_ids"] else {})
    vals = {q["id"]: q for q in house.get("quantities") or [] if isinstance(q, dict) and q.get("id")
            and isinstance(q.get("value"), (int, float))}
    vocab = set(M.check(house)["vocab_ids"])
    missing = M.check(house)["missing"]
    els = [e for e in house.get("elements") or [] if isinstance(e, dict) and e.get("id")]
    used_q: set[str] = set()
    used_e: set[str] = set()
    out = []
    for n in nodes(dic):
        src = n["source"]
        row = {k: n.get(k) for k in ("id", "group", "element", "unit", "faces", "what")} | {
            "layer": n.get("layer") or "whole", "instances": []}
        if "measure" in src:
            rx = _template_rx(src["measure"])
            for k, m in ms.items():
                if m.get("storey") is None and rx.fullmatch(k) and m["value"]:
                    row["instances"].append({"key": k, "kind": "measure", "value": m["value"], "unit": m["unit"],
                                             "storeys": m["storeys"],
                                             "cells": {f"{k}.{s}": ms[f"{k}.{s}"]["value"] for s in m["storeys"]},
                                             "sources": m.get("expr")})
            if not row["instances"]:
                fam = src["measure"].split("{")[0]
                gone = [x for x in missing if x.startswith(fam)]
                row["outcome"], row["reason"] = (("question", f"house left out {gone[:4]}") if gone else
                                                 ("not_on_job", "the house measured none of it (0 or no such type)"))
        elif "house" in src:
            rx, no = re.compile(src["house"], re.I), re.compile(src["not"], re.I) if src.get("not") else None
            hit = [i for i, q in vals.items() if i not in used_q and i not in vocab and rx.search(i)
                   and not (no and no.search(i)) and q.get("unit") == n["unit"]]
            parts = [i for i in hit if not TOTAL.search(i)]
            if parts and len(parts) < len(hit):
                hit = parts                                    # the parts are the lines; the total is dropped
            for i in hit:
                used_q.add(i)
                q = vals[i]
                row["instances"].append({"key": f"q:{i}", "kind": "house", "value": round(float(q["value"]), M.ROUND),
                                         "unit": n["unit"], "storeys": [_storey(q.get("storey"))],
                                         "cells": {f"q:{i}": round(float(q["value"]), M.ROUND)},
                                         "sources": q.get("expr"), "what": q.get("what")})
            if not row["instances"]:
                row["outcome"], row["reason"] = "not_on_job", "no house quantity of this kind and unit"
        elif "elements" in src:
            rx, no = re.compile(src["elements"], re.I), re.compile(src["not"], re.I) if src.get("not") else None
            for e in els:
                kind = f"{e.get('kind') or ''} {e.get('type') or ''}"
                if e["id"] in used_e or not rx.search(str(e.get("kind") or "")) or (no and no.search(kind)):
                    continue
                used_e.add(e["id"])
                c = e.get("count")
                inst = {"key": f"e:{e['id']}", "kind": "element", "unit": "nr", "storeys": [_storey(e.get("storey"))],
                        "tag": e.get("tag"), "type": e.get("type"), "size": e.get("size"), "sources": e.get("refs")}
                if isinstance(c, (int, float)) and c > 0:
                    inst |= {"value": float(c), "cells": {f"e:{e['id']}": float(c)}}
                else:
                    inst |= {"value": None, "question": f"element {e['id']} has no count"}
                row["instances"].append(inst)
            if not row["instances"]:
                row["outcome"], row["reason"] = "not_on_job", "no house element of this kind"
        if row["instances"]:
            counted = [x for x in row["instances"] if x.get("value") is not None]
            row["outcome"] = "measured" if counted else "question"
            row["reason"] = f"{len(counted)} of {len(row['instances'])} with a quantity"
        out.append(row)
    h = hashlib.sha256(json.dumps(house, sort_keys=True).encode()).hexdigest()[:12]
    d = hashlib.sha256(json.dumps(dic, sort_keys=True).encode()).hexdigest()[:12]
    return {"schema": "keyset.v1", "job": job, "house_sha": h, "dictionary_sha": d, "nodes": out}


def check_keyset(ks: dict) -> list[str]:
    """A node with no outcome, an unknown outcome or enum value, or a measured node with no quantity: a problem."""
    probs = []
    for n in ks["nodes"]:
        if n.get("outcome") not in KY.OUTCOMES:
            probs.append(f"{n['id']}: outcome {n.get('outcome')!r}")
        if n.get("outcome") == "not_on_job" and not n.get("reason"):
            probs.append(f"{n['id']}: not on job with no reason")
        if n.get("faces") not in KY.FACES or n.get("layer") not in KY.LAYERS or n.get("unit") not in KY.UNITS:
            probs.append(f"{n['id']}: enum {n.get('faces')}/{n.get('layer')}/{n.get('unit')}")
        for x in n.get("instances") or []:
            if x["kind"] not in KY.KINDS or any(s not in KY.STOREYS for s in x.get("storeys") or []):
                probs.append(f"{n['id']} {x['key']}: kind or storey")
    return probs


def freeze(out: Path, ks: dict) -> dict:
    """Write OUT/keyset.json once; a later scan of the same house and dictionary reads the frozen one; a different
    house or dictionary is refused (the key set is frozen for the job's run)."""
    p = out / "keyset.json"
    if p.exists():
        old = json.loads(p.read_text(encoding="utf-8"))
        if (old["house_sha"], old["dictionary_sha"]) != (ks["house_sha"], ks["dictionary_sha"]):
            raise SystemExit(f"{p} is frozen for another house or dictionary; remove it to scan again")
        return old
    p.write_text(json.dumps(ks, indent=1) + "\n", encoding="utf-8")
    return ks


def instances(ks: dict) -> dict[str, dict]:
    """{instance key: instance + node id} for every measured instance."""
    return {x["key"]: x | {"node": n["id"], "group": n["group"], "element": n["element"], "faces": n["faces"],
                           "layer": n["layer"]}
            for n in ks["nodes"] for x in n.get("instances") or [] if x.get("value") is not None}


def query(rows: list[dict] | dict, node: str) -> dict:
    """The quantity of a node and its sources, at any stage: a key set (its instances), draft lines or firm lines
    (each carrying 'node' or 'nodes'). A writer's extra over a line (paint over plaster) is not added; a code line of
    an extra_over node (sloped ceilings) is that node's quantity."""
    if isinstance(rows, dict) and rows.get("schema") == "keyset.v1":
        n = next((n for n in rows["nodes"] if n["id"] == node), None)
        xs = [x for x in (n or {}).get("instances") or [] if x.get("value") is not None]
        return {"node": node, "outcome": (n or {}).get("outcome"), "quantity": round(sum(x["value"] for x in xs), 3),
                "sources": [x["key"] for x in xs]}
    hit = [r for r in rows if node in ([r.get("node")] + list(r.get("nodes") or []))
           and r.get("quantity") is not None and not (r.get("extra") and not r.get("code_line"))]
    return {"node": node, "quantity": round(sum(float(r["quantity"]) for r in hit), 3),
            "sources": [r.get("line_id") or r.get("ref") for r in hit]}


def _words(n: dict) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", f"{n['id']} {n.get('what') or ''}".lower()) if len(w) > 2}


def tag_firm(line: dict, ns: list[dict] | None = None) -> str:
    """A firm line onto a node: among the nodes of its NRM element (cached code) and unit, the one whose words its
    text shares most; '<group>.other' when none fits. Never forced: no shared word and more than one candidate is
    other."""
    ns = ns or nodes()
    code, unit = str(line.get("code") or ""), line.get("unit")
    cand = [n for n in ns if code.startswith(n["element"]) and n["unit"] == unit]
    if not cand:
        return other_node(code) or "other"
    text = set(re.findall(r"[a-z]+", str(line.get("description") or "").lower()))
    scored = sorted(((len(_words(n) & text), n["id"]) for n in cand), reverse=True)
    if scored[0][0] > 0 and (len(scored) == 1 or scored[0][0] > scored[1][0]):
        return scored[0][1]
    return cand[0]["id"] if len(cand) == 1 else (other_node(code) or "other")
