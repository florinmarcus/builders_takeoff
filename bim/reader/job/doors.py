"""Where an inside door may stand: a swing that shuts in a held wall, or a door-wide break in both faces of one. Plain geometry in metres; the AI
then says of each place, by id, what it is (design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt

RADIUS_M = (0.35, 1.4)        # a leaf's width; a basin's corner is smaller, a turning circle or a stair larger
SWEEP_DEG = (50.0, 200.0)     # how far a leaf is drawn open
PIECE_M = 0.45                # a longer line is no piece of a door's curve
JOIN_M = 0.004                # pieces of one curve meet this close
TURN_DEG = 35.0               # and turn by less than this from one to the next, all one way
ROUND_M = 0.015               # every joint of the curve lies this close to one circle
PIECES = 4
HIDDEN_M = 0.15               # as much of a curve as this may be hidden by what is drawn over it
EVEN = 2.0                    # a piece at the end more than this many times as long as most is a straight line that runs on: a jamb
BESIDE_M = 0.12               # hinge and shut edge stand this close to the wall's body: a frame, a stop
ALONG_DEG = 12.0              # the shut leaf runs along the wall
MEET_M = 0.15                 # the two leaves of a pair shut this close to each other
FACE_M = 0.025                # ink this near a face is that face
SPECK_M = 0.08                # ink shorter than this along a face is a line that crosses it: a leaf, a curve's end
LOOK_M = 0.02                 # a face is looked at every so often along it
BROKEN = 0.8                  # a doorway: at least one face is drawn over less than this part of it; a threshold may run along the other,
                              # and a label or a leaf cross it. A wall drawn through is drawn all the way
BREAK_M = (0.45, 2.6)         # a break in both faces as wide as one narrow leaf, or as two wide ones
FRAME_M = 0.15                # a hole is wider than its leaf by at most this at each side

Ink = Callable[[Pt], bool]    # whether anything is drawn at a place, or within FACE_M of it


@dataclass(frozen=True)
class Host:
    """A held wall: its id and faces, face_b run as face_a is."""
    id: str
    face_a: Line
    face_b: Line

    @property
    def axis(self) -> Line:
        return g.midpoint(self.face_a[0], self.face_b[0]), g.midpoint(self.face_a[1], self.face_b[1])


@dataclass(frozen=True)
class Swing:
    """A leaf's curve: the hinge at its centre, the leaf's width, and its two ends (which one is shut, the wall says)."""
    hinge: Pt
    radius: float
    ends: tuple[Pt, Pt]
    curve: tuple[Pt, ...]


@dataclass(frozen=True)
class Candidate:
    """A place in a held wall. `start`, `end`: the shut leaf, or the break, metres along the wall's axis. `hole`: the break round it, where
    one is drawn; `broken`: the wall is not drawn across it. `leaves`: 1 or 2 by the curves, 0 where there is none."""
    wall: str
    how: str                              # "swing" or "break"
    leaves: int
    start: float
    end: float
    hole: tuple[float, float] | None
    broken: bool
    curves: tuple[Swing, ...] = ()

    @property
    def middle(self) -> float:
        return (self.start + self.end) / 2

    @property
    def swept(self) -> list[list[Pt]]:
        """The floor each leaf passes over."""
        return [[s.hinge, *s.curve] for s in self.curves]


def swings(drawn: Sequence[Line]) -> list[Swing]:
    """Every door-sized curve among the lines: short pieces joined end to end, all turning one way, on one circle. A true curve comes
    here cut into short pieces."""
    out: list[Swing] = []
    pieces = [s for s in drawn if JOIN_M < g.length(s) <= PIECE_M]
    for chain in _chains(pieces):
        s = _swing(chain, pieces)
        if s and not any(_same(s, o) for o in out):
            out.append(s)
    return out


def candidates(walls: Sequence[Host], found: Sequence[Swing], ink: Ink) -> list[Candidate]:
    """The places a door may stand, wall by wall and along each. A swing goes to one wall: the one least drawn across the shut leaf, then
    the nearest. Two leaves on one side that shut against each other are a pair. A break that holds a swing is that door's hole."""
    faces = {w.id: _face_cover(w, ink) for w in walls}
    breaks = {w.id: _breaks(w, faces[w.id]) for w in walls}
    shut: dict[str, list[tuple]] = defaultdict(list)
    for s in found:
        homes = [(*sorted(cover), away, w.id, side, a, b) for w in walls for away, side, a, b in _shuts(s, w)
                 for cover in [_covered(faces[w.id], *sorted((a, b)))]]
        if homes:
            _, _, _, wid, side, a, b = min(homes, key=lambda h: (h[0] >= BROKEN, round(h[0] + h[1], 1), h[2], h[3]))
            shut[wid].append((s, side, a, b))
    out = []
    for w in walls:
        here: list[Candidate] = []
        for leaves in _pairs(shut[w.id]):
            ends = sorted(t for _, _, a, b in leaves for t in (a, b))
            at = (ends[0], ends[-1])
            here.append(Candidate(w.id, "swing", len(leaves), *at, None, min(_covered(faces[w.id], *at)) < BROKEN, tuple(x[0] for x in leaves)))
        for lo, hi in breaks[w.id]:
            inside = [i for i, c in enumerate(here) if c.how == "swing" and lo - BESIDE_M <= c.start and c.end <= hi + BESIDE_M]
            if len(inside) == 1:
                c = here[inside[0]]
                if hi - lo <= c.end - c.start + 2 * FRAME_M:
                    here[inside[0]] = replace(c, hole=(min(lo, c.start), max(hi, c.end)))
            elif not inside and not any(min(hi, c.end) - max(lo, c.start) > (hi - lo) / 2 for c in here) and BREAK_M[0] <= hi - lo <= BREAK_M[1]:
                here.append(Candidate(w.id, "break", 0, lo, hi, (lo, hi), True))
        out += sorted(here, key=lambda c: c.start)
    return out


def point_on(w: Host, along: float) -> Pt:
    """The place on the wall's axis this far from its start."""
    (a, b), n = w.axis, g.length(w.axis)
    return a[0] + (b[0] - a[0]) * along / n, a[1] + (b[1] - a[1]) * along / n


# ---- curves ---------------------------------------------------------------------------------------------------

def _chains(pieces: Sequence[Line]) -> list[list[Pt]]:
    """Pieces that follow each other, all turning one way, as lists of joints."""
    at: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    for i, s in enumerate(pieces):
        for e in (0, 1):
            at[_cell(s[e])].append((i, e))
    used: set[int] = set()                                    # a piece may be on two curves that cross, never the start of a second
    mine: set[int] = set()

    def following(p: Pt, way: Pt, turn: float, last: float) -> tuple[int, int] | None:
        x, y = _cell(p)
        best = None
        for c in ((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
            for i, e in at.get(c, ()):
                if i in mine or math.dist(pieces[i][e], p) > JOIN_M:
                    continue
                t = _turn(way, g.sub(pieces[i][1 - e], pieces[i][e]))
                if abs(t) <= TURN_DEG and t * turn >= 0 and (best is None or abs(t - last) < best[0]):       # where two curves cross, the one
                    best = abs(t - last), i, e                                                             # that keeps turning as it did
        return best and best[1:]

    out = []
    for i, s in enumerate(pieces):
        if i in used:
            continue
        mine.clear()
        mine.add(i)
        chain, turn, last = [s[0], s[1]], 0.0, 0.0
        for back in (False, True):
            if back:
                chain.reverse()
                turn, last = -turn, math.copysign(last, -turn)
            while nxt := following(chain[-1], way := g.sub(chain[-1], chain[-2]), turn, last):
                j, e = nxt
                t = _turn(way, g.sub(pieces[j][1 - e], pieces[j][e]))
                turn = turn or (math.copysign(1, t) if abs(t) > 0.5 else 0.0)
                last = t
                mine.add(j)
                chain.append(pieces[j][1 - e])
        used |= mine
        if len(chain) > PIECES:
            out.append(chain)
    return out


def _swing(chain: Sequence[Pt], pieces: Sequence[Line]) -> Swing | None:
    """The door's curve the joints draw, or None: they lie on one circle, of a leaf's size, open as far as a door."""
    chain = _trimmed(chain)
    c = _circle(chain) if len(chain) > PIECES else None
    if c is None:
        return None
    r = sum(math.dist(p, c) for p in chain) / len(chain)
    if not RADIUS_M[0] <= r <= RADIUS_M[1] or any(abs(math.dist(p, c) - r) > ROUND_M for p in chain):
        return None
    chain = _carried_on(chain, c, r, pieces)
    sweep = abs(sum(_turn(g.sub(p, c), g.sub(q, c)) for p, q in zip(chain, chain[1:], strict=False)))
    if not SWEEP_DEG[0] <= sweep <= SWEEP_DEG[1]:
        return None
    return Swing(c, r, (chain[0], chain[-1]), tuple(chain))


def _carried_on(chain: Sequence[Pt], c: Pt, r: float, pieces: Sequence[Line]) -> list[Pt]:
    """The curve with the pieces that go on along its circle, past a short part that is hidden."""
    swept = sum(_turn(g.sub(p, c), g.sub(q, c)) for p, q in zip(chain, chain[1:], strict=False))
    way, swept = math.copysign(1, swept), abs(swept)
    here = [x for s in pieces if all(abs(math.dist(p, c) - r) <= ROUND_M for p in s) for x in (s, s[::-1])]
    out = list(chain)
    for on in (way, -way):
        while swept <= SWEEP_DEG[1]:                          # further round than a door opens: no need to go on
            tip = g.sub(out[-1], c)
            ahead = [(far, q) for p, q in here if -0.5 <= _turn(tip, g.sub(p, c)) * on <= math.degrees(HIDDEN_M / r)
                     and (far := _turn(tip, g.sub(q, c)) * on) > 0.5 and _turn(g.sub(p, c), g.sub(q, c)) * on > 0.5]
            if not ahead:
                break
            swept += min(ahead)[0]
            out.append(min(ahead)[1])
        out.reverse()
    return out


def _trimmed(chain: Sequence[Pt]) -> Sequence[Pt]:
    sizes = [math.dist(p, q) for p, q in zip(chain, chain[1:], strict=False)]
    most = EVEN * sorted(sizes)[len(sizes) // 2]
    first = next((i for i, n in enumerate(sizes) if n <= most), 0)
    last = next((i for i in range(len(sizes), 0, -1) if sizes[i - 1] <= most), len(sizes))
    return chain[first:last + 1]


def _circle(ps: Sequence[Pt]) -> Pt | None:
    """The centre of the circle that fits the points best (least squares)."""
    n = len(ps)
    mx, my = sum(p[0] for p in ps) / n, sum(p[1] for p in ps) / n
    us = [(p[0] - mx, p[1] - my) for p in ps]
    xx, yy, xy = sum(u[0] ** 2 for u in us), sum(u[1] ** 2 for u in us), sum(u[0] * u[1] for u in us)
    a, b = [sum((u[0] ** 2 + u[1] ** 2) * u[i] for u in us) / 2 for i in (0, 1)]
    d = xx * yy - xy * xy
    if d < 1e-12 * max(xx + yy, 1e-9) ** 2:
        return None
    return mx + (a * yy - b * xy) / d, my + (b * xx - a * xy) / d


def _same(s: Swing, o: Swing) -> bool:
    return math.dist(s.hinge, o.hinge) < 0.05 and abs(s.radius - o.radius) < 0.05 and (
        min(max(math.dist(a, b) for a, b in zip(s.ends, e, strict=True)) for e in (o.ends, o.ends[::-1])) < 0.1)


def _cell(p: Pt) -> tuple[int, int]:
    return math.floor(p[0] / JOIN_M), math.floor(p[1] / JOIN_M)


def _turn(a: Pt, b: Pt) -> float:
    return math.degrees(math.atan2(g.cross(a, b), g.dot(a, b)))


# ---- walls ----------------------------------------------------------------------------------------------------

def _shuts(s: Swing, w: Host) -> list[tuple[float, int, float, float]]:
    """How the leaf could shut in this wall: how far off it stands, the side it opens to, and hinge and shut edge along the axis."""
    axis = w.axis
    body = [[*w.face_a, *w.face_b[::-1]]]
    out = []
    for shut, open_ in (s.ends, s.ends[::-1]):
        away = max(_away(p, body, w) for p in (s.hinge, shut))
        if away <= BESIDE_M and g.angle_between_deg(axis, (s.hinge, shut)) <= ALONG_DEG:
            side = 1 if g.cross(g.sub(axis[1], axis[0]), g.sub(open_, s.hinge)) > 0 else -1
            out.append((away, side, _along(s.hinge, axis), _along(shut, axis)))
    return out


def _pairs(leaves: list[tuple]) -> list[list[tuple]]:
    """The leaves, two that hang on one side and shut against each other together."""
    left, out = sorted(leaves, key=lambda x: min(x[2], x[3])), []
    while left:
        one = left.pop(0)
        mate = next((x for x in left if x[1] == one[1] and abs(x[3] - one[3]) <= MEET_M and (x[2] - x[3]) * (one[2] - one[3]) < 0
                     and one[2] < x[2]), None)
        if mate:
            left.remove(mate)
        out.append([one, mate] if mate else [one])
    return out


def _face_cover(w: Host, ink: Ink) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Where each face is drawn, along the wall's axis."""
    n = g.length(w.axis)
    looks = max(1, round(n / LOOK_M))
    out = []
    for a, b in (w.face_a, w.face_b):
        seen = [ink((a[0] + (b[0] - a[0]) * (i + 0.5) / looks, a[1] + (b[1] - a[1]) * (i + 0.5) / looks)) for i in range(looks)]
        out.append(_joined([(i * n / looks, (i + 1) * n / looks) for i, s in enumerate(seen) if s]))
    return out[0], out[1]


def _covered(faces, lo: float, hi: float) -> list[float]:
    """The part of each face drawn over the middle of a stretch."""
    lo, hi = lo + 0.1 * (hi - lo), hi - 0.1 * (hi - lo)
    return [sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in f) / (hi - lo) for f in faces]


def _breaks(w: Host, faces) -> list[tuple[float, float]]:
    """The stretches of the wall, end to end, where neither face is drawn. Ink is seen a little past its end, so each is that much longer."""
    n = g.length(w.axis)
    at, out = 0.0, []
    for a, b in [*(s for s in _joined([*faces[0], *faces[1]]) if s[1] - s[0] > SPECK_M), (n, n)]:
        if a - at > 1e-6:
            out.append((max(0.0, at - FACE_M), min(n, a + FACE_M)))
        at = max(at, b)
    return out


def _joined(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 0.01:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _along(p: Pt, axis: Line) -> float:
    return g.dot(g.sub(p, axis[0]), g.sub(axis[1], axis[0])) / g.length(axis)


def _away(p: Pt, body, w: Host) -> float:
    if g.point_in(p, body):
        return 0.0
    return min(g.distance_to_segment(p, s) for s in (w.face_a, w.face_b, (w.face_a[0], w.face_b[0]), (w.face_a[1], w.face_b[1])))


__all__ = ["Candidate", "Host", "Swing", "candidates", "point_on", "swings"]
