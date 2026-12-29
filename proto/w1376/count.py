"""Scratch (W1.376, mark e): how many wall and ceiling lines get a number from the heights step alone, and how many are still asked about.

    python proto/w1376/count.py HOUSE.json [HOUSE.json ..] [--heights FILE]      # --heights: for one house whose HOUSE.json does not name its file

HOUSE.json as for `proto/w1272/house.py`. Heights and levels given by hand are left out here, so that every height is the step's. Prints ids, counts and m2 only:
storeys by their place in the file, no room, sheet or printed word. A question is counted, not shown. Known houses only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import lines as li
from proto.w1272 import house as command

ITEMS = {"room walls": li.ROOM_WALLS, "inside walls, gross": li.WALL_GROSS, "outside walls, gross": li.OUTSIDE_GROSS, "ceilings": li.CEILING}
BY_HAND = ("height", "level", "floor to floor")
STEP = ("height_unsure", "height_two", "height_none", "height_parts", "height_lost", "level_unsure", "level")


def alone(house: dict, heights: str | None) -> dict:
    """The house with the step's heights and nobody else's."""
    out = {**house, "storeys": [{**s, "by_eye": [x for x in s.get("by_eye", ()) if x["kind"] not in BY_HAND]} for s in house["storeys"]]}
    return out | ({"heights": heights} if heights else {})


def count(house: dict) -> dict:
    """By storey and item: its lines, those that are a question, those on an assumed height, and their sum. And the rooms with a height, by its basis."""
    w = an.work(command.pair(house), command.questions(house, {}), command.looks(house))
    first, out = w.both[0], {"refused": [len(x.refused) for x in w.both], "storeys": []}
    for s in house["storeys"]:
        rooms = [r for r in first.model.rooms.values() if r.storey == s["name"] and li.is_listed(r)]
        doubts = [d for d in first.doubts if d.storey == s["name"]]
        items = {}
        for name, item in ITEMS.items():
            here = [x for x in w.lines if x.storey == s["name"] and x.item == item and x.what != li.TOTAL]
            items[name] = {"lines": len(here), "question": sum(x.basis is Basis.ASSUMED for x in here), "sum": round(sum(x.quantity for x in here), 2)}
        out["storeys"].append({"rooms": len(rooms), "height": {b.value: n for b in Basis if (n := sum(r.height.basis is b for r in rooms))}, "items": items,
                               "asked": {k: n for k in STEP if (n := sum(d.kind == k for d in doubts))}})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("house", nargs="+", type=Path)
    ap.add_argument("--heights")
    a = ap.parse_args()
    if a.heights and len(a.house) > 1:
        ap.error("--heights is for one house")
    for path in a.house:
        house = json.loads(path.read_text())
        try:
            print(house["job"], json.dumps(count(alone(house, a.heights)), indent=1))
        except (ValueError, SystemExit) as e:                 # its words may be printed ones: they stay on this machine's screen, for whoever runs it
            print(house["job"], "stopped, not counted:", type(e).__name__, file=sys.stdout)
            print(e, file=sys.stderr)


if __name__ == "__main__":
    main()
