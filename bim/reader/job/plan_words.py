"""What one plan prints that may be the tag of an opening: its tags, and its plain numbers, for the search of schedule sheets (design:
architecture/design/bim-reader-job.md, "Which sheets print the sizes")."""
from __future__ import annotations

import json
from pathlib import Path

from bim.bimmodel.elements import Pt
from bim.reader.job.opening_sheet import read_printed
from bim.reader.job.opening_tags import Printed, key, tags_on
from bim.reader.job.schedule_sheets import PLAIN_NO

ROUND_MM = 30.0               # a tag of the plan is printed no further outside its box


def plan_tags(config: Path) -> set[str]:
    """The keys of the tags printed on one plan, in its box or just outside it."""
    cfg = json.loads(config.read_text(encoding="utf-8"))
    return {t.key for t in tags_on(read_printed(Path(cfg["plan"]))) if _in_box(t.at, cfg["plan_box_mm"])}


def plan_numbers(config: Path) -> set[str]:
    """The plain numbers printed on one plan: some may be doors' numbers, and only a door schedule says which."""
    return {key(t) for w in _on_plan(config) if PLAIN_NO.fullmatch(t := w.text.strip("()[],:;"))}


def _on_plan(config: Path) -> list[Printed]:
    cfg = json.loads(config.read_text(encoding="utf-8"))
    return [w for w in read_printed(Path(cfg["plan"])) if _in_box(w.at, cfg["plan_box_mm"])]


def _in_box(at: Pt, box: list[float]) -> bool:
    x0, y0, x1, y1 = box
    return x0 - ROUND_MM <= at[0] <= x1 + ROUND_MM and y0 - ROUND_MM <= at[1] <= y1 + ROUND_MM


__all__ = ["plan_numbers", "plan_tags"]
