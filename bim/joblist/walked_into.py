"""A space the AI labelled a stair, a void or a lift that a person walks into is a room (W1.462, from W1.404; design: architecture/design/quantities.md, "A room read as a
stair or a void"). The label is kept; the printed name, the door and the drawn flight decide. Metres, no AI."""
from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist.places import UNDER_M2
from bim.joblist.stairs import Seen
from bim.reader.job.room_names import names_a_room

LABELS = ("stair", "void", "lift")        # what the AI may call it; a shaft stays out, whatever is printed in it
CLEAR_M2 = 1.0                            # more of the space than this beside its drawn flight: a person can stand there
IN_WALL_M = 0.3                           # the middle of a wall of 600 mm, the thickest new one, is this far from its room
WORD = re.compile(r"[^\W\d]{2}")          # a number or a code is none


def with_rooms(rooms: dict[str, dict], doors: Iterable[dict], stairs: Sequence[Seen] | None, texts: Sequence[tuple[str, Pt]], crosses: Sequence[Pt],
               scrap: float) -> dict[str, dict]:
    """The reading's rooms, each such space held as a room with a ceiling not said, and `walked`: its label and what says so. `doors`: the inside doors read. `stairs`:
    what the stairs step found; None: it did not run. `texts`: those printed that are in no name, each with its place; `crosses`: the middle of each crossed box saved. Under `scrap` m2 it is no room."""
    swings = [tuple(d["at"]) for d in doors if d.get("how") == "swing"]
    against, out = [*(p for t, p in texts if WORD.search(t) and not names_a_room(t)), *crosses], {}
    for i, x in rooms.items():
        why = _why(x, swings, stairs, against) if x["ceiling"] == "none" and x["is"] in LABELS and x["outline_m2"] >= scrap else ""
        out[i] = {**x, "ceiling": "not said", "walked": (x["is"], why)} if why else x
    return out


def _why(x: dict, swings: Sequence[Pt], stairs: Sequence[Seen] | None, against: Sequence[Pt]) -> str:
    """What says that a person walks into this space; empty: nothing does. A lift has a door of its own, so there only the name tells.
    `against`: where the sheet prints a word that is no known room's name, or draws a crossed box. What it says we do not judge, and a door does not overrule it."""
    if name := next((n for n in x["names"] if names_a_room(n)), None):
        return f'"{name}" is printed in it'
    if x["names"] or x["is"] == "lift" or stairs is None or not any(_beside(at, x) for at in swings):
        return ""
    space = [[tuple(e["from"]) for e in loop] for loop in x["loops"]]
    if any(g.point_in(p, space) for p in against):
        return ""
    flights = [f for s in stairs if s.is_stair and g.shared_area(space, f := [list(s.outline)]) > UNDER_M2]
    if x["is"] == "stair" and not flights:
        return ""                                             # the flight was not found, so what is beside it is not known
    clear = g.area_where([space, *flights], lambda t: t[0] and not any(t[1:]))[0]
    return f"a door swings on it and {f'{clear:.2f} m2 of it is beside the stair drawn there' if flights else 'no stair is drawn in it'}" if clear > CLEAR_M2 else ""


def _beside(at: Pt, room: dict) -> bool:
    """Whether a door stands in a wall of the room, by its place: a saved door calls its rooms as they were numbered when it was read."""
    for a, b in ((tuple(e["from"]), tuple(e["to"])) for loop in room["loops"] for e in loop):
        along = g.dot(g.sub(at, a), g.sub(b, a))
        if 0 <= along <= math.dist(a, b) ** 2 and g.distance_to_line(at, (a, b)) <= IN_WALL_M:
            return True
    return False


__all__ = ["CLEAR_M2", "LABELS", "with_rooms"]
