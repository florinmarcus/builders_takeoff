"""The printed lines of a page, for the notes on it (design: architecture/design/build-ups.md). Needs PyMuPDF."""
from __future__ import annotations

from pathlib import Path

from bim.reader.job.floor_notes import Line

MM = 25.4 / 72


def read_lines(pdf: Path) -> list[list[Line]]:
    """Each page's lines as the page is displayed, mm, y down; those that run up or down the sheet are left out."""
    import pymupdf

    out = []
    for page in pymupdf.open(pdf):
        turn, lines = page.rotation_matrix, []
        for block in page.get_text("dict")["blocks"]:
            for ln in block.get("lines", ()):
                text = " ".join("".join(s["text"] for s in ln["spans"]).split())
                way = pymupdf.Point(ln["dir"]) * pymupdf.Matrix(turn.a, turn.b, turn.c, turn.d, 0, 0)
                if text and way.x > 0.99:
                    r = pymupdf.Rect(ln["bbox"]) * turn
                    lines.append(Line(text, (r.x0 * MM, r.y0 * MM, r.x1 * MM, r.y1 * MM), max(s["size"] for s in ln["spans"]) * MM))
        out.append(lines)
    return out
