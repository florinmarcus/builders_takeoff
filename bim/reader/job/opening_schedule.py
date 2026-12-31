"""The sizes a sheet prints for a window or an outside door, by its tag: from a row of a ruled table, or from a card (a line "Reference: ..."
and the lines under it). What a size is of is said by the words beside it, and it is sure only when we know every one of them; two that may both be the hole are none (design:
architecture/design/bim-reader-job.md, "Windows and outside doors").
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

from bim.bimmodel.elements import Basis, Line, Value
from bim.reader.job import door_schedule as ds
from bim.reader.job.opening_tags import MARK, WORDS, key, status_in

HOLE = "hole"
SIDES = ("width", "height")
WIDE, HIGH = (frozenset(WORDS[s]) for s in ("wide", "high"))
SIDE = rf"(\d{{3,4}}|\d,\d{{3}})\s*(?:mm\b)?\s*({'|'.join(map(re.escape, sorted(WIDE | HIGH, key=len, reverse=True)))})?\b"
PAIR = re.compile(rf"(?<![\d.,]){SIDE}\s*(?:x|by)\s*{SIDE}(?![\d.])", re.IGNORECASE)
LABEL = re.compile(rf"(?:{WORDS['label']})\.?\s*:?\s*(?=\S*\d|[A-Z]{{1,4}}\b)", re.IGNORECASE)
EDGE_MM = 1.5                 # a card's lines start at one left edge
SIDE_MM = 5.0                 # its box's upright stands this near left of them, and starts this near its first line
APART_MM = 15.0               # with no box drawn, a gap this high ends it
TWICE = "the schedule prints this tag twice, with two sizes"
LINE_GAP = 3.0                # a wider gap, in heights of the letters, ends a line of a card
RANGE = 60                    # a range of tags longer than this is no range
SIDE_M = (0.2, 9.0)
OFF = 0.15                    # a printed width off the drawn one by more than this part is a question


@dataclass(frozen=True)
class Said:
    """One size printed in a tag's frame, metres. `of`: what the words beside it name ("hole", "frame", "leaf", "clear"), or "". `words`: they, as printed."""
    of: str
    width: float | None
    height: float | None
    words: str = ""
    known: bool = True                    # every word beside it is one we know


@dataclass(frozen=True)
class Row:
    """What the schedules print for one tag."""
    mark: str
    sizes: tuple[Said, ...] = ()
    doubts: tuple[str, ...] = ()          # why its size is not sure
    status: tuple[str, ...] = ()          # "existing" and such, as printed
    aside: tuple[Said, ...] = ()          # one side under words we do not know ("Sill height"): never taken for the opening's


@dataclass(frozen=True)
class Size:
    """The hole's width and height, metres; `sure`: the words beside it say so and nothing puts it in doubt."""
    width: float | None
    height: float | None
    sure: bool
    doubts: tuple[str, ...] = ()


def read_rows(pages: Iterable[tuple[Sequence[ds.Word], Sequence[Line]]]) -> dict[str, Row]:
    """Every tag that has a row or a card on these pages, by its key. A tag with two that differ has no size."""
    out: dict[str, Row] = {}
    for words, rules in pages:
        for r in [*_tables(words, rules), *_cards(words, rules)]:
            k = key(r.mark)
            out[k] = _both(out[k], r) if k in out else r
    return out


@dataclass(frozen=True)
class Going:
    """What the lowest table of a page leaves for the page after it: where its columns stand, its headings, the lines above it, how its tags are written."""
    xs: tuple[float, ...]
    columns: tuple[ds._Column, ...]
    mark: int
    title: tuple[str, ...]
    forms: frozenset[str]
    low: float                            # where it ends on its page
    last: tuple[str, ...]                 # the tags of its last row: a line first thing overleaf may be of that row
    odd: str = ""                         # a line alone in one cell that stands above what goes on, and may be the title of another table


def read_page(words: Sequence[ds.Word], rules: Sequence[Line], before: Going | None = None) -> tuple[dict[str, Row], Going | None, bool]:
    """The rows of one page, as `read_rows`; what it leaves for the next; and whether its first table goes on from `before`: the same columns, no headings of its own, and
    above it no line but those above the other."""
    out: dict[str, Row] = {}
    rows, left, on = _overleaf(words, rules, before)
    for r in [*rows, *_cards(words, rules)]:
        k = key(r.mark)
        out[k] = _both(out[k], r) if k in out else r
    return out, left, on


def _both(a: Row, b: Row) -> Row:
    """Two rows or cards of one tag: every doubt and status of both. Sizes that differ are none, whatever else is printed later."""
    doubts, status = (tuple(dict.fromkeys((*x, *y))) for x, y in ((a.doubts, b.doubts), (a.status, b.status)))
    if TWICE in doubts or (a.sizes and b.sizes and _plain_sizes(a) != _plain_sizes(b)):
        return Row(a.mark, (), tuple(dict.fromkeys((*doubts, TWICE))), status)
    return Row(a.mark, a.sizes or b.sizes, doubts, status, tuple(dict.fromkeys((*a.aside, *b.aside))))


def _plain_sizes(r: Row) -> set[tuple[str, float | None, float | None]]:
    return {(s.of, s.width, s.height) for s in r.sizes}


def its_own(row: Row) -> list[Said]:
    """The sizes that may be the opening's: those of its structural opening; where the sheet names none, every size. One size under two words: the one we know."""
    said = [x for x in row.sizes if x.of == HOLE] or list(row.sizes)
    return list({(x.width, x.height): x for x in sorted(said, key=lambda x: x.known)}.values())


def unsure(prints: Iterable[tuple[str, Row | ds.Row]]) -> tuple[str, ...]:
    """The one rule on what puts a printed size in doubt, for a window, an outside door and an inside door (W1.446): every reason on every sheet that prints the
    tag, whether its size is used or not. `prints`: each sheet's name and its row, from either reader; "" where there is but one sheet, else the reason names it."""
    out = []
    for name, r in prints:
        if isinstance(r, ds.Row):
            why = [*([r.unread] if r.unread else []), *r.notes]
        else:
            mine = its_own(r)
            why = [*r.doubts, *(f'the words beside its size, "{x.words}", are not all known to us' for x in mine if not x.known)]
            if name and not any(x.of == HOLE and x.known for x in mine):             # one side of it, under a word we do not know; a sill's is none of its
                why += [_not_taken(x) for x in r.aside if x.of]
        out += [f"{name}: {x}" if name else x for x in why]
    return tuple(dict.fromkeys(out))


def settle(row: Row, drawn: tuple[float, float] | None = None) -> Size:
    """The one size of the hole among those printed, or none with why. `drawn`: the least and the most it is wide on the plan."""
    known_last = sorted(row.sizes, key=lambda s: s.known)
    holes = {(s.width, s.height): s for s in known_last if s.of == HOLE}
    others = {(s.width, s.height): s for s in known_last if s.of != HOLE}
    why = list(row.doubts)
    if len(holes) > 1:
        return Size(None, None, False, (*why, "the schedule prints two sizes for its structural opening"))
    if not holes and len(others) > 1:
        return Size(None, None, False, (*why, "the schedule prints two sizes, and none is said to be the structural opening's"))
    if not holes and not others:
        return Size(None, None, False, (*why, *(_not_taken(s) for s in row.aside)) or ("the schedule prints no size for it",))
    s = next(iter((holes or others).values()))
    if not holes:
        why.append(f'the size is taken for the structural opening\'s; the schedule says "{s.words or "size"}"')
    if not s.known:
        why.append(f'the words beside its size, "{s.words}", are not all known to us')
    why += [_not_taken(o) for side in SIDES if getattr(s, side) is None for o in (*holes.values(), *others.values(), *row.aside) if o is not s and getattr(o, side) is not None]
    if s.width is not None and drawn and not drawn[0] * (1 - OFF) <= s.width <= drawn[1] * (1 + OFF):
        why.append("the printed width is not the width drawn on the plan")
    return Size(s.width, s.height, not why, tuple(dict.fromkeys(why)))


def _not_taken(s: Said) -> str:
    return f'the schedule prints a {" and a ".join(x for x in SIDES if getattr(s, x) is not None)} under "{s.words}": it is not taken for the structural opening\'s'


def values(size: Size | None, drawn: float | None, question: str | None, no_height: str, no_width: str) -> tuple[Value, Value]:
    """What the BIM model is offered: a sure size as the schedule's, a doubted one as assumed, none as the drawn width and no height."""
    basis, q = (Basis.SCHEDULE, None) if size and size.sure else (Basis.ASSUMED, question)
    wide = Value(size.width, basis, q) if size and size.width is not None else Value(drawn, Basis.SCALED) if drawn else Value(None, Basis.MISSING, no_width)
    high = Value(size.height, basis, q) if size and size.height is not None else Value(None, Basis.MISSING, question or no_height)
    return wide, high


# ---- tables ---------------------------------------------------------------------------------------------------

def _tables(words: Sequence[ds.Word], rules: Sequence[Line]) -> list[Row]:
    return _overleaf(words, rules, None)[0]


def _overleaf(words: Sequence[ds.Word], rules: Sequence[Line], before: Going | None) -> tuple[list[Row], Going | None, bool]:
    out: list[Row] = []
    left: Going | None = None
    low, went_on = float("-inf"), False
    for n_table, t in enumerate(ds._tables(rules)):
        t = _closed(t)
        columns: list[ds._Column] = []
        mark: int | None = None
        title = [_form(x) for x in ds._lines([w for w in words if t.xs[0] - 1 <= ds._mid(w)[0] <= t.xs[-1] + 1 and t.ys[0] - ds.HEAD_MM <= ds._mid(w)[1] < t.ys[0]])]
        forms: set[str] = set()
        on = n_table == 0 and before is not None and ds._goes_on(t, title, before)
        if on:
            columns, mark, title = list(before.columns), before.mark, list(before.title)
        odd, foot, ended = before.odd if on else "", "", ()          # overleaf: such a line above the rows; the same after the last row; and that row's tags
        said = False                                                 # the heading of the tags' column is printed
        last: list[int] = []                                         # the rows the line above gave
        for ya, yb in zip(t.ys, t.ys[1:], strict=False):
            cells = [ds._cell(words, xa, ya, xb, yb) for xa, xb in zip(t.xs, t.xs[1:], strict=False)]
            now = [ds._column(c) for c in cells]
            marks = _marks(cells[mark]) if mark is not None else []
            head = not marks and not any(_pair(c) or _number(c) for c in cells) and any(c.side or c.kind == HOLE for c in now)
            if head:
                now = [c if c.sure else ds._column(ds._storeys(t, words, ya, yb, i, c.heading)) for i, c in enumerate(now)]
            named = [i for i, c in enumerate(now) if c.kind == "mark" and c.sure]
            if last and not marks and not (head and named) and any(c.split() for c in cells):         # whatever its shape: it may be of that row
                text = " ".join(" ".join(cells).split())
                for n in last:
                    out[n] = replace(out[n], doubts=(*out[n].doubts, f'the schedule prints "{text}" under its row, with no tag of its own: it is not read'))
                head = head and not said                             # a heading printed again names the tags' column, as the first did
            if on and not forms and not named and any(_doubtful(c) for c in cells):          # overleaf: a doubt of the last row before, not a heading
                head = False
            alone = sum(bool(c.split()) for c in cells) == 1
            if on and alone and not marks and re.search("[a-z]", text := " ".join(" ".join(cells).split()), re.IGNORECASE) and not (
                    any(_doubtful(c) for c in cells) or not forms and re.search(r"\bschedule\b|\bcontinued\b", text, re.IGNORECASE)) and (not head or cells[mark].split()):
                if not forms:                                            # it may be of the last row before, too
                    out += [Row(m, (), (f'the schedule prints "{text}" overleaf, under its row, with no tag of its own: it is not read',)) for m in before.last]
                odd, went_on = text if _of_another(text) else odd, True
                continue
            if head:
                odd = foot = ""
                columns, mark, said, last = _paired(now), named[0] if named else None, bool(named), []
                on, forms = False, set()
                if mark is None:                     # its heading is not printed, or cut off: the first column that holds tags says it
                    mark = _of_tags(t, words, yb)
            elif marks:
                foot, ended = "", tuple(marks)
                last = list(range(len(out), len(out) + len(marks)))
                out += [_row(m, cells, columns, mark) for m in marks]
                if on:
                    went_on = True
                    for i in last:
                        if odd:
                            out[i] = replace(out[i], doubts=(*out[i].doubts, f'the line "{odd}" stands above it overleaf, and may be the title of another table'))
                        if _form(key(out[i].mark)) not in before.forms:
                            out[i] = replace(out[i], doubts=(*out[i].doubts, "the row stands overleaf, and its tag is not written as those before"))
                forms |= {_form(key(m)) for m in marks}
            elif forms and not on and alone and _of_another(text := " ".join(" ".join(cells).split())) and not any(_doubtful(c) for c in cells):
                foot = text                                              # on the page the table starts on: a doubt only for the page after it
            elif on and not forms and sum(bool(c.split()) for c in cells) == 1 and re.search(r"\bschedule\b|\bcontinued\b", " ".join(cells), re.IGNORECASE) and not any(_doubtful(c) for c in cells):
                on, mark, columns = False, None, []          # a title printed in the table: headings of its own follow
            elif on and not forms and (text := " ".join(" ".join(cells).split())):        # overleaf, before any tag: of the last row before, or headings of its own that we do not know
                went_on = True
                out += [Row(m, (), (f'the schedule prints "{text}" overleaf, under its row, with no tag of its own: it is not read',)) for m in before.last]
                if sum(bool(c.split()) for c in cells) > 1:
                    on, mark, columns = False, None, []
        if t.ys[-1] > low and mark is not None and (forms or on):                 # a table of no tags below it, as a sheet's title block, does not end it
            low = t.ys[-1]
            left = Going(t.xs, tuple(columns), mark, tuple(title), frozenset(forms) | (before.forms if on else frozenset()), low, ended or (before.last if on else ()), odd or foot)
    return out, left, went_on


def _of_another(text: str) -> bool:
    """A line that may be another table's title. "First floor" between the rows is none."""
    return ds._strange(text) or re.search(r"\bschedule\b", text, re.IGNORECASE) is not None


def _form(text: str) -> str:
    """How it is written, its numbers left out: "Sheet 1 of 2" and "Sheet 2 of 2" are one."""
    return re.sub(r"\d+", "0", ds._plain(text))


def _marks(cell: str) -> list[str]:
    """The tags a row is for: one, or several and ranges as on a card."""
    text = " ".join(cell.split())
    return [text] if MARK.fullmatch(key(text)) and len(text.split()) <= 3 else _named(_no_status(text))


def _closed(t: ds._Table) -> ds._Table:
    """A table whose first or last upright is not drawn ends where its level rules do."""
    x0, x1 = min(f[1] for f in t.flat), max(f[2] for f in t.flat)
    return replace(t, xs=(*([x0] if t.xs[0] - x0 > 3 else []), *t.xs, *([x1] if x1 - t.xs[-1] > 3 else [])))


def _of_tags(t: ds._Table, words: Sequence[ds.Word], below: float) -> int | None:
    for i, (xa, xb) in enumerate(zip(t.xs, t.xs[1:], strict=False)):
        cells = [c for ya, yb in zip(t.ys, t.ys[1:], strict=False) if ya >= below - 1e-6 and (c := ds._cell(words, xa, ya, xb, yb))]
        if cells and sum(bool(MARK.fullmatch(key(c))) for c in cells) > len(cells) / 2:
            return i
    return None


def _paired(columns: Sequence[ds._Column]) -> list[ds._Column]:
    """A height whose heading says nothing but that, right beside a width, is the same thing's; so is a width beside a height. "Sill height" says more."""
    out = list(columns)
    for i, c in enumerate(out):
        if c.side in SIDES and not c.kind and set(ds._plain(c.heading).split()) <= set(ds.WORDS["size"]):
            for j in (i - 1, i + 1):
                if 0 <= j < len(out) and out[j].side in SIDES and out[j].side != c.side and out[j].kind and not any(
                        o.kind == out[j].kind and o.side == c.side for o in columns):
                    out[i] = replace(c, kind=out[j].kind, sure=out[j].sure)
                    break
    return out


def _row(mark: str, cells: Sequence[str], columns: Sequence[ds._Column], at: int) -> Row:
    sizes: list[Said] = []
    doubts: list[str] = []
    sides: dict[tuple[str, str], dict[str, float]] = {}
    clash: set[tuple[str, str]] = set()
    aside: list[Said] = []
    for i, (cell, c) in enumerate(zip(cells, columns, strict=True)):
        text, heading = " ".join(cell.split()), " ".join(c.heading.split())
        if ds.TAKEN_OUT in text and i != at:
            doubts.append(ds.taken_out(heading))
        if i == at or not text or c.kind in ("thick", "count", "fire"):
            continue
        of = c.kind if c.kind in ("hole", "frame", "leaf", "clear") else ""
        pairs = _pairs(text) if c.side in ("size", "") and (c.side or of) else []
        number = _number(text) if c.side in SIDES else None
        if not c.side and not of:
            if _doubtful(text) and _of_size(f"{heading} {text}"):          # "Size TBC" in the notes; "Colour TBC" is not of the size
                doubts.append(f'the schedule prints "{text}" for it')
            continue                                           # a note: its sizes are of nothing the sheet's headings name
        known = _known(heading, of)
        if c.side in SIDES and not known:                      # a sill's height, a reveal's width: one side of we do not know what
            if number:
                aside.append(Said(of, *(number if c.side == x else None for x in SIDES), heading, False))
            continue
        for w, h, beside in pairs:
            said = _said(w, h, beside)
            sizes.append(replace(said, of=said.of or of, words=" ".join(f"{heading} {beside}".split()), known=said.known and known))
        if number:
            here = sides.setdefault((of, heading if not of else ""), {})
            if here.setdefault(c.side, number) != number:                         # two columns that say they are the same side of the same thing
                clash.add((of, c.side))
                doubts.append(f"two columns print different sizes for its {of or 'size'}")
        elif not pairs and any(ch.isdigit() for ch in text):
            doubts.append(f'the column "{heading}" prints what is not read')
        for t in (text, heading):
            if _doubtful(t):
                doubts.append(f'the schedule prints "{t}" for its size')
    for (of, _), s in _merged(sides).items():
        sizes.append(Said(of, *(None if (of, x) in clash else s.get(x) for x in SIDES), of))
    return Row(mark, tuple(dict.fromkeys(sizes)), tuple(dict.fromkeys(doubts)), tuple(dict.fromkeys(" ".join(c.split()) for c in cells if status_in(c))),
               tuple(dict.fromkeys(aside)))


def _known(text: str, of: str) -> bool:
    """Every word beside a size is one we know, and none names a second thing: what stands there is then the size of `of`, or of nothing said (""). Words of
    doubt and of status are known: they ask their own question."""
    text = text.lower()
    for w in (*WORDS["doubt"], *WORDS["status"]):
        text = re.sub(w, " ", text)
    plain = ds._plain(text)
    mine = {w for kind, ways, more in ds.WORDS["kinds"] if kind == of for w in (*" ".join(ways).split(), *more)}
    return set(plain.split()) <= {*ds.WORDS["size"], *WIDE, *HIGH, *WORDS["plain"], *mine} and set(ds._kinds(plain)) <= {of}


def _said(width: float, height: float, beside: str) -> Said:
    """A width by height, of what the words on its own line say."""
    named = ds._kinds(ds._plain(beside))
    of = named[0] if named else ""
    return Said(of, width, height, beside, _known(beside, of))


def _merged(sides: Mapping[tuple[str, str], dict[str, float]]) -> dict[tuple[str, str], dict[str, float]]:
    """A width and a height with no word of what they are of are one size when there is one of each."""
    bare = {k: s for k, s in sides.items() if not k[0]}
    if len(bare) == 2 and {n for s in bare.values() for n in s} == {"width", "height"}:
        return {**{k: s for k, s in sides.items() if k[0]}, ("", ""): {n: v for s in bare.values() for n, v in s.items()}}
    return dict(sides)


# ---- cards ----------------------------------------------------------------------------------------------------

def _cards(words: Sequence[ds.Word], rules: Sequence[Line]) -> list[Row]:
    lines = _lines(words)
    up = ds._one_line([(a[0], *sorted((a[1], b[1]))) for a, b in rules if abs(a[0] - b[0]) < ds.NEAR_MM and abs(a[1] - b[1]) > 1])
    heads = [(at, text, got) for at, text in lines if (m := LABEL.match(text)) and (got := _named(_no_status(text[m.end():])))]
    out = []
    for (x, y), head, marks in heads:
        ends = min((b for (a, b), _, _ in heads if abs(a - x) <= EDGE_MM and b > y + 0.1), default=float("inf"))
        box = [q for at, p, q in up if 0 <= x - at <= SIDE_MM and p <= y + SIDE_MM and q > y + SIDE_MM]
        body, last = [], y
        for (a, b), t in lines:
            if abs(a - x) <= EDGE_MM and y < b < min(ends, *box, float("inf")):
                if not box and b - last > APART_MM:
                    break
                body.append(t)
                last = b
        status = [t for t in (head, *body) if status_in(t)]
        status += [f"{a} {b}" for a, b in pairwise(body) if status_in(f"{a} {b}") and not status_in(a) and not status_in(b)]
        sizes, doubts = [], []
        for t in body:
            pairs = _pairs(t)
            sizes += [_said(*p) for p in pairs]
            if ds.TAKEN_OUT in t:
                doubts.append("a number in its card is taken out, as it may be an amount")
            if _doubtful(t) and (pairs or _of_size(t)):
                doubts.append(f'the sheet prints "{t}" in its card')
        if sizes or doubts or status or any(_of_size(t) for t in body):                   # a size not read is asked about, not left out
            out += [Row(m, tuple(dict.fromkeys(sizes)), tuple(dict.fromkeys(doubts)), tuple(dict.fromkeys(status))) for m in marks]
    return out


def _no_status(text: str) -> str:
    """The tags a card's first line names, without a word about their status after them: "Q.01 (existing)"."""
    at = min((m.start() for w in WORDS["status"] for m in re.finditer(w, text.lower())), default=None)
    return text if at is None else text[:at].rstrip(" -–:,;(/")


def _lines(words: Sequence[ds.Word]) -> list[tuple[tuple[float, float], str]]:
    """The page's lines of words, each with where it starts (x) and its middle (y)."""
    return sorted((((ln[0][1][0], ds._mid(ln[0])[1]), " ".join(w[0] for w in ln)) for ln in word_lines(words)), key=lambda x: (x[0][1], x[0][0]))


def word_lines(words: Sequence[ds.Word]) -> list[list[ds.Word]]:
    """The words of each line; a wide gap ends a line."""
    out: list[list[ds.Word]] = []
    rows: dict[int, list[list[ds.Word]]] = {}
    for w in sorted(words, key=lambda w: (w[1][0], w[1][1])):
        mid, high = ds._mid(w)[1], w[1][3] - w[1][1]
        near = [ln for r in (-1, 0, 1) for ln in rows.get(round(mid / 3) + r, ()) if abs(ds._mid(ln[-1])[1] - mid) < 0.4 * high and -high < w[1][0] - ln[-1][1][2] <= LINE_GAP * high]
        if near:
            max(near, key=lambda ln: ln[-1][1][2]).append(w)
        else:
            out.append([w])
            rows.setdefault(round(mid / 3), []).append(out[-1])
    return out


def read_lines(words: Sequence[ds.Word]) -> list[str]:
    """The page's lines of words, from the top."""
    return [t for _, t in _lines(words)]


def _named(text: str) -> list[str]:
    """The tags a card is for: some, and ranges. [] when any part is neither."""
    out: list[str] = []
    for part in re.split(r"\s*(?:,|&|\band\b)\s*", text.strip().rstrip(".")):
        ends = next((e for sep in (r"\s+(?:-|–|to)\s+", r"\s*(?:-|–)\s*") if len(e := [x for x in re.split(sep, part) if x]) == 2), [])          # "Q-01 to Q-03" has dashes of its own
        if MARK.fullmatch(key(part)) and not (len(ends) == 2 and MARK.fullmatch(key(ends[0]))):
            out.append(part)
        elif len(ends) == 2 and (got := _range(*ends)):
            out += got
        else:
            return []
    return out


def _range(a: str, b: str) -> list[str]:
    x, y = re.fullmatch(r"(.*?\D)(\d+)", a), re.fullmatch(r"(.*?\D)?(\d+)", b)
    if not x or not y or not MARK.fullmatch(key(a)) or (y[1] and key(y[1]) != key(x[1])) or not 0 < int(y[2]) - int(x[2]) <= RANGE:
        return []
    return [f"{x[1]}{n:0{len(x[2])}d}" for n in range(int(x[2]), int(y[2]) + 1)]


# ---- words ----------------------------------------------------------------------------------------------------

def _pairs(text: str) -> list[tuple[float, float, str]]:
    """Each width by height of a line, metres, with the line's other words. Sides said to be the other way round are turned."""
    beside = " ".join(PAIR.sub(" ", text).replace(":", " ").split())
    out = []
    for m in PAIR.finditer(text):
        a, b = (float(m[i].replace(",", "")) / 1000 for i in (1, 3))
        if (m[2] or "").lower() in HIGH or (m[4] or "").lower() in WIDE:
            a, b = b, a
        if all(SIDE_M[0] <= v <= SIDE_M[1] for v in (a, b)):
            out.append((a, b, beside))
    return out


def _number(text: str) -> float | None:
    """The whole text is one side, metres."""
    m = ds.NUMBER.fullmatch(text.strip())
    n = float(m[1].replace(",", "")) / 1000 if m else None
    return n if n is not None and SIDE_M[0] <= n <= SIDE_M[1] else None


def _pair(text: str) -> bool:
    return bool(_pairs(text))


def _doubtful(text: str) -> bool:
    return any(re.search(w, text.lower()) for w in WORDS["doubt"])


def _of_size(text: str) -> bool:
    """A line that speaks of a size or an opening, prints a number of one, or says nothing but its doubt."""
    plain = ds._plain(text)
    rest = plain
    for w in WORDS["doubt"]:
        rest = re.sub(w, " ", rest)
    here = set(rest.split())
    return not here or bool(here & {*ds.WORDS["size"], "opening"} - {"x", "by"}) or bool(ds._kinds(plain)) or bool(re.search(r"\b\d{3,4}\b", plain))


__all__ = ["HOLE", "Going", "Row", "Said", "Size", "read_lines", "read_page", "read_rows", "settle", "unsure", "values", "word_lines"]
