"""How many m2 of a room have no floor, as a person said to "some of it is stair", or open, or a hole (W1.498; design: architecture/design/questions.md,
"No floor there"). The number goes into the BIM model as what is floor, through the validator. Where in the room it lies nobody said, so nothing else moves."""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TYPE_CHECKING

from bim.faults import BadAnswer
from bim.bimmodel import Basis, FloorSaidIn, Room, Value
from bim.bimmodel import quantities as qty
from bim.bimmodel.floor_said import ROUND_M2, has_own_floor, holes_off, most_floor
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.doubts import FLOOR, Doubt, told

if TYPE_CHECKING:
    from bim.joblist.answers import Spot
    from bim.joblist.held import Held, Reading, RoomSaid

LEAST_SAID_M2 = 0.005                      # less than this would read as 0.00
LEAST = {True: ROUND_M2}                   # a floor that a person said is no scrap, however small
SEVERAL = "You said {:.2f} m2 for these rooms together; we did not take it off, as we do not know which room it is in."
TWICE = "A number was given for this room already, in answer to another question, and we do not add the two up: they may be the same m2."
NO_NUMBER = "The m2 must be a number, 0 or more."
LEFT_OUT = "You gave no m2 for this room."
MORE_OFF = "Another answer of yours changed what we take off this floor ourselves, and some of these m2 may be in it."
NOT_THERE = "We write it down. The reading this list goes by holds no such room, so nothing comes off."
Name = tuple[str, str]                     # as `answers.Name`
M2 = float | Mapping[str, float]           # of the one room of a place; or by room, each by its lasting name
# a room by the reading's own ids, its m2 (None: left out), and what was off already when it was asked
Part = tuple[tuple[str, ...], float | None, float]


@dataclass(frozen=True)
class RoomAsk:
    """One of several rooms at a place: the name an answer gives its m2 by, what a person calls it, the most m2 there and the words that ask for them."""
    room: str
    called: str
    most_m2: float
    ask_m2: str


def with_m2(c: qs.Choice, m2: M2 | None) -> qs.Choice:
    """The choice with the m2 a person added to it."""
    return c if m2 is None or m2 == {} or not c.takes_m2 else replace(c, does=qs.NO_FLOOR, takes_m2=False)


def refused(at: Spot, key: str, m2: M2) -> str:
    """Why these m2 cannot be taken at this place, in a plain sentence for the person who gives them; empty: they can.
    Whoever takes an answer asks this first, and keeps nothing of one refused."""
    c = qs.pick(at.choices, key)
    if not c.takes_m2 or at.most_m2 is None and not at.rooms_m2:
        return f'"{c.words}" takes no m2 here.'
    if not at.rooms_m2 and isinstance(m2, Mapping):
        return "This question is about one room: give one number."
    names, by = " and ".join(x.called for x in at.rooms_m2), m2 if isinstance(m2, Mapping) else {"": m2}
    if at.rooms_m2 and not isinstance(m2, Mapping):
        return f"This question is about {names}. Give the m2 of each room: we do not know in which of them one number lies."
    if at.rooms_m2 and (other := sorted(set(by) - {x.room for x in at.rooms_m2})):
        return f"{', '.join(other)} is no room of this question, which is about {names}."
    most = {x.room: (x.most_m2, f" in {x.called}") for x in at.rooms_m2}
    for k, x in by.items():
        free, where = most.get(k, (at.most_m2, ""))
        if not isinstance(x, int | float) or not 0 <= x <= free + ROUND_M2:
            return f"{x:.2f} m2 is more than the {free:.2f} m2 of floor that is there{where}." if isinstance(x, int | float) and x > free else NO_NUMBER
    return ""


def asked_at(both: Sequence[Held], names: Sequence[Mapping[str, Name]], about: Sequence[Collection[str]], options: Sequence[qs.Choice],
             called: Callable[[Held, Room], str]) -> tuple[float | None, str, tuple[RoomAsk, ...]]:
    """By the first reading that asks there: the most m2 a person can say have no floor, and how they are asked for them.
    Of several rooms of the list: that by room.
    None and no room: it takes no number."""
    h, n, on = next((x for x in zip(both, names, about, strict=True) if x[2]), (both[0], names[0], ()))
    here = [h.model.rooms[i] for i in on if i in h.model.rooms and h.is_listed(i)] if any(c.takes_m2 for c in options) else []
    same = [n[i] for i in h.model.rooms if i in n]
    parted = any(same.count(n[r.id]) > 1 for r in here)                  # by an answer: its parts have the one name of the space as read (P1289)
    if not here or parted or not all(r.loops for r in here):
        return None, "", ()
    asks = tuple(RoomAsk(n[r.id][1], called(h, r), round(most_floor(h.model, r.id), 2), _how_much(h, r)) for r in here)
    return (None, "", asks) if len(asks) > 1 else (asks[0].most_m2, asks[0].ask_m2, ())


def _how_much(h: Held, r: Room) -> str:
    cut = qty.holes_in_floor(h.model, r.id)
    off = sum(cut.values())
    return (qs.HOW_MUCH_IN_ALL if _is_all_hole(h, r, cut) else qs.HOW_MUCH_MORE if off else qs.HOW_MUCH).format(off)


def read_as(h: Held, names: Mapping[str, Name], about: Collection[Name]) -> tuple[str, ...]:
    """Rooms by their lasting names to the reading's own ids: of a space that is one now, or parted by another answer, what was read."""
    own = (k[1].split("/")[0] for k, i in h.ids.items() if i in h.model.rooms and names.get(i) in about)
    return tuple(dict.fromkeys(p for i in own for p in i.split("+")))


def by_room(h: Held, names: Mapping[str, Name], about: Collection[Name], m2: M2) -> tuple[Part, ...]:
    """The rooms an answer is about, as this reading has them, each with its m2; None: the person left it out."""
    def part(of: Collection[Name], x: float | None) -> Part:
        return read_as(h, names, of), x, sum(sum(qty.holes_in_floor(h.model, i).values()) for i in h.model.rooms if names.get(i) in of)
    if not isinstance(m2, Mapping):
        return (part(about, m2),)
    if other := set(m2) - {k for _, k in about}:
        raise BadAnswer(f"m2 for {sorted(other)}: no room of that question")
    return tuple(part((k,), m2.get(k[1])) for k in sorted(about))


def hold(h: Held, st: str) -> None:
    """Each answer with m2 on this storey into the BIM model, once its holes are held.
    A room whose m2 do not fit, or were left out, keeps its doubt, with the reason."""
    for x in (x for x in h.rooms_said if (x.storey, x.does) == (st, qs.NO_FLOOR)):
        by: dict[tuple[str, ...], list[Part]] = {}
        for own, m2, off in x.m2:              # what stands there now, one with the next or not: two rooms of one answer that are one now have both
            now = (i for (s, k), i in h.ids.items() if s == st and set(k.split("/")[0].split("+")) & set(own) and i in h.model.rooms)
            by.setdefault(tuple(i for i in now if h.is_listed(i)), []).append((own, m2, off))
        on = {i for here in by for i in here}
        same = [d for d in h.doubts if d.storey == st and d.asks == x.asks and {i for i in d.about if i in h.model.rooms and h.is_listed(i)} == on]
        mine = [d for d in same if qs.bare(d) == qs.bare(replace(d, text=x.text))] or same
        h.doubts = [d for d in h.doubts if d not in mine]
        asked = replace(mine[0] if mine else Doubt(x.asks, st, x.text), place=x.place)
        new = [d for here, parts in by.items() for d in _hold_one(h, x, asked, here, parts)]
        h.doubts += sorted(new, key=lambda d: d.settled)                 # a place with a room still in doubt is not settled


def _hold_one(h: Held, x: RoomSaid, asked: Doubt, here: tuple[str, ...], parts: Sequence[Part]) -> list[Doubt]:
    """The m2 of one room held now, and what the question says of it from here on."""
    given = [m2 for _, m2, _ in parts if m2 is not None]
    if not here:
        return [told(replace(asked, kind="no_effect", of=x.asks, about=()), x.words, True, NOT_THERE)] if given else []
    why = LEFT_OUT if not given else SEVERAL.format(sum(given)) if len(here) > 1 else TWICE if here[0] in h.model.floor_said else ""
    if not why and sum(qty.holes_in_floor(h.model, here[0]).values()) > sum(off for *_, off in parts) + ROUND_M2:
        why = MORE_OFF                         # as a stair over two rooms, that stands in one now: the same m2 would come off twice
    why = why or _say(h, x, here[0], sum(given))
    left = []
    if why or len(given) < len(parts):
        left.append(told(replace(asked, about=here), x.words, False, f"We write it down. {why or LEFT_OUT} The floor stays in doubt."))
    if why:
        return left
    h.less[here[0]] = x.asks, sum(given)
    if sum(given):
        h.note(x.storey, "round_it", about=here)
    did = qs.THEN[qs.NO_FLOOR if sum(given) >= LEAST_SAID_M2 else qs.SETTLES]
    return [*left, told(replace(asked, kind="no_floor", of=x.asks, about=here), f"{x.words}: {_much(h, here[0], sum(given))}", True, did)]


def _much(h: Held, i: str, m2: float) -> str:
    """What a person said has no floor, in words. 0 is no number to read out."""
    r = h.model.rooms[i]
    cut = qty.holes_in_floor(h.model, i)
    more = "more " if cut and not _is_all_hole(h, r, cut) else ""
    return f"{m2:.2f} m2 have no floor" if m2 >= LEAST_SAID_M2 else f"nothing {more}comes off this room"


def is_told(h: Held, i: str) -> bool:
    """Whether a person's m2 for this room are held, or were refused with the reason: then nothing asks again whether it is all hole."""
    return i in h.model.floor_said or any(d.asks == "all_hole" and d.answer and i in d.about for d in h.doubts)


def _say(h: Held, x: RoomSaid, i: str, m2: float) -> str:
    """Offers it to the validator. Empty: held; else why not, in a plain sentence."""
    m, free = h.model, most_floor(h.model, i)
    asks = qs.ASKED[x.asks][0]
    q = h.question(f"{asks} How many m2 have no floor?", x.storey, i)
    m.answer(q, f"{m2:.2f} m2")
    left = 0.0 if abs(m2 - free) <= ROUND_M2 else free - m2
    source = replace(m.rooms[i].source, how=f'said in answer to "{asks}"')
    got = m.say_floor(FloorSaidIn(i, Value(left, Basis.SAID, q), source))
    if got.accepted:
        return ""
    return f"{m2:.2f} m2 is more than the {free:.2f} m2 of floor that is there." if m2 > free else NO_NUMBER


def under(h: Held, done: Sequence[Reading]) -> None:
    """The ceilings below such a room: open somewhere, and nobody said where. Not one that is asked already whether it is open to the floor above."""
    for low, r in pairwise(done):
        asked = [d for d in h.doubts if (d.kind, d.storey) == ("open_above", low.storey)]
        if any(not d.about for d in asked):
            continue
        shift = pl.shift_down(h.model, r.storey, low.storey)
        for i in (i for i, (asks, m2) in h.less.items() if h.model.rooms[i].storey == r.storey and (m2 or asks == "all_hole")):
            below = pl.under(h.model, shift, low.storey, h.model.rooms[i])
            h.note_below(low.storey, "under_it", [k for k in below if not any(k in d.about for d in asked)], shift is not None)


def in_words(h: Held, r: Room, cut: Mapping[str, float]) -> tuple[Mapping[str, float], dict[str, str]]:
    """Of a room's floor line: the holes that come off beside what a person said, and that in words, by item; none where no floor is left, so no line.
    Where the holes held are the whole floor, the answer stands for them."""
    if r.id not in h.model.floor_said or not has_own_floor(r):
        return cut, {}
    if not h.model.floor_said[r.id].floor.number:
        return {}, {}
    off = most_floor(h.model, r.id) - h.model.floor_said[r.id].floor.number
    return ({} if _is_all_hole(h, r, cut) else cut), {
        FLOOR: f", less {off:.2f} m2 with no floor, as you said" if off >= LEAST_SAID_M2 else f", and {_much(h, r.id, 0.0)}, as you said"}


def _is_all_hole(h: Held, r: Room, cut: Collection[str]) -> bool:
    return bool(cut) and not holes_off(r, list(h.model.rooms.values()), [h.model.holes[i] for i in cut])


__all__ = ["M2", "RoomAsk", "asked_at", "by_room", "hold", "in_words", "is_told", "read_as", "refused", "under", "with_m2"]
