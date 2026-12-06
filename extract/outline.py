"""P121 step 6: a storey's outer wall girth and footprint from the plan's own wall lines.

Code draws the wall and opening lines on a coarse grid (PX_MM real mm a cell), closes gaps up to CLOSE_MM (door and
window gaps no opening layer fills), floods the outside in from the edge, keeps the biggest building, opens it
back by the same amount, and walks its edge. The edge is straightened (Douglas-Peucker, within one cell) so a splayed
wall counts its true length, not a staircase. Girth is the outer face, openings included (gross), as a take-off
measures it. A jagged result (girth squared over footprint above LEAK_RATIO) is
marked as doubt: the outside got in. A courtyard is not reached from the edge, so its walls are not in the girth (said in the result).

    python -m extract.outline PDF [--page 1] --wall NAME [--wall ...] [--opening NAME ...]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path

from extract.vectors import Seg, clip, scale_of, segments_by_layer

PX_MM = 100          # real mm a grid cell: 50 m of building is 500 cells
LEAK_RATIO = 35      # girth squared over footprint: a square is 16, real plans 20-25 (F-008, F-011, F-012); a
                     # shape the outside got into through a wide gap is jagged and far above (F-005 GF: 101)
CLOSE_MM = 2500      # gaps up to this wide are closed: glazed doors on no opening layer (F-012); a notch narrower
                     # than this is closed too and its sides drop out of the girth


def _raster(segs: list[Seg], scale: int, pad: int) -> tuple[list[bytearray], float, float, float]:
    cell = PX_MM / scale                                   # paper mm a cell
    xs = [v for s in segs for v in (s[0], s[2])]
    ys = [v for s in segs for v in (s[1], s[3])]
    x0, y0 = min(xs) - pad * cell, min(ys) - pad * cell
    w = int((max(xs) - x0) / cell) + pad + 2
    h = int((max(ys) - y0) / cell) + pad + 2
    g = [bytearray(w) for _ in range(h)]
    for s in segs:
        n = max(1, int(math.hypot(s[2] - s[0], s[3] - s[1]) / cell * 2))
        for i in range(n + 1):
            t = i / n
            g[int((s[1] + t * (s[3] - s[1]) - y0) / cell)][int((s[0] + t * (s[2] - s[0]) - x0) / cell)] = 1
    return g, x0, y0, cell


def _grow(g: list[bytearray], k: int, value: int) -> list[bytearray]:
    """Square grow (value=1, dilate) or shrink (value=0, erode) by k cells: separable, rows then columns."""
    def line(a: bytearray) -> bytearray:
        n, out, last = len(a), bytearray(len(a)) if value else bytearray(b"\1" * len(a)), -10 ** 9
        near = [10 ** 9] * n
        for i in range(n):
            if a[i] == value:
                last = i
            near[i] = i - last
        last = 10 ** 9
        for i in range(n - 1, -1, -1):
            if a[i] == value:
                last = i
            if min(near[i], last - i) <= k:
                out[i] = value
        return out
    rows = [line(r) for r in g]
    cols = [line(bytearray(r[x] for r in rows)) for x in range(len(rows[0]))]
    return [bytearray(c[y] for c in cols) for y in range(len(rows))]


def _flood(g: list[bytearray], starts, inside) -> list[bytearray]:
    h, w = len(g), len(g[0])
    seen = [bytearray(w) for _ in range(h)]
    q = deque()
    for x, y in starts:
        if inside(x, y) and not seen[y][x]:
            seen[y][x] = 1
            q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and inside(nx, ny):
                seen[ny][nx] = 1
                q.append((nx, ny))
    return seen


def _biggest(b: list[bytearray]) -> tuple[list[bytearray], int]:
    h, w = len(b), len(b[0])
    lab = [[0] * w for _ in range(h)]
    sizes = [0]
    for y in range(h):
        for x in range(w):
            if b[y][x] and not lab[y][x]:
                n, q = len(sizes), deque([(x, y)])
                lab[y][x], c = n, 0
                while q:
                    cx, cy = q.popleft()
                    c += 1
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and b[ny][nx] and not lab[ny][nx]:
                            lab[ny][nx] = n
                            q.append((nx, ny))
                sizes.append(c)
    if len(sizes) == 1:
        return b, 0
    best = max(range(1, len(sizes)), key=sizes.__getitem__)
    return [bytearray(1 if v == best else 0 for v in r) for r in lab], sizes[best]


def _loops(b: list[bytearray]) -> list[list[tuple[int, int]]]:
    """Cell-edge loops round the filled cells, filled side on the left."""
    h, w = len(b), len(b[0])
    on = lambda x, y: 0 <= x < w and 0 <= y < h and b[y][x]
    nxt: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for y in range(h):
        for x in range(w):
            if not b[y][x]:
                continue
            for (dx, dy), a, z in (((0, -1), (x, y), (x + 1, y)), ((1, 0), (x + 1, y), (x + 1, y + 1)),
                                   ((0, 1), (x + 1, y + 1), (x, y + 1)), ((-1, 0), (x, y + 1), (x, y))):
                if not on(x + dx, y + dy):
                    nxt.setdefault(a, []).append(z)
    loops = []
    while nxt:
        a = next(iter(nxt))
        loop, cur = [a], a
        while True:
            outs = nxt.get(cur)
            if not outs:
                break
            z = outs.pop()
            if not outs:
                del nxt[cur]
            if z == a:
                break
            loop.append(z)
            cur = z
        loops.append(loop)
    return loops


def _dp(pts: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    L = math.hypot(bx - ax, by - ay) or 1e-9
    i, d = max(((i, abs((bx - ax) * (ay - p[1]) - (ax - p[0]) * (by - ay)) / L) for i, p in enumerate(pts[1:-1], 1)),
               key=lambda t: t[1])
    if d <= tol:
        return [pts[0], pts[-1]]
    return _dp(pts[: i + 1], tol)[:-1] + _dp(pts[i:], tol)


def _perimeter(loop: list[tuple[int, int]], tol: float = 1.0) -> float:
    far = max(range(len(loop)), key=lambda i: (loop[i][0] - loop[0][0]) ** 2 + (loop[i][1] - loop[0][1]) ** 2)
    ring = loop + [loop[0]]
    poly = _dp(ring[: far + 1], tol)[:-1] + _dp(ring[far:], tol)
    return sum(math.dist(poly[i], poly[i + 1]) for i in range(len(poly) - 1))


def frame_of(segs: list[Seg], scale: int, margin_mm: float = 3000) -> tuple[float, float, float, float]:
    """Where most of the wall lines are (1st to 99th percentile of ends), plus a margin: a far legend or title block
    on the same layer falls outside."""
    xs = sorted(v for s in segs for v in (s[0], s[2]))
    ys = sorted(v for s in segs for v in (s[1], s[3]))
    lo, hi, m = len(xs) // 100, len(xs) - 1 - len(xs) // 100, margin_mm / scale
    return xs[lo] - m, ys[lo] - m, xs[hi] + m, ys[hi] + m


def outline(segs: list[Seg], scale: int, close_mm: float = CLOSE_MM,
            frame: tuple[float, float, float, float] | None = None) -> dict:
    """Outer girth (m, gross of openings) and footprint (m2) of the biggest walled shape the lines make."""
    if frame:
        segs = [c for c in (clip(s, frame) for s in segs) if c]
    if not segs:
        return {"girth_m": None, "area_m2": None, "why": "no lines"}
    k = max(1, math.ceil(close_mm / 2 / PX_MM))
    g, *_ = _raster(segs, scale, pad=k + 2)
    h, w = len(g), len(g[0])
    walls = _grow(g, k, 1)
    edge = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + [(0, y) for y in range(h)] + \
           [(w - 1, y) for y in range(h)]
    out = _flood(walls, edge, lambda x, y: not walls[y][x])
    bld, _ = _biggest([bytearray(0 if o else 1 for o in r) for r in out])
    bld = _grow(bld, k, 0)
    bld, n = _biggest(bld)
    loops = _loops(bld)
    girth = max((_perimeter(lp) for lp in loops), default=0.0)
    # a line fills its whole cell, so the shape stands half a cell proud of the face all round: take it back
    girth_m = (girth - 4) * PX_MM / 1000
    area = n * (PX_MM / 1000) ** 2 - girth * PX_MM / 1000 * PX_MM / 2000
    ratio = round(girth_m ** 2 / area, 1) if area > 0 else None
    res = {"girth_m": round(girth_m, 2), "area_m2": round(area, 1), "shape_ratio": ratio,
            "cell_mm": PX_MM, "closed_mm": close_mm, "note": "outer face, gross; courtyard walls not included"}
    if ratio is None or ratio > LEAK_RATIO:
        res["doubt"] = "jagged shape: the outside got in through a gap wider than the closing; look at the plan"
    return res


def measure(pdf: Path, page: int, walls: list[str], openings: list[str] = ()) -> dict:
    """Wall layers set the frame; wall and opening lines inside it make the shape."""
    segs, texts = segments_by_layer(pdf, page)
    scale, how = scale_of(texts)
    if not scale:
        return {"file": pdf.name, "page": page, "question": f"no scale on the sheet ({how})"}
    wall = [s for lay in walls for s in segs.get(lay, [])]
    if not wall:
        return {"file": pdf.name, "page": page, "question": "no wall lines on the layers given"}
    picked = wall + [s for lay in openings for s in segs.get(lay, [])]
    return {"file": pdf.name, "page": page, "scale": scale, "walls": list(walls), "openings": list(openings),
            **outline(picked, scale, frame=frame_of(wall, scale))}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.outline", description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--wall", action="append", required=True)
    ap.add_argument("--opening", action="append", default=[])
    a = ap.parse_args(argv)
    print(json.dumps(measure(a.pdf, a.page, a.wall, a.opening), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
