"""The second stop asks how high the ceiling of a floor is, and takes the height (W1.518; design: architecture/design/run.md, "How high the ceiling is").
What follows from it the list works out (`bim/joblist/height_said.py`)."""
from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace

from bim.bimmodel.room_rules import ROOM_H_M
from bim.joblist.height_said import DoorSaid, HeightSaid, rooms_of, seen
from bim.run import gates
from bim.run.gates import Refused
from bim.run.question import AtFloor, FloorQuestion

ASK = (" How high is the ceiling on this floor, and do the inside walls stop at it? If some rooms are higher or lower, name them. "
       "If you do not know, say so.")
# for the one who writes the answer file, never read out to a person
HOW = ('With "yes" the answer may hold "height": "ceiling_m": metres, of most rooms, or "unknown"; "walls_stop": "yes", "no" or "unknown"; and "rooms": '
       'those that differ, by their names in the question\'s "height", each with metres or "unknown"; '
       'and "doors": "unknown", or {"m": metres, "of": "door", the door itself, or "hole", the hole in the wall}.')
DOORS = " How high are the inside doors, in metres: the door itself, or the hole in the wall? If you do not know, say so."
TAKEN = " The inside doors are taken as {:g} m high here, as you gave it for the {}. If they differ on this floor, give their height."
DOOR_H_M = 1.8, 3.0                                           # an inside door or its hole (a guess: rules-register.md)
UNKNOWN, STOPS = "unknown", {"yes": True, "no": False, "unknown": None}
THERE = {True: "The inside walls stop there.", False: "The inside walls do not stop there.", None: "Whether the inside walls stop there is not known."}
NEEDED_BY = {"Inside walls", "Wall finishes"}                 # the kinds of work whose areas need it


def asked(seen: Mapping, not_yours: Collection[str]) -> dict:
    """What the question file holds for it: the rooms by name. Empty: it is not asked."""
    return {} if set(not_yours) >= NEEDED_BY else {"height": seen.get("height") or {"rooms": {}}}


def words(high: Mapping, house: tuple[str, DoorSaid | None] | None) -> str:
    """What the stop asks of it. The doors once for the house: `house` is the floor they were asked on, and what was said there; None: this is the first."""
    if not high:
        return ""
    return ASK + (DOORS if house is None else TAKEN.format(house[1].hole, house[0]) if house[1] and house[1].number else "")


def with_doors(said: HeightSaid | None, house: tuple[str, DoorSaid | None] | None) -> HeightSaid | None:
    """The answer of a floor with the doors' height given for the house, where it says nothing of its own doors. It keeps the time it was given at."""
    if house is None or not (house[1] and house[1].number) or (said and said.door):
        return said
    return replace(said or HeightSaid(None, None, house[1].when), door=replace(house[1], floor=house[0]))


def taken(got: Mapping, floor: str, question: Mapping) -> HeightSaid | None:
    """The height in an answer of the second stop. None: none was given. One that cannot be is refused, and nothing of the answer is kept."""
    if (x := got.get("height")) is None or not question:
        return None
    at, rooms = f"the second stop, {floor}, height", question["height"]["rooms"]
    if not isinstance(x, Mapping):
        raise Refused(f"{at}: {x!r} is no answer")
    if lost := sorted(set(x) - {"ceiling_m", "walls_stop", "rooms", "doors"}):
        raise Refused(f"{at}: it may not hold {', '.join(map(repr, lost))}")
    stops, own = x.get("walls_stop", UNKNOWN), x.get("rooms") or {}
    if not isinstance(stops, str) or stops not in STOPS:
        raise Refused(f"{at}: walls_stop is 'yes', 'no' or 'unknown'")
    if not isinstance(own, Mapping):
        raise Refused(f"{at}: rooms names each room that differs, with its height")
    if other := [name for name in own if name not in rooms]:
        raise Refused(f"{at}: {other[0]!r} is no room of this floor. They are {', '.join(rooms)}")
    number = _metres(x.get("ceiling_m", UNKNOWN), at)
    each = tuple((tuple(rooms[name]), _metres(n, f"{at}, {name}")) for name, n in own.items())
    door = _doors(x["doors"], f"the second stop, {floor}, doors") if "doors" in x else None
    if not (is_high := number is not None or any(n for _, n in each)) and not door:
        return None
    when = gates.when(got, f"the second stop, {floor}", "with the height")
    return HeightSaid(number, STOPS[stops] if is_high else None, when, each if is_high else (), door and replace(door, when=when))


def _doors(x: object, at: str) -> DoorSaid:
    """The height of the inside doors: of the door itself or of its hole."""
    if x == UNKNOWN:
        return DoorSaid(None)
    if not isinstance(x, Mapping):
        raise Refused(f"{at}: {x!r} is no answer")
    if lost := sorted(set(x) - {"m", "of"}):
        raise Refused(f"{at}: it may not hold {', '.join(map(repr, lost))}")
    if (n := x.get("m", UNKNOWN)) == UNKNOWN:
        return DoorSaid(None)
    if isinstance(n, bool) or not isinstance(n, int | float):
        raise Refused(f"{at}: {n!r} is not a number of metres, or 'unknown'")
    lo, hi = DOOR_H_M
    if not lo <= n <= hi:
        raise Refused(f"{at}: {n:g} m is no door height: an inside door is {lo:g} to {hi:g} m high. Give it in metres, as 2.05")
    if x.get("of") not in ("door", "hole"):
        raise Refused(f"{at}: say of what: 'door', the door itself, or 'hole', the hole in the wall")
    return DoorSaid(float(n), x["of"] == "door")


def typed(got: Mapping, said: HeightSaid | None) -> str:
    """For the draft's first sheet: the heights that a person typed for a floor, in their own words (W1.537), and what its doors are taken as, also where it was
    given for another floor. Of a ceiling only where one was typed. Nothing where none was."""
    if said is None:
        return ""
    def high(n: object) -> str:
        return "not known" if n in (None, UNKNOWN) else f"{n:g} m"
    out = ""
    if said.is_of_a_ceiling:
        own = [f"{name} {high(n)}" for name, n in (got["height"].get("rooms") or {}).items()]
        out = f" You typed its ceiling height: {'; '.join((high(said.number), *own))}. {THERE[said.stops]}"
    return out + (f" Its inside doors with no height read are taken as {said.door.words}." if said.door and said.door.number else "")


def _metres(n: object, at: str) -> float | None:
    """Metres that a room can be high, by the BIM model's own limits."""
    if n == UNKNOWN:
        return None
    lo, hi = ROOM_H_M
    if isinstance(n, bool) or not isinstance(n, int | float):
        raise Refused(f"{at}: {n!r} is not a number of metres, or 'unknown'")
    if not lo <= n <= hi:
        raise Refused(f"{at}: {n:g} m is no ceiling height: from floor to ceiling a room is {lo:g} to {hi:g} m. Give it in metres, as 2.4")
    return float(n)


def _house(at: AtFloor) -> tuple[str, DoorSaid | None] | None:
    """The first floor where the height was asked, and what was said there of the doors. None: this is the first."""
    return next(((floor, said and said.door) for floor, asked_ in at.before if KEY in asked_ for said in (asked_[KEY],)), None)


def _read(x: Mapping) -> HeightSaid:
    """As `house.json` has it."""
    return HeightSaid(**{**x, "rooms": tuple((tuple(at), n) for at, n in x["rooms"]), "door": DoorSaid(**x["door"]) if x.get("door") else None})


KEY = "height"
QUESTION = FloorQuestion(
    KEY, ("height",), how=HOW, seen=lambda h, _: {"height": {"rooms": rooms_of(h)}}, asked=lambda seen_, at: asked(seen_, at.not_yours),
    words=lambda question, at: words(question, _house(at)), taken=lambda got, question, at: with_doors(taken(got, at.floor, question), _house(at)),
    typed=lambda got, said, _: typed(got, said), into_reading=lambda r, said: replace(r, seen=(*r.seen, *seen(said, r.sheet, r.page))), read=_read)

__all__ = ["ASK", "DOOR_H_M", "HOW", "QUESTION", "UNKNOWN", "asked", "taken", "typed", "with_doors", "words"]
