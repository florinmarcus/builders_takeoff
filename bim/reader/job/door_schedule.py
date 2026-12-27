"""A door schedule printed as a ruled table: each row's mark, rooms and sizes. A column counts only for what
its own heading says, every word of it understood; a table that is no door schedule gives no rows; what is not settled is a doubt (design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from bim.bimmodel.elements import Line

WORDS = json.loads((Path(__file__).parent / "door_words.json").read_text())
Box = tuple[float, float, float, float]
Word = tuple[str, Box]
NEAR_MM = 0.3                 # rules this close are one
SHARE = 0.5                   # a column's rule runs down at least this part of the table; so does a row's across it
HEAD_MM = 25.0                # the heading stands this near above the first row, the title too
SIZE = re.compile(r"(\d{3,4})\s*x\s*(?:(\d{3,4})|\(\s*(\d{3,4})\s*-\s*(\d{1,3})\s*\))(?:\s*x\s*\d{2,3})?(?!\s*x?\s*\d)", re.IGNORECASE)
NUMBER = re.compile(r"(\d{3,4}|\d{1,2},\d{3})(?:\s*mm)?", re.IGNORECASE)
SIDE_M = (0.3, 4.0)
LONE = re.compile(r"(?<![\w.,/-])(\d{3,4})(?:\s*mm)?(?![\w.,/-])", re.IGNORECASE)      # a number that stands by itself: a mark or a room may hold others
MARK = re.compile(r"(?=\S*\d)\S+|[A-Za-z]{1,2} \d+[A-Za-z]?")                              # one word with a number in it, or a letter or two and a number
ANY = re.compile(r"(?<!\d)(\d{3,4})(?!\d)")
OTHER = re.compile(r"\d\s*(?:['\u2019\u2032\x22]|(?:ft|feet|in|inch|inches|cm|m)\b)|\d{7,8}", re.IGNORECASE)   # other units; a width and height run together


@dataclass(frozen=True)
class Row:
    """One door of the schedule, metres. `leaves`: the leaf sizes printed, one or two. `leaf_is`: whether a width is one leaf's or both.
    `unread`: why its sizes cannot be trusted, or empty."""
    mark: str
    rooms: tuple[str, ...]
    hole_w: float | None
    hole_h: float | None
    leaves: tuple[tuple[float, float | None], ...]
    leaf_is: str                          # "one leaf", "both leaves" or "not told"
    fire: str                             # as printed; "none"; "not said"
    unread: str


@dataclass(frozen=True)
class Schedule:
    rows: dict[str, Row]
    headings: tuple[tuple[str, str], ...]  # each column's heading and what it was read as


@dataclass(frozen=True)
class _Table:
    xs: tuple[float, ...]                 # the columns' rules
    ys: tuple[float, ...]                 # the rows' rules


def read_schedule(words: Sequence[Word], rules: Sequence[Line]) -> Schedule:
    """`words` and `rules` (straight lines) of a page as displayed, mm, y down. Every ruled table that is a door schedule."""
    return read_pages([(words, rules)])


def read_pages(pages: Iterable[tuple[Sequence[Word], Sequence[Line]]]) -> Schedule:
    """The pages of one file, in order. The first table of a page goes on from the last of the page before when its columns stand at the same
    places and it says nothing else of itself: then the headings printed there hold for it too."""
    rows: list[Row] = []
    heads: list[tuple[str, str]] = []
    going: _Going | None = None
    for words, rules in pages:
        last: tuple[float, _Going | None] = (-math.inf, None)
        for n, t in enumerate(_tables(rules)):
            got = _read(t, words, going if n == 0 else None)
            rows += got[0]
            heads += got[1]
            last = max(last, (t.ys[-1], got[2]), key=lambda x: x[0])
        going = last[1]
    return Schedule(together(rows), tuple(dict.fromkeys(heads)))


def together(rows: Iterable[Row]) -> dict[str, Row]:
    """Rows of one or more schedules by their mark. A mark with two different rows is not trusted."""
    out: dict[str, Row] = {}
    for r in rows:
        old = out.get(r.mark)
        out[r.mark] = r if old is None or old == r else replace(old, unread="the schedule prints this mark twice, with two different rows")
    return out


# ---- the table ----------------------------------------------------------------------------------------------

def _tables(rules: Sequence[Line]) -> list[_Table]:
    """Ruled blocks with at least two columns; blocks one under the other with the same columns are one table."""
    up = _one_line([(a[0], *sorted((a[1], b[1]))) for a, b in rules if abs(a[0] - b[0]) < NEAR_MM and abs(a[1] - b[1]) > 1])
    flat = _one_line([(a[1], *sorted((a[0], b[0]))) for a, b in rules if abs(a[1] - b[1]) < NEAR_MM and abs(a[0] - b[0]) > 1])
    blocks = []
    for ups, flats in _blocks(up, flat):
        x0, x1 = min(f[1] for f in flats), max(f[2] for f in flats)
        y0, y1 = min(u[1] for u in ups), max(u[2] for u in ups)
        xs = _long(ups, y1 - y0)
        ys = _long(flats, x1 - x0)
        if len(xs) >= 3 and len(ys) >= 2:
            blocks.append(_Table(xs, ys))
    out: list[_Table] = []
    for b in sorted(blocks, key=lambda b: b.ys[0]):
        home = next((i for i, t in enumerate(out) if _same_columns(t, b)), None)
        if home is None:
            out.append(b)
        else:
            out[home] = _Table(max(out[home].xs, b.xs, key=len), tuple(sorted({*out[home].ys, *b.ys})))
    return out


def _one_line(pieces) -> list[tuple[float, float, float]]:
    """(place, from, to): pieces on one line that touch are one."""
    rows: dict[int, list] = defaultdict(list)
    for p in sorted(pieces):
        rows[round(p[0] / NEAR_MM)].append(p)
    out: list[tuple[float, float, float]] = []
    for key in sorted(rows):
        for at, a, b in sorted(rows[key], key=lambda p: p[1]):
            if out and round(out[-1][0] / NEAR_MM) == key and a <= out[-1][2] + NEAR_MM:
                out[-1] = (out[-1][0], out[-1][1], max(out[-1][2], b))
            else:
                out.append((at, a, b))
    return out


def _blocks(up, flat) -> list[tuple[list, list]]:
    """The rules that touch each other, together."""
    home = list(range(len(up) + len(flat)))

    def root(i: int) -> int:
        while home[i] != i:
            home[i] = home[home[i]]
            i = home[i]
        return i
    for i, (x, y0, y1) in enumerate(up):
        for j, (y, x0, x1) in enumerate(flat):
            if x0 - NEAR_MM <= x <= x1 + NEAR_MM and y0 - NEAR_MM <= y <= y1 + NEAR_MM:
                home[root(i)] = root(len(up) + j)
    out: dict[int, tuple[list, list]] = defaultdict(lambda: ([], []))
    for i, u in enumerate(up):
        out[root(i)][0].append(u)
    for j, f in enumerate(flat):
        out[root(len(up) + j)][1].append(f)
    return [b for b in out.values() if b[0] and b[1]]


def _long(lines, whole: float) -> tuple[float, ...]:
    """Where the rules stand that run over enough of the block, pieces at one place taken together."""
    at: list[list[float]] = []
    for p, a, b in sorted(lines):
        if at and p - at[-1][0] <= 2 * NEAR_MM:
            at[-1][1] += b - a
        else:
            at.append([p, b - a])
    return tuple(p for p, n in at if n >= SHARE * whole)


def _same_columns(t: _Table, b: _Table) -> bool:
    small, big = sorted((t.xs, b.xs), key=len)
    return len(big) - len(small) <= 1 and all(min(abs(x - y) for y in big) <= 2 * NEAR_MM for x in small)


# ---- its words ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Column:
    """What a column's own heading says. `sure`: every word of it is understood; only then does the column count for its kind."""
    kind: str                             # a kind of the words file, "count", or "" for none it knows
    side: str                             # "width", "height", "size" (both, or not told which) or "" for no word of size
    sure: bool
    claims: bool                          # it names a leaf or a hole and a size, whatever else it says
    door_size: bool                       # it names the size of a leaf, a hole or a door
    leaf_is: str                          # "one leaf", "both leaves" or "not told"
    bare: bool                            # a mark that may be a row's number: "No", with no word of whose


def _column(heading: str) -> _Column:
    text = _plain(heading)
    here = text.split()
    wide, high = (any(w in WORDS[s] for w in here) for s in ("width", "height"))
    side = "size" if wide and high else "width" if wide else "height" if high else "size" if any(w in WORDS["size"] for w in here) else ""
    if _says("count", text):
        return _Column("count", "", True, False, False, "not told", False)
    found = [(kind, ways, more) for kind, ways, more in WORDS["kinds"] if any(re.search(rf"\b{w}\b", text) for w in ways)]
    claims = bool(side) and any(kind in ("leaf", "hole") for kind, _, _ in found)
    kind, ways, more = found[0] if found else ("", [], [])
    known = {*" ".join(ways).split(), *more, *(WORDS["size"] if kind in ("clear", "frame", "leaf", "hole") else [])}
    if kind == "thick" and set(here) <= known:                # how thick a thing is says nothing of how wide
        return _Column(kind, "", True, False, False, "not told", False)
    leaf_is = "one leaf" if _says("one_leaf", text) else "both leaves" if _says("both_leaves", text) else "not told"
    sure, door = bool(kind) and set(here) <= known, bool(side) and set(here) <= {"door", *WORDS["size"]}
    return _Column(kind, side, sure, claims, door or (sure and claims), leaf_is, kind == "mark" and set(here) <= set(WORDS["bare_mark"]))


@dataclass(frozen=True)
class _Going:
    """What a table that may go on overleaf has said: where its columns stand, its headings and its title."""
    xs: tuple[float, ...]
    columns: tuple[_Column, ...]
    mark: int
    two_rows: bool
    title: tuple[str, ...]
    heading: str
    forms: frozenset[str]                 # how its marks are written, the numbers left out
    other: bool                           # a line between its rows may have been another table's title


def _goes_on(t: _Table, title: Sequence[str], before: _Going | None) -> bool:
    """Its columns stand where the other's did, and every line printed above it was above the other too."""
    return before is not None and len(t.xs) == len(before.xs) and all(abs(a - b) <= 2 * NEAR_MM for a, b in zip(t.xs, before.xs, strict=True)) and (
        {_plain(x) for x in title} <= {"", *map(_plain, before.title)})


def _read(t: _Table, words: Sequence[Word], before: _Going | None = None) -> tuple[list[Row], list[tuple[str, str]], _Going | None]:
    """The rows under each heading row of the table, and what it leaves for the next page. Several tables may stand one under the other in the
    same columns: a new heading, or a title between the rows, starts afresh. `before`: the table that ended the page before."""
    x0, x1 = t.xs[0], t.xs[-1]
    mine = [w for w in words if x0 - 1 <= _mid(w)[0] <= x1 + 1 and t.ys[0] - HEAD_MM <= _mid(w)[1] <= t.ys[-1]]
    title = _lines([w for w in mine if _mid(w)[1] < t.ys[0]])
    rows: list[Row] = []
    heads: list[tuple[str, str]] = []
    columns: list[_Column] = []
    mark, two_rows, begun, heading = None, False, False, ""
    forms: frozenset[str] = frozenset()
    other = False
    if on := _goes_on(t, title, before):
        columns, mark, two_rows, title, heading = list(before.columns), before.mark, before.two_rows, list(before.title), before.heading
        forms, other = before.forms, before.other
    for ya, yb in zip(t.ys, t.ys[1:], strict=False):
        cells = [_cell(mine, xa, ya, xb, yb) for xa, xb in zip(t.xs, t.xs[1:], strict=False)]
        now = [_column(c) for c in cells]
        at = None if any(re.search(r"\d{3}", c) for c in cells) else _mark_column(now)
        line, alone = _plain(" ".join(cells)), sum(bool(c) for c in cells) == 1
        form = "" if mark is None else re.sub(r"\d+", "0", _plain(cells[mark]))
        title_like = alone and (_strange(line) or _says("windows", line)) and not (
            mark is not None and cells[mark] and (form in forms or MARK.fullmatch(cells[mark].strip())))      # a row with only its mark filled
        if at is not None:
            columns, mark, two_rows, begun, heading = now, at, False, False, " ".join(cells)
            on, forms, other = False, frozenset(), False
            heads += [(" ".join(h.split()), " ".join((c.kind, c.side)) if c.sure else "") for h, c in zip(cells, now, strict=True)]
        elif mark is not None and re.search(r"\d", cells[mark]) and len(cells[mark].split()) <= 2 and not title_like:
            begun = True
            if (told := _schedule(columns, mark, title, heading)) is not None:
                why = [told, "a line between the rows may be another table's title" if other else "",
                       "the row stands overleaf and its mark is not written as those before" if on and form not in forms else ""]
                rows.append(_row(cells, columns, mark, two_rows, [x for x in why if x and x != "windows"], told == "windows"))
                other = other or (on and form not in forms)                                     # and no row after it is sure
                forms |= frozenset() if on else {form}
        elif _says("doors", line) or _says("windows", line):
            title, other = [" ".join(" ".join(cells).split())], False
        elif mark is not None and _strange(line) and ((alone and (begun or on or cells[mark])) or (begun and cells[mark])):
            other = True
        elif on and not begun and not alone:                              # overleaf, a first row of words: headings of its own
            mark = None
        elif mark is not None and not begun and any(c.side or c.kind for c in now):
            two_rows = True
    return rows, heads, None if mark is None else _Going(t.xs, tuple(columns), mark, two_rows, tuple(title), heading, forms, other)


def _strange(text: str) -> bool:
    """A line with a word that is neither a floor nor another plain word of a door schedule's title; words of size alone are no title."""
    return not set(_plain(text).split()) <= set(WORDS["size"]) and any(w not in WORDS["title"] and not re.search(r"\d", w) for w in _plain(text).split())


def _mark_column(columns: Sequence[_Column]) -> int | None:
    """The one column that holds the doors' marks, in a row with one more heading at least. One that says whose mark goes before a bare "No";
    two that fit alike: neither."""
    marks = [i for i, c in enumerate(columns) if c.kind == "mark" and c.sure]
    marks = [i for i in marks if not columns[i].bare] or marks
    return marks[0] if len(marks) == 1 and any(c.kind or c.side for i, c in enumerate(columns) if i != marks[0]) else None


def _schedule(columns: Sequence[_Column], mark: int, title: Sequence[str], heading: str) -> str | None:
    """None: no door schedule. Else why its rows may not be doors, or their marks not marks; "" for no doubt."""
    lines = [_plain(x) for x in title]
    says = " ".join([*lines, _plain(heading)])
    doors, windows = _says("doors", says), _says("windows", says)
    leaf = any(c.kind == "leaf" and c.sure and c.side for c in columns)
    size = leaf or (doors and any(c.door_size for c in columns))
    named = any(_says("schedule", x) for x in lines) and not columns[mark].bare
    if (windows and not (doors and leaf)) or not (size or named):
        return None
    if columns[mark].bare:
        return "the heading does not say that its numbers are the doors' own"
    about = [x for x in lines if _says("doors", x) or "schedule" in x]
    if not doors or any(_strange(x) for x in about):
        return "the table's title does not say plainly that its rows are doors"
    return "windows" if windows else ""


def _row(cells: Sequence[str], columns: Sequence[_Column], mark: int, two_rows: bool, why: Sequence[str], windows: bool) -> Row:
    seen: dict[tuple[str, str], set[float]] = defaultdict(set)
    pairs: set[tuple[tuple[float, float], ...]] = set()
    said: set[str] = set()
    doubts = list(why)
    rooms, fire, lone = [], "not said", False
    for cell, c in zip(cells, columns, strict=True):
        text = " ".join(cell.split())
        lone = lone or _may_hold_a_leaf(text, c)
        if not text or text.lower() in WORDS["nothing"]:
            if c.kind == "fire" and c.sure and text:
                fire = "none"
        elif c.kind == "room" and c.sure:
            rooms.append(text)
        elif c.kind == "fire" and c.sure:
            fire = text
        elif c.kind in ("hole", "leaf") and c.sure:
            sizes, n = _sizes(text), _number(text)
            if sizes and c.side in ("size", "") and (c.kind == "leaf" or len(sizes) == 1):
                if c.kind == "leaf":
                    pairs.add(sizes)
                else:
                    seen["hole", "width"].add(sizes[0][0])
                    seen["hole", "height"].add(sizes[0][1])
            elif n is not None and c.side in ("width", "height"):
                seen[c.kind, c.side].add(n)
            elif re.search(r"\d" if c.side else r"\d{2}", text):
                doubts.append(f"a printed {c.kind} size could not be read")
            elif c.side:
                doubts.append(f"words stand where the {c.kind} size should be")
            if c.kind == "leaf" and (sizes or n is not None):                              # only a column that gives a width speaks of one leaf or both
                said.add(c.leaf_is)
        elif re.search(r"\d{2}", text):
            if c.claims:
                doubts.append("a printed size stands under a heading that is not understood")
            elif c.kind not in ("clear", "frame") and _sizes(text) or (not c.sure and c.side):   # it may be the leaf's: no door is sure beside it
                doubts.append("a printed size stands under a heading that does not say whose it is")
    if seen["leaf", "width"]:
        pairs.add(((min(seen["leaf", "width"]), min(seen["leaf", "height"], default=None)),))
    leaves = min(pairs, key=lambda p: (len(p), p[0][0]), default=())
    hole_w, hole_h = (min(seen["hole", s], default=None) for s in ("width", "height"))
    if two_rows:
        doubts.append("the headings stand in two rows")
    if len({tuple(w for w, _ in p) for p in pairs}) > 1 or any(len(v) > 1 for v in seen.values()) or len(said - {"not told"}) > 1:
        doubts.append("two columns print different sizes for one thing")
    if any(h is not None and w > h for w, h in (*leaves, (hole_w or 0, hole_h))):
        doubts.append("a printed size is wider than it is high: which side is which is not told")
    if lone and not leaves:
        doubts.append("no leaf size is read, and a number that may be one stands under another heading")
    if windows and not leaves:
        doubts.append("the schedule holds windows too, and the row prints no leaf")
    leaf_is = next(iter(said - {"not told"}), "not told")
    return Row(" ".join(cells[mark].split()), tuple(rooms), hole_w, hole_h, leaves, leaf_is, fire, "; ".join(dict.fromkeys(doubts)))


def _may_hold_a_leaf(text: str, c: _Column) -> bool:
    """A number the size of a door stands in a cell whose heading does not say what it measures."""
    if c.sure and (c.side or c.kind in ("hole", "leaf", "thick", "count")):
        return False
    way = LONE if c.sure else ANY
    return bool(OTHER.search(text)) or any(SIDE_M[0] <= int(m[1]) / 1000 <= SIDE_M[1] for m in way.finditer(text))


def _sizes(text: str) -> tuple[tuple[float, float], ...]:
    """The width by height sizes of a cell, one or two, when the cell holds nothing else."""
    out = [(int(m[1]) / 1000, (int(m[2]) if m[2] else int(m[3]) - int(m[4])) / 1000) for m in SIZE.finditer(text)]
    rest = re.sub(r"mm|and|[\s,;&]", "", SIZE.sub("", text.lower()))
    ok = not rest and len(out) <= 2 and all(SIDE_M[0] <= v <= SIDE_M[1] for s in out for v in s)
    return tuple(out) if ok else ()


def _number(text: str) -> float | None:
    m = NUMBER.fullmatch(text.strip())
    n = int(m[1].replace(",", "")) / 1000 if m else None
    return n if n is not None and SIDE_M[0] <= n <= SIDE_M[1] else None


def _lines(words: Sequence[Word]) -> list[str]:
    return _cell(words, -math.inf, -math.inf, math.inf, math.inf).split("\n")


def _cell(words, x0, y0, x1, y1) -> str:
    """The words whose middle stands in the cell, line by line."""
    here = sorted((w for w in words if x0 <= _mid(w)[0] < x1 and y0 <= _mid(w)[1] < y1), key=lambda w: _mid(w)[1])
    lines: list[list[Word]] = []
    for w in here:
        if lines and _mid(w)[1] - _mid(lines[-1][0])[1] < 0.5 * (w[1][3] - w[1][1]):
            lines[-1].append(w)
        else:
            lines.append([w])
    return "\n".join(" ".join(w[0] for w in sorted(ln, key=lambda w: w[1][0])) for ln in lines)


def _mid(w: Word) -> tuple[float, float]:
    b = w[1]
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def _says(name: str, plain: str) -> bool:
    return any(re.search(w, plain) for w in WORDS[name])


__all__ = ["Row", "Schedule", "read_pages", "read_schedule", "together"]
