"""Internal wall runs, wall linings and room perimeters from a plan's own CAD lines (W1.34, deep dive v13 F-008).
Plain code, no model.

Plans at 1:50 often print no dimension chains inside the building, but their CAD lines are there. Code reads them:

```
plan PDF ─► lines by layer ─► structure layers (studs, blocks, bricks) ─► parallel pairs ─► wall runs (centre line,
            (vectors.py)       by name                                                       thickness class),
                                                                                             internal or external
                             ─► board layers (plasterboard) ─► face run ─► lining length (each lined face once)
                             ─► walls + boards + windows ─► close door gaps ─► rooms ─► perimeter per room
schedule rows (schedules.py) ─► door widths per storey ─► skirting = room perimeters less door widths
```

- A wall is two parallel lines WALL_GAP_MM apart lying alongside each other; its run is the centre line over their
  overlap. Pairs side by side (a twin frame drawn as four lines) are one wall, as thick as its outer lines; each
  wall once (collinear pieces of one class are joined). Its class is that thickness.
- A run whose middle is within EXT_BAND_MM of the outside is external (the outline's flood, extract/outline.py).
- Rooms: walls, boards and windows (not doors: their swing arcs cut halls up) drawn on a ROOM_CELL_MM grid, gaps up to DOOR_CLOSE_MM closed (door ways),
  the space flooded, regions smaller than MIN_ROOM_M2 dropped, each region opened back and its edge walked.
- Every figure says how it was measured: sheet, scale, layers, method. Scaled from the drawing: the sheet's own
  "do not scale" note stands, so the house cites it as basis `vector`, never as printed.

    python -m extract.wallruns OUT [--refs P018 ...] [--look DIR]   # OUT/wallruns/<ref>.json, wallruns.json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from extract import outline as OL
from extract.vectors import NO_LAYER, PARALLEL_DEG, Seg, _angle, length, scale_of, face_run, PAIR_GAP_MM

FOLDER = "wallruns"
SCHEMA = "wallruns.v1"
STRUCTURE = re.compile(r"timber|stud|partition|block|brick|wall|steel|render|concrete|masonry|sfs|frame", re.I)
BOARD = re.compile(r"plasterboard|soundbloc|fireline|board|lining|gypsum", re.I)
OPENING = re.compile(r"\bdoor|window|opening", re.I)
SKIP = re.compile(r"insulation|hatch|title|furniture|sanitary|kitchen|drain|section|stair|detail|membrane|vapour|"
                  r"barrier|boiler|grid|dimension|text|annot|setting out|existing|demol|^e ", re.I)
WALL_GAP_MM = (60.0, 450.0)     # real mm between a wall's two drawn faces (a 63 mm stud to a 440 mm cavity wall)
MIN_RUN_MM = 300.0
LEAF_STEP_MM = 160.0            # pairs closer than this, side by side, are leaves of one wall (twin frame, lining)              # shorter overlaps are door jambs, nibs and symbols, not walls
CLASSES = [(0, 110, "up to 110"), (110, 160, "110 to 160"), (160, 250, "160 to 250"), (250, 1e9, "over 250")]
OPEN_AIR = re.compile(r"balcon|terrace|patio|courtyard|garden", re.I)
INDOOR = re.compile(r"kitchen|living|bed|bath|shower|hall|lobby|corridor|landing|store|cupboard|wc|study|office|"
                    r"unit|plant|bin|refuse|cycle|utility|dining|lounge|en.?suite", re.I)
EXT_BAND_MM = 700.0             # a run this near the outside is an external wall
ROOM_CELL_MM = 50.0
DOOR_CLOSE_MM = 1100.0          # door ways up to this wide are closed to split rooms
MIN_ROOM_M2 = 1.0
MIN_ROOM_WIDTH_MM = 400.0
BIG_ROOM_M2 = 60.0              # a "room" this big may be several rooms joined through door ways over 1.1 m       # thinner regions are wall cavities between two drawn faces, not rooms


def layer_groups(names: list[str]) -> dict[str, list[str]]:
    """Layer names to structure, board and opening, by fixed words (no model). A skip word wins."""
    out = {"structure": [], "board": [], "opening": []}
    for n in sorted(names):
        if n == NO_LAYER or SKIP.search(n):
            continue
        if BOARD.search(n):
            out["board"].append(n)
        elif OPENING.search(n):
            out["opening"].append(n)
        elif STRUCTURE.search(n):
            out["structure"].append(n)
    return out


def _cls(t_mm: float) -> str:
    return next(c for lo, hi, c in CLASSES if lo <= t_mm < hi)


def pair_runs(segs: list[Seg], scale: int, gap_mm: tuple[float, float] = WALL_GAP_MM,
              min_run_mm: float = MIN_RUN_MM) -> list[dict]:
    """Walls as centre lines: each line pairs with its nearest parallel partner gap_mm away (real mm) lying
    alongside; the run is the overlap. Collinear runs of one class are joined so each wall counts once."""
    lo, hi = gap_mm[0] / scale, gap_mm[1] / scale
    n_keys = round(180 / PARALLEL_DEG)
    by = defaultdict(list)
    for i, s in enumerate(segs):
        if length(s) * scale >= min_run_mm:
            by[round(_angle(s) / PARALLEL_DEG) % n_keys].append(i)
    raw = []
    for k, ids in by.items():
        cand = ids + by.get((k + 1) % n_keys, []) + by.get((k - 1) % n_keys, [])
        a_ang = math.radians(k * PARALLEL_DEG)
        ux, uy = math.cos(a_ang), math.sin(a_ang)
        for i in ids:
            a = segs[i]
            off_a = -a[0] * uy + a[1] * ux
            ia = sorted((a[0] * ux + a[1] * uy, a[2] * ux + a[3] * uy))
            best = None
            for j in cand:
                if j == i:
                    continue
                b = segs[j]
                d = (-b[0] * uy + b[1] * ux) - off_a
                if not lo <= abs(d) <= hi:
                    continue
                ib = sorted((b[0] * ux + b[1] * uy, b[2] * ux + b[3] * uy))
                ov = min(ia[1], ib[1]) - max(ia[0], ib[0])
                if ov * scale < min_run_mm:
                    continue
                if best is None or abs(d) < abs(best[0]):
                    best = (d, max(ia[0], ib[0]), min(ia[1], ib[1]))
            if best:
                d, t0, t1 = best
                raw.append((k, off_a + d / 2, t0, t1, abs(d) * scale))
    return _walls(raw, scale)


def _walls(raw: list[tuple], scale: int, step_mm: float = LEAF_STEP_MM) -> list[dict]:
    """One wall from the pairs that lie side by side: a twin frame or a lined wall drawn as three or four
    parallel lines gives two or three pairs; pairs on one angle whose bands are within step_mm of each other and
    whose lengths overlap are one wall, as thick as their outer lines. Collinear pieces then join end to end."""
    parent = list(range(len(raw)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    by = defaultdict(list)
    for i, r in enumerate(raw):
        by[r[0]].append(i)
    for k, ids in by.items():
        for x in range(len(ids)):
            i = ids[x]
            ki, oi, ai, bi, ti = raw[i]
            for j in ids[x + 1:]:
                _, oj, aj, bj, tj = raw[j]
                if abs(oi - oj) * scale <= (ti + tj) / 2 + step_mm and min(bi, bj) - max(ai, aj) > 0:
                    parent[find(i)] = find(j)
    comps = defaultdict(list)
    for i in range(len(raw)):
        comps[find(i)].append(raw[i])
    # each component: one wall band (offset, thickness) over the union of its lengths
    bands = defaultdict(list)
    for items in comps.values():
        k = items[0][0]
        lo = min(o - t / 2 / scale for _, o, _, _, t in items)
        hi = max(o + t / 2 / scale for _, o, _, _, t in items)
        bands[k].append(((lo + hi) / 2, (hi - lo) * scale, [(a, b) for _, _, a, b, _ in items]))
    runs = []
    for k, items in bands.items():
        a_ang = math.radians(k * PARALLEL_DEG)
        ux, uy = math.cos(a_ang), math.sin(a_ang)
        items.sort(key=lambda b: b[0])
        groups, cur = [], []
        for it in items:                                     # collinear pieces of one class and line join
            if cur and ((it[0] - cur[-1][0]) * scale > 20 or _cls(it[1]) != _cls(cur[-1][1])):
                groups.append(cur)
                cur = []
            cur.append(it)
        if cur:
            groups.append(cur)
        for grp in groups:
            off = sum(g[0] for g in grp) / len(grp)
            th = max(g[1] for g in grp)
            ivs = sorted(iv for g in grp for iv in g[2])
            s0, s1 = ivs[0]
            for x0, x1 in ivs[1:] + [(math.inf, math.inf)]:
                if x0 > s1:
                    p0 = (s0 * ux - off * uy, s0 * uy + off * ux)
                    p1 = (s1 * ux - off * uy, s1 * uy + off * ux)
                    runs.append({"line": (*p0, *p1), "length_m": (s1 - s0) * scale / 1000, "thick_mm": round(th),
                                 "class": _cls(th)})
                    s0, s1 = x0, x1
                else:
                    s1 = max(s1, x1)
    return runs


def _grid(segs: list[Seg], scale: int, cell_mm: float, pad: int):
    cell = cell_mm / scale
    xs = [v for s in segs for v in (s[0], s[2])]
    ys = [v for s in segs for v in (s[1], s[3])]
    x0, y0 = min(xs) - pad * cell, min(ys) - pad * cell
    w = int((max(xs) - x0) / cell) + pad + 2
    h = int((max(ys) - y0) / cell) + pad + 2
    g = [bytearray(w) for _ in range(h)]
    for s in segs:
        n = max(1, int(length(s) / cell * 2))
        for i in range(n + 1):
            t = i / n
            g[int((s[1] + t * (s[3] - s[1]) - y0) / cell)][int((s[0] + t * (s[2] - s[0]) - x0) / cell)] = 1
    return g, x0, y0, cell


def outside_mask(walls: list[Seg], scale: int, close_mm: float = OL.CLOSE_MM, cell_mm: float = 100.0):
    """Cells outside the building (the outline's flood), with the grid's origin and cell (paper mm)."""
    k = max(1, math.ceil(close_mm / 2 / cell_mm))
    g, x0, y0, cell = _grid(walls, scale, cell_mm, k + 2)
    h, w = len(g), len(g[0])
    grown = OL._grow(g, k, 1)
    edge = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + [(0, y) for y in range(h)] + \
           [(w - 1, y) for y in range(h)]
    out = OL._flood(grown, edge, lambda x, y: not grown[y][x])
    out = OL._grow(out, k, 1)          # the closing grew the walls by k: the outside reaches back to the face
    return out, x0, y0, cell


def is_external(run: dict, mask, scale: int, band_mm: float = EXT_BAND_MM) -> bool:
    out, x0, y0, cell = mask
    h, w = len(out), len(out[0])
    r = max(1, int(band_mm / scale / cell))
    x, y = (run["line"][0] + run["line"][2]) / 2, (run["line"][1] + run["line"][3]) / 2
    cx, cy = int((x - x0) / cell), int((y - y0) / cell)
    return any(0 <= cx + dx < w and 0 <= cy + dy < h and out[cy + dy][cx + dx]
               for dx in range(-r, r + 1) for dy in range(-r, r + 1))


def rooms(segs: list[Seg], scale: int, words: list[tuple] = (), cell_mm: float = ROOM_CELL_MM,
          close_mm: float = DOOR_CLOSE_MM, min_m2: float = MIN_ROOM_M2,
          min_width_mm: float = MIN_ROOM_WIDTH_MM, outside_close_mm: float = OL.CLOSE_MM) -> list[dict]:
    """Rooms: the space between walls, boards and openings, door ways closed. Each room's area (m2), perimeter (m,
    the wall faces round it, gross of door ways) and the printed words inside it (its name, if printed)."""
    if not segs:
        return []
    k = max(1, math.ceil(close_mm / 2 / cell_mm))
    kb = max(k, math.ceil(outside_close_mm / 2 / cell_mm))
    g, x0, y0, cell = _grid(segs, scale, cell_mm, kb + 2)
    h, w = len(g), len(g[0])
    closed = OL._grow(OL._grow(g, k, 1), k, 0)                     # door ways shut, walls back to their faces
    edge = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + [(0, y) for y in range(h)] + \
           [(w - 1, y) for y in range(h)]
    # the outside as the outline finds it: gaps up to its closing shut (an entrance or a wide door way never lets
    # the outside into the corridor), then pushed back to the wall faces
    wide = OL._grow(g, kb, 1)
    outside = OL._grow(OL._flood(wide, edge, lambda x, y: not wide[y][x]), kb, 1)
    free = [bytearray(1 if not closed[y][x] and not outside[y][x] else 0 for x in range(w)) for y in range(h)]
    # label the regions
    lab = [[0] * w for _ in range(h)]
    regions = []
    from collections import deque
    for y in range(h):
        for x in range(w):
            if free[y][x] and not lab[y][x]:
                n = len(regions) + 1
                q, cells = deque([(x, y)]), []
                lab[y][x] = n
                while q:
                    cx, cy = q.popleft()
                    cells.append((cx, cy))
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and free[ny][nx] and not lab[ny][nx]:
                            lab[ny][nx] = n
                            q.append((nx, ny))
                regions.append(cells)
    out = []
    m_cell = cell_mm / 1000
    thin = max(1, int(min_width_mm / 2 / cell_mm))
    for cells in regions:
        area = len(cells) * m_cell ** 2
        if area < min_m2:
            continue
        xs, ys = [c[0] for c in cells], [c[1] for c in cells]
        bx0, by0, bx1, by1 = min(xs), min(ys), max(xs), max(ys)
        sub = [bytearray(bx1 - bx0 + 3) for _ in range(by1 - by0 + 3)]
        for cx, cy in cells:
            sub[cy - by0 + 1][cx - bx0 + 1] = 1
        if not any(any(r) for r in OL._grow(sub, thin, 0)):
            continue                                                # a cavity between two faces, not a room
        loops = OL._loops(sub)
        per = max((OL._perimeter(lp) for lp in loops), default=0.0) * m_cell
        cset = set(cells)
        names = [t for (wx, wy, t) in words
                 if (int((wx - x0) / cell), int((wy - y0) / cell)) in cset]
        out.append({"area_m2": round(area, 2), "perimeter_m": round(per, 2),
                    "open_air": bool(OPEN_AIR.search(" ".join(names))) and not INDOOR.search(" ".join(names)),
                    "centre": (round(x0 + (sum(xs) / len(xs)) * cell, 1), round(y0 + (sum(ys) / len(ys)) * cell, 1)),
                    "words": names[:12]})
    return sorted(out, key=lambda r: -r["area_m2"])


def measure(segs_by_layer: dict[str, list[Seg]], scale: int, words: list[tuple] = ()) -> dict:
    """One plan sheet: wall runs by class (internal and external), lining face run, rooms with perimeters."""
    groups = layer_groups(list(segs_by_layer))
    struct = [s for l in groups["structure"] for s in segs_by_layer[l]]
    board = [s for l in groups["board"] for s in segs_by_layer[l]]
    opening = [s for l in groups["opening"] for s in segs_by_layer[l]]
    res = {"scale": scale, "layers": groups, "method": {
        "wall_runs": f"parallel line pairs {WALL_GAP_MM[0]:g} to {WALL_GAP_MM[1]:g} mm apart on the structure "
                     f"layers, centre line over the overlap, at least {MIN_RUN_MM:g} mm; external when within "
                     f"{EXT_BAND_MM:g} mm of the outside",
        "linings": "face run of the board layers, each lined face once (vectors.face_run)",
        "rooms": f"walls, boards and windows (no door layers) on a {ROOM_CELL_MM:g} mm grid, door ways up to {DOOR_CLOSE_MM:g} mm "
                 f"closed, the outside as the outline finds it ({OL.CLOSE_MM:g} mm closing), rooms from "
                 f"{MIN_ROOM_M2:g} m2; balconies and terraces (by their printed words) left out of the totals"}}
    if not struct:
        return res | {"question": "no structure layer named (timber, stud, block, brick, wall ...)"}
    frame = OL.frame_of(struct, scale)
    clipped = lambda ss: [c for c in (OL.clip(s, frame) for s in ss) if c]
    struct, board, opening = clipped(struct), clipped(board), clipped(opening)
    runs = pair_runs(struct, scale)
    mask = outside_mask(struct + opening, scale)
    tot = defaultdict(float)
    for r in runs:
        r["side"] = "external" if is_external(r, mask, scale) else "internal"
        tot[(r["side"], r["class"])] += r["length_m"]
    res["runs"] = [dict(r, line=[round(v, 2) for v in r["line"]]) for r in runs]
    res["wall_runs"] = [{"side": s, "class": c, "length_m": round(v, 2)} for (s, c), v in sorted(tot.items())]
    res["internal_wall_m"] = round(sum(v for (s, _), v in tot.items() if s == "internal"), 2)
    res["external_wall_m"] = round(sum(v for (s, _), v in tot.items() if s == "external"), 2)
    if board:
        run, doubt = face_run(board, 2 * PAIR_GAP_MM[1] / scale, PAIR_GAP_MM[1] / scale)
        res["lining_face_m"] = round(run * scale / 1000, 2)
        res["lining_doubt_m"] = round(doubt * scale / 1000, 2)
    # door layers carry swing arcs drawn as short lines that cut halls into scraps; the closing shuts door ways
    glazing = [c for l in groups["opening"] if not re.search(r"door", l, re.I)
               for c in (OL.clip(s, frame) for s in segs_by_layer[l]) if c]
    rms = rooms(struct + board + glazing, scale, words)
    res["rooms"] = [dict(r, id=f"r{i + 1}") for i, r in enumerate(rms)]
    big = [r["id"] for r in res["rooms"] if r["area_m2"] > BIG_ROOM_M2 and not r["open_air"]]
    if big:
        res["doubt"] = (f"rooms over {BIG_ROOM_M2:g} m2 ({', '.join(big)}): may be several rooms joined through wide "
                        "door ways or open plan; their perimeter misses the walls inside them; look at the picture")
    inside = [r for r in rms if not r["open_air"]]                 # balconies and terraces have no skirting
    res["room_perimeter_m"] = round(sum(r["perimeter_m"] for r in inside), 2)
    res["room_area_m2"] = round(sum(r["area_m2"] for r in inside), 2)
    return res


DOOR_W = re.compile(r"(\d{3,4}(?:\.\d+)?)\s*[x×]\s*\d{3,4}")


def door_widths(rows: dict, storey: str | None) -> dict:
    """Door ways to take off the skirting, from the schedule rows of one storey: the first size in a size cell
    ('910 x 2100'). A door in an external or entrance schedule is skirted one side; others both sides."""
    sch = {s["id"]: s for s in rows.get("schedules") or []}
    both = one = 0.0
    n = unknown = 0
    for r in rows.get("rows") or []:
        title = (sch.get(r["schedule"]) or {}).get("title") or ""
        if not re.search(r"\bdoor", title, re.I) or r.get("storey") != storey:
            continue
        n += 1
        m = next((DOOR_W.search(v) for v in r["cells"].values() if DOOR_W.search(v or "")), None)
        if not m:
            unknown += 1
            continue
        wd = float(m.group(1)) / 1000
        if re.search(r"external", title, re.I):
            one += wd
        else:
            both += wd
    return {"doors": n, "unknown_width": unknown, "deduct_m": round(2 * both + one, 2),
            "how": "internal doors both sides, external doors one side; width = first size in the row"}


def _words(pdf: Path, page: int) -> list[tuple]:
    import pymupdf
    from extract.vectors import MM_PER_PT
    with pymupdf.open(str(pdf)) as doc:
        return [((w[0] + w[2]) / 2 * MM_PER_PT, (w[1] + w[3]) / 2 * MM_PER_PT, w[4]) for w in doc[page - 1].get_text("words")]


SERVICES = re.compile(r"(^|\b)M\s?&?\s?E\b|\bservices\b|electric|mechanical|lighting|drainage|heating|plumbing", re.I)
MIN_NAMED_LAYERS = 3        # fewer: a flattened export or a picture, no CAD layers to read


def look(segs_by_layer: dict[str, list[Seg]], res: dict, png: Path, long_px: int = 3000) -> None:
    """A picture to check by eye: every structure, board and window line in grey, internal runs red, external
    blue, each room's id and area at its centre."""
    import pymupdf
    g = res["layers"]
    lines = [s for k in ("structure", "board") for l in g[k] for s in segs_by_layer[l]]
    lines += [s for l in g["opening"] if not re.search(r"door", l, re.I) for s in segs_by_layer[l]]
    fr = OL.frame_of([s for l in g["structure"] for s in segs_by_layer[l]], res["scale"])
    lines = [c for c in (OL.clip(s, fr) for s in lines) if c]
    doc = pymupdf.open()
    pg = doc.new_page(width=fr[2] - fr[0], height=fr[3] - fr[1])
    sh = pg.new_shape()
    for s in lines:
        sh.draw_line((s[0] - fr[0], s[1] - fr[1]), (s[2] - fr[0], s[3] - fr[1]))
    sh.finish(color=(.6, .6, .6), width=.15)
    for side, colour in (("internal", (.9, 0, 0)), ("external", (0, 0, .9))):
        for r in res.get("runs") or []:
            if r["side"] == side:
                l = r["line"]
                sh.draw_line((l[0] - fr[0], l[1] - fr[1]), (l[2] - fr[0], l[3] - fr[1]))
        sh.finish(color=colour, width=.6)
    sh.commit()
    for r in res.get("rooms") or []:
        x, y = r["centre"]
        pg.insert_text((x - fr[0], y - fr[1]), f"{r['id']} {r['area_m2']}", fontsize=5,
                       color=(0, .5, 0) if not r["open_air"] else (.6, .6, 0))
    z = long_px / max(pg.rect.width, pg.rect.height)
    png.parent.mkdir(parents=True, exist_ok=True)
    pg.get_pixmap(matrix=pymupdf.Matrix(z, z)).save(str(png))
    doc.close()


def sheet(pdf: Path, page: int, png: Path | None = None) -> dict:
    from extract.vectors import segments_by_layer
    segs, texts = segments_by_layer(pdf, page)
    named = [k for k in segs if k != NO_LAYER]
    if len(named) < MIN_NAMED_LAYERS:
        return {"question": f"no CAD layers to measure from ({len(named)} named): wall lengths and room "
                            "perimeters not scaled"}
    scale, how = scale_of(texts)
    if not scale:
        return {"question": f"no scale ({how})"}
    res = {"scale_from": how, **measure(segs, scale, _words(pdf, page))}
    if png and "rooms" in res:
        look(segs, res, png)
    res.pop("runs", None)
    return res


def run(out: Path, refs: list[str] | None = None, looks: Path | None = None) -> dict:
    """Every floor plan of the proposed building (as room sizes and footprints, extract/roomsize.sheet_refs)."""
    from extract import schedules as SC
    from extract.roomsize import job_dir_of, sheet_refs
    out = Path(out)
    pages = {p["ref"]: p for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]}
    rows = SC.schedule_rows(out)
    d = out / FOLDER
    d.mkdir(parents=True, exist_ok=True)
    summary = {"schema": SCHEMA, "sheets": {}}
    for e in sheet_refs(out):
        ref = e["ref"]
        if refs and ref not in refs:
            continue
        p = pages[ref]
        res = {"sheet": ref, "title": e.get("title") or "", "file": p["file"], "page": p["page"]}
        storey = SC.storey_of(res["title"])
        res["storey"] = storey
        if SERVICES.search(res["title"]):          # a services copy of a plan: walls partly drawn, rooms zoned
            res["question"] = "services sheet: walls not measured from it (the GA plan of the storey is)"
        else:
            res |= sheet(job_dir_of(out) / p["file"], p["page"], looks / f"{ref}.png" if looks else None)
        if str(res.get("question", "")).startswith("no CAD layers"):
            pic_sheets(summary, d, res, job_dir_of(out) / p["file"], p["page"])
            continue
        if "rooms" in res:
            dw = door_widths(rows, storey)
            res["skirting"] = {"room_perimeter_m": res["room_perimeter_m"], **dw,
                               "net_m": round(res["room_perimeter_m"] - dw["deduct_m"], 2)}
        (d / f"{ref}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        summary["sheets"][ref] = {k: res.get(k) for k in ("title", "storey", "scale", "internal_wall_m",
                                                           "external_wall_m", "wall_runs", "lining_face_m",
                                                           "room_perimeter_m", "room_area_m2", "skirting", "doubt", "question")}
    pick_per_storey(summary["sheets"])
    (out / f"{FOLDER}.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return summary


GA = re.compile(r"\bGA\b|general arrangement", re.I)
PIC_KEYS = ("title", "storey", "scale", "internal_wall_m", "external_wall_m", "separating_wall_m", "wall_runs", "by_kind",
            "plan_title",
            "doubt", "question")


def pic_sheets(summary: dict, d: Path, res: dict, pdf: Path, page: int) -> None:
    """A sheet with no CAD layers: wall runs from its picture (extract/wallpic.py), one summary entry per plan on it,
    keyed <ref>:<storey>. Basis 'picture'; no rooms, so no skirting and not in pick_per_storey's choice."""
    from extract import wallpic
    ref = res["sheet"]
    try:
        pic = wallpic.sheet(pdf, page)
    except Exception as ex:                       # a picture the code cannot read stays a question, as before
        pic = {"question": f"plan picture not read: {type(ex).__name__}"}
    if pic.get("question"):
        res["picture"] = pic["question"]
        (d / f"{ref}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        summary["sheets"][ref] = {k: res.get(k) for k in ("title", "storey", "question")}
        return
    (d / f"{ref}.json").write_text(json.dumps(res | pic, indent=1) + "\n", encoding="utf-8")
    seen = Counter()
    for pl in pic["plans"]:
        if not pl["storey"] and len(pic["plans"]) == 1:      # one plan on the sheet: the sheet title's storey
            pl["storey"] = res.get("storey")
        st = pl["storey"] or "plan"
        seen[st] += 1
        key = f"{ref}:{st}" + (f"{seen[st]}" if seen[st] > 1 else "")
        summary["sheets"][key] = {"title": res["title"], "basis": "picture", "scale": pic["scale"],
                                  "key_rows": pic["key_rows"], "note": pic["note"],
                                  **{k: pl.get(k) for k in PIC_KEYS if k in pl}}
        if not pl["storey"]:                       # walls with no plan title near them: a detail, a key, a part
            summary["sheets"][key]["question"] = "no plan title near these walls: storey unknown, not used"


def pick_per_storey(sheets: dict[str, dict]) -> None:
    """One sheet per storey, so no storey counts twice (a job may hold a GA set and a planning set): a GA title
    first, then a sheet with board lines, then the longer internal run. The rest say which sheet is used. A sheet
    with no storey or no rooms found is a question."""
    by = defaultdict(list)
    for ref, s in sheets.items():
        if s.get("question") or s.get("basis") == "picture":
            continue
        if not s.get("storey") or not s.get("room_perimeter_m"):
            s["question"] = "no storey in the title or no rooms found: not used"
            continue
        by[s["storey"]].append(ref)
    for storey, refs in by.items():
        best = max(refs, key=lambda r: (bool(GA.search(sheets[r]["title"] or "")),
                                        bool(sheets[r].get("lining_face_m")), sheets[r]["internal_wall_m"] or 0, r))
        for r in refs:
            if r != best:
                sheets[r]["question"] = f"another plan of storey {storey}: {best} is used"
    pics = defaultdict(list)                       # picture runs (no CAD layers): only for a storey with no CAD runs
    for ref, s in sheets.items():
        if s.get("basis") == "picture" and not s.get("question"):
            if s.get("storey") in by:
                s["question"] = f"storey {s['storey']} has CAD wall runs: {', '.join(by[s['storey']])} used"
            else:
                pics[s.get("storey")].append(ref)
    for storey, refs in pics.items():
        best = max(refs, key=lambda r: (sheets[r]["internal_wall_m"] or 0, r))
        for r in refs:
            if r != best:
                sheets[r]["question"] = f"another plan picture of storey {storey}: {best} is used"


def for_house(out: Path) -> dict[str, dict]:
    """Sound figures per sheet, keyed WR-<ref>, for the house to cite (basis 'vector': scaled from the CAD lines)."""
    f = Path(out) / f"{FOLDER}.json"
    if not f.exists():
        return {}
    res = {}
    for ref, s in json.loads(f.read_text(encoding="utf-8"))["sheets"].items():
        if s.get("question"):
            continue
        res[f"WR-{ref}"] = {"basis": "vector", "sheet": ref, "sheet_title": s["title"], "storey": s["storey"],
                            "internal_wall_run_m": s["internal_wall_m"], "wall_runs_by_class": s["wall_runs"],
                            "lining_face_m": s.get("lining_face_m"), "room_perimeter_m": s["room_perimeter_m"],
                            "skirting_net_m": (s.get("skirting") or {}).get("net_m"), "doubt": s.get("doubt"),
                            "note": "scaled from the plan's CAD lines; the sheet says do not scale: confirm"}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.wallruns", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--refs", nargs="*")
    ap.add_argument("--look", type=Path, help="folder for a picture per sheet: runs and rooms, to check by eye")
    a = ap.parse_args(argv)
    s = run(a.out, a.refs, a.look)
    for ref, r in s["sheets"].items():
        print(ref, r.get("storey"), "internal", r.get("internal_wall_m"), "external", r.get("external_wall_m"),
              "linings", r.get("lining_face_m"), "rooms", r.get("room_perimeter_m"), "skirting",
              (r.get("skirting") or {}).get("net_m"), r.get("question") or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
