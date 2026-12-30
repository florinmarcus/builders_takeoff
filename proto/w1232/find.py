"""Scratch (W1.232): what the finders found of the walls round the rooms, and pictures with ids for the AI.

    python proto/w1232/find.py CONFIG.json OUT_DIR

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

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "proto" / "w1228")]
from measure import MM, displayed, text_lines

from bim.reader.candidates import Drawing, style_profile
from bim.reader.finders import FINDERS
from bim.reader.habits import REGISTRY, run_seam
from bim.reader.job.room_names import Text
from bim.reader.job.scale_check import drawing_scale
from bim.reader.not_supported import NotSupported, check
from bim.reader.sheet_pixels import read_pixels
from bim.reader.sheet_vectors import read_vectors

LONG_M = 2.0                    # a hatched strip shorter than this is left to the trace
TILE = (96.0, 74.0)             # paper mm in one picture
STEP = (78.0, 58.0)
PX_MM = 15
SHADES = ((0.9, 0.2, 0.7), (0.1, 0.6, 0.9), (1, 0.6, 0.1))


def main(config: Path, out: Path) -> None:
    cfg = json.loads(config.read_text())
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
    new = json.loads(Path(cfg["new_walls"]).read_text())["walls"]
    lines = [t for t in text_lines(page) if all(lo <= v <= hi for v, lo, hi in zip(
        t["box"], (x0, y0, x0, y0), (x1, y1, x1, y1), strict=True))]
    got = {"scale": scale, "scale_how": how, "scale_looked_mm": looked, "candidates": len(found), "strips": strips, "texts": lines,
           "new_walls": [w["id"] for w in new.values() if not w["existing"]]}
    (out / "found.json").write_text(json.dumps(got, indent=1))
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


def page_texts(plan: str, n: int = 0) -> list[Text]:
    """The page's text lines with their places, and the font, height and colour each is written in."""
    page = pymupdf.open(plan)[n]
    m = page.rotation_matrix
    out = []
    for block in page.get_text("dict")["blocks"]:
        for ln in block.get("lines", []):
            text = "".join(s["text"] for s in ln["spans"]).strip()
            if text:
                r = pymupdf.Rect(ln["bbox"]) * m
                r.normalize()
                most = max(ln["spans"], key=lambda s: len(s["text"].strip()))
                way = pymupdf.Point(ln["dir"]) * pymupdf.Matrix(m.a, m.b, m.c, m.d, 0, 0)
                out.append(Text(text, (r.x0 * MM, r.y0 * MM, r.x1 * MM, r.y1 * MM), (
                    most["font"], round(most["size"] * 2) / 2, most["color"]), abs(way.y) > abs(way.x)))
    return out


def around(a, b) -> list:
    """The four corners round two faces, whichever way each runs."""
    same = (a[1][0] - a[0][0]) * (b[1][0] - b[0][0]) + (a[1][1] - a[0][1]) * (b[1][1] - b[0][1]) >= 0
    return [a[0], a[1], *((b[1], b[0]) if same else b)]


def tiles(plan: Path, box, tags, dest: Path, prefix="plan", drawings=(), shades=(), places=(), page: int = 0) -> None:
    """The plan in overlapping pictures, a faint blue grid every 10 mm of paper with its numbers, ids in purple. `shades`:
    areas filled so the drawing shows through; `places`: ids in a yellow box; `page`: which page of the PDF, from 0."""
    page = pymupdf.open(plan)[page]
    un = page.derotation_matrix
    # one shape for all that is drawn together (W1.387): each time a page is written to, the whole of it is read through first
    filled = page.new_shape()
    for pts, colour in shades:
        filled.draw_polyline([pymupdf.Point(p[0] / MM, p[1] / MM) * un for p in pts])
        filled.finish(color=colour, fill=colour, width=0.4, fill_opacity=0.3, closePath=True)
    filled.commit()
    for (x, y), t in [*tags, *places]:                        # one each: a shape writes its words over all its boxes, and two ids may overlap
        p, tag = pymupdf.Point(x / MM, y / MM), page.new_shape()
        tag.draw_rect(pymupdf.Rect(p.x - 2, p.y - 9, p.x + 6.5 * len(t), p.y + 3) * un)
        tag.finish(color=(0.6, 0, 0.6), fill=(1, 0.95, 0.2) if ((x, y), t) in places else (1, 1, 1), width=0.6)
        tag.insert_text(p * un, t, fontsize=9, color=(0.6, 0, 0.6), rotate=page.rotation, fontname="hebo")
        tag.commit()
    lined = page.new_shape()
    for pts, colour in drawings:
        lined.draw_polyline([pymupdf.Point(p[0] / MM, p[1] / MM) * un for p in pts])
        lined.finish(color=colour, width=1.2, closePath=False)
    lined.commit()
    x0, y0, x1, y1 = box
    sheet = page.get_displaylist()                            # W1.387: read once, not again for every picture
    r, y = 0, y0
    while y < y1 - 10:
        c, x = 0, x0
        while x < x1 - 10:
            z = PX_MM * MM
            pm = sheet.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=pymupdf.Rect(
                x / MM, y / MM, (x + TILE[0]) / MM, (y + TILE[1]) / MM), alpha=False)
            pg = pymupdf.open().new_page(width=pm.width + 60, height=pm.height + 24)
            pg.insert_image(pymupdf.Rect(60, 24, 60 + pm.width, 24 + pm.height), pixmap=pm)
            for g in range(math.ceil(x / 10), math.floor((x + TILE[0]) / 10) + 1):
                u = 60 + (g * 10 - x) * PX_MM
                pg.draw_line((u, 24), (u, 24 + pm.height), color=(0.55, 0.75, 1), width=0.7)
                pg.insert_text((u - 14, 17), str(g * 100), fontsize=13)
            for g in range(math.ceil(y / 10), math.floor((y + TILE[1]) / 10) + 1):
                v = 24 + (g * 10 - y) * PX_MM
                pg.draw_line((60, v), (60 + pm.width, v), color=(0.55, 0.75, 1), width=0.7)
                pg.insert_text((8, v + 5), str(g * 100), fontsize=13)
            pg.get_pixmap(dpi=72).save(dest / f"{prefix}_r{r}_c{c}.png")
            c, x = c + 1, x + STEP[0]
        r, y = r + 1, y + STEP[1]


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
