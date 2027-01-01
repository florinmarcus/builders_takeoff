"""The ceiling height of a floor as a person gave it at the second stop, into the list as `by_eye.Height` (W1.518; design:
architecture/design/run.md, "How high the ceiling is"). Nothing about who answered is kept."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, Source, Value, Wall
from bim.bimmodel import geometry as g
from bim.bimmodel.leaf import FRAME_M
from bim.bimmodel.rules import EPS
from bim.joblist import by_eye as eye
from bim.joblist.doubts import Doubt, text, told

if TYPE_CHECKING:
    from bim.joblist.held import Held

ASKED, DOORS = "How high is the ceiling on this floor?", "How high are the inside doors of this floor whose height was not read?"
NO, NO_AREA = "No, they go on above it, or stop below it", "The inside walls have no area, as nobody has read how high they go."


@dataclass(frozen=True)
class DoorSaid:
    """`number`: of the inside doors whose height was not read, metres; None: not known. `is_leaf`: of the door itself, not the hole. `floor`: the one it
    was given for, where that is another. `when`: date and time, with a number."""
    number: float | None
    is_leaf: bool = False
    floor: str = ""
    when: str = ""

    @property
    def hole(self) -> float:
        return self.number + FRAME_M * self.is_leaf

    @property
    def words(self) -> str:
        at = f" for the {self.floor}" if self.floor else ""
        if not self.is_leaf:
            return f"{self.hole:.3f} m, as you gave it{at}"
        return f"{self.hole:.3f} m, the door of {self.number:.3f} m you gave{at} and {FRAME_M * 1000:.0f} mm for its frame"


@dataclass(frozen=True)
class HeightSaid:
    """`number`: of most rooms, metres; None: not known. `stops`: whether the inside walls stop at the ceiling; None: not known. `rooms`: those that
    differ, each by a place in it, with its own height, or None. `when`: date and time. `door`: of the inside doors; None: nothing was said."""
    number: float | None
    stops: bool | None
    when: str
    rooms: tuple[tuple[tuple[float, float], float | None], ...] = ()
    door: DoorSaid | None = None

    @property
    def is_of_a_ceiling(self) -> bool:
        """Whether a ceiling's height was given, and not the doors' alone: that says nothing of where the inside walls stop."""
        return self.number is not None or any(n is not None for _, n in self.rooms)


def rooms_of(h: Held) -> dict[str, list[float]]:
    """The rooms on the list by what a person calls them, each with a place in it. Two that are called the same, or have no name, by their place too."""
    rooms = [(" + ".join(r.names) or "a space with no name read", g.area_where([r.points], all)[1]) for r in h.model.rooms.values() if h.is_listed(r.id)]
    times = Counter(name for name, _ in rooms)
    return {name if times[name] == 1 else f"{name} at {x:.2f};{y:.2f}": [x, y] for name, (x, y) in rooms}


def seen(said: HeightSaid | None, sheet: str, page: int) -> tuple[eye.Height | eye.DoorHeight, ...]:
    """What the list takes: the floor's height, each named room's own, and the doors'. One with none has none: the floor's does not stand in for it."""
    if said is None:
        return ()
    def typed(when: str) -> Source:
        return Source(sheet, page, f"typed by you at the second stop, {when}")
    source, on = typed(said.when), said.stops is False
    whole = [] if said.number is None else [eye.Height(said.number, source, basis=Basis.SAID, goes_on=on)]
    doors = [eye.DoorHeight(said.door.hole, typed(said.door.when or said.when), said.door.words)] if said.door and said.door.number else []
    return *whole, *(eye.Height(n, source, (tuple(at),), basis=Basis.SAID, goes_on=on) for at, n in said.rooms), *doors


def value(h: Held, st: str, high: eye.Height) -> Value:
    """A room's height for the BIM model. One that a person gave stands on its question, with the answer."""
    if high.basis is not Basis.SAID:
        return Value(high.number, high.basis)
    q = h.question(ASKED, st)
    if h.model.questions[q].answer is None:
        h.model.answer(q, high.source.how)
    return Value(high.number, Basis.SAID, q)


def door_value(h: Held, st: str, seen_: Sequence, d: dict, wall: Wall) -> tuple[Value, str] | None:
    """The height of an inside door's hole by what a person gave, for one with none read, and how its line says it. Never above its wall.
    None: nothing was given, or the sheet prints one: a printed height that cannot be is a question
    about that door, and a given one must not hide it (W1.534)."""
    given = next((x for x in seen_ if isinstance(x, eye.DoorHeight)), None)
    if given is None or wall.external or d["kind"] != "door" or any((d.get(k) or [None])[0] is not None for k in ("hole_h", "leaf_h")):
        return None
    q = h.question(DOORS, st)
    if h.model.questions[q].answer is None:
        h.model.answer(q, f"{given.words}; {given.source.how}")
    top = wall.height.number
    if top is not None and given.number > top + EPS:
        return Value(top, Basis.SAID, q), f"to the top of its wall, as {given.words}, is higher"
    return Value(given.number, Basis.SAID, q), f"at {given.words}"


def for_walls(h: Held, st: str, highs: Mapping[str, eye.Height]) -> Mapping[str, eye.Height]:
    """The heights the inside walls of a storey go by: none where a person said that they do not stop at the ceiling. That is said once."""
    h.given |= {x.source for x in highs.values() if x.basis is Basis.SAID}
    if not any(x.goes_on for x in highs.values()):
        return highs
    h.doubts.append(told(Doubt("walls_go_on", st, text("walls_go_on"), of="wall_head", place=f"walls_go_on|{st}"), NO, True, NO_AREA))
    return {}


def known(h: Held, ids: Sequence[str]) -> tuple[Basis, str]:
    """How the heights of these rooms or walls are known, and that in words: by a person only where all of them are."""
    sources = [s for i in ids for s in h.high[i]]
    return (Basis.SAID, sources[0].how) if sources and h.given.issuperset(sources) else (Basis.BY_EYE, "read by eye")


__all__ = ["DoorSaid", "HeightSaid", "door_value", "for_walls", "known", "rooms_of", "seen", "value"]
