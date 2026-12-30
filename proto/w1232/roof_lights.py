"""Scratch (W1.419): the roof lights of one floor. Code finds the boxes and the words; two fresh AI sessions say, by id, what each is; code measures.

    python proto/w1232/roof_lights.py CONFIG.json RUN_DIR find
    python proto/w1232/roof_lights.py CONFIG.json RUN_DIR ask [--model opus] [--saved]

After the last build.py of the reading, which writes RUN_DIR/answers.json anew and without them. `find`: RUN_DIR/roof_lights, the candidates and two pictures of each. `ask`: two blind looks,
then `roof_lights` in answers.json. `--saved`: with the looks that are there, no AI call.
Design: architecture/design/bim-reader-job.md, "Roof lights".
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from find import page_texts
from trace_walls import PROMPTS, ask, wrong

from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.roof_lights import LEAST_M2, UNSURE, WHAT, Candidate, candidates, settled

NOW, LOOKS = "v1", ("look_1", "look_2")
ROUND_M, PX, MM = 1.8, 1100, 25.4 / 72          # so much of the plan on each side of a box; the picture's longer side; mm to a point of the page


def find(cfg: dict, run: Path) -> None:
    from bim.reader.job.boxes import boxes       # the one finder (W1.420)
    k = json.loads((run / "found.json").read_text())["scale"] / 1000
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    drawn = [s for s in dict.fromkeys(read_door_sheet(Path(cfg["plan"])).lines(k * 1000)) if all(x0 < p[0] / k < x1 and y0 < -p[1] / k < y1 for p in s)]
    words = [(t.text, ((t.box[0] + t.box[2]) / 2 * k, -(t.box[1] + t.box[3]) / 2 * k)) for t in page_texts(cfg["plan"])]
    spaces = {r["id"]: [[tuple(p) for p in loop] for loop in r["points"]] for r in json.loads((run / "gaps.json").read_text())["regions"]}
    every = boxes(drawn, LEAST_M2, k * 1000)
    found = candidates(every, words, spaces)
    out = run / "roof_lights"
    shutil.rmtree(out, ignore_errors=True)
    for look in LOOKS:                           # a folder each with the pictures alone: a look sees neither the other one nor the numbers
        (out / look).mkdir(parents=True)
        for c in (c for c in found if c.corners):
            for marked in (False, True):
                picture(cfg["plan"], k, c, marked, out / look / f"{c.id}{'_id' * marked}.png")
    (out / "candidates.json").write_text(json.dumps([{"id": c.id, "at": c.at, "corners": c.corners, "crossed": c.crossed, "word": c.word, "word_at": c.word_at} for c in found], indent=1))
    print(f"{len(every)} boxes, {sum(bool(c.corners) for c in found)} asked about: {sum(c.crossed for c in found)} with a cross, {sum(bool(c.corners and not c.crossed) for c in found)} plain with a word, "
          f"{sum(not c.corners for c in found)} more a word alone, a question by itself")


def picture(plan: str, k: float, c: Candidate, marked: bool, to: Path) -> None:
    page = pymupdf.open(plan)[0]
    un = page.derotation_matrix
    pts = [pymupdf.Point(p[0] / k / MM, -p[1] / k / MM) for p in c.corners]
    m = ROUND_M / k / MM
    clip = pymupdf.Rect(min(p.x for p in pts) - m, min(p.y for p in pts) - m, max(p.x for p in pts) + m, max(p.y for p in pts) + m) & page.rect
    size = max(clip.width, clip.height) / PX                  # one pixel, on the page
    if marked:
        mid = (pts[0] + pts[2]) / 2                           # a little outside, so that no line of the drawing is under ours
        page.draw_polyline([(mid + (p - mid) * (1 + 8 * size / abs(p - mid))) * un for p in (*pts, pts[0])], color=(0.9, 0, 0), width=4 * size)
        box = pymupdf.Rect(clip.x0, clip.y0, clip.x0 + (30 + 22 * len(c.id)) * size, clip.y0 + 50 * size)
        page.draw_rect(box * un, color=(0.6, 0, 0.6), fill=(1, 0.95, 0.2), width=2 * size)
        page.insert_text(pymupdf.Point(box.x0 + 14 * size, box.y1 - 12 * size) * un, c.id, fontsize=36 * size, color=(0.6, 0, 0.6), rotate=page.rotation, fontname="hebo")
    page.get_pixmap(matrix=pymupdf.Matrix(1 / size, 1 / size), clip=clip).save(to)


def words_of(got: dict) -> dict[str, str]:
    return {i: x["what"] for i, x in got.get("K", {}).items()}


def label(run: Path, model: str, saved: bool) -> None:
    folder = run / "roof_lights"
    found = [Candidate(c["id"], tuple(c["at"]), c["corners"] and tuple(map(tuple, c["corners"])), c["crossed"], c["word"], c["word_at"] and tuple(c["word_at"]))
             for c in json.loads((folder / "candidates.json").read_text())]
    ids = [c.id for c in found if c.corners]
    prompt = (PROMPTS / f"roof_lights.{NOW}.md").read_text() + "\n".join(f"- {i}" for i in ids)

    def refused(got: dict) -> str | None:
        return wrong(words_of(got), ids, set(WHAT))
    said: list[dict[str, str]] = []
    for look in LOOKS if ids else ():
        got = json.loads((folder / look / "said.json").read_text()) if saved else ask(folder / look, prompt, model, "said", refused)
        if why := refused(got):
            raise SystemExit(f"{look}: the answer is refused: {why}")
        said.append(words_of(got))
    path = run / "answers.json"
    answers = json.loads(path.read_text())
    answers["roof_lights"] = [{"id": c.id, "at": c.at, "corners": c.corners, "word": c.word, "what": what} for c, what in settled(found, said)]
    path.write_text(json.dumps(answers, indent=1))
    n = {w: sum(x["what"] == w for x in answers["roof_lights"]) for w in sorted(WHAT)}
    print(f"{len(ids)} asked about, {sum(len({s[i] for s in said}) > 1 for i in ids)} not the same to both looks: {n}; {n[UNSURE]} for a person")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("step", choices=["find", "ask"])
    ap.add_argument("--model", default="opus")
    ap.add_argument("--saved", action="store_true")
    a = ap.parse_args()
    if a.step == "find":
        find(json.loads(a.config.read_text()), a.run)
    else:
        label(a.run, a.model, a.saved)
