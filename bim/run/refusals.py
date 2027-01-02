"""The floors that we do not support, seen after they are read: one list, a line for each (W1.579; design: architecture/design/run.md, "Not supported").
Such a floor is in no number, unless a person says at the second stop that it is to be counted."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from bim.joblist.held import Held
from bim.joblist.not_counted import about
from bim.run import large_gap
from bim.run.gates import Refused
from bim.run.question import AtFloor, FloorQuestion

KEY = "not_supported"
LEAD = "This floor is not supported, and will be in no number, unless you say one of the two things below. "
OUTSIDE, REST = "outside the house", "count the rest"


@dataclass(frozen=True)
class Refusal:
    """`name`: as `NOT_SUPPORTED` has it. `sees`: of a floor as held, its numbers by name; empty: it is not this. `why`: those in words."""
    name: str
    sees: Callable[[Held, str], dict]
    why: Callable[[Mapping], str]


def _too_much(x: Mapping) -> str:
    rooms = f"the rooms we found have {x['found_m2']:.2f} m2 of floor" if x["found_m2"] else "we found no room with a floor"
    return f"{' and '.join(map(about, x['in_no_room_m2']))} of it is in no room, and {rooms}"


REFUSALS = (
    Refusal("too much in no room", large_gap.sizes, _too_much),
)
# what a person may say to have it counted all the same: what the stop says of it, and what the draft's first sheet does
WAYS = {
    OUTSIDE: (f'Say "{OUTSIDE}" if what is in no room is no part of this house, or not of this job.',
              "You said that what is in no room there is outside the house, or not of this job, so the floor is counted"),
    REST: (f'Say "{REST}" if you will add what is missing yourself.', "You said to count the rest, and to add what is missing yourself"),
}

WAY_BACK = f'To have those of a floor that is not supported, say "{REST}" at the second stop, or "{OUTSIDE}" if that is so.'


def _either() -> str:
    return " or ".join(f'"{x}"' for x in WAYS)


def seen(h: Held, floor: str) -> dict:
    """The first of the list that this floor is: its name, its numbers, and why in words. Empty: it is none."""
    return next(({"name": r.name, **x, "why": r.why(x)} for r in REFUSALS if (x := r.sees(h, floor))), {})


def record(x: Mapping) -> dict:
    """For the status file: which of the list, and its numbers."""
    return {KEY: {k: v for k, v in x.items() if k != "why"}}


def _asked(at_stop: Mapping, _: AtFloor) -> dict:
    return {KEY: {**x, "beside": large_gap.words(at_stop, in_short=True)}} if (x := at_stop.get(KEY)) else {}


def _words(question: dict, _: AtFloor) -> str:
    x = question[KEY]
    return f"{LEAD}{x['why'][0].upper()}{x['why'][1:]}.{x['beside']} {' '.join(ask for ask, _ in WAYS.values())}"


def _taken(got: Mapping, question: dict, at: AtFloor) -> str | None:
    if (x := got.get(KEY)) is None:
        return None
    if not isinstance(x, str) or x not in WAYS:
        raise Refused(f"the second stop, {at.floor}, {KEY}: {x!r} is none of {' and '.join(map(repr, WAYS))}")
    return x if question else None


def _typed(_: Mapping, said: str | None, question: dict) -> str:
    return f" This floor is not supported: {question[KEY]['why']}. {WAYS[said][1]}." if said else ""


QUESTION = FloorQuestion(
    KEY, (KEY,), how=f'With "yes" the answer may hold "{KEY}": {_either()}.', seen=lambda h, st: {KEY: x} if (x := seen(h, st)) else {},
    asked=_asked, words=_words, taken=_taken, typed=_typed, is_first=True)


def why_not(x: Mapping, way_on: str) -> str:
    """For "Not measured": why this floor is in no number, and what may be done."""
    return f"Not supported: {x['why']}. {way_on} Or say at the second stop {_either()}, and it is counted."


__all__ = ["KEY", "OUTSIDE", "QUESTION", "REFUSALS", "REST", "WAYS", "WAY_BACK", "Refusal", "record", "seen", "why_not"]
