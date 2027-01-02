"""What is held so far: the BIM model, the doubts, and whose each thing is
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from bim.bimmodel import BimModel, LoneDoorIn, Room, Source, Value
from bim.joblist import asks as ak
from bim.joblist import floor_said as fs
from bim.joblist import old_walls as ow
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.doubts import Doubt, text
from bim.joblist.held.reading import RoomSaid, Taken

SCRAP_M2 = 0.25
TAG_M, NEAR_M = 1.2, 0.4                  # a door's tag stands this near its wall, as `door_tags.REACH_M`; a room this near a place found is beside it
WHY = {                                   # why a room is not held, in plain words, by the BIM model's rule; the others say it in their own
    "room-edge": "A side of it does not stand on the wall we hold there.", "room-closed": "The line round it is broken, or crosses itself.", "room-hides-wall": "A wall we hold stands inside it.",
    "rooms-overlap": "It lies over another room we hold."}


@dataclass(frozen=True)
class NotFinished:
    """A wall our code could not finish with, left out of its floor (W1.558): its metres and its place as read, and the rooms held beside it."""
    storey: str
    outside: bool
    length: float
    at: tuple[float, float]
    line: tuple[tuple[float, float], tuple[float, float]]
    beside: tuple[str, ...]


@dataclass
class Held:
    model: BimModel = field(default_factory=BimModel)
    asks: tuple[ak.Ask, ...] = ()                             # by number, with their answers
    doubts: list[Doubt] = field(default_factory=list)         # the one table
    refused: list[str] = field(default_factory=list)          # one sentence each
    ids: dict[tuple[str, str], str] = field(default_factory=dict)                    # (storey, the reading's id): the id held
    asked: dict[int, tuple[set[str], set[str]]] = field(default_factory=dict)        # a question's number: its rooms held, and those with units
    screens: set[tuple[str, str]] = field(default_factory=set)                       # (storey, id) of each glass screen read
    screen_at: dict[tuple[str, str], tuple[tuple[float, float], tuple[float, float]]] = field(default_factory=dict)            # from where to where, as read
    high: dict[str, tuple[Source, ...]] = field(default_factory=dict)                # a room or an inside wall held: the sheets its height was read on
    typed: dict[str, tuple[tuple[float, float, str, str], ...]] = field(default_factory=dict)  # a wall that a person parted: from, to, type, make
    spoken_of: dict[str, set[str]] = field(default_factory=dict)                     # a storey whose inside walls a person spoke of: of which of `WORDS` too
    given: set[Source] = field(default_factory=set)           # of those, the ones a person gave
    door_by: dict[str, str] = field(default_factory=dict)     # an inside door held with a height that a person gave: how a line says it
    names: dict[str, str] = field(default_factory=dict)       # a room held: the name an answer gave it
    as_drawn: set[str] = field(default_factory=set)           # the inside doors held in no doubt whose width is the drawing's, as no size is printed (W1.532)
    two: set[str] = field(default_factory=set)                # the openings held that are two doors side by side, by an answer (W1.495)
    bare: set[str] = field(default_factory=set)               # the rooms with no skirting beside the hole in their floor, by an answer
    without: frozenset[tuple[str, str]] = frozenset()         # (storey, the reading's id) of each door and wall an answer took out
    taken: tuple[Taken, ...] = ()                             # the doors that went with them: no step that compares the readings asks about one again
    rooms_said: tuple[RoomSaid, ...] = ()                     # what answers say of rooms
    into: dict[tuple[str, str], tuple[str, ...]] = field(default_factory=dict)       # such a wall, or rooms said to be one ("R1+R2"): the rooms held that stand there now
    less: dict[str, tuple[str, float]] = field(default_factory=dict)                 # a room held: the question answered with m2, and how many
    in_front: dict[tuple[str, str], LoneDoorIn] = field(default_factory=dict)        # a door drawn in front of an opening held, not counted: by that and `Doubt.who`
    windows: dict[str, tuple[float, float]] = field(default_factory=dict)            # each window held: its place, as the one look has it
    printed: dict[str, Value] = field(default_factory=dict)   # a window taller than its wall, held without a height: the height it has
    open_rings: frozenset[str] = frozenset()                  # the places of `ring_bodies` where a person said that the outside walls do not meet
    looked: set[str] = field(default_factory=set)             # the storeys whose windows were looked for
    roof_lights: dict[str, tuple[str, ...]] = field(default_factory=dict)            # by storey, their tags
    other_openings: dict[str, int] = field(default_factory=dict)                     # by storey: the outside doors and open ways that look found
    lost_rooms: dict[tuple[str, str], tuple[str, float | None]] = field(default_factory=dict)             # (storey, the doubt's words) of each room found and not held: what it is called, with its m2, and that m2
    not_finished: list[NotFinished] = field(default_factory=list)
    no_floor: dict[str, str] = field(default_factory=dict)    # a space held with no floor: why we took it for that
    walked: dict[str, set[str]] = field(default_factory=dict)                        # a room held that the AI labelled a stair, a void or a lift: the word kinds its one question stands for (W1.462)
    old: dict[str, ow.OldWalls | None] = field(default_factory=dict)                 # by storey, what its old plan says of its walls
    open_up: list[tuple] = field(default_factory=list)        # where a storey's floor may be open: (storey, room held or None, place or None)
    stair_parts: list[tuple[str, str]] = field(default_factory=list)                 # (storey, room held) a stair ran into when a wall was taken out, not asked about yet
    stair_told: set[str] = field(default_factory=set)         # the rooms held whose stair `hold_stairs` took off or asked about
    stair_not: set[str] = field(default_factory=set)          # those where all it found is, the AI says, no stair: asked about, and no sign of where the storey's stair is (W1.452)

    def note(self, st: str, kind: str, *words: object, about: Iterable[str] = (), said: str | None = None, waits: int | None = None, at: tuple[float, float] | None = None, who: str = "", m2: float | None = None) -> str:
        """A doubt into the table and the BIM model: its question's id. `said`: its words, when they are not the table's. `m2`: how much may be missing.
        Over several things that an answer to it may take off or change, it is one doubt a thing: such an answer is for one (W1.388)."""
        about = tuple(dict.fromkeys(about))
        held = getattr(self.model, t) if (t := qs.touches(kind)) and waits is None else {}
        if len(things := [i for i in about if i in held]) > 1:
            others = [i for i in about if i not in held]
            return [self.note(st, kind, about=(i, *(x for x in others if t != "openings" or x in pl.doorway(self.model, held[i]))), said=said or text(kind, *words), at=at, who=who) for i in things][0]
        lost = kind == "open_end" and not set(about) & set(self.model.walls)          # its wall was not found again: any may be the one (W1.540)
        d = Doubt("end_lost" if lost else kind, st, said or text(kind, *words), about, waits, of=kind if lost else "", at=at, who=who, m2=m2)
        self.doubts.append(d)
        return self.question(d.text, st, *d.about)

    def note_below(self, low: str, kind: str, below: Sequence[str], known: bool) -> None:
        """What a floor above may take off the ceilings of these rooms and spaces: of a room of the list, or of a space whose ceiling a person gave.
        The one place that chooses. Not `known` where it lies, as where the two floors do not line up: off any ceiling there."""
        have = [i for i in below if self.is_listed(i) or fs.has_ceiling(self, i)]
        if have or not known:
            self.note(low, kind, about=have)

    def lost(self, st: str, kind: str, *words: object, about: Iterable[str] = (), at: tuple[float, float] | None = None, who: str = "",
             m2: float | None = None) -> str:
        """Something found and not held: the doubt's words. Two lost in the same words, but for a room's size, are two."""
        first = said = text(kind, *words)
        n = 1
        while any((d.storey, re.sub(qs.SIZE, "", d.text)) == (st, re.sub(qs.SIZE, "", said)) for d in self.doubts):
            n += 1
            said = f"{first} (Number {n} like this.)"
        self.note(st, kind, about=about, said=said, at=at, who=who, m2=m2)
        return said

    def lost_room(self, st: str, names: Sequence[str], m2: float | None, rule: str | None, why: str, at: tuple[float, float] | None = None) -> None:
        """A room found and not held, whoever refused it: asked about by its name, its size as read and why (W1.417)."""
        called = f"{' + '.join(names) or 'a space with no name read'}{f', {m2:.2f} m2 as read' if m2 else ''}"
        self.lost_rooms[st, self.lost(st, "room_lost", f"{called}. {WHY.get(rule or '', why)}", at=at, m2=m2)] = called, m2

    def question(self, words: str, st: str, *on: str) -> str:
        return self.model.ask(words, st, on or (st,)).id

    def answer(self, result, st: str, i: str) -> str | None:
        if result.accepted:
            self.ids[st, i] = result.id
            return result.id
        self.refused.append(f"{st} {i}: {result.rule}: {result.message}")
        return None

    def is_listed(self, i: str) -> bool:
        return is_listed(self.model.rooms[i])


def is_listed(r: Room) -> bool:
    """A stair or void has no floor; a scrap under 0.25 m2 is no room. Both are questions."""
    return r.ceiling != "none" and (r.outline_area or 0.0) >= SCRAP_M2
