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


# Draft v13: one line per key set entry at its node's line_at (ADR 0057, dictionary/stages/4-draft.md) -----------
LEVELS = ("job", "building", "storey", "room")          # coarse to fine


def _level_key(q: dict, at: str) -> tuple:
    """The part of a house quantity's key a line at `at` is split by."""
    k = (q.get("building"), q.get("storey"), q.get("room"))
    return k[:LEVELS.index(at)] if at in LEVELS else k[:1]


def _place_words(key: tuple, at: str, many_buildings: bool) -> str:
    """', GF (gf.F2.bedroom)': the storey and room code adds to a line split at storey or room; the building only
    when the job has more than one. A whole-building or job line gets none."""
    b, s, r = (list(key) + [None, None, None])[:3]
    bits = [str(b)] if many_buildings and b and b != "site" and at != "job" else []
    if at in ("storey", "room") and s and s != "all":
        bits.append(str(s).upper())
    out = ", " + " ".join(bits) if bits else ""
    return out + (f" ({r})" if at == "room" and r else "")


def is_item_entry(e: dict) -> bool:
    """An `other` entry or one flagged provisional or option: an item line, never measured by the house."""
    return str(e.get("node") or "").endswith(".other") or bool(set(e.get("flags") or []) & {"provisional", "option"})


def section_of(e: dict, nodes: dict[str, dict]) -> str:
    n = nodes.get(e.get("node")) or {}
    code = e.get("element") or n.get("element") or e.get("group") or n.get("group") or ""
    return f"{code} {element(code)}".strip() if code else ""


ASSUMED_WORDS = re.compile(r"\b(assum\w*|typical\w*|taken as|presum\w*|guess\w*)\b", re.I)


INLINE_ASSUMPTION = re.compile(r"(?<![\w-])((?:[a-z]+_)?a\d{1,3})(?![\w-])")   # "(a1)", "a1 / tan", "env_a8"
TEXT_FIELDS = ("basis", "what", "note", "notes", "why", "text")


def house_assumed(house: dict | None) -> dict[str, list[dict]]:
    """Rule 4: per house quantity id, the assumptions it rests on. Anywhere in the chain (the quantity and the frame
    figures it cites, any depth): a cited assumption id; an assumption marker written in the text, cited or not
    ("(a1)", "a1 / tan 39", "env_a8"); or text saying assumed, typical or taken as. Read from the documents: not
    in the map. A marker that names no known assumption still counts (the text says it was assumed)."""
    h = house or {}
    amap = {a["id"]: a for a in h.get("assumptions") or [] if isinstance(a, dict) and a.get("id")}
    frame = {f["id"]: f for f in h.get("frame") or [] if isinstance(f, dict) and f.get("id")}

    def one(aid, where):
        a = amap.get(aid)
        if a is None:
            near = [k for k in amap if k.endswith("_" + aid)]
            pick = [k for k in near if k.startswith(where + "_")] or near
            a = amap.get(pick[0]) if len(pick) == 1 else None
        if a is not None:
            return {"id": a["id"], "what": a.get("what"), "value": a.get("value"), "why": a.get("why")}
        return {"id": aid, "what": f"assumption {aid} (not in the list)", "value": None, "why": None}

    def text_of(row):
        return " ".join(str(row.get(k)) for k in TEXT_FIELDS if isinstance(row.get(k), str))

    def from_text(row, rid, where):
        t = text_of(row)
        got = [one(m, where) for m in dict.fromkeys(INLINE_ASSUMPTION.findall(t))]
        if not got and ASSUMED_WORDS.search(t):
            got.append({"id": rid, "what": "basis", "value": None, "why": row.get("basis") or t})
        return got

    def walk(refs, seen):
        got = []
        for r in refs or []:
            if not isinstance(r, str):
                continue
            if r in amap:
                got.append(one(r, ""))
            elif r in frame and r not in seen:
                seen.add(r)
                f = frame[r]
                got += from_text(f, r, "frame")
                got += walk((f.get("refs") or []) + (f.get("pitch_refs") or []), seen)
        return got
    out = {}
    for q in h.get("quantities") or []:
        got = walk(q.get("refs"), set()) + from_text(q, q["id"], "")
        if got:
            out[q["id"]] = list({g["id"]: g for g in got}.values())
    return out


LOST_GROUP_MIN = 3    # a group of 1 or 2 entries with no answer is left to its lines; 3 or more with none is a lost group


def _measured_groups(ks: dict, nodes: dict[str, dict]) -> dict[str, list[str]]:
    """NRM group -> the ids of its listed measured entries (items left out)."""
    by: dict[str, list[str]] = {}
    for e in ks.get("entries") or []:
        if e.get("outcome") != "listed" or is_item_entry(e):
            continue
        n = nodes.get(e.get("node")) or {}
        by.setdefault(n.get("group") or str(e.get("node")).split(".")[0], []).append(e["id"])
    return by


def _with_quantity(house: dict | None) -> set:
    return {q.get("entry") for q in (house or {}).get("quantities") or [] if isinstance(q.get("value"), (int, float))}


def _asked(house: dict | None) -> set:
    """Entries the house answered with a question (a result 'question', or a question on the entry): an answer."""
    h = house or {}
    return ({r.get("entry") for r in h.get("results") or [] if r.get("outcome") == "question"}
            | {q.get("entry") for q in h.get("questions") or [] if q.get("entry")})


def groups_missing(ks: dict, house: dict | None, nodes: dict[str, dict]) -> list[dict]:
    """NRM groups the key set lists measured work in (listed entries, not items) where the house gave no answer at
    all, neither a quantity nor a question: a whole group lost (a broken frame or call). The draft refuses such a
    house. A group the house answered all with questions is not lost: its lines carry the questions (rule 4), and
    `groups_asked` names it. Groups of fewer than LOST_GROUP_MIN measured entries are left to their lines.
    """
    answered = _with_quantity(house) | _asked(house)
    return [{"group": g, "entries": len(ids)} for g, ids in sorted(_measured_groups(ks, nodes).items())
            if len(ids) >= LOST_GROUP_MIN and not any(i in answered for i in ids)]


def groups_asked(ks: dict, house: dict | None, nodes: dict[str, dict]) -> list[dict]:
    """Groups of LOST_GROUP_MIN or more measured entries where the house gave no quantity, only questions: not a
    refusal, a record for the deep dive (rung 6: F-007 2.7 and 8.7, F-012 8.2, 'not dimensioned')."""
    got, lost = _with_quantity(house), {m["group"] for m in groups_missing(ks, house, nodes)}
    return [{"group": g, "entries": len(ids)} for g, ids in sorted(_measured_groups(ks, nodes).items())
            if len(ids) >= LOST_GROUP_MIN and g not in lost and not any(i in got for i in ids)]


def v13_lines(ks: dict, house: dict | None, nodes: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Code lines of draft v13 and the questions they carry. Per listed entry: its house quantities grouped at the
    node's line_at (each group one line; a total row on top when the entry splits into more than one); an entry the
    house did not measure is one line with no quantity and the house's question; an `other`, provisional or option
    entry is one item line (unit item, or week), no quantity. A type `to_confirm` entry keeps its measured quantity
    and carries its type question. Key set questions (usual items) and not_on_job entries make no line."""
    many = len([b for b in ks.get("buildings") or [] if b.get("id") != "site"]) > 1
    assumed = house_assumed(house)
    res = {r.get("entry"): r for r in (house or {}).get("results") or []}
    qs_by: dict[str, list[dict]] = {}
    for q in (house or {}).get("quantities") or []:
        if isinstance(q.get("value"), (int, float)):
            qs_by.setdefault(q.get("entry"), []).append(q)
    kq = {}
    for q in ks.get("questions") or []:
        kq.setdefault(q.get("entry"), []).append(q)
    out, questions = [], []
    for e in ks.get("entries") or []:
        n = nodes.get(e.get("node")) or {}
        if e.get("outcome") != "listed":
            questions += [{"entry": e["id"], "node": e.get("node"), "kind": q.get("kind"), "q": q.get("text"),
                           "page": q.get("page"), "by": "keyset"} for q in kq.get(e["id"], [])]
            continue
        typeq = [q.get("text") for q in kq.get(e["id"], []) if q.get("text")]
        ty = e.get("type") or {}
        base = {"section": section_of(e, nodes), "node": e["node"], "entry": e["id"], "code_line": True,
                "what": n.get("what") or e.get("what"), "type_status": ty.get("status"),
                "type_codes": ty.get("codes") or [], "type_label": ty.get("label"), "flags": list(e.get("flags") or []),
                "questions": typeq}
        if e.get("also"):                # dictionary 2.5 (E62): the entry's second unit, passed through to its lines;
            base["also"] = [{k: a.get(k) for k in ("unit", "as", "source", "count")}       # a quantity only when
                            | {"quantity": a["count"] if isinstance(a.get("count"), int) else None}   # the key set
                            for a in e["also"] if isinstance(a, dict) and a.get("unit")]       # counted it (rule 4)
        if is_item_entry(e):
            unit = "week" if e.get("unit") == "week" else "item"
            out.append(base | {"line_id": f"k:{e['id']}", "unit": unit, "quantity": None, "item": True,
                               "layer": "whole", "level": "job", "key": {}, "cells": {},
                               "basis": "an item from the key set; no quantity from the house"})
            continue
        at = n.get("line_at") or "building"
        mine = qs_by.get(e["id"], [])
        r = res.get(e["id"]) or {}
        if r.get("outcome") != "measured" or not mine:
            why = r.get("question") or ("no result from the house" if not r else "the house gave no quantity")
            out.append(base | {"line_id": f"k:{e['id']}", "unit": e.get("unit") or n.get("unit"), "quantity": None,
                               "layer": n.get("layer") or "whole", "level": at, "key": {}, "cells": {},
                               "basis": f"not measured: {why}", "questions": typeq + [why]})
            continue
        groups: dict[tuple, list[dict]] = {}
        for q in mine:
            groups.setdefault(_level_key(q, at) + (q.get("layer") or "whole",), []).append(q)
        parts = []
        for gk, gq in groups.items():
            key, layer = gk[:-1], gk[-1]
            cells = {f"h:{q['id']}": float(q["value"]) for q in gq}
            parts.append(base | {
                "line_id": "k:" + "/".join([e["id"]] + [str(x) for x in key] + [layer]),
                "unit": gq[0].get("unit") or e.get("unit") or n.get("unit"), "layer": layer, "level": at,
                "quantity": round(sum(cells.values()), M.ROUND), "cells": cells, "place": _place_words(key, at, many),
                "key": dict(zip(("building", "storey", "room"), key)) | {"layer": layer},
                "sources": [{"id": q["id"], "refs": q.get("refs"), "basis": q.get("basis")} for q in gq],
                "basis": "; ".join(dict.fromkeys(str(q.get("basis")) for q in gq if q.get("basis"))) or "from the house"})
            ass = list({a["id"]: a for q in gq for a in assumed.get(q["id"], [])}.values())
            if ass:                      # rule 4: a guess is marked as a guess; "confirmed" only when read
                parts[-1]["flags"] = parts[-1]["flags"] + ["assumed"]
                parts[-1]["assumptions"] = ass
                if parts[-1]["type_status"] == "confirmed":
                    parts[-1]["type_status"] = "assumed"
        if len(parts) > 1:
            out.append(base | {"line_id": f"t:{e['id']}", "total": True, "quantity": None, "unit": parts[0]["unit"],
                               "total_value": round(sum(p["quantity"] for p in parts), M.ROUND), "level": at,
                               "layer": parts[0]["layer"], "cells": {}, "key": {}, "questions": [],
                               "basis": "total of the lines under it (code)"}
                       | ({"flags": base["flags"] + ["assumed"]} if any(p.get("assumptions") for p in parts) else {}))
        out += parts
    return out, questions


def v13_join(lines: list[dict], joins: list) -> tuple[list[dict], list[str]]:
    """The writer may join code lines that a builder prices as one: same NRM element, unit and layer, each at its own
    line_at, never two parts of one entry (that would undo its split), never a total row or an item line. Code adds."""
    by = {ln["line_id"]: ln for ln in lines if not ln.get("total")}
    gone, made, probs = set(), [], []
    for j in joins or []:
        ids = j.get("line_ids") if isinstance(j, dict) else None
        group = [by.get(i) for i in ids or []]
        if not ids or len(ids) < 2 or None in group or any(i in gone for i in ids) or not j.get("description"):
            probs.append(f"join refused: {json.dumps(j)[:80]}")
            continue
        if any(g.get("quantity") is None or g.get("item") for g in group):
            probs.append(f"join refused (a line with no quantity or an item): {ids}")
            continue
        if len({g["entry"] for g in group}) != len(group):
            probs.append(f"join refused (two parts of one entry): {ids}")
            continue
        if len({(g["section"].split(" ")[0], g["unit"], g["layer"]) for g in group}) != 1:
            probs.append(f"join refused (element, unit or layer differ): {ids}")
            continue
        cells = {c: v for g in group for c, v in g["cells"].items()}
        ln = dict(group[0]) | {"description": str(j["description"]), "refs": j.get("refs") or [], "worded": True,
                               "quantity": round(sum(g["quantity"] for g in group), M.ROUND), "cells": cells,
                               "nodes": sorted({g["node"] for g in group}), "entries": [g["entry"] for g in group],
                               "parts": [{k: g.get(k) for k in ("line_id", "entry", "node", "level", "key", "cells")}
                                         for g in group],
                               "sources": [s for g in group for s in g.get("sources") or []],
                               "questions": [q for g in group for q in g.get("questions") or []], "place": "",
                               "flags": list(dict.fromkeys(f for g in group for f in g.get("flags") or [])),
                               "assumptions": [a for g in group for a in g.get("assumptions") or []],
                               "type_status": next((s for s in ("to_confirm", "assumed", "confirmed")
                                                    if any(g.get("type_status") == s for g in group)),
                                                   group[0].get("type_status"))}
        ln["line_id"] = "j:" + "+".join(sorted(ids))
        gone |= set(ids)
        made.append(ln)
    return [ln for ln in lines if ln["line_id"] not in gone] + made, probs


def _assumed_words(a: dict) -> str:
    if a.get("what") == "basis":
        return str(a.get("why") or "")[:120]
    v = a.get("value")
    return f"{a.get('what')}" + (f" = {v}" if v is not None else "")


def v13_words(lines: list[dict], words: list) -> list[str]:
    """The writer's words on code lines; code adds the place words (storey, room, building where it splits), the
    flags and the type question. A writer field other than words and refs (a number, a unit) is ignored."""
    by = {ln["line_id"]: ln for ln in lines}
    probs = []
    for w in words or []:
        ln = by.get(w.get("line_id")) if isinstance(w, dict) else None
        if not ln or not w.get("description"):
            probs.append(f"words refused: {json.dumps(w)[:80]}")
            continue
        if ln.get("total"):
            continue
        if set(w) - {"line_id", "description", "refs"}:
            probs.append(f"{w['line_id']}: fields ignored {sorted(set(w) - {'line_id', 'description', 'refs'})}")
        ln["description"], ln["refs"], ln["worded"] = str(w["description"]), w.get("refs") or [], True
    for ln in lines:
        if ln.get("total"):
            continue
        d = ln.get("description") or " ".join(x for x in (str(ln.get("what") or ln["node"]),
                                                          ln.get("type_label") or "") if x).strip()
        d = d[:1].upper() + d[1:]
        if "provisional" in ln.get("flags", []) and not re.match(r"\s*provisional", d, re.I):
            d = "Provisional sum: " + d
        if "option" in ln.get("flags", []) and not re.match(r"\s*option", d, re.I):
            d = "OPTION: " + d
        d += ln.get("place") or ""
        if ln.get("type_status") == "to_confirm":
            d += " [type to confirm" + (f": {ln['questions'][0]}" if ln.get("questions") else "") + "]"
        elif ln.get("quantity") is None and not ln.get("item") and ln.get("questions"):
            d += f" [question: {ln['questions'][-1]}]"
        if "assumed" in ln.get("flags", []) and "[assumed:" not in d:
            d += " [assumed: " + "; ".join(_assumed_words(a) for a in (ln.get("assumptions") or [])[:3]) + "]"
        ln["description"] = d
    for ln in lines:                         # a total row takes the words of its first part
        if ln.get("total"):
            first = next((p for p in lines if p.get("entry") == ln["entry"] and not p.get("total")), None)
            stem = (first or {}).get("description", "")
            stem = stem[:-len(first.get("place") or "")] if first and first.get("place") and stem.endswith(first["place"]) else stem
            ln["description"] = f"Total: {stem}"
    return probs


def check_v13(lines: list[dict], ks: dict, house: dict | None, nodes: dict[str, dict],
              allow_lost: tuple[str, ...] = ()) -> dict:
    """The draft checks of the contract (stages/4-draft.md): every line on a node or <group>.other; every measured
    house quantity of a listed entry in exactly one line; a line's quantity is the sum of its cells; each line (each
    part of a joined line) at its node's line_at; every other entry one item line with no quantity; every line with a
    quantity keyed (node, entry, unit, layer, cells); per node the draft total equals query's house total."""
    from extract import query as Q
    real = [ln for ln in lines if not ln.get("total")]
    off = [ln["line_id"] for ln in real
           if not all(x in nodes or str(x).endswith(".other") for x in (ln.get("nodes") or [ln.get("node")]))]
    listed = {e["id"]: e for e in ks.get("entries") or [] if e.get("outcome") == "listed"}
    want = {f"h:{q['id']}" for q in (house or {}).get("quantities") or []
            if q.get("entry") in listed and not is_item_entry(listed[q["entry"]])
            and isinstance(q.get("value"), (int, float))
            and ((house or {}).get("results") and any(r.get("entry") == q["entry"] and r.get("outcome") == "measured"
                                                       for r in house["results"]))}
    use: dict[str, int] = {}
    for ln in real:
        for c in ln.get("cells") or {}:
            use[c] = use.get(c, 0) + 1
    unused = sorted(want - set(use))
    twice = sorted(c for c, k in use.items() if k > 1)
    stray = sorted(set(use) - want)
    sums = [ln["line_id"] for ln in real if ln.get("quantity") is not None
            and abs(ln["quantity"] - round(sum(ln["cells"].values()), M.ROUND)) > 1e-6 * max(1.0, abs(ln["quantity"]))]
    hq = {f"h:{q['id']}": q for q in (house or {}).get("quantities") or []}
    level = []
    for ln in real:
        for p in ln.get("parts") or [ln]:
            if not p.get("cells"):
                continue
            n = nodes.get(p.get("node")) or {}
            at = n.get("line_at") or "building"
            if p.get("level") != at or len({_level_key(hq[c], at) for c in p["cells"] if c in hq}) > 1:
                level.append(p["line_id"])
    item_e = [e["id"] for e in listed.values() if is_item_entry(e)]
    items = {}
    for ln in real:
        if ln.get("item"):
            items[ln["entry"]] = items.get(ln["entry"], 0) + (1 if ln.get("quantity") is None else 99)
    bad_items = sorted(i for i in item_e if items.get(i) != 1)
    unkeyed = [ln["line_id"] for ln in real if ln.get("quantity") is not None
               and not (ln.get("node") and ln.get("entry") and ln.get("unit") and ln.get("layer") and ln.get("cells"))]
    assumed = house_assumed(house)
    unflagged = [ln["line_id"] for ln in real if any(c[2:] in assumed for c in ln.get("cells") or {})
                 and ("assumed" not in (ln.get("flags") or []) or ln.get("type_status") == "confirmed")]
    missing = [m for m in groups_missing(ks, house, nodes) if m["group"] not in allow_lost]
    disagree = []
    for node in sorted({ln["node"] for ln in real if ln.get("quantity") is not None and not ln.get("nodes")} |
                       {x for ln in real if ln.get("nodes") for x in ln["nodes"]}):
        got = Q.query(ks, house, node)  # query rounds its total to 4 places: allow that rounding
        mine = sum(v for ln in real for p in (ln.get("parts") or [ln]) if p.get("node") == node
                   for v in (p.get("cells") or {}).values())
        if got.get("total") is not None and abs(mine - got["total"]) > 1e-4 + 1e-6 * abs(got["total"]):
            disagree.append({"node": node, "draft": round(mine, 4), "house": got["total"]})
    with_q = [ln for ln in real if ln.get("quantity") is not None]
    return {"lines": len(real), "total_rows": len(lines) - len(real), "with_quantity": len(with_q),
            "item_lines": sum(1 for ln in real if ln.get("item")),
            "no_quantity": sum(1 for ln in real if ln.get("quantity") is None and not ln.get("item")),
            "to_confirm": sum(1 for ln in real if ln.get("type_status") == "to_confirm"),
            "lines_on_node": len(real) - len(off), "keyed": len(with_q) - len(unkeyed),
            "with_sources": sum(1 for ln in with_q if ln.get("sources")),
            "assumed": sum(1 for ln in with_q if "assumed" in (ln.get("flags") or [])),
            "assumed_unflagged": unflagged, "groups_missing": missing,
            "groups_asked": groups_asked(ks, house, nodes),
            "off_node": off, "unused": unused, "twice": twice, "stray": stray, "sum_wrong": sums,
            "wrong_level": level, "item_entries_wrong": bad_items, "unkeyed": unkeyed, "query_disagrees": disagree,
            "ok": not (off or unused or twice or stray or sums or level or bad_items or unkeyed or disagree
                       or unflagged or missing)}
