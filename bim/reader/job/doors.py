"""Where an inside door may stand: a swing that shuts in a held wall, or a door-wide break in both faces of one. Plain geometry in metres; the AI
then says of each place, by id, what it is (design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import cache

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
DASH_M = (0.006, 0.3)         # a dash of a curve drawn dashed; shorter is a dot, or a letter's piece
DASHES = 4                    # as many dashes make a curve
REGULAR = 1.6                 # dashes are even, and the gaps between them, when most are within this many times of the middle one
MOST = 0.75                   # most: a dash may be cut short by what is drawn over it, a gap hidden with the dash beside it
TANGENT_DEG = 8.0             # each dash runs along the circle
OFF_M = 0.001                 # and an end of it may be drawn this far off
STRAIGHT_M = 0.5              # dashes that follow each other this far on no circle, or on one twice a door's, are a straight line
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
ELSEWHERE_M = 0.3             # a place this near the middle of a shut leaf is that door's
NEAR_M = 0.1                  # lines are looked up by squares of this size; it changes no answer, only the time
FRAME_M = 0.15                # a hole is wider than its leaf by at most this at each side

ROUND_ABOUT = tuple((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1))          # a square and the eight about it

STEEP = 1.01 * math.tan(math.radians(TURN_DEG))           # a little more than `TURN_DEG`, so that it leaves the angle to say

Places = dict[tuple[int, int], list[Line]]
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
    """Every door-sized curve among the lines: short pieces joined end to end, all turning one way, on one circle; or the same drawn as
    dashes with even gaps. A true curve comes here cut into short pieces."""
    out: list[Swing] = []
    pieces = [s for s in drawn if JOIN_M < g.length(s) <= PIECE_M]
    near = _by_place(pieces)
    round_it: list[tuple[float, float, float, float]] = []    # well round each curve found: what starts outside does not lie on it
    for chain in [*_dashed(pieces, drawn), *map(_trimmed, _chains(pieces))]:
        x, y = chain[0]
        if any(x0 <= x <= x1 and y0 <= y <= y1 and _lies_on(chain, o.curve) for o, (x0, y0, x1, y1) in zip(out, round_it, strict=True)):
            continue                                          # a dash of a curve that is found
        s = _swing(chain, near)
        if s and not any(_same(s, o) for o in out):
            out.append(s)
            xs, ys = zip(*s.curve, strict=True)
            round_it.append((min(xs) - 2 * ROUND_M, min(ys) - 2 * ROUND_M, max(xs) + 2 * ROUND_M, max(ys) + 2 * ROUND_M))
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


def elsewhere(c: Candidate, w: Host, others: Sequence[Line]) -> list[Pt]:
    """For a place whose swing does not shut in this wall: the middle of the other line each of its leaves may shut along, unless one of the
    `others`, the places that stand, is there."""
    here = point_on(w, c.middle)
    at = [max((g.midpoint(s.hinge, e) for e in s.ends), key=lambda p: math.dist(p, here)) for s in c.curves]
    return [p for p in at if all(g.distance_to_segment(p, o) > ELSEWHERE_M for o in others)]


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
        for a, b in ROUND_ABOUT:
            for i, e in at.get((x + a, y + b), ()):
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


def _dashed(pieces: Sequence[Line], drawn: Sequence[Line]) -> list[list[Pt]]:
    """Curves drawn as dashes: even dashes that follow each other along one circle with even gaps, as lists of joints."""
    dashes = _dashes(pieces, drawn)
    at: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    for i, d in enumerate(dashes):
        for e in (0, -1):
            at[_cell(d[e], HIDDEN_M)].append((i, e))

    @cache                                                    # a sheet full of hatches asks the same of a dash many times
    def ahead(start: Pt, tip: Pt) -> list[tuple[float, int, list[Pt]]]:
        """The dashes that carry on in line with one that runs from `start` to `tip`, nearest first, each with the gap before it."""
        way = g.sub(tip, start)
        x, y = _cell(tip, HIDDEN_M)
        near = []
        for i, e in (n for a, b in ROUND_ABOUT for n in at.get((x + a, y + b), ())):
            p = dashes[i][e]
            step = p[0] - tip[0], p[1] - tip[1]
            on = way[0] * step[0] + way[1] * step[1]
            if on < 0 or abs(way[0] * step[1] - way[1] * step[0]) > STEEP * on:
                continue                                      # well to the side, or behind: no need to work out the angle
            d = dashes[i] if e == 0 else dashes[i][::-1]
            if JOIN_M < (gap := math.hypot(*step)) <= HIDDEN_M and (
                    max(abs(_turn(way, step)), abs(_turn(step, g.sub(d[-1], d[0])))) <= TURN_DEG):
                near.append((gap, i, d))
        return sorted(near)

    def grown(i: int) -> tuple[list[list[Pt]], set[int]]:
        """The run of dashes this one is in, both ways, as far as a door opens; empty: a straight line, or a curve that goes on in another size."""
        mine, chain, run = {i}, [dashes[i]], math.dist(dashes[i][0], dashes[i][-1])
        for _ in (0, 1):
            while run <= RADIUS_M[1] * math.radians(SWEEP_DEG[1]):          # longer is no door: no need to go on
                c = _circle([p for d in chain for p in d]) if len(chain) >= DASHES else None
                r = math.dist(chain[-1][-1], c) if c else math.inf
                if len(chain) >= DASHES and run > STRAIGHT_M and r > 2 * RADIUS_M[1]:
                    return [], mine                           # no door in any case: this only saves the walk
                near = ahead(chain[-1][0], chain[-1][-1])
                on = next((n for n in near if c is None or all(abs(math.dist(p, c) - r) <= ROUND_M for p in n[2])), None)
                if on is None:
                    if c and any(_bends_on(chain, c, gap, d) for gap, _, d in near):
                        return [], mine
                    break
                run += math.dist(chain[-1][-1], on[2][-1])
                mine.add(on[1])
                chain.append(on[2])
            chain = [d[::-1] for d in reversed(chain)]
        return chain, mine

    out: list[list[Pt]] = []
    used: set[int] = set()
    for i in range(len(dashes)):
        if i in used:
            continue
        chain, mine = grown(i)
        if len(chain) < DASHES:
            continue
        sizes = [math.dist(d[0], d[-1]) for d in chain]
        gaps = [math.dist(a[-1], b[0]) for a, b in zip(chain, chain[1:], strict=False)]
        inner = sizes[1:-1]                                   # the first and the last may be cut short, never longer
        if _regular(inner) and max(sizes) <= REGULAR * max(inner) and _regular(gaps) and _along_circle(chain):
            used |= mine
            out.append([p for d in chain for p in d])
    return out


def _bends_on(chain: Sequence[Sequence[Pt]], c: Pt, gap: float, d: Sequence[Pt]) -> bool:
    """The next dash is one of these, bent the same way, though off their circle: the curve is round in two sizes."""
    last = chain[-1]
    if gap > REGULAR * max(math.dist(a[-1], b[0]) for a, b in zip(chain, chain[1:], strict=False)) or (
            math.dist(d[0], d[-1]) > REGULAR * max(math.dist(x[0], x[-1]) for x in chain)):
        return False                                          # of another line
    due = _turn(g.sub(g.midpoint(last[0], last[-1]), c), g.sub(g.midpoint(d[0], d[-1]), c))          # as far as the circle turns to there
    turn = _turn(g.sub(last[-1], last[0]), g.sub(d[-1], d[0]))
    return turn * due >= due * due / 2                        # a straight line that runs on from the curve does not turn


def _dashes(pieces: Sequence[Line], drawn: Sequence[Line]) -> list[list[Pt]]:
    """The pieces that stand free, or a few joined end to end and free at both ends, each as its joints: no line of any length ends
    there. One drawn twice counts once."""
    def once(lines):
        return list({tuple(sorted((round(p[0] / JOIN_M), round(p[1] / JOIN_M)) for p in s)): s for s in lines}.values())
    own = once(pieces)
    every = [*own, *(s for s in drawn if g.length(s) > PIECE_M)]
    at: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    for i, s in enumerate(every):
        for e in (0, 1):
            at[_cell(s[e])].append((i, e))

    def met(i: int, e: int) -> list[tuple[int, int]]:
        x, y = _cell(every[i][e])
        return [(j, f) for a, b in ROUND_ABOUT for j, f in at.get((x + a, y + b), ())
                if (j, f) != (i, e) and math.dist(every[j][f], every[i][e]) <= JOIN_M]
    out = []
    seen: set[int] = set()
    for i, s in enumerate(own):
        for e in (0, 1):
            if i in seen or met(i, e):
                continue
            chain, j, far = [s[e], s[1 - e]], i, 1 - e          # from its free end on
            seen.add(i)
            while len(on := met(j, far)) == 1 and on[0][0] not in seen:
                j, far = on[0][0], 1 - on[0][1]
                seen.add(j)
                chain.append(every[j][far])
            if not on and DASH_M[0] <= math.dist(chain[0], chain[-1]) <= DASH_M[1]:
                out.append(chain)
    return out


def _lies_on(chain: Sequence[Pt], curve: Sequence[Pt]) -> bool:
    return all(min(g.distance_to_segment(p, s) for s in zip(curve, curve[1:], strict=False)) <= ROUND_M for p in chain)


def _regular(sizes: Sequence[float]) -> bool:
    middle = sorted(sizes)[len(sizes) // 2]
    return sum(middle / REGULAR <= n <= middle * REGULAR for n in sizes) >= MOST * len(sizes)


def _along_circle(chain: Sequence[Sequence[Pt]]) -> bool:
    """Every dash runs along the circle they lie on, not across it."""
    c = _circle([p for d in chain for p in d])
    if c is None:
        return False
    for d in chain:
        a, b = d[0], d[-1]
        off = abs(90 - abs(_turn(g.sub(g.midpoint(a, b), c), g.sub(b, a))))
        if off > TANGENT_DEG + math.degrees(math.atan2(2 * OFF_M, math.dist(a, b))):
            return False
    return True


def _swing(chain: Sequence[Pt], near: Places) -> Swing | None:
    """The door's curve the joints draw, or None: they lie on one circle, of a leaf's size, open as far as a door."""
    c = _circle(chain) if len(chain) > PIECES else None
    if c is None:
        return None
    r = sum(math.dist(p, c) for p in chain) / len(chain)
    if not RADIUS_M[0] <= r <= RADIUS_M[1] or any(abs(math.dist(p, c) - r) > ROUND_M for p in chain):
        return None
    chain = _carried_on(chain, c, r, near)
    sweep = abs(sum(_turn(g.sub(p, c), g.sub(q, c)) for p, q in zip(chain, chain[1:], strict=False)))
    if not SWEEP_DEG[0] <= sweep <= SWEEP_DEG[1]:
        return None
    return Swing(c, r, (chain[0], chain[-1]), tuple(chain))


def _carried_on(chain: Sequence[Pt], c: Pt, r: float, near: Places) -> list[Pt]:
    """The curve with the pieces that go on along its circle, past a short part that is hidden."""
    swept = sum(_turn(g.sub(p, c), g.sub(q, c)) for p, q in zip(chain, chain[1:], strict=False))
    way, swept = math.copysign(1, swept), abs(swept)
    here = [x for s in _on_circle(near, c, r) for x in (s, s[::-1])]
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


def _by_place(pieces: Sequence[Line]) -> Places:
    """The pieces by the square their first end is in."""
    at: Places = defaultdict(list)
    for s in pieces:
        at[_cell(s[0], NEAR_M)].append(s)
    return at


def _on_circle(near: Places, c: Pt, r: float) -> list[Line]:
    """The pieces with both ends on the circle. Only the squares the circle may pass through are looked in."""
    (x, y), reach = _cell(c, NEAR_M), math.ceil((r + ROUND_M) / NEAR_M) + 1
    passes = (n for n in ((x + i, y + j) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1))
              if abs(math.dist(((n[0] + 0.5) * NEAR_M, (n[1] + 0.5) * NEAR_M), c) - r) <= ROUND_M + NEAR_M)
    return [s for n in passes for s in near.get(n, ()) if all(abs(math.dist(p, c) - r) <= ROUND_M for p in s)]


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


def _cell(p: Pt, size: float = JOIN_M) -> tuple[int, int]:
    return math.floor(p[0] / size), math.floor(p[1] / size)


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


__all__ = ["Candidate", "Host", "Swing", "candidates", "elsewhere", "point_on", "swings"]
