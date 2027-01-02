"""One question that the second stop asks of a floor beside its scale and outline: a record of plain functions (W1.559; design:
architecture/design/run-questions.md, "To add a question"). The list of them is `floor_questions.py`; each stands in a file of its own."""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from bim.bimmodel import BimModel
from bim.joblist.held import Held, Reading
from bim.joblist.lines import Line

Said = Any                                # what a person said, as the question's own file reads it: a frozen record


@dataclass(frozen=True)
class AtFloor:
    """What a question may ask about beside the floor itself. `first`: the answer of the first stop; `before`: each floor looked at before this one, with what
    was said there by the key of each question that was asked; None: nobody has said anything of it. `all_new`: no old house is altered here, or nobody
    said what the job is."""
    floor: str
    not_yours: Collection[str] = ()
    first: Mapping = field(default_factory=dict)
    before: Sequence[tuple[str, Mapping[str, Said | None]]] = ()
    all_new: bool = True


@dataclass(frozen=True)
class FloorQuestion:
    """`key`: its word in the answer file, and by it the run keeps the answer. `holds`: the names under which the question file has what it is about;
    what is not asked is not on the picture either."""
    key: str
    holds: tuple[str, ...]
    seen: Callable[[Held, str], dict]                         # of a floor as held: what the question will need, by those names
    asked: Callable[[Mapping, AtFloor], dict]                 # of what was seen: what the question file holds for it; empty: it is not asked here
    words: Callable[[dict, AtFloor], str]                     # the sentence for the person
    how: str                                                  # for the one who writes the answer file, never read out to a person
    taken: Callable[[Mapping, dict, AtFloor], Said | None]    # the answer; None: none was given. One that cannot be is refused
    typed: Callable[[Mapping, Said | None, dict], str]        # for the draft's first sheet: what was typed
    into_reading: Callable[[Reading, Said], Reading] | None = None                                    # where the list stands on it, and
    read: Callable[[dict], Said] | None = None                # the answer as `house.json` has it, back into its record
    is_first: bool = False                                    # its words come before the scale and the outline
    onto_lines: Callable[[list[Line], str, BimModel, Said], list[Line]] | None = None                 # where it only changes finished lines of that floor


__all__ = ["AtFloor", "FloorQuestion", "Said"]
