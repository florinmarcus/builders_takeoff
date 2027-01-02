"""Found pieces and traced walls that are one wall, settled into one set before any is offered to the BIM model.
Plain geometry in metres, no drawing and no AI (design: architecture/design/reader-walls.md, "Pieces and traces settled").
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.bimmodel.rules import (
    BESIDE_DEG,
    EPS,
    JOIN_M,
    MIN_FACE_M,
    OVERLAP_M,
    TYPE_THICK_M,
)
from bim.reader.job.meets import is_none

SHARE = 0.5                   # one wall: the two share more than this part of the thinner one's thickness


@dataclass(frozen=True)
class Strip:
    """A wall's two faces, measured by code. `kept`: it never gives way (a new wall held with its type)."""
    id: str
    face_a: Line
    face_b: Line
    kept: bool = False


@dataclass(frozen=True)
class Settled:
    """`gave_way`: (the strip, the one it gave way to), for each strip shortened, cut or left out, once a pair.
    The second may itself give way to a later one: it then has its own entry."""
    pieces: tuple[Strip, ...]
    traces: tuple[Strip, ...]
    gave_way: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class _Seen:
    """A strip seen along another: from `s0` to `s1` along it, its faces `lo` to `hi` across it."""
    s0: float
    s1: float
    lo: float
    hi: float


def settle(pieces: Sequence[Strip], traces: Sequence[Strip]) -> Settled:
    """Traces in the order given; a settled trace stands as a piece for the next one. One left with a face of no length meets nothing more: it is
    handed on as it is, and the BIM model refuses it (W1.553)."""
    left, out, gave = list(pieces), [], []
    for t in traces:
        mine = [(p, seen) for p in (*left, *out) if (seen := _on(t, p))]
        leaves = {p.id for p, s in mine if not p.kept and _is_leaf(s, t)}
        for p, _ in mine:
            if p.id in leaves:
                gave.append((p.id, t.id))
                rest = _without(p, [_seen(t, p)], [])
                for group in (left, out):
                    if p in group:
                        i = group.index(p)
                        group[i:i + 1] = rest
        stay = [(p, s) for p, s in mine if p.id not in leaves]
        gave += [(t.id, p.id) for p, _ in stay]
        out += _without(t, [s for _, s in stay], [p for p, _ in stay]) if stay else [t]
    for i, t in enumerate(out):
        for o in (*left, *out):
            if o is not t and (stopped := _stopped(t, o)) is not t:
                t = stopped
                gave.append((t.id, o.id))
        out[i] = t
    for p in [p for p in left if not p.kept]:                 # a scrap: what is left of a leaf in the corner of two walls
        t = next((t for t in out if _stands_in(p, t)), None)
        if t:
            left.remove(p)
            gave.append((p.id, t.id))
    return Settled(tuple(left), tuple(out), tuple(dict.fromkeys(gave)))


def _on(t: Strip, p: Strip) -> _Seen | None:
    """How the piece lies on the trace; None when they are two walls: side by side, end to end, or at an angle."""
    if _none(t, p) or g.angle_between_deg(t.face_a, p.face_a) > BESIDE_DEG:
        return None
    s, n = _seen(p, t), g.length(t.face_a)
    lo, hi = sorted((0.0, _thick(t)))
    if min(s.s1, n) - max(s.s0, 0.0) <= OVERLAP_M or min(s.hi, hi) - max(s.lo, lo) <= SHARE * min(s.hi - s.lo, hi):
        return None
    return s


def _stopped(t: Strip, o: Strip) -> Strip:
    """The trace, its end moved back to the near face of the wall it runs into. An end that comes out on the other side by
    more than a join is left: the BIM model refuses the crossing."""
    if _none(t, o) or g.angle_between_deg(t.face_a, o.face_a) <= BESIDE_DEG:
        return t
    _, u, _ = _frame(t)
    a, b = _same_way(t, u)
    for back in (False, True):
        if is_none((a, b)):                                      # its first end was moved as far as the second
            break
        far, near = (0, 1) if back else (1, 0)
        end, start = g.midpoint(a[far], b[far]), g.midpoint(a[near], b[near])
        wall, side = sorted((o.face_a, o.face_b), key=lambda f: g.distance_to_line(start, f)), []
        for f in (a, b):
            x = _meet(f, wall[0])
            side.append((x, f[near]) if back else (f[near], x))
        inside = g.distance_to_line(end, wall[0]) <= _thick(o) + JOIN_M and g.distance_to_line(end, wall[1]) <= _thick(o)
        if inside and g.crossing_point((start, end), wall[0]) and g.dot(g.sub(side[0][1], side[0][0]), u) > MIN_FACE_M:
            a, b = side
    moved = max(g.length((p, q)) for f, was in zip((a, b), _same_way(t, u), strict=True) for p, q in zip(f, was, strict=True))
    return replace(t, face_a=a, face_b=b) if moved > EPS else t


def _stands_in(p: Strip, t: Strip) -> bool:
    """All of the piece is in the thickness of a longer trace that runs another way, but for a join."""
    if _none(t, p) or g.length(p.face_a) >= g.length(t.face_a) or g.angle_between_deg(p.face_a, t.face_a) <= BESIDE_DEG:
        return False
    body = [*t.face_a, *reversed(_same_way(t, _frame(t)[1])[1])]
    return all(g.point_in(q, [body]) or min(g.distance_to_segment(q, (a, body[(i + 1) % 4])) for i, a in enumerate(body)) <= JOIN_M
               for q in (*p.face_a, *p.face_b))


def _none(*strips: Strip) -> bool:
    return any(is_none((s.face_a, s.face_b)) for s in strips)


def _meet(f: Line, h: Line) -> Pt:
    """Where the two endless lines meet."""
    d, e = g.sub(f[1], f[0]), g.sub(h[1], h[0])
    k = g.cross(g.sub(h[0], f[0]), e) / g.cross(d, e)
    return (f[0][0] + d[0] * k, f[0][1] + d[1] * k)


def _is_leaf(s: _Seen, t: Strip) -> bool:
    """Thinner than the whole wall by more than a drawn line, and inside it."""
    thick = _thick(t)
    return thick - (s.hi - s.lo) > TYPE_THICK_M and s.lo >= -TYPE_THICK_M and s.hi <= thick + TYPE_THICK_M


def _thick(t: Strip) -> float:
    return g.distance_to_line(g.midpoint(*t.face_b), t.face_a)


def _frame(t: Strip) -> tuple[Pt, Pt, float]:
    """Along the strip's face a, and 1 or -1 so that face b is on the plus side."""
    d, n = g.sub(t.face_a[1], t.face_a[0]), g.length(t.face_a)
    u = (d[0] / n, d[1] / n)
    return t.face_a[0], u, 1.0 if g.cross(u, g.sub(g.midpoint(*t.face_b), t.face_a[0])) > 0 else -1.0


def _seen(p: Strip, t: Strip) -> _Seen:
    """p seen along t; its faces read at the middle of the length the two share."""
    at, u, side = _frame(t)
    s0, s1 = sorted(sum(g.dot(g.sub(q, at), u) for q in ends) / 2 for ends in zip(*_same_way(p, u), strict=True))
    n = g.length(t.face_a)
    mid = (max(s0, 0.0) + min(s1, n)) / 2
    lo, hi = sorted(_across(f, at, u, side, mid) for f in (p.face_a, p.face_b))
    return _Seen(s0, s1, lo, hi)


def _same_way(p: Strip, u: Pt) -> tuple[Line, Line]:
    a, b = [f if g.dot(g.sub(f[1], f[0]), u) >= 0 else (f[1], f[0]) for f in (p.face_a, p.face_b)]
    return a, b


def _across(face: Line, at: Pt, u: Pt, side: float, s: float) -> float:
    (s0, c0), (s1, c1) = [(g.dot(g.sub(q, at), u), side * g.cross(u, g.sub(q, at))) for q in face]
    return c0 + (c1 - c0) * (s - s0) / (s1 - s0)


def _without(t: Strip, taken: list[_Seen], by: list[Strip]) -> list[Strip]:
    """What is left of t where nothing taken stands. Beside a piece as thick as t, its faces are set on that piece's."""
    at, u, side = _frame(t)
    a, b = _same_way(t, u)
    n, spans, s = g.length(t.face_a), [], 0.0
    order = sorted(range(len(taken)), key=lambda i: taken[i].s0)
    before = None
    for i in order:
        if taken[i].s0 - s > 0:
            spans.append((s, taken[i].s0, before, i))
        if taken[i].s1 > s:
            s, before = taken[i].s1, i
    if n - s > 0:
        spans.append((s, n, before, None))
    out = []
    for s0, s1, i, j in spans:
        if s1 - s0 <= MIN_FACE_M:                                # a join, not a wall
            continue
        beside = [k for k in (i, j) if by and k is not None and _as_thick(taken[k], t)]
        shift = (0.0, 0.0)
        if beside:
            near = min(beside, key=lambda k: -(taken[k].s1 - taken[k].s0))
            shift = (taken[near].lo, taken[near].hi - _thick(t))
        faces = []
        for f, move in zip((a, b), shift, strict=True):
            line = []
            for s_, whole, end in ((s0, i is None, f[0]), (s1, j is None, f[1])):
                p = end if whole else _at(f, at, u, s_)
                line.append((p[0] - u[1] * side * move, p[1] + u[0] * side * move))
            faces.append((line[0], line[1]))
        out.append(replace(t, face_a=faces[0], face_b=faces[1]))
    return out if len(out) < 2 else [replace(x, id=f"{t.id}/{k}") for k, x in enumerate(out, 1)]


def _as_thick(s: _Seen, t: Strip) -> bool:
    return abs((s.hi - s.lo) - _thick(t)) <= TYPE_THICK_M


def _at(face: Line, at: Pt, u: Pt, s: float) -> Pt:
    """The point of the face's line that is `s` along the strip."""
    s0, s1 = (g.dot(g.sub(q, at), u) for q in face)
    k = (s - s0) / (s1 - s0)
    return (face[0][0] + (face[1][0] - face[0][0]) * k, face[0][1] + (face[1][1] - face[0][1]) * k)
