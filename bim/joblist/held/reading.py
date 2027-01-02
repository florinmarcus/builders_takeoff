"""One saved reading of a storey, what an answer takes out of it or says of it, and how a thing is looked up in it
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from bim.bimmodel import LoneDoorIn
from bim.bimmodel import geometry as g
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import floor_said as fs
from bim.joblist import no_floor as nf
from bim.joblist import old_walls as ow
from bim.joblist import questions as qs
from bim.joblist import stairs as sr
from bim.joblist import wall_types as wt

FLAT = ("flat", "not said")               # not said: taken as flat, with a question
SLOPES, BY_ANSWER, IN_PART = "sloping or stepped", "you said that it slopes or steps", "you said that a part of it slopes or steps"
SAID_SLOPES = {qs.SLOPES: BY_ANSWER, qs.SLOPES_IN_PART: IN_PART}


@dataclass(frozen=True)
class Taken:
    """A door an answer took out of a reading, by itself or with its wall, as it was held (architecture/design/questions.md#does-not-come-back)."""
    storey: str
    tag: str | None
    at: tuple[float, float]
    wall_m: float = 0.0                   # it went with its wall, this thick; 0: by itself


@dataclass(frozen=True)
class RoomSaid:
    """What an answer says of rooms of a reading, by the reading's own ids: that they are one space, or that their ceiling slopes (W1.478)."""
    storey: str
    does: str                             # `questions.ONE_SPACE`, one of `SLOPING`, `NO_FLOOR` or `ADDS`
    rooms: tuple[str, ...]
    m2: tuple[nf.Part, ...] = ()          # NO_FLOOR: how many m2 have none, by room (`no_floor.by_room`)
    asks: str = ""                        # and the kind of question it answers, with its words, the answer's and its place
    text: str = ""
    words: str = ""
    place: str = ""
    door: LoneDoorIn | None = None        # ADDS: the door, as the reading that asked has it


@dataclass(frozen=True)
class Reading:
    """One storey as read: `answers` and `doors` as `proto/w1232` saves them. `scale` turns their paper mm into metres."""
    storey: str
    answers: dict
    doors: dict
    scale: float
    sheet: str
    page: int = 1
    stairs: tuple[sr.Seen, ...] | None = None                 # what the stairs step found on this plan; None: it did not run
    seen: tuple = ()                                          # what a look at other sheets adds: `by_eye.Level`, `Ceiling`, `Height`, `Hole`, `Bay`
    openings: dict | None = None                              # as `proto/w1232/openings.py` saves them; None: nobody looked for windows
    floor_said: tuple[fs.FloorAnswer, ...] = ()               # what a person said at gate 2 of its spaces on no floor line
    slopes: dict[str, str] = field(default_factory=dict)      # the rooms whose ceiling a person said slopes, and the words: `SAID_SLOPES`
    old: ow.OldWalls | None = None                            # by the plan as it is now, which part of each wall stands; None: none was named
    types: wt.TypesSaid | None = None                         # the types a person gave its inside walls
    nearly: str = ""                                          # what a person said at gate 2 is wrong with its outline, which is nearly right

    def up(self, p: Sequence[float]) -> tuple[float, float]:
        return p[0] * self.scale / 1000, -p[1] * self.scale / 1000


def texts_printed(r: Reading) -> list[tuple[str, tuple[float, float]]]:
    return [(t["text"], r.up(((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2))) for t in r.answers["unsure_texts"]]


def shape_of(room: dict) -> list:
    return [[tuple(e["from"]) for e in loop] for loop in room["loops"]]


def rooms_called(r: Reading, ref: eye.Ref) -> list[str]:
    """The reading's rooms a name or a place means. A room with no name read goes by any text printed in it."""
    return [i for i, x in r.answers["rooms"].items()
            if eye.is_room(ref, x["names"] or [t for t, p in texts_printed(r) if g.point_in(p, shape_of(x))], shape_of(x))]


def region_of(x: dict) -> str:
    """The region of a room as first read, parted since or not."""
    return x.get("was", x["region"])


def ceiling_read(r: Reading, asks: Sequence[ak.Ask], i: str) -> tuple[str, ak.Ask | eye.Ceiling | str | None]:
    """What a room's ceiling goes as, and what says so. Flat where one printed height stands against the drop or slope seen (`with_drops`), in each part of a space found
    again; a drop joined to a slope, or to another height, is as seen."""
    word, says = ceiling_as_seen(r, asks, i)
    drops = {p.get("drop") for p in r.answers["rooms"][i].get("parts", {}).values() or [r.answers["rooms"][i]]}
    return ("flat", None) if says is None and len(drops) == 1 and drops != {None} else (word, says)


def ceiling_as_seen(r: Reading, asks: Sequence[ak.Ask], i: str) -> tuple[str, ak.Ask | eye.Ceiling | str | None]:
    """An answer, before a section, before the look at the rooms. A slope said of one part of a space is one of the whole, in a part."""
    def about(refs) -> bool:
        return any(i in rooms_called(r, ref) for ref in refs)
    if parts := r.answers["rooms"][i].get("parts"):           # found again without a wall: what is said of one part is not said of the whole
        got = [ceiling_as_seen(replace(r, answers={**r.answers, "rooms": parts}), asks, p) for p in parts]
        if any(by in SAID_SLOPES.values() for _, by in got):
            return SLOPES, BY_ANSWER if all(by == BY_ANSWER for _, by in got) else IN_PART
        return got[0] if all(x == got[0] for x in got) else ("not said", None)
    word = r.answers["rooms"][i]["ceiling"]
    if word == "none":
        return word, None
    if i.split("/")[0] in r.slopes:                           # said of a space, and so of the parts another answer parts it in
        return SLOPES, r.slopes[i.split("/")[0]]
    if over := next((y for y in asks if y.kind == ak.CEILING and about(ref for s, ref in y.rooms if s == r.storey)), None):
        return "flat" if over.choice == "flat" else "sloping or stepped", over
    drawn = next((x for x in r.seen if isinstance(x, eye.Ceiling) and about(x.rooms)), None)
    return (drawn.word if drawn else word), drawn


def in_names(cause: str, r: Reading) -> str:
    """The reading's question with its own ids said in words: they mean nothing beside ours."""
    rooms = {k: x["names"][0] if x["names"] else "a space with no name" for i, x in r.answers["rooms"].items() for k in (i, x["region"], x.get("was"))}
    parts = {k: x["names"][0] if x["names"] else "a space with no name" for y in r.answers["rooms"].values() for i, x in y.get("parts", {}).items() for k in (i, x["region"], x.get("was"))}
    rooms = parts | rooms                                     # a space that is one now: its parts keep their names in the words, so that the question stays the same
    walls = {k for i, x in r.answers["walls"].items() for k in (i, x["id"])}
    return re.sub(r"\b[A-Z]{1,2}\d+(?:/\d+)?\b", lambda x: rooms.get(x[0]) or ("a wall" if x[0] in walls else "a place on the plan"), cause)
