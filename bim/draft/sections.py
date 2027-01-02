"""Our items to NRM 2 work sections (design: architecture/design/draft.md, "Which section"). By number, names in our own words; no text of the standard.

The one source is architecture/design/measuring.md, "What we measure". Where it leaves a choice that hangs on something nobody read, the item has no
section here, only the choices.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from bim.bimmodel.type_said import FRAMED, MASONRY
from bim.joblist import lines as li
from bim.joblist.wall_types import SCREEN, STANDS

TOGETHER = 0                              # no section: what a total adds up stands in several
NAMES = {TOGETHER: "The new inside walls together", 14: "Brick, block and stone walls", 20: "Partitions, linings and boards", 22: "Timber trim", 23: "Windows and roof lights", 24: "Doors", 28: "Finishes to floors, walls and ceilings",
         29: "Painting and decorating", 30: "Hung ceilings"}


@dataclass(frozen=True)
class Place:
    """Where an item goes in the draft."""
    title: str                            # what its lines are called
    section: int | None = None            # None: not settled
    note: str = ""                        # settled: what else to know; not settled: which sections it may be, and what decides
    says: str = ""                        # on each of its lines and totals, and once on the first sheet: what it is not to be used for


MADE_OF = "14 if it is brick or block, 20 if it is a framed partition: what each wall is made of was not read."
OUTSIDE = "14 if it is brick or block: what the outside wall is made of was not read."
SHARED = "14 if it is brick or block: what it is made of was not read. Who pays for a shared wall is for you to say."
SAME_WALLS = " Two lines measure the same walls, one with the openings left in and one less them: use one of the two."
# a framed wall is one item with its boards, and this area holds both faces of each inside wall (W1.538)
BOARDS = ("For finishes, such as skim, paint or tiles. By the standard (NRM 2, 20) the boards of a framed inside wall go with that wall: "
          "do not count them here again.")
PART = "A part of \"walls of the room, area to finish\", and in that area too: do not add the two."
OF_ALL = "Every type together. Its lines stand below, each in its own section or with none settled: do not add it to them."
ITEMS = {                                 # in the order they stand inside a section
    li.NEW_LENGTH: Place("New inside walls, length", TOGETHER, OF_ALL),
    li.NEW_GROSS: Place("New inside walls, area of one side, openings left in", TOGETHER, OF_ALL + SAME_WALLS),
    li.NEW_NET: Place("New inside walls, area of one side, less the openings whose size was read", TOGETHER, OF_ALL + SAME_WALLS),
    li.WINDOW: Place("Window", 23, "Looked for once. Sills and lintels are not read."),
    li.INSIDE_DOOR: Place("Inside door", 24),
    li.OUTSIDE_DOOR: Place("Outside door", 24),
    li.FLOOR: Place("Floor, area to finish", 28, "Which finish was not read."),
    li.DOORWAY: Place("Floor in the doorways, area to finish", 28, "Under the inside doors; in no room's floor and in no total above. Which finish was not read."),
    li.ROOM_WALLS: Place("Walls of the room, area to finish, less the doors whose size was read", 28,
                         "Which finish was not read. Paint on the same area is section 29.", BOARDS),
    li.LINING: Place("Inside face of the outside walls, to be lined where boards go on it, less the doors whose size was read", None,
                     "20 where boards go on it, 28 where it is plastered wet: no sheet that we read says which.", PART),
    li.CEILING: Place("Ceiling, area", None, "28 for its finish, 20 for its boards, 30 if it is hung: how it is made was not read."),
    li.WALL_GROSS: Place("Inside walls, area of one side, openings left in", None, MADE_OF + SAME_WALLS),
    li.WALL_NET: Place("Inside walls, area of one side, less the openings whose size was read", None, MADE_OF + SAME_WALLS),
    li.INSIDE_WALL: Place("Inside walls, length", None, MADE_OF),
    li.OUTSIDE_WALL: Place("Outside walls, length along the middle", None, OUTSIDE),
    li.ROUND: Place("Outside walls, length round the outside", None, OUTSIDE),
    li.SHARED_WALL: Place("Wall shared with a neighbour, length along the middle", None, SHARED),
    li.SHARED_ROUND: Place("Wall shared with a neighbour, length round the outside", None, SHARED),
    li.PERIMETER: Place("Skirting, length, less the doors", None, "22 if it is timber, else 28: what it is made of was not read."),
}


FINISHED = {                              # a new finish on a floor or a ceiling that is there, by a person's word (W1.569): there is a finish and no boards
    li.FLOOR: Place("Floor, a new finish on what is there", 28, "By your answer. Which finish was not read."),
    li.CEILING: Place("Ceiling, a new finish on what is there", 28, "By your answer. Which finish was not read. Paint on the same area is section 29."),
}
NO_TYPE = {SCREEN: "20 as a partition, 23 as a window: how the screen is made was not read.", STANDS: "It stands already, by your answer: no new work."}
SAID = {FRAMED: 20, MASONRY: 14}          # what a person says an inside wall is made of settles its section (W1.546)


def place_of(item: str, made: str = "", is_finish: bool = False) -> Place:
    """Where an item goes. One the table does not know is never forced into a section: it says so. `made`: what its walls are made of, as a person said;
    `is_finish`: a new finish on what is there."""
    if is_finish:
        return FINISHED[item]
    x = ITEMS.get(item, Place(item, None, "Our table has no section for this item yet."))
    if made in NO_TYPE:
        return replace(x, note=NO_TYPE[made])
    return replace(x, section=SAID[made], note=f"What it is made of is by your answer: {made}.{x.note.removeprefix(MADE_OF)}") if made else x


__all__ = ["ITEMS", "NAMES", "TOGETHER", "Place", "place_of"]
