"""What the job is, said first of all, before any floor is shown (design: architecture/design/run.md, "What the job is"). The AI says what a numbered line says, code makes the kind from it, a person confirms."""
from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace

from bim.joblist import answers as an
from bim.joblist import questions as qs
from bim.joblist.doubts import Doubt
from bim.run.gates import PUT_RIGHT, YES, Page, WhatJob
from bim.run.papers import WORDS, Box, Line, Offer, speaks

NEW, IN_PLACE, BESIDE, EXTENSION, REFURBISHMENT, MIX = "new", "in place of old", "beside one that stays", "extension", "refurbishment", "mix"
SOME_NEW = "new house"                    # which of the first three is not known, and no number changes with it


@dataclass(frozen=True)
class Kind:
    """A kind of job: all that is said or done differently for it stands here, so another kind is another row."""
    words: str                            # as a person is told it
    is_all_new: bool                      # the answer to "Is all of this new work?"
    is_cleared: bool                      # the site is taken as cleared
    old: str                              # what the drawings of the old house show
    more: str = ""                        # a second sentence, in the question
    not_measured: str = ""                # what else is not in the draft
    is_tried: bool = True                 # else the draft says on how many real jobs, and asks to look with care
    measured: str = "We measure the plans of the new work. We do not measure a plan of the house as it stands today."
    not_known: str = ""                   # said with the kind, in the question and in the draft


OURS = "We measure the new house. We do not measure "
KINDS = {
    NEW: Kind("a new house on a clear plot", True, True, "an old house", is_tried=False, measured=f"{OURS}an old one."),
    IN_PLACE: Kind("a new house in place of an old one", True, True, "the old house", " The old house on the plot is pulled down first.",
                   measured=f"{OURS}the old one."),
    BESIDE: Kind("a new house beside one that stays", True, False, "the house that stays", "", " The house that stays is not measured.",
                 measured=f"{OURS}the one that stays."),
    SOME_NEW: Kind("a new house", True, False, "an old house", "", " A house that stands there now is not measured.", False, f"{OURS}an old one.",
                   " Not known: whether an old house stands on the plot and, if so, whether it goes or stays. No number here changes with it."),
    EXTENSION: Kind("an extension to a house that stays", False, False, "the house as it stands today"),
    REFURBISHMENT: Kind("a refurbishment of a house that stays", False, False, "the house as it stands today"),
    MIX: Kind("a mix: a house that stays is made larger, and altered inside", False, False, "the house as it stands today"),
}
NOT_SAID = Kind("", False, False, "the old house", "", " For a new house in place of an old one, or on a clear plot, the site is taken as cleared.",
                measured="We measure the plans of the new work. We do not measure a plan of the old house.")            # while nobody has confirmed a kind
BUILT, CLEAR, DOWN, PART, STAYS, LARGER, ALTERED, OTHER_SCHEME = FACTS = (
    "a new house is built", "nothing stands on the plot", "the old house is pulled down", "a part or an outbuilding is pulled down", "the old house stays", "a house that stays is made larger",
    "a house that stays is altered or done up", "speaks of another scheme or an earlier permission on this land")
OF_NEW = {BUILT, CLEAR, DOWN, PART, STAYS}          # with BUILT among them and nothing else said, it is a new house, whichever
AGAINST = {frozenset(x) for x in ((CLEAR, DOWN), (CLEAR, PART), (CLEAR, STAYS), (CLEAR, LARGER), (CLEAR, ALTERED), (DOWN, STAYS), (DOWN, LARGER), (DOWN, ALTERED), (BUILT, LARGER), (BUILT, ALTERED))}
HOUSE, OUTLINE, NO, UNSURE = OLD = ("the old house", "its outline", "no", "cannot tell")
STATUS = "status"                         # the list's question "Is all of this new work?"
# on how many real jobs this was run to a draft, and how many of them were scored, for some amounts at least, against our own measure: the scorer's record of
# 2 January 2027, 09:30 UTC; of new houses only those whose papers were checked. None, or 0: no claim is made, and the draft says "tried on drawn papers only"
OLD_BUILDINGS: tuple[int | None, int | None] = (9, 9)
NEW_HOUSES: tuple[int | None, int | None] = (16, 16)
NOT_APART = "Old and new are not told apart: every number counts all of it as new work."
BY_PAPERS, BY_PERSON = "the papers, confirmed", "a person"
MOST_SHOWN = 6                            # sentences in one question
MOST_WORDS = 40                           # a guess: of one sentence as it is shown; the page and its red box show the rest
PIECE = re.compile(r"(?<=[,;:.!?])\s+")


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
    both: tuple[Page, ...] = ()           # those that show the new one too, by their titles; as above
    outline: tuple[Page, ...] = ()        # drawings of something else with the old house's outline on them, but for those the person named as old
    no_new_floor: tuple[Page, ...] = ()   # those of `both` and `maybe_old` with no title of a new floor plan; none once a person named the pages
    is_old_said: bool = False             # a person named the pages of the old house; else their titles say so

    @property
    def is_all_new(self) -> bool:
        return KINDS[self.kind].is_all_new

    @property
    def as_answer(self) -> an.Answer | None:
        """A new house answers the list's own question "Is all of this new work?": one fact, asked once. None of the other kinds does: "some of it is there already" would take the doubt off the lines, and the doubt is the truth."""
        return an.Answer(STATUS, {qs.place(Doubt(STATUS, "", ""), str): "new"}) if self.is_all_new else None


@dataclass(frozen=True)
class Found:
    """What the papers say of it, before anybody confirms. `why`: with no kind, why none is offered; with "a new house", what does not go with the old one being pulled down."""
    kind: str | None
    because: tuple[Said, ...] = ()
    old: tuple[Page, ...] = ()
    maybe_old: tuple[Page, ...] = ()
    both: tuple[Page, ...] = ()           # by their titles these show the old house and the new one
    outline: tuple[Page, ...] = ()        # drawings of something else, a new plan too, with the old house's outline on them
    why: str = ""
    unread: int = 0
    blank: int = 0
    priced: int = 0
    down: tuple[str, ...] = ()            # what is pulled down, by the papers: the facts DOWN and PART
    no_new_floor: tuple[Page, ...] = ()   # those of `both` and `maybe_old` with no title of a new floor plan
    drawn: tuple[Page, ...] = ()          # every drawing with a title of a plan, elevation or section: to name the unused ones in the draft


Look = Mapping[str, Mapping]              # one blind answer: {"S": {id: [facts]}, "D": {id: {"facts": [facts], "old": word}}}


def kind_of(facts: Collection[str]) -> str | None:
    """The one table from what is said to the kind of job."""
    some = frozenset(facts)
    if some == {BUILT, CLEAR}:
        return NEW
    if some - {PART} == {BUILT, DOWN}:
        return IN_PLACE
    if some - {PART} == {BUILT, STAYS}:
        return BESIDE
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
    each = [_facts(look) for look in looks]
    both, either = (set.intersection(*each), set.union(*each)) if each else (set(), set())
    papers, drawings, unsure = {x for x in both if not lines[x[0]].is_drawn}, {x for x in both if lines[x[0]].is_drawn}, either - both
    old, maybe, both_, outline = _old(offered, looks)
    left = {"unread": offered.unread, "blank": offered.blank, "priced": offered.priced, "old": old, "maybe_old": maybe, "both": both_,
            "no_new_floor": tuple(p for p in (*both_, *maybe) if p not in offered.new_floor), "outline": outline,
            "down": tuple(f for f in (DOWN, PART) if f in {f for _, f in papers}), "drawn": offered.drawn}

    def facts(of: Iterable[tuple[str, str]]) -> set[str]:
        return {f for _, f in of}

    def why(words: str, of: Collection[tuple[str, str]]) -> Found:
        return Found(None, _shown(lines, of), why=words, **left)
    kind = kind_of(facts(papers))
    if BUILT in facts(papers) and facts(either) <= OF_NEW:
        is_told = kind and all(kind_of(facts(papers | more)) == kind for more in (drawings, unsure))
        is_sure = is_told and not (kind == NEW and any((old, maybe, both_, outline)))                 # an old house on a drawing speaks against a clear plot
        return Found(kind if is_sure else SOME_NEW, _shown(lines, papers), why=_fights(facts(papers), facts(either)), **left)
    if not either:
        return why("No paper that we could read says what the job is.", ())
    if kind is None:
        clash = any(x <= facts(papers) for x in AGAINST)
        return why("The papers say things that do not go together." if clash else "The papers say only a part of it." if papers else "No paper says it for sure. This is all we found.", papers or either)
    if kind_of(facts(papers | drawings)) != kind:
        return why("A drawing says something else than the papers.", papers | drawings)
    if kind_of(facts(papers | unsure)) != kind:
        return why("One sentence may say something else, and we are not sure how to read it.", papers | unsure)
    return Found(kind, _shown(lines, papers), **left)


def _fights(papers: Collection[str], either: Collection[str]) -> str:
    """What was read that does not go with an old house that is pulled down, by the papers."""
    says = [words for f, words in ((CLEAR, "that the plot is clear"), (STAYS, "that the old house stays")) if f in either]
    return f"The papers say that the old house is pulled down, and something else we read says {' and '.join(says)}." if DOWN in papers and says else ""


def _facts(look: Look) -> set[tuple[str, str]]:
    """Each line with each fact it says of this job. What a line says of another scheme on the land counts for nothing."""
    said = (*look["S"].items(), *((i, x["facts"]) for i, x in look["D"].items()))
    return {(i, f) for i, of in said if OTHER_SCHEME not in of for f in of}


def _old(offered: Offer, looks: Sequence[Look]) -> tuple[tuple[Page, ...], ...]:
    """The pages that show the old house, that may, that show the new one too, and that only have the old one's outline on them. Sure is what both looks say in the same word."""
    of: dict[str, dict[Page, None]] = {HOUSE: {}, UNSURE: {}, OUTLINE: {}}
    for x in (x for x in offered.lines if x.is_drawn and looks):
        said = [look["D"][x.id]["old"] for look in looks]
        if set(said) != {NO}:
            of[said[0] if len(set(said)) == 1 else UNSURE].update(dict.fromkeys(p for p, _ in x.at))
    sure, new = of[HOUSE], offered.titled_new
    return (tuple(p for p in sure if p not in new), tuple(p for p in of[UNSURE] if p not in sure), tuple(p for p in sure if p in new), tuple(p for p in of[OUTLINE] if p not in sure and p not in of[UNSURE]))


def no_answer(offered: Offer) -> Found:
    """The AI gave nothing we can use: nobody judged a drawing whose words speak of what is there now, so each may show it. None of them
    stops a floor: a note such as "Existing wall retained" stands on many a new plan."""
    maybe = tuple(dict.fromkeys(p for x in offered.lines if x.is_drawn and speaks(x.words, "old") for p, _ in x.at))
    return Found(None, maybe_old=maybe, why="The AI gave no answer that we can use, so nothing is offered.",
                 unread=offered.unread, blank=offered.blank, priced=offered.priced, drawn=offered.drawn)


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
    kind, (old, maybe, both_, outline) = a.kind or x.kind, (x.old, x.maybe_old, x.both, x.outline) if a.old is None else (a.old, (), *(tuple(p for p in of if p not in a.old) for of in (x.both, x.outline)))
    is_theirs = kind == x.kind
    return Job(kind, x.because if is_theirs else (), old, BY_PAPERS if is_theirs else BY_PERSON, a.when, maybe, both_, outline, x.no_new_floor if a.old is None else (), a.old is not None)


def without_words(x: Found) -> Found:
    """What may be kept: the file, the page and the place, never the papers' own words."""
    return replace(x, because=tuple(replace(s, words="") for s in x.because))


def saved(x: Found) -> dict:
    return asdict(without_words(x))


def read(x: Mapping) -> Found:
    """`saved`, out of the question's file; also one that an earlier form of this code saved."""
    because = tuple(Said(Page(**s["page"]), tuple(map(tuple, s["boxes"] if "boxes" in s else [s["box"]] if s["box"] else []))) for s in x["because"])
    return Found(x["kind"], because, *(tuple(Page(**p) for p in x.get(k, ())) for k in ("old", "maybe_old", "both", "outline")), x["why"], x["unread"], x["blank"], x.get("priced", 0),
                 tuple(x["down"]) if "down" in x else (PART,) if x.get("part_down") else (), *(tuple(Page(**p) for p in x.get(k, ())) for k in ("no_new_floor", "drawn")))


# ---- in words ----------------------------------------------------------------------------------------------------------------------------------

def says(x: Found) -> tuple[str, ...]:
    return (YES, PUT_RIGHT) if x.kind else (PUT_RIGHT,)


def text(x: Found) -> str:
    """The question, as said to a person: with the papers' words where `x` has them, else with the pages alone."""
    if x.kind:
        first = f"The job is {KINDS[x.kind].words}.{KINDS[x.kind].more}{_not_known(x.kind, x)} The papers say so: {_quoted(x.because)}."
    else:
        first = f"What is the job? {x.why}{f' {_quoted(x.because)}.' if x.because else ''} Is it {'; '.join(k.words for k in KINDS.values())}?"
    down = tuple(f for f in x.down if not (f == DOWN and x.kind == IN_PLACE))                    # said in its first sentence
    ask = " Is that the job? Yes is to the kind of job. The pages are named by their titles, and a title can be wrong: say so if one is." if x.kind else ""
    return " ".join((first, _old_lines(x), left_out(x.kind, down), *_not_read(x))) + ask


HOW = ('"says": "yes", or "put right" with "kind": ' + ", ".join(f'"{k}"' for k in KINDS) + '; and where the pages of the old house are wrong, "old": a list of {"file", "page"}, empty for none.')


def _quoted(of: Sequence[Said]) -> str:
    return "; ".join(dict.fromkeys(f"“{short(x.words)}” ({named(x.page)})" if x.words else named(x.page) for x in of))


def short(words: str) -> str:
    """A long sentence cut at its own ends: from the first piece that speaks of a house or of building work, on for as many whole pieces as
    fit. A piece too long by itself is cut round that word."""
    if len(words.split()) <= MOST_WORDS:
        return words.rstrip(".;")
    pieces = PIECE.split(words)
    first = next((n for n, x in enumerate(pieces) if speaks(x, "job")), 0)
    out = pieces[first].split()
    if len(out) > MOST_WORDS:
        said = min((m.start() for w in WORDS["job"] if (m := w.search(" ".join(out)))), default=0)
        at = max(len(" ".join(out)[:said].split()) - MOST_WORDS // 2, 0)
        return f"... {' '.join(out[at:at + MOST_WORDS])} ..."
    end = first + 1
    while end < len(pieces) and len(out) + len(pieces[end].split()) <= MOST_WORDS:
        out += pieces[end].split()
        end += 1
    return f"{'... ' if first else ''}{' '.join(out).rstrip('.,;:')}{' ...' if end < len(pieces) else ''}"


def named(p: Page) -> str:
    return f"{p.file}, page {p.page}"


def _pages(of: Sequence[Page]) -> str:
    return "; ".join(map(named, of))


def _old_lines(x: Found) -> str:
    today, out = _row(x.kind).old, []
    if x.old:
        out.append(f"By {'its title this page shows' if len(x.old) == 1 else 'their titles these pages show'} {today}, only to compare: {_pages(x.old)}.")
    if x.both:
        out.append(f"By {'its titles this page shows' if len(x.both) == 1 else 'their titles these pages show'} both {today} and the new work: {_pages(x.both)}. We measure only the plan that you box: see that it is the new one.")
    if x.maybe_old:
        out.append(f"{'This page' if len(x.maybe_old) == 1 else 'These pages'} may show {today}: {_pages(x.maybe_old)}. If one does, it is only to compare.")
    if x.old or x.maybe_old:
        out.append(_row(x.kind).measured)
    if x.outline:
        out.append(f"{'This drawing has' if len(x.outline) == 1 else 'These drawings have'} the outline of {today} on it, only to compare: {_pages(x.outline)}. That outline is no part of the work.")
    return " ".join(out) or f"We found no drawing that says it shows {today}. If one does, say which. {_row(x.kind).measured}"


def _not_known(kind: str, x: Found) -> str:
    """What is not known of a new house. Where the papers say that the old one is pulled down, only what we read that does not go with that, and nothing
    where a person chose "a new house" against them: two sentences that fight help nobody."""
    if kind != SOME_NEW or DOWN not in x.down:
        return KINDS[kind].not_known
    return f" {x.why} No number here changes with it." if x.kind == SOME_NEW and x.why else ""


def _row(kind: str | None) -> Kind:
    return KINDS[kind] if kind else NOT_SAID


def as_it_was(kind: str | None) -> str:
    return _row(kind).old


def left_out(kind: str | None, down: Collection[str] = ()) -> str:
    """What is not in the draft. `down`: what the papers say is pulled down; it is said whatever the kind, also of one a person chose against them."""
    row = _row(kind)
    said = f"By the papers {' and '.join({DOWN: 'the old house', PART: 'a part or an outbuilding'}[f] for f in down)} {'are' if len(down) > 1 else 'is'} pulled down, and that work is not in the draft. " if down else ""
    return said + (f"Not in the draft: demolition. The site is taken as cleared.{row.not_measured}" if row.is_cleared else f"Not in the draft: demolition, or taking anything down.{row.not_measured}")


def stands_on_old(job: Job | None, floors: Mapping[str, Page], beside: Iterable[tuple[str, str, Page]] = ()) -> str:
    """Why the sheets question is asked again: a floor is to be read off a page that, as confirmed, shows the old house. Empty: none is. `beside`: the other pages a floor is read with, each by what it is given as."""
    others = [(f"{what} of {floor}", p) for what, floor, p in beside if job and p in job.old]
    return " ".join(f"{named(p)} {'may show' if p in job.maybe_old else 'shows'} {as_it_was(job.kind)}, {'as was confirmed when the job was asked about' if p in job.old else 'and we find no title of a new floor plan on it'}. Which page is the new {name}?"
                    for name, p in (*((n, p) for n, p in floors.items() if p in (*job.old, *job.no_new_floor)), *others)) if job else ""


STAY = 'Give the new page in the sheets answer. Or, if that page is the right one after all, put the job right first: "says": "put right", with its "kind", and "old" without that page.'


def _not_read(x: Found) -> list[str]:
    return [*([f"{x.unread} more page{'s' if x.unread > 1 else ''} may speak of it, and we did not read {'them' if x.unread > 1 else 'it'}: there was too much."] if x.unread else []),
            *([f"{x.blank} page{'s have' if x.blank > 1 else ' has'} no words that code can read, as a scan has none: look at {'them' if x.blank > 1 else 'it'} yourself."] if x.blank else []),
            *([f"We left out {x.priced} page{'s' if x.priced > 1 else ''}, as a price is printed there."] if x.priced else [])]


def _tried(x: Kind) -> str:
    """How far this kind of job was tried. The last sentence but one goes once an estimator has checked a draft of that kind."""
    if x.is_all_new and x.is_tried:
        return ""
    what, (run, scored) = ("New houses", NEW_HOUSES) if x.is_all_new else ("Work on an old building", OLD_BUILDINGS)
    if not run or not scored or x == KINDS[SOME_NEW]:         # no real run was ever called "a new house", with the rest not known
        return " This kind of job was tried on drawn papers only: please check."
    of = "each" if scored == run else f"{scored} of them"
    return (f" {what}: we have run this on {run} real jobs. On {of}, at least some amounts were checked against our own measure. "
            "No estimator has checked one yet. Look at it with more care.")


def notes(job: Job | None, seen: Found, floors: Mapping[str, Page], beside: Iterable[tuple[str, str, Page]] = (), not_apart: str = NOT_APART) -> list[str]:
    """What the draft's first sheet says of it, first of all: the papers by file and page, never their words. `job` None: nobody confirmed it. `floors`: the page each was read off; `beside`: the other
    pages it was read with, each by what it was given as. A page that was used is told as used, once, with all it was used for, and is in no list of pages not measured."""
    found_, because = without_words(seen), _quoted(without_words(seen).because) if job and job.because else ""
    if job is None:
        seems = f"The papers seem to say: {KINDS[found_.kind].words}. {_quoted(found_.because)}." if found_.kind else f"{found_.why}{f' {_quoted(found_.because)}.' if found_.because else ''}"
        out = [f"WHAT THE JOB IS WAS NOT CONFIRMED: nobody said whether it is a new house, an extension or a refurbishment. {seems}"]
    else:
        row = KINDS[job.kind]
        out = [(f"The job: {row.words}, {'by the papers, confirmed' if job.by == BY_PAPERS else 'by your answer'} ({job.answered})."
                f"{f' The papers: {because}.' if because else ''}{_tried(row)}{_not_known(job.kind, found_)}")]
    kind, old, maybe, both_, outline = (job.kind, job.old, job.maybe_old, job.both, job.outline) if job else (None, (), (*found_.old, *found_.maybe_old), found_.both, found_.outline)
    out += [left_out(kind, found_.down), *([not_apart] if job and not job.is_all_new else []), *([] if job else _not_read(found_))]
    used: dict[Page, dict[str, list[str]]] = {}
    for what, floor, p in (*(("plan", name, p) for name, p in floors.items()), *beside):
        used.setdefault(p, {}).setdefault(what, []).append(floor)
    by = "your answer" if job and job.is_old_said else "their titles"
    for word, of, end in ((f"by {by} show", old, "only to compare, not measured"), ("may show", maybe, "and that no floor was read with")):
        if left := [p for p in of if p not in used]:
            out.append(f"Pages that {word} {as_it_was(kind)}, {end}: {_pages(left)}.")
    if left := [p for p in both_ if p not in used]:
        out.append(f"Pages that show both {as_it_was(kind)} and the new work, by their titles, and that no floor was read with: {_pages(left)}.")
    if left := [p for p in outline if p not in used]:
        out.append(f"Drawings with the outline of {as_it_was(kind)} on them, only to compare, and that no floor was read with: {_pages(left)}.")
    for p, of in used.items():
        uses = _and([f"the {what} of {_and(list(dict.fromkeys(names)))}" for what, names in of.items()])
        if p in (*old, *maybe):
            out.append(f"CHECK: {named(p)} {'shows' if p in old else 'may show'} {as_it_was(kind)}. It was used as {uses}.")
        elif p in both_:
            out.append(f"CHECK: {named(p)} shows both {as_it_was(kind)} and the new work. It was used as {uses}: see that what was read there is the new work.")
        elif p in outline:
            out.append(f"CHECK: {named(p)} has the outline of {as_it_was(kind)} on it, only to compare. The sheet itself was used, as {uses}: see that none of its lines was taken for a wall.")
        elif "plan" not in of:                                # a floor's own plan is told where the floor is
            out.append(f"Also read: {named(p)}, {uses}.")
    return out


def _and(of: Sequence[str]) -> str:
    return of[0] if len(of) == 1 else f"{', '.join(of[:-1])} and {of[-1]}"


__all__ = ["FACTS", "HOW", "KINDS", "OLD", "STAY", "Found", "Job", "Look", "Said", "as_it_was", "confirmed", "found", "kind_of", "named", "no_answer", "notes", "read", "refused", "saved", "says", "stands_on_old", "text", "without_words"]
