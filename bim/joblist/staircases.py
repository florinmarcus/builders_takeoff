"""The runs of each plan to staircases, one for each floor climbed (W1.352; design: architecture/design/bim-reader-job.md, "One staircase across the floors").

No place across plans is known, so what pairs two plans is what a run says of itself: its printed step numbers, else its width and its going. Metres."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

WIDTH_M, GOING_M = 0.02, 0.005            # alike: fitted on ten houses we had seen, so it proves nothing on a new one
EPS = 1e-9
GAP = 2                                   # printed numbers go on: the next one, or one hidden by a landing or the break line


@dataclass(frozen=True)
class Run:
    """One run, or a stair with its turn, on one plan, as the stairs step saves it; or several, joined by their numbers. `treads`: the tread lines drawn;
    `width`, `going`: None where it was not measured; `sure`: that it is a stair; `outline_sure`: that its width is right; `goes_on`: another row of treads stands at its end, so the two may be one stair; `levels`: the floor levels its plan prints."""
    box: tuple[float, float, float, float]
    width: float | None
    going: float | None
    treads: int
    numbers: tuple[int, ...]
    flights: int
    winders: bool
    landings: tuple[float | None, ...]
    sure: bool
    outline_sure: bool
    goes_on: bool
    levels: tuple[float, ...]

    @property
    def middle(self) -> tuple[float, float]:
        return (self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2

    @property
    def counts(self) -> bool:
        """Sure to be a stair, and measured: only such a one is paired."""
        return self.sure and self.width is not None and self.going is not None


@dataclass(frozen=True)
class Pair:
    """`count` staircases between a plan and the next: read from the runs `low` and `up`, by their number on each plan. `how`: numbers, alike or left."""
    floor: int
    low: tuple[int, ...]
    up: tuple[int, ...]
    count: int
    how: str
    split: bool = False                   # the numbers run on through one of the two floors to another staircase


@dataclass(frozen=True)
class Joined:
    plans: tuple[tuple[Run, ...], ...]    # the runs of each plan, joined by their numbers
    pairs: tuple[Pair, ...]
    over: tuple[tuple[int, tuple[int, ...], int], ...]       # (plan, runs, how many of them no pair explains)


def saved_runs(rows: Sequence[dict]) -> tuple[Run, ...]:
    return tuple(Run(**{**x, **{k: tuple(x[k]) for k in ("box", "numbers", "landings", "levels")}}) for x in rows)


def goes_on(a: Run, b: Run) -> bool:
    return a.counts and b.counts and bool(a.numbers and b.numbers) and 1 <= min(b.numbers) - max(a.numbers) <= GAP


def alike(a: Run, b: Run) -> bool:
    return same_width(a, b) and abs(a.going - b.going) <= GOING_M + EPS and not apart(a, b)


def same_width(a: Run, b: Run) -> bool:
    return a.width is not None and b.width is not None and abs(a.width - b.width) <= WIDTH_M + EPS


def apart(a: Run, b: Run) -> bool:
    """Both print numbers, and they are not of one staircase."""
    return bool(a.numbers and b.numbers) and not goes_on(a, b) and not set(a.numbers) & set(b.numbers)


def on_one_plan(runs: Sequence[Run]) -> tuple[Run, ...]:
    """Two runs are joined where the numbers of one go on in the other, and in no third."""
    out = list(runs)
    while True:
        after = {i: [j for j, b in enumerate(out) if goes_on(a, b)] for i, a in enumerate(out)}
        pair = next(((i, js[0]) for i, js in after.items() if len(js) == 1 and sum(js[0] in x for x in after.values()) == 1), None)
        if pair is None:
            return tuple(out)
        a, b = (out[i] for i in pair)
        one = replace(a, box=(*map(min, a.box[:2], b.box[:2]), *map(max, a.box[2:], b.box[2:])), width=(b if b.outline_sure and not a.outline_sure else a).width, treads=a.treads + b.treads, numbers=(*a.numbers, *b.numbers),
                      flights=a.flights + b.flights, winders=a.winders or b.winders, landings=(*a.landings, None, *b.landings), sure=a.sure and b.sure, outline_sure=a.outline_sure or b.outline_sure, goes_on=False,
                      levels=tuple(sorted({*a.levels, *b.levels})))
        out = [x for i, x in enumerate(out) if i not in pair] + [one]


def join(plans: Sequence[Sequence[Run]]) -> Joined:
    """The staircases of a house, its plans lowest first. Only runs sure to be a stair, and measured, are paired."""
    plans = tuple(on_one_plan(p) for p in plans)
    pairs: list[Pair] = []
    for k, (low, up) in enumerate(pairwise(plans)):
        a, b = ([i for i, x in enumerate(p) if x.counts] for p in (low, up))
        strong = [(i, j) for i in a for j in b if goes_on(low[i], up[j])]
        sole = [(i, j) for i, j in strong if sum(i == x for x, _ in strong) == 1 == sum(j == y for _, y in strong)]
        pairs += [Pair(k, (i,), (j,), 1, "numbers") for i, j in sole]
        a, b = [i for i in a if i not in {x for x, _ in sole}], [j for j in b if j not in {y for _, y in sole}]
        pairs += [Pair(k, x, y, min(len(x), len(y)), "alike") for x, y in _groups([(i, j) for i in a for j in b if (i, j) in strong or alike(low[i], up[j])])]
    for k, (low, up) in enumerate(pairwise(plans)):
        x, y = _unused(plans, pairs, k), _unused(plans, pairs, k + 1)
        if len(x) == len(y) == 1 and not apart(low[x[0]], up[y[0]]):
            pairs.append(Pair(k, tuple(x), tuple(y), 1, "left"))
    through = {(p.floor + 1, j) for p in pairs for j in p.up} & {(p.floor, i) for p in pairs for i in p.low}
    on = {x for p in pairs if p.how == "numbers" for x in ((p.floor, p.low[0]), (p.floor + 1, p.up[0]))}
    split = through & on
    pairs = [replace(p, split=bool(split & {*((p.floor, i) for i in p.low), *((p.floor + 1, j) for j in p.up)})) for p in pairs]
    return Joined(plans, tuple(sorted(pairs, key=lambda p: p.floor)), tuple(_over(plans, pairs)))


def _groups(edges: Sequence[tuple[int, int]]) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    """The runs that fit each other, straight or through a third."""
    out: list[tuple[set[int], set[int]]] = []
    for i, j in edges:
        hit = [g for g in out if i in g[0] or j in g[1]]
        out = [g for g in out if g not in hit] + [({i}.union(*(g[0] for g in hit)), {j}.union(*(g[1] for g in hit)))]
    return [(tuple(sorted(x)), tuple(sorted(y))) for x, y in out]


def _sides(p: Pair, plan: int) -> tuple[int, ...]:
    return p.low if p.floor == plan else p.up if p.floor + 1 == plan else ()


def _unused(plans: Sequence[Sequence[Run]], pairs: Sequence[Pair], plan: int) -> list[int]:
    return [i for i, x in enumerate(plans[plan]) if x.counts and not any(i in _sides(p, plan) for p in pairs)]


def _over(plans: Sequence[Sequence[Run]], pairs: Sequence[Pair]) -> list[tuple[int, tuple[int, ...], int]]:
    """On each plan, the runs that are more than the staircases they were paired in; and those not sure to be a stair, or not measured."""
    out = []
    for k, runs in enumerate(plans):
        left = {i for i, x in enumerate(runs) if x.counts}
        while left:
            group = {min(left)}
            while more := {i for p in pairs if group & set(_sides(p, k)) for i in _sides(p, k)} - group:
                group |= more
            left -= group
            if (n := len(group) - sum(p.count for p in pairs if group & set(_sides(p, k)))) > 0:
                out.append((k, tuple(sorted(group)), n))
        out += [(k, (i,), 1) for i, x in enumerate(runs) if not x.counts]
    return out


__all__ = ["Joined", "Pair", "Run", "alike", "join", "on_one_plan", "same_width", "saved_runs"]
