"""Which few walls a floor has to do without, so that our code gets to its end (W1.558; design: architecture/design/reader-walls.md,
"A wall our code cannot finish"). Plain code: it knows no wall and no file, only names and whether a try ended."""
from __future__ import annotations

from collections.abc import Callable, Collection, Sequence


def fewest(names: Sequence[str], ends: Callable[[frozenset[str]], bool], first: Collection[str] = ()) -> frozenset[str] | None:
    """The smallest set that has to be left out, looked for by halves; None: nothing helps. Each call of `ends` does the whole step again with these
    left out, and may raise where the time is over. `names`: the cheapest to lose first, as of two that would do it is the earlier one that goes.
    `first`: what the fault had in hand."""
    known: dict[frozenset[str], bool] = {}

    def once(out: frozenset[str]) -> bool:                   # a try is the whole step: none is made twice
        if out not in known:
            known[out] = ends(out)
        return known[out]
    for name in first:
        if name in names and once(frozenset([name])):
            return frozenset([name])
    if not names or not once(frozenset(names)):
        return None
    got = _within(frozenset(), False, list(names), once)
    return got if once(got) else None                        # with less left out a fault may come back: then nothing is known


def _within(out: frozenset[str], changed: bool, names: list[str], ends: Callable[[frozenset[str]], bool]) -> frozenset[str]:
    """What of `names` has to go besides `out`. `changed`: `out` has grown since it was last tried."""
    if changed and ends(out):
        return frozenset()
    if len(names) == 1:
        return frozenset(names)
    cheap, dear = names[:len(names) // 2], names[len(names) // 2:]
    of_dear = _within(out | frozenset(cheap), True, dear, ends)
    return of_dear | _within(out | of_dear, bool(of_dear), cheap, ends)


__all__ = ["fewest"]
