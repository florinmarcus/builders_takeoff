"""The one table of doubts (design: architecture/design/quantities.md, "Doubts"): what each kind of question can change. A line's state is worked out
from the doubts that reach it and from nothing else; no code reads a question's words to know what it does."""
from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

FLOOR, CEILING, PERIMETER = "Floor area", "Ceiling area", "Room perimeter less doors (for skirting)"
INSIDE_DOOR, OUTSIDE_DOOR = "Inside door", "Outside door"
INSIDE_WALL, OUTSIDE_WALL, ROUND = "Inside wall, length along the middle", "Outside wall, length along the middle", "Outside wall, length round the outside"
ROOM_WALLS, WALL_GROSS, WALL_NET = "Room wall area, less its doors", "Inside wall, area of one side, openings left in", "Inside wall, area of one side, less its openings"
ROOM, DOORS, WALLS = (FLOOR, CEILING, PERIMETER, ROOM_WALLS), (INSIDE_DOOR, OUTSIDE_DOOR), (INSIDE_WALL, OUTSIDE_WALL, ROUND)      # rooms have totals; doors and walls have none
AREAS = (WALL_GROSS, WALL_NET)
ANY_WALL, BESIDE = (*WALLS, *AREAS), (PERIMETER, ROOM_WALLS, WALL_NET)        # BESIDE: what a door comes off


# What a mistake costs, for the order of the questions only (design: questions.md, "Biggest money first"). Points: round guesses of size, no prices.
POINTS: Mapping[str, float] = {FLOOR: 130, CEILING: 52, PERIMETER: 14, ROOM_WALLS: 39, INSIDE_DOOR: 550, OUTSIDE_DOOR: 1500, INSIDE_WALL: 145, WALL_GROSS: 60, WALL_NET: 60, OUTSIDE_WALL: 410, ROUND: 410}
GOVERNS: Mapping[str, Mapping[str, float]] = {              # a question on the whole job that moves no line: the points of one unit of what hangs on it
    "status": POINTS, "finish": {FLOOR: 55, CEILING: 7, ROOM_WALLS: 20}, "type": {INSIDE_WALL: 72, WALL_GROSS: 30, WALL_NET: 30}}
LISTED, PLACE = ((INSIDE_WALL, *AREAS), (OUTSIDE_WALL, ROUND)), (DOORS, ANY_WALL)            # what is one thing: on the list; and at a place that may be an inside or an outside one
SHARE = 0.005                             # of the job's points: a doubt at one place that can move less is a mark, not asked
HIGH_M, THICK_M = 2.4, 0.1                # a wall, where a size in doubt is a length and the item an area
LONG, WIDE = "m", "m2"                    # the unit of a size in doubt: a length, or a floor's area; else it is in the units of the item it names
DOOR_SIZE, STAIR_SIZE, LIFT_SIZE = (0.9, LONG), (3.0, WIDE), (2.0, WIDE)


PLAN, ESTIMATOR, US = "plan", "estimator", "us"      # a look at the plan settles it; scope or taste, on no sheet; not built yet, so never asked


@dataclass(frozen=True)
class Kind:
    text: str = "{}"                      # the question in plain words, {} for what the case adds
    changes: tuple[str, ...] = ()         # the items whose lines on its elements it can change
    adds: tuple[str, ...] = ()            # the items more of which may be there: their total is in doubt
    named_on: tuple[str, ...] = ()        # the items whose lines name it, though it changes nothing
    guess: bool = True                    # False: the number stands, and only waits for the answer
    who: str = "plan"                     # who can answer it: PLAN, ESTIMATOR or US
    warns: str = ""                       # what the first sheet says while it is open: a number known to be off, and which way
    usual: tuple[float, str] | None = None                    # the usual size of such a place
    part: float = 1.0                     # how much of what is in doubt an answer can move


K = Kind
KINDS = {
    # what a thing is, not how much of it there is
    "level": K("What heights does this storey have? None is given up to the next floor, for its outside walls or for the rooms named here, so those walls have no area. The section drawings may print them.", adds=(ROOM_WALLS,), who=US),
    "status": K("Is all of this new work? The plan does not say of each wall and door.", who=ESTIMATOR),
    "finish": K("What floor, wall and ceiling finish goes in each room? No finish was read against a room.", who=ESTIMATOR),
    "type": K("Which wall type is each inside wall? The plan does not say it wall by wall; here they are grouped by drawn thickness.", named_on=(INSIDE_WALL, *AREAS), who=ESTIMATOR),
    "stair": K("What size is the stair? It is not measured, and this space is not in the floor or ceiling areas.", adds=(ROOM_WALLS,), who=US),
    "open_plan": K("One open space has more than one name. Is it one floor finish throughout, or where does it change?", named_on=ROOM, who=ESTIMATOR),
    "no_name": K("What is this room? No name was read for it.{}", named_on=ROOM),
    "words": K("The sheet also prints {} here, and we did not use it. Is it a room's name?", named_on=(FLOOR,)),
    "screen": K("A glass screen stands between two spaces. It is in no wall length and not measured. What is it made of?", who=ESTIMATOR),
    "no_effect": K(who=US),
    # the rooms
    "scrap": K("Is this a boxing or a gap in the drawn lines? It is a leftover space under 0.25 m2, and is not in the list as a room.", adds=(FLOOR, CEILING)),
    "side": K("One side of this room is a line our code drew. What stands there?", ROOM),
    "joined": K("No wall is drawn between these spaces, so where one stops and the next starts is our guess. Where should the line be? Their area together is not in doubt.", ROOM),
    "stair_beside": K("The stair beside this space may run on into it. How much of this area is stair?", ROOM, usual=STAIR_SIZE),
    "stair_in": K("The stair, or its hole in the floor, stands inside this area and is not taken off. How much should come off?", ROOM, usual=STAIR_SIZE),
    "lift_in": K("A lift is printed inside this area and is not taken off. Does the floor or the ceiling stop at it?", ROOM, usual=LIFT_SIZE),
    "void_in": K("A void is printed inside this area and is not taken off. How much should come off?", ROOM),
    "hole_lost": K("The sheet prints {} where we hold no room. How much floor and ceiling should come off for it?", ROOM),
    "floor_hole": K("Not taken off the floor: {}", (FLOOR, PERIMETER), warns="A hole in a floor is still in our numbers, so the totals are too high."),
    "open_above": K("The floor above may be open over this space, for a stair, a lift or a void, and nothing is taken off this ceiling for it. How much is open?", (CEILING,)),
    "ceiling_hole": K("Not taken off the ceiling: {}", (CEILING,)),
    "all_hole": K("The floor of this space is all hole, so no floor is measured. Is that right?", (FLOOR,)),
    "all_open": K("The floor above is open over this space, so no ceiling is measured. Does it have one, such as the underside of a stair?", (CEILING,), (ROOM_WALLS,), who=ESTIMATOR),
    "ceiling": K("Is this ceiling flat? No section we looked at cuts through this space, so it is taken as flat.", (CEILING, ROOM_WALLS), who=ESTIMATOR, part=0.2),
    "slopes": K("This ceiling is not flat, so its area is more than the floor's. How steep is it?", (CEILING,), (ROOM_WALLS,), who=US),
    "two_parts": K("The sheet prints {} m2 for this open space, and its two parts measure {} m2 together. Which is right?", ROOM),
    "at_hole": K("About {} m of this length runs beside the hole in the floor. Is there skirting along it, or a stair string or nothing?", (PERIMETER,), who=ESTIMATOR),
    "at_screen": K("A glass screen, {} m of it, is a side of this room and is left out of its skirting. Does any skirting run along it?", (PERIMETER,), who=ESTIMATOR),
    "units": K("No skirting goes behind the kitchen units, and we do not measure the units yet: this length is too long by theirs.", (PERIMETER,), who=US),
    "room_lost": K("A room was found and could not be held, so it is in no quantity: {}", adds=ROOM),
    "no_rooms": K("No room is held on this storey, so none of its floor, ceiling or skirting is in a total. What rooms does it have?", adds=ROOM),
    "space": K("About {} m2 between these walls is in no room. Is it outside, a room or a shaft we did not read, or was a wall missed?", ANY_WALL, ROOM),
    "unfilled": K("The rooms and walls held on the {} do not fill it: {} m2 inside the outside walls, {} m2 held. A room or a wall is missing, or held twice.", adds=(FLOOR, CEILING), who=US,
                  warns="The floor and ceiling totals of a storey are in doubt."),
    # the walls
    "no_ring": K("The outside walls as read do not all meet, so the length round the house is rough and the area inside it is not known. Where do they join?", (OUTSIDE_WALL, ROUND)),
    "open_end": K("This wall ends on the plan with nothing drawn to close it. What stands at its end?", (INSIDE_WALL, OUTSIDE_WALL, *AREAS, PERIMETER, ROOM_WALLS)),
    "wall_head": K("Do the inside walls of this storey stop at the ceiling?", AREAS, who=ESTIMATOR),
    "wall_wait": K("Do the inside walls of this storey stop at the ceiling? Those between rooms of one height with a flat ceiling are taken to it. The others wait, with no area: their rooms differ in height, have none, or slope, as far as we know.", AREAS, named_on=(INSIDE_WALL,), who=ESTIMATOR),
    "inside_wall_lost": K("A wall was found and could not be held, so it is in no quantity: {}", ROOM, (INSIDE_WALL, *AREAS)),
    "outside_wall_lost": K("An outside wall was found and could not be held, so it is in no quantity: {}", ROOM, (OUTSIDE_WALL, ROUND)),
    "reader": K(changes=(*ROOM, *ANY_WALL)),                     # a question of the reading we have no words of our own for: it may change all it is about
    # the doors
    "door": K("Please check this door: {}.", (*DOORS, *BESIDE)),
    "way": K("Please check this open way: {}.", BESIDE),
    "no_width": K("The width of this door was not read. What is it? Without it the skirting of the rooms beside it is not measured.", (*DOORS, *BESIDE)),
    "inside_door_lost": K("{}", BESIDE, (INSIDE_DOOR,), usual=DOOR_SIZE),
    "outside_door_lost": K("{}", BESIDE, (OUTSIDE_DOOR,), usual=DOOR_SIZE),
    "door_lost": K("{}", BESIDE, DOORS, usual=DOOR_SIZE),
    "door_out": K("You said that there is no door here, so {} is not counted and comes off no skirting.", BESIDE, who=US),
    "lift_door": K("A lift's door stands in an inside wall. It is not counted. Is the lift part of the work?", BESIDE, who=ESTIMATOR, usual=DOOR_SIZE),
    # the sheet, and what the estimator is asked
    "scale": K("The sheet says not to scale from it, and most sizes here are scaled. May we use them, or will you check them against the printed sizes?", (*ROOM, *ANY_WALL), who=ESTIMATOR),
    "not_scaled": K("This was scaled, and the sheet is not to be scaled from. Please check this against the printed sizes.", (*ROOM, *ANY_WALL), who=US),
    "ask scaling": K(changes=(*ROOM, *ANY_WALL), guess=False, who=ESTIMATOR),
    "ask skirting": K(changes=(PERIMETER,), guess=False, who=ESTIMATOR),
    "ask apart": K(changes=ROOM, guess=False, who=ESTIMATOR),
    "ask split": K(changes=ROOM, guess=False, who=ESTIMATOR),
    "ask parted": K(changes=ROOM, who=ESTIMATOR),
    "ask ceiling": K(changes=(CEILING, ROOM_WALLS), who=ESTIMATOR, part=0.2),
    # the two readings, and a look at the marked plans
    "differ": K("Our two readings of the sheet are more than 2% apart here. Which is right? Both numbers are on the line.", (*ROOM, *DOORS, *ANY_WALL)),
    "second": K("Our second reading only: {}", (*ROOM, *DOORS, *ANY_WALL)),
    "only_second": K("The second reading found this and the first did not: {}. Is it there?", (*ROOM, *DOORS, *ANY_WALL)),
    "looked": K(changes=(*ROOM, *DOORS, *ANY_WALL)),
}
READER = tuple((re.compile(find), kind) for find, kind in (   # a saved reading holds its questions as words: the one place that turns them into kinds. None: we ask it ourselves
    ("^(ceiling height|storey height|existing wall's height)", None), ("^(room with no name|which of these printed texts|the outside walls do not close)", None), (r"holds \d+ names", None),
    ("an open line: where", "joined"), ("line code drew", "side"), ("wall's end that stands open", "open_end"), (r"([\d.]+) m2 at \(.*(?:no room)", "space"), ("is it a glass screen", "screen"),
    ("area read, no name", "no_effect"), ("", "reader")))


@dataclass(frozen=True)
class Doubt:
    kind: str
    storey: str
    text: str
    about: tuple[str, ...] = ()           # the elements held it is about; the storey's own name: all of the storey; none: we do not know which
    waits: int | None = None              # the number of the question to the estimator that would settle it
    found: str = ""                       # what the line says of it, beside how it was worked out
    of: str = ""                          # "second": the kind the second reading has it as
    place: str = ""                       # the one place it is about, under the same name in every run and in both readings
    answer: str = ""                      # what was said of it, in words
    at: tuple[float, float] | None = None            # where it is, when it is about no element held
    settled: bool = False                 # the answer leaves nothing to doubt
    size: tuple[float, str] | None = field(default=None, compare=False)            # how much is in doubt here, for the order of the questions only

    @property
    def asks(self) -> str:
        """The kind whose question this is."""
        return self.of or self.kind

    def about_item(self, item: str) -> bool:
        k = KINDS[self.kind]
        return item in k.changes or item in k.adds

    def moves(self, item: str) -> bool:
        """Whether it can change a line of the item: what makes the line no longer clear."""
        return not self.settled and self.about_item(item)


def in_item(size: tuple[float, str], item: str) -> float:
    """A size in doubt in the units of an item, roughly. A place of 9 m2 is 3 m across and 12 m round."""
    n, unit = size
    if unit == item:
        return n
    if item in DOORS:
        return 1.0
    if item in (FLOOR, CEILING):
        return n if unit == WIDE else n * THICK_M
    long = n if unit == LONG else math.sqrt(n) * (4 if item in (PERIMETER, ROOM_WALLS) else 1)
    return long * (HIGH_M if item in (ROOM_WALLS, *AREAS) else 1)


def in_points(by: Mapping[str, float], one: Sequence[tuple[str, ...]] = LISTED, points: Mapping[str, float] = POINTS) -> float:
    """So much of each item, in points. `one`: the items that are one thing, of which the dearest counts."""
    each = {i: n * points.get(i, 0.0) for i, n in by.items()}
    return sum(v for i, v in each.items() if not any(i in of for of in one)) + sum(max((each.get(i, 0.0) for i in of), default=0.0) for of in one)


def told(d: Doubt, words: str, settled: bool) -> Doubt:
    """The doubt with an answer on it: the line says it, settled or not."""
    return replace(d, answer=words, settled=settled, found="; ".join(x for x in (d.found, f"you said: {words[0].lower() + words[1:]}") if x))


def text(kind: str, *words: object) -> str:
    return KINDS[kind].text.format(*(words or ("",)))


def of_reader(cause: str) -> tuple[str | None, str]:
    """A saved question of the reading: its kind, and its words. None: one we ask ourselves."""
    kind, m = next((kind, m) for find, kind in READER if (m := find.search(cause)))
    return kind, text(kind, f"{float(m[1]):.1f}") if kind == "space" else cause[0].upper() + cause[1:] if kind in ("reader", "no_effect", None) else text(kind)


__all__ = ["ANY_WALL", "AREAS", "DOORS", "DOOR_SIZE", "ESTIMATOR", "FLOOR", "GOVERNS", "KINDS", "LONG", "PERIMETER", "PLACE", "PLAN", "POINTS", "ROOM", "ROOM_WALLS", "SHARE", "US", "WALLS", "WIDE", "Doubt", "in_item", "in_points", "of_reader", "text", "told"]
