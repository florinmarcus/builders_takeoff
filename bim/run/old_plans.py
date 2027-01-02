"""What the run says of the old plans of its floors: at the second stop and on the draft's first sheet (W1.529; design:
architecture/design/bim-model-old-walls.md, "In the run and the draft")."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from bim.joblist.old_walls import SAME, OldWalls
from bim.run.job import NOT_APART, Job

COLOURS = {"stands": "brown", "new": "orange", "not clear": "purple"}
WALLS_APART = "Old and new are told apart for the lengths of some walls alone, as said below: every number still counts all of it as new work."
ALL_NEW = "All its walls are counted as new work."


def _sheet(x: OldWalls) -> str:
    return f"{x.source.drawing}, page {x.source.page}"


def asked(old: OldWalls | None) -> str:
    """What the second stop says besides; it asks nothing. Empty: no old plan was named."""
    if old is None:
        return ""
    if old.why_not:
        return f" Old and new walls could not be told apart on this floor by {_sheet(old)}: {old.why_not}. {ALL_NEW}"
    return (f" The walls are coloured by the old plan, {_sheet(old)}: {COLOURS['stands']} stands already, {COLOURS['new']} is new, "
            f"{COLOURS['not clear']} is not clear. Nothing has checked this but our code: if it looks wrong, say so."
            f"{f' CHECK: {SAME}.' if old.is_same else ''}")


def told(floors: Mapping[str, OldWalls | None]) -> list[str]:
    """The floors whose walls are told apart."""
    return [name for name, x in floors.items() if x and not x.why_not]


def of_job(floors: Mapping[str, OldWalls | None], some_said: bool = False) -> str:
    """What the first sheet says of a job that is not all new, first of all. `some_said`: a person said what the work is on some floors or ceilings (W1.569)."""
    words = WALLS_APART if told(floors) else NOT_APART
    return f"{words[:-1]}, but for the floors and ceilings whose work you named, as said below by floor." if some_said else words


def notes(job: Job | None, floors: Mapping[str, OldWalls | None]) -> list[str]:
    """For the first sheet. `floors`: each that was read, with its old plan. On a job that is not all new, or where any floor has an old plan, every floor
    that was not told apart is named with its reason, whoever named which pages."""
    out = [f"OLD AND NEW WALLS COULD NOT BE TOLD APART: {name}. {x.why_not[0].upper()}{x.why_not[1:]}, by the old plan {_sheet(x)}. {ALL_NEW}"
           for name, x in floors.items() if x and x.why_not]
    none = [name for name, x in floors.items() if x is None]
    if none and (len(none) < len(floors) or job and not job.is_all_new):
        out.append(f"OLD AND NEW WALLS WERE NOT TOLD APART: {_and(none)}. No old plan was named. {ALL_NEW}")
    out += [f"CHECK the old plan of {name}, {_sheet(x)}: {SAME}." for name, x in floors.items() if x and x.is_same]
    if apart := told(floors):
        out.append(f"Old and new walls are told apart by the old plan on {_and(apart)}: under each length of walls stands how much of it "
                   "stands already, is new, or is not clear. Our code laid the two plans on each other, and nobody has checked it. "
                   "Floors, ceilings, doors and areas are not told apart.")
    return out


def _and(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


__all__ = ["COLOURS", "asked", "notes", "of_job"]
