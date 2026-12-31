"""Which parts of a storey's inside walls look out of the house, and what may fool that look there (W1.511; design: architecture/design/bim-model-inside.md,
"An inside wall that looks out"). It only reads: no list asks by it yet, no number moves and no wall is turned."""
from __future__ import annotations

from collections.abc import Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.bimmodel.seen_through import looks_out
from bim.joblist.held import Held


def rows(h: Held) -> list[dict]:
    """Each storey once, also one with no such wall. A wall goes by the reading's own id, with its length and the parts that look out, each with its length
    and its ends, metres on the plan. Beside them what may fool the look: rooms and outside walls refused, a ring that does not close; and whether the
    storey is asked about roof space behind its walls already (`roof_behind`), as no wall is asked about twice."""
    own, out = {i: k for (_, k), i in h.ids.items()}, []
    for st in h.model.storeys:
        walls = [w for w in h.model.walls.values() if w.storey == st]
        found = looks_out(walls, [r for r in h.model.rooms.values() if r.storey == st])
        on = [d for d in h.doubts if d.storey == st]
        behind = {i for d in on if d.kind == "roof_behind" for i in d.about}
        out.append({
            "storey": st, "inside_walls": sum(not w.external for w in walls),
            "roof_behind": bool(behind), "ring_open": any(d.kind == "no_ring" for d in on),
            "outside_walls_refused": sum(d.kind == "outside_wall_lost" for d in on),
            "rooms_refused": [called for (s, _), (called, _) in h.lost_rooms.items() if s == st],
            "walls": [{"wall": own.get(i, i), "long_m": round(h.model.walls[i].length, 2), "roof_behind": i in behind,
                       "parts": [{"long_m": round(g.length(x), 2), "from": _place(x[0]), "to": _place(x[1])} for x in found[i]]}
                      for i in sorted(found, key=lambda i: -sum(map(g.length, found[i])))]})
    return out


def _place(p: Pt) -> Sequence[float]:
    return [round(c, 2) for c in p]


__all__ = ["rows"]
