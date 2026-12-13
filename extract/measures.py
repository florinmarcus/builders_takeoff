"""Stable take-off quantities (W1.34, spec architecture/design/measures.md): a fixed house vocabulary, and code that
assembles each measured quantity from it, so the same house gives the same quantities on every draft.

- VOCAB (extract/house_vocab.v3.json): the house quantity ids, the same names and splits on every job; v2 adds
  families per scheduled finish code ({f}) and a fixed list of wall types ({t}); v3 gives wall areas GROSS and their
  openings apart, and external walls per facing type ({e}).
- MAP (plugin/.../method/qty-map.v5.json): which vocabulary ids make each measure (add, minus), per NRM 1 code;
  a measure marked alone (wet-room floors) always gets a line of its own. v4 (ADR 0050): 2.5 and 3.1 net of
  openings, 2.7 gross; each measure carries its gross and every opening taken off, for the line's working.
  v5 (ADR 0052): each measure names its faces (ceiling, wall_lining, floor, skirting ...) and its layer (a word
  from a fixed list), so a line carries one key from draft to score: its cells (measure.storey) and its layer.
- measures(house): every measure per storey (key.st) and in total (key), computed here, never by a model.
- apply(lines, ms, skip): the writer's lines cite measures; code puts in the quantity, refuses a measure used twice,
  and adds a line for any measure the writer neither used nor skipped.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

VOCAB = Path(__file__).with_name("house_vocab.v3.json")
MAP = (Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "qty-map.v5.json")
ROUND = 3


_TEXT: dict[tuple, str] = {}     # (path, size, mtime_ns) -> file text: the scorer asked ~7,000 times a ledger run (W1.34)


def _load(p: Path) -> dict:
    """The JSON file as a new dict on every call (callers may change theirs). The text is read once per version of
    the file (path, size, modification time); parsing stays per call, so no two callers share an object."""
    p = Path(p)
    st = p.stat()
    key = (str(p), st.st_size, st.st_mtime_ns)
    text = _TEXT.get(key)
    if text is None:
        text = _TEXT[key] = p.read_text(encoding="utf-8")
    return json.loads(text)


def _pattern(template: str) -> re.Pattern:
    """A vocabulary template as a regex: {st}, {t} (wall type) and {f} (finish code) are letters and digits."""
    rx = re.escape(template)
    for name in PLACEHOLDERS:
        rx = rx.replace(re.escape("{" + name + "}"), rf"(?P<{name}>[a-z0-9]+)")
    return re.compile(rx + "$")


def _fill(template: str, **kw: str) -> str:
    for k, v in kw.items():
        template = template.replace("{" + k + "}", v)
    return template


def family_values(house: dict, template: str) -> list[dict[str, str]]:
    """The {t} / {f} values a family template takes in this house (in first-seen order), e.g. [{"f": "wf01"}]."""
    names = [n for n in PLACEHOLDERS if n != "st" and "{" + n + "}" in template]
    if not names:
        return [{}]
    rx, out = _pattern(template), []
    for qid in values(house):
        m = rx.match(qid)
        if m:
            k = {n: m.group(n) for n in names}
            if k not in out:
                out.append(k)
    return out


def values(house: dict) -> dict[str, float]:
    return {q["id"]: float(q["value"]) for q in house.get("quantities") or []
            if isinstance(q, dict) and q.get("id") and isinstance(q.get("value"), (int, float))}


def vocab_ids(vocab: dict | None = None) -> list[dict]:
    return (vocab or _load(VOCAB))["ids"]


def is_vocab(qid: str, vocab: dict | None = None) -> bool:
    return any(_pattern(v["id"]).match(qid) for v in vocab_ids(vocab))


def storeys(house: dict, vocab: dict | None = None) -> list[str]:
    """Storeys that carry at least one vocabulary id, in the house's storey order, then any others found."""
    found: list[str] = []
    for qid in values(house):
        for v in vocab_ids(vocab):
            m = _pattern(v["id"]).match(qid)
            if m and m.group("st") not in found:
                found.append(m.group("st"))
    order = [re.sub(r"[^a-z0-9]", "", str(s.get("id") if isinstance(s, dict) else s).lower())
             for s in house.get("storeys") or []]
    if order:            # only the house's own storeys: wall_lining_dry_total is a total, not a storey to add
        return [s for s in order if s in found]
    return [s for s in found if s not in NOT_STOREYS]


NOT_STOREYS = {"total", "all", "whole", "house", "building", "sum"}


def not_storey_ids(house: dict, vocab: dict | None = None) -> list[str]:
    """Vocabulary-shaped ids whose storey is not one of the house's storeys (totals and the like): not added."""
    keep = set(storeys(house, vocab))
    out = []
    for qid in values(house):
        for v in vocab_ids(vocab):
            m = _pattern(v["id"]).match(qid)
            if m and m.group("st") not in keep:
                out.append(qid)
                break
    return sorted(out)


PLACEHOLDERS = ("st", "t", "f", "e")


def wall_types(house: dict) -> list[str]:
    ts: list[str] = []
    for qid in values(house):
        m = re.fullmatch(r"int_wall_([a-z0-9]+)_([a-z0-9]+)", qid)
        if m and m.group(1) not in ts:
            ts.append(m.group(1))
    return ts


def check(house: dict, vocab: dict | None = None) -> dict:
    """Which required vocabulary ids the house left out, per storey that has any (a question, never a guess)."""
    have, missing = values(house), []
    for st in storeys(house, vocab):
        for v in vocab_ids(vocab):
            if v.get("optional") or v.get("family"):
                continue
            qid = v["id"].replace("{st}", st)
            if qid not in have:
                missing.append(qid)
    known = (vocab or _load(VOCAB)).get("wall_types")
    odd = [t for t in wall_types(house) if known and t not in known]
    return {"storeys": storeys(house, vocab), "wall_types": wall_types(house), "unknown_wall_types": odd,
            "not_storey": not_storey_ids(house, vocab),
            "finish_codes": sorted({k["f"] for v in vocab_ids(vocab) if "{f}" in v["id"]
                                    for k in family_values(house, v["id"])}),
            "missing": missing,
            "vocab_ids": sorted(q for q in have if is_vocab(q, vocab))}


def is_opening(qid: str) -> bool:
    return "opening" in qid


def _sum(add: list[str], minus: list[str], have: dict[str, float], st: str):
    """add - minus from the house on storey st: (value, label, openings taken off), or None when no add id is given.
    A missing minus id counts 0."""
    a = [x.replace("{st}", st) for x in add]
    m = [x.replace("{st}", st) for x in minus]
    if not any(x in have for x in a):
        return None
    val = sum(have.get(x, 0.0) for x in a) - sum(have.get(x, 0.0) for x in m)
    label = "(" + " + ".join(f"q:{x}" for x in a if x in have) + "".join(
        f" - q:{x}" for x in m if x in have) + ")"
    return val, label, [(x, have[x], 1) for x in m if x in have and is_opening(x)]


def _resolve(qid: str, have: dict[str, float], derived: dict, st: str):
    """(value, label, openings) for a plain or derived id on storey st; openings are (id, value, sign): sign 1 when
    taken off inside this value. A derived id is a first_of list (ids or {add, minus} sums), or an add/minus sum that
    holds only 'when' its id is given (0 otherwise, never missing)."""
    if qid in have:
        return have[qid], f"q:{qid}", []
    for tmpl, rule in derived.items():
        if tmpl.replace("{st}", st) != qid:
            continue
        if "when" in rule:
            if rule["when"].replace("{st}", st) not in have:
                return 0.0, None, []
            return _sum(rule["add"], rule.get("minus") or [], have, st) or (None, None, [])
        for alt in rule["first_of"]:
            if isinstance(alt, dict):
                got = _sum(alt["add"], alt.get("minus") or [], have, st)
                if got:
                    return got
            elif alt.replace("{st}", st) in have:
                a = alt.replace("{st}", st)
                return have[a], f"q:{a}", []
    return None, None, []


def _working(gross: float, value: float, openings: list[dict]) -> str:
    """'gross G less openings: id v (expr), ... = net' (ADR 0050), or '' when nothing was taken off."""
    if not openings:
        return ""
    ops = ", ".join(f"{o['id']} {o['value']:g}" + (f" ({o['expr']})" if o.get("expr") else "") for o in openings)
    return f"gross {gross:g} less openings: {ops} = {value:g}"


def measures(house: dict, mapping: dict | None = None) -> dict[str, dict]:
    """Every measure with a value: per storey (key.st) and the whole building (key). Missing ids are named."""
    mp = mapping or _load(MAP)
    have, derived = values(house), mp.get("derived") or {}
    exprs = {q["id"]: q.get("expr") for q in house.get("quantities") or [] if isinstance(q, dict) and q.get("id")}
    out: dict[str, dict] = {}
    for m in mp["measures"]:
        for k in family_values(house, m["add"][0]):
            key = _fill(m["key"], **k)
            per = []
            for st in storeys(house):
                add_ids = [_fill(a, st=st, **k) for a in m["add"]]
                minus_ids = [_fill(a, st=st, **k) for a in m.get("minus") or []]
                adds = [_resolve(a, have, derived, st) for a in add_ids]
                if all(src is None for _, src, _ in adds):
                    continue                           # nothing of this measure on the storey
                mins = [_resolve(a, have, derived, st) for a in minus_ids]
                for i, (_, src, _) in enumerate(mins):  # x - x: both out (no tiling extent: tiled = wet walls)
                    j = next((j for j, (_, s, _) in enumerate(adds) if src and s == src), None)
                    if j is not None:
                        adds[j], mins[i] = (0.0, None, []), (0.0, None, [])
                miss = [a for a, (v, _, _) in zip(add_ids + minus_ids, adds + mins) if v is None
                        and not (m.get("optional_minus") and a in minus_ids)]
                val = sum(v for v, _, _ in adds if v is not None) - sum(v for v, _, _ in mins if v is not None)
                expr = " + ".join(src for _, src, _ in adds if src) + "".join(
                    f" - {src}" for _, src, _ in mins if src)
                ops = [(i, v, s) for _, _, o in adds for i, v, s in o] + \
                      [(i, v, -s) for _, _, o in mins for i, v, s in o] + \
                      [(a, v, 1) for a, (v, src, o) in zip(minus_ids, mins) if v and src and not o and is_opening(a)]
                gross = val + sum(v * s for _, v, s in ops)
                openings = [{"id": i, "value": round(v * s, ROUND), "expr": exprs.get(i)} for i, v, s in ops]
                per.append({"key": f"{key}.{st}", "storey": st, "value": round(val, ROUND), "expr": expr,
                            "missing": miss, "_add_missing": any(x in miss for x in add_ids),
                            "gross": round(gross, ROUND), "openings": openings,
                            "working": _working(round(gross, ROUND), round(val, ROUND), openings)})
            per = [p for p in per if abs(p["value"]) > 1e-9 or p.pop("_add_missing")]  # nothing to deduct from
            for p in per:
                p.pop("_add_missing", None)
            if not per:
                continue
            base = {"code": m["code"], "unit": m["unit"], "name": _fill(m["name"], **k),
                    "alone": bool(m.get("alone")), "faces": m.get("faces"), "layer": m.get("layer")}
            for p in per:
                out[p["key"]] = base | p
            tot = round(sum(p["value"] for p in per), ROUND)
            out[key] = base | {"key": key, "storey": None, "value": tot,
                               "expr": " + ".join(f"({p['expr']})" for p in per),
                               "missing": [x for p in per for x in p["missing"]], "storeys": [p["storey"] for p in per],
                               "gross": round(sum(p["gross"] for p in per), ROUND),
                               "openings": [o for p in per for o in p["openings"]],
                               "working": "; ".join(f"{p['storey'].upper()}: {p['working']}" for p in per
                                                    if p["working"])}
    return out


def brief(ms: dict[str, dict]) -> list[dict]:
    """What the writer sees: key, code, name, unit, value, storey."""
    return [{k: m.get(k) for k in ("key", "code", "name", "unit", "value", "storey")} for m in ms.values()]


def _cells(key: str, ms: dict[str, dict]) -> list[str]:
    """The per-storey cells a key covers: a total covers each of its storeys."""
    m = ms[key]
    return [f"{key}.{s}" for s in m["storeys"]] if m.get("storey") is None else [key]


def split_alone(lines: list[dict], ms: dict[str, dict], moved: list[str]) -> list[dict]:
    """A measure marked alone, grouped with other measures in one line, is moved to a line of its own (code, so the
    writer's grouping cannot merge, say, wet-room floors into the kitchen tiling)."""
    out = []
    for ln in lines:
        keys = ln.get("measures")
        keys = [keys] if isinstance(keys, str) else list(keys or [])
        lone = [k for k in keys if k in ms and ms[k].get("alone")]
        if not lone or len(keys) == 1 or ln.get("extra"):
            out.append(ln)
            continue
        rest = [k for k in keys if k not in lone]
        out.append(ln | {"measures": rest})
        for k in lone:
            m = ms[k]
            where = "" if m.get("storey") is None else f", {m['storey'].upper()}"
            out.append({k2: v for k2, v in ln.items() if k2 not in ("qty", "quantity", "measures")} |
                       {"description": f"{m['name'][0].upper()}{m['name'][1:]}{where} (apart from: {ln['description']})",
                        "measures": [k], "basis": "a measure of its own (map: alone), moved out by code"})
        moved += lone
    return out


def _put_working(ln: dict, keys: list[str], ms: dict[str, dict]) -> None:
    """A line from measures with openings taken off shows its gross and each opening (ADR 0050)."""
    if not any(ms[k].get("openings") for k in keys):
        return
    ln["gross"] = round(sum(ms[k].get("gross", ms[k]["value"]) for k in keys), ROUND)
    ln["working"] = "; ".join(f"{k}: {ms[k]['working']}" for k in keys if ms[k].get("working"))


def apply(lines: list[dict], ms: dict[str, dict], skip: list | None = None) -> tuple[list[dict], dict]:
    """Quantities into the lines that cite measures; a cell used twice is a problem (both lines lose it); every
    cell neither used nor skipped gets its own line (auto: true). 'extra' lines (paint, sealer over the same
    area) take the quantity but do not count as using the measure."""
    used: dict[str, int] = {}
    problems: list[str] = []
    moved: list[str] = []
    lines = split_alone(lines, ms, moved)
    for ln in lines:
        keys = ln.get("measures")
        if not keys:
            continue
        keys = [keys] if isinstance(keys, str) else list(keys)
        bad = [k for k in keys if k not in ms]
        units = {ms[k]["unit"] for k in keys if k in ms}
        if bad or len(units) != 1:
            ln["quantity"] = None
            problems.append(f"{ln.get('description', '')[:40]}: " +
                            (f"no such measure {bad}" if bad else f"mixed units {sorted(units)}"))
            continue
        ln["unit"] = units.pop()
        ln["qty"] = " + ".join(f"m:{k}" for k in keys)
        ln["quantity"] = round(sum(ms[k]["value"] for k in keys), ROUND)
        _put_working(ln, keys, ms)
        if not ln.get("extra"):
            for k in keys:
                for c in _cells(k, ms):
                    used[c] = used.get(c, 0) + 1
    twice = sorted(c for c, n in used.items() if n > 1)
    if twice:
        for ln in lines:
            if ln.get("measures") and not ln.get("extra") and any(
                    c in twice for k in ([ln["measures"]] if isinstance(ln["measures"], str) else ln["measures"])
                    if k in ms for c in _cells(k, ms)):
                ln["quantity"] = None
                ln["problem"] = "measure used twice: " + ", ".join(twice)
        problems.append("measure used twice: " + ", ".join(twice))
    skipped = set()
    for s in skip or []:
        k = s.get("measure") if isinstance(s, dict) else s
        if k in ms:
            skipped |= set(_cells(k, ms))
    added = []
    for key, m in ms.items():
        if m.get("storey") is None:
            continue
        if key in used or key in skipped:
            continue
        added.append({"section": f"{m['code']} (measure)", "description": m["name"] + f", {m['storey'].upper()}",
                      "unit": m["unit"], "qty": f"m:{key}", "measures": [key], "quantity": m["value"],
                      "basis": "measure no line used; added by code", "auto": True})
        _put_working(added[-1], [key], ms)
    return lines + added, {"problems": problems, "auto_added": len(added), "skipped": sorted(skipped),
                          "moved_alone": moved}


def _norm(expr) -> str:
    return re.sub(r"\s+", "", str(expr or ""))


EXTRA_OVER = re.compile(r"\be\.?\s?o\.?(?=\s|$)|\bextra[- ]over\b", re.I)


def _group(code) -> str | None:
    """'3.3' from '3.3.1' or '3.3.1 Finishes to ceilings': the NRM 1 group of a code or section text."""
    m = re.match(r"\s*(\d+\.\d+)", str(code or ""))
    return m.group(1) if m else None


def inside(lines: list[dict], house: dict, ms: dict[str, dict], skipped: list[str] | None = None) -> list[str]:
    """A line priced from a house id (q:id) whose expression is already a term of a house id inside a measure in the
    take-off counts that area twice (the sloped attic ceiling: its own id, and again inside ceiling_dry_sf). Such a
    line loses its quantity and says why; the measure stays (it is the stable one). An extra-over line (E.O.: the
    firm prices the sloped part as an extra on the ceiling) keeps its quantity, marked extra and 'inside' the cell,
    so the scorer reads it as a part of that cell (layer extra_over), never as more area. Only a worked term (with an
    operator) or a whole expression counts, and only within one NRM 1 group (the line's section and the measure's
    code), so a bare number or a paving square never matches a wall by chance."""
    exprs = {q["id"]: _norm(q.get("expr")) for q in house.get("quantities") or [] if isinstance(q, dict) and q.get("id")}
    skip = set(skipped or [])
    fed: dict[str, str] = {}                              # house id -> a measure cell it feeds
    for k, m in ms.items():
        if m.get("storey") is None or k in skip:
            continue
        for qid in re.findall(r"q:([A-Za-z0-9_]+)", m.get("expr") or ""):
            fed.setdefault(qid, k)
    problems = []
    for ln in lines:
        if ln.get("measures") or ln.get("quantity") is None or ln.get("extra"):
            continue
        for qid in re.findall(r"q:([A-Za-z0-9_]+)", str(ln.get("qty") or "")):
            mine = exprs.get(qid)
            if not mine or qid in fed or not re.search(r"[-+*/]", mine.lstrip("-")):
                continue
            rx = re.compile(r"(^|[+(])" + re.escape(mine) + r"($|[-+)])")
            grp = _group(ln.get("section"))
            hit = next((h for h, c in fed.items() if grp and grp == _group(ms[c]["code"]) and exprs.get(h)
                        and (exprs[h] == mine or rx.search(exprs[h]))), None)
            if hit and EXTRA_OVER.search(str(ln.get("description") or "")):
                ln["extra"], ln["inside"] = True, {fed[hit]: ln["quantity"]}     # kept: part of the cell, not added
                break
            if hit:
                ln["quantity"] = None
                ln["problem"] = f"counted twice: q:{qid} is inside q:{hit} (measure {fed[hit]})"
                problems.append(f"{str(ln.get('description', ''))[:40]}: " + ln["problem"])
                break
    return problems


# The key from draft to score (ADR 0052) ----------------------------------------------------------------------------
LAYER_WORDS = (("paint", r"paint|emulsion|sealer|stain|varnish|mist coat"), ("skim", r"skim"),
               ("tile", r"til(e|ing)"), ("screed", r"screed"), ("insulation", r"insulat"),
               ("board", r"board|dry ?lin"), ("plaster", r"plaster|render"))


def layers(mapping: dict | None = None) -> tuple[str, ...]:
    return tuple((mapping or _load(MAP)).get("layers") or ())


def key_info(key: str, mapping: dict | None = None) -> dict | None:
    """What a measure key (or cell, key.st) names in the map: {measure, faces, layer, split, storey}; None when
    unknown."""
    mp = mapping or _load(MAP)
    base, _, st = key.partition(".")
    for m in mp["measures"]:
        if _pattern(m["key"]).match(base) if "{" in m["key"] else m["key"] == base:
            return {"measure": base, "faces": m.get("faces"), "layer": m.get("layer"), "split": m.get("split"),
                    "storey": st or None}
    return None


def cells_of(key: str, values: dict[str, float]) -> list[str]:
    """The per-storey cells a cited key stands for: itself when it has a storey, else every key.st measured."""
    if "." in key:
        return [key] if key in values else []
    return [k for k in values if k.startswith(key + ".")]


def line_layer(ln: dict, cells: list[str], mapping: dict | None = None) -> str | None:
    """A line's layer: the writer's word when it is one of the fixed list; a line over the same area again (extra)
    takes the word its description names; else the measures' own layer (one), or whole. None for a line without a key."""
    mp = mapping or _load(MAP)
    if ln.get("layer") in layers(mp):
        return ln["layer"]
    if not cells:
        return None
    if ln.get("extra"):
        text = str(ln.get("description") or "").lower()
        return next((w for w, rx in LAYER_WORDS if re.search(rx, text)), "finish")
    own = {(key_info(c, mp) or {}).get("layer") for c in cells}
    return own.pop() if len(own) == 1 and None not in own else "whole"


def line_id(ln: dict, cells: list[str], layer: str | None) -> str:
    """Stable between drafts of one house: the cells and layer for a keyed line, a short hash of section and
    description otherwise."""
    if cells:
        return "m:" + "+".join(sorted(cells)) + "/" + (layer or "")
    text = f"{ln.get('section') or ''}|{' '.join(str(ln.get('description') or '').split())}"
    return "h:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def annotate(lines: list[dict], values: dict[str, float], mapping: dict | None = None) -> list[dict]:
    """Every line gets its key: cells {measure.storey: value}, layer and line_id. values: {cell or total key: value},
    from measures() or a saved draft's measures.values. Works on old drafts too (it reads only 'measures')."""
    mp = mapping or _load(MAP)
    for ln in lines:
        keys = ln.get("measures")
        keys = [keys] if isinstance(keys, str) else list(keys or [])
        if ln.get("inside") and ln.get("quantity") is not None:      # an extra-over part of a measured cell
            ln["cells"], ln["layer"] = dict(ln["inside"]), "extra_over"
            ln["line_id"] = line_id(ln, list(ln["cells"]), ln["layer"])
            continue
        cells = [c for k in keys for c in cells_of(k, values)] if ln.get("quantity") is not None else []
        ln["cells"] = {c: values[c] for c in cells}
        ln["layer"] = line_layer(ln, cells, mp)
        ln["line_id"] = line_id(ln, cells, ln["layer"])
    seen: dict[str, int] = {}
    for ln in lines:                                 # two lines over the same key (two paint lines): #2, #3
        n = seen[ln["line_id"]] = seen.get(ln["line_id"], 0) + 1
        if n > 1:
            ln["line_id"] += f"#{n}"
    return lines
