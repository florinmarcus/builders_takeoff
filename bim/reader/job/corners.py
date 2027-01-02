"""Outside walls that meet at a corner, both run to where their middle lines cross, so that the BIM model can judge whether they
close; and scraps, found or traced, that a longer outside wall covers left out. Plain geometry in metres, no drawing and no AI
(design: architecture/design/reader-walls.md, "Outside corners").
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from types import SimpleNamespace

from bim.bimmodel import geometry as g
from bim.bimmodel import rules
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import BESIDE_DEG, JOIN_M
from bim.reader.job.meets import is_none
from bim.reader.job.settle import Strip

CORNER_DEG = 30.0             # two middle lines nearer than this in direction are no corner: where they cross is not known well
End = tuple[str, int]


@dataclass(frozen=True)
class Corner:
    """Two ends run to one point; `by`: how much longer (or shorter, below 0) each wall's middle became, m."""
    ends: tuple[End, End]
    at: Pt
    by: tuple[float, float]


@dataclass(frozen=True)
class Loose:
    """An outside wall's end that is at no corner. `why`: what the reader sees there; `to`: the wall it is about, if any."""
    end: End
    at: Pt
    why: str
    to: str | None = None


@dataclass(frozen=True)
class Outside:
    walls: tuple[Strip, ...]
    corners: tuple[Corner, ...]
    covered: tuple[tuple[str, str], ...]        # (the scrap, the longer wall it is part of)
    loose: tuple[Loose, ...]


def corners(walls: Sequence[Strip], others: Sequence[Strip] = ()) -> Outside:
    """The outside walls, in their order, each corner's two ends at one point: the outer faces meet, and the inner faces. A corner
    is one end that stops at the side of another wall, or in it, right at that wall's own end. No face leaves its line. An end that
    meets no other, more than one, or a wall that runs on past it is left as it was, and listed. `others`: the other walls held; a corner
    is not made where the BIM model's own rule (`no-crossing`) would then refuse a wall it takes as it was measured."""
    scraps = {s.id: long for s in walls if not s.kept and (long := _part_of(s, walls))}
    while True:
        out = _joined([w for w in walls if w.id not in scraps], others)
        solid = [_body(w) for w in out.walls]
        apart = [s for s in walls if s.id in scraps and not _covered(s, solid)]
        if not apart:
            return replace(out, covered=tuple(scraps.items()))
        del scraps[max(apart, key=_long).id]                  # in line with a longer wall, and no part of it: a wall of its own


def _joined(walls: list[Strip], others: Sequence[Strip]) -> Outside:
    ends = [(w, k) for w in walls for k in (0, 1)]
    met: dict[End, list[tuple[Strip, int, Pt | None]]] = {(w.id, k): [] for w, k in ends}
    past: dict[End, str] = {}
    for w, k in ends:
        for o in walls:
            if o.id == w.id or _off(_cap(w, k), o) > JOIN_M:
                continue
            j = min((0, 1), key=lambda j, o=o, w=w, k=k: g.segment_distance(_cap(w, k), _cap(o, j)))
            if g.angle_between_deg(_axis(w), _axis(o)) <= CORNER_DEG:
                if g.segment_distance(_cap(w, k), _cap(o, j)) <= JOIN_M:
                    _meets(met, w, k, o, j, None)
                continue
            at = _cross(_axis(w), _axis(o))
            if _reaches(w, k, at, o) and _reaches(o, j, at, w):
                _meets(met, w, k, o, j, at)
            else:
                past[w.id, k] = o.id
    now, made, loose, done = {w.id: w for w in walls}, [], [], set()
    for w, k in ends:
        here, middle = met[w.id, k], _axis(w)[k]
        if len(here) != 1:
            why = f"{len(here)} walls meet it" if here else "the wall it stops at runs on past it" if (w.id, k) in past else "it meets no outside wall"
            loose.append(Loose((w.id, k), middle, why, past.get((w.id, k)) if not here else None))
            continue
        o, j, at = here[0]
        if at is not None and (w.kept or o.kept):
            loose.append(Loose((w.id, k), middle, "a new wall, held with its type", o.id))
            continue
        if at is None:
            if math.dist(middle, _axis(o)[j]) > JOIN_M:
                loose.append(Loose((w.id, k), middle, "the middle line steps to the next wall", o.id))
            continue
        if (w.id, k) in done:
            continue
        if len(met[o.id, j]) != 1:
            loose.append(Loose((w.id, k), middle, "the wall it meets there meets another too", o.id))
            continue
        done |= {(w.id, k), (o.id, j)}
        a, b = _mitred(now[w.id], k, now[o.id], j)
        third = next((x.id for x in others if any(_lies_on(new, x) and not _lies_on(old, x) for new, old in ((a, now[w.id]), (b, now[o.id])))), None)
        if third:
            loose += [Loose((w.id, k), middle, "another wall stands in the corner", third),
                      Loose((o.id, j), _axis(o)[j], "another wall stands in the corner", third)]
            continue
        by = (_long(a) - _long(now[w.id]), _long(b) - _long(now[o.id]))
        now[w.id], now[o.id] = a, b
        made.append(Corner(((w.id, k), (o.id, j)), at, by))
    return Outside(tuple(now[w.id] for w in walls), tuple(made), (), tuple(loose))


def _meets(met, w: Strip, k: int, o: Strip, j: int, at: Pt | None) -> None:
    for a, b in (((w, k), (o, j)), ((o, j), (w, k))):
        if not any((x.id, n) == (b[0].id, b[1]) for x, n, _ in met[a[0].id, a[1]]):
            met[a[0].id, a[1]].append((*b, at))


def _reaches(w: Strip, k: int, at: Pt, o: Strip) -> bool:
    """The end stands where a corner leaves it: anywhere across the other wall's thickness, or a join short of it or past it."""
    lean = math.radians(g.angle_between_deg(_axis(w), _axis(o)))
    return math.dist(_axis(w)[k], at) <= (_thick(o) / 2 + _thick(w) / 2 * math.cos(lean)) / math.sin(lean) + JOIN_M


def _mitred(w: Strip, k: int, o: Strip, j: int) -> tuple[Strip, Strip]:
    """The inner faces cut each other, and the outer faces."""
    def far(s: Strip, n: int) -> Pt:
        return _axis(s)[1 - n]
    inner_w, outer_w = sorted((0, 1), key=lambda f: g.distance_to_line(far(o, j), _faces(w)[f]))
    inner_o, outer_o = sorted((0, 1), key=lambda f: g.distance_to_line(far(w, k), _faces(o)[f]))
    a, b = list(_faces(w)), list(_faces(o))
    for f, h in ((inner_w, inner_o), (outer_w, outer_o)):
        x = _cross(_faces(w)[f], _faces(o)[h])
        a[f] = (x, a[f][1]) if k == 0 else (a[f][0], x)
        b[h] = (x, b[h][1]) if j == 0 else (b[h][0], x)
    return replace(w, face_a=a[0], face_b=a[1]), replace(o, face_a=b[0], face_b=b[1])


def _part_of(s: Strip, walls: Sequence[Strip]) -> str | None:
    """The nearest longer wall in whose thickness the strip lies, seen along that wall."""
    mine = [w for w in walls if w.id != s.id and _long(w) > _long(s) and g.angle_between_deg(_axis(w), _axis(s)) <= BESIDE_DEG
            and all(abs(_side(p, w)) <= _thick(w) / 2 + JOIN_M for p in _body(s))]
    return min(mine, key=lambda w: min(g.segment_distance(_cap(w, k), f) for k in (0, 1) for f in _faces(s))).id if mine else None


def _lies_on(s: Strip, x: Strip) -> bool:
    start, end = _axis(x)
    there = SimpleNamespace(id=x.id, start=start, end=end, thickness=_thick(x))
    return rules.no_crossing(_axis(s), _thick(s), [there], lambda *_: ()) is not None


def _covered(s: Strip, solid: list[list[Pt]]) -> bool:
    """The strip, but for a join all round it, lies in these bodies."""
    inside = g.drawn_in(_body(s), JOIN_M)
    if not inside:
        return True
    left, _ = g.area_where([[inside], *([b] for b in solid)], lambda x: x[0] and not any(x[1:]))
    return left <= JOIN_M * JOIN_M


def _faces(w: Strip) -> tuple[Line, Line]:
    return w.face_a, w.face_b


def _axis(w: Strip) -> Line:
    return g.midpoint(w.face_a[0], w.face_b[0]), g.midpoint(w.face_a[1], w.face_b[1])


def _long(w: Strip) -> float:
    return g.length(_axis(w))


def _cap(w: Strip, k: int) -> Line:
    return w.face_a[k], w.face_b[k]


def _body(w: Strip) -> list[Pt]:
    return [w.face_a[0], w.face_a[1], w.face_b[1], w.face_b[0]]


def _thick(w: Strip) -> float:
    """From face a to the middle of face b; one left with no length is a point (W1.553), and the BIM model refuses the wall."""
    return math.dist(g.midpoint(*w.face_b), w.face_a[0]) if is_none((w.face_a, w.face_a)) else g.distance_to_line(g.midpoint(*w.face_b), w.face_a)


def _side(p: Pt, w: Strip) -> float:
    return g.distance_to_line(p, _axis(w))


def _off(cap: Line, o: Strip) -> float:
    pts = _body(o)
    return 0.0 if g.point_in(g.midpoint(*cap), [pts]) else min(
        g.segment_distance(cap, (p, pts[(i + 1) % 4])) for i, p in enumerate(pts))


def _cross(s: Line, t: Line) -> Pt:
    """Where the two endless lines cross."""
    d, e = g.sub(s[1], s[0]), g.sub(t[1], t[0])
    k = g.cross(g.sub(t[0], s[0]), e) / g.cross(d, e)
    return (s[0][0] + d[0] * k, s[0][1] + d[1] * k)


__all__ = ["Corner", "Loose", "Outside", "corners"]
