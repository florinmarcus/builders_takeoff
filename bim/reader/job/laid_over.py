"""How the plan of one storey lies over the plan of the one below. Plain geometry in metres, y up, no AI and no BIM model (design:
architecture/design/bim-reader-job.md, "A storey laid over the one below").

An upper plan is mostly drawn over the lower one, so many lines are the same on both. Each such line votes for the move that lays it on its
twin; one that is drawn many times over, a tread or a tile, counts for little. Only lines inside the lower storey's outside walls count: a frame,
a site or a grid may stand at the same place on two sheets while the house does not.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from statistics import median

from bim.bimmodel.elements import Line, Pt

LEAST_M = 0.25                # a shorter line is a dash, a tick or a letter
ALIKE_M = 0.004               # two lines are the same when their ends are this far apart, one laid on the other
STEP_M = 0.02                 # moves this near each other are one
AROUND_M = 0.6                # the house goes on this far past its outside walls: eaves, a sill, a step
ENOUGH, TWICE = 6.0, 2.0      # what the lines must weigh together, and how many times the next best move (W1.421: set once, on known houses)
APART_M = 2.0                 # and how far apart they lie, both ways: one stair or one bath lays no storey
AGREE_M = 0.05                # two signs agree when their moves are this near each other
MANY = 400                    # a line with more pairs of twins than this is a pattern, and says nothing
GAP_MM, DASH_MM = 1.6, 0.4    # paper: the gap between two dashes of one line, and the least a dash is long
OFF_MM, TURN_DEG = 0.1, 0.5   # how far off one line its dashes may lie, and lean

LINES, WORDS = "lines drawn on both plans", "words printed on both plans"


@dataclass(frozen=True)
class Plan:
    """What is drawn and printed on one storey's plan; `corners`: of its outside walls, as read; `scale`: 1 to this."""
    lines: Sequence[Line]
    words: Sequence[tuple[str, Pt]]
    corners: Sequence[Pt]
    scale: float


@dataclass(frozen=True)
class Laid:
    """`shift`: what to add to a place on the upper plan to stand on the same place of the lower one; None: not laid, and `why`. `signs`: what says so."""
    shift: Pt | None
    signs: tuple[str, ...] = ()
    why: str = ""
    weight: float = 0.0


def laid_over(up: Plan, low: Plan) -> Laid:
    if abs(up.scale - low.scale) > 0.01 * low.scale:
        return Laid(None, why="they are drawn at two scales")
    if not low.corners:
        return Laid(None, why="no outside wall is held on the lower one")
    xs, ys = zip(*low.corners, strict=True)
    x0, x1, y0, y1 = min(xs) - AROUND_M, max(xs) + AROUND_M, min(ys) - AROUND_M, max(ys) + AROUND_M

    def inside(p: Pt) -> bool:
        return x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    twins = _twins(whole(up.lines, up.scale), [s for s in whole(low.lines, low.scale) if inside(s[0]) and inside(s[1])])
    best, second = _best(twins)
    if best is None or best.weight < ENOUGH or best.weight < TWICE * second or not best.apart:
        return Laid(None, why="too few lines are drawn alike on both", weight=best.weight if best else 0.0)
    words = _words(up.words, [w for w in low.words if inside(w[1])], best.shift)
    return Laid(best.shift, (LINES, WORDS) if words else (LINES,), weight=best.weight)


def whole(lines: Iterable[Line], scale: float) -> list[Line]:
    """The lines as a person sees them: each long one, and dashes one after the other as the line they make. Dashed lines on a slope other than
    a full degree are left as they are."""
    k = scale / 1000
    long, rows = {}, defaultdict(list)
    for s in dict.fromkeys(tuple(sorted(s)) for s in lines):
        (p, q), n = s, math.dist(*s)
        if n < DASH_MM * k:
            continue
        if n > LEAST_M:
            long[s] = None
        deg = round(math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
        v = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        if abs((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) > n * math.sin(math.radians(TURN_DEG)):
            continue
        if deg == -90:
            deg, v = 90, (0.0, 1.0)
        rows[deg, round((p[1] * v[0] - p[0] * v[1]) / (OFF_MM * k))].append((*sorted((p[0] * v[0] + p[1] * v[1], q[0] * v[0] + q[1] * v[1])), s))
    for row in rows.values():
        row.sort()
        run = [row[0]]
        for x in (*row[1:], None):
            if x is not None and x[0] - max(r[1] for r in run[-3:]) <= GAP_MM * k:
                run.append(x)
                continue
            ends = sorted(p for r in run for p in r[2])
            if len(run) > 1 and math.dist(ends[0], ends[-1]) > LEAST_M:
                long[ends[0], ends[-1]] = None
            run = [x]
    return list(long)


@dataclass(frozen=True)
class _Move:
    shift: Pt
    weight: float
    apart: bool


def _twins(up: Sequence[Line], low: Sequence[Line]) -> dict[tuple[int, int], dict[Line, tuple[float, Pt]]]:
    """For each move, in steps: the upper lines it lays on a twin, what each weighs and the exact move."""
    mine, theirs = (defaultdict(list) for _ in range(2))
    for rows, lines in ((mine, up), (theirs, low)):
        for p, q in lines:
            rows[round((q[0] - p[0]) / ALIKE_M), round((q[1] - p[1]) / ALIKE_M)].append((p, q))
    out: dict[tuple[int, int], dict[Line, tuple[float, Pt]]] = defaultdict(dict)
    for (a, b), lines in mine.items():
        others = [s for i in (-1, 0, 1) for j in (-1, 0, 1) for s in theirs.get((a + i, b + j), ())]
        if not others or len(lines) * len(others) > MANY:
            continue
        weight = 1 / max(len(lines), len(others))
        for s in lines:
            for o in others:
                d = o[0][0] - s[0][0], o[0][1] - s[0][1]
                at = out[round(d[0] / STEP_M), round(d[1] / STEP_M)]
                at[s] = max(at.get(s, (0.0, d)), (weight, d))
    return out


def _best(twins: Mapping[tuple[int, int], Mapping[Line, tuple[float, Pt]]]) -> tuple[_Move | None, float]:
    """The move that lays most, and what the next best weighs: one that is not beside it."""
    def near(c: tuple[int, int]) -> dict[Line, tuple[float, Pt]]:
        got: dict[Line, tuple[float, Pt]] = {}
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for s, x in twins.get((c[0] + i, c[1] + j), {}).items():
                    got[s] = max(got.get(s, x), x)
        return got
    weight = {c: sum(w for w, _ in near(c).values()) for c in twins}
    if not weight:
        return None, 0.0
    top = max(weight, key=lambda c: (weight[c], -abs(c[0]), -abs(c[1]), c))
    on = near(top)
    wide = [max(m) - min(m) for m in ([(p[i] + q[i]) / 2 for p, q in on] for i in (0, 1))]
    second = max((w for c, w in weight.items() if max(abs(c[0] - top[0]), abs(c[1] - top[1])) * STEP_M > AGREE_M * 2), default=0.0)
    return _Move(tuple(median(d[i] for _, d in on.values()) for i in (0, 1)), weight[top], min(wide) > APART_M), second


def _words(up: Sequence[tuple[str, Pt]], low: Sequence[tuple[str, Pt]], shift: Pt) -> bool:
    """A word printed once on each plan that the move lays on itself. Words alone lay nothing: a note may be moved on its sheet."""
    once = [{t: at for t, at in ws if n[t] == 1 and len(t) > 1} for ws in (up, low) for n in [Counter(t for t, _ in ws)]]
    return any(math.dist((at[0] + shift[0], at[1] + shift[1]), once[1][t]) <= AGREE_M for t, at in once[0].items() if t in once[1])


__all__ = ["LINES", "WORDS", "Laid", "Plan", "laid_over", "whole"]
