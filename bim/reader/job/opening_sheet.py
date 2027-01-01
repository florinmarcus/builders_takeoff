"""A plan's words with the way each is turned, so that a tag printed up the page is read as one printed along it (design:
architecture/design/reader-windows.md, "Windows and outside doors").
"""
from __future__ import annotations

import math
from pathlib import Path

from bim.reader.job.opening_tags import Printed

MM = 25.4 / 72


def read_printed(pdf: Path, page: int = 0) -> list[Printed]:
    """Needs PyMuPDF (`uv sync --group bim`)."""
    import pymupdf

    pg = pymupdf.open(pdf)[page]
    turn, out = pg.rotation_matrix, []
    for block in pg.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_LIGATURES | pymupdf.TEXT_MEDIABOX_CLIP)["blocks"]:
        for line in block.get("lines", ()):
            (dx, dy), chars = line["dir"], [c for s in line["spans"] for c in s["chars"]]
            word: list = []
            for c in [*chars, {"c": " "}]:
                if not c["c"].isspace():
                    word.append(c)
                elif word:
                    out.append(_printed(word, dx, dy, turn, pymupdf))
                    word = []
    return out


def _printed(word: list, dx: float, dy: float, turn, pymupdf) -> Printed:
    ps = [p for c in word for p in ((c["bbox"][0], c["bbox"][1]), (c["bbox"][2], c["bbox"][3]))]
    along, down = [x * dx + y * dy for x, y in ps], [-x * dy + y * dx for x, y in ps]
    xs, ys = [p[0] for p in ps], [p[1] for p in ps]
    mid = pymupdf.Point((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2) * turn
    return Printed("".join(c["c"] for c in word), tuple(v * MM for v in (min(along), min(down), max(along), max(down))), (mid.x * MM, mid.y * MM), round(math.atan2(dy, dx) / (math.pi / 2)) % 4)


__all__ = ["read_printed"]
