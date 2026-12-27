"""One page of an upload as it is seen: its words with their places, and where ink lies thick (drawing reader, a whole job, step 1).

Thick ink is a wall or a hatch; one dimension line or a table's rule is less. Read off the page's picture with its words painted out, so a page of
lines and a page that is a picture go the same way. Paper mm on the page as displayed, y down.
Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from bim.reader.job.level_sheet import TextItem, page_texts

MM = 25.4 / 72
PX_MM = 4
CELL_MM = 2
INK = (30, 10)                  # of 255: so much darker than the paper is ink; the second only on a page where the first shows no drawing
THICK = 0.12                    # share of ink in the 6 mm round a square
JOIN_MM = 8.0                   # patches this close are one drawing
SMALL_MM = 25.0                 # a patch smaller than this both ways is no drawing
DRAWING_MM = 60.0               # a drawing is so large both ways
PAPERS = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297)}
PAPER_PCT = 2.0

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class PageView:
    file: str
    page: int                     # 1-based
    width: float
    height: float
    texts: tuple[TextItem, ...]
    pictures: int                 # images on the page
    share: np.ndarray = field(compare=False, repr=False)      # how much of each 2 mm square is ink, the words painted out
    pale: np.ndarray = field(compare=False, repr=False)       # the same, pale lines counted

    @property
    def paper(self) -> str:
        return paper_of(self.width, self.height)

    def patches(self, blank: Sequence[Box] = ()) -> tuple[Box, ...]:
        """Where ink lies thick, largest first; `blank`: parts of the page that are not looked at (the title block)."""
        for share in (self.share, self.pale):
            got = patches_of(thick(share, blank))
            if any(min(b[2] - b[0], b[3] - b[1]) >= DRAWING_MM for b in got):
                return got
        return got

    def weight(self) -> tuple[int, float, str]:
        """How much is on the page: words, then ink; and last its content, so that two pages are always in one order, whatever file they came in."""
        mark = hashlib.sha256(repr([(t.text, [round(v, 1) for v in t.box]) for t in self.texts]).encode() + self.share.tobytes() + self.pale.tobytes())
        return len(self.texts), round(float(self.share.sum()), 1), mark.hexdigest()

    def same_as(self, other: PageView) -> bool:
        """The same words in the same places, and the same ink."""
        return [(t.text, t.box) for t in self.texts] == [(t.text, t.box) for t in other.texts] and self.share.shape == other.share.shape and all(
            np.abs(x - y).max(initial=0) < 0.02 for x, y in ((self.share, other.share), (self.pale, other.pale)))


def paper_of(w: float, h: float) -> str:
    """The A size a page is, within 2%, or ''."""
    short, long = sorted((w, h))
    return next((n for n, (a, b) in PAPERS.items() if abs(short / a - 1) <= PAPER_PCT / 100 and abs(long / b - 1) <= PAPER_PCT / 100), "")


def ink_share(grey: np.ndarray, words: Sequence[Box], darker: int) -> np.ndarray:
    """How much of each 2 mm square is ink. The paper is the commonest grey, so a pale line counts and a grey scan is not all ink."""
    ink = grey < int(np.bincount(grey.ravel(), minlength=256).argmax()) - darker
    for x0, y0, x1, y1 in words:
        ink[max(0, int(y0 * PX_MM)):int(y1 * PX_MM) + 1, max(0, int(x0 * PX_MM)):int(x1 * PX_MM) + 1] = False
    c = PX_MM * CELL_MM
    h, w = (n // c for n in ink.shape)
    return ink[:h * c, :w * c].reshape(h, c, w, c).mean((1, 3)).astype(np.float32)


def thick(share: np.ndarray, blank: Sequence[Box] = ()) -> np.ndarray:
    """2 mm squares with thick ink round them."""
    share = share.copy()
    for x0, y0, x1, y1 in blank:
        share[max(0, int(y0 / CELL_MM)):int(y1 / CELL_MM) + 1, max(0, int(x0 / CELL_MM)):int(x1 / CELL_MM) + 1] = 0
    h, w = share.shape
    share = np.pad(share, 1)
    round_ = sum(share[1 + i:h + 1 + i, 1 + j:w + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
    return round_ >= THICK


def patches_of(cells: np.ndarray) -> tuple[Box, ...]:
    """The squares joined over gaps of up to 8 mm, as boxes in paper mm; boxes that lie in one another are one."""
    reach = int(JOIN_MM // CELL_MM)
    left = {(int(r), int(c)) for r, c in zip(*np.nonzero(cells), strict=True)}
    boxes = []
    while left:
        todo, seen = [left.pop()], []
        while todo:
            r, c = todo.pop()
            seen.append((r, c))
            near = [(r + i, c + j) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1) if (r + i, c + j) in left]
            left.difference_update(near)
            todo += near
        rs, cs = [r for r, _ in seen], [c for _, c in seen]
        boxes.append((min(cs) * CELL_MM, min(rs) * CELL_MM, (max(cs) + 1) * CELL_MM, (max(rs) + 1) * CELL_MM))
    boxes = _joined(boxes)
    return tuple(sorted((b for b in boxes if max(b[2] - b[0], b[3] - b[1]) >= SMALL_MM), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])))


def _joined(boxes: list[Box]) -> list[Box]:
    """A box whose middle lies in a larger one is a part of it."""
    out: list[Box] = []
    for b in sorted(boxes, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])):
        mid = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        i = next((i for i, o in enumerate(out) if o[0] <= mid[0] <= o[2] and o[1] <= mid[1] <= o[3]), None)
        if i is None:
            out.append(b)
        else:
            out[i] = hull([out[i], b])
    return out


def hull(boxes) -> Box:
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return min(x0), min(y0), max(x1), max(y1)


def view(pdf: Path, page: int, doc=None) -> PageView:
    """`page` is 0-based. Needs PyMuPDF (`uv sync --group bim`)."""
    import pymupdf

    pg = (doc or pymupdf.open(pdf))[page]
    texts = page_texts(pg)
    pm = pg.get_pixmap(matrix=pymupdf.Matrix(PX_MM * MM, PX_MM * MM), colorspace=pymupdf.csGRAY, alpha=False)
    grey = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width]
    return PageView(pdf.name, page + 1, pg.rect.width * MM, pg.rect.height * MM, texts, len(pg.get_images()),
                    *(ink_share(grey, [t.box for t in texts], d) for d in INK))


__all__ = ["Box", "PageView", "hull", "ink_share", "paper_of", "patches_of", "thick", "view"]
