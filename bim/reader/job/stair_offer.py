"""The opening a stair makes in the floor it reaches, offered to the BIM model (W1.326): only where it is a stair, its outline is sure, and a stair stands under it.
Everything else is a question with its place. No reading calls it yet.
Design: architecture/design/bim-reader-job.md, "Stairs and their openings"; the hole's own rules: bim-model-inside.md, "A hole in a floor".
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Basis, HoleIn, Pt, Source, Under
from bim.reader.job.stair_labels import Found
from bim.reader.job.stairs import Stair, _crosses, _tidy

OVER = 0.5                   # of the smaller of the two: a stair here and one below share this much where one goes up to the other
SAME_AREA = 0.01             # the stair and its well make a ring as large as the two together, but for this


@dataclass(frozen=True)
class Below:
    """The storey under this one: its places, and `shift`, what to add to a point here to get the same place there. None: how the two stand over each other is not known."""
    storey: str
    found: Sequence[Found]
    shift: Pt | None


def offer(model: BimModel, storey: str, here: Sequence[Found], source: Source, below: Below | None) -> tuple[list[str], list[str]]:
    """The holes held and the questions asked, by id. `below` None: this is the lowest storey, where no stair makes a hole; one that is not sure is asked about all the same."""
    holes, asked = [], []

    def ask(why: str, at: Pt) -> None:
        asked.append(model.ask(f"{why} (near {at[0]:.1f}, {at[1]:.1f})", storey, (storey,)).id)
    for f in here:
        at = f.stair.middle if f.stair else ((f.box[0] + f.box[2]) / 2, (f.box[1] + f.box[3]) / 2)
        if not f.is_stair:
            ask(f"Is this a stair? {_said(f)}", at)
        elif below is None:
            if not f.outline_sure:
                ask(f"A stair: how large is it? {_said(f)}", at)
        elif below.shift is None:
            ask(f"A stair: how storey {below.storey} stands under this one is not known. Does it come up through this floor?", at)
        elif not f.outline_sure or f.stair is None:
            ask(f"A stair: how large is its opening in this floor? {_said(f)}", at)
        elif not any(_over(f.stair, u, below.shift) for u in below.found):
            ask(f"A stair, and none was found under it on storey {below.storey}. Does it come up through this floor?", at)
        elif (ring := opening(f.stair)) is None:
            ask("A stair: the space between its flights could not be measured. How large is its opening in this floor?", at)
        else:
            got = model.add_hole(HoleIn(storey, tuple(ring), source, Basis.SCALED, under=Under(below.storey, below.shift, Basis.CALCULATED)))
            if got.accepted:
                holes.append(got.id)
            else:
                ask(f"A stair: its opening in this floor was refused: {got.message}", at)
    if below and below.shift is None and sum(u.is_stair for u in below.found) > sum(f.is_stair for f in here):
        for u in below.found:
            if u.is_stair and u.stair:
                x, y = u.stair.middle
                asked.append(model.ask(f"A stair stands on storey {below.storey} (near {x:.1f}, {y:.1f} on that plan), more stairs than were found on this one, and how the two storeys stand is not known. "
                                       "Does it come up through this floor?", storey, (storey,)).id)
    for u in below.found if below and below.shift else ():
        if u.is_stair and u.stair and not any(_meets(f, u.stair, below.shift) for f in here):
            at = u.stair.middle[0] - below.shift[0], u.stair.middle[1] - below.shift[1]
            ask(f"A stair stands here on storey {below.storey}, and none was found on this one. Does it come up through this floor?", at)
    return holes, asked


def opening(s: Stair) -> list[Pt] | None:
    """The stair and the well between its flights, as one ring. None: the two do not make one."""
    if not s.well:
        return list(s.outline)
    inside = {i for i, p in enumerate(s.outline) if any(math.dist(p, q) <= 0.005 for q in s.well[1:-1])}
    first = next((i for i in inside if (i - 1) % len(s.outline) not in inside), None)
    if first is None:
        return None
    rest = [s.outline[(first + k) % len(s.outline)] for k in range(len(s.outline)) if (first + k) % len(s.outline) not in inside]
    want = s.area + g.shoelace_area(list(s.well))
    for ends in ((s.well[0], s.well[-1]), (s.well[-1], s.well[0])):
        ring = _tidy([*ends, *rest])
        if not _crosses(ring) and abs(g.shoelace_area(ring) - want) <= SAME_AREA * want:
            return ring
    return None


def _said(f: Found) -> str:
    return f"Not sure, because {'; '.join(f.doubts)}." if f.doubts else ""


def _over(s: Stair, under: Found, shift: Pt) -> bool:
    return under.is_stair and under.stair is not None and _shared(s, under.stair, shift) >= OVER * min(s.area, under.stair.area)


def _meets(f: Found, under: Stair, shift: Pt) -> bool:
    """Something was found here where the stair below is: it is held or asked about already."""
    if f.stair:
        return _shared(f.stair, under, shift) > 0
    x, y = under.middle[0] - shift[0], under.middle[1] - shift[1]
    return f.box[0] <= x <= f.box[2] and f.box[1] <= y <= f.box[3]


def _shared(s: Stair, under: Stair, shift: Pt) -> float:
    return g.shared_area([[(x + shift[0], y + shift[1]) for x, y in s.outline]], [list(under.outline)])


__all__ = ["Below", "offer", "opening"]
