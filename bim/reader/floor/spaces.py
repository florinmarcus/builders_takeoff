"""The spaces of one floor: the lines that close the gaps between the walls held, and what stands between walls and lines
(design: architecture/design/reader-rooms.md)."""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from bim.bimmodel import geometry as g
from bim.bimmodel.regions import ClosingLine, Region
from bim.reader.floor.gaps import word_at
from bim.reader.floor.lines import END_MM, rough
from bim.reader.floor.names import Names, NamesRead
from bim.reader.floor.walls import FloorBuild, WallsRead
from bim.reader.job.doors import swings
from bim.reader.job.ends import THROUGH
from bim.reader.job.open_lines import Opened, Seen, along_walls, not_held, open_lines
from bim.reader.job.room_names import RoomName, area_to_check, fits_no_room

# what the AI may say stands in a gap, and the edge it makes; anything else closes nothing
KINDS = {"open between rooms": "open", "glazed screen": "other", "not sure": "assumed",
         THROUGH: "assumed"}


@dataclass(frozen=True)
class Closing:
    lines: list[ClosingLine]                                  # drawn by code, one for each gap that the AI's word closes
    shut: dict[str, str]                                      # each gap that is closed, and as what
    glass: list[dict]                                         # the thin glass lines, and what the AI said of each
    screens: list[ClosingLine]                                # those of them that are screens


@dataclass(frozen=True)
class Spaces:
    """`names`: with those in doubt added, and the areas taken off that are not their space's own."""
    opened: Opened
    outlines: list                                            # each space's edges, by the walls and the lines they run along
    names: Names
    doubtful: dict[tuple, RoomName]                           # by where it is printed: a text the AI cannot tell, the only name of its space
    too_large: dict[int, list[RoomName]]                      # by the space's place in the list: the prints that are not its own
    floor_m2: float
    drawn: list                                               # the sheet's drawn lines
    leaves: list                                              # the doors' curves among them
    was_seen: dict                                            # walls that were read and are not held, by their faces
    unheld: dict                                              # those of them that no wall held stands for

    @property
    def regions(self) -> tuple[Region, ...]:
        return self.opened.regions


def closing(b: FloorBuild, w: WallsRead, run: Path) -> Closing:
    """What closes the gaps at the walls' ends, before any space is known."""
    ends = w.ends
    ran = {(r.wall, r.at) for r in ends.run.ran}
    shut = {i: "run on to the wall it meets" for (wall, at), i in ends.gap_of.items() if (ends.own[wall], at) in ran}
    shut |= dict.fromkeys(w.over, "wall run on through an opening")
    lines = []
    for gap in ends.gaps:
        word = word_at(b.words["G"], gap["id"], gap["start"]).get("what")
        if gap["end"] and word in KINDS and gap["id"] not in w.over:
            kind = KINDS[word]
            lines.append(ClosingLine(gap["start"], gap["end"], kind, gap["id"] if kind in ("open", "other") else None))
            shut[gap["id"]] = word
    # W1.249: a thin glass screen is an edge between two rooms, never a wall: it has no thickness here
    glass = json.loads((run / "glass.json").read_text(encoding="utf-8")) if (run / "glass.json").exists() else []
    screens = [ClosingLine(tuple(x["start"]), tuple(x["end"]), "other", x["id"]) for x in glass if x["what"] == "glass screen"]
    for x in glass:
        if x["what"] == "not sure":
            b.ask(f"{x['id']}, a line drawn from wall to wall across {x['space']}: is it a glass screen between two rooms?", x["id"])
    return Closing(lines, shut, glass, screens)


def found(b: FloorBuild, w: WallsRead, closed: Closing, read: NamesRead) -> Spaces:
    """The spaces, and the names as they stand in them. It asks nothing.
    The names change twice: each time they are handed on as new ones, and what is looked at before keeps the ones before."""
    walls, as_printed = list(b.model.walls.values()), read.as_printed
    # W1.244, W1.336: a line of ours cuts no room the sheet says is whole, and none where nothing stands there
    # W1.349: but it stays, and is asked about, where a wall was seen that is not held, or a door is drawn
    drawn = b.sheet.lines(b.found["scale"])
    leaves = swings(drawn)
    was_seen = seen_and_not_held(b, w)
    unheld = not_held(was_seen, walls)
    opened = open_lines(walls, closed.lines, w.piers, as_printed.printed, closed.screens, Seen(unheld, leaves, END_MM * b.k))
    b.place_words("RG", ({"id": f"RG{i}", "at": g.area_where([r.points], all)[1], "area_m2": r.area} for i, r in enumerate(opened.regions, 1)))
    outlines = [along_walls(r.loops, walls) for r in opened.regions]
    doubtful = in_doubt(opened.regions, as_printed, read.sheet.maybe)
    with_doubtful = as_printed.but([*as_printed.all, *doubtful.values()])
    floor_m2 = sum(r.area for r in opened.regions)
    too_large = not_its_own(opened.regions, with_doubtful, floor_m2)
    wrong = {(n.name, n.at) for ns in too_large.values() for n in ns}
    areas_off = with_doubtful.but(replace(n, area=None, size=None, area_from=None) if (n.name, n.at) in wrong else n for n in with_doubtful.all)
    return Spaces(opened, outlines, areas_off, doubtful, too_large, floor_m2, drawn, leaves, was_seen, unheld)


def seen_and_not_held(b: FloorBuild, w: WallsRead) -> dict:
    """The walls that the reading saw and the BIM model refused, and the bent traces that no curved wall came of, each by its faces."""
    as_read = {s.id: (s.face_a, s.face_b) for s in w.settled} | w.as_found        # before any end was moved
    nobody_saw = {x.wall.id for x in w.ends.run.stretches}     # W1.452: any other wall was read, one that is assumed too
    return {**{i: as_read.get(i, (x.face_a, x.face_b)) for i, x in b.refused if i not in nobody_saw}, **{
        t["id"]: tuple(tuple(map(b.up, f)) for f in rough(t)) for t, _ in w.bent if not any(t["id"] in c.traces for c in w.arcs)}}


def in_doubt(regions: Sequence[Region], names: Names, maybe: Sequence[RoomName]) -> dict[tuple, RoomName]:
    """W1.337: a text the AI cannot tell is the name, with a question, of a space that prints no other."""
    return {n.at: n for r in regions if not names.inside(r) for n in maybe if g.point_in(names.up(n.at), r.points)}


def not_its_own(regions: Sequence[Region], names: Names, floor_m2: float) -> dict[int, list[RoomName]]:
    """A print that cannot be its space's own, over twice the space or fitting the whole floor instead, is no area of a room."""
    out: dict[int, list[RoomName]] = {}
    for i, r in enumerate(regions):
        for n in names.inside(r):
            if (area := area_to_check([n])) and fits_no_room(area[0], r.area, floor_m2, len(regions) == 1):
                out.setdefault(i, []).append(replace(n, area=area[0]))
    return out


__all__ = ["Closing", "Spaces", "closing", "found"]
