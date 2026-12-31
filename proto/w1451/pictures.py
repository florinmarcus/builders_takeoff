"""The one picture of each gate's question (design: architecture/design/run.md, "What each gate shows and takes"). Drawn over the sheet; nothing is measured from it."""
from __future__ import annotations

import math
import re
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

import pymupdf

from bim.joblist import held
from bim.joblist.floor_said import place_of
from bim.joblist.held import Reading
from bim.reader.job import scale_check as finder
from bim.reader.job.level_finders.runs import ACROSS
from bim.reader.job.level_sheet import read_level_sheet
from bim.run.gates import Floor, Page
from bim.run.job import Found, as_it_was, named
from bim.run.marks import HOLE, SPOT, TAKEN, WALL, Mark, saved

PT = 72 / 25.4
RED, BLUE, GREEN, ORANGE, GREY = (0.85, 0.1, 0.1), (0.1, 0.25, 0.75), (0.1, 0.6, 0.25), (0.95, 0.5, 0.0), (0.35, 0.35, 0.4)
INK, PURPLE = (0.1, 0.1, 0.3), (0.5, 0.15, 0.6)           # PURPLE: what is taken off, and nothing else
BROWN = (0.5, 0.3, 0.05)                  # the scale: a printed size beside ours, and what we say of it
GAP = 30                                  # points between the clean picture and the marked one
SIDE = 1400                               # points: the longest side of a plan's picture
PAGE, FINE, LABEL = 2800, 10, 50          # one page of gate 1 by itself: its longest side; a line each so many mm of paper, and a number
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+|[^\W_]")            # of a file name: "FirstFloor_02" holds three
PROVED = re.compile(r"\bby (\d+ printed dimensions(?: alone)?)")            # in the scale finder's words: a scale that printed dimensions prove
OFF = re.compile(r"the sheet prints 1:.+? (\d+ printed \w+) say 1:[\d.]+, so we measure at 1:\d+(?:\.\d+)?", re.IGNORECASE)            # the same: they prove another scale than the sheet prints
WIDE, HEAD, MARGIN = 420, 22, 24          # one page on the picture of all of them, points
MOST_PX = 6000
MOST_TILES = 9                            # pages on the picture of what the job is; the question names them all


class Sheet:
    """A plan's box as a picture to draw on, in paper mm of the sheet as it is shown."""

    def __init__(self, pdf: Path, page: int, box: Sequence[float], side: float = SIDE) -> None:
        self.box, (x0, y0, x1, y1) = box, [v * PT for v in box]
        self.zoom = side / max(x1 - x0, y1 - y0)
        with pymupdf.open(pdf) as doc:
            here = pymupdf.Rect(x0, y0, x1, y1) & doc[page].rect                             # a box may go past the edge of the page
            pix = doc[page].get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), clip=here)
            turn = doc[page].rotation_matrix
            self.printed = [pymupdf.Rect(self.at(r.x0 / PT, r.y0 / PT), self.at(r.x1 / PT, r.y1 / PT)) for w in doc[page].get_text("words") if (r := pymupdf.Rect(w[:4]) * turn).intersects(here)]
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

    def clear(self, p: pymupdf.Point, size: float) -> pymupdf.Point:
        """The nearest point below, above or beside this one where a number of this size covers no printed word; the point itself, where there is none."""
        def is_free(q: pymupdf.Point) -> bool:
            return not any(r.intersects(pymupdf.Rect(q.x - size, q.y - size, q.x + size, q.y + size)) for r in self.printed)
        return next((q for far in range(0, 5) for x, y in ((0, 1), (0, -1), (1, 0), (-1, 0)) if is_free(q := p + (x * far * size, y * far * size))), p)

    def lines(self, text: str, size: float = 20) -> list[str]:
        """The words in lines that this picture is wide enough for."""
        out: list[str] = []
        for word in text.split():
            if out and pymupdf.get_text_length(f"{out[-1]} {word}", "hebo", size) + 12 <= self.on.rect.width:
                out[-1] += f" {word}"
            else:
                out.append(word)
        return out

    def letter(self, loops: Sequence[Sequence[pymupdf.Point]], text: str) -> None:
        """Large, where the space is widest, and seen through: it marks the whole space, and what is printed under it can still be read."""
        p, room = _widest(loops)
        size = min(max(1.5 * room, 30), 170) / (1 if len(text) == 1 else 1.6)
        self.on.insert_text(p + (-pymupdf.get_text_length(text, "hebo", size) / 2, size * 0.36), text, fontname="hebo", fontsize=size, color=INK, fill_opacity=0.4)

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
        old.unlink()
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
            page.insert_text((left, top - 8), f"{_middle_out(named(p), 60)}{f': {note}' if note else ''}", fontname="hebo", fontsize=13, color=BLUE if note else INK)
            for b in ([v * z for v in b] for s in x.because if s.page == p for b in s.boxes):
                page.draw_rect(pymupdf.Rect(left + b[0] - 4, top + b[1] - 2, left + b[2] + 4, top + b[3] + 2) & here, color=RED, width=2.5)
    zoom = min(2.0, MOST_PX / max(page.rect.width, page.rect.height))
    page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(to)


def _middle_out(name: str, most: int) -> str:
    return name if len(name) <= most else f"{name[:most // 2 - 2]}...{name[-(most // 2 - 1):]}"


def _short(before: str, name: str, after: str, names: Collection[str]) -> str:
    """A long file name, cut so that it stays over its own page. The words that all of the job's files (`names`) hold go first and together, then those that most of them hold: what is left tells two sheets apart.
    No word goes that would leave only what another file's name holds too."""
    def fits(x: str) -> bool:
        return pymupdf.get_text_length(before + x + after, "hebo", 9) <= WIDE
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
    off = OFF.search(how)
    none = {"printed_m": None, "measured_m": None, "line_mm": None, **({"scale_off": f"{off[0][0].upper()}{off[0][1:]}."} if off else {})}
    if not (by := off or PROVED.search(how)):
        return {**none, "scale_check": "No printed size checks this scale."}
    near = finder._cut_to(read_level_sheet(plan, 0, None, None, ""), tuple(box))
    marks = [(m.metres, axis, m) for of in finder._lengths(near) for axis, m in of if finder._fits(m, [scale])]
    if not marks:
        return {**none, "scale_check": f"The scale fits {by[1]}, but none of them can be marked here."}
    _, axis, m = max(marks, key=lambda x: x[:2])
    side = m.text.centre[1 - axis]
    line = [[m.lo, side], [m.hi, side]] if axis == ACROSS else [[side, m.lo], [side, m.hi]]
    return {**none, "printed_m": m.metres, "measured_m": round((m.hi - m.lo) * scale / 1000, 3), "line_mm": line, "scale_check": f"The scale fits {by[1]}; the longest we could read is marked."}


def floor(plan: Path, f: Floor, reading: Reading | None, seen: Mapping, to: Path) -> None:
    """The plan as printed, and beside it the same with the outline over it, the stairs that come off, and the longest printed size beside what we measure. No reading: the plan alone, for its scale."""
    s = Sheet(plan, 0, f.box_mm)
    if not reading:
        s.save(to)
        return
    top = s.at(*f.box_mm[:2])
    lines = s.lines(seen.get("scale_off", ""))
    _outline(s, held.hold([reading]).model, f.name, reading.scale, letters={x["space"]: x["letter"] for x in seen.get("spaces", ())})
    for x in seen.get("stairs_off", ()):
        _shade(s, x, reading.scale, f"stair, {x['m2']:.2f} m2 taken off")
    for n, line in enumerate(lines):
        s.words(top + (0, n * 32), line, BROWN)
    if seen.get("line_mm"):
        a, b = (s.at(*p) for p in seen["line_mm"])
        # the printed number itself must stay in sight: the line lets it through, and our words stand below
        s.on.draw_line(a, b, color=BROWN, width=5, stroke_opacity=0.35)
        s.words((a + b) / 2 + (0, 48), f"printed {seen['printed_m']:.3f} m, we measure {seen['measured_m']:.3f} m", BROWN)
    else:
        s.words(top + (0, len(lines) * 32), seen["scale_check"], BROWN)
    grey = [(GREY, "grey: not counted")] if seen.get("not_counted") else []
    off = [(PURPLE, "purple: a stair, taken off")] if seen.get("stairs_off") else []
    _beside([(f.name, Sheet(plan, 0, f.box_mm), s)], to, [(GREEN, "green: counted as floor"), *grey, *off, (BLUE, "blue line: the middle of the outside walls"), (RED, "red line: the middle of the inside walls, over the doors too"),
                                                              *([(BROWN, "brown: the longest printed size we could read, beside what we measure for it")] if seen.get("line_mm") else [])])


def _beside(rows: Sequence[tuple[str, Sheet, Sheet]], to: Path, key: Sequence[tuple[tuple, str]] = ()) -> None:
    """The clean piece of the sheet and the same piece marked, side by side, a row for each floor, with its name. `key`: what each colour says, under them."""
    named_, below = 2 * HEAD, 1.6 * HEAD * len(key) + (HEAD if key else 0)
    page = pymupdf.open().new_page(width=max(2 * s.on.rect.width for _, s, _ in rows) + GAP, height=sum(s.on.rect.height + named_ + 2 * HEAD for _, s, _ in rows) + below)
    y = 0.0
    for name, *pair in rows:
        page.insert_text((8, y + 1.5 * HEAD), name, fontname="hebo", fontsize=HEAD)
        y += named_
        for n, (s, says) in enumerate(zip(pair, ("the sheet as printed", "the same piece, with our marks"), strict=True)):
            x = n * (s.on.rect.width + GAP)
            page.insert_text((x + 8, y + 1.4 * HEAD), says, fontname="helv", fontsize=HEAD, color=INK)
            here = pymupdf.Rect(x, y + 2 * HEAD, x + s.on.rect.width, y + 2 * HEAD + s.on.rect.height)
            page.insert_image(here, stream=s.on.get_pixmap(alpha=False).tobytes("png"))
            page.draw_rect(here, color=GREY, width=1)
        y += pair[0].on.rect.height + 2 * HEAD
    for n, (colour, says) in enumerate(key):
        at = pymupdf.Point(rows[0][1].on.rect.width + GAP + 8, y + (n + 1) * 1.6 * HEAD)
        page.draw_rect(pymupdf.Rect(at.x, at.y - 0.75 * HEAD, at.x + 1.6 * HEAD, at.y), color=colour, fill=colour, fill_opacity=0.5)
        page.insert_text(at + (2.2 * HEAD, 0), says, fontname="helv", fontsize=HEAD, color=INK)
    page.get_pixmap(alpha=False).save(to)


def _outline(s: Sheet, model, storey: str, scale: float, letters: Mapping[str, str] | None = None) -> None:
    """`letters`: by place, of each space a person may say more of."""
    def at(p: Sequence[float]) -> pymupdf.Point:
        return s.at(p[0] * 1000 / scale, -p[1] * 1000 / scale)
    for r in (r for r in model.rooms.values() if r.storey == storey):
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
        s.on.draw_line(at(w.start), at(w.end), color=BLUE if w.external else RED, width=3, stroke_opacity=0.8)


def doubt(folder: Path, of: Sequence[Mark], floors: Mapping[str, tuple[Floor, Reading]], to: Path) -> None:
    """The marks of a question, each with its number, beside the clean sheet; floor under floor where they stand on more than one. Nothing else is coloured, and nothing is worked out here."""
    rows = []
    for name in dict.fromkeys(m.floor for m in of):
        f, reading = floors[name]
        clean, s = (Sheet(folder / f.plan.file, f.plan.page - 1, f.box_mm) for _ in range(2))
        here = [m for m in of if m.floor == name]
        for m in here:
            for x in saved(m.shapes):
                _shade(s, x, reading.scale, f"{x['m2']:.2f} m2 taken off" if "m2" in x else "")
        for m in here:                                        # the numbers last: no colour lies over one
            if m.shapes:
                s.words(s.clear(_label(s, saved(m.shapes)[0], reading.scale), 26), str(m.number), ORANGE, 26)
            else:
                s.words(s.at(*f.box_mm[:2]), f"{m.number}: this whole floor", ORANGE, 26)
        rows.append((name, clean, s))
    what = {x.what for m in of for x in m.shapes}
    _beside(rows, to, [*([(ORANGE, "orange: what this question is about, by its number")] if what - {TAKEN} else []), *([(PURPLE, "purple: a stair, taken off")] if TAKEN in what else [])])


def _on(s: Sheet, scale: float):
    return lambda p: s.at(p[0] * 1000 / scale, -p[1] * 1000 / scale)


def _shade(s: Sheet, x: Mapping, scale: float, words: str) -> None:
    """One shape of a mark, as the question's file has it."""
    at = _on(s, scale)
    if x["what"] == WALL:
        a, b = map(at, x["line"])
        s.on.draw_line(a, b, color=ORANGE, width=max(x.get("thick", 0) * 1000 / scale * PT * s.zoom, 6), stroke_opacity=0.55)
    elif x["what"] == SPOT:
        s.on.draw_circle(at(x["at"]), 34, color=ORANGE, width=4)
    else:
        loops = [[at(p) for p in loop] for loop in x["loops"]]
        s.shape(loops, PURPLE if x["what"] == TAKEN else ORANGE, 3, 0.45 if x["what"] in (TAKEN, HOLE) else 0.3)
        if words:
            low = max(loops[0], key=lambda p: p.y)
            s.words(pymupdf.Point(sum(p.x for p in loops[0]) / len(loops[0]), low.y + 22), words, PURPLE, 18)


def _label(s: Sheet, x: Mapping, scale: float) -> pymupdf.Point:
    """Where a number stands: in the widest part of what it marks, or beside a door or a wall."""
    at = _on(s, scale)
    if "loops" in x:
        return _widest([[at(p) for p in loop] for loop in x["loops"]])[0]
    return at(x["at"]) + (0, 54) if "at" in x else (at(x["line"][0]) + at(x["line"][1])) / 2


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
