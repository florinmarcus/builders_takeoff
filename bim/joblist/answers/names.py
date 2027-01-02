"""What a wall or a door is called in both readings, so that an answer finds it again
(design: architecture/design/questions.md). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence

from bim.joblist import openings as op
from bim.joblist.compare import pair_rooms
from bim.joblist.held import Held

WALL_M = 0.3                              # two walls this near each other, end for end, are one


Name = tuple[str, str]                    # a storey, and what one of its elements is called in every run and in both readings


def _names(both: Sequence[Held]) -> tuple[dict[Name, Name], dict[Name, Name]]:
    """Each reading's own ids, as (storey, id), to lasting names, from the run with no answers. The id held is no name: it moves when another element is
    left out. The second reading's go by the first's in the same place."""
    a, b = both
    pairs = pair_rooms(a.model, b.model, listed=False) | _pair_walls(a, b) | op.pair_windows(a, b)
    own = own_ids(a)
    return {k: k for k in own.values()}, {_raw(k): own.get(pairs.get(i, ""), _second(_raw(k), b)) for k, i in b.ids.items()}


def own_ids(h: Held) -> dict[str, Name]:
    """Each id held to the reading's own, under which a question seen by eye keeps it."""
    return {i: _raw(k) for k, i in h.ids.items()}


def _held(names: Mapping[str, Name], storey: str, of: Iterable[str]) -> tuple[str, ...]:
    """The ids held of these names. A space found again without a wall answers for each of its parts."""
    want = set(of)
    return tuple(i for i, (st, x) in names.items() if st == storey and (x in want or want & set(x.split("+"))))


def _raw(k: Name) -> Name:
    return k[0], k[1].split("/")[0] if k[1].startswith("R") else k[1]            # the parts of a space an answer parts keep its name


def _second(k: Name, h: Held) -> Name:
    """What only the second reading has, marked as its own; but for a window, whose name is the one look's, given to both."""
    return k if k in op.names(h) else (k[0], f"2:{k[1]}")


def _called(both: Sequence[Held], names: Sequence[Mapping[Name, Name]]) -> tuple[dict[str, Name], dict[str, Name]]:
    """Each id held in this run to its lasting name. The one way from an element in a doubt or an answer to the same element in another run."""
    (one, two), (a, b) = map(own_ids, both), (h.model for h in both)
    first, second = {i: names[0].get(k, k) for i, k in one.items()}, {i: names[1].get(k, _second(k, both[1])) for i, k in two.items()}
    if any(h.into for h in both):                             # a room found again without a wall: named by the first reading's in the same place, too
        second |= {i: first[of] for i, of in pair_rooms(a, b, listed=False).items() if i in b.rooms and (two[i] not in names[1] or one[of] not in names[0])}
    return first, second


def _pair_walls(a: Held, b: Held) -> dict[str, str]:
    out = {}
    for w in b.model.walls.values():
        near = {v.id: min(max(math.dist(w.start, p), math.dist(w.end, q)) for p, q in ((v.start, v.end), (v.end, v.start))) for v in a.model.walls.values() if v.storey == w.storey}
        if near and min(near.values()) < WALL_M:
            out[w.id] = min(near, key=lambda i: near[i])
    return out
