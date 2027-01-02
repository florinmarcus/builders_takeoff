"""Which colour each part of an inside wall has on the plan, as the eye sees it (W1.596; design: architecture/design/wall-colours.md). The page is drawn to
pixels round one wall at a time and looked at slice by slice. Plain code, no AI; it knows no answer, no key, and no word for new or standing."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby, pairwise
from pathlib import Path

import numpy as np
import pymupdf

from bim.bimmodel import BimModel

PT = 72 / 25.4
ACROSS = 24                               # pixels from face to face: how fine we look, whatever the scale
CLIP = 2000                               # slices drawn at a time: a long thin wall that leans would be one huge picture
EDGE = 1                                  # pixels: a face is known to one of them
WHITE, NO_FILL, NOT_CLEAR = 0xFFFFFF, "no fill", "not clear"
INK, MIXED, OPEN, OFF = -1, -2, -3, -4  # of a slice: white with something drawn in it; no colour on more than half of it; a door or a window
                                          # stands there; and off the sheet, where nothing is seen

Pt = tuple[float, float]
Part = tuple[float, float, str]           # from where to where along the wall, metres from its start; its colour as #rrggbb, or NO_FILL or NOT_CLEAR


@dataclass(frozen=True)
class Strip:
    """A wall as it is held, in metres of the reading, y up, on the sheet as it is shown: the floor's reading turns all that it finds on a turned page into
    that frame first (`bim/reader/floor/texts.py: displayed`). `open`: where its doors, windows and screens stand, metres from its start."""
    start: Pt
    end: Pt
    thick: float
    open: tuple[tuple[float, float], ...] = ()


def strip(m: BimModel, wall: str) -> Strip:
    """A held wall as it is looked at. An opening of no known width is not left out: then what stands there is seen as the wall's."""
    w = m.walls[wall]
    return Strip(w.start, w.end, w.thickness, tuple(sorted((o.offset.number, o.offset.number + o.width.number) for o in m.openings.values()
                                                           if o.wall == wall and None not in (o.offset.number, o.width.number))))


@dataclass
class _Piece:
    a: int
    b: int
    of: int

    @property
    def long(self) -> int:
        return self.b - self.a


def parts(pdf: Path, page: int, scale: float, walls: Mapping[str, Strip]) -> dict[str, tuple[Part, ...]]:
    """Of each wall its parts by colour, which make it whole. `scale`: how many metres of the building a metre of paper is."""
    fine = pymupdf.TOOLS.show_aa_level()
    with pymupdf.open(pdf) as doc:
        pymupdf.TOOLS.set_aa_level(0)     # no blend of two colours along an edge: each pixel is a colour that is there
        pymupdf.TOOLS.set_graphics_min_line_width(1)          # and no thin stroke of a hatch is lost between two pixels
        try:
            seen = doc[page].get_displaylist()
            return {i: _parts(_slices(seen, doc[page].rect, scale, w), w) for i, w in walls.items()}
        finally:
            pymupdf.TOOLS.set_aa_level(fine["graphics"])
            pymupdf.TOOLS.set_graphics_min_line_width(fine["graphics_min_line_width"])


def _slices(seen: pymupdf.DisplayList, sheet: pymupdf.Rect, scale: float, w: Strip) -> np.ndarray:
    """The colours round a wall: a column for each slice across it from its start, a row for each step across, from a wall's thickness before it to
    one behind."""
    a, b = (np.array([p[0], -p[1]]) * 1000 / scale * PT for p in (w.start, w.end))
    thick, long = w.thick * 1000 / scale * PT, float(np.hypot(*(b - a)))
    u, z = (b - a) / long, ACROSS / thick
    t, s = (np.arange(max(round(long * z), 1)) + 0.5) / z, ((np.arange(3 * ACROSS) + 0.5) / ACROSS - 1.5) * thick
    return np.hstack([_clip(seen, sheet, z, a, u, t[k:k + CLIP], s) for k in range(0, len(t), CLIP)])


def _clip(seen: pymupdf.DisplayList, sheet: pymupdf.Rect, z: float, a: np.ndarray, u: np.ndarray, t: np.ndarray, s: np.ndarray) -> np.ndarray:
    """The colours at `t` along and `s` across from the point `a`, in points of the page. `u`: which way the wall runs; `z`: pixels in a point."""
    at = a[:, None, None] + u[:, None, None] * t + np.array([-u[1], u[0]])[:, None, None] * s[:, None]
    box = pymupdf.Rect(at[0].min() - 1, at[1].min() - 1, at[0].max() + 1, at[1].max() + 1) & sheet
    if box.is_empty:
        return np.full(at.shape[1:], OFF)
    pix = seen.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csRGB, alpha=0, clip=box)
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width * 3].reshape(pix.height, pix.width, 3).astype(int)
    col, row = (np.floor(at[k] * z).astype(int) - o for k, o in ((0, pix.x), (1, pix.y)))
    on = (col >= 0) & (col < pix.width) & (row >= 0) & (row < pix.height)
    colours = (rgb[..., 0] << 16) + (rgb[..., 1] << 8) + rgb[..., 2]
    return np.where(on, colours[row.clip(0, pix.height - 1), col.clip(0, pix.width - 1)], OFF)


def _of_slice(col: np.ndarray) -> int:
    """The colour of more than half of a slice between the faces, the pixel at each face left out, and the line that is drawn on each face."""
    a, b = ACROSS + EDGE, 2 * ACROSS - EDGE
    inner = col[a:b]
    inner = inner[_line(col[:a][::-1], inner):len(inner) - _line(col[b:], inner[::-1])]
    its, n = np.unique(inner, return_counts=True)
    if not len(n) or 2 * n.max() <= len(inner):
        return MIXED
    return INK if (top := int(its[n.argmax()])) == WHITE and len(its) > 1 else top


def _line(out: np.ndarray, inner: np.ndarray) -> int:
    """How many pixels within a face its line takes: it stands on the face, so as far inside as outside. What goes further in is a
    fill; and what goes half the way or more, as a stroke that leans a little, is no line of a face. `out`: the colours
    from the face outwards; `inner`: from it inwards."""
    def run(of: np.ndarray) -> int:
        return int((of != inner[0]).argmax()) if (of != inner[0]).any() else len(of)
    long = run(inner)
    return long if inner[0] != WHITE and long <= run(out) + 2 * EDGE and 2 * long < len(inner) else 0


def _parts(seen: np.ndarray, w: Strip) -> tuple[Part, ...]:
    n, long = seen.shape[1], math.dist(w.start, w.end)
    of = [_of_slice(seen[:, k]) for k in range(n)]
    shut = np.ones(n, bool)
    for a, b in w.open:
        shut[max(round(a / long * n), 0):max(round(b / long * n), 0)] = False
    out: list[_Piece] = []
    for x in _joined([_Piece(k, k + 1, int(shut[k])) for k in range(n)]):
        is_wall = x.of and x.long >= min(ACROSS, n)           # a nib between two doors has no colour to tell
        out += _stretch(seen, of, x.a, x.b) if is_wall else [_Piece(x.a, x.b, OPEN)]
    return tuple((x.a / n * long, x.b / n * long, _named(x.of)) for x in _joined(_filled(_joined(out))))


def _stretch(seen: np.ndarray, of: Sequence[int], a: int, b: int) -> list[_Piece]:
    """The pieces of a wall between two openings."""
    its = _joined([_Piece(k, k + 1, of[k]) for k in range(a, b)])
    for way in (its, its[::-1]):                              # what lies within a wall's thickness of an end: a line, a corner, a door's frame
        n = next((n for n, x in enumerate(way) if x.long >= ACROSS), 0)
        if sum(x.long for x in way[:n]) < ACROSS:
            for x in way[:n]:
                x.of = way[n].of
    its = _joined(its)
    for is_fill, group in groupby(its, lambda x: x.of >= 0 and x.of != WHITE and x.long >= ACROSS):
        if not is_fill:
            _white_with_ink(seen, list(group), its)
    return _short(_joined(its))


def _white_with_ink(seen: np.ndarray, g: list[_Piece], its: Sequence[_Piece]) -> None:
    """White with anything drawn in it is not clear from end to end, as between the strokes of a hatch there is white too. But for the line where a fill
    begins; and for lines that only cross the wall."""
    for at, edge in ((0, g[0].a != its[0].a), (-1, g[-1].b != its[-1].b)):
        gone = 0
        while edge and len(g) > 1 and (gone := gone + g[at].long) < ACROSS:
            g.pop(at)
    of = _joined([_Piece(x.a, x.b, int(x.of == WHITE)) for x in g])
    if any(x.of for x in of):                                 # with no white in it, it is no white with ink
        now = WHITE if _only_cross(seen, [x for x in of if not x.of]) else INK
        for x in g:
            x.of = now


def _only_cross(seen: np.ndarray, drawn: Sequence[_Piece]) -> bool:
    """Whether all that is drawn in some white are lines of sizes or of the grid: each goes on past both faces by the wall's own thickness, and stands
    further than that from the next. The strokes of a hatch stop at the faces or run over a little; those that run far stand close together."""
    return all(y.a - x.b >= ACROSS for x, y in pairwise(drawn)) and all(_goes_on(seen, x) for x in drawn)


def _goes_on(seen: np.ndarray, x: _Piece) -> bool:
    """Whether one straight line is all that is drawn there, and is followed by its own colour past both faces. It leans by 45 degrees at most."""
    near, far = ACROSS + ACROSS // 4, 2 * ACROSS - ACROSS // 4                     # two rows well inside the wall: where it stands there says how it runs
    runs = [_ink(seen[row], x) for row in (near, far)]
    if None in runs:
        return False
    (a, b), (c, d) = runs
    lean = (c + d - a - b) / 2 / (far - near)
    rows = np.arange(len(seen))
    at = np.rint((a + b - 1) / 2 + lean * (rows - near)).astype(int)
    off = max(b - a, d - c) + 1                               # so far beside it there is no more of it
    if abs(lean) > 1 or at.min() < off or at.max() >= seen.shape[1] - off:
        return False
    its = seen[near, a]
    on = np.stack([seen[rows, at + k] for k in (-1, 0, 1)])
    beside = np.stack([seen[rows, at - off], seen[rows, at + off]]) == its
    return all((on[:, side] != WHITE).any(axis=0).all() and _most((on[:, side] == its).any(axis=0)) and not any(map(_most, beside[:, side]))
               for side in (rows < ACROSS, rows >= 2 * ACROSS))


def _ink(row: np.ndarray, x: _Piece) -> tuple[int, int] | None:
    """From where to where a row has ink at this piece, if it is one thing, and there is any."""
    on = np.flatnonzero(row[x.a:x.b] != WHITE) + x.a
    if not len(on) or on[-1] - on[0] >= len(on):
        return None
    a, b = int(on[0]), int(on[-1]) + 1
    while a and row[a - 1] != WHITE:
        a -= 1
    while b < len(row) and row[b] != WHITE:
        b += 1
    return a, b


def _most(of: np.ndarray) -> bool:
    return 2 * int(of.sum()) > len(of)


def _short(its: list[_Piece]) -> list[_Piece]:
    """A piece shorter than the wall is thick, between two of one colour, takes it, the shortest first. What is as short between two colours, a line or a
    ragged edge, goes half to each. Short pieces that are longer together have no colour that we can tell."""
    while between := [k for k in range(1, len(its) - 1) if its[k].long < ACROSS and its[k - 1].of == its[k + 1].of]:
        k = min(between, key=lambda k: its[k].long)
        its[k].of = its[k - 1].of
        its = _joined(its)
    out: list[_Piece] = []
    for is_short, group in groupby(its, lambda x: x.long < ACROSS):
        g = list(group)
        out += [_Piece(g[0].a, g[-1].b, OPEN)] if is_short else g
    for k, x in enumerate(out):
        if x.of == OPEN and 0 < k < len(out) - 1 and x.long < ACROSS:
            out[k - 1].b = out[k + 1].a = x.a = x.b = (x.a + x.b) // 2
        elif x.of == OPEN:
            x.of = its[0].of if len(its) == 1 else INK
    return [x for x in out if x.long]


def _filled(its: list[_Piece]) -> list[_Piece]:
    """Where a door stands the wall is drawn open: it takes the colour that the wall has on both sides of it, or at its end on the one."""
    of = [x.of for x in its]
    for k, x in enumerate(its):
        if x.of == OPEN:
            beside = {y for y in (of[max(k - 1, 0)], of[min(k + 1, len(of) - 1)]) if y != OPEN}
            x.of = beside.pop() if len(beside) == 1 else INK
    return its


def _joined(its: Sequence[_Piece]) -> list[_Piece]:
    return [_Piece(g[0].a, g[-1].b, of) for of, group in groupby(its, lambda x: x.of) for g in [list(group)]]


def _named(of: int) -> str:
    return NOT_CLEAR if of < 0 else NO_FILL if of == WHITE else f"#{of:06x}"


__all__ = ["NOT_CLEAR", "NO_FILL", "Strip", "parts", "strip"]
