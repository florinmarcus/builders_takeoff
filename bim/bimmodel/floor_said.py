"""How much of a space held with no floor, or of a room, is floor, as a person said (W1.470, W1.498;
design: architecture/design/bim-model-inside.md, "Floor that a person gave").
The element, its check, its add and what is read from it. Used through `BimModel` only."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING

from bim.bimmodel import geometry as g
from bim.bimmodel import room_rules, rules
from bim.bimmodel.elements import (
    Accepted,
    Basis,
    Hole,
    Pt,
    Question,
    Refused,
    Result,
    Room,
    Source,
    Value,
)

if TYPE_CHECKING:
    from bim.bimmodel.bimmodel import BimModel

ROUND_M2 = 0.005                          # a person gives the m2 with two decimals
ALL_HOLE_M2 = 0.25                        # a room with less floor than this left beside its holes is all hole


@dataclass(frozen=True)
class FloorSaidIn:
    """`floor`: m2, said by the estimator; 0: none of the space is floor. Where in the space it lies is not known. `has_ceiling` None: nobody said."""
    room: str
    floor: Value
    source: Source
    has_ceiling: bool | None = None


@dataclass(frozen=True)
class FloorSaid(FloorSaidIn):
    id: str = ""


def own_hole(r: Room, holes: Collection[Hole]) -> Hole | None:
    """The hole that the space itself makes in its floor: its own outline. It stands for "no floor here", so it takes nothing off what a person says is floor."""
    return next((h for h in holes if r.loops and h.storey in r.storeys and h.source == r.source and h.outline == tuple(r.points[0])), None)


def most_floor(model: BimModel, rid: str) -> float:
    """The most of the space or the room that can be floor, m2: inside its outline, less what another room or another hole held there covers."""
    return _most(model.rooms[rid], list(model.rooms.values()), list(model.holes.values()))


def _most(r: Room, rooms: Sequence[Room], holes: Sequence[Hole]) -> float:
    return free_area(r, rooms, holes_off(r, rooms, holes))


def holes_off(r: Room, rooms: Sequence[Room], holes: Sequence[Hole]) -> Sequence[Hole]:
    """The holes that come off a floor beside what a person says of it: the one place that decides, for the number and for its basis (W1.498).
    None, where they leave a room no floor: there the answer is about them, and stands for them."""
    return () if has_own_floor(r) and free_area(r, rooms, holes) < ALL_HOLE_M2 else holes


def has_own_floor(r: Room) -> bool:
    """A room, and no space held with no floor."""
    return r.ceiling != "none"


def free_area(r: Room, rooms: Sequence[Room], holes: Sequence[Hole], above: Sequence[Sequence[Pt]] = ()) -> float:
    """`above`: what is open in the floor above, on this storey's plan."""
    if not r.loops:
        return 0.0
    own = own_hole(r, holes)
    over = [x.points for x in rooms if x.id != r.id and x.loops and set(x.storeys) & set(r.storeys)] + [[list(h.outline)] for h in holes if h.storey in r.storeys and h is not own] + [[list(x)] for x in above]
    return g.area_where([r.points, *over], lambda s: s[0] and not any(s[1:]))[0]


def floor_said_fits(x: FloorSaidIn, r: Room, held: Collection[FloorSaid], rooms: Sequence[Room], holes: Sequence[Hole]) -> Refused | None:
    """Once a room or a space, said by the estimator, and no more than is free there.
    Of a room with a floor of its own nothing is said of the ceiling: it has one."""
    def broken(message: str, numbers: dict[str, float], hint: str) -> Refused:
        return Refused("floor-said", message, numbers, (r.id,), hint)
    if has_own_floor(r) and x.has_ceiling is not None:
        return broken("This room has a ceiling of its own.", {}, "Whether there is a ceiling is said only of a space held with no floor.")
    if any(y.room == r.id for y in held):
        return broken("A person's floor is held for this space already.", {}, "One answer a space: another is a new run.")
    if x.floor.basis is not Basis.SAID or x.floor.number is None or not x.floor.number >= 0:
        return broken("The floor must be a number of m2, 0 or more, said by the estimator.", {}, "Give the m2, with the question it answers.")
    if x.floor.number > (most := _most(r, rooms, holes)) + ROUND_M2:
        return broken(f"{x.floor.number:.2f} m2 is more than the {most:.2f} m2 that can be floor there.", {"said": x.floor.number, "most": most}, "The space's own size, less what another room or hole covers, is the most.")
    return None


class FloorSaidAdds:
    _questions: dict[str, Question]
    _rooms: dict[str, Room]
    _holes: dict[str, Hole]
    _closed: set[str]
    _next: dict[str, int]

    def _start_floor_said(self) -> None:
        self._floor_said: dict[str, FloorSaid] = {}
        self._next["F"] = 1

    @property
    def floor_said(self) -> dict[str, FloorSaid]:
        """By the space each is about."""
        return {x.room: x for x in self._floor_said.values()}

    def say_floor(self, x: FloorSaidIn) -> Result:
        """After the storey's rooms and holes, before it closes."""
        refused = rules.source_missing(x.source) or room_rules.room_unknown(x.room, self._rooms)
        if refused:
            return refused
        room = self._rooms[x.room]
        refused = (rules.storey_closed(room.storey, self._closed) or rules.value_shape("floor", x.floor) or rules.basis_unanswered([("floor", x.floor.basis, x.floor.question)], self._questions)
                   or floor_said_fits(x, room, self._floor_said.values(), list(self._rooms.values()), list(self._holes.values())))
        if refused:
            return refused
        fid = f"F{self._next['F']}"
        self._next["F"] += 1
        self._floor_said[fid] = FloorSaid(**{f.name: getattr(x, f.name) for f in fields(FloorSaidIn)}, id=fid)
        return Accepted(fid)


def said_floor_area(said: Mapping[str, FloorSaid], rid: str) -> Value | None:
    """The floor a person gave in this space. None: nobody did, or said that there is none."""
    x = said.get(rid)
    return x.floor if x and x.floor.number else None


__all__ = ["ROUND_M2", "FloorSaid", "FloorSaidAdds", "FloorSaidIn", "free_area", "has_own_floor", "holes_off", "most_floor", "own_hole", "said_floor_area"]
