"""Wall ends that stop a slit short of the wall they meet, run on to its face. Plain geometry in metres, no drawing and no AI:
the AI only said, for the gap at that end, "already closed" (design: architecture/design/bim-reader-job.md, "Ends run on"), or "wall line
through an opening": then a stretch of its own spans the opening ("A wall runs on through its opening").
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt, Wall
from bim.bimmodel.regions import AHEAD_M
from bim.bimmodel.rules import CLEAR_M, EPS, JOIN_M, THICK_EXISTING_M
from bim.reader.job.door_openings import WIDE_M
from bim.reader.job.settle import Strip

SLIT_M = THICK_EXISTING_M[0]  # nothing thinner is a wall to the BIM model: so in a narrower gap no wall can have been missed
ACROSS_DEG = 30.0             # a side nearer than this to the wall's own direction is not a side it ends on
CLOSED = "already closed"
THROUGH = "wall line through an opening"


@dataclass(frozen=True)
class Ran:
    """An end run on to another wall's side: `by` along the middle of the wall, m; `at` which end of its faces, 0 or 1; `was` and `now` its middle point."""
    wall: str
    at: int
    to: str
    was: Pt
    now: Pt
    by: float


@dataclass(frozen=True)
class Slit:
    """An end within reach of another wall that stays as measured. `why`: no word, two words, a third wall, a wall that stops short, a new wall.
    `through`: its gap is labelled as an opening in the wall, and may be wide; `end`: which end, 0 or 1."""
    wall: str
    to: str
    at: Pt
    gap: float
    why: str
    through: bool = False
    end: int | None = None


@dataclass(frozen=True)
class Stretch:
    """The piece of a wall over an opening, from the end `at` (0 or 1) of the wall `of` to the wall `to`; `back`: the end of that wall it meets,
    where it is one in line. `by`: how far, m. Nobody drew or traced it: it is assumed."""
    wall: Strip
    of: str
    at: int
    to: str
    back: int | None
    by: float


@dataclass(frozen=True)
class Ends:
    walls: tuple[Strip, ...]
    ran: tuple[Ran, ...]
    left: tuple[Slit, ...]
    stretches: tuple[Stretch, ...] = ()


def strips_of(walls: Mapping[str, Wall], own: Mapping[str, str]) -> list[Strip]:
    """The walls a BIM model holds, each under the reading's own id for it; a new wall is held with its type, so it is kept."""
    return [Strip(own[i], w.face_a, w.face_b, kept=w.status == "new") for i, w in walls.items()]


def run_on(walls: Sequence[Strip], word: Callable[[str, int], str | None], leads: Callable[[str, int], str | None], inside: Collection[str] = ()) -> Ends:
    """`word`: what the AI said of the gap at a wall's end (0 or 1: which end of its faces); `leads`: the wall that gap leads to. An end is
    run on only where its word is "already closed". Where the other wall's end stands open at the same slit, and its own word was given
    for the gap back to this wall, that word must say so too, and a missing one is asked about; given for a gap that leads elsewhere, it is no word on this slit. Only the end moves, along the wall's own faces: each face stays on its line. Narrowest slit first.
    `inside`: the inside walls. An end of one whose gap is labelled an opening in the wall gets a stretch of its own over it."""
    out, ran, stretches = {w.id: _one_way(w) for w in walls}, [], []

    def far(w: Strip, at: int) -> bool:
        return w.id in inside and word(w.id, at) == THROUGH
    while True:
        slits = sorted(((s[0], w.id, at, s) for w in out.values() for at in (0, 1)
                        if (s := _ahead(w, at, list(out.values()), AHEAD_M if far(w, at) else SLIT_M))), key=lambda x: x[:3])
        left = []
        for gap, i, at, (_, to, side) in slits:
            w = out[i]
            if gap > SLIT_M:
                if gap < WIDE_M[0]:                           # no door is so narrow: a gap like any other
                    continue
                got = _over(w, at, gap, out[to], side, [o for o in out.values() if o.id not in (i, to)], word, leads)
                if isinstance(got, str):
                    left.append(Slit(i, to, g.midpoint(w.face_a[at], w.face_b[at]), gap, got, through=True, end=at))
                    continue
                stretches.append(got)
                out[got.wall.id] = got.wall
                break
            mine, other = word(i, at), _other_end(w, at, out[to], list(out.values()))
            theirs = word(to, other) if other is not None and leads(to, other) == i else mine
            cap = g.midpoint(w.face_a[at], w.face_b[at])
            if w.kept:
                left.append(Slit(i, to, cap, gap, "a new wall, held with its type"))
            elif mine == CLOSED and theirs == CLOSED:
                longer = _run_to(w, at, side)
                if not _lands(w, at, longer, side):
                    left.append(Slit(i, to, cap, gap, "the wall it meets stops part way across its end"))
                elif not _clear(w, at, longer, [o for o in out.values() if o.id not in (i, to)]):
                    left.append(Slit(i, to, cap, gap, "a third wall stands there"))
                else:
                    now = g.midpoint(longer.face_a[at], longer.face_b[at])
                    out[i] = longer
                    ran.append(Ran(i, at, to, cap, now, g.length((cap, now))))
                    break
            elif {mine, theirs} <= {CLOSED, None}:
                left.append(Slit(i, to, cap, gap, "no word for an end"))
            elif CLOSED in (mine, theirs):
                left.append(Slit(i, to, cap, gap, "the two ends' words disagree"))
        else:
            return Ends(tuple(out[w.id] for w in walls), tuple(ran), tuple(left), tuple(stretches))


def _over(w: Strip, at: int, gap: float, o: Strip, side: Line, others: Sequence[Strip], word: Callable[[str, int], str | None],
          leads: Callable[[str, int], str | None]) -> Stretch | str:
    """The stretch over the opening at this end, or why there is none."""
    if (meant := leads(w.id, at)) is not None and meant != o.id:
        return "another wall stands in the gap"
    if gap > WIDE_M[1]:
        return "wider than an opening"
    if w.kept:
        return "a new wall, held with its type"
    back = None
    if g.angle_between_deg(w.face_a, o.face_a) < ACROSS_DEG:
        if not _in_line(w, at, o):
            return "the wall ahead is not in line, or not as thick"
        back = min((0, 1), key=lambda k: g.segment_distance((w.face_a[at], w.face_b[at]), (o.face_a[k], o.face_b[k])))
        if leads(o.id, back) == w.id and word(o.id, back) != THROUGH:
            return "the two ends' words disagree"
    longer = _run_to(w, at, side)
    if not _lands(w, at, longer, side):
        return "the wall it meets stops part way across its end"
    if not _clear(w, at, longer, others):
        return "a third wall stands there"
    face_a, face_b = (w.face_a[at], longer.face_a[at]), (w.face_b[at], longer.face_b[at])
    return Stretch(Strip(f"{w.id}/on{at}", face_a, face_b), w.id, at, o.id, back, g.length((g.midpoint(face_a[0], face_b[0]), g.midpoint(face_a[1], face_b[1]))))


def _in_line(w: Strip, at: int, o: Strip) -> bool:
    """The other stretch's faces lie on this wall's own lines, and it is as thick, each within a join."""
    k = min((0, 1), key=lambda k: g.segment_distance((w.face_a[at], w.face_b[at]), (o.face_a[k], o.face_b[k])))
    ends, faces = (o.face_a[k], o.face_b[k]), (w.face_a, w.face_b)
    thick = [g.distance_to_line(f[0], e) for f, e in ((w.face_a, w.face_b), (o.face_a, o.face_b))]
    return abs(thick[0] - thick[1]) <= JOIN_M + EPS and any(
        all(g.distance_to_line(p, f) <= JOIN_M + EPS for p, f in zip(ends, order, strict=True)) for order in (faces, faces[::-1]))


def _one_way(w: Strip) -> Strip:
    """Both faces running the same way: an end is then one place on each."""
    a, b = w.face_a, w.face_b
    return w if g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) >= 0 else replace(w, face_b=(b[1], b[0]))


def _body(w: Strip) -> list[Pt]:
    a, b = w.face_a, w.face_b
    return [a[0], a[1], b[1], b[0]]


def _sides(w: Strip) -> list[Line]:
    pts = _body(w)
    return [(p, pts[(i + 1) % 4]) for i, p in enumerate(pts)]


def _off(w: Strip, at: int, o: Strip) -> float:
    """How far the end of w is from the other wall's body."""
    cap = (w.face_a[at], w.face_b[at])
    return 0.0 if g.point_in(g.midpoint(*cap), [_body(o)]) else min(g.segment_distance(cap, s) for s in _sides(o))


def _ahead(w: Strip, at: int, walls: Sequence[Strip], reach: float) -> tuple[float, str, Line] | None:
    """The first wall the end would meet if the wall ran on by at most `reach`, how far, and the side it would meet; None
    where the end meets a wall already (within a join), or none stands so near on its own line."""
    others = [o for o in walls if o.id != w.id]
    if any(_off(w, at, o) <= JOIN_M for o in others):
        return None
    ahead = [_on(f, at, reach) for f in (w.face_a, w.face_b)]
    best = None
    for o in others:
        for side in _sides(o):
            if g.angle_between_deg(w.face_a, side) < ACROSS_DEG:
                continue
            hits = [g.length((f[0], x)) for f in ahead if (x := g.crossing_point(f, side))]
            for p in side:                                    # a wall thinner than this one, ahead between its two faces
                d = _within(p, ahead)
                if d is not None:
                    hits.append(d)
            if hits and (best is None or (min(hits), o.id) < best[:2]):
                best = (min(hits), o.id, side)
    return best


def _within(p: Pt, ahead: list[Line]) -> float | None:
    """How far ahead of the end the point lies, when it lies in the strip the wall would run on through."""
    (a, a1), (b, _) = ahead
    u, across = g.sub(a1, a), g.sub(b, a)
    n = g.length(ahead[0])
    s, t = g.cross(g.sub(p, a), across) / g.cross(u, across), g.cross(u, g.sub(p, a)) / g.cross(u, across)
    return s * n if 0 <= s <= 1 and 0 <= t <= 1 else None


def _on(face: Line, at: int, by: float) -> Line:
    """From the face's end, on along its own line."""
    p, d = face[at], g.sub(face[at], face[1 - at])
    n = g.length(face)
    return p, (p[0] + d[0] / n * by, p[1] + d[1] / n * by)


def _other_end(w: Strip, at: int, o: Strip, walls: Sequence[Strip]) -> int | None:
    """The end of the other wall that stands open at the same slit, if one does."""
    cap = (w.face_a[at], w.face_b[at])
    near = [(g.segment_distance(cap, (o.face_a[k], o.face_b[k])), k) for k in (0, 1)]
    d, k = min(near)
    return k if d <= SLIT_M and all(_off(o, k, x) > JOIN_M for x in walls if x.id != o.id) else None


def _run_to(w: Strip, at: int, side: Line) -> Strip:
    """Both faces of that end on the other wall's side, each still on its own line."""
    def cut(face: Line) -> Line:
        d, e = g.sub(face[1], face[0]), g.sub(side[1], side[0])
        k = g.cross(g.sub(side[0], face[0]), e) / g.cross(d, e)
        x = (face[0][0] + d[0] * k, face[0][1] + d[1] * k)
        return (x, face[1]) if at == 0 else (face[0], x)
    return replace(w, face_a=cut(w.face_a), face_b=cut(w.face_b))


def _lands(w: Strip, at: int, longer: Strip, side: Line) -> bool:
    """A face that has to go further than a slit, at a slope, ends on the other wall and not in the open beside it."""
    return all(g.length((f[at], x[at])) <= SLIT_M or g.distance_to_segment(x[at], side) <= JOIN_M
               for f, x in ((w.face_a, longer.face_a), (w.face_b, longer.face_b)))


def _clear(w: Strip, at: int, longer: Strip, others: Sequence[Strip]) -> bool:
    """The stretch added runs through no other wall."""
    new = [w.face_a[at], longer.face_a[at], longer.face_b[at], w.face_b[at]]
    inside = g.drawn_in(new, CLEAR_M)
    return not inside or all(g.shared_area([inside], [_body(o)]) <= EPS for o in others)


__all__ = ["CLOSED", "SLIT_M", "THROUGH", "Ends", "Ran", "Slit", "Stretch", "run_on", "strips_of"]
