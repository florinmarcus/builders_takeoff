"""The inside face of the outside walls, room by room, on lines of its own (W1.586; design: architecture/design/linings.md). It is the part of the walls to
finish that lies on outside walls, taken from that very sum (`lines.room_walls`), and measures nothing again."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from bim.joblist import doubts as db
from bim.joblist import height_said as hs
from bim.joblist import lines as li
from bim.joblist.held import Held

LEAST_M2 = 0.005                          # less than this would print as nothing
OF_IT = "; {:.2f} m2 of it lie on the inside face of outside walls, which stands on a line of its own too"
HOW = "what of the walls of the room lies on outside walls, by the same heights; an old or solid inside wall that gets boards is yours to add"
STILL = "; {} of its doors are still in it, as their size is not known: too large"


def added(lines: Sequence[li.Line], of: Mapping[str, Held], notes: Mapping[str, str], has_totals: bool = True) -> list[li.Line]:
    """The lines, those of the walls to finish with how much of them is that, and the new ones with their totals. `of`: the floors as held;
    `notes`: of a floor, what each of its lines says of the scale. `has_totals`: not on the sheet of what is not theirs."""
    own = [_one(x, of[x.storey], notes.get(x.storey, "")) for x in lines if x.lining > LEAST_M2]
    if not own:
        return list(lines)
    # beside all that is not a room's walls, by the code of every other total: a floor, a doubt or a room listed apart is told as it is there
    beside = [x for x in lines if x.item != li.ROOM_WALLS or x.what == li.TOTAL]
    new = [x for x in li.with_totals([*beside, *own]) if x.item == li.ROOM_WALLS] if has_totals else own
    much = {(x.storey, x.room): x.quantity for x in new}

    def told(x: li.Line) -> li.Line:
        m2 = much.get((x.storey, x.room)) if x.item == li.ROOM_WALLS else None
        return replace(x, how=x.how + OF_IT.format(m2)) if m2 else x
    return [*map(told, lines), *(replace(x, item=li.LINING) for x in new)]


def _one(x: li.Line, h: Held, note: str) -> li.Line:
    m = h.model
    out = [i for i in x.elements if i in m.walls and m.walls[i].external]
    doors = tuple(d for d in x.doors if m.walls[m.openings[d.id].wall].external)
    still = STILL.format(sum(d.count for d in doors if not d.is_off)) * any(not d.is_off for d in doors)
    windows = "; windows are not read, so none is taken off" * (x.storey not in h.looked)
    boarded = db.Doubt("boarded", x.storey, db.text("boarded"), (x.room,))
    found = "".join(f"; {d.found}" for d in x.doubts if d.found and d.found in x.how)
    how = f"{m.rooms[x.room].height.number:.3f} m from floor to ceiling, {hs.known(h, (x.room,))[1]}; {HOW}{still}{windows}{found}{f'; {note}' if note else ''}"
    return replace(x, quantity=x.lining, elements=(x.room, *out, *(d.id for d in doors)), how=how, doors=doors, lining=0.0, doubts=(*x.doubts, boarded))


__all__ = ["added"]
