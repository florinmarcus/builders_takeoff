"""A stair measured off the lines the AI named (W1.326): the ones called tread are put in order, each step from one to the next is checked against what a
stair can do, and the outline runs through their ends. Plain geometry in metres, y up. The AI gives ids and words, never a number or a place.
Design: architecture/design/bim-reader-job.md, "Stairs and their openings".
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from statistics import median

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job import stairs
from bim.reader.job.second_space import GOING_M, GOINGS
from bim.reader.job.stair_lines import GAP_M, NEAR_M, ON_M, SHUT_M, Offered, Place
from bim.reader.job.stairs import Stair, Step, Word

TREAD, SIDE, RAIL, CUT, ARROW, NOT, UNSURE = LABELS = ("tread", "side", "handrail", "cut line", "arrow", "not of the stair", "cannot tell")

LEAN_M = 0.03                # how far a going may be from what it should be: the AI has said these are treads, so this is wider than the finder's
NOSING_M = 0.12              # two lines of one tread, its nosing and its riser, are this near each other
FLAT_DEG = 13.0              # turned less than this from one tread to the next: a going, straight or curved
WINDER_M = (0.12, 0.95)      # a winder, between the middles of its two lines
POST_M = 0.45                # round a corner the inner ends are this near each other: a post stands there
REACH_M = 0.15               # a side that stops this short of a line crosses it all the same: a post stands there
STUB_M = 0.12                # what sticks out past a side by less than this is the tread's own end
ROUND_M = 0.12               # a curve that ends this near a tread's end is that step's rounded end
ALIKE_M = 0.02               # treads of one width, as drawn: the two the others are measured from
LONGER_M = 0.1               # a tread this much longer than its flight is wide, with no side drawn there: which of the two is the width?
UNEVEN = 0.3                 # a going this much off the middle one of its flight is not alike
SAME = 0.03                  # two looks give one outline when neither has more than this of it outside the other

FEW, LEFT, MISSING, OFF, NEXT, WIDTH, CROSS = (
    "too few lines are called a tread", "a line called a tread fits no step of the stair", "a tread is missing between two others", "the goings of a flight are not alike",
    "a line stands where the next tread should be, and is not called one", "the treads of a flight do not say how wide it is", "its outline crosses itself")
ROW = "the lines called a tread do not make one row of steps"
LOOKS, SIGN = "two looks at it do not give one outline", "nothing on the sheet says that it is a stair"


@dataclass(frozen=True)
class Reading:
    """What one look says. `doubts`: why its outline is not sure."""
    stair: Stair | None
    doubts: tuple[str, ...]


@dataclass(frozen=True)
class Found:
    """One place after both looks. The two words are apart: `is_stair`, that it is one; `outline_sure`, that its outline is right."""
    box: tuple[float, float, float, float]
    stair: Stair | None
    is_stair: bool
    outline_sure: bool
    doubts: tuple[str, ...]


@dataclass(frozen=True)
class _Tie:
    """A step between a side of one tread and a side of another: 1 ahead of it (its left, looking from its first end), -1 behind."""
    a: int
    ahead: int
    b: int
    back: int
    kind: str                # "go", "gap", "winder", "corner", "half"
    size: float


def settle(place: Place, looks: Sequence[Mapping[str, str]], drawn: Sequence[Line], words: Sequence[Word] = ()) -> Found | None:
    """One place, from both looks. None: neither look names a flight there, and code alone is not sure of one either."""
    got = [read(place, said, drawn, words) for said in looks]
    alone = [s for s in stairs.find(_near(drawn, place), words) if s.sure and _in(place, s)]
    best = max((r for r in got if r.stair), key=lambda r: len(r.stair.treads), default=None)
    if best is None:
        why = tuple(dict.fromkeys(d for r in got for d in r.doubts))
        if not alone and not {ROW, CROSS} & set(why):
            return None
        return Found(place.box, max(alone, key=lambda s: len(s.treads), default=None), False, False, why)
    doubts = [d for r in got for d in r.doubts]
    if len(got) < 2 or not all(r.stair and _same(best.stair, r.stair) for r in got):
        doubts.append(LOOKS)
    is_stair = best.stair.sure and all(r.stair for r in got)
    return Found(place.box, best.stair, is_stair, is_stair and not doubts, tuple(dict.fromkeys([*doubts, *(() if best.stair.sure else (SIGN, *best.stair.against))])))


def read(place: Place, said: Mapping[str, str], drawn: Sequence[Line], words: Sequence[Word] = ()) -> Reading:
    """The stair one look gives: the lines called tread, in order, and an outline through their ends."""
    named = {w: [o for o in place.lines if said.get(o.id) == w] for w in LABELS}
    sides, cuts = ([s for w in ws for o in named[w] for s in pairwise(o.points)] for ws in ((SIDE, RAIL), (CUT,)))
    parts = [[p for s in _straight(o) for p in _parts(s, sides)] for o in named[TREAD]]
    groups = _nosings(_pieces([s for some in parts for s in some], sides))
    if len(groups) <= GOINGS:
        return Reading(None, (FEW,))
    near = stairs._Sheet(_near(drawn, place))
    chain, ties = _chain([c[0] for c in groups], [_past(c[0], cuts, max(math.dist(*c[0]) for c in groups)) for c in groups], near)
    if len(chain) <= GOINGS:
        return Reading(None, (ROW,))
    used = [s for i in chain for s in groups[i]]
    doubts = [LEFT] if any(not any(_lies(s, t) for s in some for t in used) and not _rounded(o, used) for o, some in zip(named[TREAD], parts, strict=True)) else []
    if any(t.kind == "gap" for t in ties):
        doubts.append(MISSING)
    treads, steps, more = _walked(chain, ties, groups)
    if _goes_on(treads, steps, [o.line for w in (NOT, UNSURE, CUT) for o in named[w] if o.line]):
        more.append(NEXT)
    outline, well = stairs._outline(treads, steps)
    if stairs._crosses(outline):
        return Reading(None, (CROSS,))
    plain = Stair(tuple(treads), tuple(steps), tuple(outline), tuple(well))
    s = Stair(plain.treads, plain.steps, plain.outline, plain.well, stairs._signs(plain, drawn, words), stairs._against(plain, stairs._Sheet([o.line for o in place.lines if o.line])))
    return Reading(s, tuple(dict.fromkeys([*doubts, *more])))


# ---- the lines called tread, one a tread --------------------------------------------------------------------------

def _straight(o: Offered) -> list[Line]:
    """The line itself; of a curve its pieces as long as a tread is wide, or its longest: a step with a rounded end."""
    pieces = list(pairwise(o.points))
    return [s for s in pieces if math.dist(*s) >= stairs.WIDE_M[0]] or [max(pieces, key=lambda s: math.dist(*s))]


def _parts(s: Line, sides: Sequence[Line]) -> list[Line]:
    """The line cut where a side of the stair or a rail crosses it: one line drawn may be the treads of two flights beside each other, or run on past the stair. A stub
    past a side goes with the tread; parts too short to be a tread are dropped, but for the longest."""
    n = math.dist(*s)
    at = {0.0, n}
    for a, b in sides:
        p = g.crossing_point(s, _longer((a, b))) if g.angle_between_deg(s, (a, b)) >= 45 else None
        if p is not None and STUB_M < math.dist(s[0], p) < n - STUB_M:
            at.add(math.dist(s[0], p))
    v = (s[1][0] - s[0][0]) / n, (s[1][1] - s[0][1]) / n
    out = [((s[0][0] + v[0] * a, s[0][1] + v[1] * a), (s[0][0] + v[0] * b, s[0][1] + v[1] * b)) for a, b in pairwise(sorted(at))]
    if len(out) == 1:
        return out
    return [t for t in out if math.dist(*t) >= stairs.WIDE_M[0]] or [max(out, key=lambda t: math.dist(*t))]


def _longer(s: Line) -> Line:
    """A side on past its two ends, to the middle of a post."""
    n = max(math.dist(*s), 1e-9)
    u = (s[1][0] - s[0][0]) / n * REACH_M, (s[1][1] - s[0][1]) / n * REACH_M
    return (s[0][0] - u[0], s[0][1] - u[1]), (s[1][0] + u[0], s[1][1] + u[1])


def _past(s: Line, cuts: Sequence[Line], wide: float) -> Line:
    """The tread as it goes on past the cut line that stops it."""
    n = math.dist(*s)
    if n >= wide or not cuts:
        return s
    v = (s[1][0] - s[0][0]) / n * (wide - n), (s[1][1] - s[0][1]) / n * (wide - n)
    stopped = [min(g.distance_to_segment(p, c) for c in cuts) <= stairs.END_M for p in s]
    return (s[0][0] - v[0], s[0][1] - v[1]) if stopped[0] else s[0], (s[1][0] + v[0], s[1][1] + v[1]) if stopped[1] else s[1]


def _lies(s: Line, t: Line) -> bool:
    """`s` is part of `t`."""
    return all(g.distance_to_segment(p, t) <= 3 * ON_M for p in s)


def _rounded(o: Offered, used: Sequence[Line]) -> bool:
    """A curve that ends where a tread does: the rounded end of that step."""
    return len(o.points) > 2 and any(math.dist(e, p) <= ROUND_M for e in (o.points[0], o.points[-1]) for s in used for p in s)


def _pieces(lines: Sequence[Line], sides: Sequence[Line]) -> list[Line]:
    """Two pieces on one line, near each other, are one tread, unless a side runs between them."""
    out = sorted(lines, key=lambda s: -math.dist(*s))
    i = 0
    while i < len(out):
        for j in range(i + 1, len(out)):
            a, b = out[i], out[j]
            if max(g.distance_to_line(p, a) for p in b) > 2 * ON_M:
                continue
            p, q = min(((p, q) for p in a for q in b), key=lambda x: math.dist(*x))
            u = g.sub(a[1], a[0])
            at = sorted(g.dot(g.sub(x, a[0]), u) / g.dot(u, u) for x in b)
            tip = ON_M / math.dist(*a)
            apart = at[0] > 1 - tip or at[1] < tip
            if apart and (math.dist(p, q) > 2 * GAP_M or _between(p, q, a, sides)):
                continue
            ends = sorted([0.0, 1.0, *at])
            out[i] = tuple((a[0][0] + u[0] * k, a[0][1] + u[1] * k) for k in (ends[0], ends[-1]))
            del out[j]
            i = -1
            break
        i += 1
    return out


def _between(p: Pt, q: Pt, line: Line, sides: Sequence[Line]) -> bool:
    """A side runs between two pieces of one line, or through the point where they meet."""
    n = math.dist(*line)
    u = (line[1][0] - line[0][0]) / n * SHUT_M / 2, (line[1][1] - line[0][1]) / n * SHUT_M / 2
    way = 1 if g.dot(u, g.sub(q, p)) >= 0 else -1
    gap = (p[0] - way * u[0], p[1] - way * u[1]), (q[0] + way * u[0], q[1] + way * u[1])
    return any(g.angle_between_deg(gap, s) >= 45 and g.crossing_point(gap, _longer(s)) for s in sides)


def _nosings(lines: Sequence[Line]) -> list[list[Line]]:
    """The lines of one tread together, the longest first."""
    out: list[list[Line]] = []
    for s in sorted(lines, key=lambda s: -math.dist(*s)):
        home = next((c for c in out if g.angle_between_deg(s, c[0]) <= 6 and g.distance_to_line(g.midpoint(*s), c[0]) <= NOSING_M and _over(s, c[0]) >= 0.5), None)
        if home:
            home.append(s)
        else:
            out.append([s])
    return out


def _over(s: Line, t: Line) -> float:
    """How much of the shorter one lies beside the longer."""
    if math.dist(*s) > math.dist(*t):
        s, t = t, s
    u, n = g.sub(t[1], t[0]), math.dist(*t)
    at = sorted(g.dot(g.sub(p, t[0]), u) / n for p in s)
    return (min(at[1], n) - max(at[0], 0.0)) / max(at[1] - at[0], 1e-9)


# ---- in order ------------------------------------------------------------------------------------------------------

def _chain(treads: Sequence[Line], whole: Sequence[Line], near: stairs._Sheet) -> tuple[list[int], list[_Tie]]:
    """The longest row of treads (`whole`: each as it goes on past the cut line), each tied to the next: first goings and winders, each side of a tread to the nearest; then gaps and landings between sides still free."""
    every = [t for i in range(len(treads)) for j in range(i + 1, len(treads)) for t in _ties(treads, whole, i, j, near)]
    tied: dict[tuple[int, int], _Tie] = {}
    for kinds in (("go",), ("winder",), ("gap",), ("corner", "half")):
        for t in sorted((t for t in every if t.kind in kinds), key=lambda t: t.size):
            if (t.a, t.ahead) not in tied and (t.b, t.back) not in tied and not _joined(tied, t.a, t.b):
                tied[t.a, t.ahead] = tied[t.b, t.back] = t
    best: list[int] = []
    ties: list[_Tie] = []
    for i in range(len(treads)):
        if (i, 1) in tied and (i, -1) in tied:
            continue
        row, steps, side = [i], [], 1 if (i, 1) in tied else -1
        while (t := tied.get((row[-1], side))) is not None:
            j, arrived = (t.b, t.back) if t.a == row[-1] else (t.a, t.ahead)
            row.append(j)
            steps.append(t)
            side = -arrived
        if len(row) > len(best):
            best, ties = row, steps
    return best, ties


def _joined(tied: Mapping[tuple[int, int], _Tie], i: int, j: int) -> bool:
    """The two are in one row already: a tie between them would close a ring."""
    todo, seen = [i], {i}
    while todo:
        x = todo.pop()
        for side in (1, -1):
            if t := tied.get((x, side)):
                y = t.b if t.a == x else t.a
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
    return j in seen


def _ties(treads: Sequence[Line], whole: Sequence[Line], i: int, j: int, near: stairs._Sheet) -> list[_Tie]:
    """The steps that may lead from one tread to the other."""
    s, t = treads[i], treads[j]
    bend, a, b = g.angle_between_deg(s, t), g.midpoint(*s), g.midpoint(*t)
    ahead, back = _side(s, b), _side(t, a)
    apart = min(math.dist(p, q) for p in s for q in t)
    if bend > FLAT_DEG:
        if apart > POST_M:
            return []
        if bend > stairs.WINDER_DEG:
            return [_Tie(i, ahead, j, back, "corner", math.dist(a, b))]
        return [_Tie(i, ahead, j, back, "winder", math.dist(a, b))] if WINDER_M[0] <= math.dist(a, b) <= WINDER_M[1] else []
    small, big = sorted((s, t), key=lambda x: math.dist(*x))
    far, over = g.distance_to_line(g.midpoint(*small), big), _over(whole[i], whole[j])
    if over >= 0.5:
        kind = "go" if GOING_M[0] - LEAN_M <= far <= GOING_M[1] + LEAN_M else "gap" if GOING_M[1] < far <= 3 * GOING_M[1] else None
        return [_Tie(i, ahead, j, back, kind, far)] if kind else []
    if over > 0 or far > NOSING_M or apart > POST_M:
        return []
    out = []
    for way in (1, -1):                                       # two flights beside each other: a half landing on the side where a line closes it
        v = stairs._ahead(s)
        p = a[0] + way * v[0], a[1] + way * v[1]
        last = s if way == 1 else (s[1], s[0])
        first = t if _side(t, p) == -1 else (t[1], t[0])      # walked back, the landing is behind it
        inner = 0 if math.dist(last[0], first[0]) < math.dist(last[1], first[1]) else 1
        if deep := stairs._landing(last, first, inner, near):
            out.append(_Tie(i, way, j, _side(t, p), "half", deep))
    return out


def _side(line: Line, p: Pt) -> int:
    return 1 if g.cross(g.sub(line[1], line[0]), g.sub(p, line[0])) > 0 else -1


# ---- walked from the first tread to the last: each from its left end to its right, as wide as its flight -----------------

def _walked(chain: Sequence[int], ties: Sequence[_Tie], groups: Sequence[Sequence[Line]]) -> tuple[list[Line], list[Step], list[str]]:
    """The treads and the steps between them, and what is wrong with them."""
    leave = [t.ahead if t.a == i else t.back for i, t in zip(chain, ties, strict=False)]
    leave.append(-(ties[-1].back if ties[-1].b == chain[-1] else ties[-1].ahead) if ties else 1)
    every = [[s if way == 1 else (s[1], s[0]) for s in groups[i]] for i, way in zip(chain, leave, strict=True)]
    treads, doubts = [c[0] for c in every], []
    flights = _flights([t.kind in ("go", "gap") for t in ties])
    for lo, hi in flights:
        if hi == lo:
            continue
        go = median(_far(treads[k], treads[k + 1]) for k in range(lo, hi) if ties[k].kind == "go") if any(t.kind == "go" for t in ties[lo:hi]) else None
        for k in range(lo + 1, hi + 1) if go else ():         # of a nosing and its riser, the one that keeps the going
            alike = [s for s in every[k] if math.dist(*s) >= 0.85 * math.dist(*every[k][0])]
            treads[k] = min(alike, key=lambda s, k=k: abs(_far(treads[k - 1], s) - go * max(1, round(ties[k - 1].size / go))))
        for k in range(lo, hi) if go else ():
            far = _far(treads[k], treads[k + 1])
            if abs(far - go * max(1, round(far / go))) > UNEVEN * go:
                doubts.append(OFF)
        wide = _widened(treads[lo:hi + 1])
        if wide is None or any(math.dist(*s) > math.dist(*w) + LONGER_M for s, w in zip(treads[lo:hi + 1], wide, strict=True)):
            doubts.append(WIDTH)
        if wide:
            treads[lo:hi + 1] = wide
    steps = [Step("go") if t.kind in ("go", "gap") else Step("turn", _inner(treads[k], treads[k + 1]), t.size if t.kind == "half" else 0.0) for k, t in enumerate(ties)]
    return treads, steps, doubts


def _flights(going: Sequence[bool]) -> list[tuple[int, int]]:
    """The first and the last tread of each row of goings."""
    out, lo = [], 0
    for k, on in enumerate([*going, False]):
        if not on:
            out.append((lo, k))
            lo = k + 1
    return out


def _far(s: Line, t: Line) -> float:
    small, big = sorted((s, t), key=lambda x: math.dist(*x))
    return g.distance_to_line(g.midpoint(*small), big)


def _inner(s: Line, t: Line) -> int:
    return 0 if math.dist(s[0], t[0]) < math.dist(s[1], t[1]) else 1


def _widened(flight: Sequence[Line]) -> list[Line] | None:
    """The treads as wide as their flight: from the two beside each other that most of the others are as long as, on both ways. A line cut short, or one that runs on
    past a side, gets the end the tread before it says. None: no two are alike."""
    out = list(flight)
    long = [math.dist(*s) for s in out]
    pairs = [k for k in range(len(out) - 1) if abs(long[k] - long[k + 1]) <= 2 * stairs.END_M and _square(out[k], out[k + 1])]
    if not pairs:
        return None
    k = max(pairs, key=lambda k: (sum(abs(n - long[k]) <= ALIKE_M for n in (*long, long[k + 1])), long[k]))
    for i in range(k + 2, len(out)):
        out[i] = _fitted(out[i], stairs._moved(out[i - 2], out[i - 1]))
    for i in range(k - 1, -1, -1):
        out[i] = _fitted(out[i], stairs._moved(out[i + 2], out[i + 1]))
    return out


def _square(s: Line, t: Line) -> bool:
    """The second stands square before the first, not shifted along it."""
    d, m = g.sub(s[1], s[0]), g.sub(g.midpoint(*t), g.midpoint(*s))
    return abs(g.dot(d, m)) / math.dist(*s) <= 0.35 * math.hypot(*m)


def _fitted(t: Line, p: Line) -> Line:
    """The tread `t`, its ends where `p` says they should be unless they are near there already."""
    u = g.sub(t[1], t[0])

    def on(q: Pt) -> Pt:
        k = g.dot(g.sub(q, t[0]), u) / g.dot(u, u)
        return t[0][0] + u[0] * k, t[0][1] + u[1] * k
    ends = on(p[0]), on(p[1])
    return (t[0] if math.dist(t[0], ends[0]) <= stairs.END_M else ends[0], t[1] if math.dist(t[1], ends[1]) <= stairs.END_M else ends[1])


def _goes_on(treads: Sequence[Line], steps: Sequence[Step], others: Sequence[Line]) -> bool:
    """Past an end of the stair, in the place of the next tread and as long as it, a line stands that is called something else."""
    for row, how in ((treads, steps), (stairs._turned(treads), list(reversed(steps)))):
        if len(row) > 2 and how[-1].kind == how[-2].kind == "go":
            p = stairs._moved(row[-2], row[-1])
            if any(max(min(math.dist(x, y) for y in s) for x in p) <= LONGER_M and _far(s, p) <= LEAN_M for s in others):
                return True
    return False


def _near(drawn: Sequence[Line], place: Place) -> list[Line]:
    x0, y0, x1, y1 = place.box
    return [s for s in drawn if any(x0 - NEAR_M <= p[0] <= x1 + NEAR_M and y0 - NEAR_M <= p[1] <= y1 + NEAR_M for p in s)]


def _in(place: Place, s: Stair) -> bool:
    """The stair stands at this place, not at one beside it."""
    x0, y0, x1, y1 = place.box
    return x0 - 0.1 <= s.middle[0] <= x1 + 0.1 and y0 - 0.1 <= s.middle[1] <= y1 + 0.1


def _same(s: Stair, t: Stair) -> bool:
    shared = g.shared_area([list(s.outline)], [list(t.outline)])
    return max(s.area, t.area) - shared <= SAME * max(s.area, t.area)


__all__ = ["LABELS", "Found", "Reading", "read", "settle"]
