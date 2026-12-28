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
NUMBER_AND_REVISION = re.compile(r"^(.*?\d\S*)[\s,/]+rev(?:ision)?\b[.:\s]*([A-Z]{0,2}\d{0,2}[A-Z]?)$", re.IGNORECASE)
SIDE = 0.3                      # a title block takes at most this share of the page across, or down
LOOKS = {"number": re.compile(r"^(?=.*\d)[\w(][\w./\\() -]{1,40}$"), "revision": re.compile(r"^((?:[A-Z]{1,2}|\d{1,2}|[A-Z]{1,2}\d{1,2}(?:\.\d+)?[A-Z]?|-)$|[A-Z]\d{1,2}(?:\.\d+)?(?=[\s:-])|[A-Z](?=\s*[:-]\s)|(?:[A-Z]|[A-Z]?\d{1,2})(?=\s+\d{1,2}[/.]\d{1,2}[/.]\d{2,4}$))", re.IGNORECASE),
         "size": re.compile(r"^A[0-4]\b", re.IGNORECASE)}


@dataclass(frozen=True)
class Block:
    zone: Box | None = None
    number: str = ""
    number_how: str = ""
    revision: str = ""
    unread: str = ""                # what stands by the label "revision" and does not read as one, or that no such label is found
    size: str = ""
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


def _revision(cell: str) -> str | None:
    """The revision a text prints: "C02", "B - walls moved", "B 12/03/24"; "" for a dash; None: it does not read as one."""
    m = LOOKS["revision"].match(cell.strip())
    return m[1].upper().strip("-") if m else None


def _revision_of(label: TextItem, behind: str, cell: list[TextItem], texts: Sequence[TextItem], ids: set[int]) -> tuple[str, str, bool]:
    """(revision, what is printed there and does not read as one, whether it is a table). Both empty: nothing is printed."""
    if not behind and not cell:
        return "", "", False
    rows = [behind] if behind else [t.text for t in _column(cell[0], texts, ids)]
    read = [_revision(r) for r in rows]
    if None in read:                                                  # one row nobody can read may be the latest
        return "", " / ".join(r for r, got in zip(rows, read, strict=True) if got is None), len(rows) > 1
    known_ = list(dict.fromkeys(r for r in read if r))
    if len(known_) > 1:                                               # a table: the latest row, whichever way it runs
        last = [r for r in known_ if all(later(r, o) for o in known_ if o != r)]
        return (last[0], "", True) if last else ("", " / ".join(known_), True)
    return (known_ or [""])[0], "", len(rows) > 1


def read_block(texts: Sequence[TextItem], file_name: str = "") -> Block:
    """A value is read, or its cell is empty, or something is printed there that we cannot read: a revision like that is in no order with any."""
    labels = [(t, *got) for t in texts if (got := _label(t))]
    block = _zone(labels)
    ids = {t.id for t, _, behind in labels}
    cells = _cells([t for t, *_ in labels], texts)
    found: dict[str, list[tuple[TextItem, str]]] = {}
    unread: dict[int, str] = {}
    no_number: list[str] = []
    broken: list[str] = []                                            # tables of revisions with a row nobody can read
    scales: list[tuple[int, str]] = []
    no_scale: list[str] = []
    for t, name, behind in block:
        if name == "revision":
            value, bad, table = _revision_of(t, behind, cells[t.id], texts, ids)
            broken += [bad] if bad and table else []
            if value or bad:
                found.setdefault(name, []).append((t, value))
                unread[t.id] = bad
        elif name == "scale":
            vals = [behind] if behind else [v.text.strip() for v in cells[t.id]]
            scales += [s for v in vals for s in scales_in(v)]
            no_scale += [v for v in vals if odd_scale(v)] or ([] if any(map(scales_in, vals)) else vals[:1])
        elif name in ("number", "size"):
            vals = [behind] if behind else [v.text for v in cells[t.id]]
            vals = [v.strip() for v in (vals[:1] if name == "number" else vals) if LOOKS[name].match(v.strip()) and not DATE.fullmatch(v.strip())]
            if name == "number" and not vals and (behind or cells[t.id]):
                no_number.append(behind or cells[t.id][0].text)       # the next text is not the number instead
            if vals:
                found.setdefault(name, []).append((t, vals[0]))
    zone = None
    if block:
        zone = hull([t.box for t, _, _ in block])
        zone = (zone[0] - MARGIN_MM, zone[1] - MARGIN_MM, zone[2] + MARGIN_MM, zone[3] + MARGIN_MM)
    number = found.get("number", [(None, "")])[0]
    if len(codes := dict.fromkeys(v for _, v in found.get("number", []))) > 1 or codes and no_number:      # two labels, and not one number
        no_number, number = [*codes, *no_number], (None, "")
    how = BY_LABEL if number[1] else ""
    if not number[1]:
        code = in_file_name(texts, file_name)
        number, how = (None, code), "printed on the sheet and in the file's name" if code else f"not read: {' / '.join(no_number)}" if no_number else ""

    def nearest(name) -> tuple[TextItem | None, str]:  # a word such as "Issue: tender" stands by a label too: the one beside the number counts
        return min(found.get(name, []), key=lambda g: _gap(g[0].box, number[0].box) if number[0] else 0, default=(None, ""))
    label, revision = nearest("revision")
    if revision and len(all_ := list(dict.fromkeys((revision, *(v for _, v in found["revision"] if v))))) > 1:
        unread[label.id], revision = " / ".join(all_), ""
    if broken:
        unread[label.id], revision = " / ".join(dict.fromkeys(v for v in (revision, *broken) if v)), ""
    code = number[1]
    if m := NUMBER_AND_REVISION.match(code):                          # both in one cell: "12-34 Rev B"
        code, inside, there = m[1], m[2].upper(), unread.get(label.id, "") if label else ""
        if label and not there and revision != inside:                # the two do not agree
            unread[label.id] = f"{revision} / {inside}"
        revision = inside if not label or revision == inside else ""
    bad = unread.get(label.id, "") if label else "" if revision or any(name == "revision" for _, name, _ in block) else NO_LABEL
    odd = any(map(odd_scale, no_scale))
    scales = [] if odd else list(dict.fromkeys(scales))
    return Block(zone, code, how, revision, bad, nearest("size")[1][:2].upper(), tuple(scales), "" if scales else " / ".join(dict.fromkeys(no_scale)), _title(texts, block, {t.id for t, _, behind in labels if not behind}, zone))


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
