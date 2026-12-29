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
SHARE = 0.3                  # of the smaller of two outlines: more in both, and they are one stair
BESIDE_M = 0.3               # a line called a tread this near a stair, and in no row, is that stair's doubt
RAIL_M = 0.15                # a handrail stands this near the stair's side
FURTHER_M = 4.0              # past the cut line, a flight's last step is no further than this
STEP_M = 1.6                 # the ends of two rows this near each other, with nothing drawn between them, may be one stair: a landing
EVEN = 1.5                   # winders share their corner about evenly: the last of them turns no more than this times the most any other does
SQUARE_DEG = 4.0             # a stair begins and ends square to its flight, but for this
SAME = 0.03                  # two looks give one outline when neither has more than this of it outside the other

FEW, LEFT, MISSING, OFF, NEXT, WIDTH, CROSS = (
    "too few lines are called a tread", "a line called a tread fits no step of the stair", "a tread is missing between two others", "the goings of a flight are not alike",
    "a line stands where the next tread should be, and is not called one", "the treads of a flight do not say how wide it is", "its outline crosses itself")
ROW = "the lines called a tread do not make one row of steps"
TWO = "another row of treads stands at its end with nothing drawn between them: one stair or two?"
HIDDEN = "it stops at the cut line, and its two sides go on past it with no last step drawn"
END = "it ends on a winder, and no line square to its flight is drawn there"
CORNER = "nothing drawn shows where its outer side runs round a corner"
LOOKS, SIGN = "two looks at it do not give one outline", "nothing on the sheet says that it is a stair"


@dataclass(frozen=True)
class Reading:
    """What one look says. `doubts`: why its outline is not sure."""
    stair: Stair | None
    doubts: tuple[str, ...]
    box: tuple[float, float, float, float]
    lines: tuple[Line, ...] = ()         # with no stair: the treads that gave no outline


@dataclass(frozen=True)
class Found:
    """One stair after both looks; `box`: its treads; `lines`: with no stair, the treads that gave no outline. The two words are apart: `is_stair`, that it is one; `outline_sure`, that its outline is right."""
    box: tuple[float, float, float, float]
    stair: Stair | None
    is_stair: bool
    outline_sure: bool
    doubts: tuple[str, ...]
    lines: tuple[Line, ...] = ()


@dataclass(frozen=True)
class _Tie:
    """A step between a side of one tread and a side of another: 1 ahead of it (its left, looking from its first end), -1 behind."""
    a: int
    ahead: int
    b: int
    back: int
    kind: str                # "go", "gap", "winder", "corner", "half"
    size: float


def settle(place: Place, looks: Sequence[Mapping[str, str]], drawn: Sequence[Line], words: Sequence[Word] = ()) -> list[Found]:
    """The stairs at one place, from both looks, each with its own words. Empty: neither look names a flight there, and code alone is not sure of one either."""
    got = [read(place, said, drawn, words) for said in looks]
    held: list[list[Reading | None]] = []                      # one row a stair: what each look gives for it
    for n, some in enumerate(got):
        for r in (r for r in some if r.stair):
            home = max((h for h in held if h[n] is None), key=lambda h: _share(r.stair, _most(h).stair), default=None)
            if home is None or _share(r.stair, _most(home).stair) < SHARE:
                held.append(home := [None] * len(got))
            home[n] = r
    both = [h for h in held if all(h)]
    odd = {id(o) for h in held if not all(h) for o in both if _share(_most(h).stair, _most(o).stair) >= SHARE}      # one look has a second row on a stair that both have
    held = [h for h in held if all(h) or not any(_share(_most(h).stair, _most(o).stair) >= SHARE for o in both)]
    out = [_found(h, id(h) in odd) for h in sorted(held, key=lambda h: -len(_most(h).stair.treads))]
    lost = [r for some in got for r in some if r.stair is None and {ROW, CROSS} & set(r.doubts)]
    for r in lost:
        if not any(_told(r.lines, f) for f in out):
            out.append(Found(r.box, None, False, False, r.doubts, r.lines))
    few = tuple(dict.fromkeys(d for some in got for r in some for d in r.doubts)) if not held else (FEW,)
    alone = sorted((s for s in stairs.find(_near(drawn, place), words) if s.sure and _in(place.box, s)), key=lambda s: -len(s.treads))
    for s in alone:                                            # code is sure of a stair that neither look has
        if not any(f.stair and _share(s, f.stair) > 0 for f in out):
            new = Found(_box(s.treads), s, False, False, few or (FEW,))
            out = [f for f in out if f.stair or not _told(f.lines, new)] + [new]
    return out


def once(found: Sequence[tuple[Place, Sequence[Found]]]) -> list[Found]:
    """The stairs of a whole floor. A place sees 1.5 m round it, so a stair beside it too, and seldom the whole of it: of two that share a floor the one found at its own place stays."""
    every = [(p, f) for p, some in found for f in some]
    first = sorted(range(len(every)), key=lambda i: (every[i][1].stair is None, not (every[i][1].stair and _in(every[i][0].box, every[i][1].stair)), -len(every[i][1].stair.treads) if every[i][1].stair else 0))
    kept: list[int] = []
    for i in first:
        f = every[i][1]
        if not any(_same_place(f, every[k][1]) for k in kept if every[k][0] is not every[i][0]):
            kept.append(i)
    return [every[i][1] for i in sorted(kept)]


def _same_place(f: Found, o: Found) -> bool:
    return _share(f.stair, o.stair) >= SHARE if f.stair and o.stair else _told(f.lines or f.stair.treads, o)


def _told(lines: Sequence[Line], f: Found) -> bool:
    """Treads with no outline are spoken for where most of them stand in the stair, or among the treads of the other question. A box that overlaps does not say so."""
    def there(p: Pt) -> bool:
        return g.point_in(p, [list(f.stair.outline)]) if f.stair else f.box[0] <= p[0] <= f.box[2] and f.box[1] <= p[1] <= f.box[3]
    return 2 * sum(there(g.midpoint(*s)) for s in lines) > len(lines)


def _most(looks: Sequence[Reading | None]) -> Reading:
    return max((r for r in looks if r), key=lambda r: len(r.stair.treads))


def _found(looks: Sequence[Reading | None], odd: bool) -> Found:
    best = _most(looks).stair
    doubts = [d for r in looks if r for d in r.doubts]
    if odd or len(looks) < 2 or not all(r and _same(best, r.stair) for r in looks):
        doubts.append(LOOKS)
    is_stair = best.sure and all(looks)
    return Found(_box(best.treads), best, is_stair, is_stair and not doubts, tuple(dict.fromkeys([*doubts, *(() if best.sure else (SIGN, *best.against))])))


def read(place: Place, said: Mapping[str, str], drawn: Sequence[Line], words: Sequence[Word] = ()) -> list[Reading]:
    """The stairs one look gives: the lines called tread, put in rows, the longest row first, and an outline through the ends of each."""
    named = {w: [o for o in place.lines if said.get(o.id) == w] for w in LABELS}
    sides, cuts = ([s for w in ws for o in named[w] for s in pairwise(o.points)] for ws in ((SIDE, RAIL), (CUT,)))
    whole = [[p for s in _straight(o) for p in _parts(s, sides)] for o in named[TREAD]]
    parts = [[p for s in some for p in _ended(s, [t for other in whole if other is not some for t in other])] for some in whole]
    groups = _nosings(_pieces([s for some in parts for s in some], sides, cuts))
    if len(groups) <= GOINGS:
        return [Reading(None, (FEW,), place.box)]
    near = stairs._Sheet([*_near(drawn, place), *(o.line for o in place.lines if o.line)])       # as drawn, and the pieces of one line as one
    wide = max(math.dist(*c[0]) for c in groups)
    left, rows, used = list(range(len(groups))), [], []
    while len(left) > GOINGS:
        chain, ties = _chain([groups[i][0] for i in left], [_past(groups[i][0], cuts, wide) for i in left], near, stairs._Sheet(sides))
        if len(chain) <= GOINGS:
            break
        rows.append(([groups[left[i]] for i in chain], [_Tie(chain.index(t.a), t.ahead, chain.index(t.b), t.back, t.kind, t.size) for t in ties]))
        left = [i for k, i in enumerate(left) if k not in chain]
    rest = [groups[i][0] for i in left]
    out = [_row(mine, ties, near, named, rest, drawn, words, place) for mine, ties in rows]
    used = [s for mine, _ in rows for c in mine for s in c] + [t for r in out if r.stair for t in r.stair.treads]
    over = [s for o, some in zip(named[TREAD], parts, strict=True) if not _rounded(o, used) and not any(_lies(s, t) for s in some for t in used) for s in some]
    out = [Reading(r.stair, (*r.doubts, LEFT), r.box) if r.stair and any(_beside(s, r.stair) for s in over) else r for r in out]
    out = [Reading(r.stair, (*r.doubts, TWO), r.box) if r.stair and any(o is not r and o.stair and _may_go_on(r.stair, o.stair, near) for o in out) else r for r in out]
    out = [Reading(r.stair, (*r.doubts, HIDDEN), r.box) if r.stair and _hidden(r.stair, [o.stair for o in out if o.stair and o is not r], cuts, stairs._Sheet([s for o in named[SIDE] for s in pairwise(o.points)])) else r for r in out]
    if len(left) > GOINGS:
        out.append(Reading(None, (ROW,), _box(rest), tuple(rest)))
    return out


def _row(groups: Sequence[Sequence[Line]], ties: Sequence[_Tie], near: stairs._Sheet, named: Mapping[str, Sequence[Offered]], rest: Sequence[Line], drawn: Sequence[Line],
         words: Sequence[Word], place: Place) -> Reading:
    """One row of treads as a stair, with what is not sure about it. `rest`: the lines called tread that are in no row."""
    sides, rails, cuts = ([s for o in named[w] for s in pairwise(o.points)] for w in (SIDE, RAIL, CUT))
    doubts = [MISSING] if any(t.kind == "gap" for t in ties) else []
    treads, steps, more = _walked(range(len(groups)), ties, groups)
    if _goes_on(treads, steps, [o.line for w in (NOT, UNSURE, CUT) for o in named[w] if o.line]):
        more.append(NEXT)
    if any(s.deep and not _deep(treads[k], treads[k + 1], s.inner, near, stairs._Sheet(list(sides)))[1] for k, s in enumerate(steps)):
        more.append(CORNER)
    treads = _to_the_side(treads, steps, sides, rails)
    for _ in range(2):                                         # its last end, then its first
        treads, steps, square = _squared(treads, steps, [*sides, *rails, *rest])
        if not square:
            more.append(END)
        treads, steps, whole = _past_the_cut(treads, steps, rest, cuts, sides)
        if not whole:
            more.append(LEFT)
        treads, steps = stairs._turned(treads), [Step(s.kind, 1 - s.inner, s.deep) for s in reversed(steps)]
    outline, well = stairs._outline(treads, steps, near)
    if stairs._crosses(outline):
        return Reading(None, (CROSS,), _box([c[0] for c in groups]), tuple(c[0] for c in groups))
    if not stairs._corners_drawn(treads, steps, near):
        more.append(CORNER)
    plain = Stair(tuple(treads), tuple(steps), tuple(outline), tuple(well))
    s = Stair(plain.treads, plain.steps, plain.outline, plain.well, stairs._signs(plain, drawn, words), stairs._against(plain, stairs._Sheet([o.line for o in place.lines if o.line])))
    return Reading(s, tuple(dict.fromkeys([*doubts, *more])), _box(treads))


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


def _ended(s: Line, treads: Sequence[Line]) -> list[Line]:
    """A line that treads end on, two or more, is the side of their flight there: what is left of it, past them, may be a tread of the next flight. Drawn in one line, and one word for both."""
    n = math.dist(*s)
    v = (s[1][0] - s[0][0]) / n, (s[1][1] - s[0][1]) / n
    at = sorted(g.dot(g.sub(p, s[0]), v) for t in treads if g.angle_between_deg(s, t) >= 45 for p in t if g.distance_to_segment(p, s) <= stairs.TOUCH_M)
    if len(at) < 2 or at[-1] - at[0] < GOING_M[0]:
        return [s]
    out = [((s[0][0] + v[0] * a, s[0][1] + v[1] * a), (s[0][0] + v[0] * b, s[0][1] + v[1] * b)) for a, b in ((0.0, at[0]), (at[-1], n))]
    return [t for t in out if math.dist(*t) >= stairs.WIDE_M[0]]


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


def _pieces(lines: Sequence[Line], sides: Sequence[Line], cuts: Sequence[Line] = ()) -> list[Line]:
    """Two pieces on one line, near each other, are one tread, unless a side runs between them; further apart too where the cut line runs through the gap. The two make no more than a
    whole tread, as long as the longest that is drawn in one: else they are the treads of two flights beside each other."""
    out = sorted(lines, key=lambda s: -math.dist(*s))
    whole = max((math.dist(*s) for s in lines), default=0.0) + STUB_M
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
            ends = sorted([0.0, 1.0, *at])
            if at[0] > 1 - tip or at[1] < tip:                # end to end, or a gap between them
                gap, cut = math.dist(p, q), any(g.crossing_point((p, q), c) for c in cuts)
                if gap > 2 * GAP_M and not cut or gap > SHUT_M and (ends[-1] - ends[0]) * math.dist(*a) > whole or _between(p, q, a, sides):
                    continue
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

def _chain(treads: Sequence[Line], whole: Sequence[Line], near: stairs._Sheet, sides: stairs._Sheet) -> tuple[list[int], list[_Tie]]:
    """The longest row of treads (`whole`: each as it goes on past the cut line), each tied to the next: first goings and winders, each side of a tread to the nearest; then gaps and landings between sides still free."""
    every = [t for i in range(len(treads)) for j in range(i + 1, len(treads)) for t in _ties(treads, whole, i, j, near, sides)]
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


def _ties(treads: Sequence[Line], whole: Sequence[Line], i: int, j: int, near: stairs._Sheet, sides: stairs._Sheet) -> list[_Tie]:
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
        if deep := _deep(last, first, inner, near, sides)[0]:
            out.append(_Tie(i, way, j, _side(t, p), "half", deep))
    return out


def _deep(last: Line, first: Line, inner: int, near: stairs._Sheet, sides: stairs._Sheet) -> tuple[float | None, bool]:
    """How deep a half landing is, and whether what is drawn there says so: a line the AI calls a side; else one from side to side of it; else a wall in pieces round a window. The
    nearest line that covers most of it, a cupboard's as well as a wall's, gives a landing whose depth is in doubt."""
    called, there = stairs._behind(last, first, inner, sides), stairs._behind(last, first, inner, near)
    for some in ([d for d, over, _ in called if over >= 0.7], [d for d, over, across in there if across and over >= 0.95], [d for d, _, across in there if across]):
        if some:
            return min(some), True
    return min((d for d, over, _ in there if over >= 0.7), default=None), False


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
    """The treads as wide as their flight: from the two beside each other that say where most of the others end, and that most are as long as, on both ways. A line cut short, or one
    that runs on past a side, gets the end the tread before it says. None: no two are alike."""
    long = [math.dist(*s) for s in flight]
    pairs = [k for k in range(len(flight) - 1) if abs(long[k] - long[k + 1]) <= 2 * stairs.END_M and _square(flight[k], flight[k + 1])]
    if not pairs:
        return None

    def on_from(k: int) -> list[Line]:
        out = list(flight)
        for i in range(k + 2, len(out)):
            out[i] = _fitted(out[i], stairs._moved(out[i - 2], out[i - 1]))
        for i in range(k - 1, -1, -1):
            out[i] = _fitted(out[i], stairs._moved(out[i + 2], out[i + 1]))
        return out

    def told(k: int) -> tuple[int, int, float]:
        there = sum(max(math.dist(p, q) for p, q in zip(s, t, strict=True)) <= ALIKE_M for s, t in zip(flight, on_from(k), strict=True))
        return there, sum(abs(n - long[k]) <= ALIKE_M for n in (*long, long[k + 1])), long[k]
    return on_from(max(pairs, key=told))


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


def _squared(treads: Sequence[Line], steps: Sequence[Step], lines: Sequence[Line]) -> tuple[list[Line], list[Step], bool]:
    """The stair with its last end square to its flight. After a slanted winder comes one more line, through the post and square to the flight before the winders: the last step, whatever
    the AI calls it, for it is a side or a wall's edge too. False: there is none, so where the stair ends is not known."""
    k = len(steps)
    while k and steps[k - 1].kind == "turn" and steps[k - 1].inner == steps[-1].inner:
        k -= 1
    by = stairs._bend(treads[k:])
    if k == len(steps) or k == 0 or abs(by - 90 * round(by / 90)) <= SQUARE_DEG and by > 45:
        return list(treads), list(steps), True
    inner, last, flight = steps[-1].inner, treads[-1], treads[k]
    post, want, turn = last[inner], 90 * math.ceil(by / 90), -1 if inner == 1 else 1
    d = g.sub(flight[1 - inner], flight[inner])
    n, a = math.hypot(*d), math.radians(turn * want)
    u = (d[0] * math.cos(a) - d[1] * math.sin(a)) / n, (d[0] * math.sin(a) + d[1] * math.cos(a)) / n
    if want - by > EVEN * max(stairs._bend(p) for p in pairwise(treads[k:])):
        return list(treads), list(steps), False              # one slanted step, not winders that share a corner between them
    best = None
    for s in lines:
        if math.dist(*s) < stairs.WIDE_M[0] or g.angle_between_deg(s, ((0.0, 0.0), u)) > SQUARE_DEG or g.distance_to_line(post, s) > REACH_M:
            continue
        lo, hi = sorted(g.dot(g.sub(p, post), u) for p in s)
        far = min(hi, n) if hi > n + STUB_M else hi
        if lo <= REACH_M and far >= stairs.WIDE_M[0] and (best is None or g.distance_to_line(post, s) < best[0]):
            on = s[0] if g.dot(g.sub(s[0], post), u) == lo else s[1]
            best = g.distance_to_line(post, s), stairs._plus(on, u, max(0.0, -lo)), stairs._plus(on, u, far - lo)
    if best is None:
        return list(treads), list(steps), False
    new = (best[1], best[2]) if inner == 0 else (best[2], best[1])
    return [*treads, new], [*steps, Step("turn", inner)], True


def _to_the_side(treads: Sequence[Line], steps: Sequence[Step], sides: Sequence[Line], rails: Sequence[Line]) -> list[Line]:
    """Treads drawn up to a handrail go on under it, to the stair's side a little further out. Not towards the flight beside it: that side may be the other flight's."""
    out = list(treads)
    for lo, hi in _flights([s.kind == "go" for s in steps]):
        for e in (0, 1) if hi > lo else ():
            edge = out[lo][e], out[hi][e]
            n = math.dist(*edge)
            if any(0 <= k < len(steps) and steps[k].inner == e for k in (lo - 1, hi)) or max(g.distance_to_segment(t[e], edge) for t in out[lo:hi + 1]) > stairs.TOUCH_M:
                continue
            way = g.sub(out[lo][e], out[lo][1 - e])
            long = [[(g.dot(g.sub(g.midpoint(*s), g.midpoint(*edge)), way) / math.hypot(*way), s) for s in some if g.angle_between_deg(s, edge) <= SQUARE_DEG and _over(s, edge) * min(math.dist(*s), n) >= 0.6 * n]
                    for some in (rails, sides)]
            further = [d for d, _ in long[1] if stairs.TOUCH_M < d <= RAIL_M]
            if further and any(abs(d) <= stairs.TOUCH_M for d, _ in long[0]) and not any(abs(d) <= stairs.TOUCH_M for d, _ in long[1]):
                by = min(further) / math.hypot(*way)
                for k in range(lo, hi + 1):
                    moved = stairs._plus(out[k][e], way, by)
                    out[k] = (moved, out[k][1]) if e == 0 else (out[k][0], moved)
    return out


def _past_the_cut(treads: Sequence[Line], steps: Sequence[Step], rest: Sequence[Line], cuts: Sequence[Line], sides: Sequence[Line]) -> tuple[list[Line], list[Step], bool]:
    """A plan leaves out the steps past the cut line, but may draw the last one. A line called a tread, straight on from the last tread and in no row, is it when the cut line runs between
    the two and both sides of the flight are drawn all the way. False: such a line stands there and that is not so."""
    if not steps or steps[-1].kind != "go":
        return list(treads), list(steps), True
    last = treads[-1]
    v, mid = stairs._ahead(last), g.midpoint(*last)
    on = [(g.dot(g.sub(g.midpoint(*t), mid), v), t) for t in rest if g.angle_between_deg(t, last) <= SQUARE_DEG and _over(t, last) >= 0.7 and math.dist(*t) >= stairs.WIDE_M[0]]
    on = [(d, t) for d, t in on if GOING_M[1] < d <= FURTHER_M]
    if not on:
        return list(treads), list(steps), True
    far, _ = max(on, key=lambda x: x[0])
    new = stairs._plus(last[0], v, far), stairs._plus(last[1], v, far)
    drawn = stairs._Sheet(list(sides))
    if any(g.crossing_point((mid, g.midpoint(*new)), c) for c in cuts) and all(stairs._drawn((last[e], new[e]), drawn) for e in (0, 1)):
        return [*treads, new], [*steps, Step("go")], True
    return list(treads), list(steps), False


def _hidden(stair: Stair, others: Sequence[Stair], cuts: Sequence[Line], sides: stairs._Sheet) -> bool:
    """The cut line stops the stair, and both its sides are drawn on past it for more than a going, where no other stair stands: the rest of it is there and is not drawn."""
    for t, way in ((stair.treads[0], -1), (stair.treads[-1], 1)):
        v, mid, far = stairs._ahead(t), g.midpoint(*t), 2 * GOING_M[1] * way
        on = stairs._plus(mid, v, far)
        if any(g.crossing_point((mid, on), c) for c in cuts) and all(stairs._drawn((p, stairs._plus(p, v, far)), sides) for p in t) and not any(g.point_in(on, [list(o.outline)]) for o in others):
            return True
    return False


def _beside(s: Line, stair: Stair) -> bool:
    ring = list(stair.outline)
    return g.point_in(g.midpoint(*s), [ring]) or any(g.distance_to_segment(p, e) <= BESIDE_M for e in pairwise([*ring, ring[0]]) for p in (*s, g.midpoint(*s)))


def _may_go_on(a: Stair, b: Stair, near: stairs._Sheet) -> bool:
    """One could step from an end of the one to an end of the other: nothing is drawn across the way between them."""
    def ends(s: Stair) -> list[Pt]:                          # a little past the first and the last tread
        return [stairs._plus(g.midpoint(*t), stairs._ahead(t), by) for t, by in ((s.treads[0], -STUB_M), (s.treads[-1], STUB_M))]
    for p in ends(a):
        for q in ends(b):
            if math.dist(p, q) <= STEP_M and not any(math.dist(*s) >= stairs.WIDE_M[0] / 2 and g.crossing_point((p, q), s) for s in near.lines):
                return True
    return False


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


def _in(box: tuple[float, float, float, float], s: Stair) -> bool:
    """The stair stands at this place, not at one beside it."""
    x0, y0, x1, y1 = box
    return x0 - 0.1 <= s.middle[0] <= x1 + 0.1 and y0 - 0.1 <= s.middle[1] <= y1 + 0.1


def _same(s: Stair, t: Stair) -> bool:
    shared = g.shared_area([list(s.outline)], [list(t.outline)])
    return max(s.area, t.area) - shared <= SAME * max(s.area, t.area)


def _share(s: Stair, t: Stair) -> float:
    return g.shared_area([list(s.outline)], [list(t.outline)]) / min(s.area, t.area)


def _box(lines: Sequence[Line]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for s in lines for p in s], [p[1] for s in lines for p in s]
    return min(xs), min(ys), max(xs), max(ys)


__all__ = ["LABELS", "Found", "Reading", "once", "read", "settle"]
