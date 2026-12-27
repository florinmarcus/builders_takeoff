"""A door schedule printed as a ruled table: each row's mark, rooms and sizes. The heading alone says which number is the hole, the frame, the clear
way or the leaf; a number under no known heading is no size (design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Sequence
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
    """`words` and `rules` (straight lines) of a page as displayed, mm, y down. Every ruled table with a mark column and a word for doors."""
    rows: dict[str, Row] = {}
    heads: list[tuple[str, str]] = []
    for t in _tables(rules):
        got = _read(t, words)
        if got is None:
            continue
        heads += got[1]
        for r in got[0]:
            old = rows.get(r.mark)
            rows[r.mark] = r if old is None or old == r else replace(old, unread="the schedule prints this mark twice, with two different rows")
    return Schedule(rows, tuple(dict.fromkeys(heads)))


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

def _read(t: _Table, words: Sequence[Word]) -> tuple[list[Row], list[tuple[str, str]]] | None:
    x0, x1 = t.xs[0], t.xs[-1]
    mine = [w for w in words if x0 - 1 <= _mid(w)[0] <= x1 + 1 and t.ys[0] - HEAD_MM <= _mid(w)[1] <= t.ys[-1]]
    bands = [[_cell(mine, xa, ya, xb, yb) for xa, xb in zip(t.xs, t.xs[1:], strict=False)] for ya, yb in zip(t.ys, t.ys[1:], strict=False)]
    at = next((i for i, cells in enumerate(bands) if _kinds(cells) is not None), None)
    if at is None:
        return None
    heads = bands[at]
    kinds = _kinds(heads)
    above = " ".join(w[0] for w in mine if _mid(w)[1] < t.ys[at + 1])
    if not _any("doors", above) or (_any("windows", above) and not any(k == "leaf" for k, _ in kinds)):
        return None
    column = next(i for i, (k, _) in enumerate(kinds) if k == "mark")
    rows = [_row(cells, heads, kinds, column) for cells in bands[at + 1:] if re.search(r"\d", cells[column]) and len(cells[column].split()) <= 2]
    return rows, [(" ".join(h.split()), " ".join(k)) for h, k in zip(heads, kinds, strict=True)]


def _kinds(cells: Sequence[str]) -> list[tuple[str, str]] | None:
    """What each cell says when this is the heading row: a mark column and at least one more it knows; else None."""
    out = []
    for c in cells:
        if re.search(r"\d{3}", c):
            return None
        text = _plain(c)
        kind = next((k for k, ways in WORDS["columns"] if any(re.search(w, text) for w in ways)), "")
        if kind == "mark" and any(re.search(w, text) for w in WORDS["not_mark"]):
            kind = ""
        side = "width" if _any("width", c) else "height" if _any("height", c) else ""
        out.append((kind, side))
    kinds = [k for k, _ in out]
    return out if "mark" in kinds and sum(bool(k) for k in kinds) >= 1 and len(cells) >= 2 else None


def _row(cells, heads, kinds, column: int) -> Row:
    hole: dict[str, float] = {}
    leaf: dict[str, float] = {}
    leaves: tuple[tuple[float, float | None], ...] = ()
    rooms, fire, leaf_is, unread = [], "not said", "not told", ""
    for cell, head, (kind, side) in zip(cells, heads, kinds, strict=True):
        text = " ".join(cell.split())
        if kind == "room" and text:
            rooms.append(text)
        elif kind == "fire" and text:
            fire = "none" if text.lower() in WORDS["no_fire"] else text
        elif kind in ("hole", "leaf"):
            sizes = _sizes(text)
            if kind == "leaf" and _any("one_leaf", head):
                leaf_is = "one leaf"
            elif kind == "leaf" and _any("both_leaves", head):
                leaf_is = "both leaves"
            if sizes and not side:
                if any(w > h for w, h in sizes):
                    unread = "a printed size is wider than it is high: which side is which is not told"
                if kind == "leaf":
                    leaves = sizes
                else:
                    hole = {"width": sizes[0][0], "height": sizes[0][1]}
            elif (n := _number(text)) is not None and side:
                (leaf if kind == "leaf" else hole)[side] = n
            elif re.search(r"\d{3}", text):
                unread = f"a printed {kind} size could not be read"
        elif kind == "" and side and _number(text) is not None:
            unread = unread or "a printed size stands under a heading that does not say whose it is"
    if not leaves and "width" in leaf:
        leaves = ((leaf["width"], leaf.get("height")),)
    return Row(" ".join(cells[column].split()), tuple(rooms), hole.get("width"), hole.get("height"), leaves, leaf_is, fire, unread)


def _sizes(text: str) -> tuple[tuple[float, float], ...]:
    out = []
    for m in SIZE.finditer(text):
        h = int(m[2]) if m[2] else int(m[3]) - int(m[4])
        out.append((int(m[1]) / 1000, h / 1000))
    ok = len(out) <= 2 and all(SIDE_M[0] <= v <= SIDE_M[1] for s in out for v in s)
    return tuple(out) if ok else ()


def _number(text: str) -> float | None:
    m = NUMBER.fullmatch(text.strip())
    n = int(m[1].replace(",", "")) / 1000 if m else None
    return n if n is not None and SIDE_M[0] <= n <= SIDE_M[1] else None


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


def _any(name: str, text: str) -> bool:
    return any(re.search(w, _plain(text)) for w in WORDS[name])


__all__ = ["Row", "Schedule", "read_schedule"]
