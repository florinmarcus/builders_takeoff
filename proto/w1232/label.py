"""Scratch (W1.232): a fresh AI session names what code cannot: what stands in a gap, a room's ceiling.

    python proto/w1232/label.py CONFIG.json RUN_DIR names|gaps|rooms [--model VERSION] [--before RUN_DIR]

`names` before the first build.py (W1.337): what each text on the plan is the name of; once a reading, into names.json. Then `gaps`, then build.py again, then `rooms`, then build.py. Ids and words only, never a number. words.json keeps,
beside each word, the place it was given for: build.py refuses a word whose id has moved. `--before`: after a look again
(W1.242), a gap or a space that has not moved keeps the word it had, and only the others are asked about.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "w1228"), str(Path(__file__).resolve().parents[2])]
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, wrong
from bim.reader.floor.pictures import tiles
from bim.reader.floor.texts import page_texts, text_lines
from bim.reader.job.room_names import HOME, NONE, ROOM, UNSURE, asked

GAPS = (PROMPTS / "gaps.v2.md").read_text(encoding="utf-8")             # v1: up to W1.246, worded for one plan of B-002; v2: W1.249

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


SAME_M = 0.05


def kept(run: Path | None, now: list[dict], what: str) -> dict:
    """The words of the round before for what has not moved: a gap with both its ends, a space with its middle and area."""
    if run is None:
        return {}
    old, words = [json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in ("gaps", "words")]

    def near(p, q):
        return p == q if p is None or q is None else math.dist(p, q) <= SAME_M

    def same(x, y):
        if what == "gaps":
            return near(x["start"], y["start"]) and near(x["end"], y["end"])
        return near(x["at"], y["at"]) and abs(x["area_m2"] - y["area_m2"]) <= 0.01 * y["area_m2"]
    said = words["G" if what == "gaps" else "RG"]
    return {x["id"]: said[y["id"]] for x in now for y in old[what] if same(x, y) and y["id"] in said}


def name_texts(cfg: dict, run: Path, model: str) -> None:
    """What each text on the plan is the name of, by id: the pictures show where it stands, the list gives its words."""
    (run / "pictures0").mkdir(exist_ok=True)                  # the plain drawing: no id of ours may cover a text
    tiles(Path(cfg["plan"]), cfg["plan_box_mm"], [], run / "pictures0")
    texts = asked(page_texts(cfg["plan"]), tuple(cfg["plan_box_mm"]))
    styles = {s: f"S{i}" for i, s in enumerate(dict.fromkeys(t.style for _, t in texts), 1)}
    listed = "\n".join(f"- {i} {json.dumps(t.text, ensure_ascii=False)} at ({(t.box[0] + t.box[2]) * 5:.0f}, {(t.box[1] + t.box[3]) * 5:.0f}), {styles[t.style]}" for i, t in texts)
    got = ask(run, (PROMPTS / "room_text.v1.md").read_text(encoding="utf-8") + listed, model, "name_words",
              lambda y: wrong(y.get("T", {}), (i for i, _ in texts), {ROOM, HOME, NONE, UNSURE}), "room_text.v1.md")["T"] if texts else {}
    (run / "names.json").write_text(json.dumps([{"id": i, "text": t.text, "box": t.box, "said": got[i]} for i, t in texts], indent=1), encoding="utf-8")
    print(f"{len(texts)} texts asked about: { {w: list(got.values()).count(w) for w in (ROOM, HOME, NONE, UNSURE)} }")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("what", choices=["names", "gaps", "rooms"])
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--before", type=Path)
    a = ap.parse_args()
    if a.what == "names":
        return name_texts(json.loads(a.config.read_text(encoding="utf-8")), a.run, a.model)
    left = json.loads((a.run / "gaps.json").read_text(encoding="utf-8"))
    k = json.loads((a.run / "found.json").read_text(encoding="utf-8"))["scale"] / 1000
    path = a.run / "words.json"
    words = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"G": {}, "RG": {}}
    had = kept(a.before, left["gaps" if a.what == "gaps" else "regions"], "gaps" if a.what == "gaps" else "regions")
    if a.what == "gaps":
        new = [x for x in left["gaps"] if x["id"] not in had]
        listed = "\n".join(f"- {x['id']}: from {units(x['start'], k)} to " + (
            units(x["end"], k) if x["end"] else "nothing ahead") for x in new)
        got = ask(a.run, GAPS + "\n" + listed, a.model, "gap_words", lambda y: wrong(y.get("G", {}), (x["id"] for x in new)), "gaps.v2.md")["G"] if new else {}
        got |= had
        words["G"] = {x["id"]: {**got[x["id"]], "at": x["start"]} for x in left["gaps"]}
    else:
        new = [x for x in left["regions"] if x["id"] not in had]
        vs = heights(json.loads(a.config.read_text(encoding="utf-8"))["ceilings"])
        listed = "Spaces: " + ", ".join(f"{x['id']} at {units(x['at'], k)}" for x in new) + \
            "\nHeights on ceilings.png (place in % of the sheet from its top left): " + ", ".join(
                f"{v['id']} +{v['mm']} at {v['at_percent']}" for v in vs)
        got = ask(a.run, ROOMS + listed, a.model, "room_words",
                  lambda y: wrong(y.get("RG", {}), (x["id"] for x in new)), Path(__file__).name)["RG"] if new else {}
        got |= had
        words["RG"] = {x["id"]: {**got[x["id"]], "at": x["at"]} for x in left["regions"]}
        words["heights_mm"] = {v["id"]: v["mm"] for v in vs}
    path.write_text(json.dumps(words, indent=1), encoding="utf-8")
    print(f"{len(had)} kept from the round before, {len(new)} asked")
    print(json.dumps(got, indent=0))


if __name__ == "__main__":
    main()
