"""Step 5d (W1.34): each roof plan's outline from its own CAD roof layers, so the house never takes a roof as a share.

For every roof plan of the proposed building (scrapbook kind plan, take-off yes or maybe, a title with "roof" that
is not a services sheet): the layers named for the roof (a layer name with "roof"), else the ones the layer reader
(`extract/layermeaning.py`, one cached model call a sheet) calls `roof`; code (`extract/outline.py`) draws them,
closes small gaps, floods the outside in and measures the roof plan's outer edge: area (m2, plan, overhangs
included) and edge length (m). A sheet without layers, without a scale or with a jagged shape gives a question,
never a figure.

The house gets the sound figures (cite RP-<ref>, basis 'vector'): the roof parts of a building add up to its roof
plan; a pitched part's plan is the roof plan less the flat parts measured from printed dimensions. Where the roof
lines do not close, the external wall line drawn on the roof plan is measured instead (`outline` wall_line, W1.122):
the eaves overhang lies outside it, so the parts over it add up to more (`measurement/roof.py` frame checks).

    python -m extract.roofplan OUT [--refs P021 ...] [--model opus]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FOLDER = "roofplans"
MIN_LAYERS = 3
ROOF_TITLE = re.compile(r"roof", re.I)
NOT_ROOF_PLAN = re.compile(r"electric|services|lighting|power|drain|mechanical|plumbing|existing|structur|section|"
                           r"elevation|detail", re.I)
ROOF_LAYER = re.compile(r"roof", re.I)
NOT_ROOF_LAYER = re.compile(r"light|text|annot|dim|hatch|title", re.I)
EAVES_LAYER = re.compile(r"ext\w*[ _-]*wall|wall[ _-]*ext", re.I)   # the wall line drawn on a roof plan, under its eaves
# W1.122 (K54): the wall line is not the roof's edge. The old note said "add no overhang to it" and the house forced
# its roof parts to the wall line's area, leaving out the eaves overhang (F-012: 184.7 m2 plan both runs).
WALL_LINE_NOTE = ("the external wall line on the roof plan (the roof lines did not close), not the roof's edge: the "
                  "eaves overhang lies outside it. The roof parts over it add up to this area plus the overhang band "
                  "(edge_m x the overhang an eaves detail, section or the roof plan prints; not printed: a question). "
                  "edge_m is the wall line's length: on it each roof edge is eaves (gutter, fascia) or verge")


def sheet_refs(out: Path) -> list[dict]:
    """Roof plans of the proposed building."""
    entries = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    return [e for e in entries if e.get("drawing") and e.get("kind") == "plan"
            and str(e.get("takeoff")).lower() in ("yes", "maybe")
            and ROOF_TITLE.search(e.get("title") or "") and not NOT_ROOF_PLAN.search(e.get("title") or "")]


def roof_layers(names: list[str]) -> list[str]:
    """Layers named for the roof (not its lights, text or hatching)."""
    return sorted(n for n in names if ROOF_LAYER.search(n) and not NOT_ROOF_LAYER.search(n))


def sheet(out: Path, entry: dict, model: str = "opus") -> dict:
    from extract import layermeaning, outline              # the PDF library: only here, so the house needs none
    from extract.roomsize import job_dir_of
    from extract.vectors import NO_LAYER, segments_by_layer
    ref = entry["ref"]
    pages = {p["ref"]: p for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]}
    pinfo = pages[ref]
    pdf, page = job_dir_of(out) / pinfo["file"], pinfo["page"]
    res = {"sheet": ref, "title": entry.get("title") or ""}
    segs, _ = segments_by_layer(pdf, page)
    named = [k for k in segs if k != NO_LAYER]
    if len(named) < MIN_LAYERS:
        return res | {"question": f"{ref}: no CAD layers to measure the roof outline from ({len(named)} named)"}
    lays, how = roof_layers(named), "layer name"
    if not lays:
        lm = layermeaning.meaning(pdf, page, out / FOLDER / ref, model)
        if lm.get("error"):
            return res | {"question": f"{ref}: layers not read ({lm['error']})"}
        lays, how = sorted(k for k, v in (lm.get("layers") or {}).items() if v.get("kind") == "roof"), "layer reader"
    if not lays:
        return res | {"question": f"{ref}: no roof layer among {len(named)} layers"}
    m = outline.measure(pdf, page, lays)
    if m.get("question") or m.get("doubt") or not m.get("area_m2"):     # roof lines open: try the wall line on it
        eaves = sorted(n for n in named if EAVES_LAYER.search(n))
        m2 = outline.measure(pdf, page, eaves) if eaves else {}
        if m2.get("area_m2") and not m2.get("question") and not m2.get("doubt"):
            m, lays, how = m2, eaves, "external wall line on the roof plan (eaves outline)"
    res |= {"layers": lays, "layers_by": how, **{k: m[k] for k in ("scale", "girth_m", "area_m2", "shape_ratio",
                                                                    "doubt") if k in m}}
    if m.get("question"):
        res["question"] = f"{ref}: {m['question']}"
    elif m.get("doubt") or not m.get("area_m2"):
        res["question"] = f"{ref}: roof outline not measured ({m.get('doubt') or m.get('why') or 'no shape'})"
    return res


def run(out: Path, refs: list[str] | None = None, model: str = "opus") -> list[dict]:
    d = out / FOLDER
    d.mkdir(parents=True, exist_ok=True)
    done = []
    for e in sheet_refs(out):
        if refs and e["ref"] not in refs:
            continue
        r = sheet(out, e, model)
        (d / f"{e['ref']}.json").write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
        done.append(r)
    return done


def for_house(out: Path) -> dict[str, dict]:
    """Sound roof outlines per sheet, keyed RP-<ref> (empty if the step has not run or found none). No PDF library."""
    d = Path(out) / FOLDER
    res = {}
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        o = json.loads(p.read_text(encoding="utf-8"))
        if o.get("area_m2") and not o.get("question"):
            eaves = "eaves" in str(o.get("layers_by"))
            res[f"RP-{o['sheet']}"] = {"basis": "vector", "sheet_title": o.get("title"),
                                        "roof_plan_m2": o["area_m2"], "edge_m": o.get("girth_m"),
                                        "outline": "wall_line" if eaves else "roof_edge",
                                        "note": (WALL_LINE_NOTE if eaves else
                                                 "outer edge of the roof lines, plan, overhangs included")}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.roofplan", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--refs", nargs="*")
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    for r in run(a.out, a.refs, a.model):
        print(r["sheet"], r.get("area_m2"), r.get("girth_m"), r.get("layers"), r.get("question") or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
