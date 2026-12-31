"""What a question's picture marks, as facts in metres on the floor's plan (design: architecture/design/run.md, "One picture, one question"). They stand in the question's file; the picture only draws them, and so may a screen."""
from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass

from bim.bimmodel import BimModel
from bim.bimmodel import geometry as g
from bim.joblist import places as pl
from bim.joblist.answers import Spot, Work
from bim.joblist.held import is_listed
from bim.joblist.stairs import DRAWN
from bim.run.money import Asked

Pt = tuple[float, float]
ROOM, WALL, TAKEN, HOLE, SPOT = "room", "wall", "taken off", "hole", "spot"
STAIR_OFF, STAIR_MORE = "stair_off", "stair_more"
SMALL_M2 = 0.005                          # what two decimals show as nothing
BESIDE_M = 0.05                           # a guess: how far a room's side may lie off the wall's face and still be that wall's
SLANT = 0.02                              # a guess: a room's side that turns no more than this from the wall runs along it


@dataclass(frozen=True)
class Shape:
    """One thing marked: `loops`, or a `line` with its thickness, or a point `at`. `m2`: what comes off, where something does."""
    what: str
    loops: tuple[tuple[Pt, ...], ...] = ()
    line: tuple[Pt, ...] = ()
    thick: float = 0.0
    at: Pt | None = None
    m2: float | None = None


@dataclass(frozen=True)
class Mark:
    """One place of a question, by its number. No shapes: it is about the whole floor."""
    number: int
    place: str
    floor: str
    shapes: tuple[Shape, ...]


def marks(x: Asked) -> list[Mark]:
    """One for each place, 1, 2, 3 in the order asked, with what an answer changes there and nothing else."""
    out = []
    for n, place in enumerate(x.places, 1):
        of = [(w, s) for w, s in x.on if s.place == place]
        floor = of[0][1].storey
        out.append(Mark(n, place, floor, tuple(dict.fromkeys(p for w, s in of if s.storey == floor for p in _shapes(w, s, x.question)))))
    return out


def _shapes(w: Work, s: Spot, question: str) -> list[Shape]:
    m, about = w.both[0].model, s.about[0]
    rooms = [i for i in about if i in m.rooms]
    if question in (STAIR_OFF, STAIR_MORE) and (off := taken_off(m, s.storey, rooms)):
        return [*off, *(_rooms(m, rooms) if question == STAIR_MORE else ())]                       # more may come off the room too
    moved = {e for n in s.moves for e in w.lines[n - 1].elements}
    of = [i for i in about if i in moved] or list(about)
    out = _rooms(m, [i for i in of if i in m.rooms])
    for i in of:
        if i in m.walls:
            out += [Shape(WALL, line=part, thick=m.walls[i].thickness) for part in cut(m, i, rooms)]
        elif i in m.holes:
            out.append(Shape(HOLE, (tuple(m.holes[i].outline),)))
        elif i in m.openings:
            out.append(Shape(SPOT, at=pl.middle(m, m.openings[i])))
        elif i in m.lone_doors:
            out.append(Shape(SPOT, at=m.lone_doors[i].middle))
    return out + [Shape(SPOT, at=tuple(p)) for p in s.at]


def _rooms(m: BimModel, ids: Sequence[str]) -> list[Shape]:
    return [Shape(ROOM, tuple(tuple(map(tuple, loop)) for loop in m.rooms[i].points)) for i in ids]


def taken_off(m: BimModel, storey: str, rooms: Collection[str] | None = None) -> list[Shape]:
    """The stairs that the BIM model takes off the floor of this storey, each with the m2 that the list takes off for it. `rooms`: only what comes off these."""
    of = [x.points for x in m.rooms.values() if x.storey == storey and is_listed(x) and (rooms is None or x.id in rooms)]
    out = []
    for h in (h for h in m.holes.values() if h.storey == storey and h.source.how == DRAWN):
        m2 = sum(g.shared_area([list(h.outline)], [list(p) for p in points]) for points in of)
        if m2 > SMALL_M2:
            out.append(Shape(TAKEN, (tuple(map(tuple, h.outline)),), m2=round(m2, 2)))
    return out


def cut(m: BimModel, wall: str, rooms: Sequence[str]) -> list[tuple[Pt, Pt]]:
    """The pieces of a wall that stand at these rooms: a wall may run on past them, and the mark may not. No room: all of it. For the picture only, the BIM model keeps the wall whole."""
    w = m.walls[wall]
    along, half = g.sub(w.end, w.start), w.thickness / 2 + BESIDE_M
    u = (along[0] / w.length, along[1] / w.length)
    if not rooms:
        return [(w.start, w.end)]

    def on(p: Pt) -> tuple[float, float]:
        d = g.sub(p, w.start)
        return g.dot(d, u), abs(d[0] * u[1] - d[1] * u[0])
    found = []
    for loop in (loop for i in rooms for loop in m.rooms[i].points):
        for a, b in zip(loop, [*loop[1:], loop[0]], strict=True):
            (x0, off0), (x1, off1) = on(a), on(b)
            if max(off0, off1) <= half and abs(off1 - off0) <= SLANT * abs(x1 - x0):
                lo, hi = max(min(x0, x1), 0.0), min(max(x0, x1), w.length)
                found += [(lo, hi)] if hi > lo else []
    out: list[list[float]] = []
    for lo, hi in sorted(found):
        if out and lo <= out[-1][1] + w.thickness:     # a gap no wider than the wall is where another wall meets it
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])

    def back(x: float) -> Pt:
        return w.start[0] + u[0] * x, w.start[1] + u[1] * x
    return [(back(lo), back(hi)) for lo, hi in out] or [(w.start, w.end)]


def saved(of: Sequence[Mark | Shape]) -> list[dict]:
    """For the question's file: only what is there."""
    def lean(x: object) -> object:
        if isinstance(x, dict):
            return {k: lean(v) for k, v in x.items() if v not in (None, (), []) and not (k == "thick" and not v)}
        return [lean(v) for v in x] if isinstance(x, tuple | list) else round(x, 4) if isinstance(x, float) else x
    return [lean(asdict(x)) for x in of]


__all__ = ["HOLE", "ROOM", "SPOT", "TAKEN", "WALL", "Mark", "Shape", "cut", "marks", "saved", "taken_off"]
