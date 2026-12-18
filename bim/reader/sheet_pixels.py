"""A plan sheet's pictures as pixels: the page rendered with its lines and text taken out (drawing reader).

Plain code, no AI. Same frame as the vectors (`sheet_vectors`): the page unturned, paper mm, origin top-left, y down;
pixel (row r, column c) covers paper mm [c, c + 1] x [r, r + 1] times 25.4 / dpi. A page with no picture is BLANK.
Design: architecture/design/bim-reader.md, "Picture pages: walls found from pixels".
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bim.reader.tolerances import TOL


@dataclass(frozen=True, eq=False)
class PagePixels:
    grey: object | None        # numpy uint8 array, rows x columns, 0 black .. 255 white; None: no picture
    dpi: int

    @property
    def mm_per_px(self) -> float:
        return 25.4 / self.dpi

    def __eq__(self, other) -> bool:
        return isinstance(other, PagePixels) and self.dpi == other.dpi and (
            self.grey is other.grey or (self.grey is not None and other.grey is not None
                                        and self.grey.shape == other.grey.shape and bool((self.grey == other.grey).all())))

    def __hash__(self) -> int:
        return hash((self.dpi, None if self.grey is None else self.grey.shape))


BLANK = PagePixels(None, 0)


def dpi_for(scale: int | None) -> int:
    """`pixel_dpi` at 1:50, finer in step with the scale so one pixel is the same size on the building (300 dpi at
    1:100), at most `pixel_dpi_max`; no scale: the 1:50 value."""
    return min(int(TOL["pixel_dpi_max"]), round(TOL["pixel_dpi"] * (scale or 50) / 50))


def read_pixels(pdf: Path, page: int = 0, dpi: int | None = None, scale: int | None = None) -> PagePixels:
    """The page's pictures (embedded images) only, grey, at `dpi` (default: `dpi_for(scale)`). Needs PyMuPDF and
    numpy (`uv sync --group bim`)."""
    import numpy as np
    import pymupdf

    doc = pymupdf.open(pdf)
    pg = doc[page]
    if not pg.get_images():
        return BLANK
    pg.set_rotation(0)                     # the vectors' frame: get_drawings() gives the page unturned
    pg.add_redact_annot(pg.rect)
    pg.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED,
                        text=pymupdf.PDF_REDACT_TEXT_REMOVE)
    dpi = int(dpi or dpi_for(scale))
    pix = pg.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    grey = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w].copy()
    return PagePixels(grey, dpi)
