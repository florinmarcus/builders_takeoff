"""Scratch (W1.228): the finders' coloured strips on one plan, measured by code, and pictures with ids for the AI.

    python proto/w1228/measure.py CONFIG.json OUT_DIR

CONFIG: {"plan": pdf, "plan_page": 1, "sections": pdf, "sections_page": 1, "context": pdf, "context_page": 1}.
Lengths on paper in mm on the sheet as it is displayed: x right, y down.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bim.reader.candidates import (
    Drawing,
    style_profile,
)
from bim.reader.finders import FINDERS
from bim.reader.habits import REGISTRY, run_seam
from bim.reader.job.scale_check import drawing_scale
from bim.reader.sheet_pixels import read_pixels
from bim.reader.sheet_vectors import read_vectors

MM = 25.4 / 72
PX_MM = 20                      # the scan: 20 pixels to a paper mm (2.5 mm on the building at 1:50)
SHOW_PX_MM = 10
JOIN_MM = 0.05                  # strips this close on paper touch
BRIDGE_M = 0.05                 # a break in the paint shorter than this is a line drawn over it, not a gap


def displayed(page):
    """A function from the reader's frame (paper mm, page not turned) to the sheet as displayed (paper mm)."""
    m = page.rotation_matrix

    def f(p):
        q = pymupdf.Point(p[0] / MM, p[1] / MM) * m
        return (q.x * MM, q.y * MM)
    return f


def text_lines(page):
    m = page.rotation_matrix
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if t:
                r = pymupdf.Rect(ln["bbox"]) * m
                r.normalize()
                out.append({"text": t, "box": [r.x0 * MM, r.y0 * MM, r.x1 * MM, r.y1 * MM]})
    return out


def box_of(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def touching(a, b, gap=JOIN_MM):
    return a[0] <= b[2] + gap and b[0] <= a[2] + gap and a[1] <= b[3] + gap and b[1] <= a[3] + gap


def legend_rows(outlines, lines):
    """A row: a coloured strip whose nearest text to the right starts within its height and 25 mm, and the lines under
    it down to the next row. Thickness: the sum of the printed 'NNmm' in the row's text."""
    heads = [ln for ln in lines if re.search(r"wall types?\s+(legend|key)", ln["text"], re.IGNORECASE)]
    if not heads:
        return []
    hx, hy = heads[0]["box"][0], heads[0]["box"][1]
    swatches = {}
    for o in outlines:
        b = o["box"]
        if o["fill"] and len(set(o["fill"])) > 1 and abs(b[0] - hx) < 10 and b[1] > hy:
            s = swatches.setdefault(tuple(o["fill"]), list(b))
            s[1], s[3] = min(s[1], b[1]), max(s[3], b[3])
    rows = []
    right = max((b[2] for b in swatches.values()), default=0)
    column = sorted((ln for ln in lines if right < ln["box"][0] < right + 25 and ln["box"][1] > hy),
                    key=lambda ln: ln["box"][1])
    marks = [i for i, ln in enumerate(column) if " " not in ln["text"]]
    for k, (fill, b) in enumerate(sorted(swatches.items(), key=lambda kv: kv[1][1])):
        mid = (b[1] + b[3]) / 2
        above = [i for i in marks if column[i]["box"][1] <= mid]
        if not above:
            continue
        i = above[-1]
        body = []
        for ln, before in zip(column[i + 1:], column[i:], strict=False):
            if " " not in ln["text"] or ln["box"][1] - before["box"][3] > 3:      # the next mark, or a new paragraph
                break
            body.append(ln["text"])
        parts = [int(n) for n in re.findall(r"(\d+)\s*mm", " ".join(body))]
        rows.append({"id": f"Y{k + 1}", "mark": column[i]["text"], "text": " ".join(body), "fill": list(fill),
                     "box": b, "layers_mm": parts, "thickness_mm": sum(parts) or None})
    return rows


def height_chains(page):
    """The printed vertical dimensions of a sections sheet, those on one line top down: V1 ... Numbers are the
    page's own text."""
    show = displayed(page)
    at = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if re.fullmatch(r"\d{3,4}", t):
                r = pymupdf.Rect(ln["bbox"])
                q = box_of([show((r.x0 * MM, r.y0 * MM)), show((r.x1 * MM, r.y1 * MM))])
                if q[3] - q[1] > q[2] - q[0]:                       # it reads up the sheet: a height
                    at.append((round((q[0] + q[2]) / 2, 1), (q[1] + q[3]) / 2, int(t)))
    chains: list[list] = []
    for x, y, v in sorted(at, key=lambda a: a[1]):
        near = [c for c in chains if abs(c[-1][0] - x) < 0.6 and y - c[-1][1] < 35]
        if near:
            near[0].append((x, y, v))
        else:
            chains.append([(x, y, v)])
    w, h = page.rect.width * MM, page.rect.height * MM
    return [{"id": f"V{k + 1}", "parts_mm_top_down": [v for _, _, v in c],
             "at_percent_of_sheet": [round(100 * c[0][0] / w), round(100 * sum(y for _, y, _ in c) / len(c) / h)]}
            for k, c in enumerate(chains)]


def scan(pix, a, b, fill):
    """The painted stretches between a and b (paper mm) along the strip's middle, in mm from a."""
    n = math.dist(a, b)
    steps = int(n * PX_MM)
    want = [round(c * 255) for c in fill]
    hits = []
    for i in range(steps + 1):
        x = (a[0] + (b[0] - a[0]) * i / steps) * PX_MM
        y = (a[1] + (b[1] - a[1]) * i / steps) * PX_MM
        got = pix.pixel(min(int(x), pix.width - 1), min(int(y), pix.height - 1))
        hits.append(max(abs(p - q) for p, q in zip(got, want, strict=False)) <= 12)
    runs, start = [], None
    for i, h in enumerate([*hits, False]):
        if h and start is None:
            start = i
        if not h and start is not None:
            runs.append([start / PX_MM, i / PX_MM])
            start = None
    return runs


def main(config: Path, out: Path) -> None:
    cfg = json.loads(config.read_text())
    out.mkdir(parents=True, exist_ok=True)
    plan, n = Path(cfg["plan"]), cfg.get("plan_page", 1) - 1
    page = pymupdf.open(plan)[n]
    show = displayed(page)
    vec = read_vectors(plan, n)
    known = drawing_scale(plan, n, cfg.get("plan_box_mm"), cfg.get("scale"), cfg.get("scale_id"), sure=cfg.get("scale_sure") is True)
    scale, how = known.scale, known.how
    if scale is None:
        raise SystemExit(f"Stopped, nothing measured. {how}")
    d = Drawing(vec, scale, style_profile(vec, scale), read_pixels(plan))
    d, _, _ = run_seam("A", d, d, REGISTRY)
    found = [c for f in FINDERS for c in f.find(d)]
    for seam in "BC":
        d, found, _ = run_seam(seam, d, found, REGISTRY)
    fill_of = {o.path: o.fill for o in vec.outlines}
    lines = text_lines(page)
    strips = [{"fill": o.fill, "path": o.path, "box": box_of([show(p) for p in o.corners])} for o in vec.outlines]
    rows = legend_rows(strips, lines)
    by_fill = {tuple(r["fill"]): r for r in rows}
    pix = page.get_pixmap(matrix=pymupdf.Matrix(PX_MM * MM, PX_MM * MM))

    # the finders' candidates in a legend colour; those of one colour lying on each other are one strip
    groups: list[dict] = []
    for c in found:
        fill = next((fill_of[p] for p in c.primitives if fill_of.get(p) in by_fill), None)
        if fill is None or c.finder != "fill":
            continue
        b = box_of([show(p) for p in (*c.face_a, *c.face_b)])
        flat = b[2] - b[0] >= b[3] - b[1]
        for g in groups:
            o = g["box"]
            along = min(b[2], o[2]) - max(b[0], o[0]) if flat else min(b[3], o[3]) - max(b[1], o[1])
            size = min(b[2] - b[0], o[2] - o[0]) if flat else min(b[3] - b[1], o[3] - o[1])
            if g["fill"] == list(fill) and g["flat"] == flat and touching(b, o) and along > size / 2:
                g["box"] = [min(b[0], o[0]), min(b[1], o[1]), max(b[2], o[2]), max(b[3], o[3])]
                g["finder_ids"].append(c.id)
                break
        else:
            groups.append({"fill": list(fill), "flat": flat, "box": b, "finder_ids": [c.id]})
    strips_c = [g for g in groups if not any(touching(g["box"], r["box"]) for r in rows)]
    strips_c.sort(key=lambda g: (round(g["box"][1]), g["box"][0]))
    m = scale / 1000.0
    cands, gaps = [], []
    for k, g in enumerate(strips_c):
        b, flat = g["box"], g["flat"]
        mid = (b[1] + b[3]) / 2 if flat else (b[0] + b[2]) / 2
        # a quarter of the way in, clear of the board joints and of a door frame's middle line
        q = mid + ((b[3] - b[1]) if flat else (b[2] - b[0])) * 0.2
        a, z = ((b[0], q), (b[2], q)) if flat else ((q, b[1]), (q, b[3]))
        painted: list[list[float]] = []
        for s, e in scan(pix, a, z, g["fill"]):
            if painted and (s - painted[-1][1]) * m < BRIDGE_M:
                painted[-1][1] = e
            else:
                painted.append([s, e])
        painted = [p for p in painted if (p[1] - p[0]) * m >= BRIDGE_M]
        o = b[0] if flat else b[1]
        pieces = [[o + s, o + e] for s, e in painted]
        # the full wall: strips of the same colour that touch the finder's strip along its side
        wide = list(b)
        for s in strips:
            t = s["box"]
            sf = t[2] - t[0] >= t[3] - t[1]
            if s["fill"] and list(s["fill"]) == g["fill"] and sf == flat and touching(b, t):
                over = min(t[2], b[2]) - max(t[0], b[0]) if flat else min(t[3], b[3]) - max(t[1], b[1])
                if over > (b[2] - b[0] if flat else b[3] - b[1]) / 2:
                    if flat:
                        wide[1], wide[3] = min(wide[1], t[1]), max(wide[3], t[3])
                    else:
                        wide[0], wide[2] = min(wide[0], t[0]), max(wide[2], t[2])
        cid = f"C{k + 1}"
        cands.append({"id": cid, "row": by_fill[tuple(g["fill"])]["id"], "flat": flat,
                      "faces_mm": [b[1], b[3]] if flat else [b[0], b[2]],
                      "wide_mm": [wide[1], wide[3]] if flat else [wide[0], wide[2]],
                      "finder_extent_mm": [b[0], b[2]] if flat else [b[1], b[3]],
                      "pieces_mm": pieces, "finder_ids": g["finder_ids"]})
        for (_, e0), (s1, _) in zip(pieces, pieces[1:], strict=False):
            gaps.append({"id": f"G{len(gaps) + 1}", "in": cid, "from_mm": e0, "to_mm": s1,
                         "width_m": round((s1 - e0) * m, 3)})
    got = {"scale": scale, "scale_how": how, "scale_looked_mm": known.looked, "page_mm": [page.rect.width * MM, page.rect.height * MM],
           "finders": {f.id: sum(c.finder == f.id for c in found) for f in FINDERS}, "rows": rows,
           "candidates": cands, "gaps": gaps,
           "heights": height_chains(pymupdf.open(cfg["sections"])[cfg.get("sections_page", 1) - 1])}
    (out / "measured.json").write_text(json.dumps(got, indent=1))
    pictures(cfg, plan, n, got, out / "pictures")
    print(f"scale {how}; finders {got['finders']}; rows {[(r['id'], r['thickness_mm']) for r in rows]}; "
          f"{len(cands)} candidates; {len(gaps)} gaps")


def pictures(cfg, plan, n, got, out: Path) -> None:
    """The plan with the ids drawn on, in tiles; the legend; the sections; the context plan."""
    out.mkdir(exist_ok=True)
    doc = pymupdf.open(plan)
    page = doc[n]
    un = page.derotation_matrix

    def tag(x, y, t, colour):
        p = pymupdf.Point(x / MM, y / MM) * un
        page.insert_text(p, t, fontsize=9, color=colour, rotate=page.rotation, fontname="hebo")
    for c in got["candidates"]:
        mid = sum(c["faces_mm"]) / 2
        for s, e in c["pieces_mm"]:
            at = (s + e) / 2
            tag(*((at - 2, mid - 2.2) if c["flat"] else (mid + 1.8, at + 1)), c["id"], (0.8, 0, 0.8))
    byid = {c["id"]: c for c in got["candidates"]}
    for g in got["gaps"]:
        c, at = byid[g["in"]], (g["from_mm"] + g["to_mm"]) / 2
        mid = sum(c["faces_mm"]) / 2
        tag(*((at - 2, mid + 1.2) if c["flat"] else (mid - 2, at + 1)), g["id"], (0.9, 0.4, 0))
    whole = page.get_pixmap(matrix=pymupdf.Matrix(SHOW_PX_MM * MM, SHOW_PX_MM * MM))
    boxes = [b for c in got["candidates"] for b in ([c["pieces_mm"][0][0], c["faces_mm"][0], c["pieces_mm"][-1][1],
             c["faces_mm"][1]] if c["flat"] else [c["faces_mm"][0], c["pieces_mm"][0][0], c["faces_mm"][1],
             c["pieces_mm"][-1][1]],)]
    x0, y0 = min(b[0] for b in boxes) - 15, min(b[1] for b in boxes) - 15
    x1, y1 = max(b[2] for b in boxes) + 15, max(b[3] for b in boxes) + 15
    tw, th = 145.0, 105.0
    r = 0
    y = y0
    while y < y1:
        x, c = x0, 0
        while x < x1:
            ruled(whole, [x, y, x + tw, y + th], out / f"plan_r{r}_c{c}.png")
            x, c = x + tw - 20, c + 1
        y, r = y + th - 15, r + 1
    lg = [min(q["box"][0] for q in got["rows"]) - 5, min(q["box"][1] for q in got["rows"]) - 15,
          max(q["box"][2] for q in got["rows"]) + 60, max(q["box"][3] for q in got["rows"]) + 70]
    ruled(whole, lg, out / "legend.png")
    for name in ("sections", "context"):
        if cfg.get(name):
            pymupdf.open(cfg[name])[cfg.get(f"{name}_page", 1) - 1].get_pixmap(dpi=150).save(out / f"{name}.png")


def ruled(whole, box, dest: Path) -> None:
    """A tile with sheet pixels (10 to the paper mm) ticked along its top and left."""
    x0, y0, x1, y1 = (round(v * SHOW_PX_MM) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(whole.width, x1), min(whole.height, y1)
    if x1 - x0 < 50 or y1 - y0 < 50:
        return
    pm = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(x0, y0, x1, y1), False)
    pm.copy(whole, pm.irect)
    pm.set_origin(0, 0)
    w, h = x1 - x0, y1 - y0
    pg = pymupdf.open().new_page(width=w + 60, height=h + 30)
    pg.insert_image(pymupdf.Rect(60, 30, 60 + w, 30 + h), pixmap=pm)
    for x in range((x0 + 99) // 100 * 100, x1, 100):
        pg.draw_line((60 + x - x0, 30), (60 + x - x0, 18 if x % 200 == 0 else 24))
        if x % 200 == 0:
            pg.insert_text((48 + x - x0, 14), str(x), fontsize=12)
    for y in range((y0 + 99) // 100 * 100, y1, 100):
        pg.draw_line((60, 30 + y - y0), (48 if y % 200 == 0 else 54, 30 + y - y0))
        if y % 200 == 0:
            pg.insert_text((8, 34 + y - y0), str(y), fontsize=12)
    pg.get_pixmap(dpi=72).save(dest)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
