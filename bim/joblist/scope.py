"""Which elements of a floor are of the part that is theirs (W1.543; design: architecture/design/run.md, "Only a part is theirs"). Reads the BIM model."""
from __future__ import annotations

from collections.abc import Collection
from itertools import pairwise

from bim.bimmodel import BimModel, Wall
from bim.bimmodel import geometry as g


def beside(m: BimModel, w: Wall, theirs: Collection[str]) -> tuple[float, float, float]:
    """The length of a wall in three: where one of their rooms stands on either side; where only other rooms do; and where no room is held on either."""
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    on = []                                                   # (from, to, whether the room is theirs)
    for r in (r for r in m.rooms.values() if r.storey == w.storey):
        for e in (e for loop in r.loops for e in loop if (e.kind, e.id) == ("wall", w.id)):
            lo, hi = sorted(min(max(g.dot(g.sub(p, w.start), u), 0.0), w.length) for p in (e.start, e.end))
            on.append((lo, hi, r.id in theirs))
    out = [0.0, 0.0, 0.0]
    for a, b in pairwise(sorted({0.0, w.length, *(x for y in on for x in y[:2])})):
        whose = {x[2] for x in on if x[0] <= a and b <= x[1]}
        out[0 if True in whose else 1 if whose else 2] += b - a
    return tuple(out)


__all__ = ["beside"]
