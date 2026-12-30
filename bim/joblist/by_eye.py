"""What a look at another sheet adds to a saved reading (design: architecture/design/quantities.md, "Read by eye from another sheet").

No code measured these: each is held as read by eye, with its sheet and page, and a line that rests on one says so.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import Basis, Source
from bim.bimmodel import geometry as g

SQUARE = 0.02                             # two sides within about one degree of square
EYE, CODE, SAID = "read by eye", "read by code", "said by the estimator"              # how the source of a height starts: by whom we know it
Ref = str | tuple[float, float]           # a room: its name as printed, or a place in it, metres on the storey's plan


@dataclass(frozen=True)
class Level:
    """The storey's floor level as a section prints it, metres above the job's datum."""
    number: float
    source: Source
    basis: Basis = Basis.BY_EYE           # or how code knows it, from the heights step


@dataclass(frozen=True)
class Rise:
    """The storey's height from its floor to the floor above, as a sheet prints it, metres."""
    number: float
    source: Source
    basis: Basis = Basis.BY_EYE           # or how code knows it, from the heights step; or said by the estimator
    asked: str = ""                       # the question it answers


@dataclass(frozen=True)
class Said:
    """A height a person gave in answer to a question of the list, metres: the question and the answer, in words."""
    number: float
    asked: str
    words: str

    def source(self, sheet: str, page: int) -> Source:
        return Source(sheet, page, f"{SAID}: {self.words}")


@dataclass(frozen=True)
class Top:
    """Where the storey's outside walls stop, as a sheet prints it: metres above the storey's floor."""
    number: float
    source: Source


@dataclass(frozen=True)
class Ceiling:
    """Rooms whose ceiling a section draws: `flat`, or `sloping or stepped`."""
    rooms: tuple[Ref, ...]
    word: str
    source: Source


@dataclass(frozen=True)
class Height:
    """A height a sheet prints, metres: floor to ceiling in the `rooms` named, or in every room of the storey when none is; or `of_walls`, the storey's
    inside walls' own, foot to head. `source` holds the printed words. `printed`: the rooms for which two blind looks at the job's
    sheets both picked it as one printed number, no sum (design: architecture/design/heights.md, "Handed on")."""
    number: float | None                  # None: one that cannot be a height here, so not used
    source: Source
    rooms: tuple[Ref, ...] = ()
    of_walls: bool = False
    basis: Basis = Basis.BY_EYE           # or how code knows it, from the heights step
    printed: tuple[Ref, ...] = ()
    asked: str = ""                       # the question about an assumed one, or the one it answers


@dataclass(frozen=True)
class Hole:
    """An opening in the floor of `room`, a rectangle in one corner of it. `sides`: its two printed sizes, metres, the first along the wall that runs
    nearer east to west; `corner`: a place near that corner of the room. `below`: the rooms under it on the storey below, named there, asked about
    when the hole cannot be held."""
    room: Ref
    sides: tuple[float, float]
    source: Source
    corner: tuple[float, float] | None = None
    below: tuple[Ref, ...] = ()


@dataclass(frozen=True)
class Bay:
    """A bay with three sides, the two short ones at 45 degrees, in the middle of the room's side. Printed sizes, metres: `opening` in the wall,
    `front` of the bay outside, and how far it stands `out` from the wall's outside face."""
    room: Ref
    at: tuple[float, float]               # a place in the bay: which of the room's outside walls it stands in
    opening: float
    front: float
    out: float
    source: Source


def by_whom(sources: Iterable[Source]) -> str:
    """Who read a height with these sources, or said it, in words."""
    who = {next((x for x in (CODE, SAID) if s.how.startswith(x)), EYE) for s in sources} or {EYE}
    read = f"{EYE} or by code" if {EYE, CODE} <= who else next((x for x in (EYE, CODE) if x in who), "")
    return " or ".join(x for x in (read, SAID if SAID in who else "") if x)


def all_said(sources: Iterable[Source]) -> bool:
    """Whether a person gave every height with these sources."""
    return by_whom(sources) == SAID


def is_room(ref: Ref, names: Sequence[str], loops: Sequence[Sequence[tuple[float, float]]]) -> bool:
    return ref in names if isinstance(ref, str) else g.point_in(ref, [list(x) for x in loops])


def with_bay(answers: dict, b: Bay) -> dict | None:
    """The reading with the one straight wall across the bay replaced by five, and the room's outline taken round the inside of it. None: no such
    room, or no outside wall of it is long enough."""
    for rid, room in answers["rooms"].items():
        if not is_room(b.room, room["names"], [[tuple(e["from"]) for e in loop] for loop in room["loops"]]):
            continue
        sides = [(n, e) for n, e in enumerate(room["loops"][0]) if e["kind"] == "wall" and answers["walls"][e["id"]]["external"] and math.dist(e["from"], e["to"]) > b.opening]
        if sides:
            n, e = min(sides, key=lambda x: g.distance_to_segment(b.at, (tuple(x[1]["from"]), tuple(x[1]["to"]))))
            walls, path = _five(answers["walls"][e["id"]], e, b)
            loop = room["loops"][0]
            new = loop[:n] + path + loop[n + 1:]
            old = list(answers["walls"].items())
            at = [i for i, _ in old].index(e["id"])
            others = {i: {**x, "loops": [[_on(y, e["id"], walls) for y in z] for z in x["loops"]]} for i, x in answers["rooms"].items()}
            new = [_on(y, e["id"], walls) for y in new]
            return {**answers, "walls": dict(old[:at] + list(walls.items()) + old[at + 1:]), "parted": {**answers.get("parted", {}), e["id"]: walls},
                    "rooms": {**others, rid: {**room, "loops": [new, *room["loops"][1:]], "outline_m2": _area(new) - sum(map(_area, room["loops"][1:])),
                                                          "outline_basis": room["outline_basis"] if room["outline_basis"] == Basis.ASSUMED.value else Basis.BY_EYE.value, "by_eye": b.source}}}
    return None


def outline(h: Hole, loop: Sequence[tuple[float, float]]) -> tuple[tuple[float, float], ...] | None:
    """The hole's corners on the room's plan: its sizes laid along the room's two sides from the corner named. None: no corner, or not a square one."""
    if h.corner is None:
        return None
    n = min(range(len(loop)), key=lambda i: math.dist(loop[i], h.corner))
    p, ends = loop[n], (loop[n - 1], loop[(n + 1) % len(loop)])
    u, v = sorted(((g.sub(q, p)[0] / math.dist(p, q), g.sub(q, p)[1] / math.dist(p, q)) for q in ends), key=lambda x: -abs(x[0]))
    if abs(g.dot(u, v)) > SQUARE:
        return None
    a, b = h.sides
    return p, (p[0] + u[0] * a, p[1] + u[1] * a), (p[0] + u[0] * a + v[0] * b, p[1] + u[1] * a + v[1] * b), (p[0] + v[0] * b, p[1] + v[1] * b)


def wall_at(parted: dict, wall: str, place: Sequence[float]) -> str:
    """The wall that now stands where a wall put aside for a bay stood."""
    while wall in parted:                                     # a piece may be parted again, for a second bay
        walls = parted[wall]
        wall = min(walls, key=lambda i: g.distance_to_segment(tuple(place), tuple(map(tuple, walls[i]["face_a"]))))
    return wall


def _on(side: dict, old: str, walls: dict) -> dict:
    """A room's side that ran along the old wall, on the piece it runs along now."""
    if side["id"] != old:
        return side
    return {**side, "id": wall_at({old: walls}, old, g.midpoint(tuple(side["from"]), tuple(side["to"])))}


def _area(loop: Sequence[dict]) -> float:
    return g.shoelace_area([tuple(e["from"]) for e in loop])


def _five(w: dict, e: dict, b: Bay) -> tuple[dict, list]:
    inner = e["face"]
    p, q = [tuple(x) for x in w[f"face_{inner}"]]
    o1, o2 = [tuple(x) for x in w["face_b" if inner == "a" else "face_a"]]
    if g.dot(g.sub(q, p), g.sub(e["to"], e["from"])) < 0:
        p, q = q, p
    if g.dot(g.sub(o2, o1), g.sub(q, p)) < 0:
        o1, o2 = o2, o1
    u = tuple(c / math.dist(p, q) for c in g.sub(q, p))
    t = g.distance_to_line(o1, (p, q))
    away = g.cross(u, g.sub(o1, p))
    out = (-u[1], u[0]) if away > 0 else (u[1], -u[0])
    half_way = g.midpoint(tuple(e["from"]), tuple(e["to"]))
    mid = (half_way[0] + out[0] * t, half_way[1] + out[1] * t)

    def at(s: float, d: float) -> tuple[float, float]:
        """`s` along the wall from the middle of the room's side, `d` out from its outside face."""
        return mid[0] + u[0] * s + out[0] * d, mid[1] + u[1] * s + out[1] * d
    k = math.tan(math.pi / 8) * t                             # where two faces turned by 45 degrees meet, along the wall
    foot, tip = b.front / 2 + b.out, b.front / 2              # the short side's outside corners
    jamb = foot - t * math.sqrt(2) - b.opening / 2            # how far out the inside of the opening meets the short side
    outside = [o1, at(-foot, 0), at(-tip, b.out), at(tip, b.out), at(foot, 0), o2]
    inside = [p, at(-foot + k, -t), at(-tip + k, b.out - t), at(tip - k, b.out - t), at(foot - k, -t), q]
    walls = {}
    for n in range(5):
        eye = n in (1, 2, 3)
        faces = {f"face_{inner}": [inside[n], inside[n + 1]], f"face_{'b' if inner == 'a' else 'a'}": [outside[n], outside[n + 1]]}
        walls[f"{e['id']}/{n + 1}"] = {**w, "id": f"{w['id']}/{n + 1}", **faces, **({"by_eye": b.source} if eye else {})}
    half = b.opening / 2
    turns = [tuple(e["from"]), inside[1], at(-half, -t), at(-half, jamb), inside[2], inside[3], at(half, jamb), at(half, -t), inside[4], tuple(e["to"])]
    kinds = [1, None, None, 2, 3, 4, None, None, 5]
    path = [{"from": a, "to": c, "kind": "other" if n is None else "wall", "id": "the bay's corner" if n is None else f"{e['id']}/{n}", "face": None if n is None else inner}
            for (a, c), n in zip(pairwise(turns), kinds, strict=True)]
    return walls, path


__all__ = ["CODE", "EYE", "SAID", "Bay", "Ceiling", "Height", "Hole", "Level", "Ref", "Rise", "Said", "Top", "all_said", "by_whom", "is_room", "outline", "wall_at", "with_bay"]
