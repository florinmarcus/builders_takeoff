"""Print a sheet drawn as SVG to a PDF page, the way a firm's PDF can come: as vectors, or as a picture with its text
kept as vectors on top (F-002's ground floor). Apart from the drawing reader: tests and the AI-mode run use it to
give the reader the same drawing in both media (design: bim-reader.md, "Picture pages: walls found from pixels").
Needs PyMuPDF (`uv sync --group bim`).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

MEDIA = ("vector", "picture")
SVG = "{http://www.w3.org/2000/svg}"


def text_only(svg: bytes) -> bytes:
    """The same SVG with every element that is not text, or does not hold text, taken out."""
    root = ET.fromstring(svg)

    def keep(el) -> bool:
        for child in list(el):
            if not keep(child):
                el.remove(child)
        return el.tag == SVG + "text" or len(el) > 0
    keep(root)
    return ET.tostring(root)


def print_pdf(svg: bytes, medium: str = "vector", dpi: int = 150, jpeg: int | None = None) -> bytes:
    """One PDF page. `vector`: the SVG as it is. `picture`: the whole sheet printed to one grey picture at `dpi`
    (saved as JPEG at quality `jpeg` when given), its text again as vectors on top."""
    import pymupdf
    if medium not in MEDIA:
        raise ValueError(f"medium {medium!r}: one of {MEDIA}")
    drawn = pymupdf.open(stream=svg, filetype="svg")
    if medium == "vector":
        return drawn.convert_to_pdf()
    pix = drawn[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    out = pymupdf.open()
    page = out.new_page(width=drawn[0].rect.width, height=drawn[0].rect.height)
    if jpeg:
        page.insert_image(page.rect, stream=pix.tobytes("jpeg", jpg_quality=jpeg))
    else:
        page.insert_image(page.rect, pixmap=pix)
    text = pymupdf.open(stream=pymupdf.open(stream=text_only(svg), filetype="svg").convert_to_pdf(), filetype="pdf")
    page.show_pdf_page(page.rect, text, 0)
    return out.tobytes()
