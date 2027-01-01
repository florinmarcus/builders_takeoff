"""A count, no product code (W1.564, issue 581): where the ring of a floor's outside walls stands open, which drawn lines would close it, and what stands there on the sheet?
Code finds the lines and gives each an id; a person who may open the drawings says by id what it is. Design: architecture/design/evals.md, "Lines that would close a ring".

    uv run --group bim python -m evals.single_lines P-036=RUN ... --out FOLDER        # finds them: rows.json, say.json and a picture of each open floor
    uv run --group bim python -m evals.single_lines --said FOLDER                     # counts them, once say.json is filled in

RUN: a run that is done, as `proto/w1451/run.py` or `evals.replay` leaves it; it is only read, and no AI is asked. What is printed holds ids, floors and counts: no size,
no name, no place. The files under --out hold the layout of real drawings: outside every checkout."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING

from evals.replay import saved_floors, slug

if TYPE_CHECKING:
    from bim.bimmodel.elements import Line, Pt

ROUND = ("Outside wall, length round the outside", "Wall shared with a neighbour, length round the outside")
TOUCH_M = 0.05                            # an end is loose where no other outside wall comes this near to it: the touch of `body_ring`
MEETS_M = 0.10                            # a line starts at a wall's end where it comes this near to it, and at another line too
ITS_OWN_M = 0.02                          # a line no further from a held wall is that wall's own
GAP_M, LEAST_M = 0.15, 0.30               # pieces in one line with no more between them are one line, as of a dashed one; a shorter one is none
LINES = 3                                 # so many lines at most close one gap: a straight join, a corner, a bay
DETOUR = 2.5                              # and together they are no longer than so many times the straight way
BESIDE_M, FACE_M = 0.12, 0.60             # another line this near beside it: glass or a frame; further, and no more than this: it may be a wall's other face
SAYS = ("outside wall", "glass wall", "wall with both faces drawn", "edge of a floor with no wall", "terrace, rail or canopy", "another house", "none of these", "can not tell")
WALLS = SAYS[:3]


@dataclass(frozen=True)
class Stroke:
    """One straight line of the sheet, its pieces put together. `drawn`: the share of it that is ink; `mass`: it is the edge of a filled shape."""
    a: Pt
    b: Pt
    drawn: float = 1.0
    mass: bool = False


@dataclass(frozen=True)
class Found:
    """One line that would close a part of a gap, from where to where along it, and what stands beside it."""
    id: str
    a: Pt
    b: Pt
    beside: str                           # "one line", "lines close beside it", "another line as a wall's other face"
    mass: bool
    dashed: bool


@dataclass
class Floor:
    house: str
    number: int
    ring: str = ""                        # "open" or "closed"; else why it is not counted
    ends: list[Pt] = field(default_factory=list)
    alone: list[tuple[str, Pt]] = field(default_factory=list)             # those of them that no drawn line joins to another, each with an id
    gaps: list[list[Found]] = field(default_factory=list)                 # each gap that lines would close
    names_outside: int | None = None      # of a closed ring: room names printed outside it; None: not checked
    why: str = ""                         # of an open ring: why the walls make none, in the words of the rule that closes a floor by their bodies
    no_lines: bool = False                # the sheet holds no drawn line (a picture): none could be looked for

    @property
    def would_close(self) -> bool:
        return bool(self.ends) and 2 * len(self.gaps) == len(self.ends)


# ---- lines ----------------------------------------------------------------------------------------------------------------------------------------

def strokes(pieces: Iterable[tuple[Pt, Pt, bool]]) -> list[Stroke]:
    """Pieces that lie in one line with no more than `GAP_M` between them, as one line."""
    from bim.reader.job.plan_lines import across, along, unit, way
    by: dict[float, list[tuple[float, float, float, bool]]] = {}
    for a, b, mass in pieces:
        if math.dist(a, b) < 0.02:
            continue
        angle = round(way(a, b) * 2) / 2 % 180
        u = unit(angle)
        lo, hi = sorted((along(u, a), along(u, b)))
        by.setdefault(angle, []).append(((across(u, a) + across(u, b)) / 2, lo, hi, mass))
    out = []
    for angle, of in by.items():
        of.sort()
        groups: list[list] = []
        for x in of:
            if groups and x[0] - groups[-1][-1][0] <= 0.01 and x[0] - groups[-1][0][0] <= 0.03:
                groups[-1].append(x)
            else:
                groups.append([x])
        u = unit(angle)
        for g in groups:
            off = sum(x[0] for x in g) / len(g)
            runs: list[list] = []                             # from, to, ink, the edge of a mass
            for _, lo, hi, mass in sorted(g, key=lambda x: x[1]):
                if runs and lo - runs[-1][1] <= GAP_M:
                    r = runs[-1]
                    r[2] += max(hi - max(lo, r[1]), 0.0)
                    r[1], r[3] = max(r[1], hi), r[3] or mass
                else:
                    runs.append([lo, hi, hi - lo, mass])
            out += [Stroke(*((u[0] * t - u[1] * off, u[1] * t + u[0] * off) for t in (lo, hi)), ink / (hi - lo), mass) for lo, hi, ink, mass in runs if hi - lo >= LEAST_M]
    return out


def beside(a: Pt, b: Pt, every: Sequence[Stroke]) -> str:
    """What runs along this stretch: nothing, lines close beside it, or one as far off as a wall's other face. The nearer says it where both do, if no face is there."""
    from bim.reader.job.plan_lines import across, along, apart, unit, way
    u, near, face = unit(way(a, b)), False, False
    lo, hi = sorted((along(u, a), along(u, b)))
    for s in every:
        if apart(way(s.a, s.b), way(a, b)) > 2:
            continue
        x, y = sorted((along(u, s.a), along(u, s.b)))
        off = abs((across(u, s.a) + across(u, s.b)) / 2 - (across(u, a) + across(u, b)) / 2)
        if min(hi, y) - max(lo, x) >= (hi - lo) / 2:
            near, face = near or 0.01 < off < BESIDE_M, face or BESIDE_M <= off <= FACE_M
    return "another line as a wall's other face" if face else "lines close beside it" if near else "one line"


# ---- the ring -------------------------------------------------------------------------------------------------------------------------------------

def body(w: dict) -> list[Pt]:
    (a, b), (c, d) = (tuple(map(tuple, f)) for f in w["faces"])
    return [a, b, d, c] if math.dist(a, c) + math.dist(b, d) <= math.dist(a, d) + math.dist(b, c) else [a, b, c, d]


def caps(w: dict) -> list[Line]:
    """Its two ends, each across the wall."""
    a, b, c, d = body(w)
    return [(a, d), (b, c)]


def far(line: Line, shape: Sequence[Pt]) -> float:
    from bim.bimmodel import geometry as g
    if any(g.point_in(p, [list(shape)]) for p in (*line, g.midpoint(*line))):
        return 0.0
    return min(g.segment_distance(line, (p, shape[(n + 1) % len(shape)])) for n, p in enumerate(shape))


def loose(outside: Sequence[dict]) -> list[Line]:
    """The ends of outside walls that touch no other outside wall."""
    return [cap for n, w in enumerate(outside) for cap in caps(w) if all(far(cap, body(o)) > TOUCH_M for m, o in enumerate(outside) if m != n)]


def _corner(s: Stroke, t: Stroke) -> Pt | None:
    from bim.bimmodel import geometry as g
    if g.angle_between_deg((s.a, s.b), (t.a, t.b)) < 10:
        return None
    d, e = g.sub(s.b, s.a), g.sub(t.b, t.a)
    k = g.cross(g.sub(t.a, s.a), e) / g.cross(d, e)
    return s.a[0] + d[0] * k, s.a[1] + d[1] * k


def _covers(s: Stroke, a: Pt, b: Pt) -> bool:
    from bim.bimmodel import geometry as g
    return max(g.distance_to_segment(p, (s.a, s.b)) for p in (a, b)) <= MEETS_M + 1e-6


def ways(one: Line, two: Line, every: Sequence[Stroke], at: dict[Line, list[int]], next_to: dict[int, set[int]], walls: Sequence[Sequence[Pt]]) -> tuple[float, list[Line]] | None:
    """The shortest way from one loose end to another along drawn lines: how long, and its stretches."""
    from bim.bimmodel import geometry as g
    a, b = g.midpoint(*one), g.midpoint(*two)
    most, best = DETOUR * math.dist(a, b), None
    first, last = at[one], set(at[two])
    chains = [(i,) for i in first if i in last]
    chains += [(i, j) for i in first for j in next_to[i] & last if i != j]
    chains += [(i, m, j) for i in first for j in last if i != j for m in next_to[i] & next_to[j] if m not in (i, j)] if LINES > 2 else []
    for chain in chains:
        of = [every[i] for i in chain]
        corners = [_corner(s, t) for s, t in zip(of, of[1:], strict=False)]
        if None in corners:
            continue
        points = [_on(of[0], a), *corners, _on(of[-1], b)]
        parts = list(zip(points, points[1:], strict=False))
        long = sum(math.dist(*x) for x in parts)
        if long > most or best and long >= best[0] - 1e-6 or min(math.dist(*x) for x in parts) < 0.05:
            continue
        if all(_covers(s, *x) for s, x in zip(of, parts, strict=True)) and not any(_in_a_wall(x, walls) for x in parts):
            best = long, parts
    return best


def _on(s: Stroke, p: Pt) -> Pt:
    """The place on a line nearest to another."""
    d = (s.b[0] - s.a[0], s.b[1] - s.a[1])
    t = max(0.0, min(1.0, ((p[0] - s.a[0]) * d[0] + (p[1] - s.a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)))
    return s.a[0] + d[0] * t, s.a[1] + d[1] * t


def _in_a_wall(x: Line, walls: Sequence[Sequence[Pt]]) -> bool:
    """Whether a good part of a stretch runs inside a wall that is held, or along its face: then it is that wall's own line."""
    at = [(x[0][0] + (x[1][0] - x[0][0]) * k / 10, x[0][1] + (x[1][1] - x[0][1]) * k / 10) for k in range(1, 10)]
    return sum(any(far((p, p), w) <= ITS_OWN_M for w in walls) for p in at) > 3


def closing(walls: Sequence[dict], every: Sequence[Stroke]) -> tuple[list[Line], list[list[Line]], list[Line]]:
    """The loose ends; those that no line joins; and for each pair of them that drawn lines would join the stretches of those lines; the shortest way first, each end once. Ends, stretches, ends alone."""
    from bim.bimmodel import geometry as g
    ends = loose([w for w in walls if w["external"]])
    at = {e: [n for n, s in enumerate(every) if g.segment_distance(e, (s.a, s.b)) <= MEETS_M + 1e-6] for e in ends}
    starts = {n for of in at.values() for n in of}
    next_to = {n: {m for m, t in enumerate(every) if m != n and g.segment_distance((every[n].a, every[n].b), (t.a, t.b)) <= TOUCH_M} for n in starts}
    bodies = [body(w) for w in walls]
    found = sorted(((way_, x, y) for x, y in combinations(range(len(ends)), 2) if (way_ := ways(ends[x], ends[y], every, at, next_to, bodies))), key=lambda f: (f[0][0], f[1:]))
    used: set[int] = set()
    out = []
    for (_, parts), x, y in found:
        if not {x, y} & used:
            used |= {x, y}
            out.append(parts)
    return ends, out, [e for n, e in enumerate(ends) if n not in used]


# ---- one floor of a run ----------------------------------------------------------------------------------------------------------------------------

def sheet_lines(pdf: Path, box: Sequence[float], scale: float) -> list[tuple[Pt, Pt, bool]]:
    """Each line that the page draws in the plan's box, and whether it is the edge of a filled shape. Metres, y up."""
    import pymupdf

    from bim.reader.floor.texts import displayed
    from bim.reader.job.plan_lines import inside
    from bim.reader.sheet_vectors import read_vectors
    vec, k = read_vectors(pdf, 0), scale / 1000
    with pymupdf.open(pdf) as doc:
        show = displayed(doc[0])
        edges = [(s.a, s.b, False) for s in vec.segments] + [(p, q, o.fill is not None) for o in vec.outlines for p, q in zip(o.corners, (*o.corners[1:], o.corners[0]), strict=True)]
        return [((x[0][0] * k, -x[0][1] * k), (x[1][0] * k, -x[1][1] * k), mass) for a, b, mass in edges if (x := inside(show(a), show(b), box))]


def why_open(walls: Sequence[dict]) -> str:
    """Why the product's own rule makes no ring of these walls, with no wall's id and no size."""
    from bim.bimmodel import Basis, Source, Wall
    from bim.bimmodel import geometry as g
    from bim.bimmodel.body_ring import body_ring
    of = [Wall(f"W{n}", "", tuple(w["start"]), tuple(w["end"]), g.distance_to_line(tuple(w["faces"][0][0]), tuple(map(tuple, w["faces"][1]))), w["external"], Source("list", 1, "saved"), Basis.SCALED, None,
               face_a=tuple(map(tuple, w["faces"][0])), face_b=tuple(map(tuple, w["faces"][1]))) for n, w in enumerate(walls, 1)]
    got = body_ring([w for w in of if w.external], [w for w in of if not w.external])
    if not isinstance(got, str):
        return "they do make one now: an answer or an older rule left it open"
    return re.sub(r"^they shut two spaces.*", "they shut two spaces", re.sub(r"\bW\d+\b", "a wall", got))


def look(house: str, number: int, run: Path, name: str, out: Path) -> Floor:
    from bim.bimmodel import geometry as g
    floor, at = Floor(house, number), saved_floors(run).get(slug(name))
    lists = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((run / "list").rglob("list.json"))]
    got = next((x for x in lists if any(w["storey"] == name for w in x["walls"].values())), None)
    if at is None or not (at / "plan.pdf").exists() or got is None:
        floor.ring = "not counted: no wall of it is on a list" if got is None else "not counted: no reading of it stands in the run"
        return floor
    told = {i for d in got.get("doubts", []) if d["kind"] == "faces_out" and not d["settled"] for i in d["names"]}
    walls = [{**w, "id": i, "told": i in told} for i, w in got["walls"].items() if w["storey"] == name]
    cfg, scale = json.loads((at / "config.json").read_text(encoding="utf-8")), json.loads((at / "steps.json").read_text(encoding="utf-8"))["scale"]
    if any((x["storey"], x["item"]) in ((name, r) for r in ROUND) for x in got["lines"]):
        floor.ring = "closed"
        if way := got.get("around", {}).get(name):
            ring = [tuple(a) for _, a, _ in way["outside"]]
            read = next((p for p in (at / "run" / "again" / "glass", at / "run" / "again", at / "run") if (p / "answers.json").exists()), None)
            names = json.loads((read / "answers.json").read_text(encoding="utf-8")).get("names_read") if read else None
            if names:                     # no name read is no check either
                places = [(n["at"][0] * scale / 1000, -n["at"][1] * scale / 1000) for n in names]
                floor.names_outside = sum(not g.point_in(p, [ring]) for p in places)
        return floor
    floor.ring = "open"
    every = strokes(sheet_lines(at / "plan.pdf", cfg["plan_box_mm"], scale))
    floor.no_lines, floor.why = not every, why_open(walls)
    ends, gaps, alone = closing(walls, every)
    floor.ends, n = [g.midpoint(*e) for e in ends], 0
    floor.alone = [(f"{house}/{number}/E{k}", g.midpoint(*e)) for k, e in enumerate(alone, 1)]
    for parts in gaps:
        of = []
        for a, b in parts:
            n += 1
            on = [s for s in every if _covers(s, a, b)]
            of.append(Found(f"{house}/{number}/L{n}", a, b, beside(a, b, every), any(s.mass for s in on), all(s.drawn < 0.8 for s in on)))
        floor.gaps.append(of)
    picture(at / "plan.pdf", cfg["plan_box_mm"], scale, walls, floor, out / f"{house} floor {number}.png")
    return floor


def picture(pdf: Path, box: Sequence[float], scale: float, walls: Sequence[dict], floor: Floor, to: Path) -> None:
    """The plan as it is drawn, the outside walls held in blue, each loose end ringed, with an id where no line joins it, and each line that would close a gap in red with its id.
    The inside walls held in green with their ids; in violet those that the draft says already may be outside walls."""
    import pymupdf
    mm, zoom = 72 / 25.4, min(4.0, 2600 / max((box[2] - box[0]) * 72 / 25.4, (box[3] - box[1]) * 72 / 25.4))

    def at(p: Pt) -> pymupdf.Point:
        return pymupdf.Point((p[0] * 1000 / scale - box[0]) * mm * zoom, (-p[1] * 1000 / scale - box[1]) * mm * zoom)
    with pymupdf.open(pdf) as doc, pymupdf.open() as new:
        clip = pymupdf.Rect(*(v * mm for v in box))
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip)
        page = new.new_page(width=pix.width, height=pix.height)
        page.insert_image(page.rect, pixmap=pix)
        for w in (w for w in walls if w["external"]):
            page.draw_polyline([*map(at, body(w)), at(body(w)[0])], color=(0, 0.3, 1), width=2)
        for w in (w for w in walls if not w["external"]):
            colour = (0.6, 0, 0.7) if w["told"] else (0, 0.55, 0.2)
            page.draw_polyline([*map(at, body(w)), at(body(w)[0])], color=colour, width=2)
            (x0, y0), (x1, y1) = w["start"], w["end"]
            page.insert_text(at(((x0 + x1) / 2, (y0 + y1) / 2)) + (4, -4), w["id"], fontsize=18, color=colour)
        for e in floor.ends:
            page.draw_circle(at(e), 14, color=(1, 0.5, 0), width=3)
        for i, e in floor.alone:
            page.insert_text(at(e) + (16, 8), i.rpartition("/")[2], fontsize=26, color=(0.85, 0.35, 0))
        for x in (x for of in floor.gaps for x in of):
            page.draw_line(at(x.a), at(x.b), color=(1, 0, 0), width=5, stroke_opacity=0.6)
            page.insert_text(at(((x.a[0] + x.b[0]) / 2, (x.a[1] + x.b[1]) / 2)) + (6, -6), x.id.rpartition("/")[2], fontsize=26, color=(1, 0, 0))
        page.get_pixmap().save(to)


# ---- what is said ----------------------------------------------------------------------------------------------------------------------------------

def unseen(rows: Sequence[dict]) -> str:
    """The floors that a count does not cover. Said under both tables, so that neither reads as whole when it is not."""
    closed = [r for r in rows if r["ring"] == "closed"]
    return (f"Not covered: {sum(r['ring'] not in ('open', 'closed') for r in rows)} floors not counted; {sum(r['no_lines'] for r in rows)} open floors not looked at, "
            f"their sheet holds no drawn line; {sum(r['names_outside'] is None for r in closed)} of {len(closed)} closed rings not checked for a room's name outside.")


def report(floors: Sequence[Floor]) -> list[str]:
    out = ["| House | Floor | Ring | Loose ends | Gaps that drawn lines would close | Would it close whole? | One line | Lines close beside | As a wall's other face | Edge of a mass | Names outside a closed ring | Why the walls make no ring |",
           "|" + "---|" * 12]
    for x in floors:
        of = [f for gap in x.gaps for f in gap]
        by = Counter(f.beside for f in of)
        cells = (len(x.gaps), "yes" if x.would_close else "no", by["one line"], by["lines close beside it"], by["another line as a wall's other face"], sum(f.mass for f in of))
        cells = ("-",) * 7 if x.ring != "open" else (len(x.ends), *(("not looked",) * 6 if x.no_lines else cells))
        outside = "-" if x.ring != "closed" else "not checked" if x.names_outside is None else x.names_outside
        out.append(f"| {x.house} | {x.number} | {x.ring} | {' | '.join(map(str, cells))} | {outside} | {x.why or '-'} |")
    open_ = [x for x in floors if x.ring == "open"]
    counted = [x for x in floors if x.ring in ("open", "closed")]
    whys = Counter(x.why + ("" if x.ends else ", and no end is loose") for x in open_)
    return [*out, "", *(f"Open, as {why}: {n} floors" for why, n in whys.most_common()), "", f"{len(open_)} of {len(counted)} floors stand open, on {len({x.house for x in open_})} houses. On {sum(bool(x.gaps) for x in open_)} of them drawn lines would close a gap, and on "
            f"{sum(x.would_close for x in open_)} the whole ring. {sum(bool(x.names_outside) for x in counted)} closed rings have a room's name outside.", unseen([asdict(x) for x in floors])]


def all_answered(rows: Sequence[dict], says: dict[str, str]) -> None:
    """Or it stops: an answer that is none, and an id with no answer yet, would drop out of a count with no word."""
    if bad := sorted({v for v in says.values()} - {*SAYS, ""}):
        raise SystemExit(f"Stopped: {bad[0]!r} is no answer. It is one of: {'; '.join(SAYS)}")
    ids = [i for r in rows for i in (*(f["id"] for gap in r["gaps"] for f in gap), *(i for i, _ in r["alone"]))]
    if lost := [i for i in ids if not says.get(i)]:
        raise SystemExit(f"Stopped: {len(lost)} ids have no answer yet, {lost[0]} first")


def said(rows: Sequence[dict], says: dict[str, str]) -> list[str]:
    """By what a person said stands there, at a line or at an end that none joins: on how many houses and floors, and how it is drawn."""
    all_answered(rows, says)
    lines = [(r["house"], r["number"], f["id"], f["beside"]) for r in rows for gap in r["gaps"] for f in gap]
    ends = [(r["house"], r["number"], i, "not looked" if r["no_lines"] else "no line") for r in rows for i, _ in r["alone"]]
    how = ("one line", "lines close beside it", "another line as a wall's other face", "no line", "not looked")
    out = ["| What it is | Houses | Floors | Drawn as one line | With lines close beside | With a line as another face | Ends that no line joins | Ends on a sheet with no drawn line |", "|" + "---|" * 8]
    for kind in SAYS:
        of = [x for x in (*lines, *ends) if says[x[2]] == kind]
        by = Counter(x[3] for x in of)
        out.append(f"| {kind} | {len({x[0] for x in of})} | {len({x[:2] for x in of})} | {' | '.join(str(by[h]) for h in how)} |")
    shut = [r for r in rows if r["gaps"] and 2 * len(r["gaps"]) == len(r["ends"]) and all(says[f["id"]] in WALLS for gap in r["gaps"] for f in gap)]
    return [*out, "", f"With the walls among them the ring would close on {len(shut)} floors, of {len({r['house'] for r in shut})} houses.", unseen(rows)]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Where the ring of outside walls stands open, which drawn lines would close it, and what they are.")
    ap.add_argument("houses", nargs="*", metavar="ID=RUN")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--said", type=Path)
    a = ap.parse_args(argv)
    if a.said:
        print("\n".join(said(*(json.loads((a.said / n).read_text(encoding="utf-8")) for n in ("rows.json", "say.json")))))
        return 0
    if not a.houses or not a.out:
        ap.error("houses and --out, or --said")
    out = a.out.resolve()
    if any((p / ".git").exists() for p in (out, *out.parents)):
        raise SystemExit("Stopped: --out must be outside every checkout. It will hold the layout of real drawings.")
    if (out / "rows.json").exists():
        raise SystemExit("Stopped: there are rows in --out already, and every run is kept. Give a new folder.")
    houses = dict(x.partition("=")[::2] for x in a.houses)
    if len(houses) < len(a.houses) or any(not re.fullmatch(r"[A-Z]-\d{3}", h) for h in houses):
        raise SystemExit("Stopped: a house is named twice, or has no id like P-036. An id is printed, so it is never a name.")
    out.mkdir(parents=True, exist_ok=True)
    floors = []
    for h, run in houses.items():
        names = [f["name"].strip() for f in json.loads((Path(run) / "gate1" / "answer.json").read_text(encoding="utf-8"))["floors"]]
        floors += [look(h, n, Path(run), name, out) for n, name in enumerate(names, 1)]
    (out / "rows.json").write_text(json.dumps([asdict(x) for x in floors], indent=1), encoding="utf-8")
    (out / "say.json").write_text(json.dumps({i: "" for x in floors for i in (*(f.id for gap in x.gaps for f in gap), *(i for i, _ in x.alone))}, indent=1), encoding="utf-8")
    print("\n".join(report(floors)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
