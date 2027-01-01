"""The type of an inside wall as a person names it, and what they say it is made of (W1.546, ticket 399; design: architecture/design/bim-model-inside.md,
"The type a person gave"). The element, its check and its add. A record beside the wall: `Wall.type` stays what a drawing says.
A name belongs to its floor: on another floor it may mean another wall."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from bim.bimmodel import rules
from bim.bimmodel.elements import Accepted, Refused, Result, Source, Wall

FRAMED, MASONRY = MADE = ("framed", "brick or block")
NOT_GIVEN = "not given"                   # the walls of a floor that nobody gave a type


@dataclass(frozen=True)
class TypeSaidIn:
    """`name`: the person's own words. `made`: one of MADE; "": not said. `source`: the sheet the wall was read on, and that a person said it."""
    wall: str
    name: str
    made: str
    source: Source


def type_said_fits(x: TypeSaidIn, w: Wall, held: Mapping[str, TypeSaidIn], walls: Mapping[str, Wall]) -> Refused | None:
    """Once a wall, of an inside wall, and one name on a floor is one kind of wall, written one way."""
    def broken(message: str, hint: str) -> Refused:
        return Refused("type-said", message, {}, (w.id,), hint)
    if w.external:
        return broken("This is an outside wall.", "Only an inside wall has a type here.")
    if x.wall in held:
        return broken(f"This wall is {held[x.wall].name!r} already.", "A wall has one type.")
    if not x.name:
        return broken("The type has no name.", "Give a letter or a word.")
    if plain(x.name) == plain(NOT_GIVEN):
        return broken(f"{x.name!r} stands for the walls with no type.", "Give the type another name, or leave its walls out.")
    if x.made and x.made not in MADE:
        return broken(f"It is made of {x.made!r}; it is {' or '.join(MADE)}.", "Leave it out where it is not known.")
    for y in (y for i, y in held.items() if walls[i].storey == w.storey and plain(y.name) == plain(x.name)):
        if y.name != x.name:
            return broken(f"{y.name!r} and {x.name!r} differ in capitals or spaces alone.", "Write one type in one way, or give one of them another name.")
        if y.made != x.made:
            return broken(f"{x.name!r} is said to be made of two things on one floor.", "Say one of them for all its walls, or give one of them another name.")
    return None


def plain(name: str) -> str:
    """A name without what sets two ways of writing it apart."""
    return "".join(name.split()).casefold()


class TypeSaidAdds:
    _walls: dict[str, Wall]

    def _start_types_said(self) -> None:
        self._types_said: dict[str, TypeSaidIn] = {}

    @property
    def types_said(self) -> dict[str, TypeSaidIn]:
        """By wall. One that is not in it has no type given."""
        return dict(self._types_said)

    def say_type(self, x: TypeSaidIn) -> Result:
        """After the storey's walls, closed or not: no wall, no length and no room changes by it."""
        if refused := rules.source_missing(x.source):
            return refused
        if x.wall not in self._walls:
            return Refused("wall-unknown", f"No wall {x.wall} is held.", {}, (), "Add the wall first.")
        x = replace(x, name=" ".join(x.name.split()))
        if refused := type_said_fits(x, self._walls[x.wall], self._types_said, self._walls):
            return refused
        self._types_said[x.wall] = x
        return Accepted(x.wall)


__all__ = ["FRAMED", "MADE", "MASONRY", "NOT_GIVEN", "TypeSaidAdds", "TypeSaidIn", "plain"]
