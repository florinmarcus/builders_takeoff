"""The ceiling height of a floor as a person gave it at the second stop, into the list as `by_eye.Height` (W1.518; design:
architecture/design/run.md, "How high the ceiling is"). Nothing about who answered is kept."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, Source, Value
from bim.bimmodel import geometry as g
from bim.joblist import by_eye as eye
from bim.joblist.doubts import Doubt, text, told

if TYPE_CHECKING:
    from bim.joblist.held import Held

ASKED = "How high is the ceiling on this floor?"
NO, NO_AREA = "No, they go on above it, or stop below it", "The inside walls have no area, as nobody has read how high they go."


@dataclass(frozen=True)
class HeightSaid:
    """`number`: of most rooms, metres; None: not known. `stops`: whether the inside walls stop at the ceiling; None: not known. `rooms`: those that
    differ, each by a place in it, with its own height, or None. `when`: date and time."""
    number: float | None
    stops: bool | None
    when: str
    rooms: tuple[tuple[tuple[float, float], float | None], ...] = ()


def rooms_of(h: Held) -> dict[str, list[float]]:
    """The rooms on the list by what a person calls them, each with a place in it. Two that are called the same, or have no name, by their place too."""
    rooms = [(" + ".join(r.names) or "a space with no name read", g.area_where([r.points], all)[1]) for r in h.model.rooms.values() if h.is_listed(r.id)]
    times = Counter(name for name, _ in rooms)
    return {name if times[name] == 1 else f"{name} at {x:.2f};{y:.2f}": [x, y] for name, (x, y) in rooms}


def seen(said: HeightSaid | None, sheet: str, page: int) -> tuple[eye.Height, ...]:
    """What the list takes: the floor's height, and each named room's own. One with none has none: the floor's does not stand in for it."""
    if said is None:
        return ()
    source, on = Source(sheet, page, f"typed by you at the second stop, {said.when}"), said.stops is False
    whole = [] if said.number is None else [eye.Height(said.number, source, basis=Basis.SAID, goes_on=on)]
    return *whole, *(eye.Height(n, source, (tuple(at),), basis=Basis.SAID, goes_on=on) for at, n in said.rooms)


def value(h: Held, st: str, high: eye.Height) -> Value:
    """A room's height for the BIM model. One that a person gave stands on its question, with the answer."""
    if high.basis is not Basis.SAID:
        return Value(high.number, high.basis)
    q = h.question(ASKED, st)
    if h.model.questions[q].answer is None:
        h.model.answer(q, high.source.how)
    return Value(high.number, Basis.SAID, q)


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


__all__ = ["HeightSaid", "for_walls", "known", "rooms_of", "seen", "value"]
