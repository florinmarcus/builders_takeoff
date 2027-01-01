"""The rooms of the floor: each space offered to the BIM model with what is in doubt of it, the storey closed, and the floor check
(design: architecture/design/bim-reader-job.md)."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from bim.bimmodel import Basis, RoomIn, Source, Value
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Accepted, Refused
from bim.bimmodel.floor_check import FloorCheck, floor_check
from bim.bimmodel.regions import Region
from bim.bimmodel.room_rules import AREA_PCT
from bim.bimmodel.rules import JOIN_M
from bim.reader.floor.gaps import word_at
from bim.reader.floor.lines import stem
from bim.reader.floor.names import NamesRead
from bim.reader.floor.space_doubts import Doubts
from bim.reader.floor.spaces import Spaces
from bim.reader.floor.walls import FloorBuild, WallsRead
from bim.reader.job.room_names import area_to_check

PRINTED = {"printed at the name": Basis.DIMENSIONED, "from the sheet's room list": Basis.SCHEDULE,
           "calculated from the printed sizes": Basis.CALCULATED, "summed": Basis.CALCULATED}


@dataclass(frozen=True)
class Space:
    """One space as it is offered."""
    id: str
    region: Region
    loops: list
    at: list[tuple]                                           # where the names in it are printed
    names: list[str]                                          # the rooms they name
    area: Value | None                                        # the area the sheet gives it
    area_from: str | None
    middle: tuple
    word: dict                                                # what the AI said of it


@dataclass(frozen=True)
class RoomsRead:
    rooms: dict[str, str]                                     # each room held: its space
    spaces: list[Space]
    closed: Accepted | Refused
    check: FloorCheck
    asked_by_check: int


def read_rooms(b: FloorBuild, w: WallsRead, read: NamesRead, s: Spaces, d: Doubts) -> RoomsRead:
    """Each space in turn, then what is said of the whole floor; the questions get their ids in this order."""
    rooms, seen = {}, [one_space(b, s, i) for i in range(len(s.regions))]
    for i, x in enumerate(seen):
        name = d.not_sure.get(i) if len(x.names) == 1 else b.ask("room with no name, or with two: cupboard, shaft, open plan, or a wall missed?", x.id)
        if got := offered(b, x, name, outline_doubt(b, w, d, i, x)):
            rooms[got] = x.id
    homes_add_up(b, read, s.floor_m2)
    closed = b.model.close_storey(b.st)                       # after the rooms: a closed storey takes no more
    if not closed.accepted:
        b.ask("the outside walls do not close: " + closed.message, *(x.end[0] for x in w.cut.outside.loose) or (b.st,))
    check = floor_check(b.model, b.st, names_read=[(n.name, b.up(n.at)) for n in s.names.all], piers=w.piers, refused=b.refused)
    before = len(b.model.questions)
    for a in check.asks:
        b.ask(a.cause, *a.ids)
    return RoomsRead(rooms, seen, closed, check, len(b.model.questions) - before)


def one_space(b: FloorBuild, s: Spaces, i: int) -> Space:
    r, rid = s.regions[i], f"RG{i + 1}"
    who = s.names.rooms(r)
    area, how = area_to_check(who) or (None, None)
    middle = g.area_where([r.points], all)[1]
    return Space(rid, r, s.outlines[i], [b.up(n.at) for n in s.names.inside(r)], [n.name for n in who],
                 how and Value(area, PRINTED[how.split(":")[0]]), how, middle, word_at(b.words["RG"], rid, middle))


def outline_doubt(b: FloorBuild, w: WallsRead, d: Doubts, i: int, x: Space) -> str | None:
    """The question an outline is held with: a room is as assumed as the walls round it. None: it is calculated from walls that are sure."""
    out = b.ask("a side of the outline is a line code drew: what stands there?", x.id) if d.code_drew[i] else d.unproven.get(i)
    # a room on the side with the drawn line is as sure as any
    for cause in dict.fromkeys(w.judged[n] for loop in x.loops for e in loop if e.id in b.held and (n := stem(b.held[e.id]["id"])) in w.judged
                               and (n not in w.by_hatch or e.face == w.by_hatch[n] and math.dist(e.start, e.end) > JOIN_M)):
        q = b.ask(cause, x.id)                                # W1.383: the wall's own question names each room beside it
        out = out or q
    return d.print_asked.get(i, out)                          # its other questions name it too, and stand


def offered(b: FloorBuild, x: Space, name: str | None, outline: str | None) -> str | None:
    """One space to the BIM model as a room: its id there, if it is held. `name`, `outline`: the questions on these."""
    ceiling, high = x.word.get("ceiling", "not said"), b.words.get("heights_mm", {}).get(x.word.get("height"))
    height = Value(high / 1000, Basis.DIMENSIONED) if high else Value(None, Basis.MISSING, b.ask("ceiling height not printed or not told for this room", x.id))
    room = RoomIn(storey=b.st, loops=x.loops, names=tuple(x.names), label_at=tuple(x.at), names_question=name,
                  ceiling=ceiling if ceiling != "cannot tell" else "not said", height=height, printed_area=x.area,
                  outline_basis=Basis.ASSUMED if outline else Basis.CALCULATED, outline_question=outline,
                  source=Source(b.src, 1, f"empty space {x.id} between the walls held, found by code"
                                + (f"; ceiling from {b.cfg['ceilings_number']}" if x.word else "")))
    got = b.model.add_room(room)
    b.log.append({"id": x.id, "answer": got.id if got.accepted else got.rule})
    if not got.accepted:
        b.not_held.append({"id": x.id, "what": "room", "names": x.names, "rule": got.rule, "message": got.message,
                           "outline_m2": x.region.area, "printed_m2": x.area.number if x.area else None, "printed_from": x.area_from})
        if got.rule == "room-area":                           # the third look changes nothing here: held, marked
            got = b.model.add_room(replace(room, outline_basis=Basis.ASSUMED, outline_question=b.ask(
                f"outline {x.region.area:.2f} m2, the sheet gives {x.area.number:g} m2 ({x.area_from})", x.id)))
    return got.id if got.accepted else None


def homes_add_up(b: FloorBuild, read: NamesRead, floor_m2: float) -> None:
    homes = [n.area for n in read.sheet.homes if n.area is not None]
    if homes and abs(sum(homes) - floor_m2) > sum(homes) * AREA_PCT / 100:
        b.ask(f"the homes or the storey print {' + '.join(f'{a:g}' for a in homes)} = {sum(homes):g} m2 and this floor's spaces come to {floor_m2:.1f} m2: "
              "do they hold more than this floor?", b.st)


__all__ = ["RoomsRead", "Space", "read_rooms"]
