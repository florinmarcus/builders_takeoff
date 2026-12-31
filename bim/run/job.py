"""What the job is, said first of all, before any floor is shown (design: architecture/design/run.md, "What the job is"). The AI says what a numbered line says, code makes the kind from it, a person confirms."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace

from bim.joblist import answers as an
from bim.joblist import questions as qs
from bim.joblist.doubts import Doubt
from bim.run.gates import PUT_RIGHT, YES, Page, WhatJob
from bim.run.papers import Box, Line, Offer, speaks

NEW, IN_PLACE, EXTENSION, REFURBISHMENT, MIX = "new", "in place of old", "extension", "refurbishment", "mix"
KINDS = {                                 # each as a person is told it
    NEW: "a new house on a clear plot", IN_PLACE: "a new house in place of an old one. The old house on the plot is pulled down first", EXTENSION: "an extension to a house that stays",
    REFURBISHMENT: "a refurbishment of a house that stays", MIX: "a mix: a house that stays is made larger, and altered inside",
}
ALL_NEW = (NEW, IN_PLACE)
BUILT, CLEAR, DOWN, PART, STAYS, LARGER, ALTERED = FACTS = (
    "a new house is built", "nothing stands on the plot", "the old house is pulled down", "a part or an outbuilding is pulled down", "the old house stays", "a house that stays is made larger",
    "a house that stays is altered or done up")
AGAINST = {frozenset(x) for x in ((CLEAR, DOWN), (CLEAR, PART), (CLEAR, STAYS), (CLEAR, LARGER), (CLEAR, ALTERED), (DOWN, STAYS), (DOWN, LARGER), (DOWN, ALTERED), (BUILT, LARGER), (BUILT, ALTERED))}
HOUSE, OUTLINE, NO, UNSURE = OLD = ("the old house", "its outline", "no", "cannot tell")
STATUS = "status"                         # the list's question "Is all of this new work?"
NOT_APART = "Old and new are not told apart: every number counts all of it as new work."
BY_PAPERS, BY_PERSON = "the papers, confirmed", "a person"
MOST_SHOWN = 6                            # sentences in one question


@dataclass(frozen=True)
class Said:
    """Where a page says it. `words`: copied by code while the page is open, to show a person; no file of the run or the draft ever holds them, as papers name people."""
    page: Page
    boxes: tuple[Box, ...] = ()
    words: str = ""


@dataclass(frozen=True)
class Job:
    """What the job is, as a person confirmed it."""
    kind: str
    because: tuple[Said, ...]             # none where the papers do not say it
    old: tuple[Page, ...]                 # the pages that show the old house, to compare only
    by: str
    answered: str                         # date, time and offset. Nothing about who
    maybe_old: tuple[Page, ...] = ()      # those that may, while the person has not named the pages
    outline: tuple[Page, ...] = ()        # drawings of something else with the old house's outline on them, but for those the person named as old

    @property
    def is_all_new(self) -> bool:
        return self.kind in ALL_NEW

    @property
    def as_answer(self) -> an.Answer:
        """What the job is, as the answer to the list's own question "Is all of this new work?": one fact, asked once."""
        return an.Answer(STATUS, {qs.place(Doubt(STATUS, "", ""), str): "new" if self.is_all_new else "mixed"})


@dataclass(frozen=True)
class Found:
    """What the papers say of it, before anybody confirms. `kind` None: `why` says why none is offered."""
    kind: str | None
    because: tuple[Said, ...] = ()
    old: tuple[Page, ...] = ()
    maybe_old: tuple[Page, ...] = ()
    outline: tuple[Page, ...] = ()        # drawings of something else, a new plan too, with the old house's outline on them
    why: str = ""
    unread: int = 0
    blank: int = 0
    priced: int = 0
    part_down: bool = False               # a part or an outbuilding is pulled down, by the papers


Look = Mapping[str, Mapping]              # one blind answer: {"S": {id: [facts]}, "D": {id: {"facts": [facts], "old": word}}}


def kind_of(facts: Collection[str]) -> str | None:
    """The one table from what is said to the kind of job."""
    some = frozenset(facts)
    if some == {BUILT, CLEAR}:
        return NEW
    if some - {PART} == {BUILT, DOWN}:
        return IN_PLACE
    return {frozenset((LARGER,)): EXTENSION, frozenset((ALTERED,)): REFURBISHMENT, frozenset((LARGER, ALTERED)): MIX}.get(some - {PART, STAYS})


def refused(got: Mapping, lines: Sequence[Line]) -> str | None:
    """Why a look cannot be used: an id not given, a word that is not on the list, a drawing's words left out."""
    drawn = {x.id for x in lines if x.is_drawn}
    s, d = got["S"], got["D"]
    faults = {"ids unknown": (set(s) - {x.id for x in lines if not x.is_drawn}) | (set(d) - drawn), "ids missing": drawn - set(d),
              "facts that are not in a list": {i for i, of in (*s.items(), *((i, x["facts"]) for i, x in d.items())) if not isinstance(of, list)},
              "facts that are not on the list": {str(f) for of in (*s.values(), *(x["facts"] for x in d.values())) if isinstance(of, list) for f in of if f not in FACTS},
              "words for old that are not on the list": {str(x["old"]) for x in d.values() if x["old"] not in OLD}}
    return "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in faults.items() if v) or None


def found(offered: Offer, looks: Sequence[Look]) -> Found:
    """What two blind looks say together. Only what the papers say in both makes the kind; a drawing, or a line they differ on, can only raise the question. No looks: nothing to read."""
    lines = {x.id: x for x in offered.lines}
    each = [{(i, f) for i, of in (*look["S"].items(), *((i, x["facts"]) for i, x in look["D"].items())) for f in of} for look in looks]
    both, either = (set.intersection(*each), set.union(*each)) if each else (set(), set())
    papers, drawings, unsure = {x for x in both if not lines[x[0]].is_drawn}, {x for x in both if lines[x[0]].is_drawn}, either - both
    old, maybe, outline = _old(lines, looks)
    left = {"unread": offered.unread, "blank": offered.blank, "priced": offered.priced, "old": old, "maybe_old": maybe, "outline": outline, "part_down": PART in {f for _, f in papers}}

    def facts(of: Iterable[tuple[str, str]]) -> set[str]:
        return {f for _, f in of}

    def why(words: str, of: Collection[tuple[str, str]]) -> Found:
        return Found(None, _shown(lines, of), why=words, **left)
    kind = kind_of(facts(papers))
    if not either:
        return why("No paper that we could read says what the job is.", ())
    if kind is None:
        clash = any(x <= facts(papers) for x in AGAINST)
        return why("The papers say things that do not go together." if clash else "The papers say only a part of it." if papers else "No paper says it for sure. This is all we found.", papers or either)
    if kind_of(facts(papers | drawings)) != kind:
        return why("A drawing says something else than the papers.", papers | drawings)
    if kind_of(facts(papers | unsure)) != kind:
        return why("One sentence may say something else, and we are not sure how to read it.", papers | unsure)
    if kind == NEW and (old or maybe or outline):
        return why(f"The papers say that the plot is clear, but a drawing {'shows' if old or outline else 'may show'} an old house.", papers)
    return Found(kind, _shown(lines, papers), **left)


def _old(lines: Mapping[str, Line], looks: Sequence[Look]) -> tuple[tuple[Page, ...], ...]:
    """The pages that show the old house, that may, and that only have its outline on them: sure is what both looks say in the same word."""
    of: dict[str, dict[Page, None]] = {HOUSE: {}, UNSURE: {}, OUTLINE: {}}
    for i in (i for i, x in lines.items() if x.is_drawn and looks):
        said = [look["D"][i]["old"] for look in looks]
        if set(said) != {NO}:
            of[said[0] if len(set(said)) == 1 else UNSURE].update(dict.fromkeys(p for p, _ in lines[i].at))
    return tuple(of[HOUSE]), tuple(p for p in of[UNSURE] if p not in of[HOUSE]), tuple(p for p in of[OUTLINE] if p not in of[HOUSE] and p not in of[UNSURE])


def no_answer(offered: Offer) -> Found:
    """The AI gave nothing we can use: nobody judged a drawing whose words speak of what is there now, so each may show it."""
    return Found(None, maybe_old=tuple(dict.fromkeys(p for x in offered.lines if x.is_drawn and speaks(x.words, "old") for p, _ in x.at)), why="The AI gave no answer that we can use, so nothing is offered.",
                 unread=offered.unread, blank=offered.blank, priced=offered.priced)


def _shown(lines: Mapping[str, Line], of: Collection[tuple[str, str]]) -> tuple[Said, ...]:
    """As few lines as say each of these facts once: the one that says most first, then the one that stands first. What is pulled down is said by a line of its own too, where one does: "replacement" alone is easily passed over."""
    order, left, out = list(lines), {f for _, f in of}, []
    by = {i: {f for k, f in of if k == i} for i in {i for i, _ in of}}
    while left and len(out) < MOST_SHOWN:
        i = min(by, key=lambda i: (-len(by[i] & left), order.index(i)))
        out, left = [*out, i], left - by[i]
    if (plain := [i for i in order if by.get(i) == {DOWN}]) and not set(plain) & set(out):
        out.append(plain[0])
    return tuple(Said(*lines[i].at[0], lines[i].words) for i in sorted(out, key=order.index))


def confirmed(x: Found, a: WhatJob) -> Job:
    """The job by a person's answer. A kind the papers did not say has no sentence of theirs to stand on."""
    kind, (old, maybe, outline) = a.kind or x.kind, (x.old, x.maybe_old, x.outline) if a.old is None else (a.old, (), tuple(p for p in x.outline if p not in a.old))
    is_theirs = kind == x.kind
    return Job(kind, x.because if is_theirs else (), old, BY_PAPERS if is_theirs else BY_PERSON, a.when, maybe, outline)


def without_words(x: Found) -> Found:
    """What may be kept: the file, the page and the place, never the papers' own words."""
    return replace(x, because=tuple(replace(s, words="") for s in x.because))


def saved(x: Found) -> dict:
    return asdict(without_words(x))


def read(x: Mapping) -> Found:
    """`saved`, out of the question's file."""
    return Found(**{**x, "because": tuple(Said(Page(**s["page"]), tuple(map(tuple, s["boxes"]))) for s in x["because"]), **{k: tuple(Page(**p) for p in x[k]) for k in ("old", "maybe_old", "outline")}})


# ---- in words ----------------------------------------------------------------------------------------------------------------------------------

def says(x: Found) -> tuple[str, ...]:
    return (YES, PUT_RIGHT) if x.kind else (PUT_RIGHT,)


def text(x: Found) -> str:
    """The question, as said to a person: with the papers' words where `x` has them, else with the pages alone."""
    if x.kind:
        first = f"The job is {KINDS[x.kind]}. The papers say so: {_quoted(x.because)}."
    else:
        first = f"What is the job? {x.why}{f' {_quoted(x.because)}.' if x.because else ''} Is it {'; '.join(_short(k) for k in KINDS)}?"
    return " ".join((first, _old_lines(x), left_out(x.kind, x.part_down), *_not_read(x), *(["Is that right?"] if x.kind else [])))


HOW = ('"says": "yes", or "put right" with "kind": ' + ", ".join(f'"{k}"' for k in KINDS) + '; and where the pages of the old house are wrong, "old": a list of {"file", "page"}, empty for none.')


def _short(kind: str) -> str:
    return KINDS[kind].split(". ")[0]


def _quoted(of: Sequence[Said]) -> str:
    return "; ".join(dict.fromkeys(f"“{x.words.rstrip('.;')}” ({named(x.page)})" if x.words else named(x.page) for x in of))


def named(p: Page) -> str:
    return f"{p.file}, page {p.page}"


def _pages(of: Sequence[Page]) -> str:
    return "; ".join(map(named, of))


def _old_lines(x: Found) -> str:
    kind, old, maybe, outline, today = x.kind, x.old, x.maybe_old, x.outline, as_it_was(x.kind)
    out = [f"{'This page shows' if len(old) == 1 else 'These pages show'} {today}, only to compare: {_pages(old)}. We do not measure it."] if old else []
    out += [f"{'This page' if len(maybe) == 1 else 'These pages'} may show {today}: {_pages(maybe)}. If so, it is only to compare, and we do not measure it."] if maybe else []
    out += [f"{'This drawing has' if len(outline) == 1 else 'These drawings have'} the outline of {today} on it, only to compare: {_pages(outline)}. That outline is no part of the work."] if outline else []
    return " ".join(out) or f"We found no drawing that says it shows {'an old house' if kind == NEW else today}. If one does, say which: it is only to compare, and we do not measure it."


def as_it_was(kind: str | None) -> str:
    return "the old house" if kind in (*ALL_NEW, None) else "the house as it stands today"


def left_out(kind: str | None, part_down: bool = False) -> str:
    if kind in ALL_NEW:
        return "Not in the draft: demolition. The site is taken as cleared."
    return f"{'By the papers a part or an outbuilding is pulled down, and that work is not in the draft. ' if part_down else ''}Not in the draft: demolition, or taking anything down.{' For a new house the site is taken as cleared.' if kind is None else ''}"


def _not_read(x: Found) -> list[str]:
    return [*([f"{x.unread} more page{'s' if x.unread > 1 else ''} may speak of it, and we did not read {'them' if x.unread > 1 else 'it'}: there was too much."] if x.unread else []),
            *([f"{x.blank} page{'s have' if x.blank > 1 else ' has'} no words that code can read, as a scan has none: look at {'them' if x.blank > 1 else 'it'} yourself."] if x.blank else []),
            *([f"We left out {x.priced} page{'s, as a price is printed there or they lie' if x.priced > 1 else ', as a price is printed there or it lies'} in a quotation."] if x.priced else [])]


def notes(job: Job | None, seen: Found, floors: Mapping[str, Page]) -> list[str]:
    """What the draft's first sheet says of it, first of all: the papers by file and page, never their words. `job` None: nobody confirmed it. `floors`: the page each was read off."""
    found_, because = without_words(seen), _quoted(without_words(seen).because) if job and job.because else ""
    if job is None:
        seems = f"The papers seem to say: {_short(found_.kind)}. {_quoted(found_.because)}." if found_.kind else f"{found_.why}{f' {_quoted(found_.because)}.' if found_.because else ''}"
        out = [f"WHAT THE JOB IS WAS NOT CONFIRMED: nobody said whether it is a new house, an extension or a refurbishment. {seems}"]
    else:
        out = [f"The job: {_short(job.kind)}, {'by the papers, confirmed' if job.by == BY_PAPERS else 'by your answer'} ({job.answered}).{f' The papers: {because}.' if because else ''}"]
    kind, old, maybe, outline = (job.kind, job.old, job.maybe_old, job.outline) if job else (None, (), (*found_.old, *found_.maybe_old), found_.outline)
    out += [left_out(kind, found_.part_down), *([NOT_APART] if job and not job.is_all_new else []), *([] if job else _not_read(found_))]
    for word, of in (("show", old), ("may show", maybe)):
        if of:
            out.append(f"Pages that {word} {as_it_was(kind)}, only to compare, not measured: {_pages(of)}.")
    if outline:
        out.append(f"Drawings with the outline of {as_it_was(kind)} on them, only to compare: {_pages(outline)}.")
    return [*out, *(f"CHECK: {name} was read off {named(p)}, a page that {'shows' if p in old else 'may show'} {as_it_was(kind)}." for name, p in floors.items() if p in (*old, *maybe)),
            *(f"CHECK: {name} was read off {named(p)}, which has the outline of {as_it_was(kind)} on it: see that none of its lines was taken for a wall." for name, p in floors.items() if p in outline)]


__all__ = ["ALL_NEW", "FACTS", "HOW", "KINDS", "OLD", "Found", "Job", "Look", "Said", "as_it_was", "confirmed", "found", "kind_of", "named", "no_answer", "notes", "read", "refused", "saved", "says", "text", "without_words"]
