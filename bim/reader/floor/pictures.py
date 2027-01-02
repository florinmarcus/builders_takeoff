"""The plan cut into overlapping pictures for the AI, with ids on them. Needs PyMuPDF (`uv sync --group bim`)."""
from __future__ import annotations

import math
from pathlib import Path

import pymupdf

from bim.reader.floor.texts import MM

TILE = (96.0, 74.0)             # paper mm in one picture
STEP = (78.0, 58.0)
PX_MM = 15


def units(p, k: float) -> str:
    """A place in metres as the grid of the pictures has it: tenths of a paper mm, x right, y down. `k`: metres in a paper mm."""
    return f"({p[0] / k * 10:.0f}, {-p[1] / k * 10:.0f})"


def around(a, b) -> list:
    """The four corners round two faces, whichever way each runs."""
    same = (a[1][0] - a[0][0]) * (b[1][0] - b[0][0]) + (a[1][1] - a[0][1]) * (b[1][1] - b[0][1]) >= 0
    return [a[0], a[1], *((b[1], b[0]) if same else b)]


def tiles(plan: Path, box, tags, dest: Path, prefix="plan", drawings=(), shades=(), places=()) -> None:
    """The plan in overlapping pictures, a faint blue grid every 10 mm of paper with its numbers, ids in purple. `shades`:
    areas filled so the drawing shows through; `places`: ids in a yellow box."""
    page = pymupdf.open(plan)[0]
    un = page.derotation_matrix
    # one shape for all that is drawn together (W1.387): each time a page is written to, the whole of it is read through first
    filled = page.new_shape()
    for pts, colour in shades:
        filled.draw_polyline([pymupdf.Point(p[0] / MM, p[1] / MM) * un for p in pts])
        filled.finish(color=colour, fill=colour, width=0.4, fill_opacity=0.3, closePath=True)
    filled.commit()
    for (x, y), t in [*tags, *places]:                        # one each: a shape writes its words over all its boxes, and two ids may overlap
        p, tag = pymupdf.Point(x / MM, y / MM), page.new_shape()
        tag.draw_rect(pymupdf.Rect(p.x - 2, p.y - 9, p.x + 6.5 * len(t), p.y + 3) * un)
        tag.finish(color=(0.6, 0, 0.6), fill=(1, 0.95, 0.2) if ((x, y), t) in places else (1, 1, 1), width=0.6)
        tag.insert_text(p * un, t, fontsize=9, color=(0.6, 0, 0.6), rotate=page.rotation, fontname="hebo")
        tag.commit()
    lined = page.new_shape()
    for pts, colour in drawings:
        lined.draw_polyline([pymupdf.Point(p[0] / MM, p[1] / MM) * un for p in pts])
        lined.finish(color=colour, width=1.2, closePath=False)
    lined.commit()
    x0, y0, x1, y1 = box
    sheet = page.get_displaylist()                            # W1.387: read once, not again for every picture
    r, y = 0, y0
    while y < y1 - 10:
        c, x = 0, x0
        while x < x1 - 10:
            z = PX_MM * MM
            pm = sheet.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=pymupdf.Rect(
                x / MM, y / MM, (x + TILE[0]) / MM, (y + TILE[1]) / MM), alpha=False)
            pg = pymupdf.open().new_page(width=pm.width + 60, height=pm.height + 24)
            pg.insert_image(pymupdf.Rect(60, 24, 60 + pm.width, 24 + pm.height), pixmap=pm)
            for g in range(math.ceil(x / 10), math.floor((x + TILE[0]) / 10) + 1):
                u = 60 + (g * 10 - x) * PX_MM
                pg.draw_line((u, 24), (u, 24 + pm.height), color=(0.55, 0.75, 1), width=0.7)
                pg.insert_text((u - 14, 17), str(g * 100), fontsize=13)
            for g in range(math.ceil(y / 10), math.floor((y + TILE[1]) / 10) + 1):
                v = 24 + (g * 10 - y) * PX_MM
                pg.draw_line((60, v), (60 + pm.width, v), color=(0.55, 0.75, 1), width=0.7)
                pg.insert_text((8, v + 5), str(g * 100), fontsize=13)
            pg.get_pixmap(dpi=72).save(dest / f"{prefix}_r{r}_c{c}.png")
            c, x = c + 1, x + STEP[0]
        r, y = r + 1, y + STEP[1]


__all__ = ["around", "tiles", "units"]
