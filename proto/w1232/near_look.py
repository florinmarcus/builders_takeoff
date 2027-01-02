"""Scratch (W1.377): one close picture of each door drawn with no wall held, and what a fresh AI session says of it, by id
(design: architecture/design/reader-doors.md, "A door with no wall"). Called by doors.py."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pymupdf

from bim.faults import Refused
from bim.reader.floor.ask import PROMPTS, ask, wrong
from bim.reader.job.lone_doors import WORDS, Drawn

ACROSS_M, PX = 3.0, 1000
SAME_M = 0.005                       # a door this near an earlier one, as wide, is that one
MM = 25.4 / 72


def ready(new: Path, saved: bool) -> None:
    """The folder of the step, without the pictures of its last question from a run before: the first ones do not see them, and are marked without (W1.514)."""
    new.mkdir(parents=True, exist_ok=True)
    if not saved:
        shutil.rmtree(new / "near", ignore_errors=True)


def look(new: Path, plan: Path, k: float, doors: dict[str, Drawn], model: str, saved: bool, keep: Path | None) -> tuple[dict[str, str], int]:
    """What the AI says of each, and the calls it took. `saved`: only what near.json has. `keep`: an earlier run, whose words stand for a door that has not moved."""
    got: dict[str, dict] = {}
    if saved and (new / "near.json").exists():
        got = json.loads((new / "near.json").read_text(encoding="utf-8"))["S"]
    elif keep and not saved and (keep / "near.json").exists():
        said = json.loads((keep / "near.json").read_text(encoding="utf-8"))["S"]
        old = [x for x in json.loads((keep / "doors.json").read_text(encoding="utf-8"))["alone"] if x["id"] in said]
        for i, d in doors.items():
            same = [x["id"] for x in old if math.dist(x["at"], d.middle) < SAME_M and abs(x["width_m"] - d.width) < SAME_M]
            if len(same) == 1:
                got[i] = said[same[0]]
    fresh, calls = [i for i in doors if i not in got], 0
    if fresh and not saved:
        shutil.rmtree(new / "near", ignore_errors=True)
        (new / "near").mkdir()
        for i in fresh:
            _picture(plan, k, i, doors[i], new / "near" / f"{i}.png")
        got |= ask(new, (PROMPTS / "door_alone.v1.md").read_text(encoding="utf-8") + "\n".join(f"- {i}" for i in fresh), model, "near",
                   lambda y: wrong({i: x["what"] for i, x in y.get("S", {}).items()}, fresh, WORDS), "door_alone.v1.md",
                   shape={"S?": {"*": {"what": str}}})["S"]
        calls = 1 + (new / "near_refused.json").exists()
    if not saved and doors:
        (new / "near.json").write_text(json.dumps({"S": got}, indent=1), encoding="utf-8")
    if why := wrong({i: x["what"] for i, x in got.items()}, list(got) if saved else list(doors), WORDS):
        raise Refused(f"the answer on the doors with no wall is refused: {why}")
    return {i: x["what"] for i, x in got.items() if i in doors}, calls


def _picture(plan: Path, k: float, i: str, d: Drawn, to: Path) -> None:
    page = pymupdf.open(plan)[0]
    un = page.derotation_matrix
    (x, y), half = (d.middle[0] / k / MM, -d.middle[1] / k / MM), ACROSS_M / k / MM / 2
    size = 2 * half / PX                                      # one pixel, on the page
    a, b = [pymupdf.Point(p[0] / k / MM, -p[1] / k / MM) for p in d.shut]
    page.draw_line(a * un, b * un, color=(0.9, 0, 0), width=5 * size)
    box = pymupdf.Rect(x - half, y - half, x - half + 90 * size, y - half + 50 * size)
    page.draw_rect(box * un, color=(0.6, 0, 0.6), fill=(1, 0.95, 0.2), width=2 * size)
    page.insert_text(pymupdf.Point(box.x0 + 14 * size, box.y1 - 12 * size) * un, i, fontsize=36 * size, color=(0.6, 0, 0.6), rotate=page.rotation, fontname="hebo")
    page.get_pixmap(matrix=pymupdf.Matrix(1 / size, 1 / size), clip=pymupdf.Rect(x - half, y - half, x + half, y + half)).save(to)


__all__ = ["look"]
