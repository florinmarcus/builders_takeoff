"""ADR 0028 step 7: the take-off drafted from the house and the written documents; quantities computed in code.

Measured to NRM 1, the procedure (ADR 0030). Four writers (claude -p, no tools) run in parallel, one per group of
NRM 1 elements, each with the rule cards for its codes and the same inputs:
house.json (storeys, build-ups, elements, quantities with values), specs.json (work items from the documents) and
the sheet list. Each line's quantity is an expression over house quantity ids (q:id); code computes it. Lines whose
expression does not compute keep a null quantity and say so.

When the house carries the fixed vocabulary (extract/house_vocab.v1.json, W1.34), code measures the finishes and
internal walls itself (extract/measures.py) and the writers (draft v9) cite those measures instead of house ids:
the same house then gives the same quantities on every draft. External walls (2.5) and wall finishes (3.1) are net
of openings (ADR 0050): such a line carries its gross and each opening in 'working', and RUN/F-xxx/plain/gross.json
lists them for the second score view (evals/gross_view.py).

    python -m extract.draft OUT_DIR --run RUN_DIR [--model opus] [--review / --review-only]   # writes RUN_DIR/F-xxx/plain/takeoff.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract import keyed as KD
from extract import measures as M
from extract.house import evaluate
from extract.llm import cached, claude_call, first_json

PROMPT = Path(__file__).with_name("prompts") / "draft.v5.md"
PROMPT_MEASURED = Path(__file__).with_name("prompts") / "draft.v9.md"    # when the house has the vocabulary
PROMPT_KEYED = "draft.v11.md"            # code writes every measured line, the writer only words (extract/keyed.py)
PROMPT_NODES = "draft.v12.md"            # v11 on the job key set: one line per dictionary node instance (ADR 0055)
PROMPT_V13 = "draft.v13.md"              # one line per key set entry at its line_at, from house v8 (ADR 0057)
CARDS = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "nrm1-rules.v1.json"
REVIEW = Path(__file__).with_name("prompts") / "review.v2.md"
GROUPS = [      # NRM 1 group elements per writer (ADR 0030): (description, code prefixes)
    ("0 Facilitating works, 1 Substructure, 7 Work to existing buildings, 8 External works (site preparation, "
     "paving, landscaping, fencing and walls, drainage, external services), 9 Main contractor's preliminaries, "
     "13 Risk allowances (contingency, general provisional sums)", ("0.", "1.", "7.", "8.", "9", "13")),
    ("2.1 Frame, 2.2 Upper floors, 2.3 Roof (structure, coverings, drainage, rooflights), 2.4 Stairs and ramps, "
     "2.5 External walls", ("2.1.", "2.2.", "2.3.", "2.4.", "2.5.")),
    ("2.6 Windows and external doors, 2.7 Internal walls and partitions, 2.8 Internal doors, 3 Internal finishes "
     "(walls, floors, ceilings), 4 Fittings, furnishings and equipment", ("2.6.", "2.7.", "2.8.", "3.", "4.")),
    ("5 Services (sanitary, disposal, water, heat source, heating, ventilation, electrical, fuel, lifts, fire and "
     "lightning, communications and security, specialist, builder's work)", ("5.",)),
]
KEEP = ("code", "element", "unit", "measure", "deduct", "include", "exclude", "split_by")


def cards_for(prefixes: tuple[str, ...]) -> list[dict]:
    """The rule cards whose code falls under these prefixes ("9" and "13" match those codes exactly)."""
    cards = json.loads(CARDS.read_text(encoding="utf-8"))["cards"]
    return [{k: c.get(k) for k in KEEP} for c in cards
            if any(c["code"] == p or (p.endswith(".") and c["code"].startswith(p)) for p in prefixes)]


def house_brief(h: dict, hide: set[str] | None = None) -> dict:
    """The house as the writer sees it; quantity ids in `hide` (the vocabulary, shown as MEASURES) left out."""
    hide = hide or set()
    qs = [{"id": q.get("id"), "what": q.get("what"), "unit": q.get("unit"),
           "value": round(q["value"], 3) if isinstance(q.get("value"), (int, float)) else None,
           "storey": q.get("storey"), "build_up": q.get("build_up")} for q in h.get("quantities") or []
          if q.get("id") not in hide]
    return {k: h.get(k) for k in ("storeys", "build_ups", "elements", "assumptions")} | {"quantities": qs}


def compute(qty, values: dict[str, float]) -> float | None:
    if qty is None:
        return None
    if isinstance(qty, (int, float)):
        return float(qty)
    expr, missing = str(qty), []

    def sub(m):
        v = values.get(m.group(1))
        if v is None:
            missing.append(m.group(1))
            return "0"
        return repr(v)
    e = re.sub(r"q:([A-Za-z0-9_]+)", sub, expr)
    return None if missing else evaluate(e)


def in_group(code: str, prefixes: tuple[str, ...]) -> bool:
    return any(code == p or (p.endswith(".") and code.startswith(p)) for p in prefixes)


def build(out: Path, call, jobs: int = 4, prompt: Path | None = None) -> dict:
    if prompt is not None and Path(prompt).name in (PROMPT_KEYED, PROMPT_NODES):
        return build_keyed(out, call, jobs, Path(prompt))
    h = json.loads((out / "house.json").read_text(encoding="utf-8"))
    vc = M.check(h)
    ms = M.measures(h) if vc["vocab_ids"] else {}
    prompt = prompt or (PROMPT_MEASURED if ms else PROMPT)
    specs = json.loads((out / "specs.json").read_text(encoding="utf-8"))["items"]
    scrap = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    sheet_list = [{"ref": e["ref"], "kind": e.get("kind"), "title": e.get("title"), "shows": e.get("shows")}
                  for e in scrap if e.get("drawing")]
    spec_brief = [{k: it.get(k) for k in ("id", "section", "item", "spec", "kind", "basis", "applies_to")}
                  for it in specs]
    inputs = ("\n\nHOUSE:\n" + json.dumps(house_brief(h, set(vc["vocab_ids"]) if ms else None),
                                           separators=(",", ":")) +
              "\n\nSPECS:\n" + json.dumps(spec_brief, separators=(",", ":")) +
              "\n\nSHEETS:\n" + json.dumps(sheet_list, separators=(",", ":")))
    head = prompt.read_text(encoding="utf-8")
    values = {q.get("id"): q.get("value") for q in h.get("quantities") or []
              if isinstance(q.get("value"), (int, float))}

    def one(group):
        name, prefixes = group
        mine = [m for m in M.brief(ms) if in_group(m["code"], prefixes)]
        text, cost, secs = call(head.replace("{GROUP}", name) + inputs +
                                ("\n\nMEASURES:\n" + json.dumps(mine, separators=(",", ":")) if mine else "") +
                                "\n\nCARDS:\n" + json.dumps(cards_for(prefixes), separators=(",", ":")))
        got = first_json(text) or {}
        skip = got.get("skip") if isinstance(got.get("skip"), list) else []
        return got.get("lines") or [], skip, cost
    lines, skip, cost = [], [], 0.0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for got, sk, c in ex.map(one, GROUPS):
            lines += [ln for ln in got if isinstance(ln, dict) and ln.get("description")]
            skip += sk
            cost += c
    for ln in lines:
        if not ln.get("measures"):
            ln["quantity"] = compute(ln.get("qty"), values)
    report = None
    if ms:          # only the measures some writer here was given (a one-group run leaves the others alone)
        given = {k: m for k, m in ms.items() if any(in_group(m["code"], g[1]) for g in GROUPS)}
        lines, report = M.apply(lines, given, skip)
        report |= {"vocab_missing": vc["missing"], "values": M.brief(ms)}
        report["problems"] += M.inside(lines, h, given, report["skipped"])
    keyed(lines, report)
    return {"schema": "draft.v2", "method": "NRM 1", "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(),
            "lines": lines, "cost_usd": round(cost, 4), **({"measures": report} if report else {}),
            "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}


def build_keyed(out: Path, call, jobs: int = 4, prompt: Path | None = None) -> dict:
    """Draft v11: code writes one line per measure (quantity, cells, key); the writers give words, extra items over
    those areas, and lines for other work from house ids only. Then the key check and the NRM card coverage."""
    prompt = prompt if prompt and prompt.exists() else Path(__file__).with_name("prompts") / Path(prompt or PROMPT_KEYED).name
    h = json.loads((out / "house.json").read_text(encoding="utf-8"))
    vc = M.check(h)
    ms = M.measures(h) if vc["vocab_ids"] else {}
    v12 = prompt.name == PROMPT_NODES
    if v12:
        from extract import nodes as NO
        ks = NO.freeze(out, NO.keyset(h, ms, job=out.name))     # the scan: built once after the house, then frozen
        code = KD.ks_lines(ks, ms)
    else:
        code = KD.code_lines(ms)
    specs = json.loads((out / "specs.json").read_text(encoding="utf-8"))["items"]
    scrap = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    sheet_list = [{"ref": e["ref"], "kind": e.get("kind"), "title": e.get("title"), "shows": e.get("shows")}
                  for e in scrap if e.get("drawing")]
    spec_brief = [{k: it.get(k) for k in ("id", "section", "item", "spec", "kind", "basis", "applies_to")}
                  for it in specs]
    inputs = ("\n\nHOUSE:\n" + json.dumps(house_brief(h, set(vc["vocab_ids"]) if ms else None), separators=(",", ":")) +
              "\n\nSPECS:\n" + json.dumps(spec_brief, separators=(",", ":")) +
              "\n\nSHEETS:\n" + json.dumps(sheet_list, separators=(",", ":")))
    head = prompt.read_text(encoding="utf-8")

    def one(group):
        name, prefixes = group
        mine = [ln for ln in KD.brief(code) if in_group(ln["section"].split(" ")[0], prefixes)]
        if v12:
            nl = {ln["line_id"]: ln["node"] for ln in code}
            mine = [b | {"node": nl[b["line_id"]]} for b in mine]
            gaps = [{"node": n["id"], "what": n["what"], "outcome": n["outcome"], "why": n.get("reason")}
                    for n in ks["nodes"] if n["outcome"] != "measured" and in_group(n["element"], prefixes)]
        text, cost, _ = call(head.replace("{GROUP}", name) + inputs +
                             ("\n\nCODE LINES:\n" + json.dumps(mine, separators=(",", ":")) if mine else "") +
                             ("\n\nNOT ON THIS JOB / QUESTIONS:\n" + json.dumps(gaps, separators=(",", ":"))
                              if v12 and gaps else "") +
                             "\n\nCARDS:\n" + json.dumps(cards_for(prefixes), separators=(",", ":")))
        got = first_json(text) or {}
        pick = lambda k: [x for x in got.get(k) or [] if isinstance(x, dict)]
        return {k: pick(k) for k in ("words", "extra", "lines", "join", "questions")}, cost
    got, cost = {k: [] for k in ("words", "extra", "lines", "join", "questions")}, 0.0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for g, c in ex.map(one, GROUPS):
            got, cost = {k: got[k] + g[k] for k in got}, cost + c
    if v12:
        lines, probs = KD.merge_ks(code, got, h, ms, ks)
        report = {"problems": probs, "vocab_missing": vc["missing"], "values": M.brief(ms),
                  "unworded": [ln["line_id"] for ln in lines if ln.get("code_line") and not ln.get("worded")]}
        return {"schema": "draft.v4", "method": "NRM 1", "keyed": True, "keyset": True,
                "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(), "lines": lines,
                "questions": got["questions"], "cost_usd": round(cost, 4), "measures": report,
                "key_check": KD.check_ks(lines, ks), "coverage": KD.coverage(h, ms, lines),
                "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}
    words, extra, others = got["words"], got["extra"], got["lines"]
    lines, probs = KD.merge(code, words, extra, others, h, ms)
    report = {"problems": probs, "vocab_missing": vc["missing"], "values": M.brief(ms),
              "unworded": [ln["line_id"] for ln in lines if ln.get("code_line") and not ln.get("worded")]}
    return {"schema": "draft.v3", "method": "NRM 1", "keyed": True,
            "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(), "lines": lines,
            "cost_usd": round(cost, 4), "measures": report, "key_check": KD.check(lines, ms),
            "coverage": KD.coverage(h, ms, lines), "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}


def _sheets(out: Path) -> list[dict]:
    """The drawing sheets: the scrapbook when there is one, else the page list of the scan."""
    sb = out / "scrapbook.json"
    if sb.exists():
        return [{"ref": e["ref"], "kind": e.get("kind"), "title": e.get("title"), "shows": e.get("shows")}
                for e in json.loads(sb.read_text(encoding="utf-8"))["entries"] if e.get("drawing")]
    pp = out / "pages.json"
    if not pp.exists():
        return []
    return [{"ref": p["ref"], "file": p.get("file"), "page": p.get("page")}
            for p in json.loads(pp.read_text(encoding="utf-8"))["pages"] if p.get("drawing")]


def _code_group(code: str, prefixes: tuple[str, ...]) -> bool:
    """'2.3.2', '2.3' (an other node's group) or '9' against writer prefixes ('2.3.', '9')."""
    return any(code == p or (code + ".").startswith(p) for p in prefixes) if code else False


class HouseIncomplete(Exception):
    """The house gave no quantity in whole NRM groups the key set lists measured work in."""
    def __init__(self, missing: list[dict]):
        self.missing = missing
        super().__init__("house misses whole groups: " + ", ".join(f"{m['group']} ({m['entries']} entries)"
                                                                     for m in missing))


def build_v13(out: Path, call, ks_path: Path, house_path: Path, dic_path: Path, jobs: int = 4,
              prompt: Path | None = None, allow_lost: tuple[str, ...] = ()) -> dict:
    """Draft v13 (ADR 0057, dictionary/stages/4-draft.md): code writes one line per key set entry at its node's
    line_at, with a total row on top where it splits, quantities from the house v8 output; item lines for other,
    provisional and option entries. The writers give words, joins and questions only. Then the draft checks."""
    from extract import keyset as KS
    prompt = prompt if prompt and prompt.exists() else Path(__file__).with_name("prompts") / PROMPT_V13
    ks = json.loads(ks_path.read_text(encoding="utf-8"))
    house = json.loads(house_path.read_text(encoding="utf-8"))
    dic = json.loads(dic_path.read_text(encoding="utf-8"))
    nodes = KS.dict_nodes(dic)
    missing = [m for m in KD.groups_missing(ks, house, nodes) if m["group"] not in allow_lost]
    if missing:                   # a whole group lost is a broken house, not a draft: refuse before any writer call
        raise HouseIncomplete(missing)
    lines, kq = KD.v13_lines(ks, house, nodes)
    sp = out / "specs.json"
    specs = json.loads(sp.read_text(encoding="utf-8"))["items"] if sp.exists() else []
    spec_brief = [{k: it.get(k) for k in ("id", "section", "item", "spec", "kind", "basis", "applies_to")}
                  for it in specs]
    inputs = ("\n\nBUILDINGS:\n" + json.dumps(ks.get("buildings") or [], separators=(",", ":")) +
              "\n\nSPECS:\n" + json.dumps(spec_brief, separators=(",", ":")) +
              "\n\nSHEETS:\n" + json.dumps(_sheets(out), separators=(",", ":")))
    head = prompt.read_text(encoding="utf-8")
    keep = ("line_id", "node", "what", "type_status", "type_codes", "type_label", "flags", "unit", "quantity",
            "total_value", "level", "key", "questions", "basis")

    def one(group):
        name, prefixes = group
        mine = [{k: ln.get(k) for k in keep if ln.get(k) not in (None, [], {}, "")} | {"section": ln["section"]}
                for ln in lines if _code_group(ln["section"].split(" ")[0], prefixes)]
        if not mine:
            return {"words": [], "join": [], "questions": []}, 0.0
        text, cost, _ = call(head.replace("{GROUP}", name) + inputs +
                             "\n\nCODE LINES:\n" + json.dumps(mine, separators=(",", ":")) +
                             "\n\nCARDS:\n" + json.dumps(cards_for(prefixes), separators=(",", ":")))
        got = first_json(text) or {}
        pick = lambda k: [x for x in got.get(k) or [] if isinstance(x, dict)]
        return {k: pick(k) for k in ("words", "join", "questions")}, cost
    got, cost = {"words": [], "join": [], "questions": []}, 0.0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for g, c in ex.map(one, GROUPS):
            got, cost = {k: got[k] + g[k] for k in got}, cost + c
    missed = [ln["line_id"] for ln in lines if not any(_code_group(ln["section"].split(" ")[0], p) for _, p in GROUPS)]
    probs = KD.v13_words(lines, got["words"])
    lines, jp = KD.v13_join(lines, got["join"])
    hq = [{"entry": q.get("entry"), "kind": q.get("kind"), "q": q.get("text"), "by": q.get("by") or "house"}
          for q in house.get("questions") or []]
    return {"schema": "draft.v5", "method": "NRM 1", "keyset": True, "v13": True, "keyed": True,
            "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(),
            "inputs": {"keyset": str(ks_path), "keyset_output": (ks.get("hashes") or {}).get("output"),
                       "house": str(house_path), "house_sha256": hashlib.sha256(house_path.read_bytes()).hexdigest(),
                       "dictionary": dic_path.name},
            "lines": lines, "questions": kq + hq + [q | {"by": "writer"} for q in got["questions"]],
            "cost_usd": round(cost, 4), "problems": probs + jp + [f"no writer group for {i}" for i in missed],
            "key_check": KD.check_v13(lines, ks, house, nodes, allow_lost),
            "lost_groups_allowed": [m for m in KD.groups_missing(ks, house, nodes) if m["group"] in allow_lost],
            "no_quantity": no_quantity(lines)}


def no_quantity(lines: list[dict]) -> int:
    """Lines without a quantity; a total row is not one: its parts carry the quantity."""
    return sum(1 for ln in lines if ln.get("quantity") is None and not ln.get("total"))


def keyed(lines: list[dict], report: dict | None) -> list[dict]:
    """The key from draft to score (ADR 0052): cells, layer and line_id on every line, from the measures' values."""
    values = {v["key"]: v["value"] for v in (report or {}).get("values") or []}
    return M.annotate(lines, values)


def gaps(draft: dict, h: dict, specs: list[dict]) -> dict:
    """What no draft line uses: house quantity ids and written-document work items (code, not a model)."""
    used, cited = set(), set()
    for ln in draft["lines"]:
        used |= set(re.findall(r"q:([A-Za-z0-9_]+)", str(ln.get("qty"))))
        cited |= {str(r).split(":")[-1] if str(r).startswith("house:") else str(r) for r in ln.get("refs") or []}
    if draft.get("measures"):                  # the vocabulary went in as measures: every one is used or skipped
        used |= set(M.check(h)["vocab_ids"])
    qs = [q for q in house_brief(h)["quantities"] if q["id"] not in used and q["id"] not in cited]
    sp = [{k: it.get(k) for k in ("id", "section", "item", "spec", "kind")} for it in specs
          if it["id"] not in cited and it.get("kind") != "by_others"]
    return {"quantities": qs, "specs": sp}


def review(out: Path, draft: dict, call) -> dict:
    """One pass that only adds lines for work no draft line covers; the added lines are marked review: true."""
    h = json.loads((out / "house.json").read_text(encoding="utf-8"))
    specs = json.loads((out / "specs.json").read_text(encoding="utf-8"))["items"]
    g = gaps(draft, h, specs)
    rows = [{k: ln.get(k) for k in ("section", "description", "unit", "qty")} for ln in draft["lines"]]
    text, cost, _ = call(REVIEW.read_text(encoding="utf-8") +
                         "\n\nDRAFT:\n" + json.dumps(rows, separators=(",", ":")) +
                         "\n\nUNUSED QUANTITIES:\n" + json.dumps(g["quantities"], separators=(",", ":")) +
                         "\n\nUNCITED SPECS:\n" + json.dumps(g["specs"], separators=(",", ":")) +
                         "\n\nELEMENTS:\n" + json.dumps(h.get("elements") or [], separators=(",", ":")))
    values = {q.get("id"): q.get("value") for q in h.get("quantities") or []
              if isinstance(q.get("value"), (int, float))}
    added = [ln for ln in (first_json(text) or {}).get("lines") or [] if isinstance(ln, dict) and ln.get("description")]
    if draft.get("keyed"):                     # v11: review lines from house ids only, keyed; then check again
        ms = M.measures(h) if M.check(h)["vocab_ids"] else {}
        fed = KD.fed_ids(ms)
        if draft.get("keyset"):
            from extract import nodes as NO
            ks = json.loads((out / "keyset.json").read_text(encoding="utf-8"))
            fed |= {t.split(":", 1)[1] for t in NO.instances(ks) if t.startswith("q:")}
            taken = set(NO.instances(ks))
            for ln in added:
                if set(re.findall(r"([qe]:[A-Za-z0-9_.-]+)", str(ln.get("qty") or ""))) & taken:
                    ln["qty"], ln["problem"] = None, "refused: already a code line"
        added = [KD.house_line(ln, h, fed) | {"review": True} for ln in added]
        if draft.get("keyset"):
            for ln in added:
                ln["node"] = NO.other_node(ln.get("section"))
        lines = [ln for ln in draft["lines"] if not ln.get("review")] + added
        if draft.get("keyset"):
            return draft | {"lines": lines, "review_added": len(added), "review_cost_usd": round(cost, 4),
                            "review_prompt_sha256": hashlib.sha256(REVIEW.read_bytes()).hexdigest(),
                            "key_check": KD.check_ks(lines, ks), "coverage": KD.coverage(h, ms, lines),
                            "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}
        return draft | {"lines": lines, "review_added": len(added), "review_cost_usd": round(cost, 4),
                        "review_prompt_sha256": hashlib.sha256(REVIEW.read_bytes()).hexdigest(),
                        "key_check": KD.check(lines, ms), "coverage": KD.coverage(h, ms, lines),
                        "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}
    for ln in added:
        ln["quantity"], ln["review"] = compute(ln.get("qty"), values), True
    if draft.get("measures"):                  # a review line over an area a measure already holds (ADR 0052)
        draft["measures"]["problems"] = draft["measures"].get("problems", []) + M.inside(
            added, h, M.measures(h), draft["measures"].get("skipped"))
    lines = [ln for ln in draft["lines"] if not ln.get("review")] + added
    return draft | {"lines": lines, "review_added": len(added), "review_cost_usd": round(cost, 4),
                    "review_prompt_sha256": hashlib.sha256(REVIEW.read_bytes()).hexdigest(),
                    "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}


CSV_COLUMNS = ["section", "description", "quantity", "unit", "line_id", "measures", "layer", "node"]  # the old 4 first
V13_COLUMNS = ["entry", "building", "storey", "room", "type_status", "flags"]   # draft v13 adds the key set levels


def cells_text(cells: dict[str, float]) -> str:
    """'ceiling_dry.ff=201.44; ceiling_dry.sf=14.39': each cell the line measures, with its value (evals reads it)."""
    return "; ".join(f"{k}={round(v, 3):g}" for k, v in cells.items())


def write_csv(lines: list[dict], path: Path) -> None:
    """takeoff.csv: the 4 columns every reader knows, then the key (ADR 0052): line_id, measures (cells with values),
    layer, and the job key set node (draft v12, ADR 0055; '+' between the nodes of a joined line). A line without a
    key leaves measures and layer empty; a draft before v12 leaves node empty."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if any(ln.get("entry") for ln in lines):
        return write_csv_v13(lines, path)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        for ln in lines:                          # an unmeasured line is written as 1 item (scorers drop blanks);
            q = ln.get("quantity")                    # draft.json keeps quantity null for it
            w.writerow([ln.get("section") or "", ln["description"], 1 if q is None else round(q, 2),
                        "item" if q is None else (ln.get("unit") or ""), ln.get("line_id") or "",
                        cells_text(ln.get("cells") or {}), ln.get("layer") or "",
                        "+".join(ln.get("nodes") or ([ln["node"]] if ln.get("node") else []))])


def write_csv_v13(lines: list[dict], path: Path) -> None:
    """Draft v13: the v12 columns, then entry (joined: '+'), building, storey, room, type status and flags. A total
    row is words only (no quantity: readers skip it); a line with no quantity is written as 1 item, as before."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS + V13_COLUMNS)
        for ln in lines:
            node = "+".join(ln.get("nodes") or ([ln["node"]] if ln.get("node") else []))
            if ln.get("total"):
                w.writerow([ln.get("section") or "", f"{ln['description']}: {ln['total_value']:g} {ln.get('unit') or ''}".rstrip(),
                            "", "", ln["line_id"], "", ln.get("layer") or "", node, ln["entry"], "", "", "", "", ""])
                continue
            q, k = ln.get("quantity"), ln.get("key") or {}
            parts = ln.get("parts") or []
            pk = lambda f: "+".join(sorted({str((p.get("key") or {}).get(f)) for p in parts if (p.get("key") or {}).get(f)}))
            w.writerow([ln.get("section") or "", ln["description"], 1 if q is None else round(q, 2),
                        "item" if q is None and ln.get("unit") != "week" else (ln.get("unit") or ""),
                        ln.get("line_id") or "", cells_text(ln.get("cells") or {}), ln.get("layer") or "", node,
                        "+".join(ln.get("entries") or [ln["entry"]]),
                        pk("building") if parts else k.get("building") or "",
                        pk("storey") if parts else k.get("storey") or "",
                        pk("room") if parts else k.get("room") or "",
                        ln.get("type_status") or "", "+".join(ln.get("flags") or [])])


def write_gross(lines: list[dict], path: Path) -> int:
    """Lines measured net of openings (ADR 0050): their gross and working, for the second score view, beside
    takeoff.csv. Written even when empty, so the view knows the draft had none."""
    rows = [{"section": ln.get("section") or "", "description": ln["description"], "net": ln.get("quantity"),
             "gross": ln["gross"], "unit": ln.get("unit"), "working": ln.get("working")}
            for ln in lines if ln.get("gross") is not None]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": "gross.v1", "lines": rows}, indent=1) + "\n", encoding="utf-8")
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.draft", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--run", type=Path, required=True, help="run folder; the take-off goes to RUN/JOB/plain/")
    ap.add_argument("--job", default="F-012")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--cache", type=Path, help="answer cache folder: a rerun with the same prompts asks no model "
                    "(never for a rung's repeat runs)")
    ap.add_argument("--review", action="store_true", help="then one pass that adds lines for work nothing covers")
    ap.add_argument("--review-only", action="store_true", help="review the saved draft.json, do not redraft")
    ap.add_argument("--prompt", type=Path, help="another draft prompt version to try (default: v5, or v7 when the "
                    "house has the fixed vocabulary)")
    ap.add_argument("--keyset", type=Path, help="draft v13: the frozen keyset.json")
    ap.add_argument("--house", type=Path, help="draft v13: the house v8 house.json")
    ap.add_argument("--dictionary", type=Path, help="draft v13: the data dictionary (default dictionary.v2.json)")
    ap.add_argument("--allow-lost", action="append", default=[], metavar="GROUP",
                    help="draft v13: draft anyway when the house measured nothing in this NRM group (recorded)")
    a = ap.parse_args(argv)
    call = cached(claude_call(a.model, a.budget, 3600), a.model, a.cache)   # cache: opt-in, W1.34
    if a.prompt and a.prompt.name == PROMPT_V13:
        return main_v13(a, call)
    d = (json.loads((a.out / "draft.json").read_text(encoding="utf-8")) if a.review_only
         else build(a.out, call, prompt=a.prompt))
    if a.review or a.review_only:
        d = review(a.out, d, call)
        print(f"review added {d['review_added']} lines, ${d['review_cost_usd']:.2f}")
    if not d.get("keyed"):
        keyed(d["lines"], d.get("measures"))   # review lines too (v11 lines carry their key from code)
    (a.out / "draft.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
    write_csv(d["lines"], a.run / a.job / "plain" / "takeoff.csv")
    write_gross(d["lines"], a.run / a.job / "plain" / "gross.json")
    if d.get("keyed"):
        (a.run / a.job / "plain" / "coverage.json").write_text(json.dumps(d["coverage"], indent=1) + "\n", encoding="utf-8")
        kc = d["key_check"]
        if d.get("keyset"):
            import shutil
            shutil.copy(a.out / "keyset.json", a.run / a.job / "plain" / "keyset.json")
            print(f"key check {'ok' if kc['ok'] else 'FAILED'}: nodes with an outcome {kc['nodes_with_outcome']} of "
                  f"{kc['nodes']} {kc['outcomes']}; lines on a node {kc['lines_on_node']} of {kc['lines']} "
                  f"({kc['lines_on_dictionary_node']} on a dictionary node); keyed {kc['keyed']} of {kc['with_quantity']}; "
                  f"instances unused {len(kc['instances_unused'])}, twice {len(kc['instances_twice'])}")
        else:
            print(f"key check {'ok' if kc['ok'] else 'FAILED'}: {kc['keyed']} of {kc['with_quantity']} lines with a "
                  f"quantity keyed ({kc['measure_lines']} measure, {kc['house_lines']} house); unkeyed {len(kc['unkeyed'])}, "
                  f"measures unused {len(kc['unused_measures'])}; coverage {d['coverage']['summary']}")
    print(f"{len(d['lines'])} lines, {d['no_quantity']} without a quantity, ${d['cost_usd']:.2f}")
    return 0


def main_v13(a, call) -> int:
    """Draft v13: no review pass (the writer adds no lines; the key set holds the work)."""
    from extract import keyset as KS
    if not (a.keyset and a.house):
        raise SystemExit("draft v13 needs --keyset and --house")
    if a.review or a.review_only:
        raise SystemExit("draft v13 has no review pass: the key set lists the work, the writer adds no lines")
    try:
        d = build_v13(a.out, call, a.keyset, a.house, a.dictionary or KS.DICTIONARY, prompt=a.prompt,
                      allow_lost=tuple(g.strip() for x in a.allow_lost for g in x.split(",") if g.strip()))
    except HouseIncomplete as x:
        print(f"draft refused: {x}. Re-run the house; no draft written.", file=sys.stderr)
        return 3
    folder = a.out / "draft13"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "draft.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    plain = a.run / a.job / "plain"
    write_csv(d["lines"], plain / "takeoff.csv")
    import shutil
    shutil.copy(a.keyset, plain / "keyset.json")
    shutil.copy(a.house, plain / "house.json")
    (plain / "questions.json").write_text(json.dumps(d["questions"], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    kc = d["key_check"]
    print(f"key check {'ok' if kc['ok'] else 'FAILED'}: {kc['lines']} lines (+{kc['total_rows']} total rows), "
          f"{kc['with_quantity']} with a quantity ({kc['keyed']} keyed, {kc['with_sources']} with sources), "
          f"{kc['assumed']} assumed, {kc['item_lines']} item, {kc['no_quantity']} no quantity, {kc['to_confirm']} type to confirm; on a node "
          f"{kc['lines_on_node']}; unused {len(kc['unused'])}, twice {len(kc['twice'])}, wrong level "
          f"{len(kc['wrong_level'])}, query disagrees {len(kc['query_disagrees'])}, assumed unflagged "
          f"{len(kc['assumed_unflagged'])}, groups missing {len(kc['groups_missing'])}; {len(d['questions'])} questions; "
          f"writer problems {len(d['problems'])}, ${d['cost_usd']:.2f}")
    return 0 if kc["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
