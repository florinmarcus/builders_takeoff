"""What follows the cut of the list into their work and the rest: the words of the totals, what is asked, what is not measured, and a floor that is not theirs
at all (W1.543; design: architecture/design/part-of-a-job.md). The cut itself is `scope.parted`, called in `listing.draft`."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from typing import Protocol

from bim.draft import takeoff as dr
from bim.joblist import doubts as db
from bim.joblist import lines as li
from bim.joblist import needs, scope
from bim.joblist.needs import NotMeasured

SOME_THERE = "That is of this draft: what is not in it has some, on the sheet 'Not in this draft'."
BEHIND = "Outside walls behind what is not of this home"
WHOLE = "of the whole floor, rooms that are not in this draft too"


def sheet(cut: scope.Cut) -> tuple[dr.DraftLine, ...]:
    """The sheet "Not in this draft"."""
    return dr.aside({why: [x for x in of if x.storey != li.HOUSE] for why, of in cut.aside.items()})


def floors(storeys: Sequence[str], cut: scope.Cut) -> list[str]:
    """Not a floor where no room is their work: that is no gap of their draft."""
    return [st for st in storeys if st not in cut.floors or not cut.floors[st].is_none]


class Floor(Protocol):
    """A floor of the job, as `listing.Storey`."""
    name: str
    is_theirs: bool


def not_read(storeys: Iterable[Floor]) -> list[str]:
    """The floors that are not their work at all."""
    return [s.name for s in storeys if not s.is_theirs]


def totals(cut: scope.Cut, left_out: Sequence[str] = ()) -> list[li.Line]:
    """Their lines. No total of a part passes for that of the whole house, or of the whole floor; and one without what is not of this home says so.
    `left_out`: the floors of `not_read`."""
    part = {st for st, p in cut.floors.items() if scope.NOT_YOURS in p.goes}
    less = {st for st, p in cut.floors.items() if scope.NOT_HOME in p.goes}
    part |= {li.HOUSE} if part or left_out else set()
    less |= {li.HOUSE} if less else set()
    gone = [*((st, True) for st in left_out), *((st, scope.NOT_YOURS in p.goes) for st, p in cut.floors.items() if p.is_none)]
    told = "".join(f"; the {st} is not in it: it is not {'your work' if is_work else 'of this home'}" for st, is_work in gone)

    def said(x: li.Line) -> li.Line:
        how = x.how + "; what is not of this home is not in it" * (x.storey in less) + told * (x.storey == li.HOUSE)
        return replace(x, of_part=x.storey in part, how=how)
    return [said(x) if x.what == li.TOTAL and x.storey in part | less else x for x in cut.theirs]


def asked(doubts: Sequence[db.Doubt], lines: Sequence[li.Line], cut: scope.Cut) -> list[db.Doubt]:
    """The doubts that are questions of this draft: not one that names nothing but what is not their work, where the sheet of that says it. One that may be
    about their part stays a question, though no line of theirs has it."""
    gone, mine = ({d for x in of for d in (*x.doubts, *x.own)} for of in (cut.rest, lines))
    return [d for d in doubts if d.settled or d in mine or d not in gone or d.storey not in cut.floors or not scope.is_the_rests(cut.floors[d.storey], d.about)]


def there_too(missing: Sequence[NotMeasured], rest: Sequence[li.Line], storeys: Collection[str]) -> list[NotMeasured]:
    """What their part has none of, as far as we could measure, while the rooms that are not theirs have some: that is said, and hides no gap of theirs."""
    has = {(n.name, x.storey) for x in rest for n in needs.NEEDS if x.item == n.met_by}
    return [replace(x, why=f"{x.why} {SOME_THERE}") if any((x.name, st) in has for st in ([x.storey] if x.storey else storeys)) else x for x in missing]


def behind(lines: Iterable[li.Line]) -> list[NotMeasured]:
    """Where a side is not of this home, the house's own wall may stand behind it, and nobody looked: that is missing, floor by floor (W1.571). `lines`: before
    the cut, where such metres are already marked."""
    why = ("You said that {:.2f} m of the outside walls are not of this home. The house's own wall may stand behind them. It was not looked for, so it is "
           "in no number.")
    return [NotMeasured(BEHIND, x.storey, why.format(x.quantity), needs.PLAN)
            for x in lines if x.aside == scope.NOT_HOME and x.item == li.OUTSIDE_WALL]


__all__ = ["BEHIND", "SOME_THERE", "WHOLE", "asked", "behind", "floors", "not_read", "sheet", "there_too", "totals"]
