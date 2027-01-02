"""What the sheet prints on and beside the plan: the rooms' names, their areas and the room list (design: architecture/design/reader-rooms.md)."""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from bim.bimmodel import geometry as g
from bim.faults import Refused
from bim.reader.floor.texts import page_texts
from bim.reader.floor.walls import FloorBuild
from bim.reader.job import open_lines, room_names
from bim.reader.job.room_names import RoomName, Text


@dataclass(frozen=True)
class Names:
    """The names of a floor as they are known at one moment, and what they say of a space. A step that learns more of them hands on new ones (`but`)."""
    all: tuple[RoomName, ...]
    up: Callable                                              # paper to metres
    unnamed: tuple                                            # where a text or an area stands that code could not give to a name

    def but(self, names: Iterable[RoomName]) -> Names:
        return replace(self, all=tuple(names))

    def inside(self, space) -> list[RoomName]:
        """The names printed inside a space."""
        return [n for n in self.all if g.point_in(self.up(n.at), space.points)]

    def rooms(self, space) -> list[RoomName]:
        """The rooms they name."""
        return room_names.rooms_among(self.inside(space))

    def printed(self, space) -> open_lines.Printed:
        who = self.rooms(space)
        area = room_names.area_to_check(who)
        return open_lines.Printed(len(who), area[0] if area else None, any(g.point_in(p, space.points) for p in self.unnamed))


@dataclass(frozen=True)
class NamesRead:
    texts: list                                               # every line of the sheet
    sheet: room_names.Printed
    as_printed: Names


def read(b: FloorBuild, run: Path) -> NamesRead:
    """What is printed, and the questions it raises before any space is known."""
    texts, box = page_texts(b.cfg["plan"]), tuple(b.cfg["plan_box_mm"])
    # W1.337: the AI says which text names a room; no answer there: code alone
    sheet = room_names.room_names(texts, box, ai_said(run, room_names.asked(texts, box)))
    for n in sheet.names:
        if n.listed is not None:
            b.ask(f"{n.number or n.name}: the name prints {n.area} m2 and the room list {n.listed} m2: which is right?", n.name)
    if sheet.denied:
        b.ask("code reads these as rooms' names and the AI says they are none; no room is named by them: " + "; ".join(n.name for n in sheet.denied), b.st)
    on_plan = [(i, t) for i, t in sheet.lone_areas if inside(t.box, box)]
    if on_plan:
        b.ask("area read, no name: which room is each? " + "; ".join(f"{i} {t.text}" for i, t in on_plan), b.st)
    return NamesRead(texts, sheet, Names(sheet.names, b.up, tuple(place(b, t) for _, t in (*sheet.unsure, *sheet.lone_areas))))


def place(b: FloorBuild, t: Text) -> tuple[float, float]:
    """The middle of a printed line, in metres."""
    return b.up(((t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2))


def inside(box, plan) -> bool:
    return plan[0] <= (box[0] + box[2]) / 2 <= plan[2] and plan[1] <= (box[1] + box[3]) / 2 <= plan[3]


def ai_said(run: Path, now) -> dict[Text, str] | None:
    """What the AI calls each text (`look_names.py`), by its id and place; None where it was not asked."""
    if not (run / "names.json").exists():
        return None
    had = {x["id"]: x for x in json.loads((run / "names.json").read_text(encoding="utf-8"))}
    if [(i, t.text, list(t.box)) for i, t in now] != [(i, x["text"], x["box"]) for i, x in had.items()]:
        raise Refused("names.json is of other texts than the plan's: run look_names again")
    return {t: had[i]["said"] for i, t in now}


__all__ = ["Names", "NamesRead", "inside", "place", "read"]
