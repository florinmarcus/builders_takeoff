"""What the run says of old and new walls, by the old plans and by what a person said: at the second stop and on the draft's first sheet
(W1.529, W1.592; design: architecture/design/bim-model-old-walls.md, "In the run and the draft")."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from bim.draft.takeoff import Draft
from bim.joblist import lines as li
from bim.joblist.old_walls import SAME, OldWalls
from bim.joblist.wall_types import SCREEN, STANDS
from bim.run.job import NOT_APART, Job

COLOURS = {"stands": "brown", "new": "orange", "not clear": "purple"}
WALLS_APART = "Old and new are told apart for the lengths of some walls alone, as said below: every number still counts all of it as new work."
ALL_NEW = "All its walls are counted as new work."
THEIRS = ALL_NEW.replace("its", "their")   # of several floors
TILL_SAID = "As long as nobody says more, all its walls are counted as new work."              # at the stop, before anybody answered


@dataclass(frozen=True)
class Walls:
    """The metres of walls that the draft has of one floor, by what a person said of them: of inside walls, those that stand, those that are glazed screen,
    those given a type, those nobody spoke of; and the outside walls."""
    stands: float = 0.0
    screen: float = 0.0
    typed: float = 0.0
    open: float = 0.0
    outside: float = 0.0


def of_walls(lines: Iterable[li.Line]) -> dict[str, Walls]:
    """By floor, out of the draft's own lines. Who says that a wall stands need feed nothing here: its line is `made` of `STANDS`."""
    out: dict[str, dict[str, float]] = {}
    for x in lines:
        if x.item not in (li.INSIDE_WALL, li.OUTSIDE_WALL, li.PARTED[li.OUTSIDE_WALL]):
            continue
        what = {STANDS: "stands", SCREEN: "screen"}.get(x.made, "typed" if x.typed else "open") if x.item == li.INSIDE_WALL else "outside"
        by = out.setdefault(x.storey, {})
        by[what] = by.get(what, 0.0) + x.quantity
    return {st: Walls(**by) for st, by in out.items()}


def of_draft(d: Draft) -> dict[str, Walls]:
    return of_walls(x.line for x in d.lines)


def _counted(w: Walls) -> str:
    """What of a floor's walls is counted as new. "All" only where nobody said that one stands. A glazed screen is new work, and only has no area."""
    screen = f"{w.screen:.2f} m of {{}}glazed screen, which has no area"
    if not w.stands:
        return f"{ALL_NEW} {screen.format('them is ')}." if w.screen else ALL_NEW
    new = [*([screen.format("")] if w.screen else []), *([f"{w.typed:.2f} m of inside walls that you gave a type"] if w.typed else []),
           *([f"{w.open:.2f} m of inside walls that nobody spoke of"] if w.open else []), *([f"its outside walls, {w.outside:.2f} m"] if w.outside else [])]
    return (f"By your answer {w.stands:.2f} m of its inside walls stand already: that is no new work. "
            f"{f'Counted as new work: {_and(new)}.' if new else 'No other wall is in this draft.'}")


def _sheet(x: OldWalls) -> str:
    return f"{x.source.drawing}, page {x.source.page}"


def asked(old: OldWalls | None) -> str:
    """What the second stop says besides; it asks nothing. Empty: no old plan was named."""
    if old is None:
        return ""
    if old.why_not:
        return f" Old and new walls could not be told apart on this floor by {_sheet(old)}: {old.why_not}. {TILL_SAID}"
    return (f" The walls are coloured by the old plan, {_sheet(old)}: {COLOURS['stands']} stands already, {COLOURS['new']} is new, "
            f"{COLOURS['not clear']} is not clear. Nothing has checked this but our code: if it looks wrong, say so."
            f"{f' CHECK: {SAME}.' if old.is_same else ''}")


def told(floors: Mapping[str, OldWalls | None]) -> list[str]:
    """The floors whose walls are told apart."""
    return [name for name, x in floors.items() if x and not x.why_not]


def of_job(floors: Mapping[str, OldWalls | None], some_said: bool = False, walls: Mapping[str, Walls] | None = None) -> str:
    """What the first sheet says of a job that is not all new, first of all. `some_said`: a person said what the work is on some floors or ceilings (W1.569).
    `walls`: as `of_walls` has them."""
    but = ["the inside walls that you said stand already"] if any(w.stands for w in (walls or {}).values()) else []
    but += ["the floors and ceilings whose work you named"] if some_said else []
    if not but:
        return WALLS_APART if told(floors) else NOT_APART
    if told(floors):
        return f"{WALLS_APART[:-1]}, but for {_and(but)}, as said below by floor."
    return f"Old and new are told apart only where you said so: {_and(but)}, as said below by floor. Every other number counts all of it as new work."


def notes(job: Job | None, floors: Mapping[str, OldWalls | None], walls: Mapping[str, Walls] | None = None, some_said: bool = False) -> list[str]:
    """For the first sheet. `floors`: each that was read, with its old plan. On a job that is not all new, or where any floor has an old plan, every floor
    that was not told apart is named with its reason, whoever named which pages; and one that a person told apart, with what they said (W1.592).
    `walls`, `some_said`: as `of_job`."""
    of = {name: (walls or {}).get(name, Walls()) for name in floors}
    out = [f"OLD AND NEW WALLS COULD NOT BE TOLD APART{' BY THE OLD PLAN' * bool(of[name].stands)}: {name}. {x.why_not[0].upper()}{x.why_not[1:]}, "
           f"by the old plan {_sheet(x)}. {_counted(of[name])}" for name, x in floors.items() if x and x.why_not]
    none = [name for name, x in floors.items() if x is None]
    if none and (len(none) < len(floors) or job and not job.is_all_new):
        silent = [name for name in none if _counted(of[name]) == ALL_NEW]
        out += [f"OLD AND NEW WALLS WERE NOT TOLD APART: {_and(silent)}. {_no_plan(silent)} {ALL_NEW if len(silent) == 1 else THEIRS}"] if silent else []
        out += [f"{'OLD AND NEW INSIDE WALLS ARE TOLD APART BY YOUR ANSWER ALONE' if of[name].stands else 'OLD AND NEW WALLS WERE NOT TOLD APART'}: {name}. "
                f"{_no_plan([name])} {_counted(of[name])}" for name in none if name not in silent]
    out += [f"CHECK the old plan of {name}, {_sheet(x)}: {SAME}." for name, x in floors.items() if x and x.is_same]
    if apart := told(floors):
        by_it = some_said or any(w.stands for w in of.values())
        out.append(f"Old and new walls are told apart by the old plan on {_and(apart)}: under each length of walls stands how much of it "
                   "stands already, is new, or is not clear. Our code laid the two plans on each other, and nobody has checked it. "
                   f"{'By it floors' if by_it else 'Floors'}, ceilings, doors and areas are not told apart.")
        out += [f"On {name} you said besides that {of[name].stands:.2f} m of its inside walls stand already: your word holds."
                for name in apart if of[name].stands]
    return out


def _no_plan(names: Sequence[str]) -> str:
    """Of these floors: pages of the old house may well be named for the job, only to compare."""
    return f"No old plan was named for {'this floor' if len(names) == 1 else 'these floors'}."


def _and(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


__all__ = ["COLOURS", "Walls", "asked", "notes", "of_draft", "of_job", "of_walls"]
