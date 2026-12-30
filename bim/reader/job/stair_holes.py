"""The closed pieces of a room's floor on an upper plan that may be open to the room below: beside or between the flights of a stair, in a crossed box, round the word void.
Code cuts and measures; two looks of the AI give each piece one word, by its id. Plain geometry in metres, y up, no AI here (design: architecture/design/stair-holes.md).
"""
from __future__ import annotations

import math
import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.outlines import simple
from bim.bimmodel.regions import ClosingLine, empty_regions
from bim.reader.job import stair_lines
from bim.reader.job.boxes import DASHED, WHOLE, as_drawn, boxes
from bim.reader.job.second_space import VOID

JOIN_M = 0.15                # two ends this near are joined: a post stands there
RAIL_M = 0.15                # a strip narrower than this beside a piece is its rail
SAME_M = 0.02                # a line this near the room's side, the stair's outline or a longer line all along is that line, drawn twice
SEED_M2, PIECE_M2 = 0.25, 0.1          # the least a piece holds to be looked at for itself; and beside one that is: a line of something overhead may cut a hole in two
BESIDE_M = 0.3               # so much of a piece's edge runs along the stair
TOUCH_M = 0.05               # two pieces with this much edge in common touch
MOST = 0.75                  # a piece this much of its room may be the room
BOX_M2 = 0.25                # the least crossed box
NEAR_M = 1.0                 # a word this near the room may stand in a piece of it
THROUGH_M = 0.15            # a line that runs on this far through a wall is over the floor, or the grid's: no rail does
AHEAD_M = 0.3                # so far in front of a door is floor
ONE_M = 0.001                # two corners this near are one, and one twice this near an edge stands on it
STEP_M = 0.05                # how close together places along a line are looked at
MOST_LINES = 2000            # a room with more straight stretches than this is not cut: at 2,100 it took 13 seconds, and twice as many five times that
LIFT = re.compile(r"\b(lift|elevator|platform)\b", re.IGNORECASE)

OPEN, FLOOR, LIFT_WORD, OVERHEAD, STAIR, UNSURE = "open to below", "floor", "lift or platform", "overhead", "stair", "cannot tell"
LABELS = (OPEN, FLOOR, LIFT_WORD, OVERHEAD, STAIR, UNSURE)
CLOSED = {FLOOR, OVERHEAD, STAIR}      # both looks say one of these: the list stays as it was

BESIDE, WORD = "beside a stair", "the word void"
TOO_MUCH = "too much is drawn in this room to cut it into pieces"
Ring = tuple[Pt, ...]


@dataclass(frozen=True)
class Space:
    """A room of the list as read: its outline and one round each thing standing free in it; `walls`: the sides a wall stands on; `names`: each with its place."""
    id: str
    loops: tuple[Ring, ...]
    walls: tuple[Line, ...] = ()
    names: tuple[tuple[str, Pt], ...] = ()

    @property
    def area(self) -> float:
        return g.shared_area(self.loops, self.loops)


@dataclass(frozen=True)
class Door:
    at: Pt                               # on its wall
    wide: float


@dataclass(frozen=True)
class Face:
    """One closed piece of a room. `id`: H1 ... where it is offered to the AI, else empty: a rail's strip, a scrap, or floor for certain."""
    room: str
    loops: tuple[Ring, ...]
    id: str = ""
    why: tuple[str, ...] = ()
    floor: bool = False                  # a door leads onto it, or the room's name stands in it

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.loops[0])) - sum(g.shoelace_area(list(x)) for x in self.loops[1:])

    @property
    def narrow(self) -> bool:
        return self._under(RAIL_M)

    @property
    def hair(self) -> bool:
        """What is left between two drawings of one line."""
        return self._under(SAME_M)

    def _under(self, wide: float) -> bool:
        return 2 * self.area < wide * sum(math.dist(*s) for s in _sides(self.loops))


@dataclass(frozen=True)
class Hole:
    """What the two looks give for one place: `off`: it comes off; else a question, and `against` says why."""
    ids: tuple[str, ...]
    room: str
    outline: Ring
    why: tuple[str, ...]
    off: bool
    against: str = ""
    name: str = ""                       # its ids, and which, where the same pieces give two

    @property
    def beside(self) -> bool:
        return BESIDE in self.why

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.outline))


def pieces(spaces: Sequence[Space], stairs: Sequence[Ring], doors: Sequence[Door], drawn: Sequence[Line], words: Sequence[tuple[str, Pt]], scale: float) -> list[Face]:
    """Every piece of every room that has one to look at. Those with an id are offered, H1 the lowest left of the first room.
    A room with too much drawn in it comes back whole, with no id, and `TOO_MUCH` as its why."""
    out: list[Face] = []
    for x in spaces:
        faces = _cut(x, stairs, doors, drawn, words, scale, [s for y in spaces for s in y.walls])
        if faces is None:
            out.append(Face(x.id, x.loops, why=(TOO_MUCH,)))
            continue
        touch = _touching(faces)
        want = {i for i, f in enumerate(faces) if f.why and not f.floor}
        more = {i for i in want if {BESIDE, WORD} & set(faces[i].why)}               # a crossed box is all there is of it
        while more:                                           # what a hole may go on in, on the other side of one line: the AI says. A strip is a rail: the hole ends there
            near = {j for i in more for j, n in touch[i].items() if n >= TOUCH_M and not faces[j].floor}
            more = {j for j in near if faces[j].hair or not faces[j].narrow and faces[j].area >= PIECE_M2} - want
            want |= more
        if want:
            for i, f in enumerate(faces):
                n = sum(bool(y.id) for y in out) + 1
                out.append(Face(f.room, f.loops, f"H{n}", f.why, f.floor) if i in want and not f.narrow else f)
    return out


def _cut(x: Space, stairs: Sequence[Ring], doors: Sequence[Door], drawn: Sequence[Line], words: Sequence[tuple[str, Pt]], scale: float, walls: Sequence[Line]) -> list[Face] | None:
    """All the pieces of one room; none where nothing in it gives a cause to look, and None where too much is drawn."""
    xs, ys = zip(*(p for loop in x.loops for p in loop), strict=True)
    box = min(xs), min(ys), max(xs), max(ys)
    here = [s for s in drawn if all(min(s[0][i], s[1][i]) <= box[i + 2] and max(s[0][i], s[1][i]) >= box[i] for i in (0, 1))]
    crossed = [b for b in boxes(here, BOX_M2, scale) if b.cross and _shared([b.corners], x.loops) >= 0.5 * b.area]
    rings = [r for r in stairs if g.shared_area([list(r)], x.loops) > 0.05 or _along([x.loops[0]], r, ()) >= BESIDE_M]
    if not (crossed or rings or any(VOID.search(t) and all(box[i] - NEAR_M <= p[i] <= box[i + 2] + NEAR_M for i in (0, 1)) for t, p in (*words, *x.names))):
        return []
    edges = [*_sides(x.loops), *(s for r in rings for s in _sides([r]))]
    ways = [(d, *_front(d, x)) for d in doors if _front(d, x)]
    ink = [o.points for o in stair_lines.offered(here, box)]
    ink = [c for c in ink if _divides(c, x, rings, [s for b in crossed for s in ((b.corners[0], b.corners[2]), (b.corners[1], b.corners[3]))], ways)]
    ink = _edges_only(ink, here, x, walls, scale) + [s for b in crossed if b.sides == DASHED for s in _sides([b.corners])]
    if sum(len(c) - 1 for c in ink) > MOST_LINES:
        return None
    ink = _once(ink, edges)
    lines = edges + [s for c in ink for s in pairwise(c)]
    lines += _joins(ink, edges)
    out = []
    for r in empty_regions([], [ClosingLine(a, b, "other") for a, b in lines if a != b]):
        loops = tuple(tuple(e.start for e in loop) for loop in r.loops)
        if g.shared_area(loops, x.loops) < 0.5 * r.area or any(g.shared_area(loops, [list(s)]) > 0.5 * r.area for s in rings):
            continue
        f = Face(x.id, loops)
        floor = any(g.point_in(p, loops) for _, p, _ in ways) or any(g.point_in(p, loops) and not VOID.search(n) for n, p in x.names)
        why = [w for w, yes in ((BESIDE, any(_along(loops, s, x.walls) >= BESIDE_M for s in rings)),
                                (f"a crossed box, {WHOLE}", any(b.cross == WHOLE and _fills(b.corners, loops) for b in crossed)), (f"a crossed box, {DASHED}", any(b.cross == DASHED and _fills(b.corners, loops) for b in crossed)),
                                (WORD, any(VOID.search(t) and g.point_in(p, loops) for t, p in (*words, *x.names)))) if yes]
        out.append(Face(x.id, loops, why=tuple(why) if f.area >= SEED_M2 and not f.narrow else (), floor=floor))
    return out


def _divides(c: Ring, x: Space, rings: Sequence[Ring], diagonals: Sequence[Line], ways: Sequence[tuple]) -> bool:
    """Whether a drawn line may be an edge in this room: not one inside the stair's own outline, nor a corner line of a crossed box, nor a door's leaf or swing."""
    at = _places(c)
    if not any(g.point_in(p, x.loops) for p in at):
        return False
    if any(all(g.point_in(p, [list(r)]) or _off(p, _sides([r])) <= SAME_M for p in at) for r in rings):
        return False
    if any(all(g.distance_to_segment(p, s) <= SAME_M for p in at) for s in diagonals):
        return False
    return not any(all(abs(g.dot(v := g.sub(p, foot), u)) <= d.wide / 2 + 0.1 and -AHEAD_M <= g.dot(v, (-u[1], u[0])) <= d.wide + 0.1 for p in at) for d, _, (foot, u) in ways)


def _edges_only(ink: Sequence[Ring], here: Sequence[Line], x: Space, walls: Sequence[Line], scale: float) -> list[Ring]:
    """Without the lines that are no edge of a floor: a dashed one, which is over it or under it; and one that runs on through a wall of the room, as a line of the grid, of a
    height or of a ceiling does. A rail in line with the face of a wall does not run on: that face is another line."""
    lines = [c for c in ink if len(c) == 2]
    out = [c for c in ink if len(c) > 2]
    for c, (dashed, whole) in zip(lines, as_drawn(lines, here, scale, 2 * THROUGH_M), strict=True):
        if not dashed and not any(_through(s, x.walls, walls) for s in whole):
            out.append(c)
    return out


def _through(s: Line, own: Sequence[Line], walls: Sequence[Line]) -> bool:
    n = math.dist(*s)
    if n <= 2 * THROUGH_M:
        return False
    u = (s[1][0] - s[0][0]) / n, (s[1][1] - s[0][1]) / n
    for w in own:
        p = g.crossing_point(s, w)
        if p is None or abs(u[0] * (w[1][1] - w[0][1]) - u[1] * (w[1][0] - w[0][0])) < 0.1 * math.dist(*w):          # along it
            continue
        at = math.dist(s[0], p)
        if THROUGH_M <= at <= n - THROUGH_M and all(_off((p[0] + k * THROUGH_M * u[0], p[1] + k * THROUGH_M * u[1]), walls) > SAME_M for k in (-1, 1)):
            return True
    return False


def _front(d: Door, x: Space) -> tuple[Pt, tuple[Pt, Pt]] | None:
    """The place just inside the room before this door, and where the door stands on the room's side, with that side's way (the room on its left)."""
    best = min(((g.distance_to_segment(d.at, s), s) for s in x.walls), default=None)
    if best is None or best[0] > 0.5:
        return None
    a, b = best[1]
    u = tuple(c / math.dist(a, b) for c in g.sub(b, a))
    k = g.dot(g.sub(d.at, a), u)
    if not -0.05 <= k <= math.dist(a, b) + 0.05:
        return None
    foot = a[0] + u[0] * k, a[1] + u[1] * k
    for w in (u, (-u[0], -u[1])):
        p = foot[0] - w[1] * AHEAD_M, foot[1] + w[0] * AHEAD_M
        if g.point_in(p, x.loops):
            return p, (foot, w)
    return None


def _once(ink: Sequence[Ring], edges: Sequence[Line]) -> list[Ring]:
    """No line that only runs along a side, or along a longer line, all its way."""
    out: list[Ring] = []
    kept = list(edges)
    for c in sorted(ink, key=lambda c: -sum(math.dist(*s) for s in pairwise(c))):
        if not all(_off(p, kept) <= SAME_M for p in _places(c)):
            out.append(c)
            kept += pairwise(c)
    return out


def _joins(ink: Sequence[Ring], edges: Sequence[Line]) -> list[Line]:
    """From each end of a line to every line within `JOIN_M`, and a hair past it, as points move a little on the grid the pieces are cut on."""
    out = []
    for i, c in enumerate(ink):
        others = [*edges, *(s for j, o in enumerate(ink) if j != i for s in pairwise(o))]
        for p, back in ((c[0], c[1]), (c[-1], c[-2])):
            for s in others:
                n = g.distance_to_segment(p, s)
                if n <= JOIN_M:
                    q, was = (_nearest(p, s), p) if n > 1e-6 else (p, back)
                    k = 1 + 0.001 / max(math.dist(was, q), 1e-9)
                    out.append((p, (was[0] + (q[0] - was[0]) * k, was[1] + (q[1] - was[1]) * k)))
    return out


def settle(faces: Sequence[Face], said: Sequence[Mapping[str, str]], spaces: Sequence[Space], words: Sequence[tuple[str, Pt]], stairs: Sequence[Ring] = ()) -> list[Hole]:
    """What comes off and what is asked about. Pieces that touch and end alike are one place, with the strips of their rail and the scraps shut in between them."""
    out: list[Hole] = []
    for x in spaces:
        mine = [f for f in faces if f.room == x.id]
        touch, taken = _touching(mine), set()
        got = {i: _outcome([look[f.id] for look in said]) for i, f in enumerate(mine) if f.id}
        for off in (True, False):
            core = {i for i, (y, _) in got.items() if y is off}
            if not core:
                continue
            all_ = core | _with_it(mine, touch, core, set(got) | taken, stairs)
            taken |= all_
            for part in _groups(all_, touch):
                ids = tuple(mine[i].id for i in sorted(part & core))
                if not ids:
                    continue
                why = tuple(dict.fromkeys(w for i in sorted(part) for w in mine[i].why))
                for n, ring in enumerate(rings := _union([mine[i] for i in part]) or [x for i in sorted(part & core) for x in simple(mine[i].loops[0], least=PIECE_M2) or [mine[i].loops[0]]], 1):      # never lost: else each alone
                    against = "; ".join(dict.fromkeys(got[i][1] for i in sorted(part & core) if got[i][1])) or _against(ring, x, words)
                    out.append(Hole(ids, x.id, ring, why, off and not against, against, "+".join(ids) + (f" part {n}" if len(rings) > 1 else "")))
    return out


def _outcome(words: Sequence[str]) -> tuple[bool | None, str]:
    """Off, asked (and why) or, None, as it was."""
    if set(words) <= CLOSED:
        return None, ""
    if set(words) == {OPEN}:
        return True, ""
    if set(words) == {LIFT_WORD}:
        return False, "it looks like a lift or a platform lift"
    return False, "two looks at the plan do not agree on it" if len(set(words)) > 1 else "the plan does not show what it is"


def _against(ring: Ring, x: Space, words: Sequence[tuple[str, Pt]]) -> str:
    if any(LIFT.search(t) and g.point_in(p, [list(ring)]) for t, p in words):
        return "a lift is printed in it"
    return "it is most of this room" if g.shoelace_area(list(ring)) >= MOST * x.area else ""


def _with_it(faces: Sequence[Face], touch: Sequence[Mapping[int, float]], core: set[int], others: set[int], stairs: Sequence[Ring]) -> set[int]:
    """The strips along these pieces, as a rail is; and the scraps with more of their edge on these than on any other floor."""
    near = [*(s for i in core for s in _sides(faces[i].loops)), *(s for r in stairs for s in _sides([r]))]
    free = [i for i, f in enumerate(faces) if i not in others and i not in core and not f.floor]
    strips = {i for i in free if faces[i].narrow and sum(touch[i].get(j, 0.0) for j in core) >= TOUCH_M and all(_off(p, near) <= RAIL_M + SAME_M for loop in faces[i].loops for p in _places((*loop, loop[0])))}
    mine = core | strips
    return strips | {i for i in free if i not in strips and not faces[i].narrow and sum(n for j, n in touch[i].items() if j in mine) > sum(n for j, n in touch[i].items() if j not in mine) + TOUCH_M}


def _groups(of: set[int], touch: Sequence[Mapping[int, float]]) -> list[set[int]]:
    out, left = [], set(of)
    while left:
        more = {min(left)}
        part: set[int] = set()
        while more:
            part |= more
            more = {j for i in more for j, n in touch[i].items() if j in of and n >= TOUCH_M} - part
        left -= part
        out.append(part)
    return out


# ---- pieces of a plane ---------------------------------------------------------------------------------------

def _parts(faces: Sequence[Face]) -> list[set[Line]]:
    """The edges of each piece, cut wherever a corner of any other stands on them, so that an edge in common is the same edge, the other way round. Corners nearer to each other
    than `ONE_M` are one place for every piece: an edge shorter than the grid would leave the outline round them open."""
    one = _places_of(p for f in faces for loop in f.loops for p in loop)
    corners = sorted(set(one.values()))
    out = []
    for f in faces:
        mine: set[Line] = set()
        for a, b in ((one[a], one[b]) for a, b in _sides(f.loops)):
            if a == b:
                continue
            near = corners[bisect_left(corners, (min(a[0], b[0]) - 2 * ONE_M, -math.inf)):bisect_right(corners, (max(a[0], b[0]) + 2 * ONE_M, math.inf))]
            n, u = math.dist(a, b), g.sub(b, a)
            along = sorted((k, p) for p in near if 0 <= (k := g.dot(g.sub(p, a), u) / n) <= n and g.distance_to_segment(p, (a, b)) <= 2 * ONE_M)
            mine |= set(pairwise([a, *(p for _, p in along if p not in (a, b)), b]))
        out.append({x for x in mine if (x[1], x[0]) not in mine})
    return out


def _places_of(points: Iterable[Pt]) -> dict[Pt, Pt]:
    """Each point, and the one that stands for all within `ONE_M` of it: the first from the left."""
    out: dict[Pt, Pt] = {}
    cells: dict[tuple[int, int], list[Pt]] = {}
    for p in sorted(set(points)):
        x, y = math.floor(p[0] / ONE_M), math.floor(p[1] / ONE_M)
        at = next((q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cells.get((x + i, y + j), ()) if math.dist(p, q) <= ONE_M), None)
        if at is None:
            cells.setdefault((x, y), []).append(at := p)
        out[p] = at
    return out


def _touching(faces: Sequence[Face]) -> list[dict[int, float]]:
    """For each piece the others with an edge in common, and how long it is."""
    parts = _parts(faces)
    of = {s: i for i, x in enumerate(parts) for s in x}
    out: list[dict[int, float]] = [{} for _ in faces]
    for (a, b), i in of.items():
        if (j := of.get((b, a))) is not None:
            out[i][j] = out[i].get(j, 0.0) + math.dist(a, b)
    return out


def _union(faces: Sequence[Face]) -> list[Ring]:
    """The outline round them all; what stands free inside goes with it."""
    every = {s for x in _parts(faces) for s in x}
    round_ = [ClosingLine(a, b, "other") for a, b in sorted(every) if (b, a) not in every]
    rings = [_plain([e.start for e in r.loops[0]]) for r in empty_regions([], round_) if any(g.shared_area(r.points, f.loops) > 0.5 * f.area for f in faces)]
    return [x for r in rings if len(r) > 2 for x in simple(r, least=PIECE_M2)]


def _plain(ring: Sequence[Pt]) -> Ring:
    """No corner that hardly turns: none within 5 mm of the last, and none that lies within 1 mm of the straight line past it."""
    pts = [p for i, p in enumerate(ring) if math.dist(p, ring[i - 1]) > 0.005]
    first = max(range(len(pts)), key=lambda i: (pts[i][0], pts[i][1]), default=0)
    pts = pts[first:] + pts[:first + 1]
    out, k = pts[:1], 0
    for n in range(2, len(pts)):
        if any(g.distance_to_segment(p, (pts[k], pts[n])) > 0.001 for p in pts[k + 1:n]):
            k = n - 1
            out.append(pts[k])
    return tuple(out)


def _sides(loops: Iterable[Sequence[Pt]]) -> list[Line]:
    return [s for loop in loops for s in pairwise((*loop, loop[0]))]


def _places(c: Sequence[Pt]) -> list[Pt]:
    """Along a line, end to end."""
    out = [c[0]]
    for a, b in pairwise(c):
        n = max(1, math.ceil(math.dist(a, b) / STEP_M))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    return out


def _off(p: Pt, lines: Iterable[Line]) -> float:
    return min((g.distance_to_segment(p, s) for s in lines), default=math.inf)


def _nearest(p: Pt, s: Line) -> Pt:
    d = g.sub(s[1], s[0])
    k = min(1.0, max(0.0, g.dot(g.sub(p, s[0]), d) / max(g.dot(d, d), 1e-12)))
    return s[0][0] + d[0] * k, s[0][1] + d[1] * k


def _along(loops: Sequence[Sequence[Pt]], stair: Ring, walls: Sequence[Line]) -> float:
    """How much of a piece's edge runs along the stair, a rail or a string between them, and no wall."""
    beside, own = _sides([stair]), 0.0
    for a, b in _sides(loops):
        at = _places((a, b))
        own += sum(math.dist(p, q) for p, q in pairwise(at) if _off(m := g.midpoint(p, q), beside) <= RAIL_M and _off(m, walls) > SAME_M)
    return own


def _shared(a: Sequence[Sequence[Pt]], b: Sequence[Sequence[Pt]]) -> float:
    return g.shared_area([list(x) for x in a], [list(x) for x in b])


def _fills(corners: Sequence[Pt], loops: Sequence[Ring]) -> bool:
    """A crossed box and a piece are one place: half of either lies in the other."""
    both = _shared([corners], loops)
    return both >= 0.5 * g.shoelace_area(list(corners)) or both >= 0.5 * g.shared_area(loops, loops)


__all__ = ["CLOSED", "LABELS", "Door", "Face", "Hole", "Space", "pieces", "settle"]
