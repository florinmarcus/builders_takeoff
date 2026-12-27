"""What a house needs, and what of it the list does not hold (design: architecture/design/quantities.md, "Not measured"). A missing thing is said, never a 0."""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import BimModel
from bim.bimmodel import quantities as qty
from bim.joblist import asks as ak
from bim.joblist import held as h
from bim.joblist import lines as li


@dataclass(frozen=True)
class Need:
    name: str
    why: str                              # why it is not measured, when no line meets it
    where: str                            # where to look, or what would let us measure it
    met_by: str | None = None             # the item of the line that meets it; None: nothing in this list can


@dataclass(frozen=True)
class NotMeasured:
    name: str
    storey: str | None                    # None: the whole house
    why: str
    where: str


NOT_FOUND = "Looked for on this storey; nothing was found or could be held."
PLAN = "The floor plan."
HEIGHT = "Wall heights are not on a floor plan."
SECTIONS = "The section and elevation drawings."
NEEDS = (
    Need("Floor area", NOT_FOUND, PLAN, li.FLOOR),
    Need("Ceiling area", NOT_FOUND, PLAN, li.CEILING),
    Need("Skirting length", NOT_FOUND, PLAN, li.PERIMETER),
    Need("Inside doors", NOT_FOUND, PLAN, li.INSIDE_DOOR),
    Need("Outside doors", NOT_FOUND, PLAN, li.OUTSIDE_DOOR),
    Need("Inside walls, length", NOT_FOUND, PLAN, li.INSIDE_WALL),
    Need("Outside walls, length", NOT_FOUND, PLAN, li.OUTSIDE_WALL),
    Need("Outside walls, length round the outside face", "The outside walls as read do not all meet, so there is no closed line to measure round.", "The printed sizes along the outside of the plan.",
         li.ROUND),
    Need("Storey heights and wall heights", HEIGHT, SECTIONS),
    Need("Wall areas, inside and outside (brick, block, studwork, plaster, tiling, paint)", HEIGHT, SECTIONS),
    Need("Windows: count, size, sills, lintels", "Windows are not read yet.", "The window schedule and the window tags on the plan."),
    Need("Door frames, linings, architraves, ironmongery and lintels", "Only the doors are counted.", "The door schedule and the specification."),
    Need("Finishes: floors, walls, ceilings, decoration", "No finish is read against a room.", "The finishes schedule or the specification."),
    Need("Insulation, screeds, membranes, boarding", "The build-up of floors, walls and roof is not read.", "The construction notes and section drawings."),
    Need("Roof: covering, timbers, gutters, downpipes", "No roof drawing was read.", "The roof plan and sections."),
    Need("Foundations, ground floor build-up, digging", "No drawing of them was read.", "The structural engineer's drawings."),
    Need("Structure: beams, lintels, floor joists, posts", "The structure is not read.", "The structural engineer's drawings."),
    Need("Stairs, balustrades, lift", "The stair is seen and not measured.", "The stair drawings and the plan."),
    Need("Chimney, fireplace, bay roofs, boxings and other built-out parts", "They are not read as such; an outside wall may run straight past them.", "The plan and elevations."),
    Need("Drains and waste pipes, above and below ground", "Drainage is not read.", "The drainage drawing."),
    Need("Heating, hot and cold water, gas, electrics, ventilation, alarms", "Services are not read.", "The services drawings and the key on the plan."),
    Need("Kitchen, bathroom and other fittings; built-in cupboards", "Fittings are not read.", "The plan and the kitchen and bathroom layouts."),
    Need("Outside works: paths, drives, fences, gates, garden", "No site drawing was read.", "The site plan."),
    Need("Taking down, clearing, scaffold, site set-up, waste", "Not on a floor plan.", "A site visit and the specification."),
)


def not_measured(lines: Sequence[li.Line], storeys: Sequence[str], needs: Sequence[Need] = NEEDS) -> list[NotMeasured]:
    """Every need no line meets: for the whole house, or for the storeys that have none."""
    out = []
    for n in needs:
        without = [s for s in storeys if not any(x.item == n.met_by and x.storey == s for x in lines)] if n.met_by else list(storeys)
        if len(without) == len(storeys):
            out.append(NotMeasured(n.name, None, n.why, n.where))
        else:
            out += [NotMeasured(n.name, s, n.why, n.where) for s in without]
    return out


def left_out(m: BimModel, asks: Sequence[ak.Ask]) -> list[NotMeasured]:
    """The rooms whose skirting an answer leaves out, and those with a door of no known width, those that are all hole or open above, and the open ways: said by name, not dropped."""
    rooms = [r for r in m.rooms.values() if li.is_listed(r)]
    gone = [NotMeasured(f"{what}: {li.called(m, r)}", r.storey, why, "The stair drawings and the sections.") for r in rooms for what, area, why in (
        ("Floor", qty.floor_area, "Its floor is all hole."), ("Ceiling", qty.ceiling_area, "The floor above is open over it.")) if (v := area(m, r.id).number) is not None and v < h.SCRAP_M2]
    ways = Counter(o.storey for o in m.openings.values() if o.kind == "opening")
    gone += [NotMeasured(f"Open ways with no door in them: {n}", st, "Their width is off the skirting; nothing else of them is measured.", "The plan.") for st, n in ways.items()]
    for r in rooms:
        q, name = li.no_skirting(m, r, asks), f"Skirting: {li.called(m, r)}"
        if q and not q.waits:
            gone.append(NotMeasured(name, r.storey, f"Left out by the answer to question {q.number}.", "Nothing to do, unless the answer changes."))
        elif r.outline_area is not None and li.skirting(m, r.id)[0].number is None:
            gone.append(NotMeasured(name, r.storey, "The width of a door in its walls was not read, so its length is in no total.", "The door schedule and the plan."))
    return gone


__all__ = ["NEEDS", "Need", "NotMeasured", "left_out", "not_measured"]
