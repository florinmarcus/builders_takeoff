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
    """How a number was found (design: bim-model.md). `assumed` and `missing` need a question id."""
    DIMENSIONED = "dimensioned"   # printed on the drawing
    SCALED = "scaled"             # measured off the drawing at its scale
    CALCULATED = "calculated"     # worked out from other numbers
    SCHEDULE = "schedule"         # looked up in a schedule by mark
    INFERRED = "inferred"         # read from something else on the drawing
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


SPANS = ("storeys", "gable")   # why a wall may be taller than its storey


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
    height: Value | None = None           # the wall's own height, metres; None: its storey's
    spans: str | None = None              # "storeys" or "gable": the wall may be taller than its storey
    thickness: Value | None = None        # a thickness given apart from the faces (printed, or judged)
    thickness_judged: bool = False        # the AI judged the thickness: basis assumed, with a question
    foot_below: Value | None = None       # metres the wall's foot is below its storey's floor level; None: at it


OPENING_KINDS = ("window", "door")
OPENING_SHAPES = ("rectangle", "arched")


@dataclass(frozen=True)
class OpeningIn:
    """An opening in a wall (W1.216): a window or a door. Every number is a `Value`, metres. `offset` runs along the
    wall's axis from `Wall.start` to the opening's near edge; it is below 0 where the opening starts on a face that
    runs past the axis at an outside corner (W1.219). `sill` is the opening's foot above its storey's floor level
    (0 for a door at floor level; below 0 for a door that stands below the floor, in a wall whose foot is below it).
    `shape` `arched`: `width` and `height` are the rectangle to the crown of the arch, held with
    `shape_question`."""
    wall: str                             # the id of the wall it sits in (W1 ...)
    kind: str                             # "window" or "door"
    offset: Value
    sill: Value
    width: Value
    height: Value
    source: Source
    size_judged: bool = False             # the AI judged the size from a picture: width and height assumed
    shape: str = "rectangle"              # "rectangle" or "arched"
    shape_question: str | None = None     # the question an arched head raises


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
    height: Value | None = None           # the wall's own height; None: its storey's (quantities.wall_height)
    spans: str | None = None
    thickness_value: Value | None = None  # the given thickness, else the measured one with the faces' basis
    foot_below: Value | None = None       # metres its foot is below its storey's floor level; None: at it (W1.219)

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
