"""Scratch (W1.435, marks b and c): every opening found in an outside wall of known houses, and what the area less openings says of it.

    python proto/w1435/meets.py HOUSE.json [HOUSE.json ..]

HOUSE.json as for `proto/w1272/house.py`. Prints ids, counts, metres and m2 only: storeys by their place in the file; no tag, room, sheet or printed word. Known houses only.
By its place alone, not by the names the code gives, so that it can find what the code forgets. SILENT must be 0.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import geometry as g
from bim.joblist import answers as an
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist.doubts import KINDS

ITEMS = {"gross": li.OUTSIDE_GROSS, "net": li.OUTSIDE_NET}
BY_M, NEAR_M = 0.3, 0.4                   # this near a wall's body it is that wall's; this near a place it is that opening's
WAYS = ("off", "no size", "wall waits", "asked", "SILENT")


def found(r) -> list[tuple[str, tuple[float, float], float]]:
    """All that either step found, with its place and its width as drawn: who found it, where, how wide. A gap with no tag inside a hole the look has is that one."""
    look = [("look", tuple(x["at"]), x["drawn_m"] or 0.0) for x in (*r.openings["openings"], *r.openings["not_held"])] if r.openings else []
    return look + [("doors", tuple(x["at"]), (x.get("hole") or [0])[0] or 0.0) for x in (*r.doors["outside"], *r.doors.get("loose_tags", ()))
                   if x.get("mark") or not any(math.dist(x["at"], at) <= max(NEAR_M, wide / 2) for _, at, wide in look)]


def nearest(h, st: str, at) -> tuple[str, float] | None:
    """The outside wall whose body is nearest to a place, and how far that is."""
    return min(((w.id, g.distance_to_segment(at, (w.start, w.end)) - w.thickness / 2) for w in h.model.walls.values() if w.storey == st and w.external), key=lambda x: x[1], default=None)


def way(h, st: str, at, wide: float, unsized) -> str:
    m, printed = h.model, at
    if near := nearest(h, st, at):                             # a tag is printed beside its wall
        w = m.walls[near[0]]
        along = g.sub(w.end, w.start)
        t = g.dot(g.sub(at, w.start), along) / g.dot(along, along)
        at = at if near[1] <= BY_M else (w.start[0] + along[0] * t, w.start[1] + along[1] * t)
    held = min((o for o in m.openings.values() if o.storey == st), key=lambda o: math.dist(pl.middle(m, o), at), default=None)
    if held and math.dist(pl.middle(m, held), at) <= max(NEAR_M, wide / 2, (held.width.number or 0.0) / 2):
        return "wall waits" if m.walls[held.wall].height.number is None else "no size" if held.id in unsized else "off"
    here = "({:.1f}, {:.1f})".format(*at)
    told = any(d.storey == st and (here in d.text or d.at and min(math.dist(d.at, at), math.dist(d.at, printed)) <= max(NEAR_M, wide / 2)) for d in h.doubts if li.OUTSIDE_NET in (*KINDS[d.kind].adds, *KINDS[d.kind].changes) and li.OUTSIDE_GROSS not in KINDS[d.kind].adds)
    return "asked" if told else "SILENT"


def count(house: dict) -> list[dict]:
    from proto.w1272 import house as command              # it reads drawings: the tests of `way` need no package for that
    pair = command.pair(house)
    w, out = an.work(pair, command.questions(house, {}), command.looks(house)), []
    for n, (h, readings) in enumerate(zip(w.both, pair, strict=True), 1):
        m = h.model
        for k, s in enumerate(house["storeys"]):
            st = s["name"]
            r = next(x for x in readings if x.storey == st)
            got = li.outside_areas(h, st)
            walls = {x.id: x for x in m.walls.values() if x.storey == st and x.external}
            seen: dict[str, list[str]] = {i: [] for i in walls}
            for who, at, wide in found(r):
                near = nearest(h, st, at)
                if near and near[1] <= (1.2 if who == "doors" else BY_M):
                    seen[near[0]].append(f"{who}: {way(h, st, at, wide, got.unsized if got else ())}")
            ways = Counter(x.split(": ")[1] for of in seen.values() for x in of)
            out.append({"storey": k, "reading": n, "looked for": r.openings is not None, **{x: ways[x] for x in WAYS},
                        "asked, one question a storey": sum(d.kind == "outside_left_in" and d.storey == st for d in h.doubts),
                        "tall": sum(d.kind == "outside_tall" and d.storey == st for d in h.doubts),
                        **{name: round(sum(x.quantity for x in li.lines(h) if (x.storey, x.item) == (st, item) and x.what != li.TOTAL), 2) for name, item in ITEMS.items()},
                        "walls": {i: {"m": round(x.length, 2), "high": x.height.number, "held": sum(o.wall == i for o in m.openings.values()), "found": seen[i]} for i, x in walls.items()}})
    return out


def main() -> None:
    for path in map(Path, sys.argv[1:]):
        house = json.loads(path.read_text())
        try:
            for row in count(house):
                print(house["job"], json.dumps(row))
        except (ValueError, SystemExit) as e:                 # its words may be printed ones: they stay on the screen of whoever runs it
            print(house["job"], "stopped, not counted:", type(e).__name__)
            print(e, file=sys.stderr)


if __name__ == "__main__":
    main()
