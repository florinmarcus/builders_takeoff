"""What goes into the BIM model and what comes back (design: architecture/design/bim-model.md).

Geometry in metres on the storey's plan: x east, y north, the storey's own origin.
"""
from __future__ import annotations

from dataclasses import dataclass, field

Pt = tuple[float, float]
Line = tuple[Pt, Pt]


@dataclass(frozen=True)
class Source:
    drawing: str             # the drawing's number or name
    page: int                # 1-based
    how: str                 # how it was measured, in words


@dataclass(frozen=True)
class WallIn:
    """A wall as a reader sees it: its two face lines."""
    storey: str
    face_a: Line
    face_b: Line
    external: bool
    source: Source
    printed_length: float | None = None   # the printed dimension of its axis, metres


@dataclass(frozen=True)
class DimensionString:
    """One printed overall dimension and the chain of parts printed beside it."""
    storey: str
    overall: float
    chain: tuple[float, ...]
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
    printed_length: float | None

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
