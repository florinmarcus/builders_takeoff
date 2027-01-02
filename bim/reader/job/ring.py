"""An open ring of outside walls cut another way: at its corners the outside walls go first, and a thicker stretch is a wall and a pier. Kept
only when the BIM model's own `walls-close` then finds one ring; else every wall stays as it was. Plain geometry in metres, no drawing and no AI
(design: architecture/design/reader-walls.md, "The ring shut").
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from types import SimpleNamespace

from bim.bimmodel import geometry as g
from bim.bimmodel import rules
from bim.bimmodel.elements import Pt, Refused
from bim.bimmodel.rules import BESIDE_DEG, JOIN_M, MIN_FACE_M
from bim.reader.job.corners import (
    CORNER_DEG,
    Corner,
    End,
    Outside,
    _axis,
    _cap,
    _cross,
    _faces,
    _lies_on,
    _long,
    _mitred,
    _off,
    _reaches,
    _thick,
    corners,
)
from bim.reader.job.meets import no_meeting
from bim.reader.job.settle import Strip


@dataclass(frozen=True)
class Change:
    """What the step did to a wall, and over which length, m. `to`: the wall it was done for."""
    what: str
    wall: str
    length: float
    to: str


@dataclass(frozen=True)
class Projection:
    """What a stretch of wall has more than the wall in line with it. `outside`: it stands on the outside of the ring, so the length round the
    outside is short of it by two depths (one where the stretch ends at a corner)."""
    wall: str
    corners: tuple[Pt, ...]
    outside: bool
    length: float
    depth: float


@dataclass(frozen=True)
class Ring:
    """`outside.walls` make one ring when `shut`. `others`: the other walls, some cut back; `inside`: stretches cut off outside walls."""
    outside: Outside
    others: tuple[Strip, ...]
    inside: tuple[Strip, ...] = ()
    piers: tuple[Projection, ...] = ()
    changes: tuple[Change, ...] = ()
    shut: bool = False


@dataclass(frozen=True)
class _Joint:
    """Two ends that meet. `past`: the end that runs on past the corner; `along`: the inside wall that gives the return between them."""
    a: End
    b: End
    past: End | None = None
    along: str | None = None
    in_line: bool = False


def shut(walls: Sequence[Strip], others: Sequence[Strip] = ()) -> Ring:
    """The walls with their corners made (`corners`), cut another way where the ring is still open and that closes it."""
    plain = corners(walls, others)
    as_is = Ring(plain, tuple(others), shut=_loop(plain.walls) is not None)
    if as_is.shut:
        return as_is
    scraps = {i for i, _ in plain.covered}
    return _another_way([w for w in walls if w.id not in scraps], others, plain) or as_is


def _another_way(walls: list[Strip], others: Sequence[Strip], plain: Outside) -> Ring | None:
    was = {w.id: w for w in (*walls, *others)}
    now, extra, ran = _levelled(walls)
    joints = _joints(now, others)
    if joints is None:
        return None
    rest: dict[str, Strip | None] = {x.id: x for x in others}
    level, inside, made, met = dict(now), [], [], []
    changes = [Change("thicker than the wall in line with it: the rest is a pier", i, _long(level[i]), to) for i, to, _ in extra] + ran
    for j in joints:
        if j.in_line:
            continue
        if any(now[i].kept for i, _ in (j.a, j.b)):
            return None
        if j.along:
            short = _return(now[j.a[0]], now[j.b[0]], rest[j.along])
            short = replace(short, id=_free_id(short.id, now))
            now[short.id] = short
            met += [(j.a, (short.id, 0)), (j.b, (short.id, 1))]
            changes.append(Change("two outside walls set apart: a short return on the inside wall's own faces", short.id, _long(short), j.along))
        else:
            met.append((j.a, j.b))
        if j.past:
            end, across = j.past, j.b if j.past == j.a else j.a
            piece = _beyond(level[end[0]], end[1], level[across[0]])
            if piece:
                inside.append(replace(piece, id=_free_id(piece.id, [x.id for x in inside])))
                changes.append(Change("runs on inside the ring: cut at the corner, the rest is an inside wall", end[0], _long(piece), across[0]))
    for a, b in met:
        before = now[a[0]], now[b[0]]
        now[a[0]], now[b[0]] = _mitred(before[0], a[1], before[1], b[1])
        made.append(Corner((a, b), _axis(now[a[0]])[a[1]], (_long(now[a[0]]) - _long(before[0]), _long(now[b[0]]) - _long(before[1]))))
    for a, b in met:
        for w, over in ((now[a[0]], now[b[0]]), (now[b[0]], now[a[0]])):
            for i, x in rest.items():
                if x is None or not _lies_on(w, x) or (w.id in was and _lies_on(was[w.id], x)):
                    continue
                if x.kept:
                    return None
                across = w if g.angle_between_deg(_axis(x), _axis(over)) <= CORNER_DEG else over       # it stops at the one it does not run along
                rest[i] = _cut_back(x, _axis(now[a[0]])[a[1]], across)
                gone = _long(x) - (_long(rest[i]) if rest[i] else 0)
                if gone > JOIN_M:
                    changes.append(Change("stands in the outside corner: cut back to the outside walls", i, gone, w.id))
    loop = _loop(list(now.values()))
    left = [x for x in rest.values() if x]
    if loop is None or not _sound(now, left, inside, was) or not all(
            g.point_in(g.midpoint(*_axis(s)), [loop]) for s in (*inside, *(x for x in left if x != was[x.id]))):
        return None
    piers = tuple(Projection(i, quad, not g.point_in(_middle(quad), [loop]), g.length(quad[:2]), g.distance_to_line(quad[0], quad[2:])) for i, _, quad in extra)
    return Ring(Outside(tuple(now.values()), tuple(made), plain.covered, ()), tuple(left), tuple(inside), piers, tuple(changes), True)


def _levelled(walls: Sequence[Strip]) -> tuple[dict[str, Strip], list[tuple[str, str, tuple[Pt, ...]]], list[Change]]:
    """Where two walls run on end to end and one face goes straight on while the other steps, the thicker one is made as thick as the thinner:
    (its id, the thinner one, the strip it had more). A wall that stopped at the face that stepped runs on to where that face is now."""
    now, extra, ran = {w.id: w for w in walls}, [], []
    todo = True
    while todo:                                               # each round makes a wall thinner, down to one of the few thicknesses read
        todo = False
        for w in walls:
            for o in walls:
                thick, thin = now[w.id], now[o.id]
                if w.id == o.id or thick.kept or (f := _stepping(thick, thin)) is None:
                    continue
                old = _faces(thick)[f]
                line = min(_faces(thin), key=lambda t, old=old: g.distance_to_line(g.midpoint(*t), old))
                if any(no_meeting(line, _cap(thick, k)) for k in (0, 1)):           # W1.553: an end cut along the face: it stays as read
                    continue
                new = tuple(_cross(line, _cap(thick, k)) for k in (0, 1))
                extra.append((w.id, o.id, (*old, new[1], new[0])))
                now[w.id] = replace(thick, face_a=new) if f == 0 else replace(thick, face_b=new)
                for x in [x for x in now.values() if x.id != w.id and not x.kept and g.angle_between_deg(_axis(x), old) > CORNER_DEG]:
                    for k in (0, 1):
                        if g.segment_distance(_cap(x, k), old) <= JOIN_M and max(g.distance_to_line(p, old) for p in _cap(x, k)) <= JOIN_M and not any(
                                no_meeting(h, new) for h in _faces(x)):
                            a, b = [tuple(_cross(h, new) if n == k else h[n] for n in (0, 1)) for h in _faces(x)]
                            now[x.id] = replace(x, face_a=a, face_b=b)
                            ran.append(Change("runs on through the pier to the wall behind it", x.id, _long(now[x.id]) - _long(x), w.id))
                todo = True
    return now, extra, ran


def _stepping(thick: Strip, thin: Strip) -> int | None:
    """Which face of the thick wall steps, where the two stand end to end, their middle lines do not meet and the other face runs straight on.
    Only a stretch shorter than the wall in line with it: a long wall is never cut down to a scrap."""
    if g.angle_between_deg(_axis(thick), _axis(thin)) > BESIDE_DEG or _thick(thick) <= _thick(thin) or _long(thick) >= _long(thin):
        return None
    k, j = min(((k, j) for k in (0, 1) for j in (0, 1)), key=lambda e: g.segment_distance(_cap(thick, e[0]), _cap(thin, e[1])))
    if g.segment_distance(_cap(thick, k), _cap(thin, j)) > JOIN_M or math.dist(_axis(thick)[k], _axis(thin)[j]) <= JOIN_M:
        return None
    if g.dot(g.sub(_axis(thick)[1 - k], _axis(thick)[k]), g.sub(_axis(thin)[1 - j], _axis(thin)[j])) > 0:
        return None                                           # side by side, not end to end
    off = [min(g.distance_to_line(p, face) for p in _cap(thin, j)) for face in _faces(thick)]
    straight = [d <= JOIN_M for d in off]
    return straight.index(False) if sum(straight) == 1 else None


def _joints(now: dict[str, Strip], others: Sequence[Strip]) -> list[_Joint] | None:
    """Every end with the one other end it meets: ends that touch first, then an end at the side of a wall that runs on, then two ends set apart
    at an inside wall. None when an end has no partner, or could have two."""
    free: set[End] = {(i, k) for i in now for k in (0, 1)}
    out: list[_Joint] = []
    for find in (_touching, _running_on, lambda w, k, o, j: _set_apart(w, k, o, j, others)):
        ends = sorted(free)
        found = [x for n, (i, k) in enumerate(ends) for (m, j) in ends[n + 1:] if i != m and (x := find(now[i], k, now[m], j))]
        found = [x for x in found if not any(_nearer(y, x, now) for y in found)]
        used = [e for x in found for e in (x.a, x.b)]
        if len(used) != len(set(used)):
            return None
        out += found
        free -= set(used)
    return None if free else out


def _touching(w: Strip, k: int, o: Strip, j: int) -> _Joint | None:
    if g.angle_between_deg(_axis(w), _axis(o)) <= CORNER_DEG:
        meets = math.dist(_axis(w)[k], _axis(o)[j]) <= JOIN_M
        return _Joint((w.id, k), (o.id, j), in_line=True) if meets else None
    at = _cross(_axis(w), _axis(o))
    near = min(_off(_cap(w, k), o), _off(_cap(o, j), w)) <= JOIN_M
    return _Joint((w.id, k), (o.id, j)) if near and _reaches(w, k, at, o) and _reaches(o, j, at, w) else None


def _running_on(w: Strip, k: int, o: Strip, j: int) -> _Joint | None:
    if g.angle_between_deg(_axis(w), _axis(o)) <= CORNER_DEG:
        return None
    at = _cross(_axis(w), _axis(o))
    for (s, n), (t, m) in (((w, k), (o, j)), ((o, j), (w, k))):
        if _off(_cap(s, n), t) <= JOIN_M and _reaches(s, n, at, t) and g.dot(g.sub(_axis(t)[0], at), g.sub(_axis(t)[1], at)) < 0:
            return _Joint((w.id, k), (o.id, j), past=(t.id, m))
    return None


def _nearer(y: _Joint, x: _Joint, now: dict[str, Strip]) -> bool:
    """The same end at the same wall, which runs on past it both ways: y leaves the shorter piece."""
    if not (x.past and y.past) or x.past[0] != y.past[0] or x.past == y.past or {x.a, x.b} - {x.past} != {y.a, y.b} - {y.past}:
        return False
    axis = _axis(now[x.past[0]])
    at = _cross(_axis(now[x.a[0]]), _axis(now[x.b[0]]))
    return math.dist(axis[y.past[1]], at) < math.dist(axis[x.past[1]], at)


def _set_apart(w: Strip, k: int, o: Strip, j: int, others: Sequence[Strip]) -> _Joint | None:
    """Two walls that run the same way and touch, with one inside wall that both ends touch. Both faces must step: where one goes
    straight on, the return between them has no length on that side, and `_sound` refuses it."""
    if g.angle_between_deg(_axis(w), _axis(o)) > BESIDE_DEG or g.segment_distance(_cap(w, k), _cap(o, j)) > JOIN_M:
        return None
    mine = [x for x in others if g.angle_between_deg(_axis(x), _axis(w)) > CORNER_DEG and all(_off(_cap(*e), x) <= JOIN_M for e in ((w, k), (o, j)))]
    return _Joint((w.id, k), (o.id, j), along=mine[0].id) if len(mine) == 1 else None


def _return(w: Strip, o: Strip, x: Strip) -> Strip:
    a, b = [tuple(_cross(f, _axis(s)) for s in (w, o)) for f in _faces(x)]
    return Strip(x.id + "/out", a, b)


def _beyond(s: Strip, n: int, across: Strip) -> Strip | None:
    """What the wall has past the far side of the wall that stops at it; none when that is no more than a join."""
    side = min(_faces(across), key=lambda f: g.distance_to_line(_axis(s)[n], f))
    a, b = [tuple(f[k] if k == n else _cross(f, side) for k in (0, 1)) for f in _faces(s)]
    piece = Strip(s.id + "/in", a, b)
    return piece if min(g.length(a), g.length(b)) >= MIN_FACE_M and _same_way(piece, s) else None


def _free_id(i: str, taken: Collection[str]) -> str:
    """The id, or with a number behind it when the same wall gave a piece already."""
    return next(x for x in (i, *(f"{i}{n}" for n in range(2, len(taken) + 3))) if x not in taken)


def _cut_back(x: Strip, corner: Pt, over: Strip) -> Strip | None:
    """The inside wall's end at the corner stops at the side of the outside wall that crosses it; none when nothing is left."""
    n = min((0, 1), key=lambda k: math.dist(_axis(x)[k], corner))
    side = min(_faces(over), key=lambda f: g.distance_to_line(_axis(x)[1 - n], f))
    a, b = [tuple(_cross(f, side) if k == n else f[k] for k in (0, 1)) for f in _faces(x)]
    new = replace(x, face_a=a, face_b=b)
    if not _same_way(new, x) or min(g.length(a), g.length(b)) < MIN_FACE_M:
        return None
    return new if _long(new) < _long(x) else x


def _sound(now: dict[str, Strip], left: list[Strip], inside: list[Strip], was: dict[str, Strip]) -> bool:
    """No wall is turned round or too short, and none lies on another or crosses it that did not before."""
    if any(min(map(g.length, _faces(s))) < MIN_FACE_M or (s.id in was and not _same_way(s, was[s.id])) for s in now.values()):
        return False
    all_ = [*now.values(), *left, *inside]
    return not any(_clash(s, t) and not (s.id in was and t.id in was and _clash(was[s.id], was[t.id]))
                   for n, s in enumerate(all_) for t in all_[n + 1:])


def _clash(s: Strip, t: Strip) -> bool:
    return rules.no_crossing(_axis(s), _thick(s), [_wall(t)], lambda *_: ()) is not None


def _same_way(s: Strip, t: Strip) -> bool:
    return all(g.dot(g.sub(f[1], f[0]), g.sub(h[1], h[0])) > 0 for f, h in zip(_faces(s), _faces(t), strict=True))


def _loop(walls: Sequence[Strip]) -> list[Pt] | None:
    """The ring's corners, by the BIM model's own rule."""
    got = rules.walls_close("the ring", [_wall(w) for w in walls], lambda *_: ())
    return None if isinstance(got, Refused) else [p for p, _ in got]


def _wall(s: Strip) -> SimpleNamespace:
    start, end = _axis(s)
    return SimpleNamespace(id=s.id, start=start, end=end, thickness=_thick(s))


def _middle(quad: Sequence[Pt]) -> Pt:
    return sum(p[0] for p in quad) / 4, sum(p[1] for p in quad) / 4


__all__ = ["Change", "Projection", "Ring", "shut"]
