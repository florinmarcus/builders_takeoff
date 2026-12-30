"""What a house needs, and what of it the list does not hold (design: architecture/design/quantities.md, "Not measured"). A missing thing is said, never a 0."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist.held import Held, is_listed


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
ALL_ROOF = "Every outside wall read on this storey is taken to have the roof space behind it, by eye, so none of them is counted here."
PLAN = "The floor plan."
HEIGHT = "Heights are not on a floor plan, and none is taken for this."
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
    Need("Inside walls, area", "No height was given for these walls, and the rooms beside them do not have one height and a flat ceiling, as far as we know.", SECTIONS, li.WALL_GROSS),
    Need("Walls of the rooms, area (plaster, tiling, paint)", "No height from floor to ceiling was given, or no flat ceiling is over them.", SECTIONS, li.ROOM_WALLS),
    Need("Storey heights, and the area of the outside walls (brick, block, cladding)", HEIGHT, SECTIONS),
    Need("Windows: count, size, sills, lintels", "Windows are not read yet.", "The window schedule and the window tags on the plan.", li.WINDOW),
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


def not_measured(lines: Sequence[li.Line], storeys: Sequence[str], needs: Sequence[Need] = NEEDS, looked: Iterable[str] = ()) -> list[NotMeasured]:
    """Every need no line meets: for the whole house, or for the storeys that have none. `looked`: the storeys whose windows were looked for."""
    out, looked, has = [], set(looked), {(x.item, x.storey) for x in lines}
    roof = {s for s in storeys if (li.ROOF_WALL, s) in has and (li.OUTSIDE_WALL, s) not in has}       # their walls are on the line of their own: "nothing was found" would be untrue
    for n in needs:
        if n.met_by == li.WINDOW and looked:                  # storey by storey: looked for and not there is not the same as not read
            out += [NotMeasured(n.name, s, NOT_FOUND if s in looked else n.why, n.where) for s in storeys if not any((x.item, x.storey) == (n.met_by, s) for x in lines)]
            continue
        without = [s for s in storeys if not any(x.item == n.met_by and x.storey == s for x in lines)] if n.met_by else list(storeys)
        behind = roof if n.met_by in (li.OUTSIDE_WALL, li.ROUND) else set()
        if len(without) == len(storeys) and not behind:
            out.append(NotMeasured(n.name, None, n.why, n.where))
        else:
            out += [NotMeasured(n.name, s, ALL_ROOF if s in behind else n.why, n.where) for s in without]
    return out


GONE = {"all_hole": ("Floor", "Its floor is all hole.", "The stair drawings and the sections."), "all_open": ("Ceiling", "The floor above is open over it.", "The stair drawings and the sections."),
        "no_width": ("Skirting", "The width of a door in its walls was not read, so its length is in no total.", "The door schedule and the plan.")}


OURS = {"slopes": ("Ceiling and wall areas where the ceiling slopes", "The section drawings."), "units": ("Kitchen units along the walls", "The kitchen layout."), "unfilled": ("What stands in the part of the storey no room or wall fills", PLAN), "door_out": ("A door left out by your answer", PLAN), "lone_door_out": ("A door left out by your answer", PLAN),
        "screen_door": ("A screen's or a shower's door", PLAN), "wall_out": ("A wall left out by your answer", PLAN)}


def left_out(h: Held) -> list[NotMeasured]:
    """What is held and has no line, said by name: a floor all hole, a ceiling all open, the skirting an answer or an unread door leaves out, and the open ways."""
    m, gone, none = h.model, {}, {(d.storey, d.text) for d in h.doubts if d.kind == "room_lost" and d.settled}      # `none`: rooms a person said are none
    for r in (r for r in m.rooms.values() if is_listed(r)):
        for what, *said in (GONE[d.kind] for d in h.doubts if d.kind in GONE and r.id in d.about):
            gone[what, r.id] = said
        q = li.no_skirting(h, r.id)
        if q and not q.waits:
            gone["Skirting", r.id] = f"Left out by the answer to question {q.number}.", "Nothing to do, unless the answer changes."
        elif (long := li.skirting(h, r.id)[0].number) is not None and long < li.NO_LENGTH:
            gone["Skirting", r.id] = "No wall is left on any side of it.", PLAN
    inside = [o for o in m.openings.values() if o.kind == "door" and not pl.is_outside(m, o)]
    bare = [st for st in dict.fromkeys(o.storey for o in inside) if all(o.width.number is None for o in inside if o.storey == st)]
    ways = Counter(o.storey for o in m.openings.values() if o.kind == "opening")
    wait: dict[str, Counter] = {}                             # by storey: the rooms beside its walls with no height, and how many metres
    for w in (m.walls[i] for d in h.doubts if d.kind == "wall_wait" for i in d.about if m.walls[i].height.number is None):
        sides = [li.called(h, r) for r in m.rooms.values() if any((e.kind, e.id) == ("wall", w.id) for loop in r.loops for e in loop)]
        wait.setdefault(w.storey, Counter())[f"between {' and '.join(sides)}" if len(sides) > 1 else f"beside {sides[0]}" if sides else "beside no room we hold"] += w.length
    seen = [NotMeasured("Window sills and lintels", None, "Where a window starts above the floor is not read.", SECTIONS)] if h.windows else []
    seen += [NotMeasured(f"Roof lights, by their tags: {len(tags)}", st, f"{', '.join(tags)}. Their tags are read, and no size.", "The window schedule and the roof plan.") for st, tags in h.roof_lights.items()]
    seen += [NotMeasured(f"Outside doors and open ways our look at the outside walls found: {n}", st, "Not compared with the outside doors on the list, which come from the door tags.", PLAN) for st, n in h.other_openings.items()]
    seen += [NotMeasured("Walls to the roof space, area", st, "No height of these walls was read. The ceiling of the room beside them is not theirs.", SECTIONS)
             for st in dict.fromkeys(m.walls[b.wall].storey for b in m.backings.values() if b.behind == "roof space")]
    return seen + [NotMeasured(f"{what}: {li.called(h, m.rooms[i])}", m.rooms[i].storey, *said) for (what, i), said in gone.items()] + [
        NotMeasured(name, d.storey, d.text, where) for d in dict.fromkeys(h.doubts) if d.kind in OURS for name, where in (OURS[d.kind],)] + [
        NotMeasured(f"Room: {called}", st, words, PLAN) for (st, words), called in h.lost_rooms.items() if (st, words) not in none] + [
        NotMeasured(f"Open ways with no door in them: {n}", st, "Their width is off the skirting; nothing else of them is measured.", PLAN) for st, n in ways.items()] + [
        NotMeasured(li.DOORWAY, st, "The width of no door on this storey was read.", "The door schedule and the plan.") for st in bare] + [
        NotMeasured("Inside walls that wait for a height, area", st, "; ".join(f"{by}, {long:.3f} m" for by, long in of.items()) + ": no flat ceiling height is read beside them, or only for a part of what stands there, or a door is printed higher than the storey.", SECTIONS) for st, of in wait.items()]


__all__ = ["NEEDS", "Need", "NotMeasured", "left_out", "not_measured"]
