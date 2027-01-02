"""What stands beside the draft, handed on as one thing (W1.587, W1.588; design: architecture/design/draft.md, "The workbook")."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Beside:
    """`stops`: by floor, the folder of the second stop that the draft stands on, with its pictures. `pictures`: of each floor those of them that lie beside the
    workbook, that with its rooms' numbers first, as names from its folder. `unused`: the pages of the job that were not used, each with its file, its
    number and what it shows by its title."""
    stops: Mapping[str, Path] = field(default_factory=dict)
    pictures: Mapping[str, Sequence[str]] = field(default_factory=dict)
    unused: Sequence[tuple[str, int, str]] = ()


NOTHING = Beside()

__all__ = ["NOTHING", "Beside"]
