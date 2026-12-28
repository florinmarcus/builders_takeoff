"""One elevation or section as the level finders see it: its text items with their places, its straight lines and its
small filled shapes (arrow heads, dots), cut to the drawing's box. Plain code, no AI.

Paper mm in the page as it is shown (a turned page is turned back, so up is up), origin top-left, y down. Design:
architecture/design/bim-reader-job.md, "Level finders as built".
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from bim.reader.sheet_vectors import MM_PER_PT, Outline, Segment, read_vectors
from bim.reader.tolerances import TOL

Pt = tuple[float, float]
Box = tuple[float, float, float, float]      # x0, y0, x1, y1


@dataclass(frozen=True)
class TextItem:
    """One line of text as the page holds it. `id` is its place in the page's own reading order."""
    id: int
    text: str
    box: Box
    height: float             # letter size, paper mm
    turned: bool              # runs up or down the page
    sloping: bool = False     # runs neither across nor up the page
    way: tuple[int, int] = (1, 0)      # where the reading goes: right, or down (0, 1), left (-1, 0), up (0, -1)

    @property
    def centre(self) -> Pt:
        return ((self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2)


@dataclass(frozen=True)
class Blob:
    """A small filled shape: an arrow head or a dot. `tip` is a head's point, a dot's middle."""
    box: Box
    tip: Pt


@dataclass(frozen=True)
class LevelSheet:
    drawing: str
    page: int                 # 1-based
    box: Box
    scale: int | None         # given by hand; None: nothing is checked against the paper
    texts: tuple[TextItem, ...]
    segments: tuple[Segment, ...]
    blobs: tuple[Blob, ...] = ()

    @property
    def text_readable(self) -> bool:
        """False: not one text item in the box (a picture, or lettering drawn as outlines). No printed height found
        there means "code cannot read it", never "nothing is printed"."""
        return bool(self.texts)


def _inside(p: Pt, box: Box) -> bool:
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def _cut(a: Pt, b: Pt, box: Box) -> tuple[Pt, Pt] | None:
    """The part of a line inside the box, or None (Liang-Barsky)."""
    lo, hi = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - box[0]), (dx, box[2] - a[0]), (-dy, a[1] - box[1]), (dy, box[3] - a[1])):
        if p == 0:
            if q < 0:
                return None
        elif p < 0:
            lo = max(lo, q / p)
        else:
            hi = min(hi, q / p)
    if lo > hi:
        return None
    if lo == 0.0 and hi == 1.0:
        return a, b
    return (a[0] + lo * dx, a[1] + lo * dy), (a[0] + hi * dx, a[1] + hi * dy)


def read_level_sheet(pdf: Path, page: int, box: Box | None, scale: int | None, drawing: str) -> LevelSheet:
    """`page` is 0-based; `box` None is the whole page. Needs PyMuPDF (`uv sync --group bim`)."""
    import pymupdf

    pg = pymupdf.open(pdf)[page]
    turn = pg.rotation_matrix

    def shown(x: float, y: float) -> Pt:
        q = pymupdf.Point(x, y) * turn
        return round(q.x * MM_PER_PT, 4), round(q.y * MM_PER_PT, 4)

    def shown_box(r) -> Box:
        a, b = shown(r[0], r[1]), shown(r[2], r[3])
        return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])

    box = box or (0.0, 0.0, pg.rect.width * MM_PER_PT, pg.rect.height * MM_PER_PT)
    return LevelSheet(drawing, page + 1, box, scale, _texts(pg, shown_box, turn, box),
                      _segments(pdf, page, shown, box), _blobs(pg, shown, shown_box, box))


def page_texts(pg) -> tuple[TextItem, ...]:
    """Every text line of an open page, without its lines and shapes."""
    import pymupdf

    turn = pg.rotation_matrix

    def shown_box(r) -> Box:
        q = pymupdf.Rect(r) * turn
        q.normalize()
        return tuple(round(v * MM_PER_PT, 4) for v in q)
    everywhere = (0.0, 0.0, pg.rect.width * MM_PER_PT, pg.rect.height * MM_PER_PT)
    return _texts(pg, shown_box, turn, everywhere)


def _texts(pg, shown_box: Callable, turn, box: Box) -> tuple[TextItem, ...]:
    out, n = [], 0
    for block in pg.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            words = " ".join("".join(s["text"] for s in line["spans"]).split())
            if not words:
                continue
            n += 1
            dx, dy = line["dir"]
            x, y = dx * turn.a + dy * turn.c, dx * turn.b + dy * turn.d
            across, up = abs(x), abs(y)
            item = TextItem(n, words, shown_box(line["bbox"]), max(s["size"] for s in line["spans"]) * MM_PER_PT,
                            up > across, min(across, up) > TOL["text_slope"], (0, 1 if y > 0 else -1) if up > across else (1 if x > 0 else -1, 0))
            if _inside(item.centre, box):
                out.append(item)
    return tuple(out)


def _segments(pdf: Path, page: int, shown: Callable, box: Box) -> tuple[Segment, ...]:
    vec = read_vectors(pdf, page)
    pairs = [(s.a, s.b, s.width, s.path) for s in vec.segments]
    pairs += [(a, b, o.width, o.path) for o in vec.outlines if not _is_mask(o)
              for a, b in zip(o.corners, o.corners[1:] + o.corners[:1])]
    out = []
    for a, b, width, path in pairs:
        cut = _cut(shown(a[0] / MM_PER_PT, a[1] / MM_PER_PT), shown(b[0] / MM_PER_PT, b[1] / MM_PER_PT), box)
        if cut:
            out.append(Segment(cut[0], cut[1], width, path))
    return tuple(out)


def _is_mask(o: Outline) -> bool:
    """A white shape with no line round it, laid under a text: nothing is drawn there."""
    return o.width == 0 and o.fill is not None and min(o.fill) >= TOL["white"]


def _tip(points: list[Pt], box: Box) -> Pt:
    """A head is a triangle: its point is the corner farthest from the middle of its corners. Anything else: the
    middle of its box."""
    corners = list(dict.fromkeys(points))
    if len(corners) != 3:
        return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    mid = (sum(p[0] for p in corners) / 3, sum(p[1] for p in corners) / 3)
    return max(corners, key=lambda p: math.dist(p, mid))


def _blobs(pg, shown: Callable, shown_box: Callable, box: Box) -> tuple[Blob, ...]:
    out, most = [], TOL["dim_end_mm"]
    for d in pg.get_drawings():
        if not d.get("fill"):
            continue
        b = shown_box(d["rect"])
        if 0 < max(b[2] - b[0], b[3] - b[1]) <= most and _inside((b[0], b[1]), box):
            straight = all(i[0] == "l" for i in d["items"])
            points = [shown(p.x, p.y) for i in d["items"] if i[0] == "l" for p in i[1:3]] if straight else []
            out.append(Blob(b, _tip(points, b)))
    return tuple(out)
