"""A sheet's title block by its labels: sheet number, revision, scale, paper size, title (drawing reader, a whole job, step 1).
Plain code, no AI. A value stands behind its label, below it or beside it, and must look like one. Design: architecture/design/bim-reader-job.md,
"The drawing list as built".
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from bim.reader.job.level_sheet import TextItem
from bim.reader.job.page_view import Box, hull
from bim.reader.job.storeys import CODE, codes_only
from bim.reader.job.titles import (
    DATE,
    WORDS,
    a_level,
    is_title,
    known,
    odd_scale,
    plain,
    scales_in,
)

ZONE_LABELS = 3                 # so many different labels together are a title block
ZONE_MM = 60.0                  # a label this near another belongs to the same block
MARGIN_MM = 6.0
BELOW = 3.0                     # a value lies at most so many letter heights below its label
BESIDE_MM = 45.0
ASIDE_MM = 30.0                 # below, a value may start so far to the right of its label: both stand in one box
BY_LABEL = "by its label"
NO_LABEL = "no place for a revision found"      # an empty cell says "none yet"; no cell says nothing
SIDE = 0.3                      # a title block takes at most this share of the page across, or down
REVISED = re.compile(r"[\s,/]+rev(?:ision)?\b[.:\s]*", re.IGNORECASE)      # "12-34 Rev B", in one cell
NUMBER = re.compile(r"(?=.*\d)[\w(][\w./\\() -]{1,40}")
A_REVISION = re.compile(r"(?:[A-Z]{1,2}|\d{1,2}|[A-Z]{1,2}\d{1,2}(?:\.\d+)?[A-Z]?|-)$|(?:[A-Z]\d{1,2}(?:\.\d+)?|[A-Z](?=\s*[:-]\s)|[A-Z]?\d{1,2}(?=\s+[|])|[A-Z](?=\s+[|]))(?=[\s:-])", re.IGNORECASE)      # alone; or before a date (|) or a note


@dataclass(frozen=True)
class Block:
    zone: Box | None = None
    number: str = ""
    number_how: str = ""
    revision: str = ""
    unread: str = ""                # what stands by the label "revision" and does not read as one, or that no such label is found
    size: str = ""
    size_unread: str = ""
    scales: tuple[tuple[int, str], ...] = ()      # every one it prints
    scale_unread: str = ""          # what stands there instead: "As shown", or a scale nobody uses
    title: str = ""


def _label(t: TextItem) -> tuple[str, str] | None:
    """(which label, what stands behind it on the same line), or None."""
    low = plain(t.text)
    for name, ps in WORDS["labels"].items():
        if low.replace(".", "") in ps or low in ps:
            return name, ""
    m = re.match(r"^\s*([^:]{2,24})\s*:\s*(\S.*)$", t.text)
    if m and plain(m[1]).replace(".", "") in {p for ps in WORDS["labels"].values() for p in ps}:
        return next(n for n, ps in WORDS["labels"].items() if plain(m[1]).replace(".", "") in ps), m[2].strip()
    m = re.match(r"^\s*(.*?)\s+(?=\S*\d)(\S+)$", t.text)                       # "DRAWING No. 12-34", with no colon
    if m and plain(m[1]).replace(".", "") in WORDS["labels"]["number"]:
        return "number", m[2]
    m = re.match(r"^\s*rev(?:ision)?\.?\s+([A-Z]{0,2}\d{0,2})\s*$", t.text, re.IGNORECASE)      # "Rev B"
    if m and m[1]:
        return "revision", m[1]
    return None


def _gap(a: Box, b: Box) -> float:
    return max(0.0, a[0] - b[2], b[0] - a[2]) + max(0.0, a[1] - b[3], b[1] - a[3])


def _zone(labels: list[tuple[TextItem, str, str]]) -> list[tuple[TextItem, str, str]]:
    """The labels of the title block: the group, each near another, with the most different ones, a sheet number or a scale among them."""
    left, best = list(range(len(labels))), []
    while left:
        group, todo = [], [left.pop(0)]
        while todo:
            i = todo.pop()
            group.append(i)
            near = [j for j in left if _gap(labels[i][0].box, labels[j][0].box) <= ZONE_MM]
            left = [j for j in left if j not in near]
            todo += near
        kinds = {plain(labels[i][0].text.split(":")[0]) for i in group}
        if len(kinds) >= ZONE_LABELS and {labels[i][1] for i in group} & {"number", "scale", "title"} and len(kinds) > len(best):
            best = [labels[i] for i in sorted(group)]
    return best


def _as_read(t: TextItem) -> Box:
    """A text's box with its own reading running right and down, however the page or the title block is turned."""
    x0, y0, x1, y1 = t.box
    return {(1, 0): t.box, (-1, 0): (-x1, -y1, -x0, -y0), (0, -1): (-y1, x0, -y0, x1), (0, 1): (y0, -x1, y1, -x0)}[t.way]


def _far(label: TextItem, t: TextItem) -> tuple[float, bool] | None:
    """How far a text stands from a label it may belong to, and whether it stands below it; None: it does not."""
    if t.way != label.way:
        return None
    (x0, y0, x1, y1), (a, b, _, d) = _as_read(label), _as_read(t)
    if a < x1 + ASIDE_MM and a > x0 - 5 and -0.5 * (high := max(label.height, t.height)) <= b - y1 <= BELOW * high:
        return abs(b - y1) + max(0.0, a - x1) / 3, True
    if min(y1, d) - max(y0, b) > 0.4 * min(y1 - y0, d - b) and -1 <= a - x1 <= BESIDE_MM:
        return max(0.0, a - x1) / 3, False
    return None


def _between(label: TextItem, o: TextItem, t: TextItem, below: bool) -> bool:
    """Whether another label stands between a label and a text: then the text is in that one's cell."""
    if o.way != label.way:
        return False
    (x0, y0, _, y1), (m0, n0, _, n1), (a, b, _, _) = _as_read(label), _as_read(o), _as_read(t)
    same_row = min(y1, n1) - max(y0, n0) > 0.4 * min(y1 - y0, n1 - n0)
    if same_row:
        return x0 + 1 < m0 <= a + 1
    return below and y1 - 0.5 <= n0 and n1 <= b + 0.5 and m0 <= a + 1 and m0 > x0 - 5


def _cells(labels: Sequence[TextItem], texts: Sequence[TextItem]) -> dict[int, list[TextItem]]:
    """Label id: the texts in its own cell, the nearest first. A text is in one cell, the nearest label's."""
    ids, out = {t.id for t in labels}, {t.id: [] for t in labels}
    for t in texts:
        if t.id in ids:
            continue
        near = [(far[0], label.id) for label in labels if (far := _far(label, t)) and not any(o is not label and _between(label, o, t, far[1]) for o in labels)]
        if near:
            far, i = min(near)
            out[i].append((far, t.id, t))
    return {i: [t for *_, t in sorted(got, key=lambda x: x[:2])] for i, got in out.items()}


def _column(first: TextItem, texts: Sequence[TextItem], ids: set[int]) -> list[TextItem]:
    """A text and those under it in letters of its size, one straight under another: the rows of a table of revisions."""
    out = [first]
    while True:
        x0, _, _, y1 = _as_read(out[-1])
        under = [(b[1], t.id, t) for t in texts if t.way == first.way and t.id not in ids and abs(t.height - first.height) < 0.15 * first.height and abs((b := _as_read(t))[0] - x0) <= 2 and 0 <= b[1] - y1 <= BELOW * t.height]
        if not under:
            return out
        out.append(min(under)[2])


ISSUES = {letter.upper(): k for k, letter in enumerate(WORDS["issues"])}      # shared before any issue, preliminary, tender, construction
REVISION = re.compile(r"([A-Z]{0,2})(\d{0,3})(?:\.(\d+))?([A-Z]?)")


def later(a: str, b: str) -> bool | None:
    """Whether revision a comes after b; None when the two cannot be put in order. '' is no revision yet, the first of all."""
    if a == b:
        return None
    if not a or not b:
        return bool(a)
    x, y = REVISION.fullmatch(a), REVISION.fullmatch(b)
    if not x or not y or bool(x[2]) != bool(y[2]):
        return None
    if not x[2]:                                                      # letters: Z comes before AA
        return (len(a), a) > (len(b), b)
    if x[1] == y[1]:
        return (int(x[2]), int(x[3] or 0), x[4]) > (int(y[2]), int(y[3] or 0), y[4])
    return ISSUES[x[1]] > ISSUES[y[1]] if x[1] in ISSUES and y[1] in ISSUES else None


def _codes(text: str) -> bool:
    """Whether a code stands in a text: words alone are no value."""
    return bool(re.search(rf"(?<![\w&]){CODE}|\d", codes_only(plain(text)).replace("|", " ")))


def _revision(cell: str) -> str | None:
    """The revision a text prints: "C02", "B - walls moved", "B 12/03/24"; "" for a dash; None: it does not read as one, or a code stands behind it."""
    m = A_REVISION.match(low := DATE.sub("|", cell.strip()))
    return None if not m or _codes(low[m.end():]) else m[0].upper().strip("-")


def _latest(rows: list[str]) -> tuple[str, str]:
    """(revision, what is not read) of a cell, or of a table: the latest row, whichever way it runs. One row nobody can read may be the latest."""
    read = [_revision(r) for r in rows]
    known_ = [r for r in dict.fromkeys(read) if r]
    last = [r for r in known_ if all(later(r, o) for o in known_ if o != r)]
    return ("", " / ".join(rows)) if None in read or known_ and not last else ((last or [""])[0], "")


def _one(got: list[tuple[str, str]]) -> tuple[str, str]:
    """(value, what is not read) of all the cells for one value: they agree, or it is not read. Words alone in a second cell ("Issue: tender") are none."""
    values = list(dict.fromkeys(v for v, _ in got if v))
    bad = list(dict.fromkeys(b for _, b in got if b and not (values and not re.search(r"\d", b) and not _codes(b))))
    return ("", " / ".join([*values, *bad])) if len(values) > 1 or bad else ((values or [""])[0], "")


def read_block(texts: Sequence[TextItem], file_name: str = "") -> Block:
    """Every cell is read whole, or it is empty, or what is printed there is kept as not read."""
    labels = [(t, *got) for t in texts if (got := _label(t))]
    block = _zone(labels)
    ids = {t.id for t, _, behind in labels}
    cells = _cells([t for t, *_ in labels], texts)
    got: dict[str, list[tuple[str, str]]] = {"number": [], "revision": [], "size": []}
    scales: list[tuple[int, str]] = []
    no_scale: list[str] = []
    for t, name, behind in block:
        vals = [behind] if behind else [v.text.strip() for v in cells[t.id]]
        if not vals:
            continue
        if name == "revision":
            got[name].append(_latest(vals if behind else [r.text for r in _column(cells[t.id][0], texts, ids)]))
        elif name == "number":                                        # the nearest text: the next one is not the number instead
            code, *rev = REVISED.split(vals[0], maxsplit=1)
            got[name].append((code, "") if NUMBER.fullmatch(code) and not DATE.fullmatch(code) else ("", vals[0]))
            got["revision"] += [_latest(rev)] if rev else []
        elif name == "size":
            size = next((v for v in vals if re.match(r"A[0-4]\b", v, re.IGNORECASE)), "")
            got[name].append((size[:2].upper(), "") if size and not _codes(size[2:]) else ("", size or vals[0]))
        elif name == "scale":
            scales += [s for v in vals for s in scales_in(v)]
            no_scale += [v for v in vals if odd_scale(v)] or [v for v in vals[:1] if not scales_in(v) and _codes(v)]      # "As shown" is no scale, and nothing unread
    zone = None
    if block:
        zone = hull([t.box for t, _, _ in block])
        zone = (zone[0] - MARGIN_MM, zone[1] - MARGIN_MM, zone[2] + MARGIN_MM, zone[3] + MARGIN_MM)
    (code, bad), (revision, unread), (size, no_size) = (_one(got[name]) for name in ("number", "revision", "size"))
    how = BY_LABEL
    if not code:
        code = in_file_name(texts, file_name)
        how = "printed on the sheet and in the file's name" if code else f"not read: {bad}" if bad else ""
    if not got["revision"] and not any(name == "revision" for _, name, _ in block):
        unread = NO_LABEL
    scales = [] if no_scale else list(dict.fromkeys(scales))
    return Block(zone, code, how, revision, unread, size, no_size, tuple(scales), " / ".join(dict.fromkeys(no_scale)), _title(texts, block, {t.id for t, _, behind in labels if not behind}, zone))


def _title(texts, block, names, zone) -> str:
    """The lines under the title's label; else every line in the block that reads as a drawing's title."""
    for t, name, behind in block:
        if name != "title" or t.turned:
            continue
        lines = [behind] if behind else []
        under = sorted((v for v in texts if v.id not in names and not v.turned and v.box[1] >= t.box[1] - 1 and v.box[0] >= t.box[0] - 3 and v.box[0] <= t.box[0] + 12),
                       key=lambda v: v.box[1])
        low = t.box[3]
        for v in under:
            if v.box[1] - low > 1.6 * v.height or any(o.id in names and o.id != t.id and low - 1 <= o.box[1] <= v.box[1] + 0.5 and abs(o.box[0] - t.box[0]) < BESIDE_MM for o, _, _ in block):
                break
            lines.append(v.text)
            low = max(low, v.box[3])
        if lines and any(is_title(s) or known(s) or a_level(s) for s in [*lines, " ".join(lines)]):
            return " ".join(lines)
    if zone:
        inside = [t.text for t in texts if within(t.box, zone) and is_title(t.text) and t.id not in names]
        return " ".join(dict.fromkeys(inside))
    return ""


def strips(zone: Box | None, texts: Sequence[TextItem], width: float, height: float, keep) -> list[Box]:
    """What is not looked at for drawings: the title block, and the strip along the page's side or foot it stands in, where nothing in that
    strip is of a drawing (`keep` says so of a text)."""
    if not zone:
        return []
    out = [zone]
    if zone[2] >= 0.9 * width and zone[2] - zone[0] <= SIDE * width:
        out.append((zone[0], 0.0, width, height))
    if zone[0] <= 0.1 * width and zone[2] - zone[0] <= SIDE * width:
        out.append((0.0, 0.0, zone[2], height))
    if zone[3] >= 0.9 * height and zone[3] - zone[1] <= SIDE * height:
        out.append((0.0, zone[1], width, height))
    return [s for s in out if s == zone or not any(keep(t) and within(t.box, s) and not within(t.box, zone) for t in texts)]


def within(b: Box, zone: Box) -> bool:
    x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return zone[0] <= x <= zone[2] and zone[1] <= y <= zone[3]


def in_file_name(texts: Sequence[TextItem], file_name: str) -> str:
    """The longest code with a digit, 5 signs or more, that is printed on the sheet and stands in the file's name too."""
    name = re.sub(r"[^a-z0-9]", "", file_name.lower())
    codes = [t.text.strip() for t in texts if " " not in t.text.strip() and re.search(r"\d", t.text)
             and len(c := re.sub(r"[^a-z0-9]", "", t.text.lower())) >= 5 and c in name]
    return max(codes, key=len, default="")


__all__ = ["BY_LABEL", "Block", "in_file_name", "later", "read_block", "strips", "within"]
