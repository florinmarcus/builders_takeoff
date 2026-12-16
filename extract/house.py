"""ADR 0028 step 5: one house from every sheet's transcript (house.json), then plain-code checks.

Three calls (FOCUS), each with every sheet's facts, trimmed of what the house does not use (trim, P120), plus the specs
and symbols and scaled room sizes (roomsizes/, ADR 0044). With --split: four calls (SPLIT_FOCUS), each with only the sheets it needs (ROUTE: kind from the
scrapbook, trade from the title); measured worse on the work set (P120 step 3), kept, not used by default. Claude (no tools) gets the json facts of those drawing transcripts and returns storeys, build-ups, elements,
quantities as arithmetic over cited readings, its cross-sheet checks and questions. Code then:
- computes every quantity's expression (arithmetic only) and keeps the value;
- checks every cited sheet exists and every cited dimension id is on that sheet;
- checks grounding: each number of 3 or more digits in an expression is a cited reading, a figure printed on a cited
  sheet, or an assumption's value. Ungrounded numbers are listed, not hidden.

    python -m extract.house OUT_DIR [--model opus] [--split] [--no-trim]
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import operator
import re
import sys
from pathlib import Path

from extract.llm import claude_call, first_json
from extract.validate import facts, split

PROMPT = Path(__file__).with_name("prompts") / "house.v4.md"
NOTE_SECTIONS = ("Notes", "Tags and labels")
NOTES_MAX = 60                     # printed notes and labels kept per sheet
FOCUS = {
    "env": "ENVELOPE AND STRUCTURE: storeys; build-ups of every external wall, floor, roof and ceiling; external wall "
           "girth and area per build-up and storey (gross, and openings to deduct), below-DPC wall area, gable and "
           "dormer cheeks; foundation trench length and volume (external and loadbearing internal walls, boundary "
           "walls, lift pit), site strip and reduced level areas and volumes, ground floor area; upper floor areas; "
           "pitched roof slope area, flat roof area, loft insulation area, eaves, verge, ridge, hip, valley, "
           "abutment and flashing lengths, fascia and soffit length, gutter and downpipe lengths and counts; "
           "openings: windows, external doors, rooflights, lanterns, dormers, lintels by span band; scaffold "
           "perimeter and height; existing building to demolish (footprint, storeys) and existing hard surfaces.",
    "int": "INTERIORS: rooms with areas and perimeters per storey; internal walls by type (masonry 100 / 140, "
           "stud partitions, fire-rated) as length and area per storey; wall linings on external walls and both "
           "faces of internal walls, wet areas apart; ceilings per storey, sloping ceilings apart; floor finishes "
           "by room group (carpet, tiles, vinyl or wood, wet rooms); skirting and architrave lengths; internal doors "
           "by type (single, double, fire rated, pocket, glazed) and their counts; stairs, balustrades, Juliet "
           "balconies; sanitary fittings per room by type (WC, basin, bath, shower tray, screen, taps); kitchen and "
           "utility run lengths; built-in wardrobes and media wall lengths; window boards; paint areas.",
    "ext": "SERVICES AND EXTERNAL WORKS: M&E points per storey and in total, by type, from the M&E sheets and their "
           "legends (light points internal and external, switches, sockets, data and TV, fans, smoke and heat "
           "detectors, radiators and towel rails, underfloor heating area, boiler, manifold, cylinder, thermostats, "
           "EV charger, distribution board); hot, cold, foul and gas points from the sanitary and kitchen fittings; "
           "rainwater and foul drainage: gullies, manholes, inspection chambers, runs, soakaways, attenuation, "
           "channels; existing drains surveyed and their defects; external works: paving areas by type and use "
           "(vehicular, pedestrian), sub-base, kerbs and edgings, lawn and planting areas, topsoil, fences by type "
           "and height, boundary walls (length, height, area, piers), gates (vehicle, pedestrian, automation), "
           "trees to remove or protect, pergola, external lighting, service trenches.",
}
SPLIT_FOCUS = {     # P120 --split: the old envelope call split in two, words kept; the shell's part first (its storeys stand)
    "shell": "ENVELOPE: storeys; build-ups of every external wall, roof and ceiling; external wall girth and area per "
             "build-up and storey (gross, and openings to deduct), below-DPC wall area, gable and dormer cheeks; "
             "pitched roof slope area, flat roof area, loft insulation area, eaves, verge, ridge, hip, valley, "
             "abutment and flashing lengths, fascia and soffit length, gutter and downpipe lengths and counts; "
             "openings: windows, external doors, rooflights, lanterns, dormers, lintels by span band; scaffold "
             "perimeter and height; existing building to demolish (footprint, storeys) and existing hard surfaces.",
    "frame": "STRUCTURE AND GROUND: storeys; build-ups of every floor; foundation trench length and volume (external "
             "and loadbearing internal walls, boundary walls, lift pit), site strip and reduced level areas and "
             "volumes, ground floor area; upper floor areas.",
    "int": "INTERIORS: rooms with areas and perimeters per storey; internal walls by type (masonry 100 / 140, "
           "stud partitions, fire-rated) as length and area per storey; wall linings on external walls and both "
           "faces of internal walls, wet areas apart; ceilings per storey, sloping ceilings apart; floor finishes "
           "by room group (carpet, tiles, vinyl or wood, wet rooms); skirting and architrave lengths; internal doors "
           "by type (single, double, fire rated, pocket, glazed) and their counts; stairs, balustrades, Juliet "
           "balconies; sanitary fittings per room by type (WC, basin, bath, shower tray, screen, taps); kitchen and "
           "utility run lengths; built-in wardrobes and media wall lengths; window boards; paint areas.",
    "ext": "SERVICES AND EXTERNAL WORKS: M&E points per storey and in total, by type, from the M&E sheets and their "
           "legends (light points internal and external, switches, sockets, data and TV, fans, smoke and heat "
           "detectors, radiators and towel rails, underfloor heating area, boiler, manifold, cylinder, thermostats, "
           "EV charger, distribution board); hot, cold, foul and gas points from the sanitary and kitchen fittings; "
           "rainwater and foul drainage: gullies, manholes, inspection chambers, runs, soakaways, attenuation, "
           "channels; existing drains surveyed and their defects; external works: paving areas by type and use "
           "(vehicular, pedestrian), sub-base, kerbs and edgings, lawn and planting areas, topsoil, fences by type "
           "and height, boundary walls (length, height, area, piers), gates (vehicle, pedestrian, automation), "
           "trees to remove or protect, pergola, external lighting, service trenches.",
}
# P120: each call gets only the sheets it needs; trade from the sheet's title (code, no model), kind from the
# scrapbook. A sheet with no scrapbook entry or an unknown kind goes to every call.
SERVICES = (r"light|power|electr|data|heating|plumb|drain|mechan|m ?& ?e\b|ventil|sprinkler|fire alarm|circuit|"
            r"ufh|underfloor|services|socket")
STRUCTURE = r"struct|foundation|steel|plank|substructure|beam|column|pile|connection|frame|lintel|padstone|joist"
SITE = r"site|landscap|external works|tree|topograph|boundary|location|block plan|paving|planting|survey"
ROUTE = {
    "shell": lambda kind, trade: trade == "arch",
    "frame": lambda kind, trade: trade in ("structure", "site") or (trade == "arch" and kind in ("plan", "section")),
    "int": lambda kind, trade: trade == "arch" and kind in ("plan", "section", "schedule", "detail", "notes",
                                                             "elevation"),
    "ext": lambda kind, trade: trade in ("services", "site") or (trade == "arch" and kind in ("plan", "schedule",
                                                                                              "notes")),
}
KNOWN_KINDS = {"plan", "section", "elevation", "schedule", "detail", "site", "survey", "notes"}


def trade_of(entry: dict) -> str:
    t = " ".join(str(entry.get(k) or "") for k in ("title", "shows", "drawing_number")).lower()
    if re.search(SERVICES, t):
        return "services"
    if re.search(STRUCTURE, t):
        return "structure"
    if entry.get("kind") in ("site", "survey") or re.search(SITE, t):
        return "site"
    return "arch"


def routed(refs, entries: dict[str, dict]) -> dict[str, set[str]]:
    """Which sheets each call gets."""
    out = {name: set() for name in SPLIT_FOCUS}
    for ref in refs:
        e = entries.get(ref)
        for name in SPLIT_FOCUS:
            if e is None or e.get("kind") not in KNOWN_KINDS or ROUTE[name](e.get("kind"), trade_of(e)):
                out[name].add(ref)
    return out


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def evaluate(expr: str) -> float | None:
    """Arithmetic only: numbers, + - * /, brackets, unary minus. None if anything else."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError
    try:
        return ev(ast.parse(str(expr).replace("×", "*").replace("x", "*"), mode="eval"))
    except (ValueError, SyntaxError, ZeroDivisionError, TypeError, RecursionError):
        return None


def rev_key(rev) -> tuple:
    """Revision order: none < numbers < letters (A < B .. < Z < AA); 'P2' style keeps its digits."""
    r = str(rev or "").strip().upper().removeprefix("REV").strip(" .")
    if not r:
        return (0, 0, "")
    if r.isdigit():
        return (1, int(r), "")
    m = re.fullmatch(r"([A-Z]+)(\d*)", r)
    return (2, len(m.group(1)), m.group(1) + m.group(2).zfill(4)) if m else (1, 0, r)


def latest(fs: dict[str, dict]) -> tuple[dict[str, dict], dict[str, str]]:
    """Only the latest revision of each drawing number. Returns (kept sheets, {dropped ref: ref that replaces it})."""
    best: dict[str, str] = {}
    for ref, f in fs.items():
        no = re.sub(r"\s+", " ", str(f.get("drawing_number") or "")).strip().upper()
        if not no:
            continue
        if no not in best or rev_key(f.get("revision")) > rev_key(fs[best[no]].get("revision")):
            best[no] = ref
    dropped = {}
    for ref, f in fs.items():
        no = re.sub(r"\s+", " ", str(f.get("drawing_number") or "")).strip().upper()
        if no and best[no] != ref:
            dropped[ref] = best[no]
    return {r: f for r, f in fs.items() if r not in dropped}, dropped


def notes_of(body: str) -> list[str]:
    """The sheet's printed notes and labels, as the transcript quotes them (its Notes and Tags and labels sections).
    Change notes ("side extension", "to be removed and infilled") carry work that no dimension shows."""
    out = []
    for name in NOTE_SECTIONS:
        m = re.search(rf"^## {re.escape(name)}\s*$(.*?)(?=^## |\Z)", body, re.M | re.S)
        for line in (m.group(1).splitlines() if m else []):
            line = line.strip()
            if line.startswith("- ") and len(line) > 3:
                out.append(line[2:].strip())
    return out[:NOTES_MAX]


DIM_VIEW = re.compile(r"^\*\*(v\w+)\b")
TILES = re.compile(r"\s*\((?:r\d+c\d+(?:,\s*)?)+\)")


def dimension_lines(body: str) -> list[dict]:
    """W1.116: the transcript's Dimensions section as written, {view, text} per line, tile refs cut. Its words say
    what a figure runs along ("27706, the fence run"); the JSON dimension does not. Read by the site dimensions
    check (measurement/coverage.py F); `trim` keeps it out of the prompt."""
    m = re.search(r"^## Dimensions\s*$(.*?)(?=^## |^```|\Z)", body, re.M | re.S)
    out, view = [], None
    for line in (m.group(1).splitlines() if m else []):
        line = line.strip()
        h = DIM_VIEW.match(line)
        if h:
            view = h.group(1)
        elif line.startswith("- ") and len(line) > 3:
            out.append({"view": view, "text": TILES.sub("", line[2:]).strip()})
    return out


def sheets(out: Path, all_revisions: bool = False) -> dict[str, dict]:
    res = {}
    for p in sorted((out / "transcripts").glob("*.md")):
        body = split(p.read_text(encoding="utf-8"))[1]
        f = facts(body)
        if f is not None:
            n = notes_of(body)
            if n:
                f["notes"] = n
            d = dimension_lines(body)
            if d:
                f["dimension_lines"] = d
            res[p.stem] = f
    return res if all_revisions else latest(res)[0]


def figures_on(f: dict) -> set[str]:
    return set(re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d])", json.dumps(f).replace(",", " ")))


def storey_key_problem(qid, ref: str, s: str, specs: dict) -> str | None:
    """A ref to a ground keyed by storey (a picture wall run: WR-P002:ff, WR-P002:gf) that names no such key: the
    send-back names every valid key, so the fix turn can copy one (W1.101, K36). None when `s` has no storey keys."""
    keys = sorted(str(k) for k in specs if "/" not in str(k) and str(k).startswith(s + ":"))
    if not keys:
        return None
    return (f"{qid}: cites {ref}, which is no key: {s} is keyed by storey; cite the one for this quantity's storey, "
            f"exactly as written: {', '.join(keys)}")


def check(house: dict, facts_by_sheet: dict[str, dict], specs: dict[str, dict] | None = None) -> dict:
    specs = specs or {}
    dims = {s: {d.get("id"): d for d in f.get("dimensions") or [] if isinstance(d, dict)}
            for s, f in facts_by_sheet.items()}
    figs = {s: figures_on(f) for s, f in facts_by_sheet.items()}
    assumed = set()                    # every figure in an assumption's value: 300, 2.5, "2400 x 2100"
    for a in house.get("assumptions") or []:
        if isinstance(a, dict) and isinstance(a.get("value"), (int, float, str)):
            assumed |= {n.rstrip("0").rstrip(".") if "." in n else n for n in figures_on({"v": a["value"]})}
    every = set().union(*figs.values(), *(figures_on(v) for v in specs.values())) if figs else set()
    assumption_ids = {a.get("id") for a in house.get("assumptions") or [] if isinstance(a, dict)}
    probs, ungrounded, uncited = [], [], []
    ids = [q.get("id") for q in house.get("quantities") or [] if isinstance(q, dict)]
    if len(ids) != len(set(ids)):
        probs.append("quantity ids used twice")
    for q in house.get("quantities") or []:
        if not isinstance(q, dict):
            continue
        q["value"] = evaluate(q.get("expr", ""))
        if q["value"] is None:
            probs.append(f"{q.get('id')}: expression does not compute: {q.get('expr')}")
            continue
        cited = set()
        for r in q.get("refs") or []:
            if str(r) in specs:                                # a whole ground key: WR-P002:ff (W1.101)
                cited |= figures_on(specs[str(r)])
                continue
            s, _, rest = str(r).partition(":")
            if s in assumption_ids:
                continue
            if s in specs:                                     # a work item from the written documents
                cited |= figures_on(specs[s])
                continue
            if s not in facts_by_sheet:
                probs.append(storey_key_problem(q.get("id"), str(r), s, specs)
                             or f"{q.get('id')}: cites unknown sheet {s}")
                continue
            cited |= figs[s]
            if re.fullmatch(r"d\d+", rest) and rest not in dims[s]:
                probs.append(f"{q.get('id')}: {s} has no dimension {rest}")
        for n in re.findall(r"(?<![\d.])\d{3,}(?:\.\d+)?", str(q.get("expr"))):
            if n in cited or n in assumed or n in ("1000", "1000000"):
                continue
            (uncited if n in every else ungrounded).append(f"{q.get('id')}:{n}")
    return {"problems": probs, "ungrounded": ungrounded, "uncited": uncited}


def spec_items(out: Path) -> dict[str, dict]:
    """The written documents' work items (specs.json), by id; empty if the digest has not run."""
    p = out / "specs.json"
    if not p.exists():
        return {}
    keep = ("id", "page", "section", "item", "spec", "kind", "basis", "applies_to")
    return {it["id"]: {k: it.get(k) for k in keep} for it in json.loads(p.read_text(encoding="utf-8"))["items"]}


def symbol_counts(out: Path) -> dict[str, dict]:
    """Symbol counts per services sheet (symbols/<ref>.json), keyed SYM-<ref>; empty if not counted."""
    res = {}
    for p in sorted((out / "symbols").glob("*.json")) if (out / "symbols").exists() else []:
        o = json.loads(p.read_text(encoding="utf-8"))
        res[f"SYM-{p.stem}"] = {k: o.get(k) for k in ("legend", "rooms", "totals", "unsure")}
    return res


def merge(parts: dict[str, dict]) -> dict:
    """One house from the focused parts: lists joined; a quantity or element id used twice gets its part's prefix."""
    house = {k: [] for k in ("storeys", "build_ups", "elements", "quantities", "checks", "questions", "assumptions")}
    seen = {"elements": set(), "quantities": set(), "storeys": set(), "build_ups": set(), "assumptions": set()}
    for name, part in parts.items():
        for k in house:
            for x in part.get(k) or []:
                if not isinstance(x, dict):
                    continue
                if k in seen and x.get("id") is not None:
                    if x["id"] in seen[k]:
                        if k in ("storeys", "build_ups"):
                            continue                         # the first part's storey or build-up stands
                        x["id"] = f"{name}_{x['id']}"
                    seen[k].add(x["id"])
                house[k].append(x)
    return house


def scrap_entries(out: Path) -> dict[str, dict]:
    p = out / "scrapbook.json"
    if not p.exists():
        return {}
    return {e.get("ref"): e for e in json.loads(p.read_text(encoding="utf-8")).get("entries") or []}


def trim(fs: dict[str, dict]) -> dict[str, dict]:
    """P120: the sheet facts without what the house does not use (code, no model; a copy, the input is kept for the
    checks). No tile positions; no empty fields; a dimension's text dropped when it is just its mm; no revision
    tables; a note or spec printed on many sheets kept on the first, the later sheets name it (notes_same_as)."""
    def walk(o):
        if isinstance(o, list):
            return [walk(v) for v in o]
        if not isinstance(o, dict):
            return o
        d = {k: walk(v) for k, v in o.items() if k not in ("tile", "tiles", "dimension_lines")
             and v not in (None, [], "", {})}
        if "mm" in d and str(d.get("text", "")).replace(",", "").strip() == str(d["mm"]):
            d.pop("text")
        return d
    res, seen = {}, {}
    for ref, f in fs.items():
        f = walk(f)
        if "tables" in f:
            f["tables"] = [t for t in f["tables"]
                           if not re.search(r"revision|amendment|issue", str(t.get("title", "")), re.I)]
        for k in ("notes", "specs"):
            keep, same = [], set()
            for it in f.get(k, []):
                key = json.dumps({a: b for a, b in it.items() if a not in ("id", "view")} if isinstance(it, dict) else it,
                                 sort_keys=True)
                if key in seen:
                    same.add(seen[key])
                    continue
                seen[key] = ref
                keep.append(it)
            if k in f:
                f[k] = keep
            if same:
                f[f"{k}_same_as"] = sorted(same)
        res[ref] = {k: v for k, v in f.items() if v not in ([], None)}
    return res


VOCAB_RE = re.compile(r"\{VOCAB(?::(v\d+))?\}")      # house v5: {VOCAB} (vocabulary v1); v6: {VOCAB:v2}


def vocab_text(version: str = "v1", call: str = "int") -> str:
    """The fixed quantity names (extract/house_vocab.<version>.json) as one house call reads them. Ids marked
    "call": "env" (v3: external walls and their openings) go to the envelope call, the rest to the interiors call.
    v2 carries its own wording (finish-code families, fixed wall types); v1 keeps the house v5 wording."""
    v = json.loads((Path(__file__).with_name(f"house_vocab.{version}.json")).read_text(encoding="utf-8"))
    ids = [x for x in v["ids"] if x.get("call", "int") == call]
    if not ids:
        return ""
    rows = "\n".join(f"- {x['id']} ({x['unit']}{', optional' if x.get('optional') else ''}): {x['what']}"
                     for x in ids)
    if call != "int":
        return v["prompt_" + call] + rows + "\n\n"
    if v.get("prompt"):
        return v["prompt"] + rows + "\n\n"
    return ("FIXED NAMES. These quantities have the same ids on every job, so the take-off is measured the same way "
            "each time. Give each of them, with exactly these ids, for every storey that has rooms ({st} = the storey "
            "id in lower case: gf, ff, sf; {t} = the wall type as material and thickness, letters and digits only: "
            "block100, stud70). Parts of one family never overlap: wet and dry, room groups, wall types add up to the "
            "whole. A part with nothing in it is 0 (expr \"0\"), unless it says optional. Do not give the same thing "
            "again under another id (no totals or other splits of these); other quantities keep ids of your own.\n"
            + rows + "\n\n")


def build(out: Path, call, jobs: int = 4, split: bool = False, trimmed: bool = True,
          prompt: Path | None = None) -> dict:
    from concurrent.futures import ThreadPoolExecutor
    fs, superseded = latest(sheets(out, all_revisions=True))
    focus = SPLIT_FOCUS if split else FOCUS
    route = routed(fs, scrap_entries(out)) if split else {n: set(fs) for n in focus}
    shown = trim(fs) if trimmed else fs
    sp = spec_items(out)
    specs = "\n\nSPECS:\n" + json.dumps(list(sp.values()), separators=(",", ":"))
    sym = symbol_counts(out)
    symbols = ("\n\nSYMBOLS (counted room by room from each services sheet's legend; cite as SYM-P335):\n" +
               json.dumps(sym, separators=(",", ":"))) if sym else ""
    from extract.roomsize import for_house
    rs = for_house(out)
    rooms = ("\n\nROOM SIZES (scaled off the plan by its checked scale bar, basis 'scaled': Claude traced each walled "
             "room's outline, code measured it; use one only for a room with no printed dimensions, a printed figure "
             "always wins; give a quantity that uses one basis 'scaled'; cite as RS-P003). Each sheet's 'sum' is "
             "added up by code: the sized rooms' total area and perimeter, how many room labels the sheet has, and "
             "the rooms not sized. Measure every storey whole: floor area per storey = the sum plus printed figures "
             "for the rooms not sized; wall lining area = perimeter times storey height; cite the sum as "
             "RS-P003-SUM; any room still without a size is a question naming it, never a storey left out. A room "
             "with confidence 'presumed, check' is a small odd room: use its size, say 'presumed' in the basis, and "
             "add one question listing those rooms and their presumed sizes; 'rough, about 15%' needs no question):\n" +
             json.dumps(rs, separators=(",", ":"))) if rs else ""
    sp = (sp | sym | rs | {r["id"]: r for v in rs.values() for r in v["rooms"]}   # a room's own id grounds too
          | {v["sum"]["id"]: v["sum"] for v in rs.values() if "sum" in v})
    from extract.footprint import for_house as outlines_for_house
    ol = outlines_for_house(out)
    outlines = ("\n\nOUTLINES (each floor plan's building outline measured by code from its own CAD wall layers, basis "
                "'vector': footprint_m2_gross is the area inside the outer face, girth_m_gross the outer face length, "
                "openings included; courtyard walls not included. Use them to measure every storey whole and to "
                "check storey totals: floor area inside the walls = footprint less girth times the external wall "
                "thickness from its build-up; external wall girth per storey. A printed figure wins where it covers "
                "the whole storey; where storey totals from rooms fall short of the outline, measure the storey "
                "from the outline and say so. Cite as OL-P003):\n" + json.dumps(ol, separators=(",", ":"))) if ol else ""
    sp = sp | ol
    head = (prompt or PROMPT).read_text(encoding="utf-8")

    def body_for(name: str) -> str:
        b = "\n\n".join(f"SHEET {s}:\n{json.dumps(f, separators=(',', ':'))}" for s, f in shown.items()
                         if s in route[name])
        return b + specs + (symbols if name == "ext" or not split else "") + (rooms if name == "int" or not split else "") + (outlines if name != "ext" or not split else "")
    bodies = {name: body_for(name) for name in focus}

    def one(item):
        name, text_of = item
        which = "env" if name in ("env", "shell") else name
        text, cost, secs = call(VOCAB_RE.sub(lambda m: vocab_text(m.group(1) or "v1", which),
                                             head.replace("{FOCUS}", text_of))
                                + "\n\nSHEETS:\n\n" + bodies[name])
        return name, first_json(text) or {}, cost, secs
    parts, cost, secs = {}, 0.0, 0.0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for name, part, c, sec in ex.map(one, focus.items()):
            parts[name], cost, secs = part, cost + c, max(secs, sec)
    (out / "house.parts.json").write_text(json.dumps(parts) + "\n", encoding="utf-8")   # kept if a check fails
    house = merge(parts)
    res = check(house, fs, sp)
    vm = VOCAB_RE.search(head)
    if vm:                                     # house v5/v6: which fixed names the house left out (questions, W1.34)
        from extract.measures import _load, check as vocab_check
        res["vocab"] = vocab_check(house, _load(Path(__file__).with_name(f"house_vocab.{vm.group(1) or 'v1'}.json")))
    house["_meta"] = {"schema": "house.v1",
                      "prompt_sha256": hashlib.sha256((prompt or PROMPT).read_bytes()).hexdigest(),
                      "cost_usd": round(cost, 4), "seconds": round(secs), "sheets": sorted(fs),
                      "superseded": superseded,
                      "split": split, "trimmed": trimmed,
                      "calls": {n: {"sheets": len(route[n]), "chars": len(bodies[n])} for n in focus}, **res}
    return house


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.house", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=15.0)
    ap.add_argument("--split", action="store_true", help="four calls, each with only its sheets (P120; measured worse)")
    ap.add_argument("--no-trim", action="store_true", help="every sheet's facts as transcribed (house v4 as built)")
    ap.add_argument("--prompt", type=Path, help="another house prompt version (house.v5.md: the fixed vocabulary; house.v6.md: "
                    "vocabulary v2, finish codes and fixed wall types)")
    a = ap.parse_args(argv)
    h = build(a.out, claude_call(a.model, a.budget, 3600), split=a.split, trimmed=not a.no_trim, prompt=a.prompt)
    (a.out / "house.json").write_text(json.dumps(h, indent=1) + "\n", encoding="utf-8")
    m = h["_meta"]
    print(f"{len(h.get('elements') or [])} elements, {len(h.get('quantities') or [])} quantities, "
          f"{len(h.get('checks') or [])} checks, {len(h.get('questions') or [])} questions; "
          f"{len(m['problems'])} problems, {len(m['ungrounded'])} numbers printed nowhere, "
          f"{len(m['uncited'])} printed on a sheet not cited; ${m['cost_usd']:.2f}, {m['seconds']} s")
    for p in m["problems"][:15]:
        print("  " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
