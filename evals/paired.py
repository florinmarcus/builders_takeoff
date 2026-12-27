"""Statistics for a before and after on the same items (W1.269; design: architecture/design/evals.md, "Comparing two
versions of the drawing reader"). Standard library only; reads no file, so any scorer may import it.
"""
from __future__ import annotations

import math
import random
from collections.abc import Sequence

DRAWS, SEED, SHARE = 10_000, 20261227, 0.95

Range = tuple[float, float]


def binom_p(lost: int, won: int) -> float:
    """Exact two-sided McNemar p (binomial, p = 0.5) for lost against won. The sign test is the same sum."""
    n, k = lost + won, min(lost, won)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def least_p(units: int) -> float:
    """The smallest p a sign test over this many units can give: every one moves, all the same way."""
    return binom_p(0, units)


def bootstrap(units: Sequence[tuple[int, float, float]], draws: int = DRAWS, seed: int = SEED) -> dict[str, Range] | None:
    """95% ranges of the pass rate before, after, and of its change. units: one (items, passed before, passed after) for
    each job, or each floor, drawn whole and with replacement. None with fewer than two units: nothing to draw from."""
    if len(units) < 2:
        return None
    if any(n <= 0 for n, _, _ in units):
        raise ValueError("a unit with no item cannot be drawn")
    rng = random.Random(seed)
    before, after, change = [], [], []
    for _ in range(draws):
        drawn = rng.choices(units, k=len(units))
        n, a, b = (sum(column) for column in zip(*drawn))
        before.append(a / n)
        after.append(b / n)
        change.append((b - a) / n)
    cut = int(draws * (1 - SHARE) / 2)

    def middle(values: list[float]) -> Range:
        values.sort()
        return values[cut], values[-1 - cut]
    return {"before": middle(before), "after": middle(after), "change": middle(change)}
