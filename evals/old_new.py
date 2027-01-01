"""A try, no product code (W1.521, issue 372): does the plan of a floor as it is now, laid over the new plan, tell the walls that stand from the new ones?
Design: architecture/design/evals.md, "Old or new". Code alone finds and measures; the AI is not asked.

    uv run --group bim python -m evals.old_new P-036=RUN ... --old OLD.json --out FOLDER

RUN: a run that is done, as `proto/w1451/run.py` leaves it; it is only read. OLD.json: {"P-036": {"Ground floor": {"file": PDF, "page": 1, "box_mm": [left, top,
right, bottom], "scale": 100}}}; the page may be left out only where the file has one; the scale only where it is the new plan's. What is printed holds ids,
floors, counts and metres. rows.json under --out holds the layout of real drawings: outside every checkout."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tempfile
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, field, replace
from itertools import pairwise
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
STEP_M = 0.1                              # a wall is judged at each of these along its length
NEAR_M = 0.05                             # the same line on both plans: the ticket's mark
SURE_M = 0.015                            # the very same line, where the old plan lies that close; between the two nobody can tell
CROWD, CROWD_M = 6, 0.5                   # so many other lines beside a wall, as boards or tiles have: one of them under each face proves nothing
WIDE_M = 0.15                             # how far a line is looked for when it is told how far off the old plan lies
TURNED = 3.0                              # degrees: lines within this run the same way
LONG_M = 0.5                              # a shorter line does not vote on where the old plan lies
LEAST, RIVAL = 1 / 3, 0.9                 # it fits where so much of the held walls lies on it by both faces, and no other place comes so near to the best
GRAIN_M = 0.3                             # a shorter piece is a junction or a line's end, not a state of its own
MANY = 0.05                               # a floor is named where more of its called metres took their state from a neighbour
PEAKS = 12
STANDS, NEW, UNCLEAR = "stands", "new", "not clear"

Pt = tuple[float, float]
Line = tuple[Pt, Pt]


class Lines:
    """The lines of a plan, in metres, found by the way they run and where they lie."""

    def __init__(self, lines: Sequence[Line]) -> None:
        self.all = [(a, b) for a, b in lines if math.dist(a, b) > 0.02]
        self._ways: dict[float, dict[int, list[tuple[float, float, float, float]]]] = {}

    def _way(self, angle: float) -> dict[int, list[tuple[float, float, float, float]]]:
        """Those that run this way: by strips of a quarter metre across it, each as (from, to) along it and how far across it lies at either end."""
        angle = round(angle % 180, 1) % 180
        if angle not in self._ways:
            u, by = _unit(angle), defaultdict(list)
            for a, b in self.all:
                if _apart(way(a, b), angle) <= TURNED:
                    (t0, d0), (t1, d1) = sorted((_dot(u, p), _across(u, p)) for p in (a, b))
                    for k in range(math.floor((min(d0, d1) - WIDE_M) * 4), math.floor((max(d0, d1) + WIDE_M) * 4) + 1):
                        by[k].append((t0, t1, d0, d1))
            self._ways[angle] = by
        return self._ways[angle]

    def _past(self, p: Pt, angle: float, reach: float = 0.0) -> Iterator[float]:
        """How far each line that runs this way past `p` lies across it, with its sign."""
        u = _unit(round(angle % 180, 1) % 180)
        t, d = _dot(u, p), _across(u, p)
        for k in range(math.floor((d - reach) * 4), math.floor((d + reach) * 4) + 1):
            for t0, t1, d0, d1 in self._way(angle).get(k, ()):
                if t0 - 0.02 <= t <= t1 + 0.02:
                    yield d0 + (d1 - d0) * max(0.0, min(1.0, (t - t0) / (t1 - t0))) - d

    def off(self, p: Pt, angle: float, most: float = NEAR_M) -> float | None:
        """The nearest of them; None: none within `most`."""
        best = min(self._past(p, angle), key=abs, default=None)
        return best if best is not None and abs(best) <= most else None

    def crowd(self, p: Pt, angle: float, but: float) -> int:
        """How many lines run this way beside `p`, two a centimetre apart as one, but for those nearer to it than `but`: a wall's own."""
        return len({round(d, 2) for d in self._past(p, angle, CROWD_M) if but < abs(d) <= CROWD_M})


def _unit(angle: float) -> Pt:
    return math.cos(math.radians(angle)), math.sin(math.radians(angle))


def _dot(u: Pt, p: Pt) -> float:
    return u[0] * p[0] + u[1] * p[1]


def _across(u: Pt, p: Pt) -> float:
    return u[0] * p[1] - u[1] * p[0]


def way(a: Pt, b: Pt) -> float:
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180


def _apart(a: float, b: float) -> float:
    return min((a - b) % 180, (b - a) % 180)


@dataclass(frozen=True)
class Wall:
    id: str
    faces: tuple[Line, Line]
    external: bool = False

    @property
    def length(self) -> float:
        return sum(math.dist(*f) for f in self.faces) / 2

    def places(self, step: float = STEP_M) -> Iterator[tuple[float, tuple[Pt, Pt]]]:
        """Along the wall: how many metres each place stands for, and its point on either face."""
        (a, b), (c, d) = self.faces
        if math.dist(a, c) + math.dist(b, d) > math.dist(a, d) + math.dist(b, c):
            c, d = d, c
        n = max(1, round(self.length / step))
        for i in range(n):
            t = (i + 0.5) / n
            yield self.length / n, ((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (c[0] + (d[0] - c[0]) * t, c[1] + (d[1] - c[1]) * t))


# ---- where the old plan lies ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Fit:
    """From the new plan to the old one: turned by `turn` degrees about the sheet's corner, then moved. `off_mm`: four in five of the lines that answer one another lie within it."""
    turn: float
    move: Pt
    share: float
    off_mm: float
    rival: float                          # the next best place, of the best one

    def __call__(self, p: Pt) -> Pt:
        u = _unit(self.turn)
        return u[0] * p[0] - u[1] * p[1] + self.move[0], u[1] * p[0] + u[0] * p[1] + self.move[1]

    @property
    def why_not(self) -> str:
        return f"only {self.share:.0%} of the held walls lies on it" if self.share < LEAST else \
            f"another place fits nearly as well ({self.rival:.0%})" if self.rival > RIVAL else \
            f"it lies {self.off_mm:.0f} mm off" if self.off_mm > NEAR_M * 1000 else ""


def main_way(lines: Sequence[Line]) -> float:
    """The angle, 0 to 90, that most of the length runs along or square to."""
    by: dict[int, float] = defaultdict(float)
    for a, b in lines:
        by[round(way(a, b) % 90 * 2) % 180] += math.dist(a, b)
    top = max(by, key=lambda k: by[k] + by.get((k + 1) % 180, 0) + by.get((k - 1) % 180, 0)) / 2
    near = [(((way(a, b) - top + 45) % 90) - 45, math.dist(a, b)) for a, b in lines]
    near = [(x, n) for x, n in near if abs(x) <= 1]
    return (top + sum(x * n for x, n in near) / sum(n for _, n in near)) % 90


def _peaks(ours: Sequence[tuple[float, float]], theirs: Sequence[tuple[float, float]]) -> list[float]:
    """How far across to move, best first: each pair of lines that run the same way votes for the distance between them, by the shorter's length."""
    votes: dict[int, float] = defaultdict(float)
    for d, n in ours:
        for e, m in theirs:
            votes[round((e - d) / 0.02)] += min(n, m)
    out: list[int] = []
    for k in sorted(votes, key=lambda k: -(votes[k] + votes.get(k - 1, 0) + votes.get(k + 1, 0))):
        if all(abs(k - x) > 4 for x in out):
            out.append(k)
            if len(out) == PEAKS:
                break
    return [k * 0.02 for k in out]


def fit(walls: Sequence[Wall], old: Lines) -> Fit | None:
    """The one place where most of the held walls lie on lines of the old plan. None: there is nothing to lay one on the other by."""
    faces, longs = [f for w in walls for f in w.faces], [x for x in old.all if math.dist(*x) >= LONG_M]
    if not faces or not longs:
        return None
    ours, theirs = main_way(faces), main_way(longs)
    places = [[(p, way(*f)) for p, f in zip(at, w.faces, strict=True)] for w in walls for _, at in w.places(0.5)]
    found = []
    for k in range(4):
        x = Fit(theirs - ours + 90 * k, (0.0, 0.0), 0, 0, 0)
        moved = [(x(a), x(b)) for a, b in faces]
        both = []
        for angle in (theirs, theirs + 90):
            u = _unit(angle)
            mine, its = ([(_across(u, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)), math.dist(a, b)) for a, b in of if _apart(way(a, b), angle) <= TURNED] for of in (moved, longs))
            both.append(_peaks(mine, its) or [0.0])
        u = _unit(theirs)
        for d in both[0]:                                     # across the one way, and across the other
            for e in both[1]:
                move = (-u[1] * d - u[0] * e, u[0] * d - u[1] * e)
                at = Fit(x.turn, move, 0, 0, 0)
                found.append((_share(at, places, old), at))
    # the best few of each way round are moved on by what is left, and then held against each other by how close they lie: on a hatched floor many places
    # have a line within reach of each face, and only the true one has it at its very place
    best = []
    for turn in {x.turn for _, x in found}:
        best += [_nearer(x, places, old) for _, x in sorted((y for y in found if y[1].turn == turn), key=lambda y: -y[0])[:6]]
    best.sort(key=lambda x: -_closeness(x, places, old))
    top, first = best[0], _closeness(best[0], places, old)
    rival = max((_closeness(x, places, old) for x in best if math.dist(x.move, top.move) > 0.3 or abs(x.turn - top.turn) > 1), default=0.0)
    return replace(top, rival=rival / first if first else 1.0)


def _share(x: Fit, places: Sequence[Sequence[tuple[Pt, float]]], old: Lines) -> float:
    """Of the places along the walls, those where both faces lie on a line: in a hatched floor or among furniture one face soon does, two rarely."""
    return sum(all(old.off(x(p), a + x.turn) is not None for p, a in both) for both in places) / len(places)


def _closeness(x: Fit, places: Sequence[Sequence[tuple[Pt, float]]], old: Lines) -> float:
    """As the share, each place by its worse face: whole at the very line, nothing at the edge of what counts."""
    def by(p: Pt, a: float) -> float:
        d = old.off(x(p), a + x.turn)
        return 0.0 if d is None else 1 - abs(d) / NEAR_M
    return sum(min(by(p, a) for p, a in both) for both in places) / len(places)


def _nearer(x: Fit, places: Sequence[Sequence[tuple[Pt, float]]], old: Lines) -> Fit:
    """Moved on by what is left between the lines that answer one another, twice; then told how well it lies."""
    def left(most: float) -> list[tuple[float, float]]:
        return [(d, a + x.turn) for both in places for p, a in both if (d := old.off(x(p), a + x.turn, most)) is not None]
    for _ in range(2):
        by: dict[int, list[tuple[float, float]]] = defaultdict(list)
        for d, a in left(NEAR_M):
            a = round(a % 180, 1) % 180                       # as `off` took it: across a line that runs at 179 degrees is the other way than at 1
            by[round(a / 90) % 2].append((-d, a - 180) if a > 135 else (d, a))
        move = list(x.move)
        for some in by.values():
            d, a = median(d for d, _ in some), median(a for _, a in some)
            move = [move[0] - math.sin(math.radians(a)) * d, move[1] + math.cos(math.radians(a)) * d]
        x = Fit(x.turn, (move[0], move[1]), 0, 0, 0)
    wide = sorted(abs(d) for d, _ in left(WIDE_M))
    return Fit(x.turn, x.move, _share(x, places, old), 1000 * wide[int(len(wide) * 0.8)] if wide else math.inf, 0.0)


# ---- what each wall is ---------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Piece:
    wall: str
    external: bool
    state: str
    metres: float
    lent: float                           # of them, those that took the state from a neighbour
    line: Line                            # along its middle, on the new plan, metres


def judge(wall: Wall, at: Fit, new: Lines, old: Lines) -> list[Piece]:
    """Piece by piece along the wall. A face counts where the new plan draws it: both on the old plan too, at the very place, it stands; none near, it is new;
    else nobody can tell. Where the new plan draws neither face there is an opening, or the wall's end in a corner."""
    got: list[list] = []
    sure = min(NEAR_M, max(SURE_M, 2 * at.off_mm / 1000))     # an old plan drawn by another hand lies less close everywhere
    for n, pts in wall.places():
        mid = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
        offs = [old.off(at(p), way(*f) + at.turn) for p, f in zip(pts, wall.faces, strict=True) if new.off(p, way(*f)) is not None]
        state = "" if not offs else NEW if offs == [None] * len(offs) else STANDS if all(d is not None and abs(d) <= sure for d in offs) else UNCLEAR
        if state == STANDS and old.crowd(at(mid), way(*wall.faces[0]) + at.turn, math.dist(*pts) / 2 + NEAR_M) >= CROWD:
            state = UNCLEAR
        if got and got[-1][0] == state:
            got[-1][1:4] = [got[-1][1] + n, got[-1][2], mid]
        else:
            got.append([state, n, mid, mid])
    out: list[list] = []
    for state, lent, n, a, b in _settled(got):
        if out and out[-1][0] == state:
            out[-1][1:5] = [out[-1][1] + lent, out[-1][2] + n, out[-1][3], b]
        else:
            out.append([state, lent, n, a, b])
    return [Piece(wall.id, wall.external, s, round(n, 3), round(lent, 3), (a, b)) for s, lent, n, a, b in out]


def _settled(got: Sequence[Sequence]) -> Iterator[tuple]:
    """Each piece with its state, and how many of its metres took it from a neighbour: the nearest pieces on either side that are drawn and long enough.
    An opening, or a piece too short, takes what both sides say; at a wall's end only what is under 0.3 m in all takes what its one side says."""
    firm = [bool(s) and n >= GRAIN_M - 1e-6 for s, n, *_ in got]
    for i, (state, n, a, b) in enumerate(got):
        if firm[i]:
            yield state, 0.0, n, a, b
            continue
        left, right = next((j for j in range(i - 1, -1, -1) if firm[j]), None), next((j for j in range(i + 1, len(got)) if firm[j]), None)
        beside = {got[j][0] for j in (left, right) if j is not None}
        end = got[left + 1:] if right is None and left is not None else got[:right] if left is None and right is not None else []
        takes = len(beside) == 1 and sum(x[1] for x in end) < GRAIN_M + 1e-6
        # none beside it: the whole wall is shorter than a piece, or is drawn nowhere long enough
        yield (next(iter(beside)), n, n, a, b) if takes else (state if beside and state else UNCLEAR, 0.0, n, a, b)


def taken_out(strips: Sequence[Wall], at: Fit, new: Lines, old: Lines) -> float:
    """Metres of what may be a wall on the old plan, where the new one draws neither face. Not proved: nobody was asked whether it is a wall."""
    u, total, counted = _unit(-at.turn), 0.0, []
    for w in sorted(strips, key=lambda w: -w.length):         # one wall may be found twice, as a leaf and as a whole: the longest counts
        for n, pts in w.places():
            back = [(x * u[0] - y * u[1], x * u[1] + y * u[0]) for x, y in ((p[0] - at.move[0], p[1] - at.move[1]) for p in pts)]
            is_drawn = all(old.off(p, way(*f)) is not None for p, f in zip(pts, w.faces, strict=True))          # no door stood there
            if is_drawn and not any(_covers(c, pts) for c in counted) and all(new.off(p, way(*f) - at.turn) is None for p, f in zip(back, w.faces, strict=True)):
                total += n
        counted.append(w)
    return total


def _covers(w: Wall, pts: tuple[Pt, Pt]) -> bool:
    """Whether this strip lies over a place of another one that runs the same way: the two are one wall."""
    (a, b), (c, _) = w.faces
    u, across = _unit(way(a, b)), (way(*pts) - 90) % 180
    t, sides, its = sorted((_dot(u, a), _dot(u, b))), sorted((_across(u, a), _across(u, c))), sorted(_across(u, p) for p in pts)
    return _apart(way(a, b), across) <= TURNED and t[0] <= _dot(u, pts[0]) <= t[1] and min(sides[1], its[1]) > max(sides[0], its[0])


# ---- the files -----------------------------------------------------------------------------------------------------------------------------------

@dataclass
class Floor:
    house: str
    floor: str
    why_not: str = ""
    fit: Fit | None = None
    held_m: float = 0.0
    out_m: float = 0.0
    tried: bool = True
    pieces: list[Piece] = field(default_factory=list)

    @property
    def lent(self) -> float:
        return sum(p.lent for p in self.pieces)

    def metres(self, state: str) -> float:
        return sum(p.metres for p in self.pieces if p.state == state) if not self.why_not else self.held_m if state == UNCLEAR else 0.0


def sheet(pdf: Path, page: int, box: Sequence[float], scale: float) -> tuple[Lines, list[Wall]]:
    """All lines in a plan's box, in metres with y up, as the list has its walls; and what the finders take for walls there."""
    import pymupdf

    from bim.reader.floor.find import candidates
    from bim.reader.floor.texts import displayed
    from bim.reader.sheet_vectors import read_vectors
    # the page as a file of its own, as the finders look at a file's first page; in the machine's folder for passing files, and gone after
    with tempfile.TemporaryDirectory(prefix="bt-old-") as tmp, pymupdf.open(pdf) as whole:
        whole.select([page - 1])
        whole.save(one := Path(tmp) / "page.pdf")
        vec = read_vectors(one, 0)
        with pymupdf.open(one) as doc:
            show = displayed(doc[0])
        found = candidates(one, vec, scale)
        k = scale / 1000

        def line(a: Pt, b: Pt) -> Line | None:
            part = inside(show(a), show(b), box)
            return ((part[0][0] * k, -part[0][1] * k), (part[1][0] * k, -part[1][1] * k)) if part else None
        edges = [(s.a, s.b) for s in vec.segments] + [x for o in vec.outlines for x in pairwise((*o.corners, o.corners[0]))]
        strips = [(line(*c.face_a), line(*c.face_b)) for c in found]
        return Lines([x for e in edges if (x := line(*e))]), [Wall("", (a, b)) for a, b in strips if a and b]


def inside(a: Pt, b: Pt, box: Sequence[float]) -> Line | None:
    """The part of a line that lies in the box: a wall may be drawn in one line with the house next door's."""
    t0, t1, d = 0.0, 1.0, (b[0] - a[0], b[1] - a[1])
    for i in (0, 1):
        if not d[i]:
            if not box[i] <= a[i] <= box[i + 2]:
                return None
            continue
        enters, leaves = sorted(((box[i] - a[i]) / d[i], (box[i + 2] - a[i]) / d[i]))
        t0, t1 = max(t0, enters), min(t1, leaves)
    return ((a[0] + d[0] * t0, a[1] + d[1] * t0), (a[0] + d[0] * t1, a[1] + d[1] * t1)) if t0 < t1 else None


def slug(name: str) -> str:
    """As `bim/run/run.py` names a floor's folder."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "floor"


def held(run: Path, floor: str) -> list[Wall]:
    return [Wall(i, tuple(tuple(map(tuple, f)) for f in w["faces"]), w["external"]) for p in sorted((run / "list").rglob("list.json"))
            for i, w in json.loads(p.read_text(encoding="utf-8"))["walls"].items() if w["storey"] == floor]


def lay(house: str, run: Path, floor: str, old: dict | None) -> Floor:
    out = Floor(house, floor)
    if not list((run / "list").rglob("list.json")):
        out.why_not, out.tried = f"stopped: {house}'s run holds no list", False
        return out
    walls = held(run, floor)
    out.held_m = sum(w.length for w in walls)
    readings = [p.parent for p in (run / "floors" / slug(floor)).glob("*/config.json")]
    out.why_not = "no wall is held on it" if not walls else "no old sheet was named for it" if not old else f"{len(readings)} readings of it stand in the run" if len(readings) != 1 else ""
    if out.why_not:
        out.tried = not walls
        return out
    cfg, scale = json.loads((readings[0] / "config.json").read_text(encoding="utf-8")), json.loads((readings[0] / "steps.json").read_text(encoding="utf-8"))["scale"]
    new, _ = sheet(readings[0] / "plan.pdf", 1, cfg["plan_box_mm"], scale)
    was, strips = sheet(Path(old["file"]), old["page"], old["box_mm"], old.get("scale") or scale)
    return laid(out, walls, new, was, strips)


def laid(out: Floor, walls: Sequence[Wall], new: Lines, was: Lines, strips: Sequence[Wall]) -> Floor:
    places = [(p, way(*f)) for w in walls for _, at in w.places() for p, f in zip(at, w.faces, strict=True)]
    if sum(new.off(p, a) is not None for p, a in places) < len(places) / 2:
        out.why_not = "its held walls do not lie on the lines of its own plan"
        return out
    out.fit = fit(walls, was)
    out.why_not = "the old plan has no lines in its box: a picture, or the wrong box" if not out.fit else out.fit.why_not
    if out.fit and not out.why_not:
        out.pieces = [p for w in walls for p in judge(w, out.fit, new, was)]
        out.out_m = taken_out(strips, out.fit, new, was)
    return out


# ---- what is said --------------------------------------------------------------------------------------------------------------------------------

def report(floors: Sequence[Floor]) -> list[str]:
    """Ids, floors, counts and metres, no place. A floor that does not fit has all its metres "not clear"."""
    out = ["| House | Floor | Fits | Walls on it | Off, mm | Held, m | Stands | New | Not clear | From a neighbour | Taken out, not proved |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    number: dict[str, int] = defaultdict(int)
    many = []
    for x in floors:
        number[x.house] += 1
        told = f"{x.fit.share:.0%} | {x.fit.off_mm:.0f}" if x.fit else "- | -"
        out.append(f"| {x.house} | floor {number[x.house]} | {'no: ' + x.why_not if x.why_not else 'yes'} | {told} | {x.held_m:.1f} | {x.metres(STANDS):.1f} | {x.metres(NEW):.1f} | {x.metres(UNCLEAR):.1f} | "
                   f"{x.lent:.1f} | {'-' if x.why_not else f'{x.out_m:.1f}'} |")
        if sum(p.lent for p in x.pieces if p.state != UNCLEAR) > MANY * (x.metres(STANDS) + x.metres(NEW)):
            many.append(f"{x.house} floor {number[x.house]}")
    tried = [x for x in floors if x.tried]
    every, unclear, fits = sum(x.held_m for x in tried), sum(x.metres(UNCLEAR) for x in tried), sum(not x.why_not for x in tried)
    share = f"{unclear:.1f} of {every:.1f} m held, {unclear / every if every else 1:.0%}"
    out += ["", f"{len(tried)} of {len(floors)} floors tried."]
    if len(tried) == len(floors):
        out += [f"The old plan fits on {fits} of {len(floors)} floors (mark: 9 of 11).", f"Not clear: {share} (mark: 25% at most).",
                "Whether what it calls \"stands\" or \"new\" is right, the scorer says (mark: 90%)."]
    else:
        out.append(f"Over fewer floors no mark is worked out. Of those tried it fits on {fits}, and not clear are {share}.")
    return out + ([f"More than {MANY:.0%} of what is called took its state from a neighbour: {', '.join(many)}."] if many else []) + ["It proves nothing for a new job."]


def _paged(floor: str, old: dict) -> dict:
    """The old sheet with its page. One of several has to be named: another floor of the same house fits as well, and nothing would tell."""
    import pymupdf
    with pymupdf.open(old["file"]) as pdf:
        n = len(pdf)
    page = old.get("page", 1 if n == 1 else None)
    if page not in range(1, n + 1):
        raise SystemExit(f"Stopped: {floor}: its old sheet has {n} pages, and {'none is named' if page is None else f'{page} is none of them'}. Add \"page\" in --old.")
    return {**old, "page": page}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lays the plan of a floor as it is now over the new one, and says which held walls are on both.")
    ap.add_argument("houses", nargs="+", metavar="ID=RUN")
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    out = a.out.resolve()
    if any((p / ".git").exists() for p in (out, *out.parents)):
        raise SystemExit("Stopped: --out must be outside every checkout. It will hold the layout of real drawings.")
    if (out / "rows.json").exists():
        raise SystemExit("Stopped: there are rows in --out already, and every run is kept. Give a new folder.")
    houses, old = dict(x.partition("=")[::2] for x in a.houses), json.loads(a.old.read_text(encoding="utf-8"))
    if len(houses) < len(a.houses):
        raise SystemExit("Stopped: a house is named twice, and only one of the two would be tried.")
    if bad := [h for h in houses if not re.fullmatch(r"[A-Z]-\d{3}", h)]:
        raise SystemExit(f"Stopped: {len(bad)} houses have no id like P-036. An id is printed, so it is never a name.")
    named = []
    for h, run in houses.items():
        names = [f["name"] for f in json.loads((Path(run) / "gate1" / "answer.json").read_text(encoding="utf-8"))["floors"]]
        if lost := set(old.get(h, {})) - set(names):
            raise SystemExit(f"Stopped: {len(lost)} floors of {h} in --old are no floors of its run.")
        named += [(h, run, n, _paged(f"{h}, floor {k}", old[h][n]) if old.get(h, {}).get(n) else None) for k, n in enumerate(names, 1)]
    floors = [lay(h, Path(run), n, sheet_) for h, run, n, sheet_ in named]
    out.mkdir(parents=True, exist_ok=True)
    (out / "rows.json").write_text(json.dumps([asdict(x) for x in floors], indent=1), encoding="utf-8")
    print("\n".join(report(floors)))
    return int(not all(x.tried for x in floors))


if __name__ == "__main__":
    sys.exit(main())
