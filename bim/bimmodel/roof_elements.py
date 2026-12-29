"""What the BIM model holds of a roof (design: architecture/design/bim-model-roof.md, "What it holds")."""
from __future__ import annotations

from dataclasses import dataclass

from bim.bimmodel.elements import Basis, Pt, Source, Value

ROOF_PARTS = ("slope", "flat", "dormer", "chimney")
LEVEL_SIDES = ("ridge", "eaves", "top")
SHARED_SIDES = ("ridge", "hip", "valley")
SIDE_KINDS = ("ridge", "hip", "valley", "eaves", "verge", "top", "other")


@dataclass(frozen=True)
class RoofIn:
    """A roof (W1.330; bim-model-roof.md): its outline on plan, metres, one loop or more."""
    name: str
    outline: tuple[tuple[Pt, ...], ...]
    source: Source
    basis: Basis
    question: str | None = None


@dataclass(frozen=True)
class Roof(RoofIn):
    """An accepted roof. `closed_with`: the question it was closed with, when a doubt stayed."""
    closed: bool = False
    closed_with: str | None = None


@dataclass(frozen=True)
class RoofSide:
    """One straight side of a roof part on plan and what is there."""
    start: Pt
    end: Pt
    kind: str = "other"                          # one of SIDE_KINDS


@dataclass(frozen=True)
class RoofPartIn:
    """A slope, a flat part, or a dormer or chimney standing over them (W1.330; bim-model-roof.md). `basis` is of the outline."""
    roof: str
    kind: str                                    # one of ROOF_PARTS
    sides: tuple[RoofSide, ...]                  # in order, each from where the last one ends
    source: Source
    basis: Basis
    question: str | None = None
    pitch: Value | None = None                   # degrees; a slope only
    on: str | None = None                        # the id of the dormer it is on


@dataclass(frozen=True)
class RoofPart(RoofPartIn):
    id: str = ""

    @property
    def points(self) -> list[Pt]:
        return [s.start for s in self.sides]
