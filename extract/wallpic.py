"""Wall runs from a plan sheet with no CAD layers: the plan picture's own lines (W1.34, house v14). Plain code, no model.

`extract/wallruns.py` reads walls from named CAD layers. A flattened export has none: every line sits on one layer.
Its walls are still drawn the way a plan key draws them, so code reads them from what lies between two lines:

```
plan PDF ─► solid black lines ─► parallel pairs WALL_GAP_MM apart ─► what lies between the two faces:
                                  (each pair on its own)               hatch strokes face to face: masonry
                                                                       (one way, or crossed)
                                                                       board lines just inside both faces: stud
                                                                       another long line inside: not one wall
                                                                       words only, or nothing: not a wall
          ─► pairs side by side ─► one band, one kind (most of its length) ─► runs (wallruns._walls)
          ─► runs near each other ─► one plan, named by the nearest "... floor plan" title (its storey)
          ─► the outside (outline flood, wide openings closed) ─► internal or external; a leaf next to an
                                                                  external leaf is the same wall's other leaf
plan key rows (KEY ...) ─► the swatch before each row's words ─► same kinds ─► each run's key words
  (words run on to a next line: one row; a Comments cell: no row)    a fill two rows share: kinds_ambiguous,
                                                                     the plan's doubt (the house asks)
```

- Every figure says how it was measured. Scaled from the picture: the sheet's "do not scale" note stands, so the house
  cites it as basis `picture` and a run the code could not place is a doubt, not a quantity.

    python -m extract.wallpic PDF [--page 1]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from extract.vectors import MM_PER_PT, PARALLEL_DEG, _angle, length, scale_of

WALL_GAP_MM = (60.0, 450.0)     # real mm between a wall's two faces, as wallruns
MIN_RUN_MM = 300.0
CELL_MM = 5.0                   # paper mm a lookup cell
HATCH_PER_M = 2.5               # strokes a metre of wall, one way, to count as hatch (the sparse 3.6 N block: about 6)
HATCH_SPAN = 0.6                # a hatch stroke reaches at least this share of the way from face to face
HATCH_OUT = 0.15                # ...and stays between the faces: no end more than this share of the gap outside one
                                # (a dimension tick crosses its line; hatch is clipped to the wall)
BOARD_INSET_MM = (8.0, 30.0)    # a board or plaster line this far inside a face
BOARD_SHARE = 0.5               # board lines along at least this share of the pair, both faces
STUD_MAX_MM = 250.0             # a stud partition is at most this thick (146 mm studs, two boards a side): a wider
                                # "board" pair is two walls' lines, not one wall
HATCH_DEG = (20.0, 70.0)        # hatch is diagonal to the wall; a line square across it is a jamb, a wall end or a
                                # dimension's extension line
HATCH_MIN = 3                   # strokes one way, at least
HATCH_GAP = (500.0, 0.3)        # hatch runs the length: no stretch without a stroke over the larger of 500 mm and
                                # 0.3 of the pair (a fitting's few diagonals are bunched)
STEP_MM = 20.0                  # pairs side by side within this are one band
BAND_RATIO = 2.0                # ...when neither is over twice the other's thickness (a wall's face pair and its
                                # board pair, or a leaf and its lining; not a stud wall and a pair spanning past it)
PLAN_JOIN_MM = 1500.0           # runs this near each other are one plan
OUTSIDE_CLOSE_MM = 3500.0       # openings up to this wide are closed when flooding the outside (bifolds, garage)
EXT_BAND_MM = 500.0
LEAF_GAP_MM = 450.0             # a leaf this near an external leaf, alongside it, is the same wall
TITLE = re.compile(r"\b(basement|lower ground|ground|first|second|third|fourth|fifth)\s+floor\s+(plan|ga|general)\b",
                   re.I)
KEY_HEAD = re.compile(r"^\s*key\s*[-:\u2013]\s*\w", re.I)   # a named key: "KEY - Masonry"
KEY_REACH_MM = 90.0             # paper mm from a key's heading to its rows
KEY_LABEL = re.compile(r"^\s*(comments?|notes?|remarks?|revisions?)\b", re.I)   # a cell's label, not a material
KEY_WRAP = 1.6                  # a line this many text heights under a key row, at its start, runs its words on
KEY_BOARD_LINES = 3             # a board swatch: two faces and a board line, at least
KINDS = ("cross", "hatch", "board", "empty")


def read(pdf: Path, page: int = 1) -> dict:
    """Lines (paper mm, unrotated), each with solid black or not; words and text lines with their direction."""
    import pymupdf
    with pymupdf.open(str(pdf)) as doc:
        pg = doc[page - 1]
        segs = []
        for d in pg.get_drawings():
            c = d.get("color")
            solid = bool(c) and max(c) < 0.05 and str(d.get("dashes") or "[] 0").replace(" ", "").startswith("[]")
            for it in d["items"]:
                if it[0] == "l":
                    p, q = it[1], it[2]
                    segs.append((p.x * MM_PER_PT, p.y * MM_PER_PT, q.x * MM_PER_PT, q.y * MM_PER_PT, solid))
                elif it[0] == "re":
                    r = it[1]
                    x0, y0, x1, y1 = (v * MM_PER_PT for v in (r.x0, r.y0, r.x1, r.y1))
                    segs += [(x0, y0, x1, y0, solid), (x1, y0, x1, y1, solid), (x1, y1, x0, y1, solid),
                             (x0, y1, x0, y0, solid)]
        words = [((b[0] + b[2]) / 2 * MM_PER_PT, (b[1] + b[3]) / 2 * MM_PER_PT, b[4]) for b in pg.get_text("words")]
        lines = []
        for b in pg.get_text("dict")["blocks"]:
            for ln in b.get("lines") or []:
                t = " ".join(s["text"] for s in ln["spans"]).strip()
                if t:
                    x0, y0, x1, y1 = (v * MM_PER_PT for v in ln["bbox"])
                    lines.append({"text": t, "bbox": (x0, y0, x1, y1), "dir": tuple(ln.get("dir") or (1, 0))})
    return {"segs": segs, "words": words, "lines": lines}


class Index:
    """Lines and words by paper cell, for the band look-ups. A line sits in every cell it passes through, so a long
    face or board line is found wherever a band looks along it, not only near its midpoint."""
    def __init__(self, segs, words, cell=CELL_MM):
        self.cell, self.segs, self.g, self.w = cell, segs, defaultdict(list), defaultdict(list)
        for i, s in enumerate(segs):
            n = max(1, int(length(s) / (cell / 2)) + 1)
            seen = set()
            for k in range(n + 1):
                f = k / n
                c = (int((s[0] + f * (s[2] - s[0])) // cell), int((s[1] + f * (s[3] - s[1])) // cell))
                if c not in seen:
                    seen.add(c)
                    self.g[c].append(i)
        for w in words:
            self.w[(int(w[0] // cell), int(w[1] // cell))].append(w)

    def near(self, xs, ys, pad):
        c = self.cell
        for gx in range(int((xs[0] - pad) // c), int((xs[1] + pad) // c) + 1):
            for gy in range(int((ys[0] - pad) // c), int((ys[1] + pad) // c) + 1):
                yield gx, gy


def band_content(ix: Index, ux: float, uy: float, off: float, t0: float, t1: float, gap: float, scale: int) -> dict:
    """What lies strictly between a pair's faces: hatch strokes a metre by way (strokes that stay between the faces),
    board lines inside each face (share of the length, by the stretch of each line alongside the pair), long lines
    further in, words."""
    half, L = gap / 2, t1 - t0
    pts = [(t0 * ux - off * uy, t0 * uy + off * ux), (t1 * ux - off * uy, t1 * uy + off * ux)]
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    ways, near, inner, words = defaultdict(list), {1: 0.0, -1: 0.0}, 0, 0
    lo, hi = BOARD_INSET_MM[0] / scale, BOARD_INSET_MM[1] / scale
    done = set()
    for cell in ix.near(xs, ys, half + 1):
        for i in ix.g.get(cell, ()):
            if i in done:
                continue
            done.add(i)
            s = ix.segs[i]
            a = math.degrees(math.atan2(s[3] - s[1], s[2] - s[0]) - math.atan2(uy, ux)) % 180
            if a < 3 or a > 177:                   # alongside: its stretch inside [t0, t1], at its offset
                mx, my = (s[0] + s[2]) / 2, (s[1] + s[3]) / 2
                o = -mx * uy + my * ux - off
                if abs(o) >= half - 0.05:
                    continue
                ta = sorted((s[0] * ux + s[1] * uy, s[2] * ux + s[3] * uy))
                ov = min(ta[1], t1) - max(ta[0], t0)
                if ov <= 0:
                    continue
                inset = half - abs(o)
                if lo <= inset <= hi:
                    near[1 if o > 0 else -1] += ov
                elif inset > hi and ov >= 0.5 * L:
                    inner += 1
                continue
            mx, my = (s[0] + s[2]) / 2, (s[1] + s[3]) / 2
            t, o = mx * ux + my * uy, -mx * uy + my * ux - off
            if not (t0 < t < t1 and abs(o) < half - 0.05) or not (HATCH_DEG[0] < a < HATCH_DEG[1] or
                                                               180 - HATCH_DEG[1] < a < 180 - HATCH_DEG[0]):
                continue
            oa, ob = -s[0] * uy + s[1] * ux - off, -s[2] * uy + s[3] * ux - off
            span = abs(ob - oa)
            out = max(abs(oa), abs(ob)) - half
            if length(s) < 2 * gap + 1 and span >= HATCH_SPAN * gap and out <= HATCH_OUT * gap:
                ways[1 if a < 90 else 2].append(t)
        for w in ix.w.get(cell, ()):
            t, o = w[0] * ux + w[1] * uy, -w[0] * uy + w[1] * ux - off
            if t0 < t < t1 and abs(o) < half:
                words += 1
    m = max(L * scale / 1000, 0.01)
    gap_lim = max(HATCH_GAP[0] / scale, HATCH_GAP[1] * L)
    even = {}
    for k, ts in ways.items():
        ts = sorted(ts)
        even[k] = len(ts) >= HATCH_MIN and max(b - a for a, b in zip([t0] + ts, ts + [t1])) <= gap_lim
    return {"ways": {k: len(v) / m for k, v in ways.items() if even[k]}, "board": min(min(near.values()) / max(L, 1e-9), 1.0),
            "inner": inner, "words": words, "thick_mm": gap * scale}


def kind_of(c: dict) -> str:
    """cross, hatch (one way), board (stud: board lines inside both faces), empty, words, or split (another line)."""
    if c["inner"]:
        return "split"
    h = [v for v in c["ways"].values() if v >= HATCH_PER_M]
    if h:
        return "cross" if len(h) == 2 else "hatch"
    if c["board"] >= BOARD_SHARE and c.get("thick_mm", 0) <= STUD_MAX_MM:
        return "board"
    return "words" if c["words"] else "empty"


def pairs(segs: list[tuple], ix: Index, scale: int, keep: tuple[str, ...]) -> list[tuple]:
    """Every pair of solid lines WALL_GAP_MM apart alongside each other, judged on its own: (angle key, offset, t0,
    t1, thickness mm, kind) for the kinds kept."""
    lo, hi = WALL_GAP_MM[0] / scale, WALL_GAP_MM[1] / scale
    n_keys = round(180 / PARALLEL_DEG)
    by = defaultdict(list)
    for i, s in enumerate(segs):
        if s[4] and length(s) * scale >= MIN_RUN_MM:
            by[round(_angle(s[:4]) / PARALLEL_DEG) % n_keys].append(i)
    out = []
    for k, ids in by.items():
        mine = set(ids)
        cand = ids + by.get((k + 1) % n_keys, []) + by.get((k - 1) % n_keys, [])
        a = math.radians(k * PARALLEL_DEG)
        ux, uy = math.cos(a), math.sin(a)
        for i in ids:
            s = segs[i]
            oa = -s[0] * uy + s[1] * ux
            ia = sorted((s[0] * ux + s[1] * uy, s[2] * ux + s[3] * uy))
            for j in cand:
                if j == i or (j < i and j in mine):
                    continue
                b = segs[j]
                d = (-b[0] * uy + b[1] * ux) - oa
                if not lo <= abs(d) <= hi:
                    continue
                ib = sorted((b[0] * ux + b[1] * uy, b[2] * ux + b[3] * uy))
                t0, t1 = max(ia[0], ib[0]), min(ia[1], ib[1])
                if (t1 - t0) * scale < MIN_RUN_MM:
                    continue
                off = oa + d / 2
                kind = kind_of(band_content(ix, ux, uy, off, t0, t1, abs(d), scale))
                if kind in keep:
                    out.append((k, off, t0, t1, abs(d) * scale, kind))
    return out


def narrowest(raw: list[tuple], scale: int) -> list[tuple]:
    """Drop a pair that is two walls, not one (alongside over half the other's length): a pair whose band holds a
    narrower kept pair (two walls' faces with a radiator or a towel rail between), and a pair whose two faces each
    lie inside a narrower kept pair's band (the board lines of two stud walls with the gap between them, which reads like
    one stud wall: line, board, gap, board, line). A wall's faces are its own edges, never inside another wall."""
    by = defaultdict(list)
    for i, r in enumerate(raw):
        by[r[0]].append(i)
    drop, eps = set(), 1.0 / scale

    def along(i, j):
        return min(raw[i][3], raw[j][3]) - max(raw[i][2], raw[j][2]) > 0.5 * min(raw[i][3] - raw[i][2],
                                                                                 raw[j][3] - raw[j][2])
    for ids in by.values():
        for i in ids:
            _, oi, ai, bi, ti, _ = raw[i]
            holds = any(j != i and raw[j][4] < ti - 1e-6 and along(i, j) and
                        abs(raw[j][1] - oi) * 2 <= (ti - raw[j][4]) / scale + 1e-6 for j in ids)
            faces_in = all(any(j != i and raw[j][4] < ti - 1e-6 and along(i, j) and
                               abs(f - raw[j][1]) < raw[j][4] / 2 / scale - eps
                               for j in ids) for f in (oi - ti / 2 / scale, oi + ti / 2 / scale))
            if holds or faces_in:
                drop.add(i)
    return [r for i, r in enumerate(raw) if i not in drop]


def bands(raw: list[tuple], scale: int) -> list[dict]:
    """Pairs side by side (one angle, bands within STEP_MM, lengths overlapping) are one wall of one kind: the kind
    with the most pair length, crossed hatch before one-way (a crossed wall shows one way in its thin pairs). A pair
    holding a narrower pair is left out first (narrowest)."""
    from extract import wallruns as WR
    raw = narrowest(raw, scale)
    parent = list(range(len(raw)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    by = defaultdict(list)
    for i, r in enumerate(raw):
        by[r[0]].append(i)
    for ids in by.values():
        ids.sort(key=lambda i: raw[i][1])
        for x, i in enumerate(ids):
            _, oi, ai, bi, ti, _ = raw[i]
            for j in ids[x + 1:]:
                _, oj, aj, bj, tj, _ = raw[j]
                if (oj - oi) * scale > (ti + tj) / 2 + STEP_MM:
                    break
                if min(bi, bj) - max(ai, aj) > 0 and max(ti, tj) <= BAND_RATIO * min(ti, tj):
                    parent[find(i)] = find(j)
    comps = defaultdict(list)
    for i in range(len(raw)):
        comps[find(i)].append(raw[i])
    runs = []
    for items in comps.values():
        w = Counter()
        for r in items:
            w[r[5]] += r[3] - r[2]
        kind = "cross" if w["cross"] >= 0.3 * max(w.values()) else w.most_common(1)[0][0]
        for run in WR._walls([r[:5] for r in items], scale, step_mm=STEP_MM):
            runs.append(run | {"kind": kind})
    return runs


def _to_seg(p, l):
    """Distance from point p to segment l (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = l
    dx, dy = x1 - x0, y1 - y0
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((p[0] - x0) * dx + (p[1] - y0) * dy) / (dx * dx + dy * dy)))
    return math.dist(p, (x0 + t * dx, y0 + t * dy))


def _near(a, b):
    la, lb = a["line"], b["line"]
    return min(min(_to_seg(p, lb) for p in (la[:2], la[2:])), min(_to_seg(p, la) for p in (lb[:2], lb[2:])))


def plans(runs: list[dict], titles: list[dict], scale: int) -> list[dict]:
    """Runs near each other (PLAN_JOIN_MM) are one plan; each plan takes the nearest plan title. Small groups (under
    a tenth of the biggest) are notes, keys or details: left out."""
    parent = list(range(len(runs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    lim = PLAN_JOIN_MM / scale
    for i in range(len(runs)):
        for j in range(i + 1, len(runs)):
            if _near(runs[i], runs[j]) <= lim:
                parent[find(i)] = find(j)
    comps = defaultdict(list)
    for i in range(len(runs)):
        comps[find(i)].append(runs[i])
    groups = sorted(comps.values(), key=lambda c: -sum(r["length_m"] for r in c))
    if not groups:
        return []
    top = sum(r["length_m"] for r in groups[0])
    out = []
    for g in groups:
        if sum(r["length_m"] for r in g) < 0.1 * top:
            continue
        xs = [v for r in g for v in (r["line"][0], r["line"][2])]
        ys = [v for r in g for v in (r["line"][1], r["line"][3])]
        c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        t = min(titles, key=lambda t: math.dist(t["at"], c)) if titles else None
        out.append({"title": t["text"] if t else None, "runs": g})
    return out


def _parallel_leaf(a: dict, b: dict, scale: int) -> bool:
    la, lb = a["line"], b["line"]
    ua, ub = math.atan2(la[3] - la[1], la[2] - la[0]), math.atan2(lb[3] - lb[1], lb[2] - lb[0])
    if abs(math.sin(ua - ub)) > 0.035:
        return False
    ux, uy = math.cos(ua), math.sin(ua)
    off = abs((-(lb[0] + lb[2]) / 2 * uy + (lb[1] + lb[3]) / 2 * ux) - (-la[0] * uy + la[1] * ux))
    ia = sorted((la[0] * ux + la[1] * uy, la[2] * ux + la[3] * uy))
    ib = sorted((lb[0] * ux + lb[1] * uy, lb[2] * ux + lb[3] * uy))
    ov = min(ia[1], ib[1]) - max(ia[0], ib[0])
    return off * scale <= LEAF_GAP_MM and ov >= 0.5 * min(ia[1] - ia[0], ib[1] - ib[0])


MASONRY = ("cross", "hatch")


def sides(runs: list[dict], scale: int) -> None:
    """Each run internal, external or separating: the outline's outside (openings up to OUTSIDE_CLOSE_MM closed), then
    a leaf alongside an external leaf is external too (the inner leaf of a cavity wall). Two masonry leaves alongside
    each other inside the outline are one cavity wall, not two partitions: separating (to an integral garage, or a
    party wall). A partition is one leaf."""
    from extract import wallruns as WR
    mask = WR.outside_mask([tuple(r["line"]) for r in runs], scale, close_mm=OUTSIDE_CLOSE_MM)
    ext = [WR.is_external(r, mask, scale, band_mm=EXT_BAND_MM) for r in runs]
    for _ in range(2):
        for i, r in enumerate(runs):
            if not ext[i] and any(ext[j] and _parallel_leaf(r, runs[j], scale) for j in range(len(runs)) if j != i):
                ext[i] = True
    sep = [not ext[i] and r["kind"] in MASONRY and any(
        not ext[j] and runs[j]["kind"] in MASONRY and _parallel_leaf(r, runs[j], scale)
        for j in range(len(runs)) if j != i) for i, r in enumerate(runs)]
    for r, e, c in zip(runs, ext, sep):
        r["side"] = "external" if e else "separating" if c else "internal"


def _swatch(ix: Index, ln: dict) -> tuple[str | None, frozenset]:
    """The kind of the swatch just before a key row's words (up to 30 mm of paper, along the text's direction) and
    the lines it is made of. Each line counts once. Hatch: at least 3 diagonal strokes one way (crossed: both ways);
    a stroke square across is a box's edge, not hatch. Board: at least 3 lines alongside the words (two faces and a
    board line); two alone are a cell's edges or a rule, not a swatch. None: no swatch."""
    dx, dy = ln["dir"]
    x0, y0, x1, y1 = ln["bbox"]
    sx, sy = (x0 if dx >= 0 else x1, y0 if dy >= 0 else y1)
    h = (y1 - y0) if abs(dx) > abs(dy) else (x1 - x0)
    box = (sx - 30 * dx - h * abs(dy), sy - 30 * dy - h * abs(dx), sx - 2 * dx + h * abs(dy), sy - 2 * dy + h * abs(dx))
    bx, by_ = sorted((box[0], box[2])), sorted((box[1], box[3]))
    diag, par, used = Counter(), [], set()
    for cell in ix.near(bx, by_, 0):
        for i in ix.g.get(cell, ()):
            if i in used:
                continue
            s = ix.segs[i]
            mx, my = (s[0] + s[2]) / 2, (s[1] + s[3]) / 2
            if not (bx[0] <= mx <= bx[1] and by_[0] <= my <= by_[1]):
                continue
            used.add(i)
            a = math.degrees(math.atan2(s[3] - s[1], s[2] - s[0]) - math.atan2(dy, dx)) % 180
            if HATCH_DEG[0] < a < HATCH_DEG[1] or 180 - HATCH_DEG[1] < a < 180 - HATCH_DEG[0]:
                diag[1 if a < 90 else 2] += 1
            elif a < 3 or a > 177:
                par.append(length(s))
    ways = [k for k, v in diag.items() if v >= 3]
    if ways:
        return ("cross" if len(ways) == 2 else "hatch"), frozenset(used)
    if len(par) >= KEY_BOARD_LINES and sum(par) >= 5:
        return "board", frozenset(used)
    return None, frozenset(used)


def key_rows(data: dict, scale: int) -> list[dict]:
    """The plan key's rows: each row's words and the kind of its swatch (the lines just before the words, along the
    text's direction). Rows follow a line starting KEY, within KEY_REACH_MM. A line right under a row, starting where
    its words start, with no swatch of its own (none, or only lines of the row's swatch) is that row's words run on:
    joined, one row. A label cell (Comments, Notes ...) is not a row."""
    lines = data["lines"]
    heads = [ln for ln in lines if KEY_HEAD.match(ln["text"])]
    if not heads:
        return []
    ix = Index([s for s in data["segs"]], [])
    cand = []
    for ln in lines:
        if KEY_HEAD.match(ln["text"]) or KEY_LABEL.match(ln["text"]) or not re.search(r"[a-z]{3}", ln["text"], re.I):
            continue
        near_head = min(heads, key=lambda hd: math.dist(hd["bbox"][:2], ln["bbox"][:2]))
        if math.dist(near_head["bbox"][:2], ln["bbox"][:2]) > KEY_REACH_MM:
            continue
        dx, dy = ln["dir"]
        x0, y0, x1, y1 = ln["bbox"]
        along = x0 * dx + y0 * dy if abs(dx) >= abs(dy) else (x0 if dx >= 0 else x1) * dx + y0 * dy
        across = -x0 * dy + y0 * dx if abs(dx) >= abs(dy) else -(x0 if dy >= 0 else x1) * dy + y0 * dx
        h = (y1 - y0) if abs(dx) > abs(dy) else (x1 - x0)
        kind, used = _swatch(ix, ln)
        cand.append({"key": near_head["text"], "text": ln["text"], "kind": kind, "used": used, "along": along,
                     "across": across, "h": h, "dir": (dx, dy)})
    rows: list[dict] = []
    for c in sorted(cand, key=lambda c: (c["key"], c["across"])):
        prev = next((r for r in reversed(rows) if r["key"] == c["key"] and r["dir"] == c["dir"]
                     and abs(r["along"] - c["along"]) <= 1.5 and 0 < c["across"] - r["last"] <= KEY_WRAP * c["h"]
                     and c["used"] <= r["used"]), None)
        if prev:
            prev["row"] += " " + c["text"]
            prev["last"] = c["across"]
            continue
        if c["kind"] is None or (len(c["text"]) < 4):
            continue
        rows.append(c | {"row": c["text"], "last": c["across"]})
    return [{"key": r["key"], "row": r["row"], "kind": r["kind"]} for r in rows]


def sheet(pdf: Path, page: int = 1) -> dict:
    """One plan sheet with no CAD layers: per plan on it, wall runs by side, thickness class and kind, with the key
    rows each kind may be."""
    return from_data(read(pdf, page))


def from_data(data: dict) -> dict:
    """sheet() on what read() gives (lines, words, text lines): the tech golden L2 cases draw their plans as this."""
    from extract import schedules as SC
    scale, how = scale_of([ln["text"] for ln in data["lines"]])
    if not scale:
        return {"question": f"no scale ({how})"}
    ix = Index(data["segs"], data["words"])
    runs = bands(pairs(data["segs"], ix, scale, ("cross", "hatch", "board")), scale)
    titles = [{"text": ln["text"], "at": ((ln["bbox"][0] + ln["bbox"][2]) / 2, (ln["bbox"][1] + ln["bbox"][3]) / 2)}
              for ln in data["lines"] if TITLE.search(ln["text"])]
    keys = key_rows(data, scale)
    rows_of = defaultdict(list)
    for kr in keys:
        rows_of[kr["kind"]].append(kr["row"])
    ambiguous = sorted(k for k, v in rows_of.items() if len(v) > 1)     # one fill, two materials: the house asks
    out = []
    for p in plans(runs, titles, scale):
        sides(p["runs"], scale)
        tot, by_kind = defaultdict(float), defaultdict(float)
        for r in p["runs"]:
            tot[(r["side"], r["class"])] += r["length_m"]
            by_kind[(r["side"], r["kind"])] += r["length_m"]
        storey = SC.storey_of(p["title"])
        out.append({
            "plan_title": p["title"], "storey": storey,
            "wall_runs": [{"side": s, "class": c, "length_m": round(v, 2)} for (s, c), v in sorted(tot.items())],
            "by_kind": [{"side": s, "kind": k, "length_m": round(v, 2), "key_rows": rows_of.get(k, []),
                         **({"ambiguous": True} if k in ambiguous else {})}
                        for (s, k), v in sorted(by_kind.items())],
            "internal_wall_m": round(sum(v for (s, _), v in tot.items() if s == "internal"), 2),
            "external_wall_m": round(sum(v for (s, _), v in tot.items() if s == "external"), 2),
            "separating_wall_m": round(sum(v for (s, _), v in tot.items() if s == "separating"), 2),
            "runs": [dict(r, line=[round(v, 2) for v in r["line"]]) for r in p["runs"]]})
        amb = sorted({k for (s, k) in by_kind if s != "external" and k in ambiguous})
        if amb:
            out[-1]["doubt"] = "; ".join(
                f"fill {k!r} is {len(rows_of[k])} key rows ({' / '.join(rows_of[k])}): which material each run is "
                f"is not drawn apart; ask, never pick one" for k in amb)
    if not out:
        return {"question": "no walls found in the plan picture"}
    return {"from": "picture", "scale": scale, "scale_from": how, "key_rows": keys, "kinds_ambiguous": ambiguous,
            "plans": out, "method": {
        "pairs": f"solid black lines {WALL_GAP_MM[0]:g} to {WALL_GAP_MM[1]:g} mm apart, alongside for at least "
                 f"{MIN_RUN_MM:g} mm; kept when hatch crosses face to face (at least {HATCH_PER_M:g} strokes a metre) "
                 f"or board lines run {BOARD_INSET_MM[0]:g} to {BOARD_INSET_MM[1]:g} mm inside both faces",
        "plans": f"runs within {PLAN_JOIN_MM:g} mm are one plan, named by the nearest plan title",
        "sides": f"outside flooded with openings up to {OUTSIDE_CLOSE_MM:g} mm closed; a leaf within "
                 f"{LEAF_GAP_MM:g} mm alongside an external leaf is external; two masonry leaves inside the outline "
                 f"within {LEAF_GAP_MM:g} mm of each other are one cavity wall (separating), each leaf listed"},
        "note": "scaled from the plan picture (no CAD layers); the sheet says do not scale: confirm"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.wallpic", description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--page", type=int, default=1)
    a = ap.parse_args(argv)
    res = sheet(a.pdf, a.page)
    for p in res.get("plans") or []:
        p.pop("runs", None)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
