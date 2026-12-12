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
