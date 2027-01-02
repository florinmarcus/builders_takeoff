"""The list of a job to a draft take-off (design: architecture/design/draft.md). Plain code, no files: it groups and words, and works out no number."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from bim import faults
from bim.bimmodel import Basis
from bim.draft.causes import (
    Cause,
    asked_as,
    causes,
    key,
    moving,
    naming,
    short,
    together,
)
from bim.draft.sections import ITEMS, NAMES, TOGETHER, Place, place_of
from bim.joblist import lines as li
from bim.joblist.doubts import Doubt
from bim.joblist.needs import NotMeasured
from bim.joblist.old_walls import CLEAR_M

IN_DOUBT, WAITS, BY_EYE, SAID, NO_DOUBT = "In doubt", "Waits for an answer", "Read by eye", "By your answer", "No doubt found"
MONEY = (                                 # what the list does not hold, biggest first (architecture/results/money.md, "Whole jobs"); shares there, not here
    "Walls of the rooms, area (plaster, tiling, paint)", "Finishes: floors, walls, ceilings, decoration", "Inside walls, area", "Inside walls, length", "Floor area", "Ceiling area", "Inside doors",
    "Roof: covering, timbers, gutters, downpipes", "Drains and waste pipes, above and below ground", "Outside works: paths, drives, fences, gates, garden",
    "Taking down, clearing, scaffold, site set-up, waste", "Heating, hot and cold water, gas, electrics, ventilation, alarms", "Insulation, screeds, membranes, boarding",
    "Dry lining extras: casings round beams and columns, angles and corner beads, edge trims, free ends, special junctions",
    "Foundations, ground floor build-up, digging",
    "Windows: count, size, sills, lintels", "Outside doors", "Storey heights, and the area of the outside walls (brick, block, cladding)", "Outside walls, length",
    "Outside walls, length round the outside face", "Kitchen, bathroom and other fittings; built-in cupboards", "Structure: beams, lintels, floor joists, posts",
    "Stairs, balustrades, lift", "Door frames, linings, architraves, ironmongery and lintels", "Chimney, fireplace, bay roofs, boxings and other built-out parts", "Skirting length")


class NoSource(faults.Refused, ValueError):
    """A line that does not say where its number comes from: it cannot be written."""


SOME_FLOORS = "Floors measured"           # a total of the house that lacks a floor is called so, whatever the reason (W1.579)


@dataclass(frozen=True)
class DraftLine:
    """One line of the draft. It holds the list's own line, so its number and unit are the list's."""
    ref: str
    line: li.Line
    description: str
    how: str = ""                         # how it was measured, as one sentence
    words: tuple[str, ...] = ()           # what is in doubt, in few words, each with the number of its question
    reason: str = ""                      # of `Draft.aside`: why it is not in the draft

    @property
    def storey(self) -> str:
        """As a person reads it: what lacks a floor is no whole house. The line itself keeps the list's word, which is its key."""
        return SOME_FLOORS if self.line.storey == li.HOUSE and self.line.without else self.line.storey

    @property
    def is_total(self) -> bool:
        return self.line.what == li.TOTAL

    @property
    def sheets(self) -> tuple[str, ...]:
        """Each sheet and page it was read from; one read by eye says what was seen."""
        return tuple(dict.fromkeys(f"{s.drawing}, page {s.page}" + (f" ({s.how})" if s.how.startswith("read by eye") else "") for s in self.line.sources))

    @property
    def of_it(self) -> tuple[tuple[str, float, str], ...]:
        """Of a length of walls, by its old plan: what stands, is new or is not clear, each with its metres and the old plan's sheet."""
        if not (x := self.line.of_it):
            return ()
        sheet = f"{x.source.drawing}, page {x.source.page}"
        return tuple((what, n, sheet) for what, n in (("stands already", x.stands), ("new", x.new), ("not clear whether it stands", x.unclear)) if n >= CLEAR_M)

    @property
    def state(self) -> str:
        x = self.line
        if x.basis is Basis.ASSUMED:
            return IN_DOUBT
        return WAITS if x.waits else {Basis.BY_EYE: BY_EYE, Basis.SAID: SAID}.get(x.basis, NO_DOUBT)


@dataclass(frozen=True)
class Gap(NotMeasured):
    """One entry of "not measured", with the open doubts that stand beside it."""
    ref: str = ""
    doubts: tuple[Doubt, ...] = ()
    words: tuple[str, ...] = ()           # as a line's


REF = {None: "X", TOGETHER: "T"}          # how a ref begins where there is no section


@dataclass(frozen=True)
class Group:
    """The lines of one work section, or of the items with none settled."""
    section: int | None
    lines: tuple[DraftLine, ...]

    @property
    def title(self) -> str:
        if self.section == TOGETHER:
            return NAMES[TOGETHER]
        return "Section not settled" if self.section is None else f"NRM 2 section {self.section}: {NAMES[self.section]}"

    @property
    def items(self) -> tuple[tuple[Place, tuple[DraftLine, ...]], ...]:
        """Its lines, item by item."""
        of: dict[tuple[str, str, bool], list[DraftLine]] = {}
        for x in self.lines:
            of.setdefault((x.line.item, x.line.made, x.line.is_finish), []).append(x)
        return tuple((place_of(*k), tuple(its)) for k, its in of.items())


@dataclass(frozen=True)
class Reply:
    """One answer of a person, and what became of it."""
    name: str                             # A1: as the lines name it
    about: str                            # the question, or what it was about
    said: str
    did: str
    storeys: tuple[str, ...]
    refs: tuple[str, ...]
    doubts: tuple[Doubt, ...] = ()        # as a question's


@dataclass(frozen=True)
class Draft:
    groups: tuple[Group, ...]
    not_measured: tuple[Gap, ...]
    causes: tuple[Cause, ...]             # every open question once, the one with most hanging on it first
    replies: tuple[Reply, ...] = ()       # every answer once: first those only written down, whose lines stay in doubt
    aside: tuple[DraftLine, ...] = ()                         # what a person said is not in it, each with its reason: on a sheet of its own
    on_picture: Mapping[tuple[str, str], str] = field(default_factory=dict)          # by storey and room: its number on the picture (W1.587)

    @property
    def lines(self) -> tuple[DraftLine, ...]:
        return tuple(x for g in self.groups for x in g.lines)


def draft(lines: Sequence[li.Line], not_measured: Iterable[NotMeasured], doubts: Iterable[Doubt] = ()) -> Draft:
    """The draft take-off of a list. `doubts`: all the job has. Each open doubt, of the job or of a line, has one question; and a line of the draft, or the entry a line that
    came to nothing became, names it, or else the question says that it stands on none: no doubt is lost."""
    for x in lines:
        _check(x)
    order = list(ITEMS)
    kept = sorted((x for x in lines if not _nothing(x)), key=lambda x: order.index(x.item) if x.item in order else len(order))       # a stable sort: storeys stay in the list's order
    by: dict[int | None, list[li.Line]] = {}
    for x in kept:
        by.setdefault(place_of(x.item, x.made, x.is_finish).section, []).append(x)
    of = {n: [DraftLine(f"{REF.get(n, n)}.{k}", x, _description(x)) for k, x in enumerate(by[n], 1)] for n in sorted(by, key=lambda n: (n is None, n))}
    all_ = list(dict.fromkeys((*doubts, *(d for x in lines for d in (*x.doubts, *x.own)))))
    every = [d for d in all_ if not d.settled]
    missing = list(not_measured)
    entries = sorted((*(_no_quantity(x) for x in lines if _nothing(x)), *(_gap(x, every) for x in missing)), key=_money)
    entries = [replace(x, ref=f"N.{n}") for n, x in enumerate(entries, 1)]
    drawn = [(x.ref, x.line) for g in of.values() for x in g]
    told = {d for _, x in drawn for d in (x.own if x.what == li.TOTAL else x.doubts)} | {d for x in entries for d in x.doubts}
    found = causes(drawn, [(x.ref, x.doubts) for x in entries], [d for d in every if d not in told])
    asks = {d.waits: found[key(d)].name for d in every if d.waits is not None}
    by_hand = {key(d) for d in every if d.waits is not None}
    found = {k: c if k in by_hand else replace(c, text=_by_name(c.text, asks)) for k, c in found.items()}
    return Draft(tuple(Group(n, tuple(replace(x, how=_how(x.line, asks), words=_doubts(x.line, found)) for x in g)) for n, g in of.items()),
                 tuple(replace(x, why=_by_name(x.why, asks), words=tuple(_named(x.doubts, found))) for x in entries), tuple(c for c in found.values() if not c.answer),
                 _replies([c for c in found.values() if c.answer], [d for d in all_ if d.settled and d.did], drawn))


def aside(of: Mapping[str, Sequence[li.Line]]) -> tuple[DraftLine, ...]:
    """The lines that do not go into the draft, by their reason (W1.543, W1.571). Each says its doubts in few words and names no question, as none is asked
    for it."""
    out, order = [], list(ITEMS)
    for reason, lines in of.items():
        for x in sorted(lines, key=lambda x: order.index(x.item)):
            _check(x)
            its = [d for d in (*moving(x), *naming(x)) if x.what != li.TOTAL or d in x.own]
            words = (_sentence(together(dict.fromkeys(map(short, its)))),) if its else ()
            called = _description(x).replace("of the storey", "of these rooms")
            out.append(DraftLine(f"R.{len(out) + 1}", x, called, _sentence(ASKED_AS.sub(NOT_PUT, x.how)), words, reason))
    return tuple(out)


def _replies(kept: Sequence[Cause], settled: Iterable[Doubt], lines: Sequence[tuple[str, li.Line]]) -> tuple[Reply, ...]:
    """Every answer: those only written down, by the number the lines name them by; then those that closed their question. The same answer to the same question is one."""
    out = [Reply(c.name, c.text, c.answer, c.did, c.storeys, tuple(dict.fromkeys((*c.refs, *c.named))), c.doubts) for c in kept]
    of: dict[tuple[str, str, str], list[Doubt]] = {}
    for d in settled:
        of.setdefault((asked_as(d), d.answer, d.did), []).append(d)
    for n, ((about, said, did), here) in enumerate(of.items(), len(out) + 1):
        out.append(Reply(f"A{n}", about, said, did, tuple(dict.fromkeys(d.storey for d in here)), tuple(ref for ref, x in lines if set(here) & {*x.doubts, *x.own} and (x.what != li.TOTAL or set(here) & {*x.own})),
                         tuple(here)))
    return tuple(out)


def _sentence(words: str) -> str:
    x = words.strip().rstrip(".")
    return x[0].upper() + x[1:] + "."


ASKED_AS = re.compile(r"\b([Qq])uestion (\d+)\b")
NOT_PUT = "a question that is not asked here"


def _by_name(words: str, asks: Mapping[int, str]) -> str:
    """The list calls a question written for the job by its own number; the draft has one numbering. One already answered is no question of the draft."""
    return ASKED_AS.sub(lambda m: asks.get(int(m[2])) or f"{'an' if m[1] == 'q' else 'An'} earlier question ({m[2]})", words)


def _named(doubts: Iterable[Doubt], found: Mapping[str, Cause]) -> list[str]:
    """Each question of these doubts, by its number and its cases', with what each of them says in few words."""
    by: dict[str, dict[str, set[int]]] = {}
    for d in doubts:
        by.setdefault(key(d), {}).setdefault(short(d), set()).add(found[key(d)].cases.get(d, 0))
    return [f"{runs([f'{found[k].name}.{n}' if n else found[k].name for n in sorted(set().union(*by[k].values()))])}: {together(by[k])}.{_answered(found[k])}" for k in sorted(by, key=lambda k: found[k].order)]


def _answered(c: Cause) -> str:
    return f' You said: "{c.answer}". It is written down, and no number has it yet.' if c.answer else ""


def _doubts(x: li.Line, found: Mapping[str, Cause]) -> tuple[str, ...]:
    """What may change its number; then what is asked about it and cannot. A total says its own, and by number alone what reaches it from its lines."""
    own = [d for d in moving(x) if x.what != li.TOTAL or d in x.own]
    said = {key(d) for d in own}
    rest = [c.name for c in sorted((found[k] for k in {key(d) for d in moving(x)} - said), key=lambda c: c.order)]
    also = [d for d in naming(x) if key(d) not in {key(d) for d in moving(x)}]
    return (*_named(own, found), *([f"By the lines of its rooms or storeys: {runs(rest)}."] if rest else ()),
            *(["Changes no number here: " + " ".join(_named(also, found))] if also else ()))


def runs(refs: Sequence[str]) -> str:
    """Refs in the order given, those that follow on from one another as one run: "28.1 to 28.4, 28.7"."""
    out: list[list[str]] = []
    for ref in refs:
        if out and _next(out[-1][-1]) == ref:
            out[-1].append(ref)
        else:
            out.append([ref])
    return ", ".join(x[0] if len(x) == 1 else f"{x[0]}, {x[1]}" if len(x) == 2 else f"{x[0]} to {x[-1]}" for x in out)


def _next(ref: str) -> str:
    return re.sub(r"\d+$", lambda m: str(int(m[0]) + 1), ref)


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


def _how(x: li.Line, asks: Mapping[int, str]) -> str:
    """How it was measured, after what its lines are not to be used for."""
    how = f"{x.how}; {li.AT_LEAST}" if x.is_least else x.how
    return f"{place_of(x.item).says} {_sentence(_by_name(how, asks))}".strip()


def _description(x: li.Line) -> str:
    """What the line is called. Of walls it says how many of their doors are off: never "less its doors" where one is still in it (W1.518)."""
    title = place_of(x.item, is_finish=x.is_finish).title
    if x.item in (li.ROOM_WALLS, li.WALL_NET, li.NEW_NET):
        its, all_ = ("its", "doors") if x.item == li.ROOM_WALLS else ("their", "openings")
        of, off = sum(y.count for y in x.doors), sum(y.count for y in x.doors if y.is_off)
        doors = f"{of} {'opening' if any(y.is_way for y in x.doors) else 'door'}{'s' if of > 1 else ''}"
        less = f"less {its} {all_}" if not x.still_in else f"less {off} of {its} {doors}" if off else f"with {its} {doors} still in it"
        title = title.partition("less the ")[0] + less
    if x.what == li.TOTAL:
        less = f", without {' and '.join(x.without)}" if x.without else ""
        house = SOME_FLOORS.lower() if x.without else "house" if x.of_part else "whole house"
        return f"{title}: total of {'your part of ' if x.of_part else ''}the {house if x.storey == li.HOUSE else 'storey'}{less}"
    return f"{title}{'' if x.what == 'all' else f': {x.what}'}{' (listed apart, in no total)' if x.apart else ''}"


def _no_quantity(x: li.Line) -> Gap:
    """The entry a line that came to nothing becomes, with every doubt that stood on the line."""
    return Gap(_description(x), x.storey, f"The list came to {x.quantity:.2f} {x.unit}, which is no quantity. {_sentence(x.how)}", "; ".join(DraftLine("", x, "").sheets),
               doubts=tuple(d for d in dict.fromkeys((*x.doubts, *x.own)) if not d.settled))


def _gap(x: NotMeasured, doubts: Iterable[Doubt]) -> Gap:
    """What the list does not hold. Where the reason is an open doubt's own words, the doubt stands there and its question says them."""
    said = tuple(d for d in doubts if d.text == x.why and x.storey in (None, d.storey))
    return Gap(x.name, x.storey, "" if said else x.why, x.where, doubts=said)


def _money(x: NotMeasured) -> int:
    """Its place by money. What is named room by room comes after the whole kinds of work."""
    return MONEY.index(x.name) if x.name in MONEY else len(MONEY)


__all__ = ["BY_EYE", "IN_DOUBT", "MONEY", "NO_DOUBT", "SAID", "WAITS", "Draft", "DraftLine", "Gap", "Group", "NoSource", "Reply", "aside", "draft", "runs"]
