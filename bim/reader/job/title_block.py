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
from bim.reader.job.titles import DATE, WORDS, is_title, known, plain, scales_in

ZONE_LABELS = 3                 # so many different labels together are a title block
ZONE_MM = 60.0                  # a label this near another belongs to the same block
MARGIN_MM = 6.0
BELOW = 3.0                     # a value lies at most so many letter heights below its label
BESIDE_MM = 45.0
ASIDE_MM = 30.0                 # below, a value may start so far to the right of its label: both stand in one box
UNREAD = "? "
MOST_WORDS = 5                  # more by the label "revision" is a note
SIDE = 0.3                      # a title block takes at most this share of the page across, or down
LOOKS = {"number": re.compile(r"^(?=.*\d)[\w][\w./\\() -]{1,40}$"), "revision": re.compile(r"^((?:[A-Z]{1,2}|\d{1,2}|[A-Z]{1,2}\d{1,2}(?:\.\d+)?[A-Z]?|-)$|[A-Z]\d{1,2}(?:\.\d+)?(?=[\s:-])|[A-Z](?=\s*[:-]\s))", re.IGNORECASE),
         "size": re.compile(r"^A[0-4]\b", re.IGNORECASE)}


@dataclass(frozen=True)
class Block:
    zone: Box | None = None
    number: str = ""
    number_how: str = ""
    revision: str = ""
    unread: str = ""                # what stands by the label "revision" and reads as none
    size: str = ""
    scales: tuple[tuple[int, str], ...] = ()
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


def _values(label: TextItem, texts: Sequence[TextItem], names: set[int]) -> list[TextItem]:
    """The texts below or beside a label, nearest first."""
    x0, y0, x1, y1 = label.box
    out = []
    for t in texts:
        if t.id in names or t.turned != label.turned:
            continue
        a, b, _, d = t.box
        high = max(label.height, t.height)
        if a < x1 + ASIDE_MM and a > x0 - 5 and -0.5 * high <= b - y1 <= BELOW * high:
            out.append((abs(b - y1) + max(0.0, a - x1) / 3, t))
        elif min(y1, d) - max(y0, b) > 0.4 * min(y1 - y0, d - b) and -1 <= a - x1 <= BESIDE_MM:
            out.append((max(0.0, a - x1) / 3, t))
    return [t for _, t in sorted(out, key=lambda o: (o[0], o[1].id))]


def read_block(texts: Sequence[TextItem], file_name: str = "") -> Block:
    labels = [(t, *got) for t in texts if (got := _label(t))]
    block = _zone(labels)
    zone = None
    found: dict[str, list[tuple[TextItem, str]]] = {}
    names = {t.id for t, _, behind in labels if not behind}
    for t, name, behind in block:
        look = LOOKS.get(name)
        if name in ("scale", "number", "revision", "size"):
            vals = [behind] if behind else [v.text for v in _values(t, texts, names)]
            near = [v.strip() for v in vals]
            vals = [v for v in vals if (scales_in(v) if name == "scale" else look.match(v.strip()))]
            if name == "revision" and vals:
                vals = [look.match(vals[0].strip())[1]]
            elif name == "revision":                                  # something is printed there: not read is not none
                vals = [UNREAD + v for v in near[:1] if re.search(r"[^\W\d_]", v) and not DATE.search(v) and not scales_in(v) and len(v.split()) <= MOST_WORDS]
            if vals:
                found.setdefault(name, []).append((t, vals[0].strip()))
    if block:
        zone = hull([t.box for t, _, _ in block])
        zone = (zone[0] - MARGIN_MM, zone[1] - MARGIN_MM, zone[2] + MARGIN_MM, zone[3] + MARGIN_MM)
    number = found.get("number", [(None, "")])[0]
    how = "by its label" if number[1] else ""
    if not number[1]:
        code = in_file_name(texts, file_name)
        number, how = (None, code), "printed on the sheet and in the file's name" if code else ""

    def nearest(name):                              # a table of revisions has a "Rev" of its own: the one beside the number counts
        got = found.get(name, [])
        return min(got, key=lambda g: _gap(g[0].box, number[0].box) if number[0] else 0, default=(None, ""))[1]
    scale = next((v for _, v in found.get("scale", [])), "")
    size, revision = nearest("size"), nearest("revision")
    unread = revision[len(UNREAD):] if revision.startswith(UNREAD) else ""
    return Block(zone, number[1], how, "" if unread else revision.upper().strip("-"), unread, size[:2].upper(), tuple(scales_in(scale)), _title(texts, block, names, zone))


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
        if lines and any(is_title(s) or known(s) for s in [*lines, " ".join(lines)]):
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


__all__ = ["Block", "in_file_name", "read_block", "strips", "within"]
