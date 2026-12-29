"""One storey's finished floor level, said in several places: two sheets that print two levels are a question (design:
architecture/design/heights.md, "One storey, two levels")."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from itertools import combinations

from bim.reader.job.heights.printed import PrintedNumber
from bim.reader.job.heights.settle import (
    AGAINST_M,
    DISAGREE,
    ONLY_ITS_FLOOR,
    Asked,
    Settled,
)
from bim.reader.job.heights.sheets import storeys_in


def compare_floor_levels(storeys: Sequence[Settled]) -> list[Settled]:
    """The storeys as given, but where a storey's level clashes: a question, and no level that stands on either number."""
    said = [[*s.floor_picks, *(x for below in storeys if _just_under(below, s) for x in below.above_picks)] for s in storeys]
    clashes = [_clash(x) for x in said]
    doubted = {x.id for xs, clash in zip(said, clashes, strict=True) if clash for x in xs}
    return [_without(s, c, doubted) for s, c in zip(storeys, clashes, strict=True)]


def _just_under(a: Settled, b: Settled) -> bool:
    x, y = storeys_in(a.storey), storeys_in(b.storey)
    return len(x) == len(y) == 1 and min(x) + 1 == min(y)


def _clash(said: Sequence[PrintedNumber]) -> tuple[PrintedNumber, ...]:
    """The two farthest apart that stand on two sheets, or none."""
    far = [(round(abs(a.metres - b.metres), 4), a, b) for a, b in combinations(dict.fromkeys(said), 2) if (a.sheet, a.page) != (b.sheet, b.page)]
    away, a, b = max(far, key=lambda x: x[0], default=(0.0, None, None))
    return (a, b) if away > AGAINST_M else ()


def _without(s: Settled, clash: Sequence[PrintedNumber], doubted: set[str]) -> Settled:
    """`doubted`: every level said for a storey that clashes, on whatever sheet; the storey below ends on one."""
    if clash:                                                 # said with its numbers, so not also as "not sure"
        s = replace(s, floor=None, asked=[*(q for q in s.asked if q.says != ONLY_ITS_FLOOR), Asked(DISAGREE, (), " or ".join(f"{x.metres:.3f} m ({x.text!r}, {x.sheet}, page {x.page})" for x in clash))])
    return replace(s, floor_to_floor=None) if doubted & {x.id for x in s.span_picks} else s
