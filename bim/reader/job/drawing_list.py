"""The drawings of an upload, which plan is measured for each floor, and what has to be asked (drawing reader, a whole job, step 1).
Plain code, no AI, no file: pages as `page_view` sees them go in. Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from bim.reader.job.level_sheet import TextItem
from bim.reader.job.page_view import Box, PageView, hull
from bim.reader.job.room_names import is_room
from bim.reader.job.title_block import Block, read_block, strips, within
from bim.reader.job.titles import (
    NOT_TO_SCALE,
    STOREYS,
    WORDS,
    Said,
    coded,
    has,
    is_title,
    plain,
    said,
    scales_in,
    storeys_in,
)

BIG_LETTERS = 1.4               # a title with no scale by it is written so much larger than most of the page
NEAR_TITLE = 1.5                # a scale so many letter heights from a title is its own
ROUND_MM = 8.0                  # the box: the drawing's patch and this round it
LARGE = 0.3                     # an unnamed patch is a drawing when it is so large beside the largest one named
UNNAMED_MM = 60.0
ROW_MM = 60.0
SMALL = 1 / 3                   # of the largest plan of the job: less is asked about
MIXED = "more than one drawing here"
NAME_WORDS = 4                  # a room's name is no longer
ROOMS = 2                       # a floor plan prints so many room names, or it is asked about
NEVER = 9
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

    @property
    def said(self) -> Said:
        return sheet_said(self.block)


def sheet_said(block: Block) -> Said:
    """What the sheet says: its title, and its number where that is built the ISO 19650 way (building and level)."""
    s = said(block.title)
    house, level = coded(block.number)
    return replace(s, building=s.building or house, storeys=(level,) if level and (not s.storeys or s.storeys[0].startswith("level ")) and len(s.storeys) < 2 else s.storeys)


@dataclass(frozen=True)
class Question:
    """What the upload does not settle. One a cause; `meanwhile`: nothing waits for the answer (P276)."""
    cause: str
    unclear: str
    choices: tuple[str, ...]
    changes: str
    meanwhile: str
    where: tuple[tuple[str, Box | None], ...] = ()       # page id, box
    stage: str = "drawings sorted"


@dataclass(frozen=True)
class Plan:
    """The drawing a floor is measured from, and why this one."""
    storey: str
    building: str
    part: str
    drawing: str
    why: str
    others: tuple[str, ...] = ()
    ceiling: str = ""


@dataclass
class Choice:
    plans: list[Plan] = field(default_factory=list)
    left_out: list[tuple[str, str]] = field(default_factory=list)      # drawing id, why
    questions: list[Question] = field(default_factory=list)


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
    """The lines, and a title written on two lines made one."""
    out, used = [], set()
    for a in texts:
        if a.id in used or a.turned or is_title(a.text) or not (storeys_in(a.text) or has(plain(a.text), ["proposed", "existing"])):
            continue
        for b in texts:
            low = b.box[1] - a.box[3]
            if b.id not in used and not b.turned and -0.5 * a.height <= low <= 0.8 * a.height and abs(b.height - a.height) < 0.1 * a.height and b.id != a.id and (
                    abs(b.box[0] - a.box[0]) < a.height or abs(b.box[0] + b.box[2] - a.box[0] - a.box[2]) < 2 * a.height) and is_title(f"{a.text} {b.text}"):
                out.append(replace(a, text=f"{a.text} {b.text}", box=hull([a.box, b.box])))
                used |= {a.id, b.id}
                break
    return out + [t for t in texts if t.id not in used]


def _drawings(page: str, view: PageView, block: Block, first_id: int) -> list[Drawing]:
    sheet = sheet_said(block)
    titles = _titles(view, block)
    tables = [t for t, s, _ in titles if s.kind == "schedule"]
    drawn = [x for x in titles if x[1].kind != "schedule"]
    rooms = [t for t in view.texts if is_room(t.text)]
    of_a_drawing = {t.id for t, _, own in drawn if own} | {t.id for t in rooms if len(t.text.split()) <= NAME_WORDS}      # "The Studio, 5 Some Road" is an address
    patches = [p for p in view.patches(strips(block.zone, view.texts, view.width, view.height, lambda t: t.id in of_a_drawing)) if not any(_holds(p, t.box) for t in tables)]
    given = _whose(drawn, patches)
    out: list[Drawing] = []

    def add(title, s, by, patch, scales, scale_by, sketch=False):
        box = _grown(patch, view) if patch else None
        out.append(Drawing(f"D{first_id + len(out)}", page, title, s, by, box, scales, scale_by, not sketch, sum(within(t.box, box) for t in rooms) if box else 0))
    left = [p for p in patches if p not in given.values()]
    for i, (t, s, own) in enumerate(drawn):
        patch = given.get(i)
        if patch:                                                   # a garage apart from the house: named rooms in a patch nobody took
            more = [p for p in left if any(within(r.box, p) for r in rooms) and _nearest(p, given) == i and _apart(p, patch) <= 60]
            left = [p for p in left if p not in more]
            patch = hull([patch, *more])
        add(t.text, _with_sheet(s, sheet), "its own title", patch, own or block.scales, "by its title" if own else "title block" if block.scales else "",
            any(NOT_TO_SCALE.search(o.text) and _apart(o.box, t.box) <= 2 * t.height for o in view.texts))
    for t in tables:
        add(t.text, said(t.text), "its own title", None, (), "")
    large = [p for p in left if min(p[2] - p[0], p[3] - p[1]) >= UNNAMED_MM]
    if not drawn and large:                                          # one drawing on the sheet: the sheet's title is its title
        patch = large[0]
        near = [p for p in left if p != patch and any(within(r.box, p) for r in rooms)]
        add(block.title, sheet, "the sheet's title" if sheet.kind else "", hull([patch, *near]), block.scales, "title block" if block.scales else "")
    elif large:
        most = max((_area(p) for p in given.values()), default=0.0)
        for p in large:
            if _area(p) >= LARGE * most:
                add("", Said(""), "", p, block.scales, "title block" if block.scales else "")
    if not out:
        add(block.title, sheet, "the sheet's title" if sheet.kind else "", None, block.scales, "title block" if block.scales else "")
    return out


def _with_sheet(own: Said, sheet: Said) -> Said:
    """What a drawing's own title leaves out, the sheet's title says: "Ground Floor Plan" on a sheet called "Electric Plans"."""
    worse = sheet if sheet.rank > own.rank else own
    one = sheet.storeys if len(sheet.storeys) == 1 else ()
    return replace(own, storeys=one if one and (not own.storeys or own.storeys[0].startswith("level ")) and len(own.storeys) < 2 else own.storeys, purpose=worse.purpose, rank=worse.rank,
                   status=own.status or sheet.status, building=own.building or sheet.building, part=own.part or sheet.part)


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
                pairs.append(((abs(off) + 2 * aside) / _area(p) ** 0.5, i, p))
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


def _area(p: Box) -> float:
    return (p[2] - p[0]) * (p[3] - p[1])


def _apart(a: Box, b: Box) -> float:
    return max(0.0, a[0] - b[2], b[0] - a[2]) + max(0.0, a[1] - b[3], b[1] - a[3])


def _nearest(p: Box, given: dict[int, Box]) -> int:
    return min(given, key=lambda i: _apart(p, given[i]))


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


def choose(pages: Sequence[Page], dimensions: dict[str, int] | None = None) -> Choice:
    """One plan for each floor. `dimensions`: printed dimensions on a drawing, where they were counted."""
    dims, out = dimensions or {}, Choice()
    live = [p for p in pages if not p.instead]
    byp = {p.id: p for p in pages}
    for p in pages:
        if p.instead:
            o = byp[p.instead]
            why = "the same sheet as" if o.block.revision == p.block.revision else f"revision {p.block.revision or 'none'} of sheet {p.block.number}; revision {o.block.revision or 'none'} is used:"
            out.left_out += [(d.id, f"{why} {p.instead}") for d in p.drawings]
    drawings = [d for p in live for d in p.drawings]
    plans = []
    for d in drawings:
        if d.said.kind != "floor plan":
            continue
        why = ("not to scale" if not d.to_scale else "a demolition plan" if d.said.rank >= NEVER else "no drawing found by its title" if d.box is None else "")
        if why:
            out.left_out.append((d.id, why))
        else:
            plans.append(d)
    plans = _levels(plans)
    unplaced = [d for d in drawings if d.said.kind == "floor plan" and d.to_scale and d.said.rank == 0 and d.box is None]
    if unplaced:
        out.questions.append(Question("a plan we cannot find on its sheet", f"{', '.join(d.title or d.id for d in unplaced[:6])}: the sheet says so, and we find no drawing there that is one plan.",
                                      ("show us where it is", "leave it out"), "Whether the right plan is measured.", "It is left out.", tuple((d.page, None) for d in unplaced)))
    mixed = [d for d in drawings if d.said.kind == MIXED]
    if mixed:
        out.questions.append(Question("a sheet of several drawings we cannot tell apart", f"{len(mixed)} sheet(s) or parts of one show several drawings, with no title we can read by each.", ("show us the floor plans on them", "carry on without them"),
                                      "A plan of a floor may be among them.", "We carry on without them.", tuple((d.page, d.box) for d in mixed)))
    houses = {d.said.building.lower() for d in plans if d.said.building}
    floors: dict[tuple[str, str], list[Drawing]] = {}
    for d in plans:
        if d.storey:
            here = {o.said.building.lower() for o in plans if o.storey == d.storey and o.said.building}      # the houses that have this floor
            house = d.said.building or (next(iter(here or houses)) if len(here or houses) == 1 else "")
            floors.setdefault((house.lower(), d.storey), []).append(d)
    lost = [d for d in plans if not d.storey]
    if lost:
        out.questions.append(Question("which floor a plan shows", f"{len(lost)} plan(s) do not say which floor they show.", (*STOREYS, "more than one", "no floor of this job"),
                                      "Whether these floors are measured at all.", "They are not measured.", tuple((d.page, d.box) for d in lost)))
        out.left_out += [(d.id, "it does not say which floor it shows") for d in lost]
    ceilings = [d for d in drawings if d.said.kind == "ceiling plan" and d.storey]
    for (house, storey), group in sorted(floors.items(), key=lambda f: (f[0][0], _height(f[0][1]))):
        _one_floor(house, storey, group, dims,
                   [d for d in ceilings if d.storey == storey and (d.said.building.lower() == house or not d.said.building and len(houses) <= 1)], out)
    if not out.plans:
        out.questions.append(Question("no floor plan", "No drawing in the folder reads as a floor plan with a floor's name.", ("the plans will be sent", "one of these is a floor plan"),
                                      "Everything: rooms, walls and doors are measured from floor plans.", "Nothing is measured.", tuple((p.id, None) for p in live[:4])))
    else:
        out.questions += _all_left_out(pages, out.plans) + _no_plan(live, out.plans)
    out.questions = one_a_cause(out.questions)
    return out


def _all_left_out(pages: Iterable[Page], plans: list[Plan]) -> list[Question]:
    """The net under every rule that leaves a plan out: a floor, of a building and a part of it where they are named, that has a plan in the folder,
    and none that is measured. A measured plan of the whole floor covers its parts."""
    have, lost = {(s, b, t) for p in plans for s, b, t in ((p.storey, p.building, p.part), (p.storey, "", p.part), (p.storey, p.building, ""), (p.storey, "", ""))}, {}
    whole = {(p.storey, b) for p in plans if not p.part for b in (p.building, "")}
    for d in _levels([d for p in pages for d in p.drawings if d.said.kind == "floor plan" or has(plain(d.title), ["plan", "plans", "layout", "layouts"])]):
        for s in d.said.storeys:
            house, part = d.said.building.lower(), d.said.part
            if (s, house) not in whole and (s, house, part) not in have:
                lost.setdefault(f"the {s} floor{f' of {house}' if house else ''}{f', part {part}' if part else ''}", []).append(d)
    if not lost:
        return []
    return [Question("a floor whose plans were all left out", f"The folder has a plan of: {', '.join(lost)}; each was left out (not to scale, demolition, a ceiling or another kind, an older sheet, or not found on its sheet).",
                     ("measure from this one", "nothing to do on it", "a plan will be sent"), "These floors are in no quantity.", "They are left out.", tuple((g[0].page, g[0].box) for g in lost.values()))]


def much_smaller(chosen: Sequence[tuple[Plan, Drawing, float | None]]) -> list[Question]:
    """A detail or one flat taken for a whole floor shows in its real size, against the largest plan of the job."""
    real = [(p, d, _area(d.box) * s * s) for p, d, s in chosen if s and d.box]
    small = [(p, d) for p, d, a in real if a < SMALL * max(x for *_, x in real)]
    if not small:
        return []
    names = ", ".join(f"the {p.storey} floor" + (f" of {p.building}" if p.building else "") for p, _ in small)
    return [Question("a plan much smaller than the others", f"The plan of {names} is less than a third of the size of the largest plan.", ("it is the whole floor", "it is a detail, or one room or flat: leave it out"),
                     "Whether these are floors at all.", "They are measured.", tuple((d.page, d.box) for _, d in small))]


def one_a_cause(asks: Iterable[Question]) -> list[Question]:
    """The same doubt on several floors is one question."""
    out: dict[str, Question] = {}
    for q in asks:
        had = out.get(q.cause)
        out[q.cause] = q if had is None else replace(had, **{f: getattr(had, f) if getattr(q, f) in getattr(had, f) else f"{getattr(had, f)} {getattr(q, f)}" for f in ("unclear", "changes", "meanwhile")},
                                                     choices=tuple(dict.fromkeys(had.choices + q.choices)), where=had.where + q.where)
    return list(out.values())


def _levels(plans: list[Drawing]) -> list[Drawing]:
    """"Level 2" is the second floor on a job that has a level 0, or a ground floor and another plan of a second floor (so the two are weighed, and
    asked about); else it keeps its own name."""
    named = {s for d in plans for s in d.said.storeys}
    words = {f"level {int(c)}": s for c, s in WORDS["level_codes"].items() if c.isdigit() and ("level 0" in named or c != "00" and {"ground", s} <= named)}
    return [replace(d, said=replace(d.said, storeys=tuple(words.get(s, s) for s in d.said.storeys))) for d in plans]


def _one_floor(house: str, storey: str, group: list[Drawing], dims: dict[str, int], ceilings: list[Drawing], out: Choice) -> None:
    where = f"the {storey} floor" + (f" of {house}" if house else "")
    if any(d.said.status != "existing" for d in group):
        out.left_out += [(d.id, f"existing, and there is a proposed plan of {where}") for d in group if d.said.status == "existing"]
        group = [d for d in group if d.said.status != "existing"]
    least = min(d.said.rank for d in group)
    best = [d for d in group if d.said.rank == least]
    spare = [d for d in group if d.said.rank > least]
    parts: dict[str, list[Drawing]] = {}
    for d in best:
        parts.setdefault(d.said.part, []).append(d)
    if len(parts) > 1 and "" in parts:                                # a plan of the whole floor and plans of its parts: the whole one, and ask
        parts = {"": best}
    for part, same in parts.items():
        most = max(d.rooms for d in same)                             # rooms are named by the words in them: an engineer's plan has none
        same = sorted(same, key=lambda d: (bool(d.said.part), 2 * d.rooms < most, -dims.get(d.id, 0), int(d.id[1:])))
        one = same[0]
        why = f"the only plan of {where}" if len(group) == 1 else f"{one.said.purpose}, against {', '.join(sorted({d.said.purpose for d in spare}))}" if spare and len(same) == 1 else f"the most printed dimensions ({dims.get(one.id, 0)})"
        if len(same) > 1:
            out.questions.append(Question("which plan of a floor to measure", f"{len(same)} plans show {where}, and nothing on them says which one counts.", tuple(f"{d.id}: {d.title}" for d in same),
                                          f"Every quantity of {where}.", f"{one.id} is used: {'of those that name their rooms ' if most else ''}it prints the most dimensions ({', '.join(f'{d.id} {dims.get(d.id, 0)}' for d in same)}).", tuple((d.page, d.box) for d in same)))
            out.left_out += [(d.id, f"{one.id} is used for {where}; asked") for d in same[1:]]
        if least > 1:
            out.questions.append(Question("only a poorer plan of a floor", f"The only plan of {where} is one for {one.said.purpose}.", ("measure from it", "a general plan will be sent"),
                                          f"Every quantity of {where}: such a plan may leave walls and doors out.", "It is measured from.", ((one.page, one.box),)))
        if one.said.status == "existing":
            out.questions.append(Question("only an existing plan of a floor", f"The only plan of {where} is marked existing.", ("no work on this floor", "measure from it", "a proposed plan will be sent"),
                                          f"Whether {where} is in the job.", "It is measured from.", ((one.page, one.box),)))
        if one.named_by == "the AI":
            out.questions.append(Question("a floor named from its picture", f"No words we can read name this plan; from its picture it looks like {where}.", ("yes", "no, it is another floor"),
                                          f"Every quantity of {where}.", "It is taken as that floor.", ((one.page, one.box),)))
        if one.rooms < ROOMS:
            out.questions.append(Question("a plan with no room names", f"The plan of {where} prints {one.rooms} room name(s) that we can read.", ("the box is right", "the drawing is elsewhere on the sheet"),
                                          "Rooms are named by the words in them.", "It is measured from.", ((one.page, one.box),)))
        ceiling = next((d for want in (part, "") for d in ceilings if d.said.part == want), None)
        out.plans.append(Plan(storey, house, part, one.id, why, tuple(d.id for d in group if d.id != one.id), ceiling.id if ceiling else ""))
    out.left_out += [(d.id, f"{d.said.purpose}: {where} has a better plan") for d in spare]


def _height(storey: str) -> tuple[int, str]:
    if storey in STOREYS:
        return STOREYS.index(storey), ""
    n = CODE.search(storey)
    return 100 + int(n[0]) if n else 999, storey


def _no_plan(pages: Iterable[Page], plans: list[Plan]) -> list[Question]:
    """A floor whose level a section or an elevation prints, and no plan shows."""
    have, seen = {p.storey for p in plans}, {}
    for p in pages:
        if not any(d.said.kind in ("section", "elevation") for d in p.drawings):
            continue
        for t in p.view.texts:
            low = plain(t.text)
            if has(low, WORDS["level_words"]) and len(low.split()) <= 5:
                for s in storeys_in(t.text):
                    if s in STOREYS and s not in have:
                        seen.setdefault(s, (p.id, _round(t.box)))
    if not seen:
        return []
    return [Question("a floor with no plan", f"The sections or elevations print a level for: {', '.join(seen)}. No plan in the folder shows it.", ("the plan will be sent", "nothing to do on it"),
                     "These floors are in no quantity.", "They are left out.", tuple(seen.values()))]


def _round(b: Box) -> Box:
    return (max(0.0, b[0] - 40), max(0.0, b[1] - 30), b[2] + 40, b[3] + 30)


def not_in_folder(pages: Sequence[Page], files: Iterable[str] = ()) -> list[Question]:
    """Sheets the drawings refer to by a number of this job's own pattern, and that are not in the folder."""
    have = {p.block.number for p in pages if p.block.number and re.search(r"\d{2}", p.block.number)}
    shapes = Counter(CODE.sub("#", n) for n in have if len(n) >= 5 and re.search(r"[A-Za-z]", n))
    if not shapes:
        return []
    look = re.compile("|".join(rf"(?<![\w/-]){re.escape(s).replace(re.escape('#'), chr(92) + 'd+')}(?![\w/-])" for s in shapes))
    key = {re.sub(r"[^a-z0-9]", "", n.lower()) for n in have}
    names_ = [re.sub(r"[^a-z0-9]", "", f.lower()) for f in files]              # a file's name is enough not to ask for it
    seen: dict[str, tuple[str, Box]] = {}
    for p in pages:
        for t in p.view.texts:
            for m in look.finditer(t.text):
                code = re.sub(r"[^a-z0-9]", "", m[0].lower())
                if code not in key and not any(code in f for f in names_):
                    seen.setdefault(m[0], (p.id, _round(t.box)))
    if not seen:
        return []
    names = sorted(seen)
    first = next(p for p in pages if p.id == seen[names[0]][0])
    words = " ".join(t.text for t in sorted(first.view.texts, key=lambda t: t.box[1]) if within(t.box, _tight(seen[names[0]][1])))
    return [Question("a sheet that is not in the folder", f"The drawings refer to {', '.join(names[:8])}{' and others' if len(names) > 8 else ''}, not in the folder. One place reads: \"{words[:160]}\".",
                     ("it will be sent", "carry on without it"), "What only that sheet says is in no quantity.", "We carry on without it.", tuple(seen[n] for n in names[:4]))]


def _tight(b: Box) -> Box:
    """A line and the next one under it, out of the wider picture of it."""
    return (b[0] + 30, b[1] + 29, b[2] - 30, b[3] - 23)


def renamed(page: Page, words: dict[str, tuple[str, str]]) -> Page:
    """The AI's words for the drawings code could not name: kind and storey, by id."""
    out = []
    for d in page.drawings:
        if d.id in words:
            kind, storey = words[d.id]
            d = replace(d, said=replace(d.said, kind=kind, storeys=(storey,) if storey else ()), named_by="the AI")
        out.append(d)
    return replace(page, drawings=tuple(out))


def nameless(pages: Iterable[Page]) -> list[Drawing]:
    """What the AI is asked about: a drawing with no kind, or a floor plan that does not say which floor."""
    return [d for p in pages if not p.instead for d in p.drawings if not d.said.kind and (d.box or p.view.paper != "A4" or not p.view.texts) or d.said.kind == "floor plan" and not d.storey and d.box]


__all__ = ["Choice", "Drawing", "Page", "Plan", "Question", "choose", "drop_old", "much_smaller", "nameless", "not_in_folder", "one_a_cause", "read_page", "renamed"]
