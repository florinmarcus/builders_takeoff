"""Scratch (W1.511): which walls held as inside walls look out of the house, floor by floor. It only reads and prints; it changes no list.

    python proto/w1511/count.py HOUSE.json ...              # HOUSE.json as `proto/w1272/house.py` takes it; its first reading
    count.rows(held)                                        # or from any `held.Held`

A row: the storey, and each wall as the reading calls it, with its length and the parts that look out, each with its length and its two ends on the plan in metres; and what may fool the look on that storey:
rooms and outside walls refused, a ring that does not close, and whether the storey is asked about roof space behind its walls already (`roof_behind`)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import geometry as g
from bim.bimmodel.seen_through import looks_out
from bim.joblist import held


def rows(h: held.Held) -> list[dict]:
    """Each storey once, also one with no such wall."""
    own, out = {i: k for (_, k), i in h.ids.items()}, []
    for st in h.model.storeys:
        walls = [w for w in h.model.walls.values() if w.storey == st]
        found = looks_out(walls, [r for r in h.model.rooms.values() if r.storey == st])
        on = [d for d in h.doubts if d.storey == st]
        behind = {i for d in on if d.kind == "roof_behind" for i in d.about}
        out.append({"storey": st, "inside_walls": sum(not w.external for w in walls), "roof_behind": bool(behind), "ring_open": any(d.kind == "no_ring" for d in on),
                    "outside_walls_refused": sum(d.kind == "outside_wall_lost" for d in on), "rooms_refused": [called for (s, _), (called, _) in h.lost_rooms.items() if s == st],
                    "walls": [{"wall": own.get(i, i), "long_m": round(w.length, 2), "roof_behind": i in behind,
                               "parts": [{"long_m": round(g.length(x), 2), "from": _place(x[0]), "to": _place(x[1])} for x in found[i]]}
                              for i in sorted(found, key=lambda i: -sum(map(g.length, found[i]))) for w in (h.model.walls[i],)]})
    return out


def _place(p) -> list[float]:
    return [round(c, 2) for c in p]


def main(files: list[str]) -> None:
    from proto.w1272 import house as hs
    for f in files:
        house = json.loads(Path(f).read_text(encoding="utf-8"))
        for r in rows(held.hold(hs.reading(house, 0))):
            print(json.dumps({"house": house["job"], **r}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
