"""The questions a person is asked, in plain words, and what each can be answered with (design: architecture/design/questions.md).

One kind of doubt is one question, however many places it is in. Every choice says what the code does with it, and no more than that.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from bim.joblist.doubts import KINDS, US, Doubt

UNKNOWN = "unknown"
SETTLES, KEPT, DROPS, NAMES, SHORTER, OTHER, LESS, NO_WALL, ONE_SPACE, SLOPES = "settles", "kept", "drops", "names", "shorter", "other", "less", "no wall", "one space", "slopes"
SLOPES_IN_PART = "slopes in part"
SLOPING = (SLOPES, SLOPES_IN_PART)        # the ceiling is not flat: at least the plan under it (W1.522)
NO_FLOOR = "no floor"                     # "some of it", with how many m2 (W1.498): no choice has it by itself
# how a person is asked for them, by what we took off that floor already: nothing, some, or all of it as one hole
HOW_MUCH = "How many m2 of this room have no floor? Leave it out if you do not know."
HOW_MUCH_MORE = "How many m2 have no floor beside the {:.2f} m2 already taken off? Do not count those again. Leave it out if you do not know."
HOW_MUCH_IN_ALL = "We took all {:.2f} m2 of this floor off. How many m2 have no floor in truth? Leave it out if you do not know."
TWO = "two"
ADDS = "adds"                             # a door drawn in front of an opening is a door of its own (W1.507)
# of outside walls that do not meet, or only touch, and a space beside them (W1.505)
STILL_COUNTED = "We write it down. We still count it as a room, so the floor, the ceiling and the skirting stay in doubt: take it off by hand."
ONLY_ADDED_UP = "We write it down. The length stays in doubt, as it is only the walls that we read, added up: measure it on the plan. You are not asked again."
NOT_CLOSED = "We leave the outside walls of this floor open: their length is only added up, and it stays in doubt. You are not asked again."
THEN = {                                  # what the code does with an answer, as the person reads it
    SETTLES: "The number stands, on your word.",
    KEPT: "We write it down. We cannot work it into the numbers yet, so a number it is about stays in doubt. You are not asked again.",
    DROPS: "The door comes off the count, and the skirting beside it is worked out again.",
    NAMES: "The room gets that name in the list. No number changes.",
    SHORTER: "That length comes off the skirting.",
    OTHER: "The list takes the second number.",
    LESS: "The other one comes off the length.",
    NO_WALL: "The wall comes out of every number, and the rooms beside it are found again without it.",
    ONE_SPACE: "They become one line, with the m2 of both once.",
    TWO: "Two doors are counted there. How wide each is nobody has read, so what they take off the skirting and the walls stays in doubt.",
    ADDS: "The door is counted, once. How wide it is was read off the drawing alone, and it comes off no wall and no skirting.",
    **dict.fromkeys(SLOPING, "The ceiling keeps the area of the plan under it, in doubt: the slope adds to it, and nobody has read how steep it is."),
    NO_FLOOR: "It comes off the floor. Where it lies nobody said, so the skirting, the walls and the ceilings there stay in doubt.",
}


# what an answer takes off or changes: given for one thing (W1.388)
TOUCHES = {DROPS: "openings", TWO: "openings", ADDS: "openings", NO_WALL: "walls", SHORTER: "rooms", NAMES: "rooms"}


@dataclass(frozen=True)
class Choice:
    key: str
    words: str
    does: str = KEPT
    name: str = ""                        # NAMES: what the room is called
    less: tuple[str, ...] = ()            # LESS: the walls that come off
    settles: tuple[str, ...] = ()         # other kinds of question that this answers too, for the same rooms
    did: str = ""                         # what the draft says we did with it, where that is not `THEN`'s words
    takes_m2: bool = False                # a person may add how many m2 have no floor (`HOW_MUCH`)

    @property
    def then(self) -> str:
        """What the draft says we did with the answer. Of "I don't know": nothing."""
        return "" if self.key == UNKNOWN else self.did or THEN[self.does]


C = Choice
DONT_KNOW = Choice(UNKNOWN, "I don't know")
DOOR = (C("yes", "Yes, that door", SETTLES), C("size", "A door, but of another size"), C("no", "No door there", DROPS))
LOST_DOOR = (C("no", "No, there is no door", SETTLES), C("yes", "Yes, there is one"))
LOST = (C("nothing", "Nothing is there", SETTLES), C("there", "Yes, it is there"))
ASKED: dict[str, tuple[str, tuple[Choice, ...]]] = {
    "status": ("Is all of this new work?", (C("new", "Yes, all new", SETTLES, did="Closed. All that is measured here is taken as new work."), C("mixed", "No, some of it is there already", did="We write it down. Which part is there already we do not know, so no number has changed for it, and no line is marked. You are not asked again."))),
    "finish": ("Which finishes go in the rooms: floor, walls, ceiling?", (C("one", "The same in every room"), C("rooms", "It changes from room to room"), C("out", "Finishes are not in our price"))),
    "type": ("Is each thickness of inside wall one type of wall?", (C("one", "Yes, one type for each thickness"), C("more", "No, it is more mixed than that"))),
    "open_plan": ("This open space has more than one name. Is it one floor finish throughout?", (C("one", "Yes, one finish"), C("more", "No, it changes"))),
    "no_name": ("What is this room?", (C("cupboard", "A cupboard", NAMES, "Cupboard"), C("hall", "A hall or landing", NAMES, "Hall"), C("part", "Part of the space beside it"), C("other", "Something else"))),
    "words": ("We did not use these words on the plan. Is one of them a room's name?", (C("no", "No, none of them", SETTLES), C("yes", "Yes, one is"))),
    "screen": ("What is this glass screen made of?", (C("frame", "Glass in a frame"), C("plain", "Glass with no frame"), C("out", "It is not in our price"))),
    "scrap": ("What is this small space?", (C("boxing", "A boxing, or nothing: leave it out", SETTLES), C("room", "A cupboard, or part of a room"))),
    "side": ("Our code drew this side of the room. Does the room end there?", (C("yes", "Yes, about there", SETTLES), C("no", "No, it ends somewhere else"))),
    "joined": ("No wall is drawn between these spaces. Did we part them in the right place?", (
        C("yes", "Yes, about there", SETTLES), C("one", "They are one space: add them together", ONE_SPACE, settles=("no_name",)), C("no", "No, the line is somewhere else"))),
    "stair_beside": ("Does the stair take up some of the marked floor?", (
        C("none", "No, the stair is outside it", SETTLES), C("some", "Yes, some of it is stair", takes_m2=True))),
    "stair_in": ("Is there a stair in this space?", (C("none", "No stair here", SETTLES), C("some", "Yes, the stair is in here", takes_m2=True))),
    "stair_off": ("We took what is stair off this floor. Is that every stair here, all of it and no more?", (C("yes", "Yes, about as marked", SETTLES), C("no", "No, or not all of it"))),
    "stair_more": ("We took some stair off this floor, and found what may be more. Is there more than we took off?", (
        C("none", "No, what is off is right, and all", SETTLES), C("some", "Yes, there is more", takes_m2=True))),
    "no_stair": ("We found no stair on this storey. Is it in one of the rooms?", (C("none", "No, no stair is in them", SETTLES), C("some", "Yes, one of them holds it"))),
    "lift_in": ("A lift is printed here. Is there a hole in the floor for it?", (
        C("on", "No, the floor runs on here", SETTLES), C("stops", "Yes, there is a hole for the lift", takes_m2=True))),
    "void_in": ("A void is printed here. Is some of this floor open?", (
        C("nothing", "No, the floor runs on here", SETTLES), C("some", "Yes, some of it is open", takes_m2=True))),
    "walked": ("Our reading took this space for a stair, a void or a lift, and we count it as a room. Is there floor all over it?", (
        C("yes", "Yes, but for the stair you took off, if any", SETTLES), C("some", "No, some or all of it has no floor", takes_m2=True))),
    "hole_lost": ("A stair, lift or void is printed where we hold no room. Does floor or ceiling come off for it?", (C("nothing", "No, nothing", SETTLES), C("some", "Yes, some of it"))),
    "floor_hole": ("There is a hole in the floor here that we could not place. Is it real?", (C("no", "No, there is no hole", SETTLES), C("yes", "Yes, take it off"))),
    "ceiling_hole": ("There is a hole above this ceiling that we could not place. Is it real?", (C("no", "No, there is no hole", SETTLES), C("yes", "Yes, take it off"))),
    "open_above": ("Is the ceiling here open to the floor above?", (C("no", "No, all of it is ceiling", SETTLES), C("yes", "Yes, some of it is open"))),
    "all_hole": ("Is the floor of this space all open, with nothing to walk on?", (
        C("yes", "Yes, no floor here", SETTLES), C("no", "No, there is some floor", takes_m2=True))),
    "all_open": ("Is there any ceiling to do here, such as under a stair?", (C("no", "No ceiling here", SETTLES), C("yes", "Yes, there is some"))),
    "ceiling": ("Is the ceiling flat here?", (C("flat", "Yes, flat", SETTLES), C("part", "Only a part of it slopes or steps", SLOPES_IN_PART),
                C("slopes", "No, it slopes or steps all over", SLOPES))),
    "drop": ("A ceiling height is printed for this room, and a drop or a slope is seen in its ceiling. Is it only a bulkhead or a pocket?", (C("yes", "Yes, the rest is flat", SETTLES), C("no", "No, the ceiling slopes or steps", SLOPES))),
    "two_parts": ("The printed area and our two parts do not agree. Which is right?", (C("ours", "Our two parts", SETTLES), C("printed", "The printed area"))),
    "at_hole": ("Is there skirting beside the hole in the floor?", (C("yes", "Yes, all along it", SETTLES), C("no", "No: a stair string, or nothing", SHORTER))),
    "at_screen": ("Does skirting run along this glass screen?", (C("no", "No", SETTLES), C("yes", "Yes, along it"))),
    "room_lost": ("We read a room here and could not hold it, so it is in no total. Is it a room?", (C("nothing", "No, it is none", SETTLES), C("there", "Yes, it is a room"))),
    "no_rooms": ("We hold no room on this storey. Does it have any?", (C("nothing", "No, none", SETTLES), C("there", "Yes"))),
    "space": ("This space is in no room. What is it?", (C("out", "Outside the house", SETTLES), C("shaft", "A shaft or boxing: leave it out", SETTLES), C("room", "A room, or part of one"))),
    "no_ring": ("The outside walls, as we read them, do not all meet. Do the walls meet where the rings are?",
                (C("gap", "No, there is a real gap", did=ONLY_ADDED_UP), C("meet", "Yes, they meet all round", did=ONLY_ADDED_UP),
                C("inside", "Yes, but you hold some of them as inside walls", did=ONLY_ADDED_UP))),
    "ring_bodies": ("The outside walls touch all the way round the house, but not end to end. Do the walls meet where the rings are?",
                    (C("yes", "Yes, they meet there", SETTLES), C("no", "No, they do not", did=NOT_CLOSED))),
    "beside": ("Is this shut space beside the house outside, such as an open porch, and not a space under the roof that is part of the house?",
               (C("out", "Yes, it is outside", SETTLES), C("in", "No, it is part of the house"))),
    "roof_behind": ("Do some of the side walls of this storey have the roof space behind them, not open air?", (C("no", "No, all of them are outside walls", SETTLES), C("yes", "Yes, some of them do"))),
    "open_end": ("This wall just stops. What is at its end?", (C("nothing", "Nothing: the wall ends there", SETTLES), C("wall", "The wall goes on further"))),
    "not_new": ("This wall is thicker or thinner than a new wall can be. A lining on a thicker wall is a wall too, but its thickness here is not to be trusted. Is it a wall?", (C("yes", "Yes, it is a wall", SETTLES), C("no", "No, that is no wall", NO_WALL))),
    "wall_head": ("Do the inside walls stop at the ceiling?", (C("yes", "Yes, at the ceiling", SETTLES), C("no", "No, they go on above it, or stop below it"))),
    "wall_wait": ("Some inside walls wait for a height, and have no area yet. Do the inside walls stop at the ceiling?", (C("yes", "Yes, each at its ceiling"), C("no", "No, they go on above it, or stop below it"))),
    "wall_side": ("We read a ceiling height on one side of these inside walls only. Do they stop at that ceiling?", (C("yes", "Yes, at that ceiling", SETTLES), C("no", "No, they go on above it, or stop below it"))),
    "wall_two": ("These inside walls stand beside ceilings of two heights, or beside a slope. Where do they stop?", (C("highest", "At the highest flat ceiling beside them", SETTLES), C("above", "Above it, at the floor or the roof"), C("lower", "At the lower ceiling"))),
    "wall_door": ("A door in these inside walls is taller than the ceiling we read beside it. Which is right?", (C("wall", "The wall goes on above that ceiling"), C("ceiling", "The ceiling is higher than we read"), C("door", "The door is lower than we read"))),
    "inside_wall_lost": ("We found something here that may be an inside wall, and could not use it. Is there a wall we do not list?", LOST),
    "outside_wall_lost": ("We found something that may be an outside wall, and could not use it. Is there a wall we do not list?", LOST),
    "reader": ("Our reading was not sure of this place. Does what we marked look right?", (C("yes", "Yes, it looks right", SETTLES), C("no", "No, something is wrong"))),
    "size_walls": ("Are the walls beside this room each in their place, and none missing?", (C("yes", "Yes, they look right", SETTLES), C("no", "No, something is wrong"))),
    "door": ("Is this door right?", DOOR),
    "two_doors": ("Is this one door, or two doors side by side?", (
        C("one", "One door, as marked", SETTLES), C("two", "Two doors side by side", TWO),
        C("size", "One door, but of another size"), C("no", "No door there", DROPS))),
    "schedule": ("The door schedule leaves these sizes in doubt. Are they right as printed?", (C("yes", "Yes, as printed", SETTLES), C("no", "No, they will change"))),
    "way": ("Is this an open way with no door in it?", (C("yes", "Yes, an open way", SETTLES), C("size", "Yes, but of another width"), C("no", "No, there is nothing there", DROPS))),
    "window": ("Is this window right?", (C("yes", "Yes, that window", SETTLES), C("size", "A window, but of another size"), C("no", "No window there"))),
    "no_height": ("We read no height for these windows. Can you tell us their sizes?", (C("have", "Yes, I can give them"), C("out", "They are not in our price"))),
    "window_lost": ("Is there a window here that we do not list?", (C("no", "No, there is none", SETTLES), C("yes", "Yes, there is one"))),
    "opening_lost": ("Is there a window or an outside door here that we do not list?", (C("no", "No, there is none", SETTLES), C("yes", "Yes, there is one"))),
    "windows_asked": ("The sheets leave something open about the windows. Are the ones we list right?", (C("yes", "Yes, they are right", SETTLES), C("no", "No, something is missing or wrong"))),
    "openings_asked": ("The sheets leave something open about the windows and outside doors. Are the ones we list right?", (C("yes", "Yes, they are right", SETTLES), C("no", "No, something is missing or wrong"))),
    "no_width": ("We could not read how wide this door is. Is there a door here?", (C("yes", "Yes, a door"), C("no", "No door there", DROPS))),
    "inside_door_lost": ("Is there an inside door here that we do not list?", LOST_DOOR),
    "outside_door_lost": ("Is there an outside door here that we do not list?", LOST_DOOR),
    "door_lost": ("Is there a door that we do not list?", LOST_DOOR),
    "lone_door": ("A door is drawn here and we hold no wall. What is there?", (
        C("yes", "A door, in a screen or a thin partition", SETTLES), C("wall", "A door, in a wall you do not list"), C("no", "No door there", DROPS))),
    "door_in_front": ("A door is drawn in front of one we list. Is it the same door?", (C("same", "Yes, it is one door", SETTLES), C("second", "No, there are two doors", ADDS))),
    "door_before_way": ("A door is drawn in front of an opening we list with no door. Is there a door?", (C("no", "No, there is no door", SETTLES), C("yes", "Yes, there is one", ADDS))),
    "lift_door": ("Is the lift, with its doors, in your price?", (C("no", "No", SETTLES), C("yes", "Yes, it is"))),
    "differ": ("Our two readings are a little apart here. Which one follows the plan?", (C("first", "The first, in blue", SETTLES), C("second", "The second, in red", OTHER), C("neither", "Neither"))),
    "second": ("Only our second reading doubts this. Does what we marked look right?", (C("yes", "Yes, it looks right", SETTLES), C("no", "No, something is wrong"))),
    "only_second": ("Only our second reading found this. Is it there?", (C("no", "No", SETTLES), C("yes", "Yes, it is there"))),
    "looked": ("Does what we marked look right?", (C("yes", "Yes, it looks right", SETTLES), C("no", "No, something is wrong"))),
}
PRINTED = re.compile(r'The sheet prints "(.*)" there\.$')


def touches(kind: str) -> str | None:
    """What an answer to this kind may take off or change: "openings", "walls" or "rooms"; none where every answer only settles or is written down."""
    return next((TOUCHES[c.does] for c in ASKED.get(kind, ("", ()))[1] if c.does in TOUCHES), None)


def choices(d: Doubt) -> tuple[Choice, ...]:
    """What this one place can be answered with. A room with no name may be called what is printed in it."""
    out = ASKED[d.asks][1]
    if d.asks == "no_name" and (m := PRINTED.search(d.text)):
        return (C("printed", f'"{m[1]}", as printed there', NAMES, m[1]), *out[2:])
    if d.asks == "beside" and any(i.startswith("R") for i in d.about):       # we count it as a room: an answer takes nothing off yet
        return (replace(out[0], does=KEPT, did=STILL_COUNTED), *out[1:])
    return out


def reached(kind: str) -> bool:
    """Whether the table lets this kind touch any line at all."""
    k = KINDS[kind]
    return bool(k.changes or k.adds or k.named_on)


def is_asked(d: Doubt) -> bool:
    return KINDS[d.asks].who != US


SIZE = r", \d+\.\d\d m2 as read"                       # a lost room's size in its words: the two readings differ in it, and it is one room


def place(d: Doubt, name) -> str:
    """The place a doubt is about, as every run and both readings call it. `name`: an element held to its lasting name."""
    if d.who and (d.asks.endswith("_lost") or d.asks == "ring_bodies"):
        return "|".join((d.asks, d.storey, d.who))
    ways = [i for i in d.about if i.startswith("O")]
    on = [] if d.asks in (*WHOLE, "schedule") else sorted({name(i) for i in ways or d.about})
    said = [re.sub(rf"\b[WROH]\d+\b|{SIZE}", "", d.text)] if d.asks.endswith("_lost") or d.asks in ("reader", "looked", "only_second", "second") or not on and d.asks not in WHOLE else []
    return "|".join((d.asks, "" if d.asks in ONCE else d.storey, ",".join(on), *said))


def bare(d: Doubt) -> str:
    """The words of a doubt without its sizes, the ids held and its count among its like: read a little otherwise, or counted anew after an answer, it is no other doubt.
    A tag printed on the sheet may look like an id of ours: it stands apart, in `who`. Of what was not held `who` says it all, whatever stopped each reading."""
    if d.who and d.asks != "window":
        return d.who
    return re.sub(r"\d+\.\d+|\b[WROH]\d+\b| \(Number \d+ like this\.\)", "", d.text) + d.who


ONCE = ("status", "finish", "type")                  # asked of the whole house
WHOLE = (*ONCE, "no_ring", "roof_behind", "no_rooms", "wall_head", "wall_wait", "no_height")                        # or of a storey


AT = re.compile(r"(?<=\S) at -?\d+\.\d\d;-?\d+\.\d\d$")                               # the end of `held.tag_id`, where a tag stands twice


def fits_two(old: str, offered: Sequence[str]) -> bool:
    """Whether a place saved before is of a tag that stands at more than one door now: `tag D9`, where `tag D9 at 2.00;-0.15` is asked about; or the id held that one of
    the two had for a name, as its own was the other's (before W1.388)."""
    def was(p: str) -> str:
        return "".join(f"(?:{re.escape(x[:AT.search(x).start()])}|O\\d+)" if AT.search(x) else re.escape(x) for x in re.split(r"([|,])", p))
    return any(re.fullmatch(was(p), old) for p in offered if any(AT.search(x) for x in re.split(r"[|,]", p)))


SAME_FACT = {"wall_head": "wall_wait", "wall_wait": "wall_head"}                      # one question in other words, as a wall of the storey waits for a height or none does
OF_EACH_PART = ("ceiling", "open_plan")              # what is said of one part of a space says nothing of the whole: every part must have its answer


def asked_before(new: str, known: Iterable[str]) -> list[str]:
    """The places asked about before that are this one: they name a part of each thing it names, one of them a space that is one now, and nothing else; or they are the same fact in
    other words. None: it is a new question."""
    def cut(place_: str) -> tuple[str, str, list[set[str]], list[str]]:
        kind, st, on, *words = (*place_.split("|"), "", "", "")
        return kind, st, [set(n.split("+")) for n in on.split(",")], [w for w in words if w]
    kind, st, things, words = cut(new)
    parts, whole, out = set().union(*things), set().union(*(x for x in things if len(x) > 1)), {}
    for x in known:
        k, s, on, w = cut(x)
        of = set().union(*on)
        if x != new and (s, w) == (st, words) and (k == kind and whole and of <= parts and all(of & t for t in things) or k == SAME_FACT.get(kind) and of == parts):
            out[x] = of
    return [] if kind in OF_EACH_PART and not whole <= set().union(*out.values()) else list(out)


def pick(options: Sequence[Choice], key: str) -> Choice:
    """The choice an answer names. An answer that is no choice is an error."""
    for c in (*options, DONT_KNOW):
        if c.key == key:
            return c
    raise ValueError(f"{key!r} is no answer: one of {[c.key for c in options]} or {UNKNOWN!r}")


__all__ = ["ADDS", "ASKED", "DROPS", "HOW_MUCH", "HOW_MUCH_IN_ALL", "HOW_MUCH_MORE", "KEPT", "LESS", "NAMES", "NO_FLOOR",
           "NO_WALL", "ONE_SPACE", "OTHER", "SETTLES", "SHORTER", "SLOPES", "SLOPES_IN_PART", "SLOPING", "THEN", "TOUCHES", "UNKNOWN", "Choice", "asked_before", "bare", "choices", "fits_two", "is_asked", "pick", "place", "reached", "touches"]
