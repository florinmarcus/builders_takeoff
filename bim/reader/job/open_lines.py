"""How far an "open between rooms" line goes, and the wall an edge lies along. Plain geometry in metres, no drawing and no AI
(design: architecture/design/reader-rooms.md, "Open lines and edges along a wall").
"""
from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Basis, Edge, Line, Pt, Wall
from bim.bimmodel.regions import (
    REACH_M,
    ClosingLine,
    Pier,
    Region,
    empty_regions,
    region_at,
)
from bim.bimmodel.room_rules import AREA_PCT, FIT_M, TOUCH_M
from bim.bimmodel.rules import MIN_FACE_M, PARALLEL_DEG
from bim.reader.job.doors import ALONG_DEG, Swing
from bim.reader.job.doors import BESIDE_M as DOOR_OFF_M

DOORS_M = 2.0                 # an opening in a wall is no wider than this: two door leaves of 1 m, open
NARROW_M = 0.6                # a leaf under this is narrower than a door one walks through: hung on no wall, its curve is a bath's end, or a basin's
GAPS = ("open", "other", "assumed")      # the edges a line across a gap makes
LOOKS = 20                    # a wall seen twice is looked at in as many places along it
BESIDE_M = 0.01              # this far across an open edge is the space on its other side
NO_BODY_M2 = 1e-6           # a body smaller than a square mm is none: two faces on one line, but for the rounding of our own sums


@dataclass(frozen=True)
class Printed:
    """What the sheet prints inside a space: how many names, and the area to check it against, if any. `other`: a text or an area
    stands in it that code could not give to a name, so it may be a room of its own."""
    names: int
    area: float | None = None
    other: bool = False


@dataclass(frozen=True)
class Split:
    """An open line that nothing printed settles. Rooms are places in the list of spaces. `sides`: the rooms on both sides (one,
    where the other side is no closed space; more, where others end at the line); `marked`: those with nothing printed to check them. `whole`: the rooms joined
    to these by open lines, and `area` what they measure together, m2; none where another edge of theirs is not sure,
    or one of them does not fit its printed area."""
    line: str
    sides: tuple[int, ...]
    marked: tuple[int, ...]
    whole: tuple[int, ...]
    area: float | None


@dataclass(frozen=True)
class Seen:
    """What the reading saw and the BIM model does not hold: walls, each by its two faces, face b running as face a does; the doors' curves; and how `near`,
    in metres, a place of a wall seen is known."""
    walls: Mapping[str, tuple[Line, Line]] = field(default_factory=dict)
    doors: Sequence[Swing] = ()
    near: float = 0.0


@dataclass(frozen=True)
class Kept:
    """A line that would go, but for a sign of a wall or a door on it. `sides`: the two spaces, by place in the list; `why`: the sign."""
    line: ClosingLine
    sides: tuple[int, int]
    why: str


@dataclass(frozen=True)
class Opened:
    """`gone`: the stretches of lines taken away. `joined`: those of them that no printed area proves (W1.336, W1.349)."""
    regions: tuple[Region, ...]
    gone: tuple[Line, ...]
    joined: tuple[Line, ...] = ()
    kept: tuple[Kept, ...] = ()


def open_lines(walls: Sequence[Wall], lines: Sequence[ClosingLine], piers: Sequence[Pier],
               printed: Callable[[Region], Printed], standing: Sequence[ClosingLine] = (),
               seen: Seen | None = None) -> Opened:
    """The spaces between the walls, once each line of ours that cuts a room is taken away there. `lines`: drawn by code from a wall's
    end; `standing`: those that something on the paper stands for, never taken. `seen`: what tells that a
    line stands where a wall or a door is: it stays, whatever a print says (W1.349).
    First what the sheet proves: the room alone does not fit its printed area, it and a nameless piece together do, and neither has
    another it would fit with. Then what no print settles (W1.336, W1.349): `_loose`."""
    lines, standing, gone, joined, seen = list(lines), list(standing), [], [], seen or Seen()
    seen = replace(seen, doors=[d for d in seen.doors if _is_door(d, [*((w.face_a, w.face_b) for w in walls), *seen.walls.values()])])
    while True:
        regions = empty_regions(walls, [*lines, *standing], piers)
        said = [printed(r) for r in regions]
        whole = []
        for i, r in enumerate(regions):
            if said[i].names:
                continue
            said_open = [c for c in lines if c.kind == "open"]
            beside = [k for k, o in enumerate(regions) if k != i and said[k].names and said[k].area is not None
                      and not fits(o.area, said[k].area) and _shared(r, o, said_open)]
            whole += [(i, k) for k in beside if fits(regions[k].area + r.area, said[k].area)]

        def signs(pair: tuple[int, int], on: Sequence[ClosingLine], regions=regions, lines=tuple(lines)) -> list[Kept]:
            cut = [s for _, s in _shared(regions[pair[0]], regions[pair[1]], lines)]
            left = [piece for c in lines for piece in _without(c, cut)]
            return [Kept(c, pair, why) for c, s in _shared(regions[pair[0]], regions[pair[1]], on) if (
                why := _sign(pair, s, regions, seen, lambda more: empty_regions(walls, [*left, *standing], [*piers, *more])))]
        
        fit = {p: signs(p, lines) for p in whole if sum(p[0] == a or p[1] == b for a, b in whole) == 1}
        sure, kept = next((p for p, why in fit.items() if not why), None), []
        proven = sure is not None
        if sure is None:
            sure, more = _loose(regions, said, walls, lines, signs)
            kept = list(dict.fromkeys([*(replace(k, sides=tuple(sorted(k.sides))) for x in fit.values() for k in x), *more]))
        if sure is None:
            return Opened(tuple(regions), tuple(gone), tuple(joined), tuple(kept))
        cut = [s for _, s in _shared(regions[sure[0]], regions[sure[1]], lines)]
        left = [piece for c in lines for piece in _without(c, cut)]
        if left == lines:                                     # nothing to take: never round again on the same lines
            return Opened(tuple(regions), tuple(gone), tuple(joined))
        gone += cut
        joined += [] if proven else cut
        lines = left


def _loose(regions: Sequence[Region], said: Sequence[Printed], walls: Sequence[Wall], lines: Sequence[ClosingLine],
           signs: Callable[[tuple[int, int], Sequence[ClosingLine]], list[Kept]]) -> tuple[tuple[int, int] | None, list[Kept]]:
    """Two spaces with nothing between them but a line of ours that closes no opening in a wall; and the lines that part two such spaces only
    because a wall or a door was seen on one of them (W1.349). Where the AI calls it open and what the two share of it is wider than any
    door, it never parts them, whatever is printed on either side (W1.349): a space ends at walls. Any other line goes only where no area
    is printed for either, and one of them has no name and nothing in it that could be one. A nameless space beside a room that is short
    of its printed area may be that room's: there it stays."""
    loose = [c for c in lines if not in_a_wall(c, walls)]
    beside = {(i, k): shared for i, r in enumerate(regions) for k, o in enumerate(regions) if i < k and (shared := _shared(r, o, loose))}
    short = {n for n, (r, s) in enumerate(zip(regions, said, strict=True)) if s.area is not None and r.area < s.area and not fits(r.area, s.area)}
    kept = []
    for (i, k), shared in beside.items():
        nameless = [n for n in (i, k) if not said[n].names and not said[n].other]
        free = nameless and said[i].area is None and said[k].area is None and not any(
            n in pair and short & set(pair) - {n} for n in nameless for pair in beside)
        if not free and not any(c.kind == "open" and math.dist(*s) > DOORS_M + FIT_M for c, s in shared):
            continue
        if not (why := signs((i, k), loose)):
            return (i, k), []
        kept += why
    return None, kept


def _sign(pair: tuple[int, int], stretch: Line, regions: Sequence[Region], seen: Seen, without: Callable[[Sequence[Pier]], list[Region]]) -> str | None:
    """The sign on this stretch that something parts its two sides: a wall seen and not held that lies along it, or that meets it and would
    part the two, once joined, if it stood; or a door's leaf that shuts along it. `without`: the spaces with these two joined, and more
    bodies among them. A wall that meets the line and ends free parts nothing: that is no sign."""
    for i, (a, b) in seen.walls.items():
        middle = g.midpoint(a[0], b[0]), g.midpoint(a[1], b[1])
        body = [*a, *b[::-1]]
        n = g.length(stretch)
        on = [t for t in ((m + 0.5) / LOOKS for m in range(LOOKS)) if _off(_point(stretch, n * t), body) <= seen.near]
        if on and g.angle_between_deg(stretch, middle) <= ALONG_DEG and len(on) * n / LOOKS > 2 * seen.near:
            return f"{i}, a wall the reading saw, lies there and is not held"
        if _off_line(stretch, body) <= seen.near and _parts(pair, regions, _longer(a, b, seen.near), seen.near, without):
            return f"{i}, a wall the reading saw, ends or crosses there, parts this space and is not held"
    if any(g.angle_between_deg(stretch, (d.hinge, shut)) <= ALONG_DEG and max(g.distance_to_segment(p, stretch) for p in (d.hinge, shut)) <= DOOR_OFF_M
           for d in seen.doors for shut in d.ends):
        return "a door is drawn that shuts there"
    return None


def _is_door(d: Swing, walls: Sequence[tuple[Line, Line]]) -> bool:
    """Whether a curve of a door's size may tell of a wall we missed: its leaf is as wide as a door's, or it hangs on a wall, held or seen. Whether the
    leaf itself is drawn tells nothing: a bath's end passes that as well as dashed doors do."""
    return d.radius >= NARROW_M or any(_off(d.hinge, (*a, *b[::-1])) <= DOOR_OFF_M for a, b in walls)


def _parts(pair: tuple[int, int], regions: Sequence[Region], body: tuple[Pt, ...], near: float, without: Callable[[Sequence[Pier]], list[Region]]) -> bool:
    """Does the space these two make fall apart, if this wall stood in it? What is thinner than `near` is a slit beside a wall, no space.
    A wall whose two faces lie on one line or cross cannot be stood there: nobody can tell, so it stays a sign (W1.553)."""
    if not _is_body(body):
        return True
    inside = _middle(regions[pair[0]])
    whole = next((r for r in without(()) if g.point_in(inside, r.points)), None)
    if whole is None:
        return False
    pieces = [r for r in without((Pier("seen", body),)) if 2 * r.area > near * sum(g.length((e.start, e.end)) for loop in r.loops for e in loop)]
    return sum(g.point_in(_middle(r), whole.points) for r in pieces) > 1


def _is_body(c: tuple[Pt, ...]) -> bool:
    a, b, d, e = c
    return g.shoelace_area([*c]) > NO_BODY_M2 and not g.crossing_point((a, b), (d, e)) and not g.crossing_point((b, d), (e, a))


def _middle(r: Region) -> Pt:
    return g.area_where([r.points], all)[1]


def _longer(a: Line, b: Line, by: float) -> tuple[Pt, ...]:
    """The corners of a wall run on at both ends: where a wall seen ends is known no better."""
    a, b = ((_point(f, -by), _point(f, g.length(f) + by)) for f in (a, b))
    return (*a, *b[::-1])


def _off(p: Pt, body: Sequence[Pt]) -> float:
    return 0.0 if g.point_in(p, [body]) else min(g.distance_to_segment(p, (q, body[(n + 1) % len(body)])) for n, q in enumerate(body))


def _off_line(s: Line, body: Sequence[Pt]) -> float:
    return min(_off(g.midpoint(*s), body), *(g.segment_distance(s, (q, body[(n + 1) % len(body)])) for n, q in enumerate(body)))


def no_length(faces: tuple[Line, Line]) -> bool:
    """A face too short for the BIM model: no wall was read there, and nothing can be measured along it."""
    return min(map(g.length, (*faces, (g.midpoint(faces[0][0], faces[1][0]), g.midpoint(faces[0][1], faces[1][1]))))) < MIN_FACE_M


def not_held(seen: Mapping[str, tuple[Line, Line]], held: Sequence[Wall]) -> dict[str, tuple[Line, Line]]:
    """The walls `seen`, each by its two faces, that are not in the BIM model; one that lies for half its length or more in walls
    that are held is one of those, seen twice, and no wall of its own. Nor is one with `no_length`: the caller names it."""
    bodies = [[(*w.face_a, *w.face_b[::-1])] for w in held]
    out = {}
    for i, (a, b) in ((i, f) for i, f in seen.items() if not no_length(f)):
        middle = g.midpoint(a[0], b[0]), g.midpoint(a[1], b[1])
        looks = [_point(middle, g.length(middle) * (n + 0.5) / LOOKS) for n in range(LOOKS)]
        if 2 * sum(any(g.point_in(p, body) for body in bodies) for p in looks) < LOOKS:
            out[i] = a, b
    return out


def _shared(r: Region, o: Region, lines: Sequence[ClosingLine]) -> list[tuple[ClosingLine, Line]]:
    """The stretches of these lines with one space on one side and the other on the other. One edge of a space may have two spaces behind
    it, so it is not the edge that counts but what both have of it. Two ends that face each other give two lines, a hair apart: both count."""
    mine, theirs = ([e for e in sum(x.loops, ()) if e.kind in GAPS and any(_on(e, c) for c in lines)] for x in (r, o))
    out = []
    for e, f in ((e, f) for e in mine for f in theirs if max(g.distance_to_line(p, (e.start, e.end)) for p in (f.start, f.end)) <= BESIDE_M):
        for c in (c for c in lines if _on(e, c) or _on(f, c)):
            way = (c.start, c.end)
            (a0, a1), (b0, b1) = (sorted(_along(p, way) for p in (x.start, x.end)) for x in (e, f))
            if min(a1, b1) - max(a0, b0) > FIT_M / 10:
                out.append((c, (_point(way, max(a0, b0)), _point(way, min(a1, b1)))))
    return out


def in_a_wall(line: ClosingLine, walls: Sequence[Wall]) -> bool:
    """It closes an opening in a wall: no wider than two door leaves, and a wall ends at each end of it that runs its way."""
    way = (line.start, line.end)
    return math.dist(*way) <= DOORS_M and all(any(
        math.dist(p, g.midpoint(w.face_a[at], w.face_b[at])) <= w.thickness and g.angle_between_deg(way, w.face_a) <= PARALLEL_DEG
        for w in walls for at in (0, 1)) for p in way)


def _on(e: Edge, c: ClosingLine) -> bool:
    return max(g.distance_to_segment(p, (c.start, c.end)) for p in (e.start, e.end)) <= FIT_M / 10


def splits(regions: Sequence[Region], outlines: Sequence[Sequence[Sequence[Edge]]], walls: Sequence[Wall],
           printed: Callable[[Region], Printed]) -> tuple[Split, ...]:
    """Each open line on the edge of a room with no printed area: where it stands is a judgement, so what the room measures
    is one too. `outlines`: the same spaces' edges once those along a wall name it. Each open
    line needs its own id; one that lies along a wall all the way, or was taken away, is on no edge and is left out."""
    basis = {w.id: w.basis for w in walls}
    given = [printed(r).area for r in regions]
    beside: dict[str, set[int]] = {}
    for i, e in ((i, e) for i, loops in enumerate(outlines) for loop in loops for e in loop if e.kind == "open"):
        if not e.id:
            raise ValueError("an open line needs its own id: it is asked about by it")
        beside.setdefault(e.id, set()).add(i)
    unsure = {i for i, loops in enumerate(outlines) for loop in loops for e in loop if e.kind == "assumed" or (
        e.kind == "open" and across(e, regions) is None) or (
            e.kind in ("wall", "end") and basis[e.id or ""] is Basis.ASSUMED)}
    unsure |= {i for i, a in enumerate(given) if a is not None and not fits(regions[i].area, a)}
    out = []
    for line, at in beside.items():
        sides = tuple(sorted(at))
        marked = tuple(i for i in sides if given[i] is None)
        if not marked:
            continue
        whole = set(sides)
        while more := {i for rooms in beside.values() if whole & rooms for i in rooms} - whole:
            whole |= more
        out.append(Split(line, sides, marked, tuple(sorted(whole)),
                         None if whole & unsure else sum(regions[i].area for i in whole)))
    return tuple(out)


def fits(area: float, printed: float | None) -> bool:
    """The printed area says the space is the whole room."""
    return printed is not None and abs(area - printed) <= printed * AREA_PCT / 100


def across(e: Edge, regions: Sequence[Region]) -> int | None:
    """The space on the other side of an edge: a region's edges run with the region on their left."""
    m, d = g.midpoint(e.start, e.end), g.sub(e.end, e.start)
    n = math.hypot(*d)
    there = region_at(regions, (m[0] + d[1] / n * BESIDE_M, m[1] - d[0] / n * BESIDE_M))
    return None if there is None else next(i for i, r in enumerate(regions) if r is there)


def _without(c: ClosingLine, cut: Sequence[Line]) -> list[ClosingLine]:
    """What is left of an open line without the stretches of it that go. An end made by a cut runs on a little, past the line
    or the body it ends on: rounded to the grid it could fall short of it."""
    n, on = math.dist(c.start, c.end), []
    for s in cut:
        if max(g.distance_to_line(p, (c.start, c.end)) for p in s) <= FIT_M / 10:
            t0, t1 = sorted(_along(p, (c.start, c.end)) for p in s)
            if min(t1, n) - max(t0, 0.0) > FIT_M / 10:
                on.append((t0, t1))
    if not on:
        return [c]
    left, at = [], 0.0
    for t0, t1 in [*sorted(on), (n, n)]:
        if t0 - at > FIT_M:
            left.append(replace(c, start=_point((c.start, c.end), max(at - REACH_M, 0.0)),
                                end=_point((c.start, c.end), min(t0 + REACH_M, n))))
        at = max(at, t1)
    return left


def along_walls(loops: Sequence[Sequence[Edge]], walls: Sequence[Wall]) -> tuple[tuple[Edge, ...], ...]:
    """The same outline: a stretch of an edge that names no wall, but lies along a held wall's face or end, names that wall. An edge
    with no length to the BIM model (`TOUCH_M`: two walls' corners rounded to the grid) goes, and the next one starts at its start."""
    sides = [(s, kind, w.id, face) for w in walls for s, kind, face in (
        (w.face_a, "wall", "a"), (w.face_b, "wall", "b"), ((w.face_a[0], w.face_b[0]), "end", None),
        ((w.face_a[1], w.face_b[1]), "end", None))]
    return tuple(_no_scraps([piece for e in loop for piece in _named(e, sides)]) for loop in loops)


def _no_scraps(loop: Sequence[Edge]) -> tuple[Edge, ...]:
    out = list(loop)
    while len(out) > 3 and (n := next((n for n, e in enumerate(out) if math.dist(e.start, e.end) <= TOUCH_M), None)) is not None:
        after = (n + 1) % len(out)
        out[after] = replace(out[after], start=out[n].start)
        del out[n]
    return tuple(out)


def _named(e: Edge, sides) -> list[Edge]:
    if e.kind not in ("open", "assumed", "other"):
        return [e]
    line = (e.start, e.end)
    n = math.dist(*line)
    for side, kind, i, face in sides:
        if max(g.distance_to_line(p, side) for p in line) > FIT_M:
            continue
        t0, t1 = sorted(_along(p, line) for p in side)
        t0, t1 = max(t0, 0.0), min(t1, n)
        if t1 - t0 <= FIT_M:
            continue
        t0, t1 = 0.0 if t0 <= FIT_M / 10 else t0, n if n - t1 <= FIT_M / 10 else t1
        p, q = e.start if t0 == 0.0 else _point(line, t0), e.end if t1 == n else _point(line, t1)
        before = [] if t0 == 0.0 else _named(replace(e, end=p), sides)
        after = [] if t1 == n else _named(replace(e, start=q), sides)
        return [*before, Edge(p, q, kind, i, face), *after]
    return [e]


def _along(p: Pt, line: Line) -> float:
    return g.dot(g.sub(p, line[0]), g.sub(line[1], line[0])) / math.dist(*line)


def _point(line: Line, t: float) -> Pt:
    d, n = g.sub(line[1], line[0]), math.dist(*line)
    return (line[0][0] + d[0] / n * t, line[0][1] + d[1] / n * t)


__all__ = ["DOORS_M", "across", "Kept", "Opened", "Printed", "Seen", "Split", "along_walls", "in_a_wall", "no_length", "not_held", "open_lines", "splits"]
