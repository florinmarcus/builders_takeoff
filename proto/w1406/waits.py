"""Scratch (W1.406): what "an opening taller than its outside wall makes that wall wait" costs on known houses.

    python proto/w1406/waits.py HOUSE.json [HOUSE.json ..]

HOUSE.json as for `proto/w1272/house.py`. Each house is held three times: the rule off, for doors only, and for doors and windows. Prints ids, counts, metres and m2 only:
storeys by their place in the file, no room, sheet, tag or printed word. Known houses only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.joblist import answers as an
from bim.joblist import held
from bim.joblist import lines as li
from proto.w1272 import house as command

ITEMS = {"gross": li.OUTSIDE_GROSS, "net": li.OUTSIDE_NET, "room walls": li.ROOM_WALLS}
RULE = held._openings_in
KEPT = {"off": lambda h, r: [], "doors": lambda h, r: [x for x in RULE(h, r) if not x[0].startswith("window ")], "doors and windows": RULE}


def count(house: dict) -> list[dict]:
    """By storey, for each way: the outside walls held, those with no height, their metres, and the areas."""
    out = [{} for _ in house["storeys"]]
    for way, kept in KEPT.items():
        held._openings_in = kept
        try:
            w = an.work(command.pair(house), command.questions(house, {}), command.looks(house))
        finally:
            held._openings_in = RULE
        m = w.both[0].model
        for n, s in enumerate(house["storeys"]):
            walls = [x for x in m.walls.values() if x.storey == s["name"] and x.external]
            wait = [x for x in walls if x.height.number is None]
            out[n][way] = {"outside walls": len(walls), "wait": len(wait), "wait_m": round(sum(x.length for x in wait), 2),
                           "asked": sum(d.kind == "outside_tall" and d.storey == s["name"] for d in w.both[0].doubts),
                           **{k: round(sum(x.quantity for x in w.lines if x.storey == s["name"] and x.item == i and x.what != li.TOTAL), 2) for k, i in ITEMS.items()}}
    return out


def main() -> None:
    for path in map(Path, sys.argv[1:]):
        house = json.loads(path.read_text())
        try:
            print(house["job"], json.dumps(count(house), indent=1))
        except (ValueError, SystemExit) as e:                 # its words may be printed ones: they stay on the screen of whoever runs it
            print(house["job"], "stopped, not counted:", type(e).__name__)
            print(e, file=sys.stderr)


if __name__ == "__main__":
    main()
