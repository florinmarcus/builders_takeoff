"""The rooms of the floor: each space offered to the BIM model with what is in doubt of it, the storey closed, and the floor check
(design: architecture/design/bim-reader-job.md)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from bim.bimmodel import Basis, RoomIn, Source, Value
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Accepted, Refused
from bim.bimmodel.floor_check import FloorCheck, floor_check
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
class RoomsRead:
    rooms: dict
    offered: list
    area_from: dict
    closed: Accepted | Refused
    check: FloorCheck
    asked_by_check: int


def rooms_of(b: FloorBuild, w: WallsRead, read: NamesRead, s: Spaces, d: Doubts) -> RoomsRead:
    cfg, words, src, st, ask, up, model, log, held, not_held, refused = b.cfg, b.words, b.src, b.st, b.ask, b.up, b.model, b.log, b.held, b.not_held, b.refused
    judged, by_hatch, ring, piers, printed, named, regions, outlines, floor_m2 = w.judged, w.by_hatch, w.cut.outside, w.piers, read.sheet, s.names, s.regions, s.outlines, s.floor_m2
    unproven, code_drew, not_sure, print_asked = d.unproven, d.code_drew, d.not_sure, d.print_asked
    rooms, rg, area_from = {}, [], {}
    for i, r in enumerate(regions):
        rid = f"RG{i + 1}"
        mine, who = named.inside(r), named.rooms(r)
        labels, check_m2 = [n.name for n in who], area_to_check(who)
        area = Value(check_m2[0], PRINTED[check_m2[1].split(":")[0]]) if check_m2 else None
        area_from[rid] = check_m2[1] if check_m2 else None
        middle = g.area_where([r.points], all)[1]
        word = word_at(words["RG"], rid, middle)
        rg.append({"id": rid, "names": labels, "area_m2": r.area, "at": middle, "is": word.get("is"),
                   "points": r.points})
        ceiling = word.get("ceiling", "not said")
        v = words.get("heights_mm", {}).get(word.get("height"))
        qn = not_sure.get(i) if len(labels) == 1 else ask("room with no name, or with two: cupboard, shaft, open plan, or a wall "
                                               "missed?", rid)
        loops = outlines[i]
        assumed = code_drew[i]
        qo = ask("a side of the outline is a line code drew: what stands there?", rid) if assumed else None
        if not assumed and i in unproven:
            assumed, qo = True, unproven[i]
        for cause in dict.fromkeys(judged[n] for loop in loops for e in loop if e.id in held and (n := stem(held[e.id]["id"])) in judged
                                   and (n not in by_hatch or e.face == by_hatch[n] and math.dist(e.start, e.end) > JOIN_M)):         # a room on the side with the drawn line is as sure as any
            q = ask(cause, rid)                               # W1.383: the wall's own question names each room beside it, and the room is as assumed as the wall
            assumed, qo = True, qo or q
        if i in print_asked:                                  # its other questions name it too, and stand
            assumed, qo = True, print_asked[i]
        room = dict(  # noqa: C408
                    storey=st, loops=loops, names=tuple(labels), label_at=tuple(up(n.at) for n in mine),
                    names_question=qn, ceiling=ceiling if ceiling != "cannot tell" else "not said",
                    height=Value(v / 1000, Basis.DIMENSIONED) if v else Value(None, Basis.MISSING, ask(
                        "ceiling height not printed or not told for this room", rid)),
                    printed_area=area,
                    source=Source(src, 1, f"empty space {rid} between the walls held, found by code"
                                  + (f"; ceiling from {cfg['ceilings_number']}" if word else "")))
        r_ = model.add_room(RoomIn(**room, outline_basis=Basis.ASSUMED if assumed else Basis.CALCULATED,
                                   outline_question=qo))
        log.append({"id": rid, "answer": r_.id if r_.accepted else r_.rule})
        if not r_.accepted:
            not_held.append({"id": rid, "what": "room", "names": labels, "rule": r_.rule, "message": r_.message,
                             "outline_m2": r.area, "printed_m2": area.number if area else None,
                             "printed_from": area_from[rid]})
            if r_.rule == "room-area":                        # the third look changes nothing here: held, marked
                r_ = model.add_room(RoomIn(**room, outline_basis=Basis.ASSUMED, outline_question=ask(
                    f"outline {r.area:.2f} m2, the sheet gives {area.number:g} m2 ({area_from[rid]})", rid)))
        if r_.accepted:
            rooms[r_.id] = rid
    homes = [n.area for n in printed.homes if n.area is not None]
    if homes and abs(sum(homes) - floor_m2) > sum(homes) * AREA_PCT / 100:
        ask(f"the homes or the storey print {' + '.join(f'{a:g}' for a in homes)} = {sum(homes):g} m2 and this floor's spaces come to {floor_m2:.1f} m2: do they hold more than this floor?", st)
    closed = model.close_storey(st)                           # after the rooms: a closed storey takes no more
    if not closed.accepted:
        ask("the outside walls do not close: " + closed.message, *(x.end[0] for x in ring.loose) or (st,))
    check = floor_check(model, st, names_read=[(n.name, up(n.at)) for n in named.all], piers=piers,
                        refused=refused)
    before = len(model.questions)
    for a in check.asks:
        ask(a.cause, *a.ids)
    return RoomsRead(rooms, rg, area_from, closed, check, len(model.questions) - before)
