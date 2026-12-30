"""An outside door or a wide window traced as a thin wall: a wall as thick as the walls it ends on, all opening. Plain geometry in metres, no
drawing and no AI; the openings come from the openings step (design: architecture/design/bim-reader-job.md, "A wall that is all opening").
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.bimmodel.rules import JOIN_M
from bim.reader.job.corners import CORNER_DEG, _axis, _body, _cap, _faces, _long, _off, _thick
from bim.reader.job.settle import Strip

FILLS = 0.80                    # an opening this much of the piece's length: seen in 2 places, a guess
THIN = 0.75                     # and the piece no more than this of the thinner wall it ends on: seen in 2 places (0.15 and 0.51), a guess


@dataclass(frozen=True)
class Placed:
    """An opening the openings step found: its middle on the plan, and its width as drawn."""
    at: Pt
    width: float


@dataclass(frozen=True)
class Made:
    """The wall that now stands for the piece, how thick the piece was drawn, and the walls it ends on."""
    wall: Strip
    was: float
    ends_on: tuple[str, str]


def all_opening(walls: Sequence[Strip], openings: Sequence[Placed]) -> list[Made]:
    """Each piece that is all opening and thinner than the walls it ends on, as thick as the thinner of them and laid where they stand: on
    their faces where they run in line with it; where they stand across it, at the back of a porch, from its own inner face out along them."""
    out = []
    for w in walls:
        if w.kept or sum(min(o.width, _long(w)) for o in openings if g.point_in(o.at, [_body(w)]) or g.distance_to_segment(o.at, _axis(w)) <= JOIN_M) < FILLS * _long(w):
            continue
        ends = [_ends_on(w, k, walls) for k in (0, 1)]
        if None in ends or _thick(w) > THIN * (thick := min(map(_thick, ends))):
            continue
        faces = _in_line(w, *ends) or _across(w, *ends, thick)
        if faces:
            out.append(Made(replace(w, face_a=faces[0], face_b=faces[1]), _thick(w), (ends[0].id, ends[1].id)))
    return out


def _ends_on(w: Strip, k: int, walls: Sequence[Strip]) -> Strip | None:
    """The one wall an end of the piece touches; two are no clear end."""
    near = [o for o in walls if o.id != w.id and _off(_cap(w, k), o) <= JOIN_M]
    return near[0] if len(near) == 1 else None


def _in_line(w: Strip, one: Strip, two: Strip):
    """The faces of the two walls, run through where the piece stands; none where they do not run its way, on the same two lines."""
    if any(g.angle_between_deg(_axis(o), _axis(w)) > CORNER_DEG for o in (one, two)):
        return None
    n = _square(w)
    left, right = ([max(_faces(o), key=lambda f, side=side: side * g.dot(f[0], n)) for o in (one, two)] for side in (1, -1))       # the same side of both walls
    if any(g.distance_to_line(p, a) > JOIN_M for a, b in (left, right) for p in b):
        return None
    mine = sorted(_faces(w), key=lambda f: g.dot(f[0], n))
    new = {mine[1]: left, mine[0]: right}
    return tuple((_on(f[0], new[f][0]), _on(f[1], new[f][1])) for f in _faces(w))


def _across(w: Strip, one: Strip, two: Strip, thick: float):
    """From the piece's face on the walls' far side, along both of them; none where they do not both stand across it, on the same side."""
    if any(g.angle_between_deg(_axis(o), _axis(w)) <= CORNER_DEG for o in (one, two)):
        return None
    a, n = _axis(w)[0], _square(w)
    sides = [g.dot(g.sub(g.midpoint(*_axis(o)), a), n) for o in (one, two)]
    if min(map(abs, sides)) <= JOIN_M or (sides[0] > 0) != (sides[1] > 0):
        return None
    way = 1 if sides[0] > 0 else -1
    back, front = sorted((0, 1), key=lambda f: way * g.dot(g.sub(_faces(w)[f][0], a), n))
    new = tuple((p[0] + way * thick * n[0], p[1] + way * thick * n[1]) for p in _faces(w)[back])
    return (_faces(w)[back], new) if back == 0 else (new, _faces(w)[back])


def _square(w: Strip) -> Pt:
    """The direction square to the piece."""
    a, b = _axis(w)
    return -(b[1] - a[1]) / _long(w), (b[0] - a[0]) / _long(w)


def _on(p: Pt, line) -> Pt:
    a, b = line
    d = g.sub(b, a)
    t = g.dot(g.sub(p, a), d) / g.dot(d, d)
    return a[0] + d[0] * t, a[1] + d[1] * t
