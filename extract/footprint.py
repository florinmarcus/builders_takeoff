"""Step 5c (W1.34): each floor plan's gross footprint and outer girth from its own CAD wall layers.

For every floor plan of the proposed building (the same sheets as room sizes, step 5b) that carries CAD layers:
the layer reader (`extract/layermeaning.py`, one cached model call a sheet) says which layers are walls and which
are openings; code (`extract/outline.py`) draws them, closes door and window gaps, floods the outside in and
measures the building's outer face: footprint (m2, gross) and girth (m, gross of openings). A sheet without layers,
without a scale, or whose shape is jagged (the outside got in) gives a question, never a figure.

The house gets the sound figures (cite OL-<ref>, basis 'vector') to measure each storey whole: the floor inside
the walls is the footprint less the external wall band (girth times the wall thickness from its build-up).

    python -m extract.footprint OUT [--refs P003 ...] [--model opus]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from extract import layermeaning, outline
from extract.roomsize import job_dir_of, sheet_refs
from extract.vectors import NO_LAYER, segments_by_layer

FOLDER = "footprints"
MIN_LAYERS = 3                       # fewer named layers: a picture or a flattened export, nothing to read
WALL_KINDS = ("wall_external", "wall_internal", "structure")
OPENING_KINDS = ("opening",)


def sheet(out: Path, entry: dict, model: str = "opus") -> dict:
    ref = entry["ref"]
    pages = {p["ref"]: p for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]}
    pinfo = pages[ref]
    pdf, page = job_dir_of(out) / pinfo["file"], pinfo["page"]
    res = {"sheet": ref, "title": entry.get("title") or ""}
    segs, _ = segments_by_layer(pdf, page)
    named = [k for k in segs if k != NO_LAYER]
    if len(named) < MIN_LAYERS:
        return res | {"question": f"{ref}: no CAD layers to measure the outline from ({len(named)} named)"}
    lm = layermeaning.meaning(pdf, page, out / FOLDER / ref, model)
    if lm.get("error"):
        return res | {"question": f"{ref}: layers not read ({lm['error']})"}
    kinds = lm.get("layers") or {}
    walls = sorted(k for k, v in kinds.items() if v.get("kind") in WALL_KINDS)
    openings = sorted(k for k, v in kinds.items() if v.get("kind") in OPENING_KINDS)
    if not walls:
        return res | {"question": f"{ref}: no wall layer among {len(kinds)} layers"}
    m = outline.measure(pdf, page, walls, openings)
    res |= {"walls": walls, "openings": openings, **{k: m[k] for k in ("scale", "girth_m", "area_m2",
                                                                       "shape_ratio", "note", "doubt") if k in m}}
    if m.get("question"):
        res["question"] = f"{ref}: {m['question']}"
    elif m.get("doubt") or not m.get("area_m2"):
        res["question"] = f"{ref}: outline not measured ({m.get('doubt') or m.get('why') or 'no shape'})"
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
    """Sound outlines per sheet, keyed OL-<ref> (empty if the step has not run or found none)."""
    d = out / FOLDER
    res = {}
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        o = json.loads(p.read_text(encoding="utf-8"))
        if o.get("area_m2") and not o.get("question"):
            res[f"OL-{o['sheet']}"] = {"basis": "vector", "sheet_title": o.get("title"),
                                        "footprint_m2_gross": o["area_m2"], "girth_m_gross": o["girth_m"],
                                        "note": o.get("note")}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.footprint", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--refs", nargs="*")
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    for r in run(a.out, a.refs, a.model):
        print(r["sheet"], r.get("area_m2"), r.get("girth_m"), r.get("question") or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
