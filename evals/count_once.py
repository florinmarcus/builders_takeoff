"""One key for the measured thing, from the draft to the score (ADR 0052). Plain code, no model.

A take-off line carries a key: the cells it measures (measure.storey, with values, from the draft's `measures`
column) and its layer (board, skim, paint ... one word from the fixed list in qty-map v5). A firm line gets the
same key from its area tags (faces, storey, layer; laptop only, `area-tags.json` beside the ideal set). Every cell
belongs to one faces (ceiling, wall_lining, floor, skirting ...), named in the map.

    query(rows, job=, faces=, storey=, layer=)   the quantity of one faces, per storey and in total, with the lines
                                                 and cells it came from. Intermediate values first, total on top.
    count_once(lines)                            {unit: total} of one side of an item group: each faces and storey
                                                 counted once whatever its layers; a line with no key falls back to
                                                 the equal-area rule (within 0.5%) and a wall once, not per leaf.

How a faces is counted once (the rule):
  coat                   a set of lines that cuts the faces into parts that add up. Ours: the measure's split in
                         the map (use: dry, wet, other rooms; finish_code: the same faces cut by finish code), so a
                         paint or extra-over line over a cell is the same cell again. The firm's: each covering
                         layer is a coat of its own (board, skim, plaster, screed, insulation, whole, extra_over),
                         and the visible coats (paint, tile, finish) are one coat together, as the firm splits them
                         by room (tiles in the wet rooms, paint in the rest).
  per storey and coat    add the distinct sources: our cells by key (one cell in several lines is one area, its
                         largest value), the firm's lines by ref (rooms of one storey add up);
  per storey             the largest coat (board, skim and paint of one ceiling are one ceiling);
  firm repeats (E37)     two firm lines of one faces, storey and layer with equal quantities (within 0.5%) under
                         different headings are one area written twice (a board layer filed under the roof and again
                         under the ceilings): it counts once. Under one heading they stay two (two rooms of a size).
  in total               the storeys added; our line for the whole building (storey "all") may stand for them
                         all, so the total is the larger of the two. A firm line whose storey is not known is a part
                         of its own (storey "unknown") that adds, not the whole building: the firm writes such lines
                         for one room or one wall as often as for the house, and taking them as the whole let one
                         wrong-house line match a pooled firm group (E34).
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path


MAP = Path(__file__).resolve().parents[1] / "method" / "qty-map.v5.json"   # measure keys, faces, layers (ADR 0052)
PLACEHOLDERS = ("st", "t", "f", "e")
_TEXT: dict[tuple, str] = {}     # (path, size, mtime_ns) -> file text: read once per version of the file (W1.34)


def _load(p: Path) -> dict:
    """The JSON file as a new dict on every call; the text is read once per (path, size, modification time)."""
    p = Path(p)
    st = p.stat()
    key = (str(p), st.st_size, st.st_mtime_ns)
    text = _TEXT.get(key)
    if text is None:
        text = _TEXT[key] = p.read_text(encoding="utf-8")
    return json.loads(text)


def _pattern(template: str) -> re.Pattern:
    """A map key template as a regex: {st}, {t}, {f} and {e} are letters and digits."""
    rx = re.escape(template)
    for name in PLACEHOLDERS:
        rx = rx.replace(re.escape("{" + name + "}"), rf"(?P<{name}>[a-z0-9]+)")
    return re.compile(rx + "$")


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

SURFACE = ("paint", "tile", "finish")         # the firm's visible coats: one coat, split by room
ALL = "all"                                    # our line for the whole building
UNKNOWN = "unknown"                            # a firm line whose storey is not known: a part that adds (E34)
SAME_AREA = 0.005                              # two un-keyed areas within 0.5% of each other are one surface
LAYERED = ("m2",)                              # un-keyed: only areas are layered (E25); runs (a DPC and a cavity tray
                                               # along one wall), counts, volumes and weights are items and add up
LEAF = re.compile(r"\b(inner|outer)\s+leaf\b", re.I)
TAGS = "area-tags.json"                        # beside the ideal set's nrm-tags.json (laptop only)
RULES_SHA = __import__("hashlib").sha256((__doc__ or "").encode("utf-8")).hexdigest()[:12]   # the rule as written


def cells(line: dict, mapping: dict | None = None) -> list[dict]:
    """The keyed cells of one line: {faces, storey, layer, coat, source, value, unit, line}. Ours: one per cell in
    the measures column. The firm's: one, from its area tag. [] for a line with no key."""
    unit, ref = line.get("unit"), line.get("line_id") or line.get("ref")
    if line.get("cells"):
        mp = mapping or _load(MAP)
        out = []
        for c, v in line["cells"].items():
            info = key_info(c, mp)
            if info and info["faces"] and line.get("layer"):
                out.append({"faces": info["faces"], "storey": info["storey"] or ALL, "layer": line["layer"],
                            "coat": "split:" + str(info.get("split") or "use"), "source": c,
                            "value": float(v), "unit": unit, "line": ref, "room": line.get("room")})
        return out
    if line.get("faces") and line.get("layer") and isinstance(line.get("quantity"), (int, float)):
        lay = line["layer"]
        return [{"faces": line["faces"], "storey": line.get("storey") or UNKNOWN, "layer": lay,
                 "coat": "surface" if lay in SURFACE else lay, "source": "line:" + str(line.get("ref")), "value": float(line["quantity"]), "unit": unit,
                 "line": ref, "room": line.get("room"), "heading": heading(line.get("description"))}]
    return []


def heading(text) -> str:
    """The heading path of a firm line: its text without the last segment (the firm writes "A > B > item")."""
    segs = [s.strip().lower() for s in re.split(r"\s*>\s*", " ".join(str(text or "").split())) if s.strip()]
    return " > ".join(segs[:-1])


def repeats(cs: list[dict], same: float = SAME_AREA) -> list[dict]:
    """The cells left when a firm line repeats another of the same faces, storey and layer (E37): equal value within
    `same` and a different heading. Ours and lines under one heading are kept."""
    kept: list[dict] = []
    for c in sorted(cs, key=lambda c: (str(c["line"]), c["source"])):
        if "heading" in c and any("heading" in k and k["faces"] == c["faces"] and k["storey"] == c["storey"]
                                  and k["layer"] == c["layer"] and k["heading"] != c["heading"]
                                  and abs(k["value"] - c["value"]) <= same * max(k["value"], c["value"]) for k in kept):
            continue
        kept.append(c)
    return kept


def _sums(cs: list[dict], by: str) -> dict[str, float]:
    """Per layer or coat: the distinct sources added (a source in several lines counts once, its largest value)."""
    got: dict[str, dict[str, float]] = defaultdict(dict)
    for c in cs:
        src = got[c[by]]
        src[c["source"]] = max(src.get(c["source"], 0.0), c["value"])
    return {k: round(sum(s.values()), 3) for k, s in sorted(got.items())}


def _layered(cs: list[dict], layer: str | None) -> tuple[float, dict[str, float]]:
    """(value, {layer: value}): the layer asked for, or the largest coat (the faces once)."""
    layers = _sums(cs, "layer")
    if layer:
        return layers.get(layer, 0.0), layers
    coats = _sums(cs, "coat")
    return (max(coats.values()) if coats else 0.0), layers


def _storey_value(cs: list[dict], layer: str | None) -> tuple[float, dict[str, float], dict]:
    """(value, {layer: value}, {room: value}) of one storey's cells. Where every line names its room, each room is
    counted once on its own and the storey is the sum of its rooms (intermediate values first). Where some do not,
    rooms of one layer still add up as sources, and the storey is its largest layer."""
    value, layers = _layered(cs, layer)
    rooms: dict[str, float] = {}
    if cs and all(c.get("room") for c in cs):
        for room in sorted({c["room"] for c in cs}):
            rooms[room] = round(_layered([c for c in cs if c["room"] == room], layer)[0], 3)
        value = sum(rooms.values())
    return round(value, 3), layers, rooms


def query(rows: list[dict], job: str | None = None, faces: str | None = None, storey: str | None = None,
          layer: str | None = None, unit: str | None = None, mapping: dict | None = None) -> dict:
    """The quantity of the faces asked for, by fixed keys only (no query language): per storey (and per room where
    the lines name one), then the total on top, with every line and cell it came from. Deterministic.
    A row may carry 'job'; rows of other jobs are left out when job is given. Two units in the answer: ValueError."""
    mp = mapping or _load(MAP)
    got = [c for r in rows if job is None or r.get("job") in (None, job) for c in cells(r, mp)
           if (faces is None or c["faces"] == faces) and (storey is None or c["storey"] == storey)
           and (layer is None or c["layer"] == layer) and (unit is None or c["unit"] == unit)]
    units = sorted({c["unit"] for c in got})
    if len(units) > 1:
        raise ValueError(f"query mixes units {units}: name faces or unit")
    per: dict[str, dict] = {}
    for st in sorted({c["storey"] for c in got}, key=lambda s: (s == ALL, s)):
        cs = repeats([c for c in got if c["storey"] == st])
        v, lays, rooms = _storey_value(cs, layer)
        per[st] = {"quantity": v, "layers": lays, **({"rooms": rooms} if rooms else {}),
                   "from": sorted(({k: c[k] for k in ("line", "source", "layer", "value")} for c in cs),
                                  key=lambda f: (str(f["line"]), f["source"], f["layer"]))}
    parts = round(sum(p["quantity"] for s, p in per.items() if s != ALL), 3)
    whole = per.get(ALL, {}).get("quantity", 0.0)
    return {"job": job, "faces": faces, "storey": storey, "layer": layer, "unit": units[0] if units else unit,
            "storeys": per, "quantity": round(max(parts, whole), 3),
            "from": [f for p in per.values() for f in p["from"]]}


def distinct(qs: list[float], same: float = SAME_AREA) -> float:
    """Add the distinct quantities, largest first; one within `same` of one already counted is another layer of it."""
    kept: list[float] = []
    for q in sorted(qs, reverse=True):
        if not any(abs(q - k) <= same * k for k in kept):
            kept.append(q)
    return sum(kept)


def count_once(lines: list[dict], mapping: dict | None = None) -> dict[str, float]:
    """{unit: total} of one side of an item group, both sides alike. Keyed lines: each faces, per storey, counted
    once whatever its layers (query). Lines with no key: an area (m2) within 0.5% of one already counted (a
    keyed faces total included) is a layer of it; runs, counts, volumes and weights always add; and a wall is
    counted once, not per leaf (inner and outer leaf lines are each summed; the wall is the larger)."""
    mp = mapping or _load(MAP)
    tot: dict[str, float] = defaultdict(float)
    keyed, plain = [], []
    for x in lines:
        if not x.get("unit") or x.get("quantity") is None:
            continue
        (keyed if cells(x, mp) else plain).append(x)
    seen: dict[str, list[float]] = defaultdict(list)
    for u, f in sorted({(c["unit"], c["faces"]) for x in keyed for c in cells(x, mp)}):
        v = query(keyed, faces=f, unit=u, mapping=mp)["quantity"]
        tot[u] += v
        seen[u].append(v)
    leaves = {"inner": 0.0, "outer": 0.0}
    for x in sorted(plain, key=lambda x: -float(x["quantity"])):
        q, u = float(x["quantity"]), x["unit"]
        if u == "m2" and q > 0:
            m = LEAF.search(str(x.get("description") or ""))
            if m:
                leaves[m.group(1).lower()] += q
                continue
        if u in LAYERED and q > 0 and any(abs(q - v) <= SAME_AREA * max(q, v) for v in seen[u]):
            continue
        seen[u].append(q)
        tot[u] += q
    if leaves["inner"] or leaves["outer"]:
        wall = max(leaves.values())
        if not any(abs(wall - v) <= SAME_AREA * max(wall, v) for v in seen["m2"]):
            tot["m2"] += wall
    return tot


def load_tags(golden: Path, job: str) -> dict[str, dict]:
    """{firm line key (judge_nrm._key): {faces, storey, layer}} from the ideal set's area tags, or {} when none."""
    p = golden / job / TAGS
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("tags") or {}


def tag_firm(firm: list[dict], golden: Path, job: str) -> int:
    """Put faces, storey and layer on the firm's lines from their area tags; returns how many got one."""
    from evals import judge_nrm as N
    tags, n = load_tags(golden, job), 0
    for ln in firm:
        t = tags.get(N._key(ln))
        if t and t.get("faces") and t.get("layer"):
            ln.update({"faces": t["faces"], "storey": t.get("storey") or UNKNOWN, "layer": t["layer"]})
            n += 1
    return n
