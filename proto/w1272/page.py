"""Scratch (W1.285): the open questions of one job as a page a person answers on: one HTML file, its pictures inside it, no server, no outside link.

    python proto/w1272/page.py HOUSE.json OUT_DIR [ANSWERS.json]        # OUT_DIR/<job> questions.html

It holds the firm's drawing: made outside git, never published. The page works nothing out: which answer makes which other question needless is worked
out here, one answer at a time, and the page only skips. Design: architecture/design/questions.md, "The page".
"""
from __future__ import annotations

import base64
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import Basis
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import body_of
from bim.joblist import answers as an
from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist import places as pl
from bim.joblist import questions as qs
from proto.w1272 import house as hs

MM = 72 / 25.4
MARK, BLUE, RED = (0.93, 0.45, 0.0), (0.05, 0.3, 0.85), (0.85, 0.05, 0.1)
NEAR_M, LEAST_M, SMALL_M = 1.3, 5.0, 0.6   # round what is marked; the least a picture shows; what is smaller than this gets a ring round it
WIDE_PX, FLOOR_PX = 1100, 1100
TEMPLATE = Path(__file__).with_name("page.html")
NOT_KNOWN = "Nothing changes, and it stays open."
NO_PICTURE = ("status", "finish", "type")


@dataclass
class Shape:
    points: list                          # metres
    colour: tuple
    fill: bool = False
    closed: bool = True
    dashed: bool = False
    wide: float = 2.5


def shapes(w: an.Work, q: an.Question, s: an.Spot, storey: str) -> list[Shape]:
    """What to draw on the plan for one place. Two readings to choose between: the first in blue, the second in red."""
    out = []
    pick = {i: (BLUE if n == 0 else RED) for n, c in enumerate(s.choices) for i in w.held(s.storey, c.less)}
    for reading, h in enumerate(w.both):
        if reading and s.about[0] and q.id != "differ":
            continue                                          # the second reading's only where the first has none, or to compare
        colour = MARK if q.id != "differ" else (BLUE, RED)[reading]
        about = [i for i in s.about[reading] if _storey(h, i) == storey]
        if q.id == "differ" and not about and not s.about[0]:
            about = [e for x in (w.lines[n - 1] for n in s.lines[:1]) for e in x.elements if e in h.model.walls] if reading == 0 else _second_walls(w, s)
        doors = [i for i in about if i in h.model.openings]
        for i in about:
            if i in h.model.rooms and not doors:
                loops = h.model.rooms[i].points
                out += [Shape(list(p), colour, fill=q.id != "differ", dashed=bool(reading)) for p in loops]
                out += [Shape([e.start, e.end], RED, closed=False, dashed=True, wide=4) for loop in h.model.rooms[i].loops for e in loop if q.id in ("joined", "side") and e.kind in pl.BARE]
            elif i in h.model.walls:
                out.append(Shape(body_of(h.model.walls[i]), _other(pick, i, colour), fill=True, dashed=bool(reading) and q.id == "differ"))
        for d in (h.model.lone_doors[i] for i in about if i in h.model.lone_doors):
            out.append(Shape(list(d.shut), MARK, closed=False, wide=8))
        for i in doors:
            o, wall = h.model.openings[i], h.model.walls[h.model.openings[i].wall]
            u = tuple(c / wall.length for c in g.sub(wall.end, wall.start))
            n, half, off = (-u[1], u[0]), (o.width.number or 0.9) / 2, wall.thickness / 2 + 0.08
            mid = pl.middle(h.model, o)
            out.append(Shape([(mid[0] + u[0] * a * half + n[0] * b * off, mid[1] + u[1] * a * half + n[1] * b * off) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], MARK, fill=True))
    return out


def _other(pick: dict, i: str, colour: tuple) -> tuple:
    """A wall that one choice takes off is in the other choice's colour."""
    return {BLUE: RED, RED: BLUE}[pick[i]] if i in pick else colour


def _second_walls(w: an.Work, s: an.Spot) -> list[str]:
    x = w.lines[s.lines[0] - 1]
    return [e for y in li.lines(w.both[1], nrm.HOLES) if (y.storey, y.item, y.what) == (x.storey, x.item, x.what) for e in y.elements if e in w.both[1].model.walls]


def _storey(h, i: str) -> str | None:
    m = h.model
    return next((of[i].storey for of in (m.rooms, m.walls, m.openings, m.holes, m.lone_doors) if i in of), None)


def _small(marked: list[Shape]) -> tuple:
    """The middle of what is marked, when it is too small to be seen."""
    xs, ys = ([p[k] for s in marked for p in s.points] for k in (0, 1))
    return (((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2),) if marked and max(max(xs) - min(xs), max(ys) - min(ys)) < SMALL_M else ()


class Plans:
    """The storeys' plans, to cut pictures from."""

    def __init__(self, house: dict) -> None:
        self.house = house
        self.storeys = {s["name"]: s for s in house["storeys"]}
        self.pages = {n: hs.plan_page(house, s) for n, s in self.storeys.items()}

    def box(self, storey: str) -> pymupdf.Rect:
        return pymupdf.Rect(*(v * MM for v in self.storeys[storey]["box_mm"]))

    def at(self, storey: str, p) -> pymupdf.Point:
        k = 1000 / self.storeys[storey]["scale"] * MM
        return pymupdf.Point(p[0] * k, -p[1] * k)

    def picture(self, storey: str, marked: list[Shape], rings=(), whole: bool = False) -> tuple[str, list[float]]:
        """A picture as a data address, and where it lies on the storey's own, in shares of it."""
        box, metre = self.box(storey), 1000 / self.storeys[storey]["scale"] * MM
        pts = [self.at(storey, p) for s in marked for p in s.points] + [self.at(storey, p) for p in rings]
        clip = box
        if pts and not whole:
            x0, y0, x1, y1 = min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts)
            wide, high = max(x1 - x0 + 2 * NEAR_M * metre, LEAST_M * metre), max(y1 - y0 + 2 * NEAR_M * metre, LEAST_M * 0.75 * metre)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            clip = pymupdf.Rect(cx - wide / 2, cy - high / 2, cx + wide / 2, cy + high / 2) & (box + (-20, -20, 20, 20))
        k = (FLOOR_PX if whole else WIDE_PX) / max(clip.width, clip.height)
        doc = pymupdf.open()
        new = doc.new_page(width=clip.width * k, height=clip.height * k)
        new.insert_image(new.rect, stream=self.pages[storey].get_pixmap(matrix=pymupdf.Matrix(k, k), clip=clip).tobytes("png"))

        def to(p):
            return (self.at(storey, p) - clip.tl) * k
        for s in marked:
            draw = new.new_shape()
            line = [to(p) for p in s.points]
            draw.draw_polyline(line + line[:1] if s.closed else line)
            draw.finish(color=s.colour, fill=s.colour if s.fill else None, fill_opacity=0.25, width=s.wide * 1.6, dashes="[14 8] 0" if s.dashed else None)
            draw.commit()
        for p in rings:
            new.draw_circle(to(p), 0.35 * metre * k, color=RED, width=6)
        img = new.get_pixmap(alpha=False).tobytes("jpeg", jpg_quality=72)
        return "data:image/jpeg;base64," + base64.b64encode(img).decode(), [(clip.x0 - box.x0) / box.width, (clip.y0 - box.y0) / box.height, clip.width / box.width, clip.height / box.height]


def why(w: an.Work, q: an.Question, s: an.Spot) -> list[str]:
    """What the page says of the place, beside the picture."""
    if q.id.startswith(an.ASK):
        a = next(a for a in w.asks if an.ASK + str(a.number) == q.id)
        said = a.says[a.meanwhile]
        return [f"Until you answer, the list stands on: {said[0].lower() + said[1:]}."]
    out = []
    if q.id == "differ":
        two = li.keyed(li.lines(w.both[1], nrm.HOLES), lambda r: {b: a for b, a in zip(s.about[1], s.about[0], strict=False)}.get(r, f"other {r}"))
        for x in (w.lines[n - 1] for n in s.lines):
            if x.what != li.TOTAL and x.key in two:
                name = {li.FLOOR: "Floor", li.CEILING: "Ceiling", li.PERIMETER: "Skirting"}.get(x.item, x.item)
                out.append(f"{name}: the first says {x.quantity:.2f} {x.unit}, the second {two[x.key].quantity:.2f} {x.unit}.")
        return out
    for i in s.about[0]:
        if i in w.both[0].model.lone_doors:
            x = w.both[0].model.lone_doors[i]
            out.append(f"We list it as an inside door{f', tag {x.mark}' if x.mark else ', with no tag'}, about {x.width.number * 1000:.0f} mm wide as drawn.")
        if i in w.both[0].model.openings:
            line = next((x for x in w.lines if i in x.elements and x.unit == "nr"), None)
            o = w.both[0].model.openings[i]
            mark, sizes = o.mark, (o.width, *((o.leaf_size.width,) if o.leaf_size else ()))
            out.append(f"We list it as: {line.item.lower() if line else 'an open way'}{f', tag {mark}' if mark else ', with no tag'}{f', {line.what}' if line else ''}."
                       + (" Its size is not sure either." if any(v.basis is Basis.ASSUMED for v in sizes) else ""))
    facts = " ".join(x for x in re.split(r"(?<=[.?]) +(?=[A-Z])", s.text.removeprefix("Our second reading only: ")) if not x.endswith("?"))
    return [*out, facts[0].upper() + facts[1:]] if facts and s.text != q.text else out


def rooms(w: an.Work, s: an.Spot, storey: str) -> str:
    """The rooms it is in, by name."""
    n = 0 if s.about[0] else 1
    h = w.both[n]
    names = [li.called(h, h.model.rooms[i]).split(" (")[0] for i in s.about[n] if i in h.model.rooms and h.model.rooms[i].storey == storey]
    return ", ".join(dict.fromkeys(names)) if len(names) < 6 else ""


_STATE: dict = {}


def _start(path: str, said: dict, m2: dict) -> None:
    house = json.loads(Path(path).read_text(encoding="utf-8"))
    _STATE.update(pair=hs.pair(house), asks=hs.questions(house, {}), looks=hs.looks(house), said=said, m2=m2)


def _open_after(more: tuple[str, str]) -> set[str]:
    now = an.work(_STATE["pair"], _STATE["asks"], _STATE["looks"], _STATE["said"] | dict([more]), _STATE["m2"])
    return {s.place for q in now.open for s in q.spots}


def needless(path: Path, w: an.Work) -> dict[str, dict[str, list[str]]]:
    """For each place and choice: the other places that this one answer leaves with nothing to ask."""
    here = {s.place for q in w.open for s in q.spots}
    tries = [(s.place, c.key) for q in w.open for s in q.spots for c in s.choices]
    with ProcessPoolExecutor(3, initializer=_start, initargs=(str(path), dict(w.said), dict(w.m2))) as pool:
        after = list(pool.map(_open_after, tries, chunksize=4))
    out: dict[str, dict[str, list[str]]] = {}
    for (place, key), left in zip(tries, after, strict=True):
        if gone := sorted(here - left - {place}):
            out.setdefault(place, {})[key] = gone
    return out


def data(path: Path, answers: Path | None) -> dict:
    house = json.loads(path.read_text(encoding="utf-8"))
    given, dates = hs.given(answers, house)
    _, steps = an.play(hs.pair(house), hs.questions(house, {}), hs.looks(house), given)
    w, plans = steps[-1].work if steps else _, Plans(house)
    before = [{"question": a.question, "spots": dict(a.spots), "seconds": a.seconds, "date": dates.get(a.question)}
              | ({"m2": dict(a.m2)} if a.m2 else {}) for a in given]
    gone, out = needless(path, w), []
    for q in w.open:
        places = []
        for s in q.spots:
            ask = q.id.startswith(an.ASK)
            pictures, ringed = [], False
            for st in (() if q.id in NO_PICTURE else plans.storeys if ask else (s.storey,)):
                marked = shapes(w, q, s, st)
                rings = s.at or _small(marked)
                if marked or rings:
                    img, where = plans.picture(st, marked, rings)
                    ringed |= bool(rings)
                    pictures.append({"img": img, "storey": st, "where": where, "rooms": rooms(w, s, st)})
            colours = iter((", in blue", ", in red"))
            places.append({"place": s.place, "why": ["The red ring shows where."] * ringed + why(w, q, s), "pictures": pictures, "lines": len(s.lines), "moves": len(s.moves), "choices": [
                {"key": c.key, "words": c.words + (next(colours) if c.less else ""), "then": NOT_KNOWN if c is qs.DONT_KNOW else "The list is worked out again with it." if ask else qs.THEN[c.does], "one": c.does not in (qs.SETTLES, qs.KEPT), "gone": gone.get(s.place, {}).get(c.key, [])} for c in (*s.choices, qs.DONT_KNOW)]})
        out.append({"id": q.id, "who": q.who, "text": q.text, "lines": len(q.lines), "moves": bool(q.order[0]), "places": places})
    return {"job": house["job"], "before": before, "questions": out, "floors": {st: plans.picture(st, [], whole=True)[0] for st in plans.storeys}}


def main(path: Path, out: Path, answers: Path | None = None) -> None:
    got = data(path, answers)
    out.mkdir(parents=True, exist_ok=True)
    to = out / f"{got['job']} questions.html"
    to.write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(got).replace("</", "<\\/")), encoding="utf-8")
    print(to, f"{to.stat().st_size / 1e6:.1f} MB,", len(got["questions"]), "questions in", sum(len(q["places"]) for q in got["questions"]), "places")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
