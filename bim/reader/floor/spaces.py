"""The spaces of one floor: the lines that close the gaps between the walls held, and what stands between walls and lines
(design: architecture/design/bim-reader-job.md)."""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from bim.bimmodel import geometry as g
from bim.bimmodel.regions import ClosingLine
from bim.reader.floor.gaps import word_at
from bim.reader.floor.lines import END_MM, rough
from bim.reader.floor.names import NamesRead
from bim.reader.floor.walls import FloorBuild, WallsRead
from bim.reader.job.doors import swings
from bim.reader.job.ends import THROUGH
from bim.reader.job.open_lines import Opened, Printed, Seen, along_walls, open_lines
from bim.reader.job.open_lines import not_held as walls_not_held
from bim.reader.job.room_names import area_to_check, fits_no_room, rooms_among

# what the AI may say stands in a gap, and the edge it makes; anything else closes nothing
KINDS = {"open between rooms": "open", "glazed screen": "other", "not sure": "assumed",
         THROUGH: "assumed"}


@dataclass(frozen=True)
class Closing:
    """The lines that close the gaps. `shut`: each gap that is closed, and as what; `glass`: what the AI said of the thin glass lines; `screens`: the lines of those that are screens."""
    lines: list
    shut: dict
    glass: list
    screens: list


@dataclass(frozen=True)
class Spaces:
    opened: Opened
    outlines: list
    names: list
    doubtful: dict
    too_large: dict
    floor_m2: float
    drawn: list
    leaves: list
    was_seen: dict
    unheld: dict
    read_in: Callable
    says: Callable
    place: Callable


def closing(b: FloorBuild, w: WallsRead, run: Path) -> Closing:
    gaps, gap_of, own, ends, over, words, ask = w.ends.gaps, w.ends.gap_of, w.ends.own, w.ends.run, w.over, b.words, b.ask
    ran = {(r.wall, r.at) for r in ends.ran}
    lines, shut = [], {i: "run on to the wall it meets" for (w, at), i in gap_of.items() if (own[w], at) in ran} | dict.fromkeys(over, "wall run on through an opening")
    for gap in gaps:
        word = word_at(words["G"], gap["id"], gap["start"]).get("what")
        if gap["end"] and word in KINDS and gap["id"] not in over:
            kind = KINDS[word]
            lines.append(ClosingLine(gap["start"], gap["end"], kind, gap["id"] if kind in ("open", "other") else None))
            shut[gap["id"]] = word

    # W1.249: a thin glass screen is an edge between two rooms, never a wall: it has no thickness here
    glass = json.loads((run / "glass.json").read_text(encoding="utf-8")) if (run / "glass.json").exists() else []
    screens = [ClosingLine(tuple(x["start"]), tuple(x["end"]), "other", x["id"]) for x in glass if x["what"] == "glass screen"]
    for x in glass:
        if x["what"] == "not sure":
            ask(f"{x['id']}, a line drawn from wall to wall across {x['space']}: is it a glass screen between two rooms?", x["id"])
    return Closing(lines, shut, glass, screens)


def found(b: FloorBuild, w: WallsRead, closed: Closing, said: NamesRead) -> Spaces:
    walls, piers, bent, arcs, ends, settled, as_found, refused = b.model.walls, w.piers, w.bent, w.arcs, w.ends.run, w.settled, w.as_found, b.refused
    k, up, sheet, closing, screens, printed, names = b.k, b.up, b.sheet, closed.lines, closed.screens, said.printed, said.printed.names

    def read_in(r):                                           # the names printed inside a space, and the rooms they name
        mine = [n for n in names if g.point_in(up(n.at), r.points)]
        return mine, rooms_among(mine)

    def says(r):
        who = read_in(r)[1]
        area = area_to_check(who)
        return Printed(len(who), area[0] if area else None, any(g.point_in(p, r.points) for p in other))

    def place(t):
        return up(((t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2))
    other = [place(t) for _, t in (*printed.unsure, *printed.lone_areas)]
    # W1.244, W1.336: a line of ours cuts no room the sheet says is whole, and none where nothing stands there
    # W1.349: but it stays, and is asked about, where a wall was seen that is not held, or a door is drawn
    drawn = sheet.lines(b.found["scale"])
    leaves = swings(drawn)
    as_read = {s.id: (s.face_a, s.face_b) for s in settled} | as_found        # before any end was moved
    nobody_saw = {x.wall.id for x in ends.stretches}           # W1.452: any other wall was read, one that is assumed too
    was_seen = {**{i: as_read.get(i, (w.face_a, w.face_b)) for i, w in refused if i not in nobody_saw}, **{
        t["id"]: tuple(tuple(map(up, f)) for f in rough(t)) for t, _ in bent if not any(t["id"] in c.traces for c in arcs)}}
    unheld = walls_not_held(was_seen, list(walls.values()))
    opened = open_lines(list(walls.values()), closing, piers, says, screens, Seen(unheld, leaves, END_MM * k))
    regions = opened.regions
    outlines = [along_walls(r.loops, list(walls.values())) for r in regions]
    # W1.337: a text the AI cannot tell is the name, with a question, of a space that prints no other
    doubtful = {n.at: n for r in regions if not read_in(r)[0] for n in printed.maybe if g.point_in(up(n.at), r.points)}
    names = [*names, *doubtful.values()]
    # a print that cannot be its space's own, over twice the space or fitting the whole floor instead, is no area of a room
    floor_m2, too_large = sum(r.area for r in regions), {}
    for i, r in enumerate(regions):
        for n in read_in(r)[0]:
            if (own := area_to_check([n])) and fits_no_room(own[0], r.area, floor_m2, len(regions) == 1):
                too_large.setdefault(i, []).append(replace(n, area=own[0]))
    not_own = {(n.name, n.at) for ns in too_large.values() for n in ns}
    names = [replace(n, area=None, size=None, area_from=None) if (n.name, n.at) in not_own else n for n in names]
    return Spaces(opened, outlines, names, doubtful, too_large, floor_m2, drawn, leaves, was_seen, unheld, read_in, says, place)
