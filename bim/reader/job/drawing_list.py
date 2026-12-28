"""The drawings of an upload: each with its title, its box and what they say (drawing reader, a whole job, step 1).
Plain code, no AI, no file: pages as `page_view` sees them go in. Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from bim.reader.job.box_check import outside, reaches_into, widened
from bim.reader.job.level_sheet import TextItem
from bim.reader.job.page_view import Box, PageView, hull
from bim.reader.job.room_names import is_room, only_room_words
from bim.reader.job.storeys import LEVELS, floor_of, ground_level, number_of
from bim.reader.job.title_block import Block, read_block, strips, within
from bim.reader.job.titles import (
    NOT_TO_SCALE,
    Said,
    coded,
    has,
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
BESIDE_MM = 20.0
COLUMN_MM = 1.0                 # texts whose left edges stand so near each other are in one column
STRAY = 2                       # room names outside every drawing: one alone is a note
LIST = 3                        # so many titles on a page with no drawing, or in the frame of a table, are a list
SERVICES = 3                    # the rank of a plan of pipes and wires
OF_ITS_SHEET = ("ceiling plan", "structure plan", "foundation plan")      # a "First Floor Plan" on a sheet of these is one of these
ROW_MM = 60.0
LISTED = re.compile(r"^\s*\(?(?:[A-Za-z]|\d{1,2})[.)]\s")          # "D. ", "(b) ", "12) "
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
    against: tuple[tuple[str, str], ...] = ()      # what else the sheet prints and says another floor or building: (where, what)
    as_a_plan: bool = False        # names two rooms or more the way a plan does: the bare name, and in no table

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
    why: str = ""                  # why that one stands for it
    stray: tuple[Box, ...] = ()    # rooms named outside every drawing, that no lines join to one: two or more, one alone is a note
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
    if len(storeys) != 1 or len(s.storeys) > 1 or s.unknown:
        return s
    if not s.storeys:
        return replace(s, storeys=storeys)
    n = number_of(s.storeys[0])
    if n is None or number_of(storeys[0]) is not None:                # a floor by its word, or two numbers: the line's own stays
        return s
    return replace(s, storeys=storeys, twice=s.twice or (n, storeys[0]))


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
    floors: tuple[tuple[str, str, str], ...] = ()        # storey, building, part: the floors its words name
    stage: str = "drawings sorted"


def one_a_cause(asks: Iterable[Question]) -> list[Question]:
    """The same doubt on several floors is one question."""
    out: dict[str, Question] = {}
    for q in asks:
        had = out.get(q.cause)
        out[q.cause] = q if had is None else replace(had, **{f: getattr(had, f) if getattr(q, f) in getattr(had, f) else f"{getattr(had, f)} {getattr(q, f)}" for f in ("unclear", "changes", "meanwhile")},
                                                     choices=tuple(dict.fromkeys(had.choices + q.choices)), where=tuple(dict.fromkeys(had.where + q.where)), about=tuple(dict.fromkeys(had.about + q.about)),
                                                     floors=tuple(dict.fromkeys(had.floors + q.floors)))
    return list(out.values())


def read_page(n: int, view: PageView, first_id: int) -> Page:
    block = read_block(view.texts, view.file)
    drawings, stray = _boxes_checked(view, block, _drawings(f"P{n}", view, block, first_id))
    return Page(f"P{n}", view, block, tuple(replace(d, as_a_plan=_names_rooms(d.box, view.texts)) if d.box else d for d in drawings), stray=stray)


def _names_rooms(box: Box, texts: Sequence[TextItem]) -> bool:
    return len({plain(t.text) for t in texts if within(t.box, box) and only_room_words(t.text)}) >= STRAY and not _is_table(box, texts)


def _boxes_checked(view: PageView, block: Block, drawings: list[Drawing]) -> tuple[tuple[Drawing, ...], tuple[Box, ...]]:
    """Rule 2: a room's name outside every box belongs to a plan we cut, or to one we did not see."""
    rooms = [t for t in view.texts if is_room(t.text)]
    boxed = [d for d in drawings if d.box]
    names, blank = [t for t in rooms if len(t.text.split()) <= NAME_WORDS and not t.turned], [block.zone] if block.zone else []
    if not any(d.said.kind in ("", "floor plan") for d in boxed):      # no plan here to widen: names in a column are a list of rooms, others may be a plan in thin lines
        left = [t for t in _not_in_columns(outside(names, [d.box for d in boxed], blank, 0.5)) if only_room_words(t.text) and not _in_a_row(t, view.texts)]
        return tuple(drawings), tuple(t.box for t in left) if len({plain(t.text) for t in left}) >= STRAY else ()
    boxes = widened(view, [d.box for d in boxed], outside(names, [d.box for d in boxed], blank), [i for i, d in enumerate(boxed) if d.said.kind in ("", "floor plan")])
    left = outside(names, boxes, blank, 0.5)                          # "Kitchen appliances" by a plan with a kitchen is a note: lines alone make it a room
    new = {d.id: _grown(b, view) if b != d.box else b for d, b in zip(boxed, boxes, strict=True)}
    return tuple(replace(d, box=new[d.id], rooms=sum(within(t.box, new[d.id]) for t in rooms)) if d.box else d for d in drawings), tuple(t.box for t in left) if len(left) >= STRAY else ()


def _not_in_columns(texts: Sequence[TextItem]) -> list[TextItem]:
    """Without those that stand in a column, three or more straight under each other: a table or a list."""
    return [t for t in texts if sum(abs(o.box[0] - t.box[0]) <= COLUMN_MM for o in texts) < 3]


def _in_a_row(t: TextItem, texts: Sequence[TextItem]) -> bool:
    """Words that are no room stand right beside it: a line of a table or a sentence."""
    return any(o.id != t.id and not o.turned and not is_room(o.text) and max(o.box[0] - t.box[2], t.box[0] - o.box[2]) < BESIDE_MM and min(t.box[3], o.box[3]) - max(t.box[1], o.box[1]) > 0.5 * t.height for o in texts)


def _is_table(p: Box, texts: Sequence[TextItem]) -> bool:
    """Most of its texts stand in columns; a plan's do not."""
    inside = [t for t in texts if within(t.box, p)]
    return len(inside) >= 4 and 2 * len(_not_in_columns(inside)) <= len(inside)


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
        if LISTED.match(t.text) and any(o.id != t.id and LISTED.match(o.text) and abs(o.box[0] - t.box[0]) < t.height and abs(o.box[1] - t.box[1]) < 3 * t.height for o in view.texts):
            continue                                               # "D. First Floor Garden Elevation" between C and E: a list of notes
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
    blank = strips(block.zone, view.texts, view.width, view.height, lambda t: t.id in of_a_drawing)
    found = view.patches(blank)
    clear = [s for s in blank if s == block.zone or not any(reaches_into(view, p, s) for p in found if _is_large(p))]
    if clear != blank:
        found = view.patches(clear)
    held = [p for p in found if any(_holds(p, t.box) for t in tables) and (not _is_large(p) or _is_table(p, view.texts))]
    patches = [p for p in found if p not in held]

    def named(p: Box) -> int:
        return sum(within(t.box, p) for t in rooms)
    given = _whose(drawn, [p for p in patches if sum(within(t.box, p) for t, _, _ in drawn) < LIST])      # a frame round three titles is a table of drawings, or several plans: no one title is its name
    left = [p for p in patches if p not in given.values()]
    out: list[Drawing] = []

    def add(title, s, by, patch, scales, scale_by, sketch=False):
        near = [p for p in left if patch and named(p) and not _is_large(p) and _apart(p, patch) <= NEAR_MM and area(p) < LARGE * area(patch) and patch == min((*given.values(), patch), key=lambda o: _apart(p, o))]
        for p in near:                                              # a store by the house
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
    large = [p for p in left if _is_large(p)]                      # the largest first; on a sheet of a floor plan one with rooms goes before one without
    if sheet.kind and not said_already and (one := min(large, key=lambda p: sheet.kind == "floor plan" and (named(p) < 2 or _is_table(p, view.texts)), default=None)):
        if not several:
            for p in [one] if sheet.kind == "floor plan" else [p for p in left if _is_large(p)]:      # every drawing on a sheet of elevations is one
                if p in left:
                    left.remove(p)
                    add(block.title, sheet, "the sheet's title", p, *by_block)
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


def settled(pages: Sequence[Page]) -> list[Page]:
    """What only the whole job can tell: which floor a level's number is, the same for plans, ceilings and all others; and whether the buildings in the sheet
    numbers are buildings: only where one maker's sheets name two (else each maker has a code of its own for the one there is)."""
    said_ = [d.said for p in pages for d in p.drawings]
    zero = ground_level((s for x in said_ for s in x.storeys), (x.twice for x in said_ if x.twice))
    off = _off_by(pages)
    houses: dict[str, set[str]] = {}
    for x in said_:
        if x.maker:
            houses.setdefault(x.maker, set()).add(x.building)
    one = len(houses) > 1 and all(len(h) == 1 for h in houses.values())

    sheets: dict[tuple, set[int]] = {}
    for x in said_:
        if x.sheet[0]:
            sheets.setdefault((x.kind, x.storeys, x.building, x.purpose, x.status), set()).add(x.sheet[0])

    def told(s: Said) -> Said:
        if s.sheet[0] and not s.part and len(sheets.get((s.kind, s.storeys, s.building, s.purpose, s.status), ())) > 1:      # two sheets of one floor: its parts
            s = replace(s, part=f"sheet {s.sheet[0]}")
        return replace(s, storeys=tuple(dict.fromkeys(floor_of(x, zero) for x in s.storeys)), building="" if one and s.maker else s.building, maker="" if one else s.maker)
    return [replace(p, ground=zero, drawings=tuple(replace(d, said=told(d.said), against=_against(p, d, zero, off)) for d in p.drawings)) for p in pages]


def _off_by(pages: Sequence[Page]) -> int:
    """How far the levels in the sheet numbers run ahead of the titles, where they do so on two floors or more: ground 01 and first 02 is a way of numbering, no mistake."""
    pairs = {(int(LEVELS[c] - LEVELS[s[0]]), s[0]) for p in pages for d in p.drawings if len(s := said(d.title).storeys) == 1 and _whole(s[0]) and _whole(c := coded(p.block.number)[1])}
    ways = Counter(k for k, _ in pairs).most_common(2)
    return ways[0][0] if ways and ways[0][1] > 1 and (len(ways) == 1 or ways[0][1] > ways[1][1]) else 0


def _whole(storey: str) -> bool:
    return storey in LEVELS and LEVELS[storey] == int(LEVELS[storey]) and storey != "attic"


def _against(p: Page, d: Drawing, zero: int | None, off: int) -> tuple[tuple[str, str], ...]:
    """What else is printed about a plan's floor or building and says another one: (where, what). Only where no other plan of the sheet is of that floor."""
    if d.said.kind not in ("floor plan", "ceiling plan") or len(d.said.storeys) != 1 and not d.said.unknown:
        return ()
    mine = floor_of(d.said.storeys[0], zero) if d.said.storeys else ""
    others = {floor_of(s, zero) for o in p.drawings if o is not d for s in o.said.storeys}
    title = said(p.block.title)
    level, out = coded(p.block.number)[1], []
    level = next((s for s in LEVELS if _whole(s) and LEVELS[s] == LEVELS[level] - off), level) if off and _whole(level) else level
    for by, floors in (("the sheet's title", {floor_of(s, zero) for s in title.storeys}), ("the sheet's number", {level} - {""})):
        if floors and mine not in floors and not floors & others and (not mine or all(_whole(s) == _whole(mine) for s in floors)):
            out.append((by, " and ".join(sorted(floors))))
    if title.building and d.said.building and title.building != d.said.building and not any(o.said.building == title.building for o in p.drawings):
        out.append(("the sheet's title", title.building))
    return tuple(out)


def renamed(page: Page, words: dict[str, tuple[str, str, str]]) -> Page:
    """The AI's words for the drawings code could not name: kind, storey, and existing or proposed, by id. They fill what the printed words leave open and
    never change what those say: an answer of another kind, or of a floor the title does not name, is not taken. A bare "plan" or "layout" with no floor by it
    ("Tree Protection Plan") says no kind yet. A drawing with no title of its own has only hints from its sheet ("Existing and Proposed Plans"): there the answer goes first."""
    out = []
    for d in page.drawings:
        kind, storey, status = words.get(d.id, ("", "", ""))
        s = d.said
        hint = not d.named_by
        bare = s.kind == "floor plan" and not s.storeys and not has(plain(d.title), ["floor", "floors", "general arrangement", "ga"])
        if kind and (hint or bare or s.kind in ("", kind)):
            floors = (storey,) if storey and not s.unknown and (hint or not s.storeys or storey in s.storeys) else s.storeys
            if (kind, floors) != (s.kind, s.storeys):
                d = replace(d, said=replace(s, kind=kind, storeys=floors, status=(status or s.status) if hint else (s.status or status)), named_by="the AI")
        out.append(d)
    return replace(page, drawings=tuple(out))


def nameless(pages: Iterable[Page]) -> list[Drawing]:
    """What the AI is asked about: a drawing with no kind, or a floor plan that does not say which floor. One plan alone under a title that names two floors is
    not: no picture says which of them it is."""
    def open_(d: Drawing, p: Page) -> bool:
        if not d.said.kind:
            return bool(d.box) or p.view.paper != "A4" or not p.view.texts
        return d.said.kind == "floor plan" and bool(d.box) and (not d.said.storeys or len(d.said.storeys) > 1 and sum(o.box is not None for o in p.drawings) > 1)
    return [d for p in pages if not p.instead for d in p.drawings if open_(d, p)]


__all__ = ["CODE", "MIXED", "Drawing", "Page", "Question", "area", "nameless", "one_a_cause", "read_page", "renamed", "settled"]
