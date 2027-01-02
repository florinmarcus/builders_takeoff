"""Where a room of the draft is: the number it has on the picture of the second stop, and that picture beside the workbook (W1.587; design:
architecture/design/draft.md, "Where a room is"). The numbers are given in one place, `part.numbered`; here they are looked up, never counted again."""
from __future__ import annotations

import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from bim.bimmodel import Room
from bim.bimmodel import geometry as g
from bim.joblist.answers import Work
from bim.joblist.floor_said import place_of
from bim.run.gates import PICTURE, slug

FOLDER = "pictures"


class Floor(Protocol):
    """A floor of the job, as `listing.Storey`."""
    name: str
    marked: Mapping[str, Sequence[Mapping]]


def marked(asked: Mapping[str, Mapping], seen: Mapping) -> dict[str, Sequence[Mapping]]:
    """What has a number or a letter on a floor's picture: its rooms and its spaces, as the question had them."""
    return {"rooms": next((its["rooms"] for its in asked.values() if its.get("rooms")), ()), "spaces": seen.get("spaces", ())}


def rooms(storeys: Sequence[Floor], done: Sequence[Work]) -> dict[tuple[str, str], str]:
    """By storey and room: its number on the picture, by the place where that stands. One that stands in none has no entry."""
    of = {s.name: s.marked for s in storeys if s.marked}
    return {(r.storey, r.id): said for w in done for r in w.both[0].model.rooms.values() if r.storey in of and (said := _said(r, of[r.storey]))}


def _said(r: Room, of: Mapping[str, Sequence[Mapping]]) -> str:
    numbers = sorted(x["room"] for x in of.get("rooms", ()) if g.point_in(tuple(x["at"]), r.points))
    if not numbers:
        return next((f"space {x['letter']}" for x in of.get("spaces", ()) if x["space"] == place_of(r)), "")
    *more, last = map(str, numbers)
    return f"rooms {', '.join(more)} and {last}" if more else f"room {last}"


def copied(seen: Mapping[str, Path], to: Path) -> dict[str, str]:
    """The pictures of the second stop, copied beside the workbook as a person saw them: of each floor the name of its first one, from the workbook's folder.
    `seen`: by floor, the folder of its question."""
    out = {}
    for floor, folder in seen.items():
        for p in sorted(folder.glob("*.png")):
            (to / FOLDER).mkdir(exist_ok=True)
            name = f"{slug(floor)}{'' if p.name == PICTURE else f' {p.stem}'}.png"
            shutil.copyfile(p, to / FOLDER / name)
            if p.name == PICTURE:
                out[floor] = f"{FOLDER}/{name}"
    return out


__all__ = ["FOLDER", "copied", "marked", "rooms"]
