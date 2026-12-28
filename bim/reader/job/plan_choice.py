"""Which plan is measured for each floor, what is handed on, what is left out and why, and what has to be asked (drawing reader, a whole job, step 1).
Plain code, no AI, no file. Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from bim.reader.job.drawing_list import (
    CODE,
    LIST,
    MIXED,
    Drawing,
    Page,
    Question,
    area,
    nameless,
    one_a_cause,
    settled,
)
from bim.reader.job.page_view import Box, hull
from bim.reader.job.storeys import (
    STOREY_WORDS,
    STOREYS,
    WORDS,
    floor_of,
    height,
    number_of,
    storeys_in,
)
from bim.reader.job.title_block import within
from bim.reader.job.titles import KINDS, has, plain, strange

DETAIL = 25                     # a plan at 1:25, 1:20 or larger is a detail where the floor has another
LEAST_M2 = 10.0                 # no floor of a building is smaller
SMALL = 1 / 3                   # of the largest plan of the job: less is asked about
ROOMS = 2                       # a floor plan prints so many room names, or it is asked about
NEVER = 9
LEVEL_WORDS = 5                 # a level printed on a section has no more words
HANDED = ("section", "elevation", "schedule", "roof plan", "structure plan", "foundation plan", "detail")      # for the steps after this one
OTHER = ("site plan", "3d view", "other")                                                                      # no floor in them
FLAT = re.compile(r"^(?:flat|apartment|unit|type)\b")            # never the name of the only building there is
SHOWN = ("floor plan", "ceiling plan", "structure plan")                                                        # a storey in such a title: that floor is there


@dataclass(frozen=True)
class Plan:
    """The drawing a floor is measured from, and why this one."""
    storey: str
    building: str
    part: str
    drawing: str
    why: str
    others: tuple[str, ...] = ()
    ceiling: str = ""


@dataclass
class Choice:
    plans: list[Plan] = field(default_factory=list)
    handed_on: list[dict] = field(default_factory=list)                 # drawing, kind, storeys
    left_out: list[tuple[str, str]] = field(default_factory=list)      # drawing id, why
    questions: list[Question] = field(default_factory=list)

    def ends(self) -> dict[str, tuple[str, str]]:
        """Drawing id: its end in the ledger, the strongest one."""
        out = {i: ("left out", why) for i, why in self.left_out}
        out |= {i: ("asked", q.cause) for q in self.questions for i in q.about}
        out |= {h["drawing"]: ("handed on", h["kind"]) for h in self.handed_on}
        for p in self.plans:
            out |= {p.drawing: ("used", f"the plan of {_floor(p.storey, p.building, p.part)}")} | ({p.ceiling: ("used", f"the ceiling plan of {_floor(p.storey, p.building)}")} if p.ceiling else {})
        return out


def _floor(storey: str, house: str = "", part: str = "") -> str:
    return (storey if re.search(r"\d", storey) else f"the {storey} floor") + (f" of {house}" if house else "") + (f", part {part}" if part else "")


def _shows(d: Drawing) -> tuple:
    return d.said.kind, d.said.storeys, d.said.part, d.said.building.lower(), d.said.status


def _where(drawings: Iterable[Drawing]) -> dict:
    """The places and the ids a question is about."""
    ds = list(drawings)
    return {"where": tuple(dict.fromkeys((d.page, d.box) for d in ds)), "about": tuple(dict.fromkeys(d.id for d in ds))}


def choose(pages: Sequence[Page], dimensions: Mapping[str, int] | None = None) -> Choice:
    """One plan for each floor. `dimensions`: printed dimensions on a drawing, where they were counted."""
    pages, dims, out = settled(pages), dimensions or {}, Choice()
    byp = {p.id: p for p in pages}
    out.left_out += [(d.id, p.why) for p in pages if p.instead for d in p.drawings]
    drawings = [d for p in pages if not p.instead for d in p.drawings]
    plans, ceilings = _usable(drawings, "floor plan", out), _usable(drawings, "ceiling plan", out)
    _not_usable(pages, drawings, plans, out)
    asked = set(out.ends()) if out.questions else set()
    roofs: dict[tuple[str, str], tuple[Drawing, str]] = {}
    for (house, storey), group in _floors(ceilings, plans).items():
        at = _floor(storey, house)
        chosen, _ = _pick(at, group, dims, byp, out)
        for _, same in chosen:
            roofs.setdefault((house, storey), (same[0], at))
        all_ = [d for _, same in chosen for d in same]
        if len(all_) > 1:
            out.questions.append(Question("which ceiling plan of a floor to use", f"{len(all_)} ceiling plans show {at}{', in parts' if len(chosen) > 1 else ', and nothing on them says which one counts'}; the reader takes one a floor.",
                                          tuple(f"{d.id}: {d.title}" for d in all_), f"The ceilings of {at}.", f"{all_[0].id} is used, the others are left out.", **_where(all_)))
    for (house, storey), group in sorted(_floors(plans).items(), key=lambda f: (f[0][0], height(f[0][1]))):
        _one_floor(house, storey, group, dims, byp, roofs, out)
    drawing = {d.id: d for d in drawings}
    stray = [(p, byp[drawing[p.drawing].page]) for p in out.plans]
    cut = {page.id: page for _, page in stray if page.stray and not any((page.id, None) in q.where for q in out.questions)}
    if cut:
        out.questions.append(Question("rooms outside every drawing", f"{sum(len(p.stray) for p in cut.values())} room name(s) stand on the sheets of the plans we measure, outside every drawing we found.", ("they are part of the plan", "they are of no floor"),
                                      "Rooms may be missing from the plan.", "They are left out.", tuple((p.id, _round(hull(p.stray))) for p in cut.values())))
    used = {p.ceiling for p in out.plans}
    alone = [d for d, _ in roofs.values() if d.id not in used]
    out.questions += _no_plan(pages, out.plans, alone, asked)
    seen = {i for q in out.questions for i in q.about}
    out.left_out += [(d.id, "a ceiling plan that says no floor, or of a floor that is measured by its houses") for d in alone if d.id not in seen]
    if not out.plans and not out.questions:
        out.questions.append(Question("no floor plan", "No drawing in the folder reads as a floor plan with a floor's name.", ("the plans will be sent", "one of these is a floor plan"),
                                      "Everything: rooms, walls and doors are measured from floor plans.", "Nothing is measured.", tuple((p.id, None) for p in pages if not p.instead)[:4]))
    out.questions = one_a_cause(out.questions)
    return out


def _usable(drawings: Iterable[Drawing], kind: str, out: Choice) -> list[Drawing]:
    """The drawings of a kind that a floor can be measured from; the others are left out with the reason."""
    got = []
    for d in drawings:
        if d.said.kind == kind:
            why = "not to scale" if not d.to_scale else f"a demolition {kind.split()[-1]}" if d.said.rank >= NEVER else "no drawing found by its title" if d.box is None else ""
            if why:
                out.left_out.append((d.id, why))
            else:
                got.append(d)
    return got


def _not_usable(pages: Sequence[Page], drawings: Sequence[Drawing], plans: Sequence[Drawing], out: Choice) -> None:
    """Every drawing that is no plan of a floor we can measure: handed on, left out by name, or asked about. A kind that no list has gets no end here,
    and the ledger stops the run."""
    unnamed = {d.id for d in nameless(pages)}
    none = [d for d in drawings if not d.said.kind and d.id in unnamed]
    if none:
        out.questions.append(Question("drawings nobody has named", f"{len(none)} drawing(s) have no title we can read, and were not looked at in time or could not be told.", ("look at them", "carry on without them"),
                                      "A plan of a floor may be among them.", "We carry on without them.", **_where(none)))
    out.left_out += [(d.id, "a page of words, no drawing on it") for d in drawings if not d.said.kind and d.id not in unnamed]
    lists = {p.id for p in pages if sum(d.box is None for d in p.drawings) >= LIST and all(d.said.kind == "other" for d in p.drawings if d.box)}       # a list of the job's drawings; a floor it names that has no plan shows below
    unplaced = [d for d in drawings if d.said.kind == "floor plan" and d.to_scale and d.said.rank == 0 and d.box is None and d.page not in lists
                and not any(o.page == d.page and o.box and o.named_by == "the sheet's title" and _shows(o) == _shows(d) for o in drawings)       # the sheet's title found the same plan
                and (d.named_by == "the sheet's title" or d.scale_by == "by its title")            # else a bare word: a floor that has no plan shows below
                and (d.said.storeys or has(plain(d.title), ["floor", "floors"]) and not any(o.page == d.page and o.said.kind == "floor plan" and o.box for o in drawings))]      # "Floor Plans" over them all; "Tree Plan"
    if unplaced:
        out.questions.append(Question("a plan we cannot find on its sheet", f"{', '.join(d.title or d.id for d in unplaced)}: the sheet says so, and we find no drawing there that is one plan.",
                                      ("show us where it is", "leave it out"), "Whether the right plan is measured.", "It is left out.", **_where(unplaced)))
    mixed = [d for d in drawings if d.said.kind == MIXED]
    if mixed:
        out.questions.append(Question("a sheet of several drawings we cannot tell apart", f"{len(mixed)} sheet(s) or parts of one show several drawings, with no title we can read by each.", ("show us the floor plans on them", "carry on without them"),
                                      "A plan of a floor may be among them.", "We carry on without them.", **_where(mixed)))
    out.left_out += [(d.id, "a ceiling plan that does not say which one floor it is of") for d in drawings if d.said.kind == "ceiling plan" and not d.storey]
    lost = [d for d in plans if not d.storey]
    if lost:
        out.questions.append(Question("which floor a plan shows", f"{len(lost)} plan(s) do not say which one floor they show.", (*STOREYS, "more than one", "no floor of this job"),
                                      "Whether these floors are measured at all.", "They are not measured.", **_where(lost)))
    byp = {p.id: p for p in pages}
    for d in drawings:
        if d.said.kind in HANDED:
            levels = _printed(byp[d.page], d.box) if d.said.kind in ("section", "elevation") else {}
            out.handed_on.append({"drawing": d.id, "kind": d.said.kind, "storeys": list(dict.fromkeys([*d.said.storeys, *levels]))})
        elif d.said.kind in OTHER:
            out.left_out.append((d.id, f"{'an' if d.said.kind[0] == 'o' else 'a'} {d.said.kind if d.said.kind != 'other' else 'other picture'}: no floor to measure"))


def _floors(drawings: Iterable[Drawing], rivals: Iterable[Drawing] = ()) -> dict[tuple[str, str], list[Drawing]]:
    """(building, storey): its drawings. One that names no building is of the only building there is. `rivals`: the plans, for the building of a ceiling."""
    ds = [d for d in drawings if d.storey]
    of = list(rivals) or ds
    out: dict[tuple[str, str], list[Drawing]] = {}
    for d in ds:
        here, all_ = ({o.said.building.lower() for o in of if o.said.building and (o.storey == d.storey or every)} for every in (False, True))
        house = d.said.building.lower() or (next(iter(here or all_)) if len(here or all_) == 1 and not FLAT.match(next(iter(here or all_))) else "")
        out.setdefault((house, d.storey), []).append(d)
    for storey in {s for _, s in out}:                               # a plan of the whole floor covers the plans of its flats and houses
        inside = [k for k in out if k[1] == storey and k[0]]
        if ("", storey) in out and inside:
            for k in inside:
                out["", storey] += [replace(d, said=replace(d.said, part=" ".join(x for x in (k[0], d.said.part) if x))) for d in out.pop(k)]
    return out


def _pick(where: str, group: list[Drawing], dims: Mapping[str, int], byp: Mapping[str, Page], out: Choice) -> tuple[list[tuple[str, list[Drawing]]], list[Drawing]]:
    """For each part of a floor its drawings of the best purpose, the one to use first; and those of a poorer purpose. For floor plans and ceiling plans alike."""
    if any(d.said.status != "existing" for d in group):
        out.left_out += [(d.id, f"existing, and there is a proposed plan of {where}") for d in group if d.said.status == "existing"]
        group = [d for d in group if d.said.status != "existing"]
    least = min(d.said.rank for d in group)
    best, spare = [d for d in group if d.said.rank == least], [d for d in group if d.said.rank > least]
    out.left_out += [(d.id, f"{d.said.purpose}: {where} has a better plan") for d in spare]
    parts: dict[str, list[Drawing]] = {}
    for d in best:
        parts.setdefault(d.said.part, []).append(d)
    if len(parts) > 1 and "" in parts:                                # a plan of the whole floor and plans of its parts: the whole one, and ask
        parts = {"": best}
    got = []
    for part, same in sorted(parts.items()):
        most = max(d.rooms for d in same)                             # rooms are named by the words in them: an engineer's plan has none. What words name goes before what a picture looks like
        got.append((part, sorted(same, key=lambda d: (bool(d.said.part), bool(d.scales) and max(n for n, _ in d.scales) <= DETAIL, d.named_by == "the AI", 2 * d.rooms < most, -dims.get(d.id, 0), *_weight(d, byp))) if len(same) > 1 else same))
    return got, spare


def _weight(d: Drawing, pages: Mapping[str, Page]) -> tuple:
    """The last word between two drawings: how much is on the page, and its content; never the file's name or place in the folder."""
    ink, words, mark = pages[d.page].view.weight()
    return -ink, -words, mark, d.box


def _one_floor(house: str, storey: str, group: list[Drawing], dims: Mapping[str, int], byp: Mapping[str, Page], roofs: Mapping[tuple[str, str], tuple[Drawing, str]], out: Choice) -> None:
    where = _floor(storey, house)
    chosen, spare = _pick(where, group, dims, byp, out)
    for part, same in chosen:
        one = same[0]
        why = f"the only plan of {where}" if len(group) == 1 else f"{one.said.purpose}, against {', '.join(sorted({d.said.purpose for d in spare}))}" if spare and len(same) == 1 else f"the most printed dimensions ({dims.get(one.id, 0)})"
        if len(same) > 1:
            named = "of those that name their rooms " if same[0].rooms else ""
            out.questions.append(Question("which plan of a floor to measure", f"{len(same)} plans show {where}, and nothing on them says which one counts.", tuple(f"{d.id}: {d.title}" for d in same),
                                          f"Every quantity of {where}.", f"{one.id} is used: {named}it prints the most dimensions ({', '.join(f'{d.id} {dims.get(d.id, 0)}' for d in same)}).", **_where(same)))
        if len(group) == 1 and (words := strange(one.title)) and one.said.rank == 0:      # a purpose may stand in a word we do not know: a note, no question
            why += f"; its title also says {', '.join(words)}, which we do not know"
        if one.said.rank > 1 or one.said.doubt and len(same) == 1:
            out.questions.append(Question("only a poorer plan of a floor", f"The only plan of {where} is one for {one.said.purpose}.", ("measure from it", "a general plan will be sent"),
                                          f"Every quantity of {where}: such a plan may leave walls and doors out.", "It is measured from.", **_where([one])))
        if one.said.status == "existing":
            out.questions.append(Question("only an existing plan of a floor", f"The only plan of {where} is marked existing.", ("no work on this floor", "measure from it", "a proposed plan will be sent"),
                                          f"Whether {where} is in the job.", "It is measured from.", **_where([one])))
        if one.named_by == "the AI":
            out.questions.append(Question("a floor named from its picture", f"No words we can read name this plan; from its picture it looks like {where}.", ("yes", "no, it is another floor"),
                                          f"Every quantity of {where}.", "It is taken as that floor.", **_where([one])))
        if one.rooms < ROOMS:
            out.questions.append(Question("a plan with no room names", f"The plan of {where} prints {one.rooms} room name(s) that we can read.", ("the box is right", "the drawing is elsewhere on the sheet"),
                                          "Rooms are named by the words in them.", "It is measured from.", **_where([one])))
        ceiling = roofs.get((house, storey))
        out.plans.append(Plan(storey, house, part, one.id, why, tuple(d.id for d in group if d.id != one.id), ceiling[0].id if ceiling else ""))


def _printed(p: Page, box: Box | None = None) -> dict[str, Box]:
    """The levels a section or an elevation prints: storey, where. Within `box` and what stands round it, or on the whole page."""
    out: dict[str, Box] = {}
    room = (box[0] - 60, box[1] - 30, box[2] + 60, box[3] + 30) if box else (0.0, 0.0, p.view.width, p.view.height)
    for t in p.view.texts:
        words = [w for w in re.findall(r"[^\W\d_][\w&'-]*|[^\s\w]*\d\S*", plain(t.text))]
        if not words or len(words) > LEVEL_WORDS or not within(t.box, room):
            continue
        low = plain(t.text)
        if has(low, WORDS["level_words"]) or has(low, ["floor"]) and all(re.search(r"\d", w) or w in STOREY_WORDS for w in words):
            for s in storeys_in(t.text):
                out.setdefault(floor_of(s, p.ground), t.box)
    return out


def _no_plan(pages: Sequence[Page], plans: Sequence[Plan], ceilings: Sequence[Drawing], asked: set[str]) -> list[Question]:
    """A floor the folder shows, and no plan of it is measured: whatever shows it, one question. A measured plan of the whole floor covers its parts and
    houses. `asked`: drawings a question shows already."""
    have = {x for p in plans for x in ((p.storey, p.building, p.part), (p.storey, "", p.part), (p.storey, p.building, ""), (p.storey, "", ""))}
    whole = {(p.storey, b) for p in plans if not p.part for b in (p.building, "")}
    covered = {p.storey for p in plans if not p.part and not p.building}
    lost: dict[str, tuple[dict[str, None], list[tuple[str, Box | None]], list[str]]] = {}

    def add(floor: str, why: str, at: tuple[str, Box | None], i: str = "") -> None:
        a, b, c = lost.setdefault(floor, ({}, [], []))
        a[why] = None
        b.append(at)
        c.append(i)
    known = {(s, d.said.building.lower(), d.said.part) for p in pages for d in p.drawings if d.id in asked for s in d.said.storeys}
    for p in pages:
        for d in p.drawings:
            if d.said.kind not in SHOWN and not has(plain(d.title), ["plan", "plans", "layout", "layouts"]) or d.said.kind in ("site plan", "foundation plan", "schedule"):
                continue
            for s in d.said.storeys:
                key = (s, d.said.building.lower(), d.said.part)
                if s not in covered and key[:2] not in whole and key not in have and key not in known:
                    how = ("not to scale" if not d.to_scale else "demolition" if d.said.rank >= NEVER else "not found on its sheet" if d.box is None else "left out") if d.said.kind == "floor plan" else ""
                    add(_floor(*key), f"its plan is {how}" if how else f"a {d.said.kind} shows it", (d.page, d.box), d.id)
    there = {p.storey for p in plans} | {s for s, _, _ in known}
    for p in pages:
        if not p.instead and any(d.said.kind in ("section", "elevation") for d in p.drawings):
            for s, box in _printed(p).items():
                if number_of(s) is None and s not in there:
                    add(_floor(s), "a section or an elevation prints its level", (p.id, _round(box)))
    named = {d.id: d for p in pages for d in p.drawings}
    for p in plans:                                                  # "part 1 of 2", and no part 2
        n = named[p.drawing].said.parts
        got = {o.part for o in plans if (o.storey, o.building) == (p.storey, p.building)}
        for k in range(1, n + 1):
            if p.part.isdigit() and str(k) not in got and (p.storey, p.building, str(k)) not in known:
                add(_floor(p.storey, p.building, str(k)), f"a plan says it is one of {n} parts", (named[p.drawing].page, named[p.drawing].box))
    if not lost:
        return []
    said = "; ".join(f"{floor} ({', '.join(why)})" for floor, (why, _, _) in lost.items())
    return [Question("a floor with no plan", f"No plan is measured for {said}.", ("measure from this one", "nothing to do on it", "a plan will be sent"), "These floors are in no quantity.", "They are left out.",
                     tuple(dict.fromkeys(at for _, b, _ in lost.values() for at in b)), tuple(dict.fromkeys(i for _, _, c in lost.values() for i in c if i)))]


def much_smaller(chosen: Sequence[tuple[Plan, Drawing, float | None]]) -> list[Question]:
    """A detail or one flat taken for a whole floor shows in its real size, against the largest plan of the job."""
    real = [(p, d, area(d.box) * s * s) for p, d, s in chosen if s and d.box]
    small = [(p, d) for p, d, a in real if a < max(SMALL * max(x for *_, x in real), LEAST_M2 * 1e6)]
    if not small:
        return []
    names = ", ".join(_floor(p.storey, p.building, p.part) for p, _ in small)
    return [Question("a plan much smaller than the others", f"The plan of {names} is less than a third of the size of the largest plan, or under {LEAST_M2:.0f} m2.", ("it is the whole floor", "it is a detail, or one room or flat: leave it out"),
                     "Whether these are floors at all.", "They are measured.", **_where(d for _, d in small))]


def _round(b: Box) -> Box:
    return (max(0.0, b[0] - 40), max(0.0, b[1] - 30), b[2] + 40, b[3] + 30)


def not_in_folder(pages: Sequence[Page], files: Iterable[str] = ()) -> list[Question]:
    """Sheets the drawings refer to by a number of this job's own pattern, and that are not in the folder. A pattern with no letter in it ("2431-101")
    is this job's where two sheets begin alike."""
    numbers = {p.block.number for p in pages if p.block.number}
    have = {n for n in numbers if re.search(r"\d{2}", n) and len(n) >= 5}
    shapes = Counter(CODE.sub("#", n) for n in have if re.search(r"[A-Za-z]", n))
    look = [rf"(?<![\w/-]){re.escape(s).replace(re.escape('#'), chr(92) + 'd+')}(?![\w/-])" for s in shapes]
    begins = Counter(m[1] for n in have if (m := re.fullmatch(r"(\d{2,}[-/.])\d{2,}", n)))
    look += [rf"(?<![\w/.-]){re.escape(b)}\d{{{min(ln)},{max(ln)}}}(?![\w/-]|\.\d)" for b, c in begins.items() if c > 1 and (ln := {len(n) - len(b) for n in have if n.startswith(b)})]
    if not look:
        return []
    pattern = re.compile("|".join(look))
    key = {re.sub(r"[^a-z0-9]", "", n.lower()) for n in numbers}
    names_ = [re.sub(r"[^a-z0-9]", "", f.lower()) for f in files]              # a file's name is enough not to ask for it
    seen: dict[str, tuple[str, Box]] = {}
    for p in pages:
        for t in p.view.texts:
            for m in pattern.finditer(t.text):
                code = re.sub(r"[^a-z0-9]", "", m[0].lower())
                if code not in key and not any(code in f for f in names_):
                    seen.setdefault(m[0], (p.id, _round(t.box)))
    if not seen:
        return []
    names = sorted(seen)
    first = next(p for p in pages if p.id == seen[names[0]][0])
    words = " ".join(t.text for t in sorted(first.view.texts, key=lambda t: t.box[1]) if within(t.box, _tight(seen[names[0]][1])))
    return [Question("a sheet that is not in the folder", f"The drawings refer to {', '.join(names)}, not in the folder. One place reads: \"{words[:160]}\".",
                     ("it will be sent", "carry on without it"), "What only that sheet says is in no quantity.", "We carry on without it.", tuple(seen[n] for n in names))]


def _tight(b: Box) -> Box:
    """A line and the next one under it, out of the wider picture of it."""
    return (b[0] + 30, b[1] + 29, b[2] - 30, b[3] - 23)


assert set(KINDS) == {*HANDED, "floor plan", "ceiling plan", "site plan", "3d view"}, "a kind with no end"

__all__ = ["HANDED", "Choice", "Plan", "choose", "much_smaller", "not_in_folder"]
