"""Statistics for a before and after on the same items (W1.269; design: architecture/design/evals.md, "Comparing two
versions of the drawing reader"). Standard library only; reads no file, so any scorer may import it.
"""
from __future__ import annotations

import math
import random
from collections.abc import Sequence

DRAWS, SEED, SHARE = 2_000, 20261227, 0.95

Range = tuple[float, float]
Floor = tuple[int, float, float]                                       # items, passed before, passed after


def binom_p(lost: int, won: int) -> float:
    """Exact two-sided McNemar p (binomial, p = 0.5) for lost against won. The sign test is the same sum."""
    n, k = lost + won, min(lost, won)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def least_p(units: int) -> float:
    """The smallest p a sign test over this many units can give: every one moves, all the same way."""
    return binom_p(0, units)


def margin(jobs: Sequence[Sequence[Floor]], draws: int = DRAWS, seed: int = SEED) -> Range | None:
    """The middle 95% of the change in the pass rate over the redraws. Groups first: whole jobs are drawn with replacement,
    then whole floors within each job drawn, never single items. None with one floor in all: nothing to draw from."""
    if sum(map(len, jobs)) < 2:
        return None
    if any(not floors or any(n <= 0 for n, _, _ in floors) for floors in jobs):
        raise ValueError("a job with no floor, or a floor with no item, cannot be drawn")
    rng = random.Random(seed)
    change = []
    for _ in range(draws):
        drawn = [f for floors in rng.choices(jobs, k=len(jobs)) for f in rng.choices(floors, k=len(floors))]
        n, before, after = (sum(column) for column in zip(*drawn))
        change.append((after - before) / n)
    change.sort()
    cut = int(draws * (1 - SHARE) / 2)
    return change[cut], change[-1 - cut]
