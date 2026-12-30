"""How far a drawing reaches on its sheet: its walls, its dimensions, its title. Plain code, no AI.
Design: architecture/design/bim-reader-job.md, "The drawing's own extent".

The page's ink, less the sheet's frame, falls into groups by the white space round them. How much white parts two drawings differs from sheet to
sheet, so every width of gap is tried, and the box a person drew says which group is meant. The scale step alone looks at the answer.
"""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from bim.reader.job.level_sheet import Box

PX = 2                                              # the page is looked at with so many dots a mm
INK = 225                                           # a dot darker than this is ink (0 black, 255 white)
FRAME = 0.6                                         # a straight line over this share of the page is its frame or its title block's edge
GAPS_MM = (2, 4, 6, 8, 10, 14, 16, 20, 24, 30)      # the white between two groups
SMALL_MM = 15                                       # a drawing is larger than this both ways
MEANT = 0.4                                         # the box a person drew and the group share this much of what they cover together


def extent(pdf: Path | str, page: int, box: Box) -> Box:
    """The box of the whole drawing that `box` was drawn round, paper mm: never smaller than `box`, and `box` itself where no group is like it."""
    group = max(groups(pdf, page), key=lambda g: _alike(g, box), default=box)
    return _both(box, group) if _alike(group, box) > MEANT else box


def groups(pdf: Path | str, page: int) -> list[Box]:
    """Every group of ink on the page at every gap, and the groups whose boxes overlap taken as one."""
    ink, out = _ink(pdf, page), dict[Box, None]()
    for gap in GAPS_MM:
        found = [b for b in _parted(ink, gap // 2) if min(b[2] - b[0], b[3] - b[1]) >= SMALL_MM]
        out |= dict.fromkeys(found) | dict.fromkeys(_joined(found))
    return list(out)


def _ink(pdf: Path | str, page: int):
    """The page as displayed in cells of 1 mm: which hold ink, the frame's lines left out."""
    import numpy as np
    import pymupdf

    k = PX * 25.4 / 72
    pix = pymupdf.open(pdf)[page].get_pixmap(matrix=pymupdf.Matrix(k, k), colorspace=pymupdf.csGRAY)
    dark = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w] < INK
    frame = _long_runs(dark, int(FRAME * pix.w)) | _long_runs(dark.T, int(FRAME * pix.h)).T
    dark = dark & ~_grown(frame, 1)
    h, w = pix.h // PX, pix.w // PX
    return dark[:h * PX, :w * PX].reshape(h, PX, w, PX).any((1, 3))


def _long_runs(dark, n: int):
    """The dots that lie in a straight run of `n` or more along a row."""
    import numpy as np
    total = np.cumsum(np.pad(dark, ((0, 0), (1, 0))), axis=1, dtype=np.int32)
    starts = total[:, n:] - total[:, :-n] == n                # a run of n begins here
    begun = np.cumsum(np.pad(starts, ((0, 0), (n, n - 1))), axis=1, dtype=np.int32)
    return begun[:, n:] - begun[:, :-n] > 0


def _grown(ink, by: int):
    """The ink with everything `by` cells or less from it, along and across."""
    import numpy as np
    for _ in range(2):
        total = np.cumsum(np.pad(ink, ((0, 0), (by + 1, by))), axis=1, dtype=np.int32)
        ink = (total[:, 2 * by + 1:] - total[:, :-2 * by - 1] > 0).T
    return ink


def _parted(ink, by: int) -> list[Box]:
    """The boxes of the groups of ink that lie apart once each is grown `by` mm."""
    import numpy as np
    grown = np.pad(_grown(ink, by), 1).astype(np.int8)
    edges = np.diff(grown, axis=1)
    rows, starts = np.nonzero(edges == 1)
    stops = np.nonzero(edges == -1)[1]
    runs = list(zip(rows.tolist(), starts.tolist(), stops.tolist(), strict=True))        # one row's runs after another's, left to right
    root = list(range(len(runs)))

    def top(i: int) -> int:
        while root[i] != i:
            root[i] = i = root[root[i]]
        return i

    above = 0                                                 # the first run of the row above that may still touch
    for i, (row, start, stop) in enumerate(runs):
        while above < i and (runs[above][0] < row - 1 or runs[above][0] == row - 1 and runs[above][2] <= start):
            above += 1
        j = above
        while j < i and runs[j][0] == row - 1 and runs[j][1] < stop:
            root[top(j)] = top(i)
            j += 1
    boxes: dict[int, list[int]] = {}
    for i, (row, start, stop) in enumerate(runs):
        b = boxes.setdefault(top(i), [start, row, stop, row])
        b[0], b[2], b[3] = min(b[0], start), max(b[2], stop), row
    high, wide = ink.shape                                    # back to the ink's own edges: a run at the page's edge was cut there, not grown
    return [(float(x0 + by if x0 else 0), float(y0 - 1 + by if y0 > 1 else 0), float(x1 - by if x1 < wide else wide), float(y1 - by if y1 < high else high))
            for x0, y0, x1, y1 in boxes.values()]


def _joined(boxes: Sequence[Box]) -> list[Box]:
    """The boxes, any two that overlap made one, until none do."""
    out: list[Box] = []
    for box in boxes:
        while meets := next((b for b in out if min(b[2], box[2]) > max(b[0], box[0]) and min(b[3], box[3]) > max(b[1], box[1])), None):
            out.remove(meets)
            box = _both(meets, box)
        out.append(box)
    return out


def _both(a: Box, b: Box) -> Box:
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def _alike(a: Box, b: Box) -> float:
    """What two boxes share, of all they cover together."""
    shared = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return shared / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - shared)
