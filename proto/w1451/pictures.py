"""The one picture of each gate's question (design: architecture/design/run.md, "What each gate shows and takes"). Drawn over the sheet; nothing is measured from it."""
from __future__ import annotations

import base64
import math
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path

import pymupdf

from bim.bimmodel import BimModel, WallPartsIn
from bim.bimmodel.elements import Wall
from bim.bimmodel.regions import body_of
from bim.joblist import held
from bim.joblist import places as pl
from bim.joblist.floor_said import place_of
from bim.joblist.held import Reading
from bim.reader.job import scale_check as finder
from bim.reader.job.level_finders.runs import ACROSS
from bim.reader.job.level_sheet import read_level_sheet
from bim.run.by_type import MANY
from bim.run.gates import Floor, Page
from bim.run.job import Found, as_it_was
from bim.run.money import Asked
from bim.run.old_plans import COLOURS

PT = 72 / 25.4
LONGEST = 2000                            # pixels of the viewer's picture of a floor, along its longer side: the file holds one for each floor
RED, BLUE, GREEN, ORANGE, GREY = (0.85, 0.1, 0.1), (0.1, 0.25, 0.75), (0.1, 0.6, 0.25), (0.95, 0.5, 0.0), (0.35, 0.35, 0.4)
INK = (0.1, 0.1, 0.3)
OLD_OR_NEW = {"stands": (0.45, 0.25, 0.05), "new": ORANGE, "not clear": (0.6, 0.15, 0.7)}          # as `old_plans.COLOURS` names them
SIDE = 1400                               # points: the longest side of a plan's picture
PAGE, FINE, LABEL = 2800, 10, 50          # one page of gate 1 by itself: its longest side; a line each so many mm of paper, and a number
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+|[^\W_]")            # of a file name: "FirstFloor_02" holds three
PROVED = re.compile(r"\bby (\d+ printed dimensions(?: alone)?)")            # in the scale finder's words: a scale that printed dimensions prove
# in the same words: what was read is a little off the scale that is used (W1.502)
OFF = re.compile(r"\bby what we could measure (.+?) about [\d.]+% off\b")
WIDE, HEAD, MARGIN = 420, 22, 24          # one page on the picture of all of them, points
MOST_PX = 6000
RING = 12                                 # points: the mark of a space that has no outline
MOST_TILES = 9                            # pages on the picture of what the job is; the question names them all


class Sheet:
    """A plan's box as a picture to draw on, in paper mm of the sheet as it is shown."""

    def __init__(self, pdf: Path, page: int, box: Sequence[float], side: float = SIDE) -> None:
        self.box, (x0, y0, x1, y1) = box, [v * PT for v in box]
        self.zoom = side / max(x1 - x0, y1 - y0)
        with pymupdf.open(pdf) as doc:
            here = pymupdf.Rect(x0, y0, x1, y1) & doc[page].rect                             # a box may go past the edge of the page
            self.printed = [(pymupdf.Rect(w[:4]) * doc[page].rotation_matrix - (x0, y0) * 2) * self.zoom for w in doc[page].get_text("words")]
            pix = doc[page].get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), clip=here)
        self.taken: list[pymupdf.Rect] = []                   # where words and marks stand already
        self.doc = pymupdf.open()
        self.on = self.doc.new_page(width=(x1 - x0) * self.zoom, height=(y1 - y0) * self.zoom)
        self.on.insert_image(pymupdf.Rect(self.at(here.x0 / PT, here.y0 / PT), self.at(here.x1 / PT, here.y1 / PT)), stream=pix.tobytes("png"))

    def at(self, x: float, y: float) -> pymupdf.Point:
        return pymupdf.Point((x - self.box[0]) * PT * self.zoom, (y - self.box[1]) * PT * self.zoom)

    def shape(self, loops: Sequence[Sequence[pymupdf.Point]], colour: tuple, wide: float = 2.0, full: float = 0.16) -> None:
        s = self.on.new_shape()
        for loop in loops:
            s.draw_polyline([*loop, loop[0]])
        s.finish(color=colour, fill=colour, fill_opacity=full, width=wide, even_odd=True)
        s.commit()

    def words(self, p: pymupdf.Point, text: str, colour: tuple, size: float = 20) -> None:
        wide = pymupdf.get_text_length(text, "hebo", size) + 8
        x, y = min(max(p.x - wide / 2, 2), self.on.rect.width - wide - 2), min(max(p.y - size * 0.7, 2), self.on.rect.height - size * 1.4 - 2)
        self.on.draw_rect(pymupdf.Rect(x, y, x + wide, y + size * 1.4), color=colour, fill=(1, 1, 1), width=1)
        self.on.insert_text((x + 4, y + size * 1.05), text, fontname="hebo", fontsize=size, color=colour)
        self.taken.append(pymupdf.Rect(x, y, x + wide, y + size * 1.4))

    def marks(self, of: Sequence[tuple[pymupdf.Point, str]]) -> None:
        """A ring at each place that has no outline; then the words of each, below or above its ring, where no other words or ring stand."""
        for p, _ in of:
            self.on.draw_circle(p, RING, color=ORANGE, width=4)
            self.taken.append(pymupdf.Rect(p - (RING, RING), p + (RING, RING)))
        for p, text in of:
            wide, high = pymupdf.get_text_length(text, "hebo", 16) + 8, 16 * 1.4
            x, below, above = min(max(p.x - wide / 2, 2), self.on.rect.width - wide - 2), p.y + RING + 4, p.y - RING - 4 - high
            tops = [y for n in range(20) for y in (below + n * (high + 2), above - n * (high + 2)) if 2 <= y <= self.on.rect.height - high - 2]
            free = (y for y in tops if not any(pymupdf.Rect(x, y, x + wide, y + high).intersects(r) for r in self.taken))
            self.words(pymupdf.Point(p.x, next(free, below) + 16 * 0.7), text, ORANGE, 16)

    def beside(self, p: pymupdf.Point, text: str, colour: tuple, size: float = 16) -> None:
        """Words on their place; or where others stand there, as near as they go, with a thin line to it."""
        wide, high = pymupdf.get_text_length(text, "hebo", size) + 8, size * 1.4
        ways = [(0.0, 0.0), *((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4)) for r in range(30, 241, 30) for a in range(8))]
        def on(q: pymupdf.Point) -> pymupdf.Point:                                                      # where `words` would put it: on the picture
            r = self.on.rect
            return pymupdf.Point(min(max(q.x, wide / 2 + 2), r.width - wide / 2 - 2), min(max(q.y, high / 2 + 2), r.height - high / 2 - 2))
        def box(q: pymupdf.Point) -> pymupdf.Rect:
            return pymupdf.Rect(q.x - wide / 2, q.y - high / 2, q.x + wide / 2, q.y + high / 2)
        free = (q for q in (on(p + w) for w in ways) if not any(box(q).intersects(r) for r in self.taken))
        if (to := next(free, on(p))) != p:
            self.on.draw_line(p, to, color=colour, width=1.2)
        self.words(to, text, colour, size)

    def letter(self, loops: Sequence[Sequence[pymupdf.Point]], text: str) -> None:
        """Large, where the space is widest, and seen through: it marks the whole space, and what is printed under it can still be read."""
        p, room = _widest(loops)
        size = min(max(1.5 * room, 30), 170) / (1 if len(text) == 1 else 1.6)
        self.on.insert_text(p + (-pymupdf.get_text_length(text, "hebo", size) / 2, size * 0.36), text, fontname="hebo", fontsize=size, color=INK, fill_opacity=0.4)
        self.taken.append(pymupdf.Rect(p, p) + (-size * 0.36, -size * 0.36, size * 0.36, size * 0.36))

    def save(self, to: Path) -> None:
        self.on.get_pixmap(alpha=False).save(to)


def pages(folder: Path, of: Sequence[Page], to: Path) -> None:
    """Every page of the job, with its file, its page, and its size in mm marked along its edges so that a box can be read off."""
    cols = math.ceil(math.sqrt(len(of)))
    tiles, high = [], 0.0
    for p in of:
        with pymupdf.open(folder / p.file) as pdf:
            r = pdf[p.page - 1].rect
            zoom = WIDE / r.width
            z = min(3.0, MOST_PX / (cols * (WIDE + 2 * MARGIN)))
            tiles.append((p, r, zoom, pdf[p.page - 1].get_pixmap(matrix=pymupdf.Matrix(zoom * z, zoom * z)).tobytes("png")))
            high = max(high, r.height * zoom)
    doc, cell = pymupdf.open(), (WIDE + 2 * MARGIN, high + HEAD + 2 * MARGIN)
    page = doc.new_page(width=cols * cell[0], height=math.ceil(len(of) / cols) * cell[1])
    for n, (p, r, zoom, png) in enumerate(tiles):
        x, y = n % cols * cell[0] + MARGIN, n // cols * cell[1] + HEAD + MARGIN
        here = pymupdf.Rect(x, y, x + r.width * zoom, y + r.height * zoom)
        page.insert_image(here, stream=png)
        page.draw_rect(here, color=(0.4, 0.4, 0.4), width=0.6)
        page.insert_text((x, y - 14), _short(f"{n + 1}. ", p.file, f", page {p.page}: {r.width / PT:.0f} x {r.height / PT:.0f} mm", {q.file for q in of}), fontname="hebo", fontsize=9)
        for long, way in ((r.width / PT, 0), (r.height / PT, 1)):
            step = 50 if long <= 600 else 100
            for v in range(0, int(long) + 1, step):
                q = v * PT * zoom
                a = pymupdf.Point(x, y + q) if way else pymupdf.Point(x + q, y)
                page.draw_line(a, a - ((5, 0) if way else (0, 5)), color=BLUE, width=0.6)
                page.insert_text(a - ((21, -2) if way else (4, 6)), str(v), fontsize=6, color=BLUE)
    z = min(3.0, MOST_PX / max(page.rect.width, page.rect.height))
    page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False).save(to)
    (each := to.parent / "pages").mkdir(exist_ok=True)
    for old in each.glob("*.png"):
        old.unlink(missing_ok=True)                           # another start may be at the same
    for n, (p, r, *_) in enumerate(tiles, 1):
        _grid(folder / p.file, p.page - 1, r).save(each / f"{n:02}.png")


def job(folder: Path, x: Found, to: Path) -> None:
    """The pages that say what the job is, the words boxed; then those that show the old house, or may. None: the question alone is on it."""
    old = {**dict.fromkeys(x.old, f"shows {as_it_was(x.kind)}: not measured"), **dict.fromkeys(x.maybe_old, f"may show {as_it_was(x.kind)}"), **dict.fromkeys(x.both, f"shows both {as_it_was(x.kind)} and the new work"), **dict.fromkeys(x.outline, f"has the outline of {as_it_was(x.kind)} on it")}
    of = [*((p, "") for p in dict.fromkeys(s.page for s in x.because)), *old.items()][:MOST_TILES]
    doc, wide = pymupdf.open(), 2 * WIDE
    if not of:
        page = doc.new_page(width=wide, height=wide / 4)
        page.insert_textbox(page.rect + (MARGIN, MARGIN, -MARGIN, -MARGIN), f"What is the job? {x.why}", fontname="hebo", fontsize=18)
    else:
        sized = []
        for p, note in of:
            with pymupdf.open(folder / p.file) as pdf:
                r, z = pdf[p.page - 1].rect, wide / pdf[p.page - 1].rect.width
                sized.append((p, note, z, r.height * z, pdf[p.page - 1].get_pixmap(matrix=pymupdf.Matrix(2 * z, 2 * z)).tobytes("png")))
        cell = (wide + 2 * MARGIN, max(h for *_, h, _ in sized) + HEAD + 2 * MARGIN)
        cols = min(len(sized), 3)
        page = doc.new_page(width=cols * cell[0], height=math.ceil(len(sized) / cols) * cell[1])
        for n, (p, note, z, high, png) in enumerate(sized):
            left, top = n % cols * cell[0] + MARGIN, n // cols * cell[1] + HEAD + MARGIN
            here = pymupdf.Rect(left, top, left + wide, top + high)
            page.insert_image(here, stream=png)
            page.draw_rect(here, color=BLUE if note else GREY, width=3 if note else 0.6)
            page.insert_text((left, top - 8), _short("", p.file, f", page {p.page}{note and f': {note}'}", {q.file for q, _ in of}, 13, wide), fontname="hebo", fontsize=13, color=BLUE if note else INK)
            for b in ([v * z for v in b] for s in x.because if s.page == p for b in s.boxes):
                page.draw_rect(pymupdf.Rect(left + b[0] - 4, top + b[1] - 2, left + b[2] + 4, top + b[3] + 2) & here, color=RED, width=2.5)
    zoom = min(2.0, MOST_PX / max(page.rect.width, page.rect.height))
    page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(to)


def _short(before: str, name: str, after: str, names: Collection[str], size: float = 9, wide: float = WIDE) -> str:
    """A long file name, cut so that it stays over its own page. The words that all of the job's files (`names`) hold go first and together, then those that most of them hold: what is left tells two sheets apart.
    No word goes that would leave only what another file's name holds too."""
    def fits(x: str) -> bool:
        return pymupdf.get_text_length(before + x + after, "hebo", size) <= wide
    at = list(WORD.finditer(name))
    words, others = _words(name), [_words(x) for x in set(names) - {name}]
    rivals = [x for x in others if not _in_order(words, x)]
    kept, out = set(range(len(at))), name
    held_by = [sum(x.count(w) > words[:i].count(w) for x in others) for i, w in enumerate(words)]             # a word that comes twice here and once there: the second is this file's own
    shared = {i for i in kept if others and held_by[i] == len(others)}
    one_by_one = sorted(kept, key=lambda i: (-held_by[i], -len(words[i]), i))
    for go in (shared, *({i} for i in one_by_one)):
        if fits(out):
            break
        less = kept - go
        if less and not any(_in_order([words[k] for k in sorted(less)], x) for x in rivals):
            kept, out = less, _cut(name, at, less)
    whole, keep = out, len(out)                               # one very long word, or many that all count: the middle goes
    while not fits(out) and keep > 2:
        keep -= 1
        out = f"{whole[:(keep + 1) // 2]}...{whole[len(whole) - keep // 2:]}"
    return before + out + after


def _words(name: str) -> list[str]:
    return [x.casefold() for x in WORD.findall(name)]


def _in_order(some: Sequence[str], of: Sequence[str]) -> bool:
    """Whether `of` holds all these words, in this order."""
    left = iter(of)
    return all(x in left for x in some)


def _cut(name: str, at: Sequence[re.Match], kept: set[int]) -> str:
    """The name with only these of its words, and "..." where one or more went."""
    out, end = "", 0
    for n in sorted(kept):
        out += (name[end:at[n].start()] if n == 0 or n - 1 in kept else "...") + at[n][0]
        end = at[n].end()
    return out + (name[end:] if len(at) - 1 in kept else "...")


def _grid(pdf: Path, page: int, r: pymupdf.Rect) -> Sheet:
    """One page large, with its mm of paper as a grid: a plan's box is read off it, left, top, right, bottom."""
    wide, high = r.width / PT, r.height / PT
    s = Sheet(pdf, page, (0, 0, wide, high), PAGE)
    for way, long in enumerate((wide, high)):
        for v in range(FINE, int(long) + 1, FINE):
            a, b = ((v, 0), (v, high)) if way == 0 else ((0, v), (wide, v))
            s.on.draw_line(s.at(*a), s.at(*b), color=BLUE, width=1.6 if v % LABEL == 0 else 0.6, stroke_opacity=0.5 if v % LABEL == 0 else 0.25)
        for v in range(LABEL, int(long) + 1, LABEL):
            for off in (0, *range(4 * LABEL + LABEL // 2, int((high, wide)[way]) + 1, 4 * LABEL)):              # again across the page, between two lines so that no two numbers meet
                s.words(s.at(*((v, off) if way == 0 else (off, v))), f"{'xy'[way]} {v}", BLUE, 18)
    return s


def longest(plan: Path, box: Sequence[float], scale: float, how: str) -> dict:
    """The longest printed size that the scale finder took as proof of this scale, in metres, what we measure for it, and its line in paper mm. `how`: the finder's own words.
    Any other number by a line may be a note, a level or a step: it is never set beside a measurement of ours."""
    none = {"printed_m": None, "measured_m": None, "line_mm": None}
    if off := OFF.search(how):
        what = "The printed sizes are" if "sizes" in off[1] else "A scale bar is"
        return {**none, "scale_check": f"{what} a little off this scale; how much stands in the question."}
    if not (by := PROVED.search(how)):
        return {**none, "scale_check": "No printed size checks this scale."}
    near = finder._cut_to(read_level_sheet(plan, 0, None, None, ""), tuple(box))
    marks = [(m.metres, axis, m) for of in finder._lengths(near) for axis, m in of if finder._fits(m, [scale])]
    if not marks:
        return {**none, "scale_check": f"The scale fits {by[1]}, but none of them can be marked here."}
    _, axis, m = max(marks, key=lambda x: x[:2])
    off = m.text.centre[1 - axis]
    line = [[m.lo, off], [m.hi, off]] if axis == ACROSS else [[off, m.lo], [off, m.hi]]
    return {"printed_m": m.metres, "measured_m": round((m.hi - m.lo) * scale / 1000, 3), "line_mm": line, "scale_check": f"The scale fits {by[1]}; the longest we could read is marked."}


def floor(plan: Path, f: Floor, reading: Reading | None, seen: Mapping, to: Path) -> None:
    """The outline over the plan, and the longest printed size beside what we measure. No reading: the plan alone, for its scale."""
    s = Sheet(plan, 0, f.box_mm)
    if reading:
        h = held.hold([reading])
        _outline(s, h.model, f.name, reading.scale, fill=True, letters={x["space"]: x["letter"] for x in seen.get("spaces", ())})
        if seen.get("spaces"):
            s.words(s.at(f.box_mm[0], f.box_mm[3]), "grey with a letter: not counted", GREY, 16)
        if seen.get("line_mm"):
            a, b = (s.at(*p) for p in seen["line_mm"])
            # the printed number itself must stay in sight: the line lets it through, and our words stand below
            s.on.draw_line(a, b, color=RED, width=5, stroke_opacity=0.35)
            s.words((a + b) / 2 + (0, 48), f"printed {seen['printed_m']:.3f} m, we measure {seen['measured_m']:.3f} m", RED)
        else:
            s.words(s.at(*f.box_mm[:2]), seen["scale_check"], RED)
        if "are coloured by" in seen.get("old_walls", ""):
            s.words(s.at(f.box_mm[2], f.box_mm[3]), "walls: " + ", ".join(f"{colour} {state}" for state, colour in COLOURS.items()), INK, 16)
        for x in seen.get("sides", ()):                       # a side that may join a neighbour's house (W1.531)
            s.beside(s.at(x["at"][0] * 1000 / reading.scale, -x["at"][1] * 1000 / reading.scale), f"side {x['side']}", BLUE)
        s.taken += s.printed if seen.get("rooms") else []     # a room's printed name stays in sight
        for x in seen.get("rooms", ()):                       # a room that may not be their work (W1.543)
            s.beside(s.at(x["at"][0] * 1000 / reading.scale, -x["at"][1] * 1000 / reading.scale), f"room {x['room']}", GREEN)
        for x in h.not_finished:                              # a wall our code could not finish, in the colour of a wall in doubt (W1.558)
            a, b = (s.at(x[0] * 1000 / reading.scale, -x[1] * 1000 / reading.scale) for x in x.line)
            s.on.draw_line(a, b, color=ORANGE, width=7, stroke_opacity=0.7)
            s.beside((a + b) / 2, "wall not held", ORANGE)
        # last: their words give way to those that stand there
        s.marks([(s.at(x["at"][0] * 1000 / reading.scale, -x["at"][1] * 1000 / reading.scale), x["words"]) for x in seen.get("in_no_room", ())])
    s.save(to)


def plain(plan: Path, box: Sequence[float], scale: float) -> dict:
    """The plan as it is drawn, with nothing on it, for the viewer: the picture itself, and where it lies, metres, y up.
    A box that runs past the sheet ends at its edge, and so does the picture."""
    with pymupdf.open(plan) as pdf:
        clip = pymupdf.Rect(*(v * PT for v in box)) & pdf[0].rect
        zoom = min(4.0, LONGEST / max(clip.width, clip.height))
        png = pdf[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, colorspace=pymupdf.csGRAY).tobytes("png")
    x0, y0, x1, y1 = (v / PT * scale / 1000 for v in clip)
    return {"picture": "data:image/png;base64," + base64.b64encode(png).decode("ascii"), "box": [round(v, 4) + 0.0 for v in (x0, -y1, x1, -y0)]}


def walls(plan: Path, f: Floor, reading: Reading, runs: Sequence[Mapping], to: Path) -> None:
    """The second picture of the stop: each straight run of inside wall with its number, for its type (W1.546). Of many, twice as large."""
    s, h = Sheet(plan, 0, f.box_mm, SIDE * (1 + (len(runs) > MANY))), held.hold([reading])

    def at(p: Sequence[float]) -> pymupdf.Point:
        return s.at(p[0] * 1000 / reading.scale, -p[1] * 1000 / reading.scale)
    for x in runs:
        for w in (h.model.walls[h.ids[f.name, i]] for i in x["walls"]):
            s.shape([[at(p) for p in body_of(w)]], RED, 1.5, 0.25)
    for x in runs:
        s.beside(at(x["at"]), str(x["wall"]), RED)
        s.on.draw_circle(at(x["from"]), 7, color=RED, fill=RED)          # its metres count from here (W1.572)
    s.save(to)


def walls_as_drawn(plan: Path, f: Floor, reading: Reading, runs: Sequence[Mapping], to: Path) -> None:
    """The plan in the sheet's own colours, for its key of new and standing walls: no wall is drawn over, each number stands beside its run with a line to
    it (W1.580)."""
    s, h = Sheet(plan, 0, f.box_mm, SIDE * (1 + (len(runs) > MANY))), held.hold([reading])

    def at(p: Sequence[float]) -> pymupdf.Point:
        return s.at(p[0] * 1000 / reading.scale, -p[1] * 1000 / reading.scale)
    for w in (h.model.walls[h.ids[f.name, i]] for x in runs for i in x["walls"]):
        on = [at(p) for p in body_of(w)]
        s.taken.append(pymupdf.Rect(min(p.x for p in on), min(p.y for p in on), max(p.x for p in on), max(p.y for p in on)) + (-2, -2, 2, 2))
    for x in runs:
        s.beside(at(x["at"]), str(x["wall"]), INK)
    s.save(to)


def _outline(s: Sheet, model, storey: str, scale: float, fill: bool, letters: Mapping[str, str] | None = None) -> None:
    """`letters`: by place, of each space a person may say more of."""
    def at(p: Sequence[float]) -> pymupdf.Point:
        return s.at(p[0] * 1000 / scale, -p[1] * 1000 / scale)
    for r in (r for r in model.rooms.values() if r.storey == storey and fill):
        given = r.id in model.floor_said and model.floor_said[r.id].floor.number
        listed = held.is_listed(r) or given
        s.shape([[at(p) for p in loop] for loop in r.points], GREEN if listed else GREY, full=0.16 if listed else 0.4)
        if given:
            s.words(_middle(r, at), f"{given:.2f} m2 of floor, by your answer", GREEN, 16)
        elif not listed:
            if letter := letters.get(place_of(r)) if letters else None:
                s.letter([[at(p) for p in loop] for loop in r.points], letter)
            else:
                s.words(_middle(r, at), "not counted", GREY, 16)
    for w in (w for w in model.walls.values() if w.storey == storey):
        s.on.draw_line(at(w.start), at(w.end), color=BLUE if w.external else RED, width=3 if fill else 1.2, stroke_opacity=0.8)
        _old_or_new(s, w, model.wall_parts.get(w.id) if fill else None, at)


def _old_or_new(s: Sheet, w: Wall, its: WallPartsIn | None, at: Callable[[Sequence[float]], pymupdf.Point]) -> None:
    """Over the wall's own line, each part in its colour, where its floor has an old plan."""
    for p in its.parts if its else ():
        ends = [tuple(a + (b - a) * t / w.length for a, b in zip(w.start, w.end, strict=True)) for t in (p.start, p.end)]
        s.on.draw_line(at(ends[0]), at(ends[1]), color=OLD_OR_NEW[p.state], width=6)


def doubt(folder: Path, x: Asked, floors: Mapping[str, tuple[Floor, Reading]], to: Path) -> None:
    """Each floor a doubt is about (one of the whole job: every floor), its places marked and numbered in their order; more floors than one stand under each other, each with its name."""
    of = [(name, _doubted(folder, x, name, *floors[name])) for name in x.storeys or dict.fromkeys(s for w, _ in x.on for s in w.both[0].model.storeys)]
    if len(of) == 1:
        of[0][1].save(to)
        return
    wide, high = max(s.on.rect.width for _, s in of), sum(s.on.rect.height + 2 * HEAD for _, s in of)
    page, y = pymupdf.open().new_page(width=wide, height=high), 0.0
    for name, s in of:
        page.insert_text((8, y + 1.5 * HEAD), name, fontname="hebo", fontsize=HEAD)
        y += 2 * HEAD
        page.insert_image(pymupdf.Rect(0, y, s.on.rect.width, y + s.on.rect.height), stream=s.on.get_pixmap(alpha=False).tobytes("png"))
        y += s.on.rect.height
    page.get_pixmap(alpha=False).save(to)


def only_rings(question: str, model: BimModel, name: str, wall: str, rings: bool = True) -> bool:
    """Whether the picture leaves a wall unmarked: where it is asked if the outside walls meet, only the rings show where, and beside them the walls that the
    question names: an inside wall that looks out of the house, or an outside wall that is no part of the way round (W1.505). With no ring to draw, as where
    the walls make two rings, every wall is marked."""
    if not rings or question not in ("no_ring", "ring_bodies") or not model.walls[wall].external:
        return False
    ring = model.body_ring(name) if model.is_closed(name) else None
    return not ring or wall not in ring[0].left_out


def _doubted(folder: Path, x: Asked, name: str, f: Floor, reading: Reading) -> Sheet:
    s = Sheet(folder / f.plan.file, f.plan.page - 1, f.box_mm)

    def at(p: Sequence[float]) -> pymupdf.Point:
        return s.at(p[0] * 1000 / reading.scale, -p[1] * 1000 / reading.scale)
    model = next(w.both[0].model for w, _ in x.on if name in w.both[0].model.storeys)
    _outline(s, model, name, reading.scale, fill=False)
    for place, spots in {k: [y for y in x.spots if y.place == k and y.storey == name] for k in x.places}.items():
        middles = []
        for i in dict.fromkeys(i for y in spots for i in y.about[0]):
            if r := model.rooms.get(i):
                s.shape([[at(p) for p in loop] for loop in r.points], ORANGE, 3, 0.3)
                middles.append(_middle(r, at))
            elif (w := model.walls.get(i)) and not only_rings(x.question, model, name, i, any(y.at for y in spots)):
                s.on.draw_line(at(w.start), at(w.end), color=ORANGE, width=7, stroke_opacity=0.7)
                middles.append((at(w.start) + at(w.end)) / 2)
            elif h := model.holes.get(i):
                s.shape([[at(p) for p in h.outline]], ORANGE, 3, 0.3)
                middles.append(at(h.outline[0]))
            elif (o := model.openings.get(i)) or i in model.lone_doors:
                middles.append(at(pl.middle(model, o) if o else model.lone_doors[i].middle))
                s.on.draw_circle(middles[-1], 34, color=ORANGE, width=4)
        for p in dict.fromkeys(p for y in spots for p in y.at):
            middles.append(at(p))
            s.on.draw_circle(middles[-1], 34, color=ORANGE, width=4)
        for m in middles:
            s.words(m + (0, 34), str(x.places.index(place) + 1), ORANGE, 24)
    return s


def _widest(loops: Sequence[Sequence[pymupdf.Point]], n: int = 24) -> tuple[pymupdf.Point, float]:
    """The point of a shape farthest from its edges, and how far; of some as far, the one nearest the middle. An L or a ring has its middle outside itself."""
    edges = [(a, b) for loop in loops for a, b in zip(loop, [*loop[1:], loop[0]], strict=True)]
    xs, ys = [p.x for p in loops[0]], [p.y for p in loops[0]]
    x0, y0, wide, high = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    middle, best = pymupdf.Point(x0 + wide / 2, y0 + high / 2), None
    for p in (pymupdf.Point(x0 + wide * i / n, y0 + high * k / n) for i in range(1, n) for k in range(1, n)):
        if sum((a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x for a, b in edges) % 2:
            far = min(_off(p, a, b) for a, b in edges)
            if best is None or (round(far), -abs(p - middle)) > best[0]:
                best = (round(far), -abs(p - middle)), p, far
    return (best[1], best[2]) if best else (middle, 0.0)


def _off(p: pymupdf.Point, a: pymupdf.Point, b: pymupdf.Point) -> float:
    along = b - a
    t = min(max(((p - a) * along) / (along * along or 1), 0), 1)
    return abs(p - a - along * t)


def _middle(r, at) -> pymupdf.Point:
    p = [at(q) for q in r.points[0]]
    return sum(p, pymupdf.Point(0, 0)) / len(p)
