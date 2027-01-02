"""What a person said their work is on the floors and ceilings of an altered house (W1.569; design: architecture/design/old-work.md). The cut that goes by it is
`scope.parted`."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from bim.bimmodel import Room
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt

NEW, FINISH, STAYS = KINDS = "new", "finish", "stays"
NOT_APART = "if a part of this room is new, it was not told apart"
OF_ALL = " of the whole floor, a new room too if it has one"
WHAT = {NEW: "new work", FINISH: "a new finish on what is there", STAYS: "it stays as it is"}


@dataclass(frozen=True)
class WorkSaid:
    """`by`: of each item that was spoken of, one of `KINDS` for the whole floor; or a place in each room that the person was shown, with what was said of it
    ("": nothing). `when`: date, time and offset, nothing about who."""
    when: str
    by: Mapping[str, str | tuple[tuple[Pt, str], ...]]

    def of(self, item: str, r: Room) -> str:
        """What the work is on this item of a room; "": nobody said, as of a room that nobody was shown, or one that holds two with two answers."""
        said = self.by.get(item, ())
        if isinstance(said, str):
            return said
        here = {kind for p, kind in said if g.point_in(p, r.points)}
        return here.pop() if len(here) == 1 else ""

    def words(self, item: str, kind: str) -> str:
        """On the line. One answer for the whole floor may have been meant of the old house alone, and takes new rooms with it: so the line says so."""
        if kind == NEW:
            return f"{WHAT[kind]}, as you said"
        return f"{WHAT[kind]}, as you said{OF_ALL * isinstance(self.by.get(item), str)}: {NOT_APART}"


__all__ = ["FINISH", "KINDS", "NEW", "STAYS", "WHAT", "WorkSaid"]
