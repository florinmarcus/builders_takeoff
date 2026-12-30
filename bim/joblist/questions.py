"""The questions a person is asked, in plain words, and what each can be answered with (design: architecture/design/questions.md).

One kind of doubt is one question, however many places it is in. Every choice says what the code does with it, and no more than that.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel.room_rules import ROOM_H_M
from bim.bimmodel.rules import STOREY_H_M
from bim.joblist.doubts import KINDS, NONE_OVER, US, Doubt

UNKNOWN = "unknown"
SETTLES, KEPT, DROPS, NAMES, SHORTER, OTHER, LESS, NO_WALL, HEIGHT = "settles", "kept", "drops", "names", "shorter", "other", "less", "no wall", "height"
THEN = {                                  # what the code does with an answer, as the person reads it
    SETTLES: "The number stands, on your word.",
    KEPT: "We write it down. We cannot work it into the numbers yet, so what was open stays open.",
    DROPS: "The door comes off the count, and the skirting beside it is worked out again.",
    NAMES: "The room gets that name in the list. No number changes.",
    SHORTER: "That length comes off the skirting.",
    OTHER: "The list takes the second number.",
    LESS: "The other one comes off the length.",
    HEIGHT: "Type the height in metres, and every wall that goes by it is worked out again. With no number we only write your answer down.",
    NO_WALL: "The wall comes out of every number, and the rooms beside it are found again without it.",
}


TOUCHES = {DROPS: "openings", NO_WALL: "walls", SHORTER: "rooms", NAMES: "rooms"}         # what an answer takes off or changes: given for one thing (W1.388)


@dataclass(frozen=True)
class Takes:
    """A choice that can carry a height, metres: "key=2.550"."""
    low: float
    high: float
    of: str                               # what is so high
    way: str                              # from where to where


ROOM, STOREY = Takes(*ROOM_H_M, "a room", "from floor to ceiling"), Takes(*STOREY_H_M, "a storey", "from floor to floor")


@dataclass(frozen=True)
class Choice:
    key: str
    words: str
    does: str = KEPT
    name: str = ""                        # NAMES: what the room is called
    less: tuple[str, ...] = ()            # LESS: the walls that come off
    takes: Takes | None = None            # the height it can carry
    metres: float | None = None           # HEIGHT: the one it carries
    settles: tuple[str, ...] = ()         # other kinds of question that this answers too, for the same rooms


C = Choice
DONT_KNOW = Choice(UNKNOWN, "I don't know")
DOOR = (C("yes", "Yes, that door", SETTLES), C("size", "A door, but of another size"), C("no", "No door there", DROPS))
LOST_DOOR = (C("no", "No, there is no door", SETTLES), C("yes", "Yes, there is one"))
LOST = (C("nothing", "Nothing is there", SETTLES), C("there", "Yes, it is there"))
ASKED: dict[str, tuple[str, tuple[Choice, ...]]] = {
    "status": ("Is all of this new work?", (C("new", "Yes, all new"), C("mixed", "No, some of it is there already"))),
    "finish": ("Which finishes go in the rooms: floor, walls, ceiling?", (C("one", "The same in every room"), C("rooms", "It changes from room to room"), C("out", "Finishes are not in our price"))),
    "type": ("Is each thickness of inside wall one type of wall?", (C("one", "Yes, one type for each thickness"), C("more", "No, it is more mixed than that"))),
    "open_plan": ("This open space has more than one name. Is it one floor finish throughout?", (C("one", "Yes, one finish"), C("more", "No, it changes"))),
    "no_name": ("What is this room?", (C("cupboard", "A cupboard", NAMES, "Cupboard"), C("hall", "A hall or landing", NAMES, "Hall"), C("part", "Part of the space beside it"), C("other", "Something else"))),
    "words": ("We did not use these words on the plan. Is one of them a room's name?", (C("no", "No, none of them", SETTLES), C("yes", "Yes, one is"))),
    "screen": ("What is this glass screen made of?", (C("frame", "Glass in a frame"), C("plain", "Glass with no frame"), C("out", "It is not in our price"))),
    "height_lost": ("The sheets print a height for a room or a storey we could not find by its name. Is it one of those we list?", (C("no", "No, none of them", SETTLES), C("yes", "Yes, it is one of them"))),
    "height_parts": ("The sheets give the parts of this open space different heights, or a height for one part only. Is it one height all over?", (C("one", "Yes, one height", takes=ROOM), C("more", "No, it changes"))),
    "height_unsure": ("We could not tell which printed number is the ceiling height of these rooms. Is it one of those we name?", (C("one", "Yes, one of them", takes=ROOM), C("other", "No, another height", takes=ROOM))),
    "height_two": ("The sheets print two ceiling heights for these rooms. Which is right?", (C("first", "The first we name", takes=ROOM), C("second", "The second", takes=ROOM), C("other", "Another height", takes=ROOM))),
    "height_none": ("No ceiling height is printed for these rooms. How high are they?", (C("rest", "As high as the rest of the storey", takes=ROOM), C("other", "Another height", takes=ROOM))),
    "level": ("We read no ceiling height here, so the walls have no area yet. Is it one height for all we mark?", (C("one", "Yes, one height", takes=ROOM), C("more", "No, they differ"))),
    "level_unsure": ("We could not tell which printed levels are this storey's. Does a sheet print its floor level, or its height from floor to floor?", (C("yes", "Yes, a sheet does", takes=STOREY), C("no", "No, none does"))),
    "scrap": ("What is this small space?", (C("boxing", "A boxing, or nothing: leave it out", SETTLES), C("room", "A cupboard, or part of a room"))),
    "side": ("Our code drew this side of the room. Does the room end there?", (C("yes", "Yes, about there", SETTLES), C("no", "No, it ends somewhere else"))),
    "joined": ("No wall is drawn between these spaces. Did we part them in the right place?", (
        C("yes", "Yes, about there", SETTLES), C("one", "They are one space: add them together", SETTLES, settles=("no_name",)), C("no", "No, the line is somewhere else"))),
    "stair_beside": ("Does the stair take up some of the marked floor?", (C("none", "No, the stair is outside it", SETTLES), C("some", "Yes, some of it is stair"))),
    "stair_in": ("Is there a stair in this space?", (C("none", "No stair here", SETTLES), C("some", "Yes, the stair is in here"))),
    "no_stair": ("We found no stair on this storey. Is it in one of the rooms?", (C("none", "No, no stair is in them", SETTLES), C("some", "Yes, one of them holds it"))),
    "lift_in": ("A lift is printed here. Is there a hole in the floor for it?", (C("on", "No, the floor runs on here", SETTLES), C("stops", "Yes, there is a hole for the lift"))),
    "void_in": ("A void is printed here. Is some of this floor open?", (C("nothing", "No, the floor runs on here", SETTLES), C("some", "Yes, some of it is open"))),
    "hole_lost": ("A stair, lift or void is printed where we hold no room. Does floor or ceiling come off for it?", (C("nothing", "No, nothing", SETTLES), C("some", "Yes, some of it"))),
    "floor_hole": ("There is a hole in the floor here that we could not place. Is it real?", (C("no", "No, there is no hole", SETTLES), C("yes", "Yes, take it off"))),
    "ceiling_hole": ("There is a hole above this ceiling that we could not place. Is it real?", (C("no", "No, there is no hole", SETTLES), C("yes", "Yes, take it off"))),
    "open_above": ("Is the ceiling here open to the floor above?", (C("no", "No, all of it is ceiling", SETTLES), C("yes", "Yes, some of it is open"))),
    "all_hole": ("Is the floor of this space all open, with nothing to walk on?", (C("yes", "Yes, no floor here", SETTLES), C("no", "No, there is some floor"))),
    "all_open": ("Is there any ceiling to do here, such as under a stair?", (C("no", "No ceiling here", SETTLES), C("yes", "Yes, there is some"))),
    "ceiling": ("Is the ceiling flat here?", (C("flat", "Yes, flat", SETTLES), C("slopes", "No, it slopes or steps"))),
    "drop": ("A ceiling height is printed for this room, and a drop or a slope is seen in its ceiling. Is it only a bulkhead or a pocket?", (C("yes", "Yes, the rest is flat", SETTLES), C("no", "No, the ceiling slopes or steps"))),
    "two_parts": ("The printed area and our two parts do not agree. Which is right?", (C("ours", "Our two parts", SETTLES), C("printed", "The printed area"))),
    "at_hole": ("Is there skirting beside the hole in the floor?", (C("yes", "Yes, all along it", SETTLES), C("no", "No: a stair string, or nothing", SHORTER))),
    "at_screen": ("Does skirting run along this glass screen?", (C("no", "No", SETTLES), C("yes", "Yes, along it"))),
    "room_lost": ("We found something here that may be a room, and could not use it. Is there a room we do not list?", (C("nothing", "No, none", SETTLES), C("there", "Yes, there is one"))),
    "no_rooms": ("We hold no room on this storey. Does it have any?", (C("nothing", "No, none", SETTLES), C("there", "Yes"))),
    "space": ("This space is in no room. What is it?", (C("out", "Outside the house", SETTLES), C("shaft", "A shaft or boxing: leave it out", SETTLES), C("room", "A room, or part of one"))),
    "no_ring": ("The outside walls, as we read them, do not all meet. Do they on the plan?", (C("gap", "No, there is a real gap", SETTLES), C("meet", "Yes, they meet all round"))),
    "open_end": ("This wall just stops. What is at its end?", (C("nothing", "Nothing: the wall ends there", SETTLES), C("wall", "The wall goes on further"))),
    "not_new": ("This wall is thicker than a new wall can be. Is it a wall?", (C("yes", "Yes, an old or special wall", SETTLES), C("no", "No, that is no wall", NO_WALL))),
    "wall_head": ("Do the inside walls stop at the ceiling?", (C("yes", "Yes, at the ceiling", SETTLES), C("no", "No, they go on above it, or stop below it"))),
    "wall_wait": ("Some inside walls wait for a height, and have no area yet. Do the inside walls stop at the ceiling?", (C("yes", "Yes, each at its ceiling"), C("no", "No, they go on above it, or stop below it"))),
    "wall_side": ("We read a ceiling height on one side of these inside walls only. Do they stop at that ceiling?", (C("yes", "Yes, at that ceiling", SETTLES), C("no", "No, they go on above it, or stop below it"))),
    "wall_two": ("These inside walls stand beside ceilings of two heights, or beside a slope. Where do they stop?", (C("highest", "At the highest flat ceiling beside them", SETTLES), C("above", "Above it, at the floor or the roof"), C("lower", "At the lower ceiling"))),
    "wall_door": ("A door in these inside walls is taller than the ceiling we read beside it. Which is right?", (C("wall", "The wall goes on above that ceiling"), C("ceiling", "The ceiling is higher than we read"), C("door", "The door is lower than we read"))),
    "outside_top": ("Where do the outside walls stop at the top?", (C("so", "As high as we took them", SETTLES), C("plate", "At the wall plate or the soffit, and that is another height"), C("parapet", "At a parapet"))),
    "inside_wall_lost": ("We found something here that may be an inside wall, and could not use it. Is there a wall we do not list?", LOST),
    "outside_wall_lost": ("We found something that may be an outside wall, and could not use it. Is there a wall we do not list?", LOST),
    "reader": ("Our reading was not sure of this place. Does what we marked look right?", (C("yes", "Yes, it looks right", SETTLES), C("no", "No, something is wrong"))),
    "door": ("Is this door right?", DOOR),
    "schedule": ("The door schedule leaves these sizes in doubt. Are they right as printed?", (C("yes", "Yes, as printed", SETTLES), C("no", "No, they will change"))),
    "way": ("Is this an open way with no door in it?", (C("yes", "Yes, an open way", SETTLES), C("size", "Yes, but of another width"), C("no", "No, there is nothing there", DROPS))),
    "no_width": ("We could not read how wide this door is. Is there a door here?", (C("yes", "Yes, a door"), C("no", "No door there", DROPS))),
    "inside_door_lost": ("Is there an inside door here that we do not list?", LOST_DOOR),
    "outside_door_lost": ("Is there an outside door here that we do not list?", LOST_DOOR),
    "door_lost": ("Is there a door that we do not list?", LOST_DOOR),
    "lift_door": ("Is the lift, with its doors, in your price?", (C("no", "No", SETTLES), C("yes", "Yes, it is"))),
    "differ": ("Our two readings are a little apart here. Which one follows the plan?", (C("first", "The first, in blue", SETTLES), C("second", "The second, in red", OTHER), C("neither", "Neither"))),
    "second": ("Only our second reading doubts this. Does what we marked look right?", (C("yes", "Yes, it looks right", SETTLES), C("no", "No, something is wrong"))),
    "only_second": ("Only our second reading found this. Is it there?", (C("no", "No", SETTLES), C("yes", "Yes, it is there"))),
    "looked": ("Does what we marked look right?", (C("yes", "Yes, it looks right", SETTLES), C("no", "No, something is wrong"))),
}
TAKEN = (C("so", "As high as we took them", SETTLES), C("other", "Another height", takes=ROOM))
ASSUMED = re.compile(r": [\d.]+ m is assumed, ")            # the heights step's own words
PRINTED = re.compile(r'The sheet prints "(.*)" there\.$')


def touches(kind: str) -> str | None:
    """What an answer to this kind may take off or change: "openings", "walls" or "rooms"; none where every answer only settles or is written down."""
    return next((TOUCHES[c.does] for c in ASKED.get(kind, ("", ()))[1] if c.does in TOUCHES), None)


def choices(d: Doubt) -> tuple[Choice, ...]:
    """What this one place can be answered with. A room with no name may be called what is printed in it."""
    out = ASKED[d.asks][1]
    if d.asks == "no_name" and (m := PRINTED.search(d.text)):
        return (C("printed", f'"{m[1]}", as printed there', NAMES, m[1]), *out[2:])
    if (d.asks == "level_unsure" and NONE_OVER in d.text) or (d.asks == "level" and not any(i.startswith("R") for i in d.about)):      # no room to give it to
        return tuple(replace(c, takes=None) for c in out)
    return TAKEN if d.asks == "height_none" and ASSUMED.search(d.text) else out


def reached(kind: str) -> bool:
    """Whether the table lets this kind touch any line at all."""
    k = KINDS[kind]
    return bool(k.changes or k.adds or k.named_on)


def is_asked(d: Doubt) -> bool:
    return KINDS[d.asks].who != US


def place(d: Doubt, name) -> str:
    """The place a doubt is about, as every run and both readings call it. `name`: an element held to its lasting name."""
    ways = [i for i in d.about if i.startswith("O")]
    on = [] if d.asks in (*WHOLE, "schedule") else sorted({name(i) for i in ways or d.about})
    said = [re.sub(r"\b[WROH]\d+\b", "", d.text)] if d.asks.endswith("_lost") or d.asks in ("reader", "looked", "only_second", "second") or not on and d.asks not in WHOLE else []
    return "|".join((d.asks, "" if d.asks in ONCE else d.storey, ",".join(on), *said))


def bare(words: str) -> str:
    """The words of a doubt without its sizes, the ids held and its count among its like: read a little otherwise, or counted anew after an answer, it is no other doubt."""
    return re.sub(r"\d+\.\d+|\b[WROH]\d+\b| \(Number \d+ like this\.\)", "", words)


ONCE = ("status", "finish", "type")                  # asked of the whole house
WHOLE = (*ONCE, "no_ring", "no_rooms", "wall_head", "wall_wait", "outside_top", "level", "level_unsure")                        # or of a storey


AT = re.compile(r"(?<=\S) at -?\d+\.\d\d;-?\d+\.\d\d$")                               # the end of `held.tag_id`, where a tag stands twice


def fits_two(old: str, offered: Sequence[str]) -> bool:
    """Whether a place saved before is of a tag that stands at more than one door now: `tag D9`, where `tag D9 at 2.00;-0.15` is asked about; or the id held that one of
    the two had for a name, as its own was the other's (before W1.388)."""
    def was(p: str) -> str:
        return "".join(f"(?:{re.escape(x[:AT.search(x).start()])}|O\\d+)" if AT.search(x) else re.escape(x) for x in re.split(r"([|,])", p))
    return any(re.fullmatch(was(p), old) for p in offered if any(AT.search(x) for x in re.split(r"[|,]", p)))


def pick(options: Sequence[Choice], key: str) -> Choice:
    """The choice an answer names, with the height it carries. An answer that is no choice, or whose number can be no height, is an error."""
    key, carries, number = key.partition("=")
    if carries:
        return _high(next((c for c in options if c.key == key and c.takes), None), key, number)
    for c in (*options, DONT_KNOW):
        if c.key == key:
            return c
    raise ValueError(f"{key!r} is no answer: one of {[c.key for c in options]} or {UNKNOWN!r}")


def _high(c: Choice | None, key: str, number: str) -> Choice:
    if c is None:
        raise ValueError(f"{key + '=' + number!r} is no answer: {key!r} takes no height here")
    if not re.fullmatch(r"\d+(\.\d+)?", number):
        raise ValueError(f"{number!r} is no height: give it in metres, such as 2.4")
    if not c.takes.low <= (metres := float(number)) <= c.takes.high:
        raise ValueError(f"{metres:.3f} m can be no height {c.takes.way}: {c.takes.of} is {c.takes.low} to {c.takes.high} m high. Give it in metres, such as 2.4")
    return replace(c, key=f"{key}={number}", words=f"{c.words}: {metres:.3f} m {c.takes.way}", does=HEIGHT, metres=metres)


__all__ = ["ASKED", "DROPS", "HEIGHT", "KEPT", "LESS", "NAMES", "NO_WALL", "OTHER", "SETTLES", "SHORTER", "THEN", "TOUCHES", "UNKNOWN", "Choice", "bare", "choices", "fits_two", "is_asked", "pick", "place", "reached", "touches"]
