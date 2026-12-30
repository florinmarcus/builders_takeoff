"""What two plans that show one staircase settle of the floor a stair stands on (W1.430; design: architecture/design/quantities.md, "What the floor below tells"). It finds nothing new:
the pairs are those of `staircases.join`, by printed numbers, or by width and going. A pair made as the one left on each plan is a guess and settles nothing."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from bim.joblist import staircases as sc
from bim.joblist.stairs import WIDTH, Seen


def settled(plans: Sequence[tuple[Seen, ...] | None], runs: Sequence[tuple[sc.Run, ...] | None]) -> list[tuple[Seen, ...] | None]:
    """The stairs of each plan, lowest first, with what their pairs say of them. `runs`: the same stairs, in the same order, as facts. Either not handed over for a storey: as they are."""
    if any(x is None for x in (*plans, *runs)):
        return list(plans)
    for k, (seen, facts) in enumerate(zip(plans, runs, strict=True)):
        if [x.box for x in seen] != [x.box for x in facts]:
            raise ValueError(f"plan {k + 1}: its two files of stairs, stairs.json and stair_runs.json, are not of one run of the stairs step")
    got = sc.join(runs)
    return [tuple(_one(got, k, s, x) for s, x in zip(seen, facts, strict=True)) for k, (seen, facts) in enumerate(zip(plans, runs, strict=True))]


def _one(got: sc.Joined, k: int, s: Seen, x: sc.Run) -> Seen:
    at = _at(got.plans[k], x)
    if at is None:
        return s
    if s.is_stair and s.measured and s.doubts == (WIDTH,) and any(sc.same_width(x, y) and y.outline_sure for y in _partners(got, k, at)):
        s = replace(s, sure=True, doubts=())
    return replace(s, arrives=_arrives(got, k, at))


def _at(plan: Sequence[sc.Run], x: sc.Run) -> int | None:
    """Where this run is on its plan once those whose numbers go on are joined. In no one: None."""
    same = [i for i, y in enumerate(plan) if y.box == x.box]
    same = same or [i for i, y in enumerate(plan) if all(a <= b for a, b in zip(y.box[:2], x.box[:2], strict=True)) and all(a >= b for a, b in zip(y.box[2:], x.box[2:], strict=True))]
    return same[0] if len(same) == 1 else None


def _partners(got: sc.Joined, k: int, i: int) -> list[sc.Run]:
    """The run of the next plan it is paired with, one with one and by more than a guess."""
    of = [p for p in got.pairs if p.how != "left" and len(p.low) == len(p.up) == 1]
    return [got.plans[k + 1][p.up[0]] for p in of if (p.floor, p.low[0]) == (k, i)] + [got.plans[k - 1][p.low[0]] for p in of if (p.floor + 1, p.up[0]) == (k, i)]


def _arrives(got: sc.Joined, k: int, i: int) -> bool:
    """Its staircase comes from the floor below and none goes on from it; and every stair of this plan and of the one above is in a pair, so that none may be the one that belongs to it."""
    below = [p for p in got.pairs if p.floor + 1 == k and i in p.up]
    return len(below) == 1 and below[0].how != "left" and below[0].count == len(below[0].up) and not any(p.floor == k and i in p.low for p in got.pairs) and not any(at in (k, k + 1) for at, *_ in got.over)


__all__ = ["settled"]
