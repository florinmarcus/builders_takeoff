"""The drawings of an upload: each with its title, its box and what they say (drawing reader, a whole job, step 1).
Plain code, no AI, no file: pages as `page_view` sees them go in. Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from bim.reader.job.level_sheet import TextItem
from bim.reader.job.page_view import Box, PageView, hull
from bim.reader.job.room_names import is_room
from bim.reader.job.storeys import floor_of, ground_level, number_of
from bim.reader.job.title_block import Block, read_block, strips, within
from bim.reader.job.titles import (
    NOT_TO_SCALE,
    Said,
    coded,
    is_title,
    joined_title,
    kinds_in,
    plain,
    said,
    scales_in,
)

BIG_LETTERS = 1.4               # a title with no scale by it is written so much larger than most of the page
NEAR_TITLE = 1.5                # a scale so many letter heights from a title is its own
ROUND_MM = 8.0                  # the box: the drawing's patch and this round it
UNNAMED_MM = 60.0               # a patch so large both ways is a drawing, whether a title names it or not
LARGE = 0.3                     # a patch near a plan is a part of it (a garage) when it is no larger beside it
NEAR_MM = 60.0
SERVICES = 3                    # the rank of a plan of pipes and wires
OF_ITS_SHEET = ("ceiling plan", "structure plan", "foundation plan")      # a "First Floor Plan" on a sheet of these is one of these
ROW_MM = 60.0
MIXED = "more than one drawing here"
NAME_WORDS = 4                  # a room's name is no longer
CODE = re.compile(r"\d+")


@dataclass(frozen=True)
class Drawing:
    id: str
    page: str                      # P1 ...
    title: str
    said: Said
    named_by: str                  # its own title, the sheet's title, the AI, or ""
    box: Box | None                # paper mm on the page as displayed; None: no patch found (a table, a key)
    scales: tuple[tuple[int, str], ...] = ()
    scale_by: str = ""
    to_scale: bool = True
    rooms: int = 0

    @property
    def storey(self) -> str:
        return self.said.storeys[0] if len(self.said.storeys) == 1 else ""


@dataclass(frozen=True)
class Page:
    id: str
    view: PageView
    block: Block
    drawings: tuple[Drawing, ...]
    instead: str = ""              # the page that stands for this one: a later revision, a copy
    ground: int | None = None      # the number this job gives its ground floor

    @property
    def said(self) -> Said:
        return sheet_said(self.block)


def sheet_said(block: Block) -> Said:
    """What the sheet says: its title, and its number where that is built the ISO 19650 way (building and level)."""
    s = said(block.title)
    house, level, maker, trade = coded(block.number)
    if trade == "structure" and s.kind in ("", "floor plan"):         # an engineer's "Ground Floor Plan"
        s = replace(s, kind="structure plan")
    elif trade == "services" and s.rank < SERVICES:
        s = replace(s, purpose="services", rank=SERVICES)
    return _on(replace(s, building=s.building or house, maker=maker if house and not s.building else ""), (level,) if level else ())


def _on(s: Said, storeys: tuple[str, ...]) -> Said:
    """`s` with the one floor another line gives it, where it names none, or only a level's number; then the two together say which floor that number is."""
    if len(storeys) != 1 or len(s.storeys) > 1 or s.storeys and (n := number_of(s.storeys[0])) is None:
        return s
    return replace(s, storeys=storeys, twice=s.twice or ((n, storeys[0]) if s.storeys and number_of(storeys[0]) is None else None))


@dataclass(frozen=True)
class Question:
    """What the upload does not settle. One a cause; `meanwhile`: nothing waits for the answer (P276)."""
    cause: str
    unclear: str
    choices: tuple[str, ...]
    changes: str
    meanwhile: str
    where: tuple[tuple[str, Box | None], ...] = ()       # page id, box
    about: tuple[str, ...] = ()                          # the drawings it settles, by id: their end in the ledger
    stage: str = "drawings sorted"


def one_a_cause(asks: Iterable[Question]) -> list[Question]:
    """The same doubt on several floors is one question."""
    out: dict[str, Question] = {}
    for q in asks:
        had = out.get(q.cause)
        out[q.cause] = q if had is None else replace(had, **{f: getattr(had, f) if getattr(q, f) in getattr(had, f) else f"{getattr(had, f)} {getattr(q, f)}" for f in ("unclear", "changes", "meanwhile")},
                                                     choices=tuple(dict.fromkeys(had.choices + q.choices)), where=tuple(dict.fromkeys(had.where + q.where)), about=tuple(dict.fromkeys(had.about + q.about)))
    return list(out.values())


def read_page(n: int, view: PageView, first_id: int) -> Page:
    block = read_block(view.texts, view.file)
    return Page(f"P{n}", view, block, tuple(_drawings(f"P{n}", view, block, first_id)))


def _own_scale(t: TextItem, texts: Sequence[TextItem]) -> tuple[tuple[int, str], ...]:
    """The scale printed in a title, or straight under or behind it."""
    if got := scales_in(t.text):
        return tuple(got)
    near = []
    for o in texts:
        if o.id == t.id or o.turned != t.turned or not scales_in(o.text):
            continue
        aside = max(0.0, o.box[0] - t.box[2], t.box[0] - o.box[2])
        down = max(0.0, o.box[1] - t.box[3], t.box[1] - o.box[3])
        if aside <= 4 * NEAR_TITLE * t.height and down <= NEAR_TITLE * t.height and o.box[1] >= t.box[1] - 1:
            near.append((aside + down, o.id, o))
    return tuple(scales_in(min(near)[2].text)) if near else ()


def _titles(view: PageView, block: Block) -> list[tuple[TextItem, Said, tuple[tuple[int, str], ...]]]:
    """The titles the drawings print themselves: with a scale by them, or in larger letters than most of the page. A schedule's title needs neither."""
    free = [t for t in _lines_joined(view.texts) if not (block.zone and within(t.box, block.zone))]
    sizes = sorted(t.height for t in view.texts)
    usual = sizes[len(sizes) // 2] if sizes else 0.0
    out = []
    for t in free:
        if t.turned or not is_title(t.text):
            continue
        s, own = said(t.text), _own_scale(t, view.texts)
        if not own and any(o.id != t.id and not o.turned and re.search(r"\d", o.text) and 0 < o.box[0] - t.box[2] < ROW_MM and min(t.box[3], o.box[3]) - max(t.box[1], o.box[1]) > 0.5 * t.height for o in view.texts):
            continue                                               # a row of a table: a name, and a number behind it
        if own or s.kind == "schedule" or t.height >= BIG_LETTERS * usual:
            out.append((t, s, own))
    if any(own for _, _, own in out):                              # where drawings print their scale, a title without one is a note or a table
        big = min(t.height for t, _, own in out if own)
        out = [x for x in out if x[2] or x[1].kind == "schedule" or x[0].height >= 0.95 * big]
    return out


def _lines_joined(texts: Sequence[TextItem]) -> list[TextItem]:
    """The lines, and a title written on two lines or three made one."""
    left = sorted((t for t in texts if not t.turned), key=lambda t: (t.box[1], t.box[0], t.id))
    out = []
    while left:
        a = left.pop(0)
        for b in list(left):
            low = b.box[1] - a.box[3]
            if -0.5 * a.height <= low <= 0.8 * a.height and abs(b.height - a.height) < 0.1 * a.height and (
                    abs(b.box[0] - a.box[0]) < a.height or abs(b.box[0] + b.box[2] - a.box[0] - a.box[2]) < 2 * a.height) and (both := joined_title(a.text, b.text)):
                a = replace(a, text=both, box=hull([a.box, b.box]))
                left.remove(b)
        out.append(a)
    return out + [t for t in texts if t.turned]


def _drawings(page: str, view: PageView, block: Block, first_id: int) -> list[Drawing]:
    """The titles with their patches; then the sheet's title for the largest patch left; then every other large patch, with no name."""
    sheet = sheet_said(block)
    titles = _titles(view, block)
    tables = [t for t, s, _ in titles if s.kind == "schedule"]
    drawn = [x for x in titles if x[1].kind != "schedule"]
    rooms = [t for t in view.texts if is_room(t.text)]
    of_a_drawing = {t.id for t, _, own in drawn if own} | {t.id for t in rooms if len(t.text.split()) <= NAME_WORDS}      # "The Studio, 5 Some Road" is an address
    found = view.patches(strips(block.zone, view.texts, view.width, view.height, lambda t: t.id in of_a_drawing))
    held = [p for p in found if any(_holds(p, t.box) for t in tables)]
    patches = [p for p in found if p not in held]

    def named(p: Box) -> int:
        return sum(within(t.box, p) for t in rooms)
    plan_named = any(s.kind == "floor plan" for _, s, _ in drawn) or not drawn and "floor plan" in kinds_in(block.title)
    if plan_named and not any(_is_large(p) for p in patches):          # a table's title stands over the only plan there is
        patches = sorted([*patches, *(p for p in held if _is_large(p) and named(p) >= 2)], key=lambda p: -area(p))
    given = _whose(drawn, patches)
    left = [p for p in patches if p not in given.values()]
    out: list[Drawing] = []

    def add(title, s, by, patch, scales, scale_by, sketch=False):
        near = [p for p in left if patch and named(p) and _apart(p, patch) <= NEAR_MM and area(p) < LARGE * area(patch) and patch == min((*given.values(), patch), key=lambda o: _apart(p, o))]
        for p in near:                                              # a garage by the house
            left.remove(p)
        box = _grown(hull([patch, *near]), view) if patch else None
        out.append(Drawing(f"D{first_id + len(out)}", page, title, s, by, box, scales, scale_by, not sketch, named(box) if box else 0))
    by_block = (block.scales, "title block" if block.scales else "")
    for i, (t, s, own) in enumerate(drawn):
        add(t.text, _with_sheet(s, sheet, block.title), "its own title", given.get(i), own or block.scales, "by its title" if own else by_block[1],
            any(NOT_TO_SCALE.search(o.text) and _apart(o.box, t.box) <= 2 * t.height for o in view.texts))
    for t in tables:
        add(t.text, said(t.text), "its own title", None, (), "")
    several = len(kinds_in(block.title)) > 1
    said_already = any(d.box and d.said.kind == sheet.kind and set(sheet.storeys) <= set(d.said.storeys) for d in out)
    if sheet.kind and not said_already and (one := next((p for p in left if _is_large(p)), None)):
        if not several:
            left.remove(one)
            add(block.title, sheet, "the sheet's title", one, *by_block)
        elif "floor plan" in kinds_in(block.title) and named(one) >= 2 and sum(map(_is_large, left)) == 1:      # "Ground Floor Plan and Sections", one drawing found: the one with rooms
            left.remove(one)
            add(block.title, replace(sheet, kind="floor plan"), "the sheet's title", one, *by_block)
    rest = replace(sheet, text="", kind="", storeys=sheet.storeys if len(sheet.storeys) == 1 else ())
    for p in [p for p in left if _is_large(p)]:
        if p in left:
            left.remove(p)
            add("", rest, "", p, *by_block)
    if not out:
        add(block.title, sheet, "the sheet's title" if sheet.kind else "", None, *by_block)
    return out


def _is_large(p: Box) -> bool:
    return min(p[2] - p[0], p[3] - p[1]) >= UNNAMED_MM


def _with_sheet(own: Said, sheet: Said, title: str) -> Said:
    """What a drawing's own title leaves out, the sheet's title says: "Ground Floor Plan" on a sheet called "Electric Plans", or "Steelwork"."""
    worse = sheet if sheet.rank > own.rank else own
    kind = sheet.kind if own.kind == "floor plan" and sheet.kind in OF_ITS_SHEET and kinds_in(title) in ((), (sheet.kind,)) else own.kind
    return replace(_on(own, sheet.storeys), kind=kind, purpose=worse.purpose, rank=worse.rank, status=own.status or sheet.status, building=own.building or sheet.building, maker="" if own.building else sheet.maker,
                   part=own.part or sheet.part)


def _whose(titles, patches: list[Box]) -> dict[int, Box]:
    """A patch for each title, one to one; every title stands on the same side of its drawing."""
    best: tuple[float, dict[int, Box]] = (float("inf"), {})
    for below in (True, False):
        pairs = []
        for i, (t, _, _) in enumerate(titles):
            for p in patches:
                off = (t.box[1] - p[3]) if below else (p[1] - t.box[3])
                if off < -0.25 * (p[3] - p[1]):
                    continue
                aside = max(0.0, p[0] - t.box[2], t.box[0] - p[2])
                if aside > NEAR_MM:
                    continue
                pairs.append(((abs(off) + 2 * aside) / area(p) ** 0.5, i, p))
        got: dict[int, Box] = {}
        cost = 0.0
        for c, i, p in sorted(pairs):
            if i not in got and p not in got.values():
                got[i] = p
                cost += c
        cost += 5.0 * (min(len(titles), len(patches)) - len(got))
        if cost < best[0]:
            best = (cost, got)
    return best[1]


def area(p: Box) -> float:
    return (p[2] - p[0]) * (p[3] - p[1])


def _apart(a: Box, b: Box) -> float:
    return max(0.0, a[0] - b[2], b[0] - a[2]) + max(0.0, a[1] - b[3], b[1] - a[3])


def _holds(p: Box, title: Box) -> bool:
    """A table's patch has the table's title in it, or straight over it."""
    return p[0] <= (title[0] + title[2]) / 2 <= p[2] and p[1] - 25 <= title[3] <= p[1] + 0.25 * (p[3] - p[1])


def _grown(p: Box, view: PageView) -> Box:
    return (max(0.0, p[0] - ROUND_MM), max(0.0, p[1] - ROUND_MM), min(view.width, p[2] + ROUND_MM), min(view.height, p[3] + ROUND_MM))


# ---- the job ---------------------------------------------------------------------------------------------------------------------------------

def drop_old(pages: Sequence[Page]) -> tuple[list[Page], list[Question]]:
    """Of sheets with one number and one content, the latest revision stays; the others name the page that stands for them."""
    out, asks = {p.id: p for p in pages}, []
    alike: dict[tuple, list[Page]] = {}
    for p in pages:                                                # one sheet under several file names, or in a set and by itself
        key = (round(p.view.width), round(p.view.height), len(p.view.texts), p.view.texts[0].text if p.view.texts else "")
        first = next((o for o in alike.get(key, []) if p.view.same_as(o.view)), None)
        if first:
            out[p.id] = replace(p, instead=first.id)
        else:
            alike.setdefault(key, []).append(p)
    pages = [p for p in out.values() if not p.instead]
    groups: dict[str, list[list[Page]]] = {}
    for p in pages:
        if p.block.number:                                         # one number, and the same title or the same drawings: a later revision may show more
            same = groups.setdefault(re.sub(r"[^a-z0-9]", "", p.block.number.lower()), [])
            mine = [g for g in same if any(_alike(p, o) for o in g)]
            same[:] = [g for g in same if g not in mine] + [[*(o for g in mine for o in g), p]]
    for group in (g for same in groups.values() for g in same if len(g) > 1):
        best = group[0]
        for p in group[1:]:
            later = _later(p.block.revision, best.block.revision)
            if later is None:
                if any(d.said.kind for d in p.drawings) and {t.text for t in p.view.texts} != {t.text for t in best.view.texts}:      # pages of a report are no sheets
                    asks.append(Question("which revision is the latest", f"Sheet {p.block.number} is in the folder twice, as \"{best.block.revision or 'no revision'}\" and \"{p.block.revision or 'no revision'}\", and "
                                         "the two are not the same.", (f"{best.view.file}, page {best.view.page}", f"{p.view.file}, page {p.view.page}"),
                                         "Everything measured from this sheet.", "The first of the two is used.", ((best.id, None), (p.id, None))))
            elif later:
                best = p
        for p in group:
            if p is not best:
                out[p.id] = replace(p, instead=best.id)
    return list(out.values()), one_a_cause(asks)


def _alike(a: Page, b: Page) -> bool:
    x, y = ({(s, d.said.part, d.said.building.lower()) for d in p.drawings if d.said.kind == "floor plan" for s in d.said.storeys} for p in (a, b))
    if a.block.title and is_title(a.block.title) and plain(a.block.title) == plain(b.block.title) and (x <= y or y <= x):      # never one floor for another
        return True
    p, q = (sorted((d.said.kind, d.said.storeys, d.said.part, d.said.building.lower()) for d in o.drawings) for o in (a, b))
    return p == q


def _later(a: str, b: str) -> bool | None:
    """Whether revision a comes after b; None when the two cannot be put in order."""
    if a == b:
        return None
    if not a or not b:
        return bool(a)
    x, y = (re.fullmatch(r"([A-Z]*)(\d*)[A-Z]?", r) for r in (a, b))
    if not x or not y:
        return None
    if x[2] and y[2]:
        if x[1] == y[1]:
            return int(x[2]) > int(y[2]) if x[2] != y[2] else a > b
        order = {"S": -1, "P": 0, "T": 1, "C": 2}                     # shared before any issue, preliminary, tender, construction
        return order[x[1]] > order[y[1]] if x[1] in order and y[1] in order else None
    if not x[2] and not y[2] and len(a) == len(b):
        return a > b
    return None


def settled(pages: Sequence[Page]) -> list[Page]:
    """What only the whole job can tell: which floor a level's number is, the same for plans, ceilings and all others; and whether the buildings in the sheet
    numbers are buildings: only where one maker's sheets name two (else each maker has a code of its own for the one there is)."""
    said_ = [d.said for p in pages for d in p.drawings]
    zero = ground_level((s for x in said_ for s in x.storeys), (x.twice for x in said_ if x.twice))
    houses: dict[str, set[str]] = {}
    for x in said_:
        if x.maker:
            houses.setdefault(x.maker, set()).add(x.building)
    one = len(houses) > 1 and all(len(h) == 1 for h in houses.values())

    def told(s: Said) -> Said:
        return replace(s, storeys=tuple(dict.fromkeys(floor_of(x, zero) for x in s.storeys)), building="" if one and s.maker else s.building, maker="" if one else s.maker)
    return [replace(p, ground=zero, drawings=tuple(replace(d, said=told(d.said)) for d in p.drawings)) for p in pages]


def renamed(page: Page, words: dict[str, tuple[str, str, str]]) -> Page:
    """The AI's words for the drawings code could not name: kind, storey, and existing or proposed, by id."""
    out = []
    for d in page.drawings:
        if d.id in words:
            kind, storey, status = words[d.id]
            d = replace(d, said=replace(d.said, kind=kind, storeys=(storey,) if storey else d.said.storeys, status=status or d.said.status), named_by="the AI")
        out.append(d)
    return replace(page, drawings=tuple(out))


def nameless(pages: Iterable[Page]) -> list[Drawing]:
    """What the AI is asked about: a drawing with no kind, or a floor plan that does not say which floor."""
    return [d for p in pages if not p.instead for d in p.drawings if not d.said.kind and (d.box or p.view.paper != "A4" or not p.view.texts) or d.said.kind == "floor plan" and not d.storey and d.box]


__all__ = ["CODE", "MIXED", "Drawing", "Page", "Question", "area", "drop_old", "nameless", "one_a_cause", "read_page", "renamed", "settled"]
