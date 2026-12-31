"""Which pages of a job print the sizes of its doors and windows, and which of two printed sizes is an opening's: the one as wide as it is drawn
(design: architecture/design/bim-reader-job.md, "Which sheets print the sizes"). Nothing here reads a page's title to find it, and no sheet wins by a date.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations, groupby, pairwise
from pathlib import Path
from statistics import median

from bim.bimmodel.elements import Line
from bim.reader.job import door_schedule as ds
from bim.reader.job.door_tags import HOLE_M, ROOM_M, printed_size
from bim.reader.job.opening_schedule import (
    HOLE,
    LABEL,
    OFF,
    PAIR,
    SIDES,
    TWICE,
    Going,
    Row,
    Said,
    _doubtful,
    _lines,
    _marks,
    _named,
    _no_status,
    its_own,
    read_lines,
    read_page,
    unsure,
    word_lines,
)
from bim.reader.job.opening_tags import MARK, WORDS, key

SAME_M = 0.001                # two printed sides this near are one
PRICE, QUOTATION, ASIDE = (re.compile("|".join(WORDS[n]), re.IGNORECASE) for n in ("price", "quotation", "elsewhere"))
TITLES = {side: re.compile(rf"\b(?:{'|'.join(WORDS[side])})\b", re.IGNORECASE) for side in ("inside", "outside")}
OTHER, OURS = (re.compile(rf"\b(?:{'|'.join(WORDS[n])})\b", re.IGNORECASE) for n in ("something_else", "ours"))
LIST = re.compile(r"\b(?:schedules?|lists?|tables?|sizes?)\b", re.IGNORECASE)
TITLE = re.compile(rf"(?=.*\b(?:{'|'.join(WORDS['plain'])})\b).*\bschedules?\b", re.IGNORECASE)
NAMED = {HOLE: "structural opening", "frame": "frame", "leaf": "leaf", "clear": "clear opening", "": ""}
MEASURE, NO_MONEY, FREE = (re.compile(rf"(?<!\w)(?:{'|'.join(w for n in names for w in WORDS[n])})(?!\w)", re.IGNORECASE) for names in (["measure"], ["measure", "no_money", "free"], ["free"]))
PENCE, POUNDS = re.compile(r"\D?(\d[\d,]*\.\d\d)(?!\d)(\D.*)?"), re.compile(r"\d{1,3}(?:,\d{3})+|\d{2,}")          # as an amount is written: "450.00ea", "1,450"
NOT_QUOTED = "a line with a number, not quoted"
PLAIN_NO = re.compile(r"\d[\dA-Za-z]{0,7}(?:[ ./_-]{1,3}[\dA-Za-z]{1,4}){0,4}")          # a door number with no letter before it, in any way of writing one: "101", "1.01", "101-A"
SURE_NO = re.compile(r"\d{1,6}(?:[ ./-]?[A-Za-z])?|\d{1,2}(?:[./-]\d{1,3}){1,3}[A-Za-z]?|\d{3,4}(?:[/-]\d{1,3}|\.\d)[A-Za-z]?")          # one that is written like no amount: "7731ea", "450.00" are none
LONG = 8                      # a title has no more words than this
COST, CHARGE, SUM, UNIT = (re.compile("|".join(w for n in names for w in WORDS[n]), re.IGNORECASE) for names in (["cost"], ["cost", "charge"], ["cost", "charge", "sum"], ["unit"]))
AMOUNT, WHOLE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d\d)?|\d+\.\d\d"), re.compile(r"\d{2,}")
TOTALS = {"ex", "exc", "excl", "inc", "incl", "line", "£", "gbp", "£gbp", ""}          # what may stand beside "total" in the heading of a column of money; "Total area" is none
TOTAL = re.compile("|".join(w for n in ("cost", "sum") for w in WORDS[n]), re.IGNORECASE)          # a line of a quotation that says one ends in its amount: "Total including delivery 450"
NEXT = 10                     # an amount beside "price" in a page's notes stands no further from it, in heights of its figures
REACH = 3                     # a quotation inside a joined set may print its first amount this many pages after its title
BIG = 1.2                     # a file's title is printed this much larger than its page's ordinary words, or is the page's first line,
TOP = 1 / 3                   # and stands in this part of what the page prints
A_PRICE, AN_OFFER, MORE_OF_IT, OF_AN_OFFER, OVERLEAF = "a price is printed there", "it calls itself a quotation and prints an amount", "it is a page of a quotation of several pages", "the file's first page says that it is a quotation", "its table goes on from a page left out"


@dataclass(frozen=True)
class On:
    """What the pages before leave for the first table of a page that goes on from them. `pages`: theirs, in order; `title`: as `Sheet.title`."""
    going: Going | ds._Going              # as the reader of openings, or the doors', leaves it
    pages: tuple[int, ...]
    title: str = ""
    other: bool = False                   # it is a table of something else


@dataclass(frozen=True)
class Page:
    """A page as its tables' readers take it: paper mm as displayed, y down."""
    file: str
    number: int                           # from 1
    words: tuple[ds.Word, ...]
    rules: tuple[Line, ...]
    on: On | None = None                  # only where its first table goes on from the page before (`overleaf`)
    doors: On | None = None               # the same for the doors' reader, which knows door numbers with no letter
    shut: bool = False                    # left out: what it still holds is the headings for the next page (`headings`)
    unread: int = 0                       # of an opened page: rows with a size whose tag may be an amount, so it is not read
    opened: bool = False                  # left out, and read all the same as a person says: no line of it that holds a number is quoted


@dataclass(frozen=True)
class Sheet:
    """A page that prints sizes. `title`: "inside" or "outside", when a heading of it says which doors it is for. `copies`: the pages that print the same, by file and number."""
    file: str
    page: int
    rows: Mapping[str, Row]
    title: str = ""
    copies: tuple[tuple[str, int], ...] = ()
    after: tuple[int, ...] = ()           # the pages before it that hold the headings of its first table

    @property
    def name(self) -> str:
        return _at(self.file, self.page)

    @property
    def places(self) -> tuple[tuple[str, int], ...]:
        return (self.file, self.page), *self.copies


@dataclass(frozen=True)
class Out:
    """A page left out, and why. `tags`: ours, that it prints a size for, or that stand in a door schedule there."""
    file: str
    page: int
    why: str
    tags: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        return _at(self.file, self.page)


@dataclass(frozen=True)
class Found:
    sheets: tuple[Sheet, ...] = ()
    doors: tuple[str, ...] = ()                                  # the files that hold a door schedule for a tag of ours
    not_ours: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = ()          # pages that print the same sizes, and their tags, none of them on a plan read
    left_out: tuple[Out, ...] = ()                               # they print a price, or lie in a quotation
    something_else: tuple[tuple[str, tuple[str, ...]], ...] = ()  # a page, and tags of ours that a table of rooms, finishes and such prints a size for there: not taken
    doubted: tuple[Sheet, ...] = ()                              # no schedule sheet: a page that prints a doubt or a word of status for a tag of ours, and no size; its rows for our tags
    headless: tuple[tuple[str, tuple[str, ...]], ...] = ()        # a page, and tags of ours whose rows there stand under no headings we can read: not read
    numbered: tuple[tuple[str, int, tuple[str, ...]], ...] = ()   # a file and page of a door schedule whose doors' numbers have no letter, and those on a plan: its file is among `doors`
    bare_no: tuple[tuple[str, tuple[str, ...]], ...] = ()         # a page, and numbers on a plan that stand there under a heading that does not say whose they are: not taken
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
        blind = f"; {self.no_words} of them {'has' if self.no_words == 1 else 'have'} no words and {'was' if self.no_words == 1 else 'were'} not read ({_pages(self.blind)})" if self.no_words else ""
        pages = f"{self.looked} page{'' if self.looked == 1 else 's'}{blind}"
        had = {x for s in self.sheets for x in s.places}
        count = len(self.sheets) + sum((file, page) not in had for file, page, _ in self.numbered)
        out = [f"{count} schedule sheet{'' if count == 1 else 's'} found on {pages}" if self.sheets or self.numbered else f"no schedule found on {pages}"]
        out += [f"{_at(file, page)}: a door schedule whose door numbers have no letter: {', '.join(tags)}" for file, page, tags in self.numbered]
        out += [f"{'; '.join(names)}: sizes for {', '.join(tags)}, and none of them is on a plan read: is it of something else, or is a plan missing?" for names, tags in self.not_ours]
        out += [f"{name}: a table of something else (rooms, finishes and such) prints sizes for {', '.join(tags)}: not taken; is that right?" for name, tags in self.something_else]
        out += [f"{'; '.join(_at(*x) for x in s.places)}: no size we can read for {', '.join(r.mark for r in s.rows.values())}, and a doubt or a word of status, which goes with the size" for s in self.doubted]
        out += [f"{name}: rows for {', '.join(tags)} stand under no headings we can read, and are not read" for name, tags in self.headless]
        out += [f"{name}: {', '.join(tags)} stand in a table of door sizes under a heading that does not say whose numbers they are: are these the doors' numbers? The table is not taken" for name, tags in self.bare_no]
        for why in dict.fromkeys(x.why for x in self.left_out):
            of = [(x.file, x.page) for x in self.left_out if x.why == why]
            out.append(f"{len(of)} page{'' if len(of) == 1 else 's'} left out, as {why}: {_pages(of)}")
        return out + [f"{x.name}: left out, as {x.why}, and it prints sizes, or rows of a door schedule, for {', '.join(x.tags)}: if it is a schedule of this job, say that it is to be read" for x in self.left_out if x.tags]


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

def left_out(pages: Sequence[Page]) -> dict[tuple[str, int], str]:
    """The pages no size is taken from, and why: a price is printed there, with a pound sign or without; or it is of a quotation. A page is that by itself: it calls itself so
    and prints an amount, on it or, where it has it for a title, a few pages on; so are the pages between, and those right after it with an amount. A whole file is that only
    where its first page has it for a title. A label, or a note that names a quote, shuts nothing."""
    offers = {p.file for p in pages if p.number == 1 and _is_offer(p)}
    out = {}
    for p in pages:
        if PRICE.search(" ".join(w[0] for w in p.words)) or _amount(p, COST, COST, False):
            out[p.file, p.number] = A_PRICE
        elif p.file in offers:
            out[p.file, p.number] = OF_AN_OFFER
        elif any(_names_offer(t) for t in read_lines(p.words)) and _amount(p, SUM, CHARGE, True) or _calls_itself(p) and _bare_amount(p, True):
            out[p.file, p.number] = AN_OFFER
    by = {(p.file, p.number): p for p in pages}
    offer: set[tuple[str, int]] = {k for k in out if any(_names_offer(t) for t in read_lines(by[k].words)) or out[k] == OF_AN_OFFER}
    for (file, n), p in by.items():
        if (file, n) not in out and _is_offer(p):
            run = [(file, n + i) for i in range(REACH + 1)]
            if last := next((i for i, k in enumerate(run) if k in by and _money(by[k])), None):
                offer |= {k for k in run[:last + 1] if k in by}
        elif (file, n - 1) in offer and _money(p):
            offer.add((file, n))
    return {k: out.get(k, MORE_OF_IT) for k in by if k in out or k in offer}


def _money(page: Page) -> bool:
    return bool(PRICE.search(" ".join(w[0] for w in page.words))) or _amount(page, SUM, CHARGE, True) or _bare_amount(page, _calls_itself(page))


def _calls_itself(page: Page) -> bool:
    """A quotation by its title, above its table or in a row of its own inside it. "Acme quote" broken over a cell of a row is none."""
    return _is_offer(page) or any(len(has := [c for c in cells if c]) == 1 and _names_offer(has[0]) for _, rows in _grids(page) for _, _, cells in rows)


def _grids(page: Page) -> list[tuple[tuple[float, ...], list[tuple[float, float, list[str]]]]]:
    """Each table's uprights, and each of its rows: from, to, and what its cells print."""
    out = []
    for t in ds._tables(page.rules):
        xs = tuple(sorted({min(f[1] for f in t.flat), *t.xs, max(f[2] for f in t.flat)}))
        out.append((xs, [(ya, yb, [" ".join(ds._cell(page.words, xa, ya, xb, yb).split()) for xa, xb in pairwise(xs)]) for ya, yb in pairwise(t.ys)]))
    return out


def _bare_amount(page: Page, own: bool) -> bool:
    """An amount with no word of money beside it: a number with two decimals and no unit, or a number alone under a heading that is of no tag, size, count or measure.
    `own`: the page calls itself a quotation; else it comes right after one, and only a table with a heading of a size counts: a drawing prints levels and dates."""
    plain = [(w[0].strip("():*").lower(), w[1], ds._mid(w)[1]) for w in page.words]
    pence = [(ds._mid(w), b, y) for w, (t, b, y) in zip(page.words, plain, strict=True) if (m := PENCE.fullmatch(t)) and not UNIT.match((m[2] or "").strip()) and not _has_unit(b, y, plain) and not any(
        u in ("x", "×") and abs(v - y) < (b[3] - b[1]) / 2 and min(abs(c[0] - b[2]), abs(b[0] - c[2])) < b[3] - b[1] for u, c, v in plain)]
    left = list(pence)
    for xs, rows in _grids(page):
        head = next((n for n, (_, _, cells) in enumerate(rows) if any(ds._column(c).side for c in cells) and not any(re.search(r"\d{3}", c) for c in cells)), None)
        columns = [ds._column(c) for c in rows[head][2]] if head is not None else []
        inside = [x for x in left if xs[0] <= x[0][0] <= xs[-1] and rows[0][0] <= x[0][1] <= rows[-1][1]]
        left = [x for x in left if x not in inside]
        if head is None:
            if own and inside:
                return True
            continue
        for ya, yb, cells in rows[head + 1:]:
            for xa, xb, cell, c in zip(xs, xs[1:], cells, columns, strict=False):
                here = any(xa <= x < xb and ya <= y < yb for (x, y), _, _ in inside)
                if c.side:
                    if here and re.search("[a-z]", PENCE.sub("", cell.lower())):          # "Delivery 150.00" under "Size"
                        return True
                elif here and not _all_of(c.heading, MEASURE) and (own or not (c.sure or _all_of(c.heading, NO_MONEY))):
                    return True
                elif POUNDS.fullmatch(cell) and not (c.sure or c.kind in ds.SIZED or _all_of(c.heading, NO_MONEY)):
                    return True
    return own and bool(left)


def _all_of(heading: str, words: re.Pattern) -> bool:
    """One of these words, and beside it nothing but words of a schedule we know: "Glass U-value", "Hinges and handles"; not "Supply & glazing"."""
    return bool(words.search(heading)) and set(ds._plain(NO_MONEY.sub(" ", heading)).split()) <= {"and", "of", "the", "no", "nr", "or"}


def _names_offer(line: str) -> bool:
    return bool(QUOTATION.match(line)) and _heading(line)


def _is_offer(page: Page) -> bool:
    """Its title says that it is a quotation: a line near its top, in no table, printed larger than its ordinary words, or its very first."""
    if not (at := [(p, high) for p, high, t in _placed_lines(page.words) if _names_offer(t)]):
        return False
    ys, usual = [ds._mid(w)[1] for w in page.words], median(w[1][3] - w[1][1] for w in page.words)
    tables = [(t.xs[0], t.ys[0], t.xs[-1], t.ys[-1]) for t in ds._tables(page.rules)]
    return any((y <= min(ys) + high / 2 or (y <= min(ys) + TOP * (max(ys) - min(ys)) and high >= BIG * usual)) and not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in tables) for (x, y), high in at)


def _placed_lines(words: Sequence[ds.Word]) -> list[tuple[tuple[float, float], float, str]]:
    """Each line of words: where it starts, how high its first word is printed, and what it says."""
    high = {(w[1][0], ds._mid(w)[1]): w[1][3] - w[1][1] for w in words}
    return [(at, high[at], t) for at, t in _lines(words)]


def _amount(page: Page, beside: re.Pattern, over: re.Pattern, offer: bool) -> bool:
    return next(_amounts(page, beside, over, offer), None) is not None


def _amounts(page: Page, beside: re.Pattern, over: re.Pattern, offer: bool) -> Iterator[ds.Word]:
    """Each amount of money with no pound sign: after a word of `beside` on its line, or under one of `over`; a unit behind it says that it is none. `offer`: the page calls itself
    a quotation, so a whole number may be one too, right behind the word or under it, and a column headed "Total" holds amounts; else it must be written as money, and stand
    near the word or in its column. Under: in one column of a ruled table, whatever side each stands on; with no rules, right below."""
    plain = [(w[0].strip("():*").lower(), w[1], ds._mid(w)[1]) for w in page.words]
    if not any(beside.fullmatch(t) or over.fullmatch(t) for t, _, _ in plain):
        return
    tables = [(sorted({min(f[1] for f in t.flat), *t.xs, max(f[2] for f in t.flat)}), t.ys) for t in ds._tables(page.rules)]

    def cell(w: ds.Word) -> tuple[int, int, int] | None:
        x, y = ds._mid(w)
        return next(((n, bisect_right(xs, x), bisect_right(ys, y)) for n, (xs, ys) in enumerate(tables) if xs[0] <= x <= xs[-1] and ys[0] <= y <= ys[-1]), None)
    cells = [cell(w) for w in page.words]
    texts: dict[tuple[int, int, int], str] = defaultdict(str)
    for (t, _, _), c in zip(plain, cells, strict=True):
        if c:
            texts[c] += f" {t}"
    sizes = {c for c, t in texts.items() if ds._column(t).side and not COST.search(t) and not PRICE.search(t)}          # "Net width", "Width of each leaf"
    alone = {c for c in set(cells) - {None} if offer and all(SUM.fullmatch(t) or t in TOTALS for (t, _, _), d in zip(plain, cells, strict=True) if d == c)}
    def of_a_size(b: ds.Box, y: float) -> bool:
        return any(t in ("x", "×") and abs(v - y) < (b[3] - b[1]) / 2 and (0 <= c[0] - b[2] < b[3] - b[1] or 0 <= b[0] - c[2] < b[3] - b[1]) for t, c, v in plain)
    said = [(b, y, c, bool(over.fullmatch(t)) or c in alone, bool(TOTAL.fullmatch(t))) for (t, b, y), c in zip(plain, cells, strict=True) if c not in sizes and (beside.fullmatch(t) or over.fullmatch(t))]
    for w, (t, b, y), at in zip(page.words, plain, cells, strict=True):
        written, high = AMOUNT.fullmatch(t), b[3] - b[1]
        if not (written or (offer and WHOLE.fullmatch(t))) or _has_unit(b, y, plain):
            continue
        for c, v, its, is_over, total in said:
            if abs(v - y) < high / 2 and c[2] <= b[0]:
                if written and (offer or b[0] - c[2] <= NEXT * high) or not written and (total and not of_a_size(b, y) and (its == at or not at or at[:2] not in {x[:2] for x in sizes}) or not any(abs(z - y) < high / 2 and c[2] <= d[0] < b[0] for _, d, z in plain)):
                    yield w
                    break
            elif is_over and v < y and (its[:2] == at[:2] if its and at else offer and c[0] - high <= (b[0] + b[2]) / 2 <= c[2] + high):
                yield w
                break


def _has_unit(b: ds.Box, y: float, plain: Sequence[tuple[str, ds.Box, float]]) -> bool:
    high = b[3] - b[1]
    return any(UNIT.fullmatch(u) and abs(v - y) < high / 2 and 0 <= c[0] - b[2] < 2 * high for u, c, v in plain)


def _of_money(c: ds._Column) -> bool:
    words = [w.strip("():*") for w in c.heading.split()]
    return any(COST.fullmatch(w) for w in words) or bool(PRICE.search(c.heading)) or "£" in c.heading or not c.side and any(SUM.fullmatch(w) or CHARGE.fullmatch(w) for w in words)


def without_amounts(page: Page) -> Page:
    """A page that was left out and that a person has read all the same. No list of ways to write an amount is long enough, so it goes the other way round: only what the
    readers take as a tag, a size, or a cell of a kind we know keeps its number. Every other number is taken out, and puts its row in doubt (`ds.TAKEN_OUT`), but where the heading
    says money, or a measure, a finish and such; and `read_sheet` quotes no line that holds one."""
    keep, known, titles, unread = _tags_and_sizes(page)
    out = []
    for n, w in enumerate(page.words):
        if n in keep or not (ds._number_in(w[0]) or PRICE.search(w[0])):
            out.append(w)
        elif n in titles:
            out.append((re.sub(r"\d", "0", w[0]) if not PRICE.search(w[0]) else "(an amount)", w[1]))
        else:
            out.append(("(an amount)" if n in known or PRICE.search(w[0]) else ds.TAKEN_OUT, w[1]))
    return replace(page, words=tuple(out), opened=True, unread=unread)


def _tags_and_sizes(page: Page) -> tuple[set[int], set[int], set[int], int]:
    """Which words keep their numbers on an opened page, by place; which of the others stand under a heading we understand, that changes no size; which in lines of no table and no card; and how many rows of a size have none for a tag. Kept: in a table, the tag of a row, its sizes under a heading of a size, and a cell that is wholly what its heading
    says it is (a fire mark, a thickness, a count, a room); elsewhere, the tags and the sizes of a card, and a plain title ("Sheet 1 of 2")."""
    at = {id(w): n for n, w in enumerate(page.words)}
    keep: set[int] = set()
    known: set[int] = set()
    titles: set[int] = set()
    in_table: set[int] = set()
    unread = 0

    def sizes(words: Sequence[ds.Word]) -> None:
        """The words that make a width by height, where nothing else is written on to them."""
        text, spans = "", []
        for w in words:
            spans.append((len(text), len(text) + len(w[0]), w))
            text += w[0] + " "
        for m in (*PAIR.finditer(text), *ds.SIZE.finditer(text)):
            keep.update(at[id(w)] for a, b, w in spans if a < m.end() and b > m.start() and not ds._number_in(text[a:max(a, m.start())] + text[min(b, m.end()):b]))
    for n_table, (xs, rows) in enumerate(_grids(page)):
        before = [on.going for on in (page.on, page.doors) if on] if n_table == 0 else []
        columns = [list(b.columns) for b in before]
        marks = {b.mark for b in before}
        of_doors = {b.mark for b in before if ds._says("doors", ds._plain(b.columns[b.mark].heading))}          # "Door no": what stands there is a door's number, however it is written
        for ya, yb, cells in rows:
            mine = [[w for w in page.words if xa <= ds._mid(w)[0] < xb and ya <= ds._mid(w)[1] < yb] for xa, xb in pairwise(xs)]
            now = [ds._column(c) for c in cells]
            tagged = [i for i in marks if i < len(cells) and (_marks(cells[i]) or (SURE_NO.fullmatch(cells[i]) or i in of_doors and _plain_no(cells[i]) and not re.search(r"\D\d{3,}", cells[i])) and any(j != i and (PAIR.search(c) or ds.NUMBER.fullmatch(c) or _doubtful(c)) for j, c in enumerate(cells))) and not _of_money_itself(cells[i])]
            if not tagged and not any(PAIR.search(c) or ds.NUMBER.fullmatch(c) for c in cells) and any((c.side or c.kind == HOLE) and not re.search(r"\d{3}", c.heading) for c in now):
                columns = [now]
                marks = {i for i, c in enumerate(now) if c.kind == "mark" and c.sure} or set(_first_of_tags([r for y, _, r in rows if y >= yb - 1e-6]))
                of_doors = {i for i in marks if ds._says("doors", ds._plain(cells[i]))}
            elif not tagged and any(ds._number_in(cells[i]) for i in marks if i < len(cells)) and any(PAIR.search(c) or ds.NUMBER.fullmatch(c) for i, c in enumerate(cells) if i not in marks):
                unread += 1
            if columns:
                in_table.update(at[id(w)] for ws in mine for w in ws)
            known.update(at[id(w)] for i, ws in enumerate(mine) for c in (of[i] for of in columns if i < len(of)) if _of_money(c) or _all_of(c.heading, NO_MONEY) and not FREE.search(c.heading) for w in ws)
            for i in tagged:
                keep.update(at[id(w)] for w in mine[i])
            for i, (cell, ws) in enumerate(zip(cells, mine, strict=True)) if tagged else ():
                for c in (of[i] for of in columns if i < len(of) and i not in marks):
                    if _of_money(c):
                        continue
                    if c.side or c.kind in ds.SIZED and c.kind != "thick":
                        sizes(ws)
                        if c.side in SIDES and ds.NUMBER.fullmatch(cell):
                            keep.update(at[id(w)] for w in ws)
                    elif c.sure and (ds._names(cell, ds.WORDS["room_words"]) if c.kind == "room" else c.kind in ds.FORMS and ds.FORMS[c.kind].fullmatch(cell)):
                        keep.update(at[id(w)] for w in ws)
    rest = word_lines([w for n, w in enumerate(page.words) if n not in in_table])
    first = min((ds._mid(line[0])[1] for line in rest if LABEL.match(" ".join(w[0] for w in line))), default=float("inf"))          # where the cards start
    for line in rest:
        text = " ".join(w[0] for w in line)
        if ds._mid(line[0])[1] < first:
            titles.update(at[id(w)] for w in line)
        if any(COST.fullmatch(x) or CHARGE.fullmatch(x) or SUM.fullmatch(x) for x in (w[0].strip("():*") for w in line)):
            known.update(at[id(w)] for w in line)
        if (m := LABEL.match(text)) and _named(tags := _no_status(text[m.end():])):
            keep.update(at[id(w)] for w in line[len(text[:m.end()].split()):][:len(tags.split())])
        elif set(ds._plain(text).split()) & set(ds.WORDS["title"]) and not ds._strange(text) and all(re.fullmatch(r"\d{1,3}[a-z]?|\D+", x) for x in text.lower().split()):
            keep.update(at[id(w)] for w in line)
        else:
            sizes(line)
    return keep, known, titles, unread


def _first_of_tags(rows: Sequence[Sequence[str]]) -> list[int]:
    """Where no heading names it, the first column that holds tags for the most part, as the reader of openings takes it; "Bed 1" is written like one."""
    for i, column in enumerate(zip(*rows, strict=True)):
        has = [c for c in column if c]
        if has and sum(bool(MARK.fullmatch(key(c))) for c in has) > len(has) / 2:
            return [i]
    return []


def _of_money_itself(cell: str) -> bool:
    """"VAT450" is written like a tag."""
    word = re.sub(r"[^a-z]", "", cell.lower())
    return bool(PRICE.search(cell) or SUM.fullmatch(word) or CHARGE.fullmatch(word))


def _unquoted(r: Row) -> Row:
    """The row of an opened page: what it quotes holds no number."""
    def words(x: Said) -> Said:
        return replace(x, words=NOT_QUOTED) if ds._number_in(x.words) else x
    return replace(r, sizes=tuple(map(words, r.sizes)), aside=tuple(map(words, r.aside)), status=tuple(" ".join(w for w in x.split() if not ds._number_in(w)) for x in r.status),
                   doubts=tuple(re.sub(r'"(.*)"', lambda m: NOT_QUOTED if ds._number_in(m[1]) else m[0], d) for d in r.doubts))


def overleaf(pages: Iterable[Page]) -> Iterator[Page]:
    """The pages of one file in order, each with what its first table goes on from."""
    last: On | None = None
    for p in pages:
        last = last if last and last.pages[-1] == p.number - 1 else None
        _, left, on = read_page(p.words, p.rules, last.going if last else None)
        p = replace(p, on=last if on else None)
        yield p
        last = left and On(left, (*(p.on.pages if p.on else ()), p.number), _titled(p), any(abs(b[3] - left.low) < 1e-6 for b in _something_else(p)))


def open_and_shut(pages: Sequence[Page], said: Collection[int] = ()) -> tuple[list[Page], dict[tuple[str, int], str], list[ds.OnPage]]:
    """The pages of one file, each with what it goes on from, by either reader; those left out with why: also one that goes on from a page left out; and what the doors'
    reader reads on each page, none left out. `said`: pages a person has read all the same."""
    out = left_out(pages)
    doors = _doors_on(pages)
    whole = {p.number: p for p in overleaf(p for p in pages if p.words)}
    last: Page | None = None
    ready = []
    for p, d in zip(pages, doors, strict=True):
        p = whole.get(p.number, p)
        if d.before and last:
            p = replace(p, doors=On(d.before, (*(last.doors.pages if last.doors else ()), last.number)))
        if any(on and (p.file, on.pages[-1]) in out for on in (p.on, p.doors)):
            out.setdefault((p.file, p.number), OVERLEAF)
        ready.append(p)
        last = p
    return ready, {k: why for k, why in out.items() if k[1] not in said}, doors


def _doors_on(pages: Sequence[Page]) -> list[ds.OnPage]:
    """What the doors' reader reads on each of these pages, in order; a page with no words ends a table."""
    out: list[ds.OnPage] = []
    ds.read_pages(((p.words, p.rules if p.words else ()) for p in pages), choose=False, each=out)
    return out


def empty(page: Page) -> Page:
    return replace(page, words=(), rules=(), on=None, shut=True)


def headings(page: Page) -> Page:
    """Of a page left out, only the headings of the door schedule at its foot, for the page that goes on from it."""
    taken: list[list[ds.Box]] = []
    ds.read_pages([(page.words, page.rules)], taken=taken, choose=False)
    held = [(t, rows) for t in ds._tables(page.rules) if (rows := [b[1] for b in taken[0] if b[0] == t.xs[0] and t.ys[0] <= b[1] <= t.ys[-1]])]
    if not held:
        return empty(page)
    t, rows = max(held, key=lambda x: x[0].ys[-1])
    return replace(_words_in(page, [(t.xs[0], t.ys[0] - ds.HEAD_MM, t.xs[-1], min(rows))], True), shut=True)


def after(pages: Mapping[int, Page], number: int, before: Sequence[int]) -> Page:
    """One page as `overleaf` gives it, from the pages that `Sheet.after` names alone."""
    return list(overleaf(pages[n] for n in (*before, number) if n in pages))[-1]


def _heading(line: str) -> bool:
    """Short, and pointing to no other sheet."""
    return len(line.split()) <= LONG and not ASIDE.search(line)


def find(pages: Iterable[Page], tags: Collection[str], numbers: Collection[str] = ()) -> Found:
    """`tags`: the keys of the tags on every plan of the job. `numbers`: the plain numbers printed there; one counts only as a door's number in a door schedule. The pages of one file come one after the other, and only one file is held at a time."""
    sheets: list[Sheet] = []
    others: list[Sheet] = []
    doors, shut, aside, doubted, headless, numbered, bare_no, blind, looked = [], [], [], [], [], [], [], [], 0
    for file, its in groupby(pages, key=lambda p: p.file):
        ds._tables_of.cache_clear()                                            # one file's tables at a time, too
        here = list(its)
        looked += len(here)
        blind += [(file, p.number) for p in here if not p.words]
        whole, out, read = open_and_shut(here)
        good = [p if p.words and (file, p.number) not in out else empty(p) for p in whole]          # one between two others ends a table, for both readers
        plain = False                                                          # a door schedule with numbers that have no letter stands on a page before
        for p, d, whole_p, every in zip(good, _doors_on(good) if out else read, whole, read, strict=True):
            near = numbers if plain else ()
            plain = plain or any(_plain_no(r.mark) for r in every.rows)
            if p.shut:
                if (file, p.number) in out:
                    has = read_found(whole_p).rows
                    tagged = [*((k, r.mark) for k, r in has.items() if _sized(r) and k in tags), *((key(r.mark), r.mark) for r in every.rows if key(r.mark) in tags or _plain_no(r.mark) and key(r.mark) in numbers),
                              *((key(m), m) for m in _headless(whole_p, {k for k in tags if k not in has}, every.boxes, near, True))]
                    shut.append(Out(file, p.number, out[file, p.number], tuple(dict(tagged).values())))
                continue
            s = read_found(p)
            nos = [r for r in d.rows if _plain_no(r.mark)]                      # its size read or not: the AI may still say what a heading means
            sure = [r for r in nos if ds.NOT_SAID not in r.unread]
            mine, unsaid = (tuple(dict.fromkeys(r.mark for r in of if key(r.mark) in numbers)) for of in (sure, [r for r in nos if r not in sure]))
            if lost := _headless(p, {k for k in tags if k not in s.rows}, d.boxes, near):
                headless.append((s.name, lost))
            if unsaid:
                bare_no.append((s.name, unsaid))
            if mine:
                numbered.append((file, p.number, mine))
            elif nos and not unsaid:
                others.append(Sheet(file, p.number, {key(r.mark): Row(r.mark) for r in nos}))
            if not_it := tuple(r.mark for k, r in read_sheet(_words_in(p, _something_else(p), True)).rows.items() if _sized(r) and k in tags):
                aside.append((s.name, not_it))
            sized = [r for r in s.rows.values() if _sized(r)]
            if any(key(r.mark) in tags for r in sized):
                sheets.append(s)
            elif sized:
                others.append(replace(s, rows={k: r for k, r in s.rows.items() if _sized(r)}))
            if s not in sheets and (said := {k: r for k, r in s.rows.items() if key(r.mark) in tags and (r.status or unsure([(s.name, r)]))}):
                doubted.append(replace(s, rows=said))
            if (mine or any(key(r.mark) in tags for r in d.rows)) and file not in doors:
                doors.append(file)
    not_ours = tuple((tuple(_at(*x) for x in s.places), tuple(r.mark for r in s.rows.values())) for s in one_of_each(others))
    return Found(tuple(one_of_each(sheets)), tuple(doors), not_ours, tuple(shut), tuple(aside), tuple(one_of_each(doubted)), tuple(headless), tuple(numbered), tuple(bare_no), looked, tuple(blind))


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
        out.append(f"{Path(file).name}, page{'s' if sum(map(len, runs)) > 1 else ''} {', '.join(f'{r[0]} to {r[-1]}' if len(r) > 2 else ', '.join(map(str, r)) for r in runs)}")
    return "; ".join(out)


def _headless(page: Page, tags: Collection[str], read: Sequence[ds.Box], numbers: Collection[str] = (), priced: bool = False) -> tuple[str, ...]:
    """The tags among these that a table row prints beside a size, where neither reader took the row: nothing says what its columns are. One of the plain `numbers` too,
    beside a size, one side of it or a word of doubt; not in a column of rooms or of money. `priced`: the page is left out, so only the first thing in a row may be a door's number; another may be an amount."""
    out: dict[str, str] = {}
    aside = _something_else(page)
    for t in ds._tables(page.rules) if tags or numbers else ():
        xs = sorted({min(f[1] for f in t.flat), *t.xs, max(f[2] for f in t.flat)})
        if any(b[1] <= t.ys[0] and t.ys[-1] <= b[3] and b[0] <= t.xs[0] <= b[2] for b in aside):
            continue
        no_door: set[int] = set()                                              # the columns that say, in any row above, that they are of rooms or of money
        for ya, yb in pairwise(t.ys):
            if not any(b[1] <= (ya + yb) / 2 <= b[3] and b[0] <= (xs[0] + xs[-1]) / 2 <= b[2] for b in read):
                cells = [" ".join(ds._cell(page.words, xa, ya, xb, yb).split()) for xa, xb in pairwise(xs)]
                if any(ds.SIZE.search(c) or ds._number(c) for c in cells):
                    out |= {key(c): c for c in cells if MARK.fullmatch(key(c)) and key(c) in tags}
                n = next((i for i, c in enumerate(cells) if (c if priced else _plain_no(c) and key(c) in numbers)), None)
                if n is not None and _plain_no(cells[n]) and key(cells[n]) in numbers and n not in no_door and any(ds.SIZE.search(c) or ds._number(c) is not None or _doubtful(c) for i, c in enumerate(cells) if i != n):
                    out[key(cells[n])] = cells[n]
                no_door |= {i for i, c in enumerate(cells) if OTHER.search(c) or _of_money(ds._column(c))}
    return tuple(out.values())


def read_sheet(page: Page) -> Sheet:
    if page.shut:
        return Sheet(page.file, page.number, {})
    rows, _, _ = read_page(page.words, page.rules, page.on.going if page.on else None)
    if page.opened:
        rows = {k: _unquoted(r) for k, r in rows.items()}
    return Sheet(page.file, page.number, rows, _titled(page), after=page.on.pages if page.on else ())


def _titled(page: Page) -> str:
    return _title(page.words) or (page.on.title if page.on else "")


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
    out = [tables[0][1]] if page.on and page.on.other else []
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


__all__ = ["PLAIN_NO", "Found", "Page", "Picked", "Sheet", "all_rows", "by_file", "find", "left_out", "one_of_each", "other_sizes", "pick", "pick_door", "read_doors", "read_found", "read_sheet", "rest_of"]
