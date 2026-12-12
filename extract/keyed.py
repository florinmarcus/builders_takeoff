"""Draft v11 (W1.34): code writes every measured line; the model writes only words (ADR 0054).

```
house ─► measures (map v5) ─► code lines: one per measure, whole building; quantity, cells, key, line_id
                                   │
writer (draft.v11.md) ◄────────────┘ gets the code lines, gives back:
   words  {line_id: description}         the only thing it adds to a code line
   extra  {line_id, layer, description}  a second item over the same area (skim, paint): quantity copied by code
   lines  other work: qty = house ids joined by + or - (q:a + q:b), or null; never a number
                                   │
code ─► key on every line with a quantity ─► check: no quantity without a key, no measure unused ─► coverage.json
```

A line whose qty holds a number the writer wrote, or a house id a measure already holds, loses its quantity and says
why. Keys use the fixed values of extract/keys.py.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from extract import keys as KY
from extract import measures as M

CARDS = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "nrm1-rules.v1.json"
QTY_RX = re.compile(r"^\s*[+-]?\s*q:[A-Za-z0-9_]+(\s*[+-]\s*q:[A-Za-z0-9_]+)*\s*$")
COUNT_RX = re.compile(r"^\s*e:[A-Za-z0-9_.-]+(\s*\+\s*e:[A-Za-z0-9_.-]+)*\s*$")
STOREY_WORDS = {"lg": "lg", "lgf": "lg", "basement": "lg", "b": "lg", "gf": "gf", "g": "gf", "ground": "gf",
                "ff": "ff", "1f": "ff", "first": "ff", "sf": "sf", "2f": "sf", "second": "sf", "loft": "sf",
                "attic": "sf", "tf": "tf", "3f": "tf", "third": "tf", "4f": "4f"}


def cards() -> list[dict]:
    return json.loads(CARDS.read_text(encoding="utf-8"))["cards"]


def element(code: str) -> str:
    c = next((c for c in cards() if c["code"] == code), None)
    return c["element"] if c else ""


def code_lines(ms: dict[str, dict]) -> list[dict]:
    """One line per measure, whole building (cells: each storey it was measured on). Words are the measure's name
    until the writer gives its own."""
    out = []
    for key, m in ms.items():
        if m.get("storey") is not None:
            continue
        cells = {f"{key}.{s}": ms[f"{key}.{s}"]["value"] for s in m["storeys"]}
        ln = {"section": f"{m['code']} {element(m['code'])}".strip(), "description": m["name"][:1].upper() + m["name"][1:],
              "unit": m["unit"], "measures": [key], "qty": f"m:{key}", "quantity": m["value"], "cells": cells,
              "layer": m.get("layer") or "whole", "basis": "measured by code from the house (map v5)", "code_line": True,
              "key": {"kind": "measure", "faces": m.get("faces"), "layer": m.get("layer") or "whole",
                      "storeys": [s for s in m["storeys"]]}}
        M._put_working(ln, [key], ms)
        ln["line_id"] = M.line_id(ln, list(cells), ln["layer"])
        out.append(ln)
    return out


def brief(lines: list[dict]) -> list[dict]:
    """What the writer sees of the code lines."""
    return [{k: ln.get(k) for k in ("line_id", "section", "description", "unit", "quantity")} |
            {"storeys": ln["key"]["storeys"]} for ln in lines]


def storey_word(s) -> str:
    w = re.sub(r"[^a-z0-9]", "", str(s or "").lower())
    return STOREY_WORDS.get(w, "all")


def fed_ids(ms: dict[str, dict]) -> set[str]:
    """House ids some measure is made of: a writer's line may not count them again."""
    return {q for m in ms.values() if m.get("storey") is not None for q in re.findall(r"q:([A-Za-z0-9_]+)", m.get("expr") or "")}


def house_line(ln: dict, house: dict, fed: set[str]) -> dict:
    """A writer's (or review's) line for work no measure covers: its quantity only from house ids joined by + or -,
    keyed as house cells; anything else has no quantity and says why."""
    ln = dict(ln)
    for k in ("measures", "cells", "key", "quantity", "extra", "inside", "code_line"):
        ln.pop(k, None)
    qty = ln.get("qty")
    ln["quantity"] = None
    if qty in (None, "", "null"):
        return ln
    if not isinstance(qty, (int, float)) and COUNT_RX.match(str(qty)):
        return element_line(ln, house, str(qty))
    if isinstance(qty, (int, float)) or not QTY_RX.match(str(qty)):
        ln["problem"] = f"refused: qty '{qty}' is not house ids joined by + or - (the writer writes no numbers)"
        return ln
    vals = M.values(house)
    qs = {q.get("id"): q for q in house.get("quantities") or [] if isinstance(q, dict)}
    terms = re.findall(r"([+-]?)\s*q:([A-Za-z0-9_]+)", str(qty))
    missing = [i for _, i in terms if i not in vals]
    twice = [i for _, i in terms if i in fed]
    if missing or twice:
        ln["problem"] = (f"refused: no house value for {missing}" if missing else
                         f"refused: {twice} already inside a measure (counted twice)")
        return ln
    cells: dict[str, float] = {}
    for sign, i in terms:
        cells[f"q:{i}"] = cells.get(f"q:{i}", 0.0) + (-1 if sign == "-" else 1) * vals[i]
    ln["quantity"] = round(sum(cells.values()), M.ROUND)
    ln["cells"] = {c: round(v, M.ROUND) for c, v in cells.items()}
    sts = sorted({storey_word(qs[i].get("storey")) for _, i in terms}) or ["all"]
    lay = ln.get("layer") if ln.get("layer") in KY.LAYERS else "whole"
    ln["layer"] = lay
    ln["key"] = {"kind": "house", "faces": "none", "layer": lay, "storeys": sts}
    ln["line_id"] = "q:" + "+".join(sorted(cells)) + "/" + lay
    return ln


def element_line(ln: dict, house: dict, qty: str) -> dict:
    """A count of house elements (e:e12 + e:e13): code adds each element's own count; unit nr. An element without a
    count, or an unknown id, gives no quantity and says why."""
    els = {str(e.get("id")): e for e in house.get("elements") or [] if isinstance(e, dict)}
    ids = re.findall(r"e:([A-Za-z0-9_.-]+)", qty)
    bad = [i for i in ids if i not in els or not isinstance(els[i].get("count"), (int, float))]
    if bad or len(set(ids)) != len(ids):
        ln["problem"] = f"refused: elements {bad or ids} unknown, without a count, or named twice"
        return ln
    ln["unit"] = "nr"
    ln["cells"] = {f"e:{i}": float(els[i]["count"]) for i in ids}
    ln["quantity"] = round(sum(ln["cells"].values()), M.ROUND)
    sts = sorted({storey_word(els[i].get("storey")) for i in ids}) or ["all"]
    ln["layer"] = "whole"
    ln["key"] = {"kind": "element", "faces": "none", "layer": "whole", "storeys": sts}
    ln["line_id"] = "e:" + "+".join(sorted(ids))
    return ln


def merge(code: list[dict], words: list, extra: list, others: list, house: dict, ms: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """The draft's lines: code lines with the writer's words, extra items over them, then the other work."""
    probs: list[str] = []
    by_id = {ln["line_id"]: ln for ln in code}
    for w in words or []:
        if not isinstance(w, dict) or w.get("line_id") not in by_id:
            probs.append(f"words for unknown line {w.get('line_id') if isinstance(w, dict) else w!r}")
            continue
        ln = by_id[w["line_id"]]
        if w.get("description"):
            ln["description"], ln["worded"] = str(w["description"]), True
        if w.get("refs"):
            ln["refs"] = w["refs"]
    out = list(code)
    for e in extra or []:
        base = by_id.get(e.get("line_id")) if isinstance(e, dict) else None
        if base is None or e.get("layer") not in KY.LAYERS or not e.get("description"):
            probs.append(f"extra refused: {json.dumps(e)[:80]}")
            continue
        ln = {k: v for k, v in base.items() if k not in ("description", "worded", "refs", "code_line", "line_id")}
        ln.update({"description": str(e["description"]), "refs": e.get("refs") or [], "extra": True,
                   "layer": e["layer"], "key": base["key"] | {"layer": e["layer"]}, "cells": dict(base["cells"]),
                   "basis": f"same area as {base['line_id']} (code), another item over it"})
        ln["line_id"] = M.line_id(ln, list(ln["cells"]), ln["layer"])
        out.append(ln)
    fed = fed_ids(ms)
    for o in others or []:
        if isinstance(o, dict) and o.get("description"):
            ln = house_line(o, house, fed)
            if ln.get("problem"):
                probs.append(f"{str(ln['description'])[:40]}: {ln['problem']}")
            out.append(ln)
    seen: dict[str, int] = {}
    for ln in out:
        lid = ln.get("line_id") or M.line_id(ln, [], None)
        n = seen[lid] = seen.get(lid, 0) + 1
        ln["line_id"] = lid if n == 1 else f"{lid}#{n}"
    return out, probs


def check(lines: list[dict], ms: dict[str, dict]) -> dict:
    """In code, inside every draft: a line with a quantity and no sound key fails; a measure no line uses fails."""
    with_q = [ln for ln in lines if ln.get("quantity") is not None]
    bad = [{"line_id": ln.get("line_id"), "description": str(ln.get("description"))[:60], "problems": KY.problems(ln)}
           for ln in with_q if KY.problems(ln)]
    used = {c for ln in lines if ln.get("quantity") is not None and not ln.get("extra")
            and (ln.get("key") or {}).get("kind") == "measure" for c in ln.get("cells") or {}}
    cells = sorted(k for k, m in ms.items() if m.get("storey") is not None)
    unused = [c for c in cells if c not in used]
    keyed = len(with_q) - len(bad)
    return {"lines": len(lines), "with_quantity": len(with_q), "keyed": keyed,
            "keyed_share": round(keyed / len(with_q), 4) if with_q else None,
            "measure_lines": sum(1 for ln in with_q if (ln.get("key") or {}).get("kind") == "measure"),
            "house_lines": sum(1 for ln in with_q if (ln.get("key") or {}).get("kind") == "house"),
            "no_quantity": len(lines) - len(with_q),
            "unkeyed": bad, "unused_measures": unused, "ok": not bad and not unused}


GAP_WORDS = (("ceiling", r"ceil|soffit"), ("wall_lining", r"lining|plaster|wall_finish"), ("floor", r"floor"),
             ("skirting", r"skirt"), ("int_wall", r"partition|int_wall|stud"), ("ext_wall", r"ext_wall|external_wall"))
GAP_HINT = re.compile(r"slop|rake|raking|pitch|vault|attic|loft|dormer|knee|eaves", re.I)


def coverage(house: dict, ms: dict[str, dict], lines: list[dict], mapping: dict | None = None) -> dict:
    """Per NRM 1 card: measured by a map measure, or why not. And the house quantities on mapped faces that the
    vocabulary has no name for (sloped ceilings, attic walls): the next vocabulary's gaps."""
    mp = mapping or M._load(M.MAP)
    mapped = {m["code"] for m in mp["measures"]}
    rows = []
    for c in cards():
        code = c["code"]
        mine = [ln for ln in lines if str(ln.get("section") or "").split(" ")[0].startswith(code)]
        meas = [k for k, m in ms.items() if m.get("storey") is None and m["code"] == code]
        house_l = [ln for ln in mine if (ln.get("key") or {}).get("kind") == "house"]
        items = [ln for ln in mine if ln.get("quantity") is None]
        if code in mapped and meas:
            status, why = "measured", f"{len(meas)} measures"
        elif code in mapped:
            status, why = "map measure, house gave nothing", "vocabulary ids empty or missing for this job"
        elif house_l:
            status, why = "house ids only", "no map measure for this card; the writer used house ids (faces none)"
        elif items:
            status, why = "no quantity", "lines without a quantity only (item, question or provisional sum)"
        else:
            status, why = "no line", "nothing written for this card"
        rows.append({"code": code, "element": c["element"], "unit": c.get("unit"), "status": status, "why": why,
                     "measures": meas, "house_lines": len(house_l), "no_quantity_lines": len(items)})
    vocab = M.check(house)["vocab_ids"]
    gaps = []
    for q in house.get("quantities") or []:
        qid = str(q.get("id") or "")
        if qid in vocab or not isinstance(q.get("value"), (int, float)) or q.get("unit") not in ("m2", "m"):
            continue
        faces = next((f for f, rx in GAP_WORDS if re.search(rx, qid, re.I)), None)
        if faces and GAP_HINT.search(qid) and not re.search(r"height|depth|fascia", qid):
            gaps.append({"id": qid, "unit": q.get("unit"), "value": round(q["value"], 3), "faces": faces,
                         "what": str(q.get("what") or "")[:80]})
    return {"schema": "coverage.v1", "cards": rows, "vocab_gaps": gaps,
            "summary": {s: sum(1 for r in rows if r["status"] == s) for s in
                        ("measured", "map measure, house gave nothing", "house ids only", "no quantity", "no line")}}


# Draft v12: every line on a node of the job key set (ADR 0055) ---------------------------------------------------
def ks_lines(ks: dict, ms: dict[str, dict]) -> list[dict]:
    """One code line per measured instance of the job key set. Map measures as in v11; house ids and element counts
    keyed as house and element cells; a node whose layer is extra_over (sloped ceilings) is a part of an area already
    measured: its line is extra (it does not add)."""
    from extract import nodes as N
    by_measure = {ln["measures"][0]: ln for ln in code_lines(ms)}
    out = []
    for key, x in N.instances(ks).items():
        if x["kind"] == "measure":
            ln = dict(by_measure[key])
        else:
            what = x.get("what") or " ".join(str(v) for v in (x.get("tag"), x.get("type"), x.get("size")) if v)
            name = next(n["what"] for n in ks["nodes"] if n["id"] == x["node"])
            ln = {"section": f"{x['element']} {element(x['element'])}".strip(),
                  "description": f"{name[:1].upper()}{name[1:]}: {what}".strip(": "),
                  "unit": x["unit"], "qty": key, "quantity": x["value"], "cells": dict(x["cells"]),
                  "basis": f"from the house ({key}), by code", "code_line": True, "layer": x["layer"],
                  "key": {"kind": x["kind"], "faces": x["faces"], "layer": x["layer"], "storeys": x["storeys"]}}
            if x["layer"] == "extra_over":
                ln["extra"] = True
            ln["line_id"] = ("e:" if x["kind"] == "element" else "q:") + key.split(":", 1)[1] + "/" + x["layer"]
        ln["node"], ln["instance"] = x["node"], key
        out.append(ln)
    return out


def join_lines(code: list[dict], joins: list) -> tuple[list[dict], list[str]]:
    """The writer may join code lines of one NRM element, kind and unit into one line (the same oak floor in living
    rooms and halls); code adds them. Anything else is refused."""
    by = {ln["line_id"]: ln for ln in code}
    gone, made, probs = set(), [], []
    for j in joins or []:
        ids = j.get("line_ids") if isinstance(j, dict) else None
        group = [by.get(i) for i in ids or []]
        if not ids or len(ids) < 2 or None in group or any(i in gone for i in ids) or not j.get("description"):
            probs.append(f"join refused: {json.dumps(j)[:80]}")
            continue
        if len({(g["section"].split(" ")[0], g["unit"], g["key"]["kind"], bool(g.get("extra"))) for g in group}) != 1:
            probs.append(f"join refused (element, unit or kind differ): {ids}")
            continue
        cells = {c: v for g in group for c, v in g["cells"].items()}
        ln = dict(group[0]) | {"description": str(j["description"]), "refs": j.get("refs") or [], "worded": True,
                               "quantity": round(sum(g["quantity"] for g in group), M.ROUND), "cells": cells,
                               "nodes": sorted({g["node"] for g in group}), "instances": [g["instance"] for g in group],
                               "measures": [m for g in group for m in g.get("measures") or []],
                               "key": group[0]["key"] | {"storeys": sorted({s for g in group for s in g["key"]["storeys"]})}}
        ln["line_id"] = "j:" + "+".join(sorted(ids))
        if any(g.get("gross") is not None for g in group):
            ln["gross"] = round(sum(g.get("gross", g["quantity"]) for g in group), M.ROUND)
            ln["working"] = "; ".join(g["working"] for g in group if g.get("working"))
        gone |= set(ids)
        made.append(ln)
    return [ln for ln in code if ln["line_id"] not in gone] + made, probs


def merge_ks(code: list[dict], got: dict, house: dict, ms: dict[str, dict], ks: dict) -> tuple[list[dict], list[str]]:
    """v12: words and joins on code lines, extra items over them, other work on '<group>.other' nodes (no quantity
    unless house ids or element counts that no code line holds), and the writer's questions."""
    from extract import nodes as N
    taken = set(N.instances(ks))
    others = []
    probs: list[str] = []
    for o in got.get("lines") or []:
        if not isinstance(o, dict) or not o.get("description"):
            continue
        refs = set(re.findall(r"([qe]:[A-Za-z0-9_.-]+)", str(o.get("qty") or "")))
        if refs & taken:
            o = dict(o) | {"qty": None, "problem": f"refused: {sorted(refs & taken)} already a code line"}
            probs.append(f"{str(o['description'])[:40]}: {o['problem']}")
        others.append(o)
    joined, jp = join_lines(code, got.get("join"))
    lines, mp = merge(joined, got.get("words"), got.get("extra"), [], house, ms)
    fed = fed_ids(ms) | {t.split(":", 1)[1] for t in taken if t.startswith("q:")}
    for o in others:
        ln = o if o.get("problem") else house_line(o, house, fed)
        ln["node"] = N.other_node(ln.get("section"))
        if ln.get("problem"):
            ln["quantity"] = None
            probs.append(f"{str(ln['description'])[:40]}: {ln['problem']}")
        lines.append(ln)
    for ln in lines:                       # extra items keep the node of the line they sit on
        if ln.get("extra") and not ln.get("node"):
            base = next((c for c in code if c["cells"] == ln.get("cells")), None)
            ln["node"] = base["node"] if base else None
    return lines, probs + jp + mp


def check_ks(lines: list[dict], ks: dict) -> dict:
    """v12 checks: every key set node has an outcome; every line sits on a node (a dictionary node or its group's
    other); every measured instance is in exactly one line that adds (an extra_over node's line counts as its one);
    every line with a quantity has a sound key."""
    from extract import nodes as N
    known = {n["id"] for n in ks["nodes"]}
    on = [ln for ln in lines if (ln.get("node") in known or str(ln.get("node") or "").endswith(".other")
                                 or set(ln.get("nodes") or []) <= known and ln.get("nodes"))]
    off = [str(ln.get("description"))[:60] for ln in lines if ln not in on]
    use: dict[str, int] = {}
    for ln in lines:
        if ln.get("quantity") is None or (ln.get("extra") and not ln.get("code_line")):
            continue
        for i in ln.get("instances") or ([ln["instance"]] if ln.get("instance") else []):
            use[i] = use.get(i, 0) + 1
    inst = N.instances(ks)
    unused = sorted(i for i in inst if not use.get(i))
    twice = sorted(i for i, n in use.items() if n > 1)
    with_q = [ln for ln in lines if ln.get("quantity") is not None]
    bad = [{"line_id": ln.get("line_id"), "description": str(ln.get("description"))[:60], "problems": KY.problems(ln)}
           for ln in with_q if KY.problems(ln)]
    kp = N.check_keyset(ks)
    nodes_out = sum(1 for n in ks["nodes"] if n.get("outcome") in KY.OUTCOMES)
    return {"nodes": len(ks["nodes"]), "nodes_with_outcome": nodes_out,
            "outcomes": {o: sum(1 for n in ks["nodes"] if n.get("outcome") == o) for o in KY.OUTCOMES},
            "lines": len(lines), "lines_on_node": len(on), "lines_on_node_share": round(len(on) / len(lines), 4) if lines else None,
            "lines_on_dictionary_node": sum(1 for ln in on if not str(ln.get("node") or "").endswith(".other")),
            "with_quantity": len(with_q), "keyed": len(with_q) - len(bad),
            "keyed_share": round((len(with_q) - len(bad)) / len(with_q), 4) if with_q else None,
            "off_node": off, "unkeyed": bad, "instances_unused": unused, "instances_twice": twice,
            "keyset_problems": kp, "ok": not (off or bad or unused or twice or kp)}
