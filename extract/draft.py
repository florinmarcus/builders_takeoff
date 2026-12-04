"""ADR 0028 step 7: the take-off drafted from the house and the written documents; quantities computed in code.

Four writers (claude -p, no tools) run in parallel, one per group of work sections, each with the same inputs:
house.json (storeys, build-ups, elements, quantities with values), specs.json (work items from the documents) and
the sheet list. Each line's quantity is an expression over house quantity ids (q:id); code computes it. Lines whose
expression does not compute keep a null quantity and say so.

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

from extract.house import evaluate
from extract.llm import claude_call, first_json

PROMPT = Path(__file__).with_name("prompts") / "draft.v4.md"
STYLES = {      # how a builder writes take-offs: a firm setting, chosen per firm, never learnt from the job scored
    "composite": "Composite lines, about 150 to 250 lines for a large house. One line per build-up type named on "
                 "the drawings or in the documents (each external wall type above DPC and below DPC, each internal "
                 "wall type and thickness, each floor, roof, ceiling and wall lining type), its description giving "
                 "the whole build-up (layers, thicknesses, finish), measured once in m2: never a line per layer. "
                 "Extra-over items to a build-up are their own lines (moisture resistant or ply backer board in wet "
                 "areas and kitchens, UFH boards, sloping areas). Sundries grouped: lintels by length band (up to "
                 "1.0 m, 1.1 to 1.6 m, over 1.6 m), dress around openings per element, one E.O. line for "
                 "carpentry ancillaries (wall plates, hangers, noggins), one item for fixings, adhesives and "
                 "sealants. Groundworks: site strip, excavate to formation, disposal, hardcore and cap-off layers, "
                 "foundations per structure. Services as points, each a count: light points, switches, sockets, "
                 "TV/phone/data points, hot, cold, foul and gas points, boiler and manifold as one item. Systems "
                 "not fully designed (alarms with CCTV, fire and smoke alarms, solar PV, radiators and towel rails, "
                 "window coverings, built-in storage, ecology items) as provisional sums with the basis in the "
                 "description (count x allowance). Windows and doors: one line per system or supplier, plus one "
                 "per door type that differs. Preliminaries include building control fees and CDM, a contingency "
                 "and scaffold including roof work.",
    "materials": "Material lines as an estimator buys them, labour included in each line. One line per material "
                 "and size: blocks by strength and size, bricks per thousand, sand, cement and plasticiser, "
                 "lintels by length, timbers by section and grade, boards by type and thickness, tiles with eaves "
                 "and tile-and-a-half counts, battens by length, gutter and pipe lengths with brackets, outlets, "
                 "stop ends and clips, copper and waste pipe by diameter with tees, elbows, couplings, clips and "
                 "valves, sanitary items split (pan, cistern, seat, basin, pedestal, taps, waste, trap), electrical "
                 "accessories by type with cable by size, nails and screws by box. Lump sums and prime cost sums "
                 "for specialist work.",
    "none": "No firm preference given: follow the general advice below.",
}
REVIEW = Path(__file__).with_name("prompts") / "review.v1.md"
GROUPS = [
    "A Preliminaries and general conditions (including A54 provisional sums and contingency), B Complete buildings "
    "and fire safety, C Existing site: demolition, alteration, clearance, D Groundwork, E In situ and precast "
    "concrete (foundations, slabs, beam and block floors)",
    "F Masonry (walls, accessories, lintels, DPC, cavity work, stone dressings, scaffold for masonry), G Structural "
    "and carcassing (steel, timber floors and joists, roof carpentry), H Cladding and covering (roof tiling, slating, "
    "lead, zinc, fascia and soffit), J Waterproofing (flat roofs, tanking)",
    "K Linings, sheathing, dry partitioning, floor build-ups (insulation, membranes, screeds), L Windows, doors, "
    "stairs, rooflights, balconies, M Surface finishes (screeds, plaster, tiling, flooring, carpet, painting), "
    "N Furniture, equipment, sanitary fittings, kitchens, P Building fabric sundries (insulation, fire stopping, "
    "skirtings, architraves, window boards, service trenches)",
    "Q Paving, planting, fencing, gates, landscaping, R Disposal systems (rainwater, foul, below ground drainage), "
    "S Piped supply (hot and cold water, gas), T Heating (boilers, underfloor heating, radiators, controls), "
    "U Ventilation, V Electrical (lighting, power, data, distribution, incoming supply), W Communications and "
    "security (alarms, CCTV, fire alarms), X Transport (lifts), Z Building fabric reference (joinery, fixings, "
    "sealants)",
]


def house_brief(h: dict) -> dict:
    qs = [{"id": q.get("id"), "what": q.get("what"), "unit": q.get("unit"),
           "value": round(q["value"], 3) if isinstance(q.get("value"), (int, float)) else None,
           "storey": q.get("storey"), "build_up": q.get("build_up")} for q in h.get("quantities") or []]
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


def build(out: Path, call, jobs: int = 4, style: str = "none") -> dict:
    h = json.loads((out / "house.json").read_text(encoding="utf-8"))
    specs = json.loads((out / "specs.json").read_text(encoding="utf-8"))["items"]
    scrap = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    sheet_list = [{"ref": e["ref"], "kind": e.get("kind"), "title": e.get("title"), "shows": e.get("shows")}
                  for e in scrap if e.get("drawing")]
    spec_brief = [{k: it.get(k) for k in ("id", "section", "item", "spec", "kind", "basis", "applies_to")}
                  for it in specs]
    inputs = ("\n\nHOUSE:\n" + json.dumps(house_brief(h), separators=(",", ":")) +
              "\n\nSPECS:\n" + json.dumps(spec_brief, separators=(",", ":")) +
              "\n\nSHEETS:\n" + json.dumps(sheet_list, separators=(",", ":")))
    head = PROMPT.read_text(encoding="utf-8").replace("{STYLE}", STYLES[style])
    values = {q.get("id"): q.get("value") for q in h.get("quantities") or []
              if isinstance(q.get("value"), (int, float))}

    def one(group):
        text, cost, secs = call(head.replace("{GROUP}", group) + inputs)
        return (first_json(text) or {}).get("lines") or [], cost
    lines, cost = [], 0.0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for got, c in ex.map(one, GROUPS):
            lines += [ln for ln in got if isinstance(ln, dict) and ln.get("description")]
            cost += c
    for ln in lines:
        ln["quantity"] = compute(ln.get("qty"), values)
    return {"schema": "draft.v1", "style": style, "prompt_sha256": hashlib.sha256(PROMPT.read_bytes()).hexdigest(),
            "lines": lines, "cost_usd": round(cost, 4),
            "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}


def gaps(draft: dict, h: dict, specs: list[dict]) -> dict:
    """What no draft line uses: house quantity ids and written-document work items (code, not a model)."""
    used, cited = set(), set()
    for ln in draft["lines"]:
        used |= set(re.findall(r"q:([A-Za-z0-9_]+)", str(ln.get("qty"))))
        cited |= {str(r).split(":")[-1] if str(r).startswith("house:") else str(r) for r in ln.get("refs") or []}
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
    for ln in added:
        ln["quantity"], ln["review"] = compute(ln.get("qty"), values), True
    lines = [ln for ln in draft["lines"] if not ln.get("review")] + added
    return draft | {"lines": lines, "review_added": len(added), "review_cost_usd": round(cost, 4),
                    "review_prompt_sha256": hashlib.sha256(REVIEW.read_bytes()).hexdigest(),
                    "no_quantity": sum(1 for ln in lines if ln["quantity"] is None)}


def write_csv(lines: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "description", "quantity", "unit"])
        for ln in lines:                          # an unmeasured line is written as 1 item (scorers drop blanks);
            q = ln.get("quantity")                    # draft.json keeps quantity null for it
            w.writerow([ln.get("section") or "", ln["description"], 1 if q is None else round(q, 2),
                        "item" if q is None else (ln.get("unit") or "")])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.draft", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--run", type=Path, required=True, help="run folder; the take-off goes to RUN/JOB/plain/")
    ap.add_argument("--job", default="F-012")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--style", choices=sorted(STYLES), default="none", help="how this firm writes take-offs")
    ap.add_argument("--review", action="store_true", help="then one pass that adds lines for work nothing covers")
    ap.add_argument("--review-only", action="store_true", help="review the saved draft.json, do not redraft")
    a = ap.parse_args(argv)
    call = claude_call(a.model, a.budget, 3600)
    d = (json.loads((a.out / "draft.json").read_text(encoding="utf-8")) if a.review_only
         else build(a.out, call, style=a.style))
    if a.review or a.review_only:
        d = review(a.out, d, call)
        print(f"review added {d['review_added']} lines, ${d['review_cost_usd']:.2f}")
    (a.out / "draft.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
    write_csv(d["lines"], a.run / a.job / "plain" / "takeoff.csv")
    print(f"{len(d['lines'])} lines, {d['no_quantity']} without a quantity, ${d['cost_usd']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
