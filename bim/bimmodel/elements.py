"""What goes into the BIM model and what comes back (design: architecture/design/bim-model.md).

Geometry in metres on the storey's plan: x east, y north, the storey's own origin. Storeys that close together (one
floor, several parts of the building) share one origin and axes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

Pt = tuple[float, float]
Line = tuple[Pt, Pt]


@dataclass(frozen=True)
class Source:
    drawing: str             # the drawing's number or name
    page: int                # 1-based
    how: str                 # how it was measured, in words


class Basis(str, Enum):
    """How a number was found (design: bim-model.md). `assumed` and `missing` need a question id, `said` the id of an answered one."""
    DIMENSIONED = "dimensioned"   # printed on the drawing
    SCALED = "scaled"             # measured off the drawing at its scale
    CALCULATED = "calculated"     # worked out from other numbers
    SCHEDULE = "schedule"         # looked up in a schedule by mark
    INFERRED = "inferred"         # read from something else on the drawing
    BY_EYE = "read by eye"        # a look at a sheet, which the source names: no code measured it
    SAID = "said by the estimator"   # the answer to a question the BIM model holds: on no drawing
    ASSUMED = "assumed"           # a guess, marked as one
    MISSING = "missing"           # not on the drawings: no number


UNANSWERED = (Basis.ASSUMED, Basis.MISSING)


@dataclass(frozen=True)
class Value:
    """One number with its basis; `question` is the id of the question an assumed or missing number raises."""
    number: float | None
    basis: Basis
    question: str | None = None


@dataclass(frozen=True)
class Question:
    """One question per cause and storey, listing the elements (or drawing reader candidates) it covers."""
    id: str
    cause: str
    storey: str
    elements: tuple[str, ...]
    answer: str | None = None             # what the estimator said; None: open. Never who said it


@dataclass(frozen=True)
class Told:
    """Where a word held (not a number) comes from, when it is not from the element's own source."""
    basis: Basis
    source: Source
    question: str | None = None


@dataclass(frozen=True)
class StoreyIn:
    """A storey of the building (W1.207): added before any wall on it. `floor_level` is metres above the job's
    datum; `height` is floor to floor, metres. Each a `Value`: a number not read is missing, with a question.
    `part` names the part of the building the storey belongs to (main block, wing; W1.211): each part has its own
    stack of storeys. None is the one unnamed part, a building read as a whole."""
    name: str
    floor_level: Value
    height: Value
    source: Source
    part: str | None = None


TYPE_USES = ("partition", "lining")
FRAMES = ("metal stud", "timber stud", "twin frame", "shaft wall", "block or brick", "glazed", "board on wall",
          "not said")


@dataclass(frozen=True)
class WallTypeIn:
    """One row of the drawing's wall legend or type schedule (W1.228; bim-model-inside.md). `mark` is as printed; a
    row with no mark gets one from code ("row 1"). `thickness` is overall, boards included, or none."""
    mark: str
    use: str                              # "partition" or "lining"
    frame: str                            # one of FRAMES
    source: Source
    thickness: Value | None = None


@dataclass(frozen=True)
class WallType:
    """An accepted wall type: the row offered and its id."""
    id: str
    mark: str
    use: str
    frame: str
    source: Source
    thickness: Value | None = None


SPANS = ("storeys", "gable")   # why a wall may be taller than its storey
STATUSES = ("new", "existing")   # a wall to be removed is not held (bim-model-inside.md)


@dataclass(frozen=True)
class WallIn:
    """A wall as a drawing reader sees it: its two face lines. The face points are one measurement: `basis` (and
    `question`, when assumed) covers all eight coordinates."""
    storey: str
    face_a: Line
    face_b: Line
    external: bool
    source: Source
    basis: Basis
    printed_length: Value | None = None   # the printed dimension of its axis, metres
    question: str | None = None
    height: Value | None = None           # the wall's own height, metres; None: its storey's (outside walls only)
    spans: str | None = None              # "storeys" or "gable": the wall may be taller than its storey
    thickness: Value | None = None        # a thickness given apart from the faces (printed, or judged)
    thickness_judged: bool = False        # the AI judged the thickness: basis assumed, with a question
    foot_below: Value | None = None       # metres the wall's foot is below its storey's floor level; None: at it
    type: str | None = None               # the id of its wall type (T1 ...); None: not said
    type_question: str | None = None      # the question a new inside wall with no type raises
    status: str | None = None             # "new" or "existing"; None: not said
    status_question: str | None = None    # the question an inside wall with no status raises
    own_wall: bool = False                # it runs close beside another wall, was looked at twice and is no lining
    grid_step: float | None = None        # the step of the grid its sheet's lines are drawn on, metres; None: not measured (W1.354)


OPENING_KINDS = ("window", "door", "opening")   # opening: a hole with no door and no window in it
OPENING_SHAPES = ("rectangle", "arched")
LEAVES = ("single", "pair", "sliding", "not said")


@dataclass(frozen=True)
class LeafSize:
    """The size of a door's leaf (W1.254), metres; for a pair, both leaves together. Not the hole it hangs in."""
    width: Value
    height: Value


@dataclass(frozen=True)
class OpeningIn:
    """An opening in a wall (W1.216): a window, a door, or a hole with neither. Every number is a `Value`, metres. `offset` runs along the
    wall's axis from `Wall.start` to the opening's near edge; it is below 0 where the opening starts on a face that
    runs past the axis at an outside corner (W1.219). `sill` is the opening's foot above its storey's floor level
    (0 for a door at floor level; below 0 for a door that stands below the floor, in a wall whose foot is below it).
    `shape` `arched`: `width` and `height` are the rectangle to the crown of the arch, held with
    `shape_question`. `width` and `height` are the hole in the wall; a door's own size is `leaf_size` (W1.254)."""
    wall: str                             # the id of the wall it sits in (W1 ...)
    kind: str                             # one of OPENING_KINDS
    offset: Value
    sill: Value
    width: Value
    height: Value
    source: Source
    size_judged: bool = False             # the AI judged the size from a picture: width and height assumed
    shape: str = "rectangle"              # "rectangle" or "arched"
    shape_question: str | None = None     # the question an arched head raises
    mark: str | None = None               # its tag as printed; None: no tag
    leaf: str = "not said"                # one of LEAVES; only a door has a leaf
    leaf_size: LeafSize | None = None     # None: not known
    fire: str = "not said"                # the rating as printed; "none": the drawing says it has none
    status: str | None = None             # "new" or "existing"; None: not said
    status_question: str | None = None    # the question an opening in an inside wall with no status raises


@dataclass(frozen=True)
class LoneDoorIn:
    """A door drawn where no wall is held (W1.377; bim-model.md, "A door that stands by itself"). `shut`: its leaf, or both of a pair, shut, as a
    line on the plan. `width` is always assumed, with the question whether there is a wall."""
    storey: str
    shut: Line
    width: Value
    source: Source
    leaf: str = "not said"                # one of LEAVES
    mark: str | None = None               # its tag as printed; None: no tag

    @property
    def middle(self) -> Pt:
        (ax, ay), (bx, by) = self.shut
        return (ax + bx) / 2, (ay + by) / 2


@dataclass(frozen=True)
class LoneDoor(LoneDoorIn):
    id: str = ""


EDGE_KINDS = ("wall", "lining", "end", "other", "open", "assumed")
CEILINGS = ("flat", "sloping or stepped", "none", "not said")     # none: a stair or a void, no floor and no ceiling


@dataclass(frozen=True)
class Edge:
    """One straight side of a room's outline and what is there (W1.232; bim-model-inside.md). `wall`: the face `a` or
    `b` of the wall `id`; `end`: the end of the wall `id`; `other`: a pier or column drawn, not held (`id`: its
    candidate id); `open`: rooms run into each other; `assumed`: a line code drew across a gap. `lining` waits for
    linings (not built): it is refused."""
    start: Pt
    end: Pt
    kind: str
    id: str | None = None
    face: str | None = None


@dataclass(frozen=True)
class RoomIn:
    """A room as code finds it between the walls held (W1.232). `loops`: the outline first, then one loop round
    anything standing free inside; none when no outline was found (then `outline_basis` is missing and the printed area
    is all that is known). `label_at`: every place a name of this room is printed, inside the outline; one name may be
    printed twice."""
    storey: str
    source: Source
    loops: tuple[tuple[Edge, ...], ...]
    outline_basis: Basis
    height: Value                                # floor to ceiling
    names: tuple[str, ...] = ()                  # none: not read; two or more: open plan
    label_at: tuple[Pt, ...] = ()
    names_question: str | None = None            # the question two names or none raise
    outline_question: str | None = None
    ceiling: str = "not said"                    # one of CEILINGS
    ceiling_told: Told | None = None             # what says so, when it is not the room's own source
    printed_area: Value | None = None            # m2, as printed by the name
    with_parts: tuple[str, ...] = ()             # the other parts' storeys on this floor, as in close_storey

    @property
    def storeys(self) -> tuple[str, ...]:
        return (self.storey, *self.with_parts)


@dataclass(frozen=True)
class DimensionString:
    """One printed overall dimension and the chain of parts printed beside it."""
    storey: str
    overall: Value
    chain: tuple[Value, ...]
    source: Source


@dataclass(frozen=True)
class Wall:
    """An accepted wall: its axis (ends at the faces' end midpoints) and steady thickness."""
    id: str
    storey: str
    start: Pt
    end: Pt
    thickness: float
    external: bool
    source: Source
    basis: Basis                     # of the face points, so of the axis and thickness
    printed_length: Value | None
    question: str | None = None
    face_a: Line | None = None            # the faces as measured, face_b run as face_a does
    face_b: Line | None = None
    height: Value | None = None           # the wall's own height; None: its storey's, outside walls only (quantities.wall_height)
    spans: str | None = None
    thickness_value: Value | None = None  # the given thickness, else the measured one with the faces' basis
    foot_below: Value | None = None       # metres its foot is below its storey's floor level; None: at it (W1.219)
    type: str | None = None               # its wall type's id, status and questions, as offered (W1.228)
    type_question: str | None = None
    status: str | None = None
    status_question: str | None = None
    own_wall: bool = False
    grid_step: float | None = None

    @property
    def length(self) -> float:
        return ((self.end[0] - self.start[0]) ** 2 + (self.end[1] - self.start[1]) ** 2) ** 0.5


@dataclass(frozen=True)
class Opening:
    """An accepted opening: what was offered, its id and its wall's storey."""
    id: str
    storey: str
    wall: str
    kind: str
    offset: Value
    sill: Value
    width: Value
    height: Value
    source: Source
    size_judged: bool = False
    shape: str = "rectangle"
    shape_question: str | None = None
    mark: str | None = None
    leaf: str = "not said"
    leaf_size: LeafSize | None = None
    fire: str = "not said"
    status: str | None = None
    status_question: str | None = None


@dataclass(frozen=True)
class Room(RoomIn):
    """An accepted room: what was offered, its id and the area inside its outline (none when it has no outline)."""
    id: str = ""
    outline_area: float | None = None

    @property
    def points(self) -> list[list[Pt]]:
        """The outline's corners, loop by loop."""
        return [[e.start for e in loop] for loop in self.loops]


@dataclass(frozen=True)
class Under:
    """What a hole in a floor opens below: the storey, and `shift`, what to add to a point on the hole's plan to get the same place on that
    storey's plan (each storey is drawn on its own origin)."""
    storey: str
    shift: Pt
    basis: Basis
    question: str | None = None


@dataclass(frozen=True)
class HoleIn:
    """A hole in a storey's floor (W1.272; bim-model-inside.md): a stairwell, a lift, a void. `outline`: its corners in order, on the plan of the
    storey whose floor it cuts. `under`: whose ceiling it opens; None: not known."""
    storey: str
    outline: tuple[Pt, ...]
    source: Source
    basis: Basis
    question: str | None = None
    under: Under | None = None


@dataclass(frozen=True)
class Hole(HoleIn):
    id: str = ""

    @property
    def below(self) -> list[Pt]:
        """The outline on the plan of the storey below; empty when that is not known."""
        return [(x + self.under.shift[0], y + self.under.shift[1]) for x, y in self.outline] if self.under else []


BEHIND = ("open air", "roof space", "not said")


@dataclass(frozen=True)
class BackingIn:
    """What is on the other side of a stretch of an outside wall (W1.408; roof-space.md). `start` and `end`: metres along the wall's axis. A wall
    with none is as before: nobody asked. It changes nothing of the wall itself, which shuts its floor either way."""
    wall: str
    start: float
    end: float
    behind: str                                  # one of BEHIND
    source: Source
    basis: Basis                                 # not said: missing, with its question
    question: str | None = None


@dataclass(frozen=True)
class Backing(BackingIn):
    id: str = ""


CEILING_HOLES = ("roof light",)


@dataclass(frozen=True)
class CeilingHoleIn:
    """A hole in a room's own ceiling that cuts no floor (W1.419; bim-model-inside.md, "A hole in a ceiling"): a roof light. `outline`: its corners in order, on the
    plan of the room's storey; where the ceiling slopes that is less than its true size, so it is assumed, with a question."""
    room: str
    outline: tuple[Pt, ...]
    source: Source
    basis: Basis
    question: str | None = None
    kind: str = "roof light"


@dataclass(frozen=True)
class CeilingHole(CeilingHoleIn):
    id: str = ""


@dataclass(frozen=True)
class Accepted:
    id: str
    accepted: bool = field(default=True, init=False)


@dataclass(frozen=True)
class Refused:
    rule: str                                  # a rule id from bim-model.md
    message: str                               # one plain sentence
    numbers: dict[str, float]
    nearby: tuple[str, ...]                    # ids within 1 m, nearest first, at most 5
    hint: str                                  # what to look at again
    accepted: bool = field(default=False, init=False)


Result = Accepted | Refused
