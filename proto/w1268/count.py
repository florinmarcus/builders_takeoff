"""Scratch (W1.268): a blind AI count of one floor's walls. It sees the plan only, never a reading or a figure of ours.

    python proto/w1268/count.py CONFIG.json SCALE OUT_DIR

CONFIG is the reading's own config (plan, plan_box_mm): the box is where the plan stands on the sheet, nothing else is
taken from it. Writes pictures/ and count.json. The rules it counts by: requirements/briefs/W1.268.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from bim import faults
from bim.reader.floor import pictures
from bim.reader.floor.ask import AI, ask, lacks

PROMPT = Path(__file__).parent / "prompts" / "count_walls.v1.md"


def main(config: Path, scale: int, out: Path) -> None:
    cfg = json.loads(config.read_text())
    pics = out / "pictures"
    pics.mkdir(parents=True, exist_ok=True)
    box = cfg["plan_box_mm"]
    pictures.TILE, pictures.STEP, pictures.PX_MM = (150.0, 112.0), (130.0, 94.0), 10
    pictures.tiles(Path(cfg["plan"]), box, [], pics)
    page = pymupdf.open(cfg["plan"])[0]
    z = 1500 / max(box[2] - box[0], box[3] - box[1]) * 25.4 / 72
    page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=pymupdf.Rect(*(v * 72 / 25.4 for v in box))).save(
        pics / "overview.png")
    got = ask(out, PROMPT.read_text().replace("1:SCALE", f"1:{scale}"), AI, "count", lacks("outlines", "inside"), PROMPT.name,
              shape=dict)
    print(out.name, len(got["outlines"]), "outlines", len(got["inside"]), "inside walls")


if __name__ == "__main__":
    with faults.command():
        main(Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]).resolve())
