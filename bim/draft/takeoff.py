"""The list of a job to a draft take-off (design: architecture/design/draft.md). Plain code, no files: it groups and words, and works out no number."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from bim.bimmodel import Basis
from bim.draft.sections import ITEMS, NAMES, Place, place_of
from bim.joblist import lines as li
from bim.joblist.doubts import KINDS, Doubt
from bim.joblist.needs import NotMeasured

IN_DOUBT, WAITS, BY_EYE, SAID, NO_DOUBT = "In doubt", "Waits for an answer", "Read by eye", "By your answer", "No doubt found"
MONEY = (                                 # what the list does not hold, biggest first (architecture/results/money.md, "Whole jobs"); shares there, not here
    "Walls of the rooms, area (plaster, tiling, paint)", "Finishes: floors, walls, ceilings, decoration", "Inside walls, area", "Inside walls, length", "Floor area", "Ceiling area", "Inside doors",
    "Roof: covering, timbers, gutters, downpipes", "Drains and waste pipes, above and below ground", "Outside works: paths, drives, fences, gates, garden",
    "Taking down, clearing, scaffold, site set-up, waste", "Heating, hot and cold water, gas, electrics, ventilation, alarms", "Insulation, screeds, membranes, boarding", "Foundations, ground floor build-up, digging",
    "Windows: count, size, sills, lintels", "Outside doors", "Storey heights, and the area of the outside walls (brick, block, cladding)", "Outside walls, length",
    "Outside walls, length round the outside face", "Kitchen, bathroom and other fittings; built-in cupboards", "Structure: beams, lintels, floor joists, posts",
    "Stairs, balustrades, lift", "Door frames, linings, architraves, ironmongery and lintels", "Chimney, fireplace, bay roofs, boxings and other built-out parts", "Skirting length")


class NoSource(ValueError):
    """A line that does not say where its number comes from: it cannot be written."""


@dataclass(frozen=True)
class DraftLine:
    """One line of the draft. It holds the list's own line, so its number and unit are the list's."""
    ref: str
    line: li.Line
    description: str

    @property
    def is_total(self) -> bool:
        return self.line.what == li.TOTAL

    @property
    def how(self) -> str:
        """How it was measured, as one sentence."""
        x = self.line.how.strip().rstrip(".")
        return x[0].upper() + x[1:] + "."

    @property
    def sheets(self) -> tuple[str, ...]:
        """Each sheet and page it was read from; one read by eye says what was seen."""
        return tuple(dict.fromkeys(f"{s.drawing}, page {s.page}" + (f" ({s.how})" if s.how.startswith("read by eye") else "") for s in self.line.sources))

    @property
    def state(self) -> str:
        x = self.line
        if x.basis is Basis.ASSUMED:
            return IN_DOUBT
        return WAITS if x.waits else {Basis.BY_EYE: BY_EYE, Basis.SAID: SAID}.get(x.basis, NO_DOUBT)

    @property
    def shown(self) -> tuple[Doubt, ...]:
        """The open doubts whose words stand on this line: all it carries, or a total's own."""
        return tuple(d for d in (self.line.own if self.is_total else self.line.doubts) if not d.settled)

    @property
    def doubts(self) -> tuple[str, ...]:
        """What may change its number. A total says its own, and that its rooms have theirs: those stand on their lines."""
        moving = {d for d in self.line.doubts if d.moves(self.line.item)}
        rest = "The doubts on the lines of its rooms or storeys reach it too.",
        return (*_words(d for d in self.shown if d.moves(self.line.item)), *(rest if moving - set(self.shown) else ()))

    @property
    def asked(self) -> tuple[str, ...]:
        """What is asked about it and cannot change its number. On a total: on its rooms' lines."""
        return _words(d for d in self.shown if not d.moves(self.line.item))


@dataclass(frozen=True)
class Group:
    """The lines of one work section, or of the items with none settled."""
    section: int | None
    lines: tuple[DraftLine, ...]

    @property
    def title(self) -> str:
        return "Section not settled" if self.section is None else f"NRM 2 section {self.section}: {NAMES[self.section]}"

    @property
    def items(self) -> tuple[tuple[Place, tuple[DraftLine, ...]], ...]:
        """Its lines, item by item."""
        return tuple((place_of(i), tuple(x for x in self.lines if x.line.item == i)) for i in dict.fromkeys(x.line.item for x in self.lines))


@dataclass(frozen=True)
class Draft:
    groups: tuple[Group, ...]
    not_measured: tuple[NotMeasured, ...]
    whole_job: tuple[Doubt, ...]          # what is open and stands nowhere above, such as which finishes there are

    @property
    def lines(self) -> tuple[DraftLine, ...]:
        return tuple(x for g in self.groups for x in g.lines)


def draft(lines: Sequence[li.Line], not_measured: Iterable[NotMeasured], doubts: Iterable[Doubt] = ()) -> Draft:
    """The draft take-off of a list. `doubts`: all the job has. Each open doubt, of the job or of a line, stands on a line of the draft, beside the entry a line
    that came to nothing became, or, when it stands on neither, with the whole job: none is lost."""
    for x in lines:
        _check(x)
    empty = [DraftLine('', x, _description(x)) for x in lines if _nothing(x)]
    order = list(ITEMS)
    kept = sorted((x for x in lines if not _nothing(x)), key=lambda x: order.index(x.item) if x.item in order else len(order))       # a stable sort: storeys stay in the list's order
    numbers = sorted({place_of(x.item).section for x in kept}, key=lambda n: (n is None, n))
    groups = tuple(Group(n, tuple(DraftLine(f"{n or 'X'}.{k}", x, _description(x)) for k, x in enumerate((x for x in kept if place_of(x.item).section == n), 1))) for n in numbers)
    told = {d for x in (*(x for g in groups for x in g.lines), *empty) for d in x.shown}
    every = dict.fromkeys((*doubts, *(d for x in lines for d in (*x.doubts, *x.own))))
    return Draft(groups, tuple(sorted((*map(_no_quantity, empty), *not_measured), key=_money)), tuple(d for d in every if d not in told and not d.settled))


def _nothing(x: li.Line) -> bool:
    """Its number would be printed as 0.00 or less: also what a sum of floats leaves of a wall that is all door, and a number that is no number."""
    return not round(x.quantity, 2) > 0


def _check(x: li.Line) -> None:
    """A line says where its number comes from and how it is known, or there is no draft."""
    named = f"{x.storey}, {x.item}, {x.what}"
    if not x.sources or any(not s.drawing.strip() or s.page < 1 for s in x.sources):
        raise NoSource(f"{named}: no drawing and page for its number")
    if not x.how.strip():
        raise NoSource(f"{named}: it does not say how it was measured")
    if x.basis is Basis.MISSING:
        raise NoSource(f"{named}: its number has no basis")


def _description(x: li.Line) -> str:
    title = place_of(x.item).title
    if x.what == li.TOTAL:
        return f"{title}: total of the {'whole house' if x.storey == li.HOUSE else 'storey'}"
    return f"{title}{'' if x.what == 'all' else f': {x.what}'}{' (listed apart, in no total)' if x.apart else ''}"


def _no_quantity(x: DraftLine) -> NotMeasured:
    """The entry a line that came to nothing becomes, with every doubt the line would have shown."""
    return NotMeasured(x.description, x.line.storey, "\n".join((f"The list came to {x.line.quantity:.2f} {x.line.unit}, which is no quantity. {x.how}", *x.doubts, *x.asked)), "; ".join(x.sheets))


def _money(x: NotMeasured) -> int:
    """Its place by money. What is named room by room comes after the whole kinds of work."""
    return MONEY.index(x.name) if x.name in MONEY else len(MONEY)


def _words(doubts: Iterable[Doubt]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(d.text for d in doubts))


def who(d: Doubt) -> str:
    """Who can settle a doubt."""
    return KINDS[d.asks].who


__all__ = ["BY_EYE", "IN_DOUBT", "MONEY", "NO_DOUBT", "SAID", "WAITS", "Draft", "DraftLine", "Group", "NoSource", "draft", "who"]
