"""The ruler (ADR 0044, W1.34): spans read off a drawing by its scale, for rooms the house could not measure.

Plain code here, no model:
  find_drawing  - the PDF for a job by its sha256, from the drawings folder (outside git)
  scale_check   - does the printed scale bar agree with the stated scale? (rule 4: no agreement, no number)
  wall_span     - the span between the two wall faces either side of a room, from the sheet's own wall lines

Positions are mm from the top left of the page as displayed (rotation applied).

    python -m extract.ruler scale PDF PAGE
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

import pymupdf

MM_PER_PT = 25.4 / 72
WALL_PEN = 0.7          # pen width (pt) at and above which a line is taken as a wall face
FIND_WINDOW_MM = 8.0    # a wall face is looked for this far outside the reader's rough end (0.8 m at 1:100)
SCALE_TOL = 0.02        # the scale bar may differ from the stated scale by this share


def drawings_root(job: str) -> Path:
    """Where a job's drawings are: BT_DRAWINGS/<job>, else ~/bt-extract/<job> (the laptop)."""
    base = os.environ.get("BT_DRAWINGS")
    return Path(base) / job if base else Path.home() / "bt-extract" / job


def find_drawing(job: str, sha256: str) -> Path | None:
    root = drawings_root(job)
    if not root.is_dir():
        return None
    for p in sorted(root.rglob("*.pdf")):
        if hashlib.sha256(p.read_bytes()).hexdigest() == sha256:
            return p
    return None


def _words_mm(pg) -> list[tuple[str, float, float]]:
    """(text, centre x, centre y) in mm, page as displayed."""
    out = []
    m = pg.rotation_matrix
    for x0, y0, x1, y1, text, *_ in pg.get_text("words"):
        r = pymupdf.Rect(x0, y0, x1, y1) * m
        out.append((text, (r.x0 + r.x1) / 2 * MM_PER_PT, (r.y0 + r.y1) / 2 * MM_PER_PT))
    return out


def stated_scale(words: list[tuple[str, float, float]]) -> int | None:
    """The sheet's stated scale: '1:100' as one word, or '1', ':', '100' in a row."""
    texts = [w[0] for w in words]
    for t in texts:
        m = re.fullmatch(r"1:(\d{1,4})", t)
        if m:
            return int(m.group(1))
    for i in range(len(texts) - 2):
        if texts[i] == "1" and texts[i + 1] == ":" and re.fullmatch(r"\d{1,4}", texts[i + 2]):
            return int(texts[i + 2])
    return None


def scale_check(pdf: Path, page: int) -> dict:
    """{'stated', 'bar_scale', 'agrees', 'why'}. The bar: two of its labels '0' and the largest whole number of
    metres ('10.0'), on one line; their gap in mm on paper against the metres they name."""
    pg = pymupdf.open(pdf)[page]
    words = _words_mm(pg)
    stated = stated_scale(words)
    nums = [(float(t), x, y) for t, x, y in words if re.fullmatch(r"\d{1,3}\.\d", t)]
    best = None
    for v0, x0, y0 in (n for n in nums if n[0] == 0.0):
        for v1, x1, y1 in nums:
            if v1 <= 0 or abs(y1 - y0) > 1.0:
                continue
            gap_mm = abs(x1 - x0)
            if gap_mm < 5:
                continue
            bar = v1 * 1000 / gap_mm
            if best is None or v1 > best[0]:
                best = (v1, bar)
    if stated is None:
        return {"stated": None, "bar_scale": best and round(best[1], 1), "agrees": False, "why": "no stated scale"}
    if best is None:
        return {"stated": stated, "bar_scale": None, "agrees": False, "why": "no scale bar found"}
    err = abs(best[1] - stated) / stated
    return {"stated": stated, "bar_scale": round(best[1], 1), "agrees": err <= SCALE_TOL,
            "why": f"bar {best[1]:.1f} against stated {stated}: {100 * err:.1f}% apart"}


THIN_PEN = 0.4          # external walls may share this pen with furniture: kept only as part of a wall pair
WALL_THICK_M = (0.10, 0.45)   # a wall's two faces are this far apart (real metres)
THIN_MIN_M = 1.0        # a thin-pen face must be at least this long (real metres)
SLIDE_MM = [0.0] + [s * d for s in (0.5, 1, 1.5, 2, 3, 4, 5, 6) for d in (1, -1)]   # along the wall, past openings


def _segments(pg, lo: float, hi: float = 99.0) -> list[tuple[float, float, float, float]]:
    m = pg.rotation_matrix
    out = []
    for dr in pg.get_drawings():
        if not lo <= (dr.get("width") or 0) < hi:
            continue
        for it in dr["items"]:
            if it[0] == "l":
                pairs = [(it[1], it[2])]
            elif it[0] == "re":
                r = it[1]
                pairs = [(r.tl, r.tr), (r.tr, r.br), (r.br, r.bl), (r.bl, r.tl)]
            elif it[0] == "qu":
                q = it[1]
                pairs = [(q.ul, q.ur), (q.ur, q.lr), (q.lr, q.ll), (q.ll, q.ul)]
            else:
                continue
            for a, b in pairs:
                a, b = a * m, b * m
                out.append((a.x * MM_PER_PT, a.y * MM_PER_PT, b.x * MM_PER_PT, b.y * MM_PER_PT))
    return out


def _across(segs, along: str, at: float) -> list[tuple[float, float, float]]:
    """Lines that cross the measuring line: (position along the span, extent start, extent end)."""
    out = []
    for x0, y0, x1, y1 in segs:
        if along == "x" and abs(x0 - x1) < 0.3 and min(y0, y1) - 0.3 <= at <= max(y0, y1) + 0.3:
            out.append(((x0 + x1) / 2, min(y0, y1), max(y0, y1)))
        elif along == "y" and abs(y0 - y1) < 0.3 and min(x0, x1) - 0.3 <= at <= max(x0, x1) + 0.3:
            out.append(((y0 + y1) / 2, min(x0, x1), max(x0, x1)))
    return out


def _faces(thick, thin, along: str, at: float, mid: float, scale: int) -> list[float]:
    """Wall faces on the measuring line: every thick-pen line, and a thin-pen line only when it is long and has a
    partner one wall thickness away on the side away from the room (so a bath rim or a wardrobe is not a wall)."""
    k = scale / 1000
    faces = [p for p, _, _ in _across(thick, along, at)]
    cands = [c for c in _across(thin, along, at) if (c[2] - c[1]) * k >= THIN_MIN_M]
    for p, a, b in cands:
        out = 1 if p > mid else -1
        for q, c, d in cands:
            gap = (q - p) * out * k
            if WALL_THICK_M[0] <= gap <= WALL_THICK_M[1] and min(b, d) - max(a, c) > 0:
                faces.append(p)
                break
    return faces


def wall_span(pdf: Path, page: int, along: str, at_mm: float, from_mm: float, to_mm: float, scale: int) -> float | None:
    """Metres between the wall faces either side of the middle of a rough span, on the line `at_mm`.
    along 'x': a span left to right at height at_mm; 'y': top to bottom at x = at_mm. When a side has no face there
    (a door or a window), the line slides along the wall, nearest first. None when no line finds both faces."""
    pg = pymupdf.open(pdf)[page]
    thick, thin = _segments(pg, WALL_PEN), _segments(pg, THIN_PEN, WALL_PEN)
    mid = (from_mm + to_mm) / 2
    win = FIND_WINDOW_MM * 100 / scale
    for d in SLIDE_MM:
        faces = _faces(thick, thin, along, at_mm + d * 100 / scale, mid, scale)
        lo = [c for c in faces if min(from_mm, to_mm) - win <= c < mid]
        hi = [c for c in faces if mid < c <= max(from_mm, to_mm) + win]
        if lo and hi:
            return round((min(hi) - max(lo)) * scale / 1000, 3)
    return None


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    if len(a) == 3 and a[0] == "scale":
        print(scale_check(Path(a[1]), int(a[2])))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
