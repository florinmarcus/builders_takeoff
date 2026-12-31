"""One place that may be two doors side by side (design: architecture/design/bim-reader-job.md, "Two doors side by side"). Two doors close together
in one wall become one place, and it was listed as one door with no word of it. Here code looks up the rooms all along the place and says why it is
no sure door. It never says that there are two: a person does. Plain numbers in metres.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from bim.reader.job.doors import BREAK_M, RADIUS_M

STEP_M = 0.05                 # the rooms are looked up this often along the place: under the thickness of a wall between two rooms, or a little over
STANDS_M = BREAK_M[0]         # a room stands along a place where it does so for as long as one narrow leaf's opening
ONE_LEAF_M = RADIUS_M[1]      # the widest single leaf we take for a door

RoomsAt = Callable[[float], Sequence[str | None]]             # the room held on each side of the wall, at a place along its axis; None: none is


def rooms_along(start: float, end: float, rooms_at: RoomsAt) -> tuple[dict[str, float], ...]:
    """For each side of the wall: the rooms that stand along the place, each with its length there, m, in the order they come."""
    n = max(1, math.ceil((end - start) / STEP_M))
    step = (end - start) / n
    out: list[dict[str, float]] = []
    for i in range(n):
        for side, room in enumerate(rooms_at(start + (i + 0.5) * step)):
            if side == len(out):
                out.append({})
            if room is not None:
                out[side][room] = out[side].get(room, 0.0) + step
    return tuple(out)


def why_two(what: str, start: float, end: float, rooms_at: RoomsAt) -> str:
    """Why a place the AI calls a door may be two; "" where nothing says so. `what`: the AI's word for it."""
    why = []
    if any(sum(long >= STANDS_M - STEP_M / 2 for long in side.values()) > 1 for side in rooms_along(start, end, rooms_at)):
        why.append("two rooms stand along one side of it")
    if what == "single door" and end - start > ONE_LEAF_M:
        why.append(f"it is {end - start:.2f} m wide, more than one single door")
    return ", and ".join(why)


__all__ = ["ONE_LEAF_M", "STANDS_M", "RoomsAt", "rooms_along", "why_two"]
