"""A page's drawn lines, true curves among them, its words, and where ink is seen on it, for the inside doors (design:
architecture/design/bim-reader-job.md, "Inside doors"). `sheet_vectors.read_vectors` leaves curves out; here each is cut into short pieces, so a
swing drawn either way is found the same. Whether a wall is drawn across a doorway is read off the page as a person sees it: a file may hold a
wall right through, clipped or painted over.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from bim.bimmodel.elements import Line, Pt
from bim.reader.job.door_schedule import Word
from bim.reader.job.doors import FACE_M, Ink

MM = 25.4 / 72
CUTS = 10                     # pieces of one curve
DOT_MM = 0.02
THIN_MM = 0.8                 # a filled bar this thin is a line
PALE = 0.8                    # of 1: a bar filled in a colour this light is a strip of an area, not a line
PX_MM = 10                    # pixels in a mm of paper
DARK = 140                    # of 255: a pixel this dark is ink; a room's colour is lighter


@dataclass(frozen=True)
class DoorSheet:
    """Paper mm on the page as displayed, y down."""
    drawn: tuple[Line, ...]
    rules: tuple[Line, ...]               # the straight ones, thin bars down their middle: a table's rules
    words: tuple[Word, ...]
    pixels: np.ndarray                    # grey, PX_MM to the mm
    areas: frozenset[Line] = frozenset()  # of `drawn`, the sides of a shape filled in the colour of its own edge: an area painted, no line a person sees. A line
    #                                         drawn on the very same points goes with it: known, and measured before it is changed (P433)
    dashed: frozenset[Line] = frozenset()  # of `drawn`, the lines of a path that the file says is drawn in dashes; one drawn as loose dashes is not known here

    def lines(self, scale: float, areas: bool = True) -> list[Line]:
        """The drawn lines in metres at 1:`scale`, y up; with the sides of areas painted, or without."""
        k = scale / 1000
        return [((a[0] * k, -a[1] * k), (b[0] * k, -b[1] * k)) for a, b in self.drawn if areas or (a, b) not in self.areas]

    def solid(self, scale: float) -> list[Line]:
        """The lines without areas, in metres, y up, and without those of a path drawn in dashes."""
        return replace(self, drawn=tuple(s for s in self.drawn if s not in self.dashed)).lines(scale, areas=False)

    def ink(self, scale: float) -> Ink:
        """Whether anything dark is seen at a place (metres, y up), or as near to it as a face may be off."""
        k = scale / 1000
        r = max(1, round(FACE_M / k * PX_MM))

        def seen(p: Pt) -> bool:
            x, y = round(p[0] / k * PX_MM), round(-p[1] / k * PX_MM)
            here = self.pixels[max(0, y - r):max(0, y + r + 1), max(0, x - r):max(0, x + r + 1)]
            return bool(here.size) and int(here.min()) < DARK
        return seen


def _shapes(sides: list[Line]) -> list[list[Line]]:
    """The shapes of one path: a new one starts where a side does not start at the end of the one before, or where that one came back to its start."""
    out: list[list[Line]] = []
    for s in sides:
        if out and math.dist(out[-1][-1][1], s[0]) < 1e-6 and math.dist(out[-1][-1][1], out[-1][0][0]) >= 1e-6:
            out[-1].append(s)
        else:
            out.append([s])
    return out


def _thick(shape: list[Line]) -> float:
    """How thick a shape is across its longest side: a bar drawn at a slant is as thin as one drawn level."""
    a, b = max(shape, key=lambda s: math.dist(*s))
    n = math.dist(a, b)
    if n == 0:
        return 0.0
    off = [((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / n for s in shape for p in s]
    return max(off) - min(off)


def read_door_sheet(pdf: Path, page: int = 0) -> DoorSheet:
    """Needs PyMuPDF (`uv sync --group bim`)."""
    import pymupdf

    pg = pymupdf.open(pdf)[page]
    drawn, rules, areas, words, dashed = _printed(pg)
    pm = pg.get_pixmap(matrix=pymupdf.Matrix(PX_MM * MM, PX_MM * MM), colorspace=pymupdf.csGRAY, alpha=False)
    pixels = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width]
    return DoorSheet(tuple(s for s in drawn if _long(s)), tuple(s for s in rules if _long(s)), tuple(words), pixels, frozenset(areas), frozenset(dashed))


def read_words_and_rules(pdf: Path, pages: Collection[int] | None = None) -> Iterator[tuple[tuple[Word, ...], tuple[Line, ...]]]:
    """Each page of a file as its table readers take it, with nothing drawn to pixels: for looking through a whole job (W1.415). `pages`: only these, from 0."""
    import pymupdf

    with pymupdf.open(pdf) as doc:
        for n in range(doc.page_count) if pages is None else sorted(pages):
            pg = doc[n]
            _, rules, _, words, _ = _printed(pg)
            yield tuple(words), tuple(s for s in rules if _long(s))


def _printed(pg) -> tuple[list[Line], list[Line], list[Line], list[Word], list[Line]]:
    """A page's lines, its straight ones, the sides of its painted areas, its words, and its lines drawn in dashes: paper mm as displayed, y down."""
    import pymupdf

    turn = pg.rotation_matrix

    def show(p) -> Pt:
        q = pymupdf.Point(p) * turn
        return q.x * MM, q.y * MM
    drawn: list[Line] = []
    rules: list[Line] = []
    areas: list[Line] = []
    dashed: list[Line] = []
    for path in pg.get_drawings():
        before = len(drawn)
        for item in path["items"]:
            if item[0] == "l":
                drawn.append((show(item[1]), show(item[2])))
                rules.append(drawn[-1])
            elif item[0] == "c":
                ps = _cut([show(p) for p in item[1:5]])
                drawn += zip(ps, ps[1:], strict=False)
            elif item[0] in ("re", "qu"):
                q = item[1].quad if item[0] == "re" else item[1]
                ps = [show(p) for p in (q.ul, q.ur, q.lr, q.ll)]
                sides = list(zip(ps, ps[1:] + ps[:1], strict=True))
                drawn += sides
                rules += _middle(ps) or sides
        if path.get("dashes") not in (None, "", "[] 0"):
            dashed += drawn[before:]
        fill = path.get("fill")
        if fill is not None and path.get("color") in (None, fill):
            areas += [s for shape in _shapes(drawn[before:]) if min(fill) > PALE or _thick(shape) > THIN_MM for s in shape]
    words = []
    for w in pg.get_text("words"):
        (x0, y0), (x1, y1) = show(w[:2]), show(w[2:4])
        words.append((w[4], (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))))
    return drawn, rules, areas, words, dashed


def read_door_sheets(pdf: Path) -> list[DoorSheet]:
    """Every page of a file."""
    import pymupdf

    return [read_door_sheet(pdf, n) for n in range(pymupdf.open(pdf).page_count)]


def _long(s: Line) -> bool:
    return max(abs(s[0][0] - s[1][0]), abs(s[0][1] - s[1][1])) > DOT_MM


def _cut(p: Sequence[Pt]) -> list[Pt]:
    out = []
    for i in range(CUTS + 1):
        t = i / CUTS
        w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        out.append((sum(a * q[0] for a, q in zip(w, p, strict=True)), sum(a * q[1] for a, q in zip(w, p, strict=True))))
    return out


def _middle(ps: Sequence[Pt]) -> list[Line]:
    """The line down the middle of a thin upright or level bar."""
    x = [min(p[0] for p in ps), max(p[0] for p in ps)]
    y = [min(p[1] for p in ps), max(p[1] for p in ps)]
    if x[1] - x[0] <= THIN_MM < y[1] - y[0]:
        return [((sum(x) / 2, y[0]), (sum(x) / 2, y[1]))]
    if y[1] - y[0] <= THIN_MM < x[1] - x[0]:
        return [((x[0], sum(y) / 2), (x[1], sum(y) / 2))]
    return []


__all__ = ["DoorSheet", "read_door_sheet", "read_door_sheets", "read_words_and_rules"]
