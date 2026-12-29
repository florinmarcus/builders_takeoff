"""What stands in a pocket that outside walls shut beside the house: a room's word, a door, or a space the AI knows. Only a pocket where none of
them is found may be left out of the ring (design: architecture/design/bim-reader-job.md, "A pocket beside the ring").
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.bimmodel.rules import JOIN_M
from bim.reader.job.doors import Swing
from bim.reader.job.room_names import WORDS

DOOR_M = 0.3                  # a swing this near the pocket's middle lines stands in one of its walls
NOTHING_SAID = ("cannot tell", "void")


def stands_in(pocket: Sequence[Pt], texts: Iterable[tuple[str, Pt]], names: Iterable[Pt], swings: Iterable[Swing], said: Iterable[tuple[str, Pt]],
              bodies: Sequence[Sequence[Pt]] = ()) -> str | None:
    """Why the pocket is no empty one; None when nothing is found in it. `pocket`: the middle lines of its walls. `texts`: every printed line
    and its middle; `names`: where a room's name, or what may be one, is printed; `said`: the AI's word for each space, and a point in it;
    `bodies`: the walls' outlines."""
    def within(p: Pt) -> bool:
        return g.point_in(p, [list(pocket)])

    if any(map(within, names)):
        return "a room's name is printed in it"
    for text, at in texts:
        if within(at) and set(re.findall(r"[a-z']+", text.lower())) & set(WORDS["room"]):
            return "a room word is printed in it"
    sides = [(a, pocket[(i + 1) % len(pocket)]) for i, a in enumerate(pocket)]
    for s in swings:
        if any(all(_in_wall(p, b) for p in s.curve) for b in bodies):
            continue                                          # a leaf opens out of its wall: this is a window's frame, or hatching
        if any(within(p) or min(g.distance_to_segment(p, side) for side in sides) <= DOOR_M for p in (s.hinge, *s.curve)):
            return "a door stands in it or in its walls"
    spaces = [what for what, at in said if within(at)]
    if not spaces:
        return "nobody has said what stands in it"
    known = [what for what in spaces if what not in NOTHING_SAID]
    return f"the AI calls it a {known[0]}" if known else None


def _in_wall(p: Pt, body: Sequence[Pt]) -> bool:
    return g.point_in(p, [list(body)]) or any(g.distance_to_segment(p, (a, body[(i + 1) % len(body)])) <= JOIN_M for i, a in enumerate(body))
