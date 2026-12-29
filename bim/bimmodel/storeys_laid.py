"""How an upper plan stands on the plan below: one move, or a question (W1.353). Plain geometry in metres: held walls or walls as drawn, no file, no AI.
Design: architecture/design/bim-reader-job.md, "Putting an upper plan in the ground plan's frame".
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt

ON_M = 0.05                  # across: a face this near a face below lies on it
SHARE = 0.60                 # of the upper wall must lie on walls below
SHARE_AGAIN = 0.25           # of the upper plan's long lines, where the walls fail: two houses that are not one share less
PLACES = 2                   # walls apart across, each way: one wall each way fits any corner
WALL_M = 0.6                 # walls nearer than this across are at one place
LEAD = 0.10                  # the best move lays this much more of the upper wall than the next
APART_M = 0.10               # moves nearer than this are one move
CORNER_M = 0.025             # a turn between the plans that moves the farthest corner more is no move
SQUARE_DEG = 1.0             # a face this near one of the plan's two directions runs along it
LONG_M = 0.6                 # a shorter line drawn again says nothing
SAME_LINE_M = 0.01           # faces this near across are one line, so a wall drawn twice counts once
TRIED = 12                   # moves tried each way: those that lay most
TREADS = 3                   # treads of one staircase that must meet, end on end

WALLS, STAIRCASE, AGAIN = "walls on walls", "the same staircase on both plans", "lines both plans draw"
LEAST = {WALLS: SHARE, AGAIN: SHARE_AGAIN}


Faces = Sequence[Line]       # a wall's two faces, or one line


@dataclass(frozen=True)
class Drawn:
    """One storey's plan. `walls`: the two faces of each outside wall; `lines`: other long lines of the drawing; `stairs`: the treads of each staircase."""
    walls: Sequence[tuple[Line, Line]]
    lines: Sequence[Line] = ()
    stairs: Sequence[Sequence[Line]] = ()


@dataclass(frozen=True)
class Laid:
    """`shift`: what to add to a place above to get the same place below; None: not known, and `why` says it. The shares are of the upper wall, or of the lines drawn again."""
    shift: Pt | None
    share: float = 0.0
    next_share: float = 0.0
    by: str = ""
    why: str = ""
    lines: tuple[Line, ...] = ()


@dataclass(frozen=True)
class _Strip:
    """One wall, or one line, along one of the plan's two directions: `faces`, where each lies across and from where to where along, the near side (0) and the far side (1) apart."""
    faces: tuple[tuple[int, float, float, float], ...]       # side, across, from, to

    @property
    def length(self) -> float:
        return _total((a, b) for _, _, a, b in self.faces)


@dataclass(frozen=True)
class _Way:
    """What of one plan runs along one of its two directions. `at`: side and place across (in SAME_LINE_M) -> the stretches along, apart and in order."""
    strips: tuple[_Strip, ...]
    at: dict[tuple[int, int], list[tuple[float, float]]]
    length: float


def lay(upper: Drawn, lower: Drawn) -> Laid:
    """The one move that lays the upper plan on the lower."""
    a, b = upper.walls, lower.walls
    if (turn := _turn(a, b)) is None:
        return Laid(None, why="too few outside walls are known on one of the two plans")
    angle, moved = turn
    if moved > CORNER_M:
        return Laid(None, why=f"the two plans are turned against each other: {moved * 1000:.0f} mm at the far corner")
    offers = _moves(a, b, angle)
    if offers and offers[0][1] >= SHARE:
        return _settled(offers, a, b, angle, upper, lower, WALLS)
    # few walls stand on walls: a floor set back, or walls the finders do not offer
    long, below = ([(s,) for s in d.lines if g.length(s) >= LONG_M] for d in (upper, lower))
    again = _moves(long, below, angle)
    if not again:
        share = offers[0][1] if offers else 0.0
        return Laid(None, share, why=f"only {share:.0%} of the outside walls stand on walls below, and no line is on both plans")
    got = _settled(again, long, below, angle, upper, lower, AGAIN)
    return replace(got, lines=tuple(s for s, in long if _lies(s, got.shift, lower.lines))) if got.shift else got


def _settled(offers: list[tuple[Pt, float]], a: Sequence[Faces], b: Sequence[Faces], angle: float, upper: Drawn, lower: Drawn, by: str) -> Laid:
    """The one place a move becomes sure. Whoever proposes it, walls, lines or the staircase, it must meet every row of the design page's table; there is no other way out."""
    best, after = offers[0][1], offers[1][1] if len(offers) > 1 else 0.0
    close = [(m, s) for m, s in offers if best - s < LEAD]                    # the best and all that are as good, too small ones too

    def fails(move: Pt, share: float) -> str:                                 # rows 1 and 2: the move by itself
        if share < LEAST[by]:
            return f"the best move lays only {share:.0%} of the {'long lines' if by == AGAIN else 'outside walls'}"
        if min(_places(a, b, angle, move)) < PLACES:
            return f"one way, the {'lines' if by == AGAIN else 'walls'} that lie on each other are at one place only: it could fit any corner"
        return ""
    picks = close
    if len(close) > 1:                                                        # row 3: not clear of the next, so the staircase must speak
        picks = [x for x in close if any(_same_stair(s, t, x[0]) for s in upper.stairs for t in lower.stairs)]
        if len(picks) != 1 or sum(not fails(*x) for x in close) < 2:
            return Laid(None, best, after, why=fails(*offers[0]) or f"two ways to lay it are as good: {best:.0%} and {after:.0%}")
    (move, share), = picks
    if why := fails(move, share):
        return Laid(None, share, after, why=why)
    return Laid(move, share, after, by if len(close) == 1 else f"{by}, and {STAIRCASE}")


# ---- moves ----------------------------------------------------------------------------------------------------

def _moves(upper: Sequence[Faces], lower: Sequence[Faces], angle: float) -> list[tuple[Pt, float]]:
    """The moves that lay one on the other, the best first, none nearer to a better one than APART_M, each with its share of the upper length."""
    up, low = _along(upper, angle), _along(lower, angle)
    if min(w.length for w in (*up, *low)) <= 0:               # nothing runs one of the two ways: that way stays open
        return []
    whole = up[0].length + up[1].length
    out: list[tuple[Pt, float]] = []
    for v in _across(up[0], low[0]):                          # what runs along the first direction u says how far to move along the second, v
        for u in _across(up[1], low[1]):                      # the second direction's own second is the first turned back: -u
            on = _on(up[0], low[0], v, -u), _on(up[1], low[1], u, v)
            if min(on) > 0:
                out.append(((-u, v), sum(on) / whole))
    out.sort(key=lambda x: -x[1])
    kept: list[tuple[Pt, float]] = []
    for m, share in out:
        if all(max(abs(m[0] - k[0]), abs(m[1] - k[1])) > APART_M for k, _ in kept):
            kept.append((m, share))
    c, s = math.cos(angle), math.sin(angle)
    return [((c * u - s * v, s * u + c * v), share) for (u, v), share in kept]


def _places(upper: Sequence[Faces], lower: Sequence[Faces], angle: float, by: Pt) -> tuple[int, int]:
    """At how many places across, each way, an upper wall stands on one below under this move."""
    c, s = math.cos(angle), math.sin(angle)
    u, v = by[0] * c + by[1] * s, by[1] * c - by[0] * s
    out = []
    for up, low, across, along in zip(_along(upper, angle), _along(lower, angle), (v, -u), (u, v), strict=True):
        last, n = -math.inf, 0
        for t in sorted(w.faces[0][1] for w in up.strips if _on(_Way((w,), {}, w.length), low, across, along) >= w.length / 2):
            if t - last > WALL_M:
                last, n = t, n + 1
        out.append(n)
    return out[0], out[1]


def _along(walls: Sequence[Faces], angle: float) -> tuple[_Way, _Way]:
    out = []
    for i in (0, 1):
        u = math.cos(angle + i * math.pi / 2), math.sin(angle + i * math.pi / 2)
        v = -u[1], u[0]
        strips, at = [], defaultdict(list)
        for w in walls:
            if not all(math.hypot(*(d := g.sub(q, p))) > 0 and abs(g.cross(u, d)) <= math.sin(math.radians(SQUARE_DEG)) * math.hypot(*d) for p, q in w):
                continue
            faces = sorted((g.dot(g.midpoint(p, q), v), *sorted((g.dot(p, u), g.dot(q, u)))) for p, q in w)
            strips.append(_Strip(tuple((side, *f) for side, f in enumerate(faces))))
            for side, (t, a, b) in enumerate(faces):
                at[side, round(t / SAME_LINE_M)].append((a, b))
        out.append(_Way(tuple(strips), {t: _joined(r) for t, r in at.items()}, sum(x.length for x in strips)))
    return out[0], out[1]


def _joined(runs: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(runs):
        if out and a <= out[-1][1]:
            out[-1] = out[-1][0], max(out[-1][1], b)
        else:
            out.append((a, b))
    return out


def _total(runs: Iterable[tuple[float, float]]) -> float:
    return sum(b - a for a, b in _joined(runs))


def _across(up: _Way, low: _Way) -> list[float]:
    """The moves across that could lay most, wherever along the walls are."""
    lens = [{t: _total(r) for t, r in w.at.items()} for w in (up, low)]
    votes: dict[int, float] = defaultdict(float)
    for (side, t), n in lens[0].items():
        for (other, v), m in lens[1].items():
            if side == other:
                votes[v - t] += min(n, m)
    reach = round(ON_M / 2 / SAME_LINE_M)
    near = {d: sum(votes.get(d + i, 0.0) for i in range(-reach, reach + 1)) for d in votes}
    out: list[int] = []
    for d in sorted(near, key=lambda d: (-near[d], -votes[d], d)):
        if all(abs(d - k) * SAME_LINE_M > APART_M / 2 for k in out):
            out.append(d)
            if len(out) == TRIED:
                break
    return [sum((d + i) * votes.get(d + i, 0.0) for i in range(-reach, reach + 1)) / near[d] * SAME_LINE_M for d in out]


def _on(up: _Way, low: _Way, across: float, along: float) -> float:
    """How much of the upper walls has a face that lies along the same side's face of a wall below, each stretch of a wall once."""
    reach, total = ON_M / SAME_LINE_M, 0.0
    for strip in up.strips:
        on = []
        for side, t, a, b in strip.faces:
            at = (t + across) / SAME_LINE_M
            for k in range(math.ceil(at - reach), math.floor(at + reach) + 1):
                on += [(max(a + along, c), min(b + along, d)) for c, d in low.at.get((side, k), ()) if min(b + along, d) > max(a + along, c)]
        total += _total(on)
    return total


# ---- the angle, the staircase, the lines ----------------------------------------------------------------------------

def _turn(a: Sequence[Faces], b: Sequence[Faces]) -> tuple[float, float] | None:
    """The lower plan's main direction, and how far a turn between the two moves the upper plan's farthest corner."""
    if (x := _direction(a)) is None or (y := _direction(b)) is None:
        return None
    off = (x - y + math.pi / 4) % (math.pi / 2) - math.pi / 4
    pts = [p for w in a for s in w for p in s]
    reach = math.dist((min(p[0] for p in pts), min(p[1] for p in pts)), (max(p[0] for p in pts), max(p[1] for p in pts)))
    return y, abs(off) * reach


def _direction(walls: Sequence[Faces]) -> float | None:
    """The direction most of the length runs along or square to, within 45 degrees of the sheet's; None: nothing runs both ways."""
    quarter, step = math.pi / 2, math.radians(SQUARE_DEG) / 2
    bins, round_ = defaultdict(list), round(math.pi / 2 / step)
    for p, q in (s for w in walls for s in w):
        d = g.sub(q, p)
        t = math.atan2(d[1], d[0]) % quarter
        bins[round(t / step) % round_].append((t, math.hypot(*d)))
    if not bins:
        return None
    here = {k: [x for i in (-1, 0, 1) for x in bins.get((k + i) % round_, ())] for k in bins}
    k = max(here, key=lambda k: sum(n for _, n in here[k]))
    whole = sum(n for _, n in here[k])
    if whole <= 0:
        return None
    mid = k * step
    at = mid + sum(((t - mid + quarter / 2) % quarter - quarter / 2) * n for t, n in here[k]) / whole
    at = (at + quarter / 2) % quarter - quarter / 2
    return at if all(x.length > 0 for x in _along(walls, at)) else None


def _same_stair(up: Sequence[Line], low: Sequence[Line], by: Pt) -> bool:
    def meet(s: Line, t: Line) -> bool:
        a, b = [(p[0] + by[0], p[1] + by[1]) for p in s]
        return min(max(math.dist(a, t[0]), math.dist(b, t[1])), max(math.dist(a, t[1]), math.dist(b, t[0]))) <= ON_M
    return sum(any(meet(s, t) for t in low) for s in up) >= TREADS


def _lies(s: Line, by: Pt, lower: Sequence[Line]) -> bool:
    m = g.midpoint(*[(p[0] + by[0], p[1] + by[1]) for p in s])
    return any(g.angle_between_deg(s, t) <= SQUARE_DEG and g.distance_to_segment(m, t) <= ON_M for t in lower if g.length(t) >= LONG_M)


__all__ = ["AGAIN", "STAIRCASE", "WALLS", "Drawn", "Laid", "lay"]
