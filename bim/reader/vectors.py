"""P121: measure a drawing's own CAD lines, by layer, to scale. No model.

Many architects' PDFs keep the CAD lines and their layers ("P Plasterboard", "Door"). Code can measure a layer:
its straight lines, summed, times the drawing scale. A board is drawn as two lines one board thickness apart, two
boards as three; so the run is the wall face length: lines within a board gap of each other are one face, counted
once. A partition drawn as one line per face (about 110 mm apart across the stud) counts both faces.

The scale is read from the sheet's own text ("1:50"). No scale printed, or two scales on one sheet: no metres, a
question instead (rule 4).

    python -m bim.reader.vectors PDF [--page 1] [--layer NAME ...]       # one sheet: every layer, or the named ones
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

MM_PER_PT = 25.4 / 72
PAIR_GAP_MM = (5.0, 30.0)     # real mm between a board's two faces: 12.5 and 15 mm boards, with drawing slack
PARALLEL_DEG = 2.0
MIN_OVERLAP = 0.5             # the shorter line lies at least half alongside its partner
SCALE_RE = re.compile(r"(?<![\d.])1\s*:\s*(\d{1,4})(?![\d.])")
SCALES = {1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 1250, 2500}
NO_LAYER = "-"

Seg = tuple[float, float, float, float]       # x0, y0, x1, y1 in paper mm


def scale_of(texts: list[str], page_scales: list[int] | None = None) -> tuple[int | None, str]:
    """The sheet's scale from its text. Returns (scale, how). One scale printed: that one. Several: the one the
    title block says ('Scale 1:50'), else None. None: a question, never a guess."""
    found = [int(m.group(1)) for t in texts for m in SCALE_RE.finditer(t) if int(m.group(1)) in SCALES]
    found += page_scales or []
    if not found:
        return None, "no scale printed"
    c = Counter(found)
    if len(c) == 1:
        return found[0], f"printed 1:{found[0]}"
    joined = " ".join(texts)
    m = re.search(r"scale[^0-9]{0,15}1\s*:\s*(\d{1,4})", joined, re.I)
    if m and int(m.group(1)) in SCALES:
        return int(m.group(1)), f"title block 1:{m.group(1)} (also printed: {sorted(c)})"
    return None, f"several scales printed: {sorted(c)}"


def length(s: Seg) -> float:
    return math.hypot(s[2] - s[0], s[3] - s[1])


def _angle(s: Seg) -> float:
    return math.degrees(math.atan2(s[3] - s[1], s[2] - s[0])) % 180


def paired(segs: list[Seg], gap_mm: tuple[float, float]) -> list[bool]:
    """For each line: is there a parallel line gap_mm away (paper mm) lying alongside it?"""
    out = [False] * len(segs)
    lo, hi = gap_mm
    by_angle = defaultdict(list)
    for i, s in enumerate(segs):
        if length(s) > 0:
            by_angle[round(_angle(s) / PARALLEL_DEG) % round(180 / PARALLEL_DEG)].append(i)
    keys = sorted(by_angle)
    n_keys = round(180 / PARALLEL_DEG)
    for k in keys:
        near = by_angle[k] + by_angle.get((k + 1) % n_keys, []) + by_angle.get((k - 1) % n_keys, [])
        for i in by_angle[k]:
            if out[i]:
                continue
            a = segs[i]
            la = length(a)
            ux, uy = (a[2] - a[0]) / la, (a[3] - a[1]) / la
            for j in near:
                if j == i:
                    continue
                b = segs[j]
                if abs((_angle(a) - _angle(b) + 90) % 180 - 90) > PARALLEL_DEG:
                    continue
                d = abs((b[0] - a[0]) * -uy + (b[1] - a[1]) * ux)       # distance of b's start from a's line
                if not lo <= d <= hi:
                    continue
                t0 = (b[0] - a[0]) * ux + (b[1] - a[1]) * uy
                t1 = (b[2] - a[0]) * ux + (b[3] - a[1]) * uy
                ov = min(max(t0, t1), la) - max(min(t0, t1), 0)
                if ov >= MIN_OVERLAP * min(la, length(b)):
                    out[i] = out[j] = True
                    break
    return out


def face_run(segs: list[Seg], band: float, board_gap: float | None = None) -> tuple[float, float]:
    """Length of wall face (paper mm): parallel lines within `band` of each other are one face, however many boards
    it carries (one board: 2 lines; two boards: 3 lines); overlapping or repeated lines count once.

    Guard: inside a face every step between neighbouring lines should be a board's thickness (up to `board_gap`).
    A wider step where the lines lie alongside each other may be two faces joined into one: that length comes back
    as doubt, to be asked about, not counted quietly. Returns (run, doubt)."""
    board_gap = band / 2 if board_gap is None else board_gap
    groups = defaultdict(list)
    n_keys = round(180 / PARALLEL_DEG)
    for s in segs:
        if length(s) > 0:
            groups[round(_angle(s) / PARALLEL_DEG) % n_keys].append(s)
    total = doubt = 0.0
    for k, ss in groups.items():
        a = math.radians(k * PARALLEL_DEG)
        ux, uy = math.cos(a), math.sin(a)
        items = sorted(((-s[0] * uy + s[1] * ux + -s[2] * uy + s[3] * ux) / 2,       # offset across the face
                        tuple(sorted((s[0] * ux + s[1] * uy, s[2] * ux + s[3] * uy)))) for s in ss)
        cluster, last = [], None
        for off, iv in items + [(math.inf, None)]:
            if last is not None and off - last > band:
                ivs = sorted(cluster)
                lo, hi = ivs[0]
                for x0, x1 in ivs[1:]:
                    if x0 > hi:
                        total += hi - lo
                        lo, hi = x0, x1
                    else:
                        hi = max(hi, x1)
                total += hi - lo
                cluster = []
            if iv is not None:
                if cluster and board_gap < off - last:
                    p0, p1 = last_iv
                    doubt += max(0.0, min(p1, iv[1]) - max(p0, iv[0]))
                cluster.append(iv)
                last_iv = iv
            last = off
    return total, doubt


def run_of(segs: list[Seg], scale: int, gap_real_mm: tuple[float, float] = PAIR_GAP_MM) -> dict:
    """A layer's lines as real metres: total line, paired share, and run: the wall face length, each face once
    (lines closer than twice the widest board gap are one face; a partition's two faces, about 110 mm apart, are
    two). doubt_m: run that may be two faces joined (see face_run); a question when above zero."""
    gap = (gap_real_mm[0] / scale, gap_real_mm[1] / scale)
    pr = paired(segs, gap)
    tot = sum(length(s) for s in segs)
    pl = sum(length(s) for s, p in zip(segs, pr) if p)
    run, doubt = face_run(segs, 2 * gap[1], gap[1])
    k = scale / 1000
    return {"lines": len(segs), "line_m": round(tot * k, 2), "paired_m": round(pl * k, 2),
            "run_m": round(run * k, 2), "doubt_m": round(doubt * k, 2)}


GAP_FLAG = 0.20              # vector and house further apart than this: flag the layer for a look (layercheck)


def gap(vector: float, house: float | None) -> dict:
    """Check A: the two ways of measuring one item. A gap above GAP_FLAG flags it for a look; the flag says only that
    one of the two is off (a partly drawn layer, or a house that missed walls), never which."""
    if not house:
        return {"gap": None, "flag": True, "why": "no house value to compare"}
    g = (vector - house) / max(abs(vector), abs(house))
    return {"gap": round(g, 3), "flag": abs(g) > GAP_FLAG, "why": f"vector {vector:g} against house {house:g}"}


GRID_CELLS = 12             # grid cells along the overlay's long edge, so a look can name where a wall is


def grid_of(x0: float, y0: float, x1: float, y1: float, cells: int = GRID_CELLS) -> dict:
    """A square grid over a box (paper mm): columns A, B, .. left to right; rows 1, 2, .. top to bottom."""
    size = max(x1 - x0, y1 - y0) / cells
    return {"x0": x0, "y0": y0, "cell_mm": size, "cols": math.ceil((x1 - x0) / size), "rows": math.ceil((y1 - y0) / size)}


def cell_box(grid: dict, name: str) -> tuple[float, float, float, float] | None:
    """'C4' -> its box in paper mm (x0, y0, x1, y1); None for a name not on the grid."""
    m = re.fullmatch(r"\s*([A-Za-z])\s*(\d{1,2})\s*", str(name))
    if not m:
        return None
    c, r = ord(m.group(1).upper()) - 65, int(m.group(2)) - 1
    if not (0 <= c < grid["cols"] and 0 <= r < grid["rows"]):
        return None
    k = grid["cell_mm"]
    return (grid["x0"] + c * k, grid["y0"] + r * k, grid["x0"] + (c + 1) * k, grid["y0"] + (r + 1) * k)


def clip(s: Seg, box: tuple[float, float, float, float]) -> Seg | None:
    """The part of a line inside a box (Liang-Barsky), or None."""
    x0, y0, x1, y1 = s
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - box[0]), (dx, box[2] - x0), (-dy, y0 - box[1]), (dy, box[3] - y0)):
        if p == 0:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy)


def run_in_cells(segs: list[Seg], grid: dict, cells: list[str], scale: int) -> float:
    """Real metres of face run (each face once) of these lines inside the named cells."""
    parts = []
    for name in dict.fromkeys(c.strip().upper() for c in cells):
        box = cell_box(grid, name)
        parts += [c for c in (clip(s, box) for s in segs) if c] if box else []
    return round(face_run(parts, 2 * PAIR_GAP_MM[1] / scale)[0] * scale / 1000, 2) if parts else 0.0


def overlay(pdf: Path, page: int, board: list[str], walls: list[str], png: Path, long_px: int = 2400) -> dict:
    """Check B's picture: the board layers in red over the wall layers in grey, cropped to them, with a labelled grid
    (columns A.., rows 1..) so a look can say where a wall is. Nothing else is drawn."""
    import pymupdf
    segs, _ = segments_by_layer(pdf, page)
    b = [s for l in board for s in segs.get(l, [])]
    w = [s for l in walls for s in segs.get(l, [])]
    pts = [(s[0], s[1]) for s in b + w] + [(s[2], s[3]) for s in b + w]
    if not pts:
        return {"png": None, "board_lines": 0, "wall_lines": 0, "grid": None}
    g = grid_of(min(p[0] for p in pts) - 5, min(p[1] for p in pts) - 5,
                max(p[0] for p in pts) + 5, max(p[1] for p in pts) + 5)
    k, m = g["cell_mm"], g["cell_mm"] * 0.4                      # m: margin for the labels
    doc = pymupdf.open()
    pg = doc.new_page(width=g["cols"] * k + 2 * m, height=g["rows"] * k + 2 * m)
    ox, oy = g["x0"] - m, g["y0"] - m
    blue, fs = (0.45, 0.65, 0.95), k * 0.25
    for c in range(g["cols"] + 1):
        pg.draw_line((m + c * k, m), (m + c * k, m + g["rows"] * k), color=blue, width=0.1)
    for r in range(g["rows"] + 1):
        pg.draw_line((m, m + r * k), (m + g["cols"] * k, m + r * k), color=blue, width=0.1)
    for c in range(g["cols"]):
        for y in (m * 0.8, m + g["rows"] * k + m * 0.8):
            pg.insert_text((m + (c + 0.4) * k, y), chr(65 + c), fontsize=fs, color=(0, 0.2, 0.8))
    for r in range(g["rows"]):
        for x in (m * 0.1, m + g["cols"] * k + m * 0.15):
            pg.insert_text((x, m + (r + 0.6) * k), str(r + 1), fontsize=fs, color=(0, 0.2, 0.8))
    for ss, colour, width in ((w, (0.55, 0.55, 0.55), 0.15), (b, (0.9, 0, 0), 0.5)):
        for s in ss:
            pg.draw_line((s[0] - ox, s[1] - oy), (s[2] - ox, s[3] - oy), color=colour, width=width)
    z = long_px / max(pg.rect.width, pg.rect.height)
    png.parent.mkdir(parents=True, exist_ok=True)
    pg.get_pixmap(matrix=pymupdf.Matrix(z, z)).save(str(png))
    doc.close()
    return {"png": png.name, "board_lines": len(b), "wall_lines": len(w), "grid": g}


def segments_by_layer(pdf: Path, page: int = 1) -> tuple[dict[str, list[Seg]], list[str]]:
    """Straight lines per CAD layer (paper mm), and the page's text lines."""
    import pymupdf
    with pymupdf.open(str(pdf)) as doc:
        pg = doc[page - 1]
        out: dict[str, list[Seg]] = defaultdict(list)
        for d in pg.get_drawings():
            lay = d.get("layer") or NO_LAYER
            for it in d["items"]:
                if it[0] == "l":
                    p, q = it[1], it[2]
                    out[lay].append((p.x * MM_PER_PT, p.y * MM_PER_PT, q.x * MM_PER_PT, q.y * MM_PER_PT))
                elif it[0] == "re":
                    r = it[1]
                    x0, y0, x1, y1 = (v * MM_PER_PT for v in (r.x0, r.y0, r.x1, r.y1))
                    out[lay] += [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
        texts = [ln for ln in pg.get_text().splitlines() if ln.strip()]
    return dict(out), texts


def measure(pdf: Path, page: int = 1, layers: list[str] | None = None) -> dict:
    """Every layer of one sheet (or the named ones), measured to the printed scale."""
    segs, texts = segments_by_layer(pdf, page)
    scale, how = scale_of(texts)
    out = {"file": pdf.name, "page": page, "scale": scale, "scale_from": how, "layers": {}}
    for lay, ss in sorted(segs.items()):
        if layers and lay not in layers:
            continue
        paper = round(sum(length(s) for s in ss) / 1000, 3)
        row = {"lines": len(ss), "paper_m": paper}
        if scale and (layers or len(ss) <= 20000):        # pairing a 50,000-line hatch is slow and means nothing
            row.update(run_of(ss, scale))
        out["layers"][lay] = row
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bim.reader.vectors", description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--layer", action="append")
    a = ap.parse_args(argv)
    print(json.dumps(measure(a.pdf, a.page, a.layer), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
