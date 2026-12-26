"""Scratch (W1.228): the plan with the list's P numbers on it, from the BIM model's axes.

    python proto/w1228/plan_picture.py CONFIG.json RUN_DIR OUT_DIR      (after sheet.py wrote names.json)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

MM = 25.4 / 72


def main(config: Path, run: Path, out: Path) -> None:
    cfg, a = json.loads(config.read_text()), json.loads((run / "answers.json").read_text())
    scale = json.loads((run / "measured.json").read_text())["scale"]
    names = json.loads((out / "names.json").read_text())
    page = pymupdf.open(cfg["plan"])[cfg.get("plan_page", 1) - 1]
    un = page.derotation_matrix
    xs, ys = [], []
    for w in a["walls"].values():
        if w["existing"]:
            continue
        (x0, y0), (x1, y1) = [(p[0] * 1000 / scale, -p[1] * 1000 / scale) for p in w["axis"]]
        xs += [x0, x1]
        ys += [y0, y1]
        flat = abs(x1 - x0) > abs(y1 - y0)
        f = 0.5 if not w["doors"] else 0.8 if flat else 0.15           # clear of the doors
        x, y = min(x0, x1) + abs(x1 - x0) * f, min(y0, y1) + abs(y1 - y0) * f
        at = (x - 2.5, y + 6.5) if flat else (x + 2, y + 1)
        t = names[w["id"]]
        p = pymupdf.Point(at[0] / MM, at[1] / MM)
        page.draw_rect(pymupdf.Rect(p.x - 2, p.y - 11, p.x + 7.5 * len(t) + 1, p.y + 3) * un, color=(0.6, 0, 0.6),
                       fill=(1, 1, 1), width=0.8)
        page.insert_text(p * un, t, fontsize=11, color=(0.6, 0, 0.6), rotate=page.rotation, fontname="hebo")
    clip = pymupdf.Rect((min(xs) - 15) / MM, (min(ys) - 12) / MM, (max(xs) + 15) / MM, (max(ys) + 12) / MM)
    page.get_pixmap(dpi=170, clip=clip).save(out / "plan.png")


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:4]))
