"""The first step of a floor's reading, a process of its own: what the finders found of the walls round the rooms, and pictures with ids for the AI
(design: architecture/design/model-calls.md, "The floor's reading").

    python -m bim.reader.floor.find CONFIG.json OUT_DIR          # from the repo's own folder

CONFIG: {"plan": pdf, "ceilings": pdf, "new_walls": W1.228's answers.json, "new_measured": its measured.json, ...}.
"scale", where the sheet does not say, or says it for another paper: the plan's own scale. "scale_id": which of the printed scales is the plan's (S1 ...).
"scale_sure": true: the drawing's dimensions or bar speak against that answer, and the person stays with it.
Paper mm on the sheet as displayed: x right, y down. The new walls are W1.228's, found and held there.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pymupdf

from bim.reader.candidates import Drawing, style_profile
from bim.reader.finders import FINDERS
from bim.reader.floor.pictures import around, tiles
from bim.reader.floor.texts import displayed, text_lines
from bim.reader.habits import REGISTRY, run_seam
from bim.reader.job.scale_check import drawing_scale
from bim.reader.not_supported import NotSupported, check
from bim.reader.sheet_pixels import read_pixels
from bim.reader.sheet_vectors import read_vectors

LONG_M = 2.0                    # a hatched strip shorter than this is left to the trace
SHADES = ((0.9, 0.2, 0.7), (0.1, 0.6, 0.9), (1, 0.6, 0.1))


def main(config: Path, out: Path) -> None:
    cfg = json.loads(config.read_text(encoding="utf-8"))
    plan = Path(cfg["plan"])
    try:                                                      # W1.312: before anything is written, measured or asked of the AI
        check(plan, 0, cfg["plan_box_mm"])
    except NotSupported as e:
        raise SystemExit(f"Stopped, nothing measured. {e}") from e
    out.mkdir(parents=True, exist_ok=True)
    page = pymupdf.open(plan)[0]
    show, vec = displayed(page), read_vectors(plan, 0)
    got = drawing_scale(plan, 0, tuple(cfg["plan_box_mm"]), cfg.get("scale"), cfg.get("scale_id"), sure=cfg.get("scale_sure") is True)
    scale, how, looked = got.scale, got.how, got.looked
    if scale is None:
        raise SystemExit(f"Stopped, nothing measured. {how}")
    k = scale / 1000
    d = Drawing(vec, scale, style_profile(vec, scale), read_pixels(plan))
    d, _, _ = run_seam("A", d, d, REGISTRY)
    found = [c for f in FINDERS for c in f.find(d)]
    for seam in "BC":
        d, found, _ = run_seam(seam, d, found, REGISTRY)
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    strips = []
    for c in found:
        a, b = [tuple(show(p) for p in f) for f in (c.face_a, c.face_b)]
        t = math.dist(a[0], a[1]) and abs((a[1][0] - a[0][0]) * (b[0][1] - a[0][1]) - (a[1][1] - a[0][1]) * (
            b[0][0] - a[0][0])) / math.dist(*a)
        inside = all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in (*a, *b))
        if c.finder != "fill" and inside and math.dist(*a) * k >= LONG_M and t * k >= 0.1:
            strips.append({"id": f"H{len(strips) + 1}", "finder": c.finder, "finder_id": c.id, "face_a": a, "face_b": b})
    new = json.loads(Path(cfg["new_walls"]).read_text(encoding="utf-8"))["walls"]
    lines = [t for t in text_lines(page) if all(lo <= v <= hi for v, lo, hi in zip(
        t["box"], (x0, y0, x0, y0), (x1, y1, x1, y1), strict=True))]
    got = {"scale": scale, "scale_how": how, "scale_looked_mm": looked, "candidates": len(found), "strips": strips, "texts": lines,
           "new_walls": [w["id"] for w in new.values() if not w["existing"]]}
    (out / "found.json").write_text(json.dumps(got, indent=1), encoding="utf-8")
    pics = out / "pictures"
    pics.mkdir(exist_ok=True)
    tags = [(((s["face_a"][0][0] + s["face_b"][1][0]) / 2, (s["face_a"][0][1] + s["face_b"][1][1]) / 2), s["id"])
            for s in strips]
    tiles(plan, cfg["plan_box_mm"], tags, pics)
    # W1.242: the same tiles, each strip shaded from end to end, so its reach is seen; colours in turn, as leaves lie close
    seen = out / "pictures1"
    seen.mkdir(exist_ok=True)
    tiles(plan, cfg["plan_box_mm"], tags, seen, shades=[(around(s["face_a"], s["face_b"]), SHADES[i % len(SHADES)])
                                                       for i, s in enumerate(strips)])
    pymupdf.open(cfg["ceilings"])[0].get_pixmap(dpi=200).save(pics / "ceilings.png")
    print(f"scale {how}; {len(found)} candidates; strips {[s['id'] for s in strips]}; {len(lines)} texts")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
