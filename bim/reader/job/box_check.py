"""Does a plan's box cut its plan? Seen from outside: the names of rooms that stand outside every box, and the lines round them (drawing reader, a whole job,
step 1). Plain code, no AI. Design: architecture/design/bim-reader-job.md, "The drawing list as built", rule 2.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from bim.reader.job.level_sheet import TextItem
from bim.reader.job.page_view import CELL_MM, JOIN_MM, SMALL_MM, Box, PageView
from bim.reader.job.title_block import within

GAP_MM = 12.0                   # lines so near a plan's box are of that plan
MARGIN_MM = 45.0                # dimensions and notes stand so far round a plan, and name its rooms again
PAGE_WIDE = 0.9                 # lines that take so much of the page both ways are its frame
EDGE_MM = 15.0                  # a drawing ends so far from the edge of the page; a title block does not
COLUMN = 3                      # so many names under one another, 30 mm apart at most, are a table or a list
COLUMN_MM = 30.0


def lines_of(view: PageView) -> list[list[Box]]:
    """What touches is one: the boxes of all lines that hang together, dark ones first, then pale ones too. Neither the page's frame nor anything small."""
    return [[b for b in view.joined(pale) if min(b[2] - b[0], b[3] - b[1]) >= SMALL_MM and not (b[2] - b[0] >= PAGE_WIDE * view.width and b[3] - b[1] >= PAGE_WIDE * view.height)] for pale in (False, True)]


def reaches_into(view: PageView, patch: Box, strip: Box) -> bool:
    """Whether the lines of a patch go on into a strip of the page, and end short of its edge: then it is no strip of the title block's."""
    def over(b: Box) -> bool:
        return min(b[2], strip[2]) - max(b[0], strip[0]) > JOIN_MM and min(b[3], strip[3]) - max(b[1], strip[1]) > JOIN_MM
    return any(over(b) and (b[2] <= view.width - EDGE_MM and b[3] <= view.height - EDGE_MM and b[0] >= EDGE_MM) and not over(patch) and _gap(b, patch) == 0 and _share(b, patch) >= 0.5 for b in lines_of(view)[0])


def _share(b: Box, patch: Box) -> float:
    """How much of the patch lies in b."""
    w, h = min(b[2], patch[2]) - max(b[0], patch[0]), min(b[3], patch[3]) - max(b[1], patch[1])
    return max(0.0, w) * max(0.0, h) / ((patch[2] - patch[0]) * (patch[3] - patch[1]))


def _gap(a: Box, b: Box) -> float:
    return max(0.0, a[0] - b[2], b[0] - a[2]) + max(0.0, a[1] - b[3], b[1] - a[3])


def _words(t: TextItem) -> list[str]:
    return re.findall(r"\w+", t.text.lower())


def outside(rooms: Sequence[TextItem], boxes: Sequence[Box], blank: Sequence[Box], again: float = 1.0) -> list[TextItem]:
    """The rooms named outside every box: not those of the title block, of a table or a list, nor those round a plan that name again a room in it: `again`,
    what share of the name's words stands in a box."""
    out = [t for t in rooms if not any(within(t.box, b) for b in (*boxes, *blank))]
    out = [t for t in out if sum(abs(o.box[0] - t.box[0]) < 1.5 and abs(o.box[1] - t.box[1]) <= COLUMN_MM for o in out) < COLUMN]
    inside = {w for t in rooms if any(within(t.box, b) for b in boxes) for w in _words(t)}
    return [t for t in out if min((_gap(t.box, b) for b in boxes), default=0.0) > MARGIN_MM or sum(w in inside for w in _words(t)) < again * len(_words(t))]


def widened(view: PageView, boxes: Sequence[Box], stray: Sequence[TextItem], plans: Sequence[int]) -> list[Box]:
    """The boxes, those of the `plans` (their places in the list) grown to the sides where lines that hang together with them hold a stray name; never over another box."""
    boxes, left = list(boxes), list(stray)
    for lines in lines_of(view) if stray else ():
        for t in stray:
            if t not in left:
                continue
            x, y = (t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2
            for b in sorted((b for b in lines if within(t.box, b)), key=lambda b: (b[2] - b[0]) * (b[3] - b[1])):
                i = min(plans, key=lambda i, b=b: _gap(b, boxes[i]))
                o = boxes[i]
                new = (min(o[0], b[0]) if x < o[0] else o[0], min(o[1], b[1]) if y < o[1] else o[1], max(o[2], b[2]) if x > o[2] else o[2], max(o[3], b[3]) if y > o[3] else o[3])
                if _gap(b, o) <= GAP_MM and not any(_gap(new, p) == 0 for k, p in enumerate(boxes) if k != i):
                    boxes[i] = new
                    left = [s for s in left if not within(s.box, new)]
                    break
    return boxes


assert CELL_MM <= GAP_MM

__all__ = ["lines_of", "outside", "reaches_into", "widened"]
