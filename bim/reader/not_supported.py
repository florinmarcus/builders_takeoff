"""What the drawing reader does not support, in one list, and the check that stops a run on it before anything is measured or asked of the AI.

Plain code, no AI. Design: architecture/design/bim-reader.md, "Built, and not supported".
"""
from __future__ import annotations

from pathlib import Path

from bim.faults import Unreadable
from bim.reader.tolerances import TOL

NOT_SUPPORTED = {                                             # name: (what, parking row); the design page's table, held equal by a test
    "walls in a picture": ("the plan's walls are a picture", "P219"),
    "page is a picture": ("the page is a scan or a picture", "P219"),
    "no readable words": ("no words that code can read", "P271"),
    "too much in no room": ("a floor with over a quarter as much in no room as in its rooms", "P1466"),   # after it is read: `bim/run/refusals.py`
}
MARK_MM = 10.0                                                # paper mm: a mark (a line, a hatch, a grey wall) is thinner, a floor colour wider
DPI = 150


class NotSupported(Unreadable):
    """Something we have not built. Raised by code, with a name from the list, so that nothing after it makes up an answer."""

    def __init__(self, name: str, file: Path | str, page: int, why: str) -> None:
        if name not in NOT_SUPPORTED:
            raise ValueError(f"{name!r} is not on the list of what is not supported")
        self.name, self.file, self.page, self.why = name, Path(file).name, page, why
        self.what, self.parking = NOT_SUPPORTED[name]
        super().__init__(f"Not supported: {self.what}. {self.file}, page {page}: {why} ({self.parking}).")


def check(pdf: Path | str, page: int, box_mm) -> None:
    """Raises `NotSupported` when the plan in `box_mm` (paper mm, the sheet as displayed) cannot be read. `page` counts from 0."""
    import pymupdf
    pictures, lines = marks(pdf, page, box_mm)
    if pictures > lines:
        drawn = bool(pymupdf.open(pdf)[page].get_drawings())
        raise NotSupported("walls in a picture" if drawn else "page is a picture", pdf, page + 1, (
            f"of the plan's lines and walls, {100 * pictures / (pictures + lines):.0f}% are in pictures, where code cannot measure them") if drawn else "it has no drawn line")
    if not any(c.isalnum() for w in pymupdf.open(pdf)[page].get_text("words") for c in w[4]):
        raise NotSupported("no readable words", pdf, page + 1, "it has no letter or digit as text; its lettering may be drawn as lines")


def marks(pdf: Path | str, page: int, box_mm) -> tuple[float, float]:
    """The paper that marks cover in the box, mm2: in the page's pictures, and in its drawn lines. A page with no picture: (0, 0), as nothing need be weighed."""
    import pymupdf
    if not pymupdf.open(pdf)[page].get_image_info():
        return 0.0, 0.0
    return _marks(pdf, page, box_mm, pictures=True), _marks(pdf, page, box_mm, pictures=False)


def _marks(pdf, page, box_mm, pictures: bool) -> float:
    import numpy as np
    import pymupdf
    pg = pymupdf.open(pdf)[page]
    box = pymupdf.Rect(*(v * 72 / 25.4 for v in box_mm)) * pg.derotation_matrix
    pg.set_rotation(0)
    pg.add_redact_annot(pg.rect, fill=False)
    pg.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE if pictures else pymupdf.PDF_REDACT_IMAGE_REMOVE, text=pymupdf.PDF_REDACT_TEXT_REMOVE,
                        graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED if pictures else pymupdf.PDF_REDACT_LINE_ART_NONE)
    pix = pg.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY, alpha=False, clip=box)
    grey = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w]
    k = round(MARK_MM / 25.4 * DPI)                           # wipe out what is dark and thinner than k: lightest near each pixel, then darkest near that
    wiped = _near(_near(grey, k, np.maximum)[::-1, ::-1], k, np.minimum)[::-1, ::-1]
    return float((wiped.astype(int) - grey > (1 - TOL["pixel_ink"]) * 255).sum()) * (25.4 / DPI) ** 2


def _near(grey, k: int, pick):
    """Each pixel becomes the lightest or darkest (`pick`) of the k x k pixels from it on, by doubling."""
    for axis in (0, 1):
        a, span = grey.swapaxes(0, axis).copy(), 1
        while span < k:
            s = min(span, k - span)
            a[:-s] = pick(a[:-s], a[s:])
            span += s
        grey = a.swapaxes(0, axis)
    return grey
