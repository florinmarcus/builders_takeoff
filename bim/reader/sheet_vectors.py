"""A plan sheet's straight lines, closed outlines and printed numbers, read from its PDF page (drawing reader).

Plain code, no AI. Paper mm, origin the page's top-left corner, y down. A curve is already flattened into short lines
by the printer. Design: architecture/design/bim-reader.md, "From a firm-style sheet into the BIM model validator".
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

MM_PER_PT = 25.4 / 72
WHOLE = re.compile(r"^\d+$")

Pt = tuple[float, float]


@dataclass(frozen=True)
class Segment:
    a: Pt
    b: Pt
    width: float              # stroke width, paper mm
    path: int                 # which PDF path it came from


@dataclass(frozen=True)
class Outline:
    """A closed outline drawn as one path: a rectangle (`re`), a quad (`qu`) or closed straight lines."""
    corners: tuple[Pt, ...]
    width: float
    path: int
    fill: tuple[float, float, float] | None = None   # its fill colour (RGB 0..1), or none


@dataclass(frozen=True)
class Number:
    """A whole number printed on the sheet: its value, the centre of its box, and whether it is turned (vertical)."""
    value: int
    centre: Pt
    vertical: bool


@dataclass
class SheetVectors:
    segments: list[Segment]   # every straight line not part of an outline
    outlines: list[Outline]
    numbers: list[Number]
    texts: list[str]
    title: str                # the largest text on the sheet
    scale: tuple[float | None, str] | None = None   # its scale and how it is known, proved on the page (`scale_check.proved`); None: nobody asked, and no wall is measured


def _pt(p) -> Pt:
    return (round(p.x * MM_PER_PT, 4), round(p.y * MM_PER_PT, 4))


def read_vectors(pdf: Path, page: int = 0) -> SheetVectors:
    """Needs PyMuPDF (`uv sync --group bim`); imported here so the rest of the drawing reader loads without it."""
    import pymupdf

    doc = pymupdf.open(pdf)
    pg = doc[page]
    segments, outlines = [], []
    for i, d in enumerate(pg.get_drawings()):
        width = (d.get("width") or 0.0) * MM_PER_PT
        fill = tuple(round(c, 3) for c in d["fill"]) if d.get("fill") else None
        items = d["items"]
        if len(items) == 1 and items[0][0] == "re":
            r = items[0][1]
            outlines.append(Outline((_pt(r.tl), _pt(r.tr), _pt(r.br), _pt(r.bl)), width, i, fill))
            continue
        if len(items) == 1 and items[0][0] == "qu":
            q = items[0][1]
            outlines.append(Outline((_pt(q.ul), _pt(q.ur), _pt(q.lr), _pt(q.ll)), width, i, fill))
            continue
        lines = [it for it in items if it[0] == "l"]
        closed = d.get("closePath") or fill is not None or (lines and _pt(lines[0][1]) == _pt(lines[-1][2]))
        if len(lines) == len(items) and len(lines) >= 3 and closed:     # a filled path is closed
            outlines.append(Outline(tuple(_pt(it[1]) for it in lines), width, i, fill))
            continue
        for it in items:
            if it[0] == "l":
                segments.append(Segment(_pt(it[1]), _pt(it[2]), width, i))
            elif it[0] == "re":
                r = it[1]
                c = [_pt(r.tl), _pt(r.tr), _pt(r.br), _pt(r.bl)]
                segments += [Segment(c[k], c[(k + 1) % 4], width, i) for k in range(4)]
    numbers, texts, title, size = [], [], "", 0.0
    for b in pg.get_text("dict")["blocks"]:
        for line in b.get("lines", []):
            vertical = abs(line["dir"][1]) > abs(line["dir"][0])
            for s in line["spans"]:
                t = s["text"].strip()
                if not t:
                    continue
                texts.append(t)
                if s["size"] > size:
                    title, size = t, s["size"]
                if WHOLE.match(t):
                    x0, y0, x1, y1 = s["bbox"]
                    numbers.append(Number(int(t), (round((x0 + x1) / 2 * MM_PER_PT, 4),
                                                   round((y0 + y1) / 2 * MM_PER_PT, 4)), vertical))
    return SheetVectors(segments, outlines, numbers, texts, title)
