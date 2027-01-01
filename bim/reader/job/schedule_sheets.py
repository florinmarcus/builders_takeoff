"""Which pages of a job print the sizes of its doors and windows, and which of two printed sizes is an opening's: the one as wide as it is drawn
(design: architecture/design/reader-windows.md, "Which sheets print the sizes"). Nothing here reads a page's title to find it, and no sheet wins by a date.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations, groupby, pairwise
from pathlib import Path

from bim.bimmodel.elements import Line
from bim.reader.job import door_schedule as ds
from bim.reader.job.door_tags import HOLE_M, ROOM_M, printed_size
from bim.reader.job.opening_schedule import (
    HOLE,
    OFF,
    SIDES,
    TWICE,
    Row,
    Said,
    _doubtful,
    its_own,
    read_lines,
    read_rows,
    unsure,
)
from bim.reader.job.opening_tags import MARK, WORDS, key

SAME_M = 0.001                # two printed sides this near are one
PRICE, ASIDE = (re.compile("|".join(WORDS[n]), re.IGNORECASE) for n in ("price", "elsewhere"))
TITLES = {side: re.compile(rf"\b(?:{'|'.join(WORDS[side])})\b", re.IGNORECASE) for side in ("inside", "outside")}
OTHER, OURS = (re.compile(rf"\b(?:{'|'.join(WORDS[n])})\b", re.IGNORECASE) for n in ("something_else", "ours"))
LIST = re.compile(r"\b(?:schedules?|lists?|tables?|sizes?)\b", re.IGNORECASE)
TITLE = re.compile(rf"(?=.*\b(?:{'|'.join(WORDS['plain'])})\b).*\bschedules?\b", re.IGNORECASE)
NAMED = {HOLE: "structural opening", "frame": "frame", "leaf": "leaf", "clear": "clear opening", "": ""}
# a door number with no letter before it, in any way of writing one: "101", "1.01", "101-A"
PLAIN_NO = re.compile(r"\d[\dA-Za-z]{0,7}(?:[ ./_-]{1,3}[\dA-Za-z]{1,4}){0,4}")
LONG = 8                      # a title has no more words than this


@dataclass(frozen=True)
class Page:
    """A page as its tables' readers take it: paper mm as displayed, y down."""
    file: str
    number: int                           # from 1
    words: tuple[ds.Word, ...]
    rules: tuple[Line, ...]


@dataclass(frozen=True)
class Sheet:
    """A page that prints sizes. `title`: "inside" or "outside", when a heading of it says which doors it is for. `copies`: the pages that print the same, by file and number."""
    file: str
    page: int
    rows: Mapping[str, Row]
    title: str = ""
    copies: tuple[tuple[str, int], ...] = ()

    @property
    def name(self) -> str:
        return _at(self.file, self.page)

    @property
    def places(self) -> tuple[tuple[str, int], ...]:
        return (self.file, self.page), *self.copies


@dataclass(frozen=True)
class Out:
    """A page left out, as a pound sign stands on it. `tags`: ours, that it prints a size for, or that stand in a door schedule there."""
    file: str
    page: int
    tags: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        return _at(self.file, self.page)


@dataclass(frozen=True)
class Found:
    sheets: tuple[Sheet, ...] = ()
    doors: tuple[str, ...] = ()                                  # the files that hold a door schedule for a tag of ours
    not_ours: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = ()          # pages that print the same sizes, and their tags, none of them on a plan read
    left_out: tuple[Out, ...] = ()                               # a price is printed there
    something_else: tuple[tuple[str, tuple[str, ...]], ...] = ()  # a page, and tags of ours that a table of rooms, finishes and such prints a size for there: not taken
    doubted: tuple[Sheet, ...] = ()                              # no schedule sheet: a page that prints a doubt or a word of status for a tag of ours, and no size; its rows for our tags
    # pages with a table that may go on from the page before, or rows for tags of ours, under no headings we can read: only the page is told
    headless: tuple[str, ...] = ()
    # a file and page of a door schedule whose doors' numbers have no letter, and those on a plan: its file is among `doors`
    numbered: tuple[tuple[str, int, tuple[str, ...]], ...] = ()
    # a page, and numbers on a plan that stand there under a heading that does not say whose they are: not taken
    bare_no: tuple[tuple[str, tuple[str, ...]], ...] = ()
    looked: int = 0
    blind: tuple[tuple[str, int], ...] = ()                      # the pages with no words

    @property
    def priced(self) -> tuple[str, ...]:
        return tuple(x.name for x in self.left_out)

    @property
    def no_words(self) -> int:
        return len(self.blind)

    def said(self) -> list[str]:
        """What a person is told of the search. No amount is ever in it."""
        one = self.no_words == 1
        pages = f"{self.looked} page{'' if self.looked == 1 else 's'}"
        if self.no_words:
            pages += f"; {self.no_words} of them {'has' if one else 'have'} no words and {'was' if one else 'were'} not read ({_pages(self.blind)})"
        had = {x for s in self.sheets for x in s.places}
        count = len(self.sheets) + sum((file, page) not in had for file, page, _ in self.numbered)
        out = [f"{count} schedule sheet{'' if count == 1 else 's'} found on {pages}" if count else f"no schedule found on {pages}"]
        out += [f"{_at(file, page)}: a door schedule whose door numbers have no letter: {', '.join(tags)}" for file, page, tags in self.numbered]
        return [*out, *self._asked(), *self._shut()]

    def _asked(self) -> list[str]:
        out = [f"{'; '.join(names)}: sizes for {', '.join(tags)}, and none of them is on a plan read: is it of something else, or is a plan missing?"
               for names, tags in self.not_ours]
        out += [f"{name}: a table of something else (rooms, finishes and such) prints sizes for {', '.join(tags)}: not taken; is that right?"
                for name, tags in self.something_else]
        out += [f"{'; '.join(_at(*x) for x in s.places)}: no size we can read for {', '.join(r.mark for r in s.rows.values())}, "
                "and a doubt or a word of status, which goes with the size" for s in self.doubted]
        out += [f"{name}: a table there has no headings we can read, and may go on from the page before; its rows may not be read: "
                "please give the sizes of the doors and windows in it" for name in self.headless]
        return out + [f"{name}: {', '.join(tags)} stand in a table of door sizes under a heading that does not say whose numbers they are: "
                      "are these the doors' numbers? The table is not taken" for name, tags in self.bare_no]

    def _shut(self) -> list[str]:
        of = [(x.file, x.page) for x in self.left_out]
        out = [f"{len(of)} page{'' if len(of) == 1 else 's'} left out, as a price is printed there: {_pages(of)}"] if of else []
        return out + [f"{x.name}: left out, as a price is printed there, and it prints sizes, or rows of a door schedule, for {', '.join(x.tags)}: "
                      "we do not read it; its sizes stay a question" for x in self.left_out if x.tags]


@dataclass(frozen=True)
class Picked:
    """The row that is this opening's. `how`: why this one, where the sheets differ. `why`: the question, when none of them is; the row then has no size.
    `frame`: the size of the window or door itself, width and height, where its structural opening is what is used."""
    row: Row | None
    how: str = ""
    why: str = ""
    frame: tuple[float | None, float | None] | None = None

    @property
    def used(self) -> str:
        """Which of its sizes is held, in words."""
        of = {x.of for x in self.row.sizes} if self.row else set()
        what = NAMED[HOLE] if HOLE in of else NAMED.get(of.pop(), "") if len(of) == 1 else ""
        own = " x ".join(f"{v:.3f}" for v in self.frame or () if v is not None)
        return what and f"the size is the {what}'s" + (f"; its frame is {own} m" if own else "")


@dataclass(frozen=True)
class _Option:
    sheet: str
    width: float | None
    height: float | None
    title: str = ""
    row: object = field(default=None, compare=False)
    said: Said | None = field(default=None, compare=False)

    def says(self) -> str:
        sides = [f"{v:.3f} m {n}" for v, n in ((self.width, "wide"), (self.height, "high")) if v is not None]
        return f"{self.sheet} prints {' and '.join(sides)}"


# ---- which pages ------------------------------------------------------------------------------------------------

def left_out(pages: Sequence[Page]) -> set[tuple[str, int]]:
    """The pages with a pound sign. One shuts its own page, never its file; a word such as "quote" or "price" shuts nothing."""
    return {(p.file, p.number) for p in pages if PRICE.search(" ".join(w[0] for w in p.words))}


def empty(page: Page) -> Page:
    return replace(page, words=(), rules=())


def _heading(line: str) -> bool:
    """Short, and pointing to no other sheet."""
    return len(line.split()) <= LONG and not ASIDE.search(line)


def find(pages: Iterable[Page], tags: Collection[str], numbers: Collection[str] = ()) -> Found:
    """`tags`: the keys of the tags on every plan of the job. `numbers`: the plain numbers printed there; one counts only as a door's number in a door schedule.
    The pages of one file come one after the other, and only one file is held at a time."""
    got = _Search(tags, numbers)
    for _, its in groupby(pages, key=lambda p: p.file):
        ds._tables_of.cache_clear()                                            # one file's tables at a time, too
        got.look(list(its))
    not_ours = tuple((tuple(_at(*x) for x in s.places), tuple(r.mark for r in s.rows.values())) for s in one_of_each(got.others))
    return Found(tuple(one_of_each(got.sheets)), tuple(got.doors), not_ours, tuple(got.shut), tuple(got.aside), tuple(one_of_each(got.doubted)),
                 tuple(got.headless), tuple(got.numbered), tuple(got.bare_no), got.looked, tuple(got.blind))


@dataclass
class _Search:
    """What `find` has found so far, by the fields of `Found`."""
    tags: Collection[str]
    numbers: Collection[str]
    sheets: list[Sheet] = field(default_factory=list)
    others: list[Sheet] = field(default_factory=list)
    doors: list[str] = field(default_factory=list)
    shut: list[Out] = field(default_factory=list)
    aside: list = field(default_factory=list)
    doubted: list[Sheet] = field(default_factory=list)
    headless: list[str] = field(default_factory=list)
    numbered: list = field(default_factory=list)
    bare_no: list = field(default_factory=list)
    looked: int = 0
    blind: list = field(default_factory=list)

    def look(self, here: list[Page]) -> None:
        """The pages of one file."""
        self.looked += len(here)
        self.blind += [(p.file, p.number) for p in here if not p.words]
        out, read = left_out(here), _doors_on(here)
        good = [empty(p) if (p.file, p.number) in out else p for p in here]          # one left out between two others ends a table
        on: list[tuple[float, ...]] = []                                       # the uprights of the tables that a next page may go on from
        plain = False                                                          # a door schedule with numbers that have no letter stands on a page before
        for p, d, every in zip(here, _doors_on(good) if out else read, read, strict=True):
            goes_on = _carried_on(p, on)
            on = [*(on if goes_on else ()), *_headed(p)]
            near = self.numbers if plain else ()
            plain = plain or any(_plain_no(r.mark) for r in every.rows)
            if (p.file, p.number) in out:
                self.shut.append(self._out(p, every))
                continue
            s = read_found(p)
            if goes_on or _headless(p, {k for k in self.tags if k not in s.rows}, d.boxes, near):
                self.headless.append(s.name)
            self._sizes(p, s)
            self._doors(p, d)

    def _out(self, p: Page, read: ds.OnPage) -> Out:
        has = {k: r.mark for k, r in read_found(p).rows.items() if _sized(r) and k in self.tags}
        return Out(p.file, p.number, tuple((has | {key(r.mark): r.mark for r in read.rows if key(r.mark) in self.tags}).values()))

    def _sizes(self, p: Page, s: Sheet) -> None:
        """What the openings' reader read there."""
        if not_it := tuple(r.mark for k, r in read_sheet(_words_in(p, _something_else(p), True)).rows.items() if _sized(r) and k in self.tags):
            self.aside.append((s.name, not_it))
        sized = {k: r for k, r in s.rows.items() if _sized(r)}
        if any(key(r.mark) in self.tags for r in sized.values()):
            self.sheets.append(s)
            return
        if sized:
            self.others.append(replace(s, rows=sized))
        if said := {k: r for k, r in s.rows.items() if key(r.mark) in self.tags and (r.status or unsure([(s.name, r)]))}:
            self.doubted.append(replace(s, rows=said))

    def _doors(self, p: Page, d: ds.OnPage) -> None:
        """What the doors' reader read there. A plain number's size may not be read yet: the AI may still say what a heading means."""
        nos = [r for r in d.rows if _plain_no(r.mark)]
        sure = [r for r in nos if ds.NOT_SAID not in r.unread]
        mine, unsaid = (tuple(dict.fromkeys(r.mark for r in of if key(r.mark) in self.numbers)) for of in (sure, [r for r in nos if r not in sure]))
        if unsaid:
            self.bare_no.append((_at(p.file, p.number), unsaid))
        if mine:
            self.numbered.append((p.file, p.number, mine))
        elif nos and not unsaid:
            self.others.append(Sheet(p.file, p.number, {key(r.mark): Row(r.mark) for r in nos}))
        if (mine or any(key(r.mark) in self.tags for r in d.rows)) and p.file not in self.doors:
            self.doors.append(p.file)


def _doors_on(pages: Sequence[Page]) -> list[ds.OnPage]:
    """What the doors' reader reads on each of these pages, in order."""
    out: list[ds.OnPage] = []
    ds.read_pages(((p.words, p.rules) for p in pages), choose=False, each=out)
    return out


# ---- a table that may go on overleaf: it is not read, and its page is named -----------------------------------------

def _grids(page: Page) -> list[tuple[tuple[float, ...], list[list[str]]]]:
    """Each table's uprights, and what the cells of each of its rows print."""
    out = []
    for t in ds._tables(page.rules):
        xs = tuple(sorted({min(f[1] for f in t.flat), *t.xs, max(f[2] for f in t.flat)}))
        out.append((xs, [[" ".join(ds._cell(page.words, xa, ya, xb, yb).split()) for xa, xb in pairwise(xs)] for ya, yb in pairwise(t.ys)]))
    return out


def _heads(cells: Sequence[str]) -> bool:
    """A row of headings, with one of a size: two cells at least, no size in any and no doubt."""
    here = [ds._column(c) for c in cells if c]
    return len(here) > 1 and any(c.side or c.kind in ds.SIZED for c in here) and not any(re.search(r"\d{3}", c) or _doubtful(c) for c in cells)


def _headed(page: Page) -> list[tuple[float, ...]]:
    """The uprights of each table with a heading of a size, but those of something else."""
    return [xs for xs, rows in _grids(_words_in(page, _something_else(page), False)) if any(map(_heads, rows))]


def _carried_on(page: Page, before: Sequence[Sequence[float]]) -> bool:
    """Its first table stands on the same uprights as one with headings on a page before, and its first line is neither
    headings nor a title: it may go on from that."""
    if not before or not (tables := _grids(page)):
        return False
    xs, rows = tables[0]
    first = next((r for r in rows if any(r) and not _names_schedule(r)), None)
    return first is not None and not _heads(first) and any(
        len(xs) == len(o) and all(abs(a - b) <= 2 * ds.NEAR_MM for a, b in zip(xs, o, strict=True)) for o in before)


def _names_schedule(cells: Sequence[str]) -> bool:
    """A line alone in one cell that is the title of a table, and no doubt: "Window schedule continued"."""
    return sum(map(bool, cells)) == 1 and bool(re.search(r"\b(?:schedules?|continued)\b", " ".join(cells), re.IGNORECASE)) and not any(map(_doubtful, cells))


def _headless(page: Page, tags: Collection[str], read: Sequence[ds.Box], numbers: Collection[str]) -> bool:
    """A row there prints one of these tags, or of the plain `numbers`, beside a size or a word of doubt, and neither reader took it:
    nothing says what its columns are."""
    aside = _something_else(page)
    for t in ds._tables(page.rules) if tags or numbers else ():
        xs = sorted({min(f[1] for f in t.flat), *t.xs, max(f[2] for f in t.flat)})
        if any(b[1] <= t.ys[0] and t.ys[-1] <= b[3] and b[0] <= t.xs[0] <= b[2] for b in aside):
            continue
        rooms: set[int] = set()                                                # the columns that say, in any row above, that they are of rooms and such
        for ya, yb in pairwise(t.ys):
            if any(b[1] <= (ya + yb) / 2 <= b[3] and b[0] <= (xs[0] + xs[-1]) / 2 <= b[2] for b in read):
                continue
            cells = [" ".join(ds._cell(page.words, xa, ya, xb, yb).split()) for xa, xb in pairwise(xs)]
            size = {i for i, c in enumerate(cells) if ds.SIZE.search(c) or ds._number(c) is not None or _doubtful(c)}
            if any(MARK.fullmatch(key(c)) and key(c) in tags for c in cells) and size:
                return True
            if any(_plain_no(c) and key(c) in numbers and i not in rooms and size - {i} for i, c in enumerate(cells)):
                return True
            rooms |= {i for i, c in enumerate(cells) if OTHER.search(c)}
    return False


def _plain_no(mark: str) -> bool:
    """A door number that is no tag by itself, for it has no letter before its figures."""
    return PLAIN_NO.fullmatch(mark.strip()) is not None and not MARK.fullmatch(key(mark))


def _at(file: str, number: int) -> str:
    return f"{Path(file).name}, page {number}"


def _pages(of: Iterable[tuple[str, int]]) -> str:
    """Pages by file, those in a row together: "a.pdf, pages 1, 3 to 7"."""
    out = []
    for file, its in groupby(of, key=lambda x: x[0]):
        runs: list[list[int]] = []
        for n in sorted(n for _, n in its):
            if runs and n == runs[-1][-1] + 1:
                runs[-1].append(n)
            else:
                runs.append([n])
        named = [f"{r[0]} to {r[-1]}" if len(r) > 2 else ", ".join(map(str, r)) for r in runs]
        out.append(f"{Path(file).name}, page{'s' if sum(map(len, runs)) > 1 else ''} {', '.join(named)}")
    return "; ".join(out)


def read_sheet(page: Page) -> Sheet:
    return Sheet(page.file, page.number, read_rows([(page.words, page.rules)]), _title(page.words))


def read_found(page: Page) -> Sheet:
    """A page the finder looks at: without its tables of something else. A page a person lists is read whole."""
    return read_sheet(_words_in(page, _something_else(page), False))


def _words_in(page: Page, boxes: Sequence[ds.Box], inside: bool) -> Page:
    """The page with only the words in these boxes, or only those in none."""
    return replace(page, words=tuple(w for w in page.words if any(_in(w, b) for b in boxes) == inside))


def _in(w: ds.Word, b: ds.Box) -> bool:
    x, y = ds._mid(w)
    return b[0] <= x <= b[2] and b[1] <= y <= b[3]


def _something_else(page: Page) -> list[ds.Box]:
    """Where the tables stand that say they are of rooms, finishes, revisions and such, and nowhere speak of a window or a door. A table that says neither is no such."""
    tables = [(t, (min(f[1] for f in t.flat), t.ys[0], max(f[2] for f in t.flat), t.ys[-1])) for t in ds._tables(page.rules)]
    out = []
    for t, box in tables:
        above = [w for w in page.words if _in(w, (box[0], box[1] - ds.HEAD_MM, box[2], box[1])) and not any(_in(w, b) for _, b in tables)]
        mine = [w for w in page.words if _in(w, box)]
        if mine and not OURS.search(" ".join(w[0] for w in (*above, *mine))) and _says_other(t, box, read_lines(above), mine):
            out.append(box)
    return out


def _says_other(t: ds._Table, box: ds.Box, title: list[str], words: Sequence[ds.Word]) -> bool:
    xs = sorted({box[0], *t.xs, box[2]})
    rows = [[" ".join(ds._cell(words, xa, ya, xb, yb).split()) for xa, xb in pairwise(xs)] for ya, yb in pairwise(t.ys)]
    n = next((n for n, r in enumerate(rows) if any(ds._column(c).side for c in r) and not any(re.search(r"\d{3}", c) for c in r)), None)
    if n is None:
        return False
    title = [*title, *(c for r in rows[:n] if sum(map(bool, r)) == 1 for c in r if c)]             # a title may stand in the table's first row
    sized = [c for c in rows[n] if ds._column(c).side]
    named = [c for c in rows[n] if (x := ds._column(c)).kind == "mark" and x.sure]                 # "Room, Ref": the tags are under "Ref", though "Bed 1" looks like one
    tags = named or [c for i, c in enumerate(rows[n]) if any(key(r[i]) and MARK.fullmatch(key(r[i])) for r in rows[n + 1:])]
    return any(_is_title(x) for x in title) or any(OTHER.search(c) for c in tags[:1]) or all(OTHER.search(c) for c in sized)


def _is_title(line: str) -> bool:
    """It names something else as what the table is of: "Room schedule", "Floor finishes". "Living room" does not: a table under a drawing's name."""
    here = set(ds._plain(OTHER.sub(" ", line)).split())
    return bool(OTHER.search(line)) and _heading(line) and (bool(LIST.search(line)) or here <= set(ds.WORDS["title"]))


def one_of_each(sheets: Iterable[Sheet]) -> list[Sheet]:
    """Sheets that print the same for the same tags are one: the first, with the others' places."""
    out: dict[frozenset, Sheet] = {}
    for s in sheets:
        same = s.title, frozenset((k, frozenset((x.of, x.width, x.height, x.known) for x in (*r.sizes, *r.aside)), r.doubts, r.status) for k, r in s.rows.items())
        old = out.get(same)
        out[same] = s if old is None else replace(old, copies=tuple(x for x in dict.fromkeys((*old.places, *s.places)) if x != (old.file, old.page)))
    return list(out.values())


def _sized(r: Row) -> bool:
    """It prints a size for its tag, or two."""
    return bool(r.sizes) or TWICE in r.doubts


def _title(words: Sequence[ds.Word]) -> str:
    """Which doors a heading says the page is for. Two that differ say nothing; "see the internal door schedule" is no heading."""
    lines = [t for t in read_lines(words) if TITLE.search(t) and _heading(t)]
    said = {side for side, way in TITLES.items() for t in lines if way.search(t)}
    return said.pop() if len(said) == 1 else ""


# ---- one of two sizes ---------------------------------------------------------------------------------------------

def all_rows(sheets: Iterable[Sheet]) -> dict[str, Row]:
    """Every tag the sheets print, by its key, with the size they agree on, if they do."""
    sheets = list(sheets)
    return {k: r for k in dict.fromkeys(k for s in sheets for k in s.rows) if (r := pick(k, sheets, None).row)}


def pick(tag: str, sheets: Iterable[Sheet], drawn: tuple[float, float] | None, side: str = "") -> Picked:
    """The row of this tag that is the opening's, with the one size the sheets agree on or the drawing picks. `drawn`: the least and the most it is wide on the plan.
    `side`: "inside" or "outside", which title is its own. What puts the size in doubt is `unsure`'s to say, over every sheet that prints the tag."""
    has = [(s, s.rows[tag]) for s in sheets if tag in s.rows]
    if not has:
        return Picked(None)
    mark, rows = has[0][1].mark, [r for _, r in has]
    status, aside = (tuple(dict.fromkeys(x for r in rows for x in getattr(r, of))) for of in ("status", "aside"))
    doubts = unsure((s.name if len(has) > 1 else "", r) for s, r in has)
    twice = [s.name for s, r in has if TWICE in r.doubts]
    also = "".join(f"; {d}" for d in doubts if TWICE not in d)                     # a size nobody can hold yet may be chosen by its answer: what is unsure of it is said with the question
    if twice:
        return Picked(Row(mark, status=status), why=f"{' and '.join(twice)}: {TWICE}{also}")
    options = [o for s, r in has for o in _options(s, r)]
    if not options:
        return Picked(Row(mark, (), doubts, status, tuple(x for x in aside if len(has) == 1 or not x.of)))           # one with a name is among the doubts
    holes = [o for o in options if o.said.of == HOLE]
    options = [o for o in options if o.said.of in (HOLE, "") or not any(_goes_in(o, h) for h in holes)]
    group, how, why = _choose(mark, options, drawn, side)
    if not group:
        return Picked(Row(mark, status=status), how, why + also)
    got = _best(group)
    size = replace(got.said, **{x: next((getattr(o, x) for o in group if o.said.of == got.said.of and getattr(o, x) is not None), None) for x in SIDES if getattr(got, x) is None})
    rest = [x for r in rows for x in r.sizes if x != got.said]
    told = [replace(x, known=True) for x in (size, *aside, *rest)]                # a word not known is among the doubts by now, with its sheet
    return Picked(Row(mark, (told[0],), doubts, status, tuple(dict.fromkeys(told[1:]))), how, why, _frame(size, group, rows))


def _options(s: Sheet, r: Row) -> list[_Option]:
    """What this sheet prints for the tag: each size of its structural opening; where it names none, each size."""
    return [_Option(s.name, x.width, x.height, s.title, r, x) for x in its_own(r)]


def _frame(size: Said, group: Sequence[_Option], rows: Sequence[Row]) -> tuple[float | None, float | None] | None:
    """The window's or door's own frame, where the size held is its structural opening's: the one beside that size, else one on another sheet that goes into it."""
    if size.of != HOLE:
        return None
    hole = _Option("", size.width, size.height)
    beside = [x for o in group for x in o.row.sizes if x.of == "frame"]
    others = [x for r in rows for x in r.sizes if x.of == "frame" and _goes_in(_Option("", x.width, x.height), hole)]
    return next(((x.width, x.height) for x in (*beside, *others)), None)


def pick_door(mark: str, files: Mapping[str, Mapping[str, ds.Row]], leaves: int, drawn: float | None, gap: float | None) -> tuple[ds.Row, str]:
    """The same for an inside door's row, over the files that print its mark, and why this one where they differ. Its width is held against the leaf drawn, or the
    break in the wall. Where nothing picks, the row holds no size and `unread` is the question. `notes`: what puts its size in doubt on any of them (`unsure`)."""
    has = [(f, rows[mark]) for f, rows in files.items() if mark in rows]
    if len({r for _, r in has}) == 1:
        return has[0][1], ""
    row, how, why = _door(mark, has, leaves, drawn, gap)
    return replace(row, unread=why, notes=unsure(has)), how


def _door(mark: str, has: Sequence[tuple[str, ds.Row]], leaves: int, drawn: float | None, gap: float | None) -> tuple[ds.Row, str, str]:
    """(the row, how it was picked, the question)."""
    told, bare = [(f, r) for f, r in has if _holds(r)], [(f, r) for f, r in has if not _holds(r)]
    twice = [f for f, r in has if ds.TWICE in r.unread and not _holds(r)]
    if twice or not told:
        return ds.said_by_all([r for _, r in has], sizes=False), "", "; ".join(_marks_differ(has))             # which file prints it twice, `unsure` says
    options = []
    for f, r in told:
        s = printed_size(r, leaves, drawn, gap)
        leaf = s.leaf_w if s.leaf_w is not None and (drawn is not None or s.hole_w is None) else None
        options.append(_Option(f, leaf if leaf is not None else s.hole_w, s.leaf_h if leaf is not None else s.hole_h, row=r))
    wide = drawn if drawn is not None else gap
    group, how, why = _choose(mark, options, None if wide is None else (wide, wide), "inside")
    if not group:
        return ds.said_by_all([r for _, r in has], sizes=False), "", "; ".join((why, *_marks_differ(has)))
    heard = [*((o.sheet, o.row) for o in group), *bare]                          # a sheet with no size for it may still say its rooms and its fire mark
    got, all_say = _best(group).row, ds.said_by_all([r for _, r in heard])
    differ = len({replace(o.row, unread="", notes=()) for o in group}) > 1                                       # one size, and a hole, rooms or fire marks that differ
    held, apart = _what_all_say(got, group)
    apart += _marks_differ(heard)
    why = f"{' and '.join(f for f, _ in heard)} print two different rows for {mark}" + "".join(f"; {x}" for x in apart)
    return replace(held, rooms=all_say.rooms, fire=all_say.fire), how, why if differ or apart else ""


def _marks_differ(rows: Sequence[tuple[str, ds.Row]]) -> list[str]:
    """The rooms and the fire mark the files print for one tag, where they differ: none is held then, and the question says who prints what."""
    out = []
    for of, what in (("rooms", "its rooms"), ("fire", "its fire mark")):
        says = {f: v for f, r in rows if (v := getattr(r, of)) not in ((), "not said")}
        if len(set(says.values())) > 1:
            out.append(f"{what}: " + ", ".join(f"{f} prints {v if of == 'fire' else ' / '.join(v)}" for f, v in sorted(says.items())))
    return out


def _what_all_say(got: ds.Row, group: Sequence[_Option]) -> tuple[ds.Row, list[str]]:
    """The row with every size that the sheets of the group print and agree on, whichever sheet prints it; one they differ in is not held, and is said with its
    sheets. The group agrees on the one size it was picked by; the hole beside a leaf, or the leaf in a hole, was not looked at."""
    apart = []

    def one(what, values):
        """`values`: (sheet, value) of each that prints it."""
        if values and max(v for _, v in values) - min(v for _, v in values) <= SAME_M:
            return min(v for _, v in values)
        if values:
            apart.append(f"{what}: " + ", ".join(f"{f} prints {v:.3f} m" for f, v in sorted(values)))
        return None
    hole = {of: one(f"the hole's {side}", [(o.sheet, v) for o in group if (v := getattr(o.row, of)) is not None]) for of, side in (("hole_w", "width"), ("hole_h", "height"))}
    has = [o for o in group if o.row.leaves]
    leaves, leaf_is = got.leaves, got.leaf_is
    if len({len(o.row.leaves) for o in has}) == 1:
        before = len(apart)
        leaves = tuple(tuple(one(f"the leaf's {side}", [(o.sheet, v) for o in has if (v := o.row.leaves[n][i]) is not None]) for i, side in enumerate(("width", "height")))
                       for n in range(len(has[0].row.leaves)))
        said = {o.row.leaf_is for o in has} - {"not told"}
        leaves, leaf_is = (leaves, said.pop() if len(said) == 1 else "not told") if len(apart) == before else ((), "not told")
    elif has:
        apart.append("the leaves: " + ", ".join(f"{f} prints {n}" for f, n in sorted((o.sheet, len(o.row.leaves)) for o in has)))
        leaves, leaf_is = (), "not told"
    return replace(got, **hole, leaves=leaves, leaf_is=leaf_is, chosen=not apart), apart


def _holds(r: ds.Row) -> bool:
    return bool(r.leaves) or r.hole_w is not None or r.hole_h is not None


def other_sizes(mark: str, row: ds.Row, sheets: Iterable[Sheet], drawn: float | None, gap: float | None) -> str:
    """The question when a card or a table that is no door schedule prints another size for this inside door, one that fits it as drawn too, or puts it in doubt.
    "" when none does. A size that does not fit is another opening's: an outside door may have the same tag. `sheets`: without the rows the door schedule's reader
    has read (`rest_of`), whose doubts are in this row already."""
    least, most = (drawn, drawn + ROOM_M) if drawn is not None else (gap, gap) if gap is not None else (None, None)
    holes = [_Option("the door schedule", row.hole_w, row.hole_h)] if row.hole_w is not None or row.hole_h is not None else []
    own = [_Option("the door schedule", *x) for x in row.leaves]
    if len(own) == 2:                                                          # or both leaves as one size
        own.append(_Option("the door schedule", own[0].width + own[1].width, own[0].height))
    mine = [*holes, *own]
    out, doubts = [], []
    for s, r in ((s, s.rows[key(mark)]) for s in sheets if key(mark) in s.rows):
        options = _options(s, r)
        fit = [o for o in options if o.width is None or least is None or least * (1 - OFF) <= o.width <= most * (1 + OFF)]
        out += [o.says() for o in fit if not _of_this_door(o, holes, own)]
        if fit or not options:
            doubts += unsure([(s.name, r)])
    if not out:
        return "; ".join(dict.fromkeys(doubts))
    return "; ".join(dict.fromkeys(doubts)) + ("; " if doubts else "") + _not_its(mark, mine, out)


def _of_this_door(o: _Option, holes: Sequence[_Option], own: Sequence[_Option]) -> bool:
    """A printed size and the door schedule's say one thing: hole with hole and leaf with leaf the same, a leaf or a frame that goes into the hole."""
    same = {HOLE: holes, "leaf": own}.get(o.said.of) or ()
    return any(_agree(o, m) for m in same or (*holes, *own)) or (not same and (any(_goes_in(o, h) for h in holes) or any(_goes_in(x, o) for x in own)))


def _not_its(mark: str, mine: Sequence[_Option], out: Sequence[str]) -> str:
    return f"the sheets print different sizes for {mark}: {'; '.join([*(m.says() for m in mine[:1]), *dict.fromkeys(out)])}. Which is right?" if mine else f"{'; '.join(dict.fromkeys(out))} for {mark}, and no size of a door schedule is held: is that its size?"


def by_file(files: Mapping[str, Mapping[str, ds.Row]]) -> tuple[dict[str, dict[str, ds.Row]], dict[str, ds.Row]]:
    """Door schedules of several files: each file's rows, a mark spelled as in the first file that prints it (ID01 is ID.01), and every mark once: where the
    files differ it has no size, and says so."""
    out: dict[str, dict[str, ds.Row]] = {}
    spelled: dict[str, set[str]] = defaultdict(set)
    for f, rows in files.items():
        keys = Counter(map(key, rows))
        named = {m: next(iter(old)) if len(old := spelled.get(key(m), ())) == 1 == keys[key(m)] else m for m in rows}
        out[f] = {named[m]: replace(r, mark=named[m]) for m, r in rows.items()}
        for m in named.values():
            spelled[key(m)].add(m)
    every = {}
    for m in dict.fromkeys(m for rows in out.values() for m in rows):
        has = [rows[m] for rows in out.values() if m in rows]
        every[m] = has[0] if len(set(has)) == 1 else replace(ds.said_by_all(has, sizes=False), unread="the sheets print this mark with different rows")
    return out, every


Bands = dict[tuple[str, int], list[ds.Box]]


def read_doors(files: Mapping[str, Sequence[tuple[Sequence[ds.Word], Sequence[Line]]]], kinds: Mapping[str, Mapping[str, str]], choose: bool = False) -> tuple[dict[str, dict[str, ds.Row]], Bands]:
    """The door schedules of each file; and by file and page, where the rows read there stand: the cards' reader reads those pages too (`rest_of`).
    `kinds`: what the AI said of each file's headings; `choose`: as in `read_pages`."""
    out: dict[str, dict[str, ds.Row]] = {}
    bands: Bands = {}
    for f, its in files.items():
        taken: list[list[ds.Box]] = []
        out[f] = ds.read_pages(its, kinds.get(f), taken=taken, choose=choose)
        bands |= {(f, n): boxes for n, boxes in enumerate(taken, 1) if boxes}
    return out, bands


def rest_of(page: Page, boxes: Sequence[ds.Box]) -> Sheet:
    """What a page prints besides the door schedule's rows that stand there: a card or another table may put a door's size in doubt on the same page."""
    return read_found(_words_in(page, boxes, False))


def _choose(mark: str, options: Sequence[_Option], drawn: tuple[float, float] | None, side: str) -> tuple[Sequence[_Option], str, str]:
    """(those that are its size, how they were picked, the question): the first or the last is empty."""
    if _one(options):
        return options, "", ""
    every = _say(options)
    if drawn is None:
        return (), "", f"the sheets print different sizes for {mark}: {every}. Which is right?"
    fit = [o for o in options if o.width is None or drawn[0] * (1 - OFF) <= o.width <= drawn[1] * (1 + OFF)]
    if not any(o.width is not None for o in fit):
        return (), "", f"the sheets print different sizes for {mark}, and none is as wide as it is drawn: {every}. Which is right?"
    if _one(fit):
        return fit, f"as wide as drawn: {_say(fit)}; not used: {_say(o for o in options if o not in fit)}", ""
    mine = [o for o in fit if side and o.title == side]
    if mine and _one(mine) and all(o.title for o in fit):
        return mine, f"by its title, {side} doors: {_say(mine)}; not used: {_say(o for o in options if o not in mine)}", ""
    return (), "", f"the sheets print different sizes for {mark}, and the drawing fits more than one: {every}. Which is right?"


def _say(options: Iterable[_Option]) -> str:
    return "; ".join(dict.fromkeys(o.says() for o in options))


def _agree(a: _Option, b: _Option) -> bool:
    return all(x is None or y is None or abs(x - y) <= SAME_M for x, y in ((a.width, b.width), (a.height, b.height)))


def _goes_in(o: _Option, hole: _Option) -> bool:
    """A leaf or a frame that stands in this hole: the two sheets say one thing. One that cannot is another opening's, or another issue's."""
    return all(a is None or b is None or -HOLE_M <= b - a <= ROOM_M for a, b in ((o.width, hole.width), (o.height, hole.height)))


def _one(options: Sequence[_Option]) -> bool:
    return all(_agree(a, b) for a, b in combinations(options, 2))


def _best(options: Sequence[_Option]) -> _Option:
    """Of sheets that agree, the one that prints most; the structural opening's first, then one whose words are all known."""
    return max(options, key=lambda o: (o.said is not None and o.said.of == HOLE, (o.width is not None) + (o.height is not None), o.said is not None and o.said.known))


__all__ = [
    "PLAIN_NO",
    "Found",
    "Page",
    "Picked",
    "Sheet",
    "all_rows",
    "by_file",
    "find",
    "left_out",
    "one_of_each",
    "other_sizes",
    "pick",
    "pick_door",
    "read_doors",
    "read_found",
    "read_sheet",
    "rest_of",
]
