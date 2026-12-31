"""A door drawn in front of an opening we hold, that a person says is a door of its own (W1.507; design: architecture/design/questions.md, "A door is there").
The reading that saw it gives its place and width; both readings are offered it, through the validator. No door is put on a line by hand."""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

from bim.bimmodel import LoneDoorIn
from bim.joblist import questions as qs
from bim.joblist.doubts import Doubt, text, told

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading, RoomSaid

SAME_M = 0.3                              # as the BIM model: two doors whose middles are this near are one
WHY = {"lone-door-has-wall": "A wall we hold runs along it, so it is no door that stands by itself.",
       "openings-overlap": "It stands within 0.3 m of a door or an opening that we hold, so the two may be one."}
ELSE = "It does not fit the building as we hold it."
THERE = "That door is on the list already, so it is not counted again."


def names(r: Reading) -> dict[str, str]:
    """By its id, who each door in front of an opening is: where two stand before one opening they are two questions, told apart by their places."""
    front = [d for d in r.doors.get("alone", ()) if d.get("faces")]
    many = Counter(d["faces"]["id"] for d in front)
    return {d["id"]: f"at {d['at'][0]:.1f};{d['at'][1]:.1f}" if many[d["faces"]["id"]] > 1 else "" for d in front}


def asked(h: Held, d: Doubt) -> LoneDoorIn | None:
    """The door that this question on an opening is about."""
    return next((x for i in d.about if (x := h.in_front.get((i, d.who)))), None)


def hold(h: Held, st: str) -> None:
    """Each door of this storey that a person said is there, into the BIM model, once the drawn ones are held.
    One it refuses is not counted: the question keeps its doubt, with the reason."""
    for x in (x for x in h.rooms_said if (x.storey, x.does) == (st, qs.ADDS)):
        mine = [d for d in h.doubts if d.storey == st and d.asks == x.asks and (y := asked(h, d)) and math.dist(y.middle, x.door.middle) <= SAME_M]
        h.doubts = [d for d in h.doubts if d not in mine]
        q = h.question(text("lone_wide"), st)
        got = h.model.add_lone_door(replace(x.door, width=replace(x.door.width, question=q)))
        name = f"said {x.door.middle[0]:.2f};{x.door.middle[1]:.2f}"
        if i := h.answer(got, st, name):
            h.doubts.append(told(Doubt("door_said", st, x.text, (i,), of=x.asks, place=x.place), x.words, True, qs.THEN[qs.ADDS]))
            h.doubts.append(Doubt("lone_wide", st, text("lone_wide"), (i,), place=f"lone_wide|{st}|{name}"))
        elif set(got.nearby) & set(h.model.lone_doors):
            h.doubts.append(told(Doubt("no_effect", st, x.text, of=x.asks, place=x.place), x.words, True, THERE))
        else:
            why = f"We write it down. {WHY.get(got.rule, ELSE)} It is not counted, and it stays in doubt."
            h.doubts += [told(replace(d, place=x.place), x.words, False, why) for d in mine or [Doubt(x.asks, st, x.text)]]


def said(h: Held, d: Doubt, c: qs.Choice, maker: type[RoomSaid]) -> list[RoomSaid]:
    """The answer to both readings, with the door as the one that asks has it. None: the question has no door of its own."""
    door = asked(h, d)
    return [maker(d.storey, c.does, (), asks=d.asks, text=d.text, words=c.words, place=d.place, door=door)] * 2 if door else []


__all__ = ["asked", "hold", "names", "said"]
