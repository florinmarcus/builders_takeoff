"""The plan of a floor as it is now, laid over the new one: which part of each held wall stands already, is new, or is not clear (W1.529, ticket 372;
design: architecture/design/bim-model-old-walls.md). Code alone finds and measures; the AI is not asked.

The rule and its numbers are those of the try (W1.521), where 98.7% of what it called was right on 8 floors; `evals/old_new.py` takes them from here."""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import groupby
from statistics import median

from bim.bimmodel.elements import Line, Pt, Wall
from bim.bimmodel.wall_parts import NEW, STANDS, UNCLEAR, WallPart
from bim.reader.job.plan_lines import (
    NEAR_M,
    TURNED,
    WIDE_M,
    Lines,
    across,
    apart,
    unit,
    way,
)

STEP_M, COARSE_M = 0.1, 0.5               # a wall is judged at each of these along its length; where the old plan lies is tried at fewer places
SURE_M = 0.015                            # the very same line, where the old plan lies that close; between the two nobody can tell
CROWD = 6                                 # so many other lines beside a wall, as boards or tiles have: one of them under each face proves nothing
LONG_M = 0.5                              # a shorter line does not vote on where the old plan lies
LEAST, RIVAL = 1 / 3, 0.9                 # it fits where so much of the held walls lies on it by both faces, and no other place comes so near to the best
ELSEWHERE_M, TURNED_OVER = 0.3, 1.0       # another place: this far off, or turned by so many degrees
GRAIN_M = 0.3                             # a shorter piece is a junction or a line's end, not a state of its own
BIN_M, PEAKS, TRIES = 0.02, 12, 6         # the distances voted on; the best of them each way; the best places each way round
MOST_OFF = 0.8                            # so much of the lines that answer one another lie within what is told as "off"
OWN_PLAN = 0.5                            # so much of the walls' faces has to lie on the lines of their own plan
ROUND_OFF = 1e-6

Place = Sequence[tuple[Pt, float]]        # one place along a wall: its point on either face, and the way that face runs


@dataclass(frozen=True)
class Fit:
    """From the new plan to the old one: turned by `turn` degrees about the sheet's corner, then moved.
    `share`: of the held walls, what lies on it by both faces.
    `off_m`: four in five of the lines that answer one another lie within it. `rival`: how well the next best place fits, of the best one."""
    turn: float
    move: Pt
    share: float = 0.0
    off_m: float = 0.0
    rival: float = 0.0

    def __call__(self, p: Pt) -> Pt:
        u = unit(self.turn)
        return u[0] * p[0] - u[1] * p[1] + self.move[0], u[1] * p[0] + u[0] * p[1] + self.move[1]

    @property
    def why_not(self) -> str:
        if self.share < LEAST:
            return f"only {self.share:.0%} of the walls lies on it"
        if self.rival > RIVAL:
            return f"another place fits nearly as well ({self.rival:.0%})"
        return f"it lies {self.off_m * 1000:.0f} mm off" if self.off_m > NEAR_M else ""


@dataclass(frozen=True)
class Laid:
    """`parts`: of each wall, from its start to its end; none where `why_not` says why old and new cannot be told apart on this floor."""
    fit: Fit | None
    why_not: str
    parts: Mapping[str, tuple[WallPart, ...]] = field(default_factory=dict)


def lay(walls: Sequence[Wall], new: Lines, old: Lines) -> Laid:
    """`walls`: those the BIM model holds on the floor, after their ends were moved and joined.
    `new`, `old`: the lines of the two plans, each in its own sheet's place."""
    if not walls:
        return Laid(None, "no wall is held on it")
    faces = [x for w in walls for _, both in along_wall(w, STEP_M) for x in both]
    if sum(new.off(p, a) is not None for p, a in faces) < len(faces) * OWN_PLAN:
        return Laid(None, "its walls do not lie on the lines of its own plan")
    fit = find(walls, old)
    if fit is None:
        return Laid(None, "the old plan has no lines in its box: a picture, or the wrong box")
    return Laid(fit, fit.why_not, {} if fit.why_not else {w.id: judge(w, fit, new, old) for w in walls})


def along_wall(w: Wall, step: float) -> Iterator[tuple[float, Place]]:
    """Along the wall, from its start: how much of its length each place stands for, 0 to 1."""
    n = max(1, round((math.dist(*w.face_a) + math.dist(*w.face_b)) / 2 / step))
    for i in range(n):
        t = (i + 0.5) / n
        yield 1 / n, [((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), way(a, b)) for a, b in (w.face_a, w.face_b)]


# ---- where the old plan lies ----------------------------------------------------------------------------------------------------------------------------

def find(walls: Sequence[Wall], old: Lines) -> Fit | None:
    """The place where most of the walls lie on lines of the old plan. None: there is nothing to lay one on the other by."""
    longs = [x for x in old.all if math.dist(*x) >= LONG_M]
    if not walls or not longs:
        return None
    faces, places = [f for w in walls for f in (w.face_a, w.face_b)], [both for w in walls for _, both in along_wall(w, COARSE_M)]
    best = []
    for quarter in range(4):
        tried = [(_share(x, places, old), x) for x in _tries(faces, longs, main_way(longs) - main_way(faces) + 90 * quarter)]
        # the best few are moved on by what is left, and then held against each other by how close they lie: on a hatched floor many places have a line within
        # reach of each face, and only the true one has it at its very place
        best += [_nearer(x, places, old) for _, x in sorted(tried, key=lambda y: -y[0])[:TRIES]]
    best.sort(key=lambda x: -_closeness(x, places, old))
    top, first = best[0], _closeness(best[0], places, old)
    others = [_closeness(x, places, old) for x in best if math.dist(x.move, top.move) > ELSEWHERE_M or abs(x.turn - top.turn) > TURNED_OVER]
    return replace(top, rival=max(others, default=0.0) / first if first else 1.0)


def main_way(lines: Sequence[Line]) -> float:
    """The angle, 0 to 90, that most of the length runs along or square to."""
    by: dict[int, float] = defaultdict(float)                 # by half a degree
    for a, b in lines:
        by[round(way(a, b) % 90 * 2) % 180] += math.dist(a, b)
    top = max(by, key=lambda k: by[k] + by.get((k + 1) % 180, 0) + by.get((k - 1) % 180, 0)) / 2
    near = [(x, math.dist(a, b)) for a, b in lines if abs(x := (way(a, b) - top + 45) % 90 - 45) <= 1]
    return (top + sum(x * n for x, n in near) / sum(n for _, n in near)) % 90


def _tries(faces: Sequence[Line], longs: Sequence[Line], turn: float) -> Iterator[Fit]:
    """The places that the lines of both plans vote for, turned this way."""
    x, main = Fit(turn, (0.0, 0.0)), main_way(longs)
    moved = [(x(a), x(b)) for a, b in faces]

    def lie(of: Sequence[Line], angle: float) -> list[tuple[float, float]]:
        u = unit(angle)
        return [(across(u, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)), math.dist(a, b)) for a, b in of if apart(way(a, b), angle) <= TURNED]
    one, other = (_peaks(lie(moved, a), lie(longs, a)) or [0.0] for a in (main, main + 90))
    u = unit(main)
    for d in one:
        for e in other:
            yield Fit(turn, (-u[1] * d - u[0] * e, u[0] * d - u[1] * e))


def _peaks(ours: Sequence[tuple[float, float]], theirs: Sequence[tuple[float, float]]) -> list[float]:
    """How far across to move, best first: each pair of lines that run the same way votes for the distance between them, by the shorter's length."""
    votes: dict[int, float] = defaultdict(float)
    for d, n in ours:
        for e, m in theirs:
            votes[round((e - d) / BIN_M)] += min(n, m)
    out: list[int] = []
    for k in sorted(votes, key=lambda k: -(votes[k] + votes.get(k - 1, 0) + votes.get(k + 1, 0))):
        if all(abs(k - x) > 4 for x in out):
            out.append(k)
            if len(out) == PEAKS:
                break
    return [k * BIN_M for k in out]


def _share(x: Fit, places: Sequence[Place], old: Lines) -> float:
    """Of the places along the walls, those where both faces lie on a line: in a hatched floor or among furniture one face soon does, two rarely."""
    return sum(all(old.off(x(p), a + x.turn) is not None for p, a in both) for both in places) / len(places)


def _closeness(x: Fit, places: Sequence[Place], old: Lines) -> float:
    """As the share, each place by its worse face: whole at the very line, nothing at the edge of what counts."""
    def by(p: Pt, a: float) -> float:
        d = old.off(x(p), a + x.turn)
        return 0.0 if d is None else 1 - abs(d) / NEAR_M
    return sum(min(by(p, a) for p, a in both) for both in places) / len(places)


def _nearer(x: Fit, places: Sequence[Place], old: Lines) -> Fit:
    """Moved on by what is left between the lines that answer one another, twice; then told how well it lies."""
    def left(most: float) -> list[tuple[float, float]]:
        return [(d, a + x.turn) for both in places for p, a in both if (d := old.off(x(p), a + x.turn, most)) is not None]
    for _ in range(2):
        by: dict[int, list[tuple[float, float]]] = defaultdict(list)
        for d, a in left(NEAR_M):
            a = round(a % 180, 1) % 180                       # as `off` took it: across a line that runs at 179 degrees is the other way than at 1
            by[round(a / 90) % 2].append((-d, a - 180) if a > 135 else (d, a))
        move = list(x.move)
        for some in by.values():
            d, u = median(d for d, _ in some), unit(median(a for _, a in some))
            move = [move[0] - u[1] * d, move[1] + u[0] * d]
        x = Fit(x.turn, (move[0], move[1]))
    wide = sorted(abs(d) for d, _ in left(WIDE_M))
    return replace(x, share=_share(x, places, old), off_m=wide[int(len(wide) * MOST_OFF)] if wide else math.inf)


# ---- what each wall is ----------------------------------------------------------------------------------------------------------------------------------

def judge(w: Wall, at: Fit, new: Lines, old: Lines) -> tuple[WallPart, ...]:
    """Part by part along the wall, from its start."""
    each = [(state_at(both, at, new, old), share * w.length) for share, both in along_wall(w, STEP_M)]
    runs = [(state, sum(m for _, m in some)) for state, some in groupby(each, key=lambda x: x[0])]
    settled = [(state, sum(m for _, m in some)) for state, some in groupby(_settled(runs), key=lambda x: x[0])]
    out, start = [], 0.0
    for state, m in settled:
        out.append(WallPart(start, start := start + m, state))
    return (*out[:-1], replace(out[-1], end=w.length))


def state_at(both: Place, at: Fit, new: Lines, old: Lines) -> str:
    """One place. A face counts where the new plan draws it: both on the old plan too, at the very place, it stands; none near, it is new; else nobody can tell.
    Empty where the new plan draws neither: an opening, or the wall's end in a corner."""
    sure = min(NEAR_M, max(SURE_M, 2 * at.off_m))             # an old plan drawn by another hand lies less close everywhere
    offs = [old.off(at(p), a + at.turn) for p, a in both if new.off(p, a) is not None]
    if not offs:
        return ""
    if all(d is None for d in offs):
        return NEW
    if any(d is None or abs(d) > sure for d in offs):
        return UNCLEAR
    (p, a), (q, _) = both
    beside = old.crowd(at(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)), a + at.turn, math.dist(p, q) / 2 + NEAR_M)
    return UNCLEAR if beside >= CROWD else STANDS


def _settled(runs: Sequence[tuple[str, float]]) -> Iterator[tuple[str, float]]:
    """Each piece with its state. An opening, or a piece too short to be one, takes what the nearest pieces on both its sides say that are drawn
    and long enough; at a wall's end only what is under 0.3 m in all takes what its one side says. With none
    beside it the whole wall is too short, or is drawn nowhere."""
    firm = [bool(state) and m >= GRAIN_M - ROUND_OFF for state, m in runs]
    for i, (state, m) in enumerate(runs):
        left = next((j for j in range(i - 1, -1, -1) if firm[j]), None)
        right = next((j for j in range(i + 1, len(runs)) if firm[j]), None)
        beside = {runs[j][0] for j in (left, right) if j is not None}
        end = () if (left is None) == (right is None) else runs[left + 1:] if right is None else runs[:right]
        if firm[i]:
            yield state, m
        elif len(beside) == 1 and sum(n for _, n in end) < GRAIN_M + ROUND_OFF:
            yield next(iter(beside)), m
        else:
            yield state if beside and state else UNCLEAR, m


__all__ = ["STEP_M", "Fit", "Laid", "along_wall", "find", "judge", "lay", "state_at"]
