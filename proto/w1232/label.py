"""Scratch (W1.232): a fresh AI session names what code cannot: what stands in a gap, a room's ceiling.

    python proto/w1232/label.py CONFIG.json RUN_DIR gaps|rooms [--model opus]

`gaps` first, then build.py again, then `rooms`, then build.py. Ids and words only, never a number. words.json keeps,
beside each word, the place it was given for: build.py refuses a word whose id has moved.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "w1228"), str(Path(__file__).resolve().parents[2])]
from measure import text_lines
from trace_walls import ask

GAPS = """You label a building plan for an estimator. In ./pictures2: plan_r*_c*.png are overlapping tiles of one floor
plan. Added by us: a faint blue grid; coloured outlines round the walls the program holds (purple: found, orange: traced,
blue: piers); purple boxed ids G1, G2 ... near the middle of a gap between two wall ends (or at a wall end with nothing
ahead of it); RG ids mark empty spaces. In ./pictures the same plan without the outlines, and ceilings.png, its ceiling
plan (walls black).

For each gap below say what stands in the straight line from the one wall end to the other:
- "open between rooms": nothing is built there; the two spaces run into each other.
- "glazed screen": a thin framed screen, with or without a door (marked CW on the plan).
- "wall line through an opening": it is the line of one wall, with a door or window in it.
- "already closed": something the program holds stands in the gap, or the end just stops at the drawing's edge or
  against another wall: nothing to close.
- "not sure".
Answer with ONE JSON object only: {"G": {"G1": {"what": "", "why": ""}}, "doubts": [""]}

Gaps (positions in the grid's units): """

ROOMS = """You label a building plan for an estimator. In ./pictures2: plan_r*_c*.png are overlapping tiles of one floor
plan; purple boxed ids RG1, RG2 ... mark its spaces (ignore the other ids). In ./pictures: ceilings.png is the same
floor's ceiling plan, walls black, heights printed like +2400. Match each space to the ceiling plan by its shape and place.

For each RG id say:
- "is": what the space is: room, corridor, cupboard, shaft, lift, stair, void, cannot tell.
- "ceiling": "flat" (one level over the whole space), "sloping or stepped" (two or more levels printed or drawn),
  "none" (a stair, lift, shaft or void), "cannot tell" (nothing printed for it on the ceiling plan).
- "height": the V id of the printed height that applies to a flat ceiling, else "". Never write a number.
Answer with ONE JSON object only: {"RG": {"RG1": {"is": "", "ceiling": "", "height": "", "why": ""}}, "doubts": [""]}

"""


def units(p, k):
    return f"({p[0] / k * 10:.0f}, {-p[1] / k * 10:.0f})"


def heights(ceilings: str) -> list[dict]:
    """The heights printed on the ceiling plan: V1 ..., the page's own numbers, and where, in % of the sheet."""
    page = pymupdf.open(ceilings)[0]
    w, h = page.rect.width * 25.4 / 72, page.rect.height * 25.4 / 72
    out = []
    for t in text_lines(page):
        m = re.search(r"\+\s*(\d{4})$", t["text"])
        if m:
            b = t["box"]
            out.append({"id": f"V{len(out) + 1}", "mm": int(m[1]), "at_percent": [round(50 * (b[0] + b[2]) / w),
                                                                                  round(50 * (b[1] + b[3]) / h)]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("what", choices=["gaps", "rooms"])
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    left = json.loads((a.run / "gaps.json").read_text())
    k = json.loads((a.run / "found.json").read_text())["scale"] / 1000
    path = a.run / "words.json"
    words = json.loads(path.read_text()) if path.exists() else {"G": {}, "RG": {}}
    if a.what == "gaps":
        listed = "\n".join(f"- {x['id']}: from {units(x['start'], k)} to " + (
            units(x["end"], k) if x["end"] else "nothing ahead") for x in left["gaps"])
        got = ask(a.run, GAPS + "\n" + listed, a.model, "gap_words")["G"]
        if set(got) != {x["id"] for x in left["gaps"]}:
            raise SystemExit("gap ids missing or unknown")
        words["G"] = {x["id"]: {**got[x["id"]], "at": x["start"]} for x in left["gaps"]}
    else:
        vs = heights(json.loads(a.config.read_text())["ceilings"])
        listed = "Spaces: " + ", ".join(f"{x['id']} at {units(x['at'], k)}" for x in left["regions"]) + \
            "\nHeights on ceilings.png (place in % of the sheet from its top left): " + ", ".join(
                f"{v['id']} +{v['mm']} at {v['at_percent']}" for v in vs)
        got = ask(a.run, ROOMS + listed, a.model, "room_words")["RG"]
        if set(got) != {x["id"] for x in left["regions"]}:
            raise SystemExit("space ids missing or unknown")
        words["RG"] = {x["id"]: {**got[x["id"]], "at": x["at"]} for x in left["regions"]}
        words["heights_mm"] = {v["id"]: v["mm"] for v in vs}
    path.write_text(json.dumps(words, indent=1))
    print(json.dumps(got, indent=0))


if __name__ == "__main__":
    main()
