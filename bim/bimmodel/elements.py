"""What goes into the BIM model and what comes back (design: architecture/design/bim-model.md).

Geometry in metres on the storey's plan: x east, y north, the storey's own origin.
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

    @property
    def length(self) -> float:
        return ((self.end[0] - self.start[0]) ** 2 + (self.end[1] - self.start[1]) ** 2) ** 0.5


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
