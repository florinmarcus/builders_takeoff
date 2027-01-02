"""The gaps at the free ends of the walls held, and the AI's word for each (design: architecture/design/reader-walls.md)."""
from __future__ import annotations

import math

from bim.bimmodel import geometry as g
from bim.bimmodel.regions import free_ends
from bim.faults import Refused


def ends_of(w, at):
    return w.face_a[at], w.face_b[at]


def gaps_of(walls):
    """The gaps at the free wall ends, one for each pair of ends; and for each end (wall, 0 or 1) the gap it is at."""
    gaps, seen, at = [], {}, {}
    for e in free_ends(walls.values()):
        key = tuple(sorted((round(e.start[0] + e.end[0], 2), round(e.start[1] + e.end[1], 2)))) if e.end else tuple(e.start)
        if key not in seen:
            seen[key] = f"G{len(gaps) + 1}"
            gaps.append({"id": seen[key], "from": e.wall, "to": e.ahead, "start": e.start, "end": e.end, "length_m": e.length})
        w = walls[e.wall]
        at[e.wall, min((0, 1), key=lambda k: math.dist(e.start, g.midpoint(*ends_of(w, k))))] = seen[key]
    return gaps, at


def word_at(words, i, at):
    """The AI's word for an id, given for this very place: ids move when the reading changes."""
    w = words.get(i, {})
    if w and math.dist(w["at"], at) > 0.05:
        raise Refused(f"{i} has moved since it was labelled: label again")
    return w


__all__ = ["gaps_of", "word_at"]
