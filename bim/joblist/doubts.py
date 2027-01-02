"""The one table of doubts (design: architecture/design/quantities.md, "Doubts"): what each kind of question can change. A line's state is worked out
from the doubts that reach it and from nothing else; no code reads a question's words to know what it does."""
from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace

from bim.bimmodel import Wall

FLOOR, CEILING, PERIMETER = "Floor area", "Ceiling area", "Room perimeter less doors (for skirting)"
INSIDE_DOOR, OUTSIDE_DOOR, DOORWAY = "Inside door", "Outside door", "Floor in the doorways"
INSIDE_WALL, OUTSIDE_WALL, ROUND = "Inside wall, length along the middle", "Outside wall, length along the middle", "Outside wall, length round the outside"
ROOM_WALLS, WALL_GROSS, WALL_NET = "Room wall area, less its doors", "Inside wall, area of one side, openings left in", "Inside wall, area of one side, less its openings"
WINDOW = "Window"
ROOM, DOORS, WALLS = (FLOOR, CEILING, PERIMETER, ROOM_WALLS), (INSIDE_DOOR, OUTSIDE_DOOR), (INSIDE_WALL, OUTSIDE_WALL, ROUND)      # rooms have totals; doors and walls have none
AREAS = (WALL_GROSS, WALL_NET)
ANY_WALL, BESIDE = (*WALLS, *AREAS), (PERIMETER, ROOM_WALLS, WALL_NET)        # BESIDE: what a door comes off
A_DOOR = (*DOORS, DOORWAY)                # what a door adds to
ONE_BY_ONE = (*A_DOOR, WINDOW)           # laid beside the other reading's each at its place, never by how many


PLAN, ESTIMATOR, US = "plan", "estimator", "us"      # a look at the plan settles it; scope or taste, on no sheet; not built yet, so never asked


# the wall shared with a neighbour, taken out of a length of the outside walls by a person's word: a doubt of the whole is one of its part (W1.531)
SHARED_WALL = "Wall shared with a neighbour, length along the middle"
SHARED_ROUND = "Wall shared with a neighbour, length round the outside"
# the inside walls that a person did not say stand or are screens, of every type together: a doubt of a line is one of this total (W1.589)
NEW_LENGTH = "New inside walls, length along the middle, every type together"
NEW_GROSS = "New inside walls, area of one side, openings left in, every type together"
NEW_NET = "New inside walls, area of one side, less their openings, every type together"
NEW_WALLS = {INSIDE_WALL: NEW_LENGTH, WALL_GROSS: NEW_GROSS, WALL_NET: NEW_NET}
# of the walls to finish of a room, what lies on outside walls (W1.586)
LINING = "Inside face of the outside walls, area, less its doors"
PART_OF = {SHARED_WALL: OUTSIDE_WALL, SHARED_ROUND: ROUND, LINING: ROOM_WALLS, **{new: item for item, new in NEW_WALLS.items()}}


@dataclass(frozen=True)
class Kind:
    text: str = "{}"                      # the question in plain words, {} for what the case adds
    changes: tuple[str, ...] = ()         # the items whose lines on its elements it can change
    # the items this may be missing from: too large or too small by something we do not hold, so their total is in doubt (W1.540)
    adds: tuple[str, ...] = ()
    named_on: tuple[str, ...] = ()        # the items whose lines name it, though it changes nothing
    guess: bool = True                    # False: the number stands, and only waits for the answer
    who: str = "plan"                     # who can answer it: PLAN, ESTIMATOR or US
    one_fact: bool = False                # the same fact on every floor, as how ceilings are built: asked once for the job, place by place, in the same words (W1.471)
    warns: str = ""                       # what the first sheet says while it is open: a number known to be off, and which way


K = Kind
KINDS = {
    # what a thing is, not how much of it there is
    "level": K("What heights does this storey have? None is given up to the next floor, for its outside walls or for the rooms named here, so those walls have no area. The section drawings may print them.", adds=(ROOM_WALLS,), who=US),
    "status": K("Is all of this new work? The plan does not say of each wall and door.", who=ESTIMATOR),
    "some_there": K("Some of this may be there already, and all of it is counted as new work. Which part it is we do not know.", changes=(*ROOM, *A_DOOR, WINDOW, *ANY_WALL), who=US),          # of a job that is not all new (W1.479)
    # on the total of the new walls alone (W1.589)
    "new_by_you": K("By the old plan some of the inside walls that are counted as new stand already. Which holds? What stands can be given at the second "
                    "stop.", (INSIDE_WALL, *AREAS), who=US),
    "boarded": K("Is the inside of the outside walls boarded, plastered wet, or left as it is? No sheet that we read says so.", who=US),
    "finish": K("What floor, wall and ceiling finish goes in each room? No finish was read against a room.", who=ESTIMATOR),
    "type": K("Which wall type is each inside wall? The plan does not say it wall by wall; here they are grouped by drawn thickness.", named_on=(INSIDE_WALL, *AREAS), who=ESTIMATOR),
    "stair": K("We took a space for a stair, a lift, a void or a shaft, so it is in no floor and no ceiling total. Each such space is named under 'Not measured', with its m2, our reason, and what to do if it should count.", adds=(FLOOR, CEILING, ROOM_WALLS), who=US),
    "said_walls": K("A person gave floor in a space that we had left out. Its skirting and its walls are not measured.", adds=(ROOM_WALLS, PERIMETER), who=US),
    "said_ceiling": K("A person gave floor in a space that we had left out, and did not say whether it has a ceiling. None is counted there.", adds=(CEILING,), who=US),
    "said_part": K("A person gave a part of the space above as floor, and not which part. All of that space is still off this ceiling, so there may be more ceiling here.", adds=(CEILING,), who=US),
    "said_open": K("A person gave a part of a space as floor with a ceiling, and not which part. Some of that space is open to the floor above, so its ceiling may be smaller.", changes=(CEILING,), who=US),
    # a room that a person said has no floor in a part of it (W1.498, `no_floor.py`)
    # the floor's half of the question: asked as `of` says, never by itself
    "no_floor": K("You said how much of this room has no floor.", changes=(FLOOR,), who=US),
    "round_it": K("You said how much of this room has no floor, and not where it lies. So its skirting, its walls and its ceiling may be other than this.",
                  changes=(CEILING, PERIMETER, ROOM_WALLS), who=US),
    "under_it": K("You said that some of the floor above has no floor, and not where it lies. So a part of this ceiling may be open to it.",
                  changes=(CEILING,), who=US),
    "open_plan": K("One open space has more than one name. Is it one floor finish throughout, or where does it change?", named_on=ROOM, who=ESTIMATOR),
    "no_name": K("What is this room? No name was read for it.{}", named_on=ROOM),
    "words": K("The sheet also prints {} here, and we did not use it. Is it a room's name?", named_on=(FLOOR,)),
    "screen": K("A glass screen stands between two spaces. It is in no wall length and not measured. What is it made of?", named_on=(INSIDE_WALL, OUTSIDE_WALL), who=ESTIMATOR),
    "no_effect": K(who=US),
    # the rooms
    "scrap": K("Is this a boxing or a gap in the drawn lines? It is a leftover space under 0.25 m2, and is not in the list as a room.", adds=(FLOOR, CEILING)),
    "side": K("One side of this room is a line our code drew. What stands there?", ROOM),
    "joined": K("No wall is drawn between these spaces, so where one stops and the next starts is our guess. Where should the line be? Their area together is not in doubt.", ROOM),
    "stair_beside": K("The stair beside this space may run on into it. How much of this area is stair?", ROOM),
    "stair_in": K("The stair, or its hole in the floor, stands inside this area and is not taken off: we read no outline and no size for it, so the area may be too big.", ROOM),
    "stair_off": K("Taken off this floor, for the steps drawn on this plan: {} m2, but for a small one that its line says is left in. An open space beside the steps, inside their balustrade, is not in it. Is that every stair here, all of it and no more?", (FLOOR,)),
    "stair_more": K("Taken off this floor, for the steps drawn on this plan: {} m2, but for a small one that its line says is left in. Not taken off, so this area may be too big: {}. Is there more stair here, or an open space beside it, than we took off?", ROOM),
    "no_stair": K("No stair was found on this storey, and nothing shows where it is, so none is taken off these areas. Which room is it in?", adds=ROOM),
    "lift_in": K("A lift is printed inside this area and is not taken off: we read no outline and no size for it, so the area may be too big.", ROOM),
    "void_in": K("A void is printed inside this area and is not taken off: we read no outline and no size for it, so the area may be too big.", ROOM),
    "walked": K("Our reading took this space for a {}, with no floor. We count it as a room, as {}. Is there floor all over it, but for a stair that another question says is off?", ROOM),
    "hole_lost": K("The sheet prints {} where we hold no room. How much floor and ceiling should come off for it?", ROOM),
    "floor_hole": K("Not taken off the floor: {}", (FLOOR, PERIMETER), warns="A hole in a floor is still in our numbers, so the totals are too high."),
    "open_above": K("The floor above may be open over this space, for a stair, a lift or a void, and nothing is taken off this ceiling for it. How much is open?", (CEILING,)),
    "ceiling_hole": K("Not taken off the ceiling: {}", (CEILING,)),
    "all_hole": K("The floor of this space is all hole, so no floor is measured. Is that right?", (FLOOR,)),
    "all_open": K("The floor above is open over this space, so no ceiling is measured. Does it have one, such as the underside of a stair?", (CEILING,), (ROOM_WALLS,), who=ESTIMATOR),
    "ceiling": K("Is this ceiling flat? No section we looked at cuts through this space, so it is taken as flat.", (CEILING, ROOM_WALLS), who=ESTIMATOR, one_fact=True),
    "drop": K("A height of {} m from floor to ceiling is printed for this room, and a drop or a slope is seen in its ceiling. Is it only a bulkhead or a pocket, with the rest of the ceiling flat?", (CEILING, ROOM_WALLS, *AREAS)),
    "slopes": K("This ceiling is not flat, so its area is more than the floor's. How steep is it?", (CEILING,), (ROOM_WALLS,), who=US),
    "two_parts": K("The sheet prints {} m2 for this open space, and its two parts measure {} m2 together. Which is right?", ROOM),
    "at_hole": K("About {} m of this length runs beside the hole in the floor. Is there skirting along it, or a stair string or nothing?", (PERIMETER,), who=ESTIMATOR),
    "at_screen": K("A glass screen, {} m of it, is a side of this room and is left out of its skirting. Does any skirting run along it?", (PERIMETER,), who=ESTIMATOR),
    "windows_in": K("The windows of this floor were not read, so none is taken off the walls of its rooms: that area is too large by theirs. "
                    "What are their sizes?", (ROOM_WALLS,), who=US),
    "doors_in": K("The size of some doors or open ways is not known, mostly the height, so they are still in the area of these walls: "
                  "it is too large. What is it?",
                  (ROOM_WALLS, WALL_NET), who=US),
    "units": K("No skirting goes behind the kitchen units, and we do not measure the units yet: this length is too long by theirs.", (PERIMETER,), who=US),
    "room_lost": K("A room was found and could not be held, so it is in no quantity: {}", adds=ROOM),
    "no_rooms": K("No room is held on this storey, so none of its floor, ceiling or skirting is in a total. What rooms does it have?", adds=ROOM),
    "space": K("About {} m2 between these walls is in no room. Is it outside, a room or a shaft we did not read, or was a wall missed?", ANY_WALL, ROOM),
    "unfilled": K("The rooms and walls held on the {} do not fill it: {} m2 inside the outside walls, {} m2 held. A room or a wall is missing, or held twice.", adds=(FLOOR, CEILING), who=US,
                  warns="The floor and ceiling totals of a storey are in doubt."),
    # the walls
    "no_ring": K("The outside walls as read do not all meet, so the length round the house is rough and the area inside it is not known. "
                 "Do the walls meet where the rings are on the picture?",
                 (OUTSIDE_WALL, ROUND), one_fact=True),
    "ring_bodies": K("The outside walls do not all meet end to end, but they touch all the way round the house. So this floor is taken as closed, and the "
                     "length round it goes along their faces. Do the walls meet where the rings are on the picture? If not, a room may be missing too.",
                     (OUTSIDE_WALL, ROUND), (FLOOR, CEILING)),
    "runs_in": K("Outside walls run on into the house, for {}. Each such stretch is an inside wall: it is in no length and no area here, so those of the "
                 "inside walls are too small. Measure it on the plan.", adds=(INSIDE_WALL, *AREAS), who=US),
    "beside": K("A shut space of {} stands beside the house. We take it as outside: it is in no floor, and the walls round it alone are in no "
                "length. Is it outside, such as an open porch, and not a space under the roof that is part of the house?", adds=(*ROOM, OUTSIDE_WALL, ROUND)),
    # the inside walls that the question on an open ring names, as they look out of the house: asked as `of` says, never by itself (W1.511)
    "faces_out": K(changes=(INSIDE_WALL, *AREAS), who=US),
    "roof_behind": K("The rooms under a sloping roof often stop at a wall with the roof space behind it, not open air. On this storey a ceiling slopes, or the storey is smaller than the one below both ways. "
                     "Do some of its side walls have the roof space behind them? Until this is answered all of them are counted as outside walls, so that length may be too long.", (OUTSIDE_WALL, ROUND), named_on=(OUTSIDE_DOOR,)),
    "open_end": K("This wall ends on the plan with nothing drawn to close it. What stands at its end?", (INSIDE_WALL, OUTSIDE_WALL, *AREAS, PERIMETER, ROOM_WALLS)),
    # the same, where that wall is not found again: any of them may be the one. Asked as `of` says (W1.540)
    "end_lost": K("This wall ends on the plan with nothing drawn to close it. What stands at its end?",
                  (PERIMETER, ROOM_WALLS), (INSIDE_WALL, OUTSIDE_WALL, *AREAS), who=US),
    "not_new": K("This wall is {} m thick, more than a new wall can be. Is it a wall?", (*ROOM, *ANY_WALL, DOORWAY)),
    "wall_head": K("Do the inside walls of this storey stop at the ceiling?", AREAS, who=ESTIMATOR),
    "wall_wait": K("Do the inside walls of this storey stop at the ceiling? Those with a flat ceiling height to go by are taken to it. The others wait, with no area: no such height is read beside them, or only for a part of what stands there, or a door is printed higher than the storey.", AREAS, named_on=(INSIDE_WALL,), who=ESTIMATOR),
    "walls_go_on": K("You said that the inside walls of this storey do not stop at the ceiling. How high they go nobody has read, so they have no area.",
                     named_on=(INSIDE_WALL,), who=US),
    "wall_side": K("We read a height on one side of these inside walls only, and take them up to that ceiling: {}. Do they stop there?", AREAS, who=ESTIMATOR),
    "wall_two": K("These inside walls stand beside ceilings of two heights, or beside a slope. We take each up to the highest flat ceiling beside it, so it is at least this high: {}. Where do they stop?", AREAS, who=ESTIMATOR),
    "wall_door": K("A door is printed in these inside walls that is taller than the ceiling beside it: {}. Which is right?", AREAS, named_on=(INSIDE_WALL,), who=ESTIMATOR),
    "inside_wall_lost": K("A wall was found and could not be held, so it is in no quantity: {}", ROOM, (INSIDE_WALL, *AREAS)),
    "outside_wall_lost": K("An outside wall was found and could not be held, so it is in no quantity: {}", ROOM, (OUTSIDE_WALL, ROUND)),
    "reader": K(changes=(*ROOM, *ANY_WALL, DOORWAY)),                     # a question of the reading we have no words of our own for: it may change all it is about
    # what is left of a question of the reading that is not about a wall, once a yes settled it (W1.474)
    "room_right": K(changes=ROOM, who=US),                               # the room's half: asked as `of` says, never by itself
    "size_walls": K("You were asked about something else here, such as a room, and not about these walls. Is each of them in its place, and none missing?", (*ANY_WALL, DOORWAY)),
    # the same, where what was asked is no word on an outside wall: asked as `of` says (W1.516)
    "size_inside": K(changes=(INSIDE_WALL, *AREAS, DOORWAY), who=US),
    # the doors
    "door": K("Please check this door: {}.", (*A_DOOR, *BESIDE)),
    "two_doors": K("Is this one door, or two doors side by side? {}.", (*A_DOOR, *BESIDE)),            # in place of "door" at that door (W1.495)
    "two_wide": K("You said that two doors stand side by side here. How wide each is nobody has read, so what comes off the skirting and the walls for "
                  "them, and the floor in them, is not sure.", (DOORWAY, *BESIDE), who=US),
    "schedule": K("Please check these doors' sizes: {}.", (*A_DOOR, *BESIDE), who=ESTIMATOR),       # one cause on many doors
    "way": K("Please check this open way: {}.", BESIDE),
    "no_width": K("The width of this door was not read. What is it? Without it the skirting of the rooms beside it is not measured.", (*A_DOOR, *BESIDE)),
    "inside_door_lost": K("{}", (PERIMETER, ROOM_WALLS), (INSIDE_DOOR, DOORWAY, WALL_NET)),
    "outside_door_lost": K("{}", BESIDE, (OUTSIDE_DOOR,)),
    "door_lost": K("{}", (PERIMETER, ROOM_WALLS), (*A_DOOR, WALL_NET)),
    "door_out": K("You said that there is no door here, so {} is not counted and comes off no skirting.", BESIDE, who=US),
    "wall_out": K("You said that this is no wall, so {} is in no length and no area, and the rooms beside it were found again without it.", ROOM, who=US),
    "lone_door": K("A door is drawn here and we hold no wall. Is there a wall? The door is counted, and nothing comes off a wall or a skirting for it.", (INSIDE_DOOR,)),
    "one_space": K("You said that these are one space. They are one line, with the m2 of both once.", ROOM, who=US),
    "slope_said": K("You said that this ceiling, or a part of it, slopes or steps. It has the area of the plan under it, and the slope adds to that: how steep it is nobody has read.", named_on=(CEILING,), who=US),
    "lone_door_out": K("You said that there is no door here, so {} is not counted.", named_on=(INSIDE_DOOR, FLOOR), who=US),
    "screen_door": K("A screen's or a shower's door is drawn here. It is not counted with the inside doors.", named_on=(INSIDE_DOOR, FLOOR), who=US),
    "door_in_front": K("{} is drawn {} m in front of this door. Is it the same door, or a second one? It is counted once.", adds=(INSIDE_DOOR,)),
    # such a door that a person said is there (W1.507, `door_said.py`): asked as `of` says, never by itself
    "door_said": K("You said that this is a door of its own. It is counted, once.", (INSIDE_DOOR,), who=US),
    "lone_wide": K("You said that a door stands here. How wide it is was read off the drawing alone, and we hold no wall there, so it comes off no wall "
                   "and no skirting.", named_on=(INSIDE_DOOR,), who=US),
    "door_before_way": K("{} is drawn {} m in front of this opening, which we hold with no door in it. Is it a door of the house? It is not counted.", adds=(INSIDE_DOOR,)),
    "lift_door": K("A lift's door stands in an inside wall. It is not counted. Is the lift part of the work?",
                   (PERIMETER, ROOM_WALLS), (WALL_NET,), who=ESTIMATOR),
    # the windows, and what the openings' step could not name in the outside walls
    "window": K("Please check this window: {}.", (WINDOW, ROOM_WALLS)),
    "no_height": K("No height was read for {}, so nothing comes off the wall area for them. How high are they?", (WINDOW, ROOM_WALLS)),
    "window_lost": K("{}", (ROOM_WALLS,), (WINDOW,), named_on=(OUTSIDE_WALL,)),
    "opening_lost": K("{}", (PERIMETER, ROOM_WALLS), (WINDOW, OUTSIDE_DOOR), named_on=(OUTSIDE_WALL,)),
    "openings_asked": K("{}", adds=(WINDOW, OUTSIDE_DOOR), named_on=(OUTSIDE_WALL,)),
    "windows_asked": K("{}", adds=(WINDOW,), named_on=(OUTSIDE_WALL,)),            # one that says nothing against an outside door held (`openings.NOT_OF_DOORS`)
    # what the estimator is asked
    "ask skirting": K(changes=(PERIMETER,), guess=False, who=ESTIMATOR),
    "ask apart": K(changes=ROOM, guess=False, who=ESTIMATOR),
    "ask split": K(changes=ROOM, guess=False, who=ESTIMATOR),
    "ask parted": K(changes=ROOM, who=ESTIMATOR),
    "ask ceiling": K(changes=(CEILING, ROOM_WALLS), who=ESTIMATOR),
    # the two readings, and a look at the marked plans
    "differ": K("Our two readings of the sheet are more than 2% apart here. Which is right? Both numbers are on the line.", (*ROOM, *A_DOOR, WINDOW, *ANY_WALL)),
    "second": K("Our second reading only: {}", (*ROOM, *A_DOOR, WINDOW, *ANY_WALL)),
    "only_second": K("The second reading found this and the first did not: {}. Is it there?", (*ROOM, *A_DOOR, WINDOW, *ANY_WALL)),
    "looked": K(changes=(*ROOM, *A_DOOR, WINDOW, *ANY_WALL)),
}
# The m2 said to one of these are a stair's: on a floor whose stairs could not be read they alone take the mark off that room's
# floor (W1.511). `stair_more` needs stairs that were read, and `no_stair` takes no m2. A new kind is not here, so the mark stays.
SAYS_THE_STAIR = ("stair_in", "stair_beside")
READER = tuple((re.compile(find), kind) for find, kind in (   # a saved reading holds its questions as words: the one place that turns them into kinds. None: we ask it ourselves
    ("^(ceiling height|storey height|existing wall's height|Slightly uneven walls)", None), ("^(room with no name|which of these printed texts|the outside walls do not close)", None), (r"holds \d+ names|looks like a void", None),
    ("an open line: where", "joined"), ("line code drew", "side"), ("wall's end that stands open", "open_end"), (r"([\d.]+) m2 at \(.*(?:no room)", "space"), ("is it a glass screen", "screen"),
    ("area read, no name", "no_effect"), ("", "reader")))


SIZES = tuple(re.compile(x, re.IGNORECASE) for x in (    # a room's size and what is printed for it, as the reading words them: `space_doubts.py` and `rooms.py` of `bim/reader/floor/`, `floor_check._by_print`
    r"outline (?P<space>[\d.]+) m2, the sheet gives (?P<print>[\d.]+) m2", r"is (?P<space>[\d.]+) m2 between its walls and (?P<print>[\d.]+) m2 printed",
    r"(?P<print>[\d.]+) m2 \((?:(?!, the space is ).)*\), the space is (?P<space>[\d.]+) m2"))


@dataclass(frozen=True)
class Doubt:
    kind: str
    storey: str
    text: str
    about: tuple[str, ...] = ()           # the elements held it is about; the storey's own name: all of the storey; none: we do not know which
    waits: int | None = None              # the number of the question to the estimator that would settle it
    found: str = ""                       # what the line says of it, beside how it was worked out
    of: str = ""                          # the kind whose question it is, where that is another: "second", as the second reading has it; "room_right"
    place: str = ""                       # the one place it is about, under the same name in every run and in both readings
    answer: str = ""                      # what was said of it, in words
    at: tuple[float, float] | None = None            # where it is, when it is about no element held
    settled: bool = False                 # the answer leaves nothing to doubt
    did: str = ""                         # what we did with the answer, in words; "" while nothing is said, or "I don't know"
    who: str = ""                         # something not held, or its printed tags: who it is, where its words alone could be another's
    m2: float | None = field(default=None, compare=False)     # how much may be missing, where that is known as it is made; its words say it too

    @property
    def asks(self) -> str:
        """The kind whose question this is."""
        return self.of or self.kind

    def about_item(self, item: str) -> bool:
        k, item = KINDS[self.kind], PART_OF.get(item, item)
        return item in k.changes or item in k.adds

    @property
    def is_kept(self) -> bool:
        """Whether it was answered, and the answer is only written down: no question any more, and the number stays in doubt."""
        return bool(self.did) and not self.settled

    def moves(self, item: str) -> bool:
        """Whether it can change a line of the item: what makes the line no longer clear."""
        return not self.settled and self.about_item(item)


def as_data(doubts: Iterable[Doubt]) -> list[dict]:
    """Doubts as plain data: the one way out for whoever reads them without our code, so that nothing is read out of their words (W1.551). `names`: the things
    held that it is about; `at`: its place in metres, as the BIM model has them. None of its words, as they may hold a room's name."""
    return [{"kind": d.kind, "storey": d.storey, "names": [i for i in d.about if i != d.storey], "whole_storey": d.storey in d.about,
             "at": list(d.at) if d.at else None, "m2": d.m2, "settled": d.settled} for d in doubts]


NOT_IN = " (written down, and not worked into a number yet)"


def told(d: Doubt, words: str, settled: bool, did: str = "") -> Doubt:
    """The doubt with an answer on it: the line says it, settled or not, and where it is only written down it says that too. `did`: what we did with it."""
    return replace(d, answer=words, settled=settled, did=did, found="; ".join(x for x in (d.found, f"you said: {words[0].lower() + words[1:]}{NOT_IN if did and not settled else ''}") if x))


def sizes(said: str) -> tuple[tuple[float, float], ...]:
    """Each room's size and the size printed for it, m2, that a question of the reading sets side by side. In whatever words, they are the same fact (W1.471)."""
    return next((tuple((round(float(m["space"]), 2), round(float(m["print"]), 2)) for m in got) for x in SIZES if (got := list(x.finditer(said)))), ())


ABOUT_A_WALL = (                          # the questions of the reading that are about a wall: a yes to one of them settles it. Any other lists walls as what stands round a room
    r"runs out between the walls", r"rooms along .* are all (?:larger|smaller) than printed", r"a wall straight on one side and curved on the other", r"a wall with no line drawn on one side",
    r"strips of an outside wall side by side", r"a wall's trace stops at an opening", r"a wall line through an opening", r"a wall's end stops", r"a wall that was read and is not held", r"^Slightly uneven walls")


def spares_the_walls(d: Doubt, walls: Collection[str]) -> bool:
    """Whether a yes to a question of the reading, or to what a session saw, is no word on the walls it reaches. So for every wording but the short list: one that nobody thought of leaves
    a wall in doubt, and never settles it (W1.474). So too for one on the list that names none of the `walls` held: asked on a room, it reaches every wall of the floor."""
    return d.kind in ("reader", "looked") and not (set(d.about) & set(walls) and any(re.search(x, d.text, re.IGNORECASE) for x in ABOUT_A_WALL))


# it goes once the questions of the reading carry their kind (#335)
ABOUT_A_ROOM = (                          # the questions of the reading about a room's name or size: the walls they list stand round it
    r"a name is printed at \(", r"m2 between its walls and", r"is this text its space's name", r"not this space's own",
    r"gives more area than the space has", r"code reads these as rooms' names", r"no wall is held between them",
    r"beside the room's name", r"the name prints", r"is held as one space",
    r"a glass screen: no room is named", r"^outline [\d.]+ m2, the sheet gives", r"is there a second space in it")


def on_the_outside(d: Doubt, walls: Mapping[str, Wall]) -> bool:
    """Whether a doubt that can reach the outside walls is about one of them, and so stands on their lengths (W1.516). One that names walls: if one of
    them is held as outside. One that names none is let off only where its words, or the rooms it names, say that it is about a room.
    Once a person said that something is wrong there, the walls it names count as named."""
    if d.kind == "reader" and not d.is_kept and any(re.search(x, d.text, re.IGNORECASE) for x in ABOUT_A_ROOM):
        return False
    if on := [walls[i] for i in d.about if i in walls]:
        return any(w.external for w in on)
    return d.kind != "reader" or not d.about or any(re.search(x, d.text, re.IGNORECASE) for x in ABOUT_A_WALL)


def text(kind: str, *words: object) -> str:
    return KINDS[kind].text.format(*(words or ("",)))


def missing_m2(cause: str) -> float | None:
    """How many m2 a saved question of the reading says are in no room. The reading keeps it as a sentence, so it is taken here, where the doubt is made."""
    find = next(find for find, kind in READER if kind == "space")
    return float(m[1]) if of_reader(cause)[0] == "space" and (m := find.search(cause)) else None


def of_reader(cause: str) -> tuple[str | None, str]:
    """A saved question of the reading: its kind, and its words. None: one we ask ourselves."""
    kind, m = next((kind, m) for find, kind in READER if (m := find.search(cause)))
    return kind, text(kind, f"{float(m[1]):.1f}") if kind == "space" else cause[0].upper() + cause[1:] if kind in ("reader", "no_effect", None) else text(kind)


__all__ = ["ABOUT_A_ROOM", "ABOUT_A_WALL", "NOT_IN", "ANY_WALL", "AREAS", "A_DOOR", "DOORS", "DOORWAY", "ESTIMATOR", "FLOOR", "INSIDE_DOOR", "KINDS", "ONE_BY_ONE", "PERIMETER", "PLAN", "ROOM", "SAYS_THE_STAIR", "SHARED_ROUND", "SHARED_WALL", "ROOM_WALLS", "US", "WALLS", "WINDOW", "Doubt", "as_data", "missing_m2", "of_reader", "on_the_outside", "spares_the_walls", "sizes", "text", "told"]
