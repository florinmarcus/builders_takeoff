"""A plan's text lines and where they stand on the sheet as displayed, paper mm, x right, y down. Needs PyMuPDF (`uv sync --group bim`)."""
from __future__ import annotations

import pymupdf

from bim.reader.job.room_names import Text

MM = 25.4 / 72


def displayed(page):
    """A function from the reader's frame (paper mm, page not turned) to the sheet as displayed (paper mm)."""
    m = page.rotation_matrix

    def f(p):
        q = pymupdf.Point(p[0] / MM, p[1] / MM) * m
        return (q.x * MM, q.y * MM)
    return f


def text_lines(page):
    m = page.rotation_matrix
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if t:
                r = pymupdf.Rect(ln["bbox"]) * m
                r.normalize()
                out.append({"text": t, "box": [r.x0 * MM, r.y0 * MM, r.x1 * MM, r.y1 * MM]})
    return out


def page_texts(plan: str, n: int = 0) -> list[Text]:
    """The page's text lines with their places, and the font, height and colour each is written in."""
    page = pymupdf.open(plan)[n]
    m = page.rotation_matrix
    out = []
    for block in page.get_text("dict")["blocks"]:
        for ln in block.get("lines", []):
            text = "".join(s["text"] for s in ln["spans"]).strip()
            if text:
                r = pymupdf.Rect(ln["bbox"]) * m
                r.normalize()
                most = max(ln["spans"], key=lambda s: len(s["text"].strip()))
                way = pymupdf.Point(ln["dir"]) * pymupdf.Matrix(m.a, m.b, m.c, m.d, 0, 0)
                out.append(Text(text, (r.x0 * MM, r.y0 * MM, r.x1 * MM, r.y1 * MM), (
                    most["font"], round(most["size"] * 2) / 2, most["color"]), abs(way.y) > abs(way.x)))
    return out


__all__ = ["MM", "displayed", "page_texts", "text_lines"]
