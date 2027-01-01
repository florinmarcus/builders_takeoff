"""What the sheet prints on and beside the plan: the rooms' names, their areas and the room list (design: architecture/design/bim-reader-job.md)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from bim.reader.floor.texts import page_texts
from bim.reader.floor.walls import FloorBuild
from bim.reader.job.room_names import Printed, Text, room_names
from bim.reader.job.room_names import asked as texts_asked


@dataclass(frozen=True)
class NamesRead:
    texts: list
    printed: Printed


def read(b: FloorBuild, run: Path) -> NamesRead:
    cfg, st, ask = b.cfg, b.st, b.ask
    texts, box = page_texts(cfg["plan"]), tuple(cfg["plan_box_mm"])
    printed = room_names(texts, box, ai_said(run, texts_asked(texts, box)))        # W1.337: the AI says which text names a room; no answer there: code alone
    names = printed.names
    for n in names:
        if n.listed is not None:
            ask(f"{n.number or n.name}: the name prints {n.area} m2 and the room list {n.listed} m2: which is right?", n.name)
    if printed.denied:
        ask("code reads these as rooms' names and the AI says they are none; no room is named by them: " + "; ".join(n.name for n in printed.denied), st)
    on_plan = [(i, t) for i, t in printed.lone_areas if inside(t.box, cfg["plan_box_mm"])]
    if on_plan:
        ask("area read, no name: which room is each? " + "; ".join(f"{i} {t.text}" for i, t in on_plan), st)
    return NamesRead(texts, printed)


def inside(box, plan) -> bool:
    return plan[0] <= (box[0] + box[2]) / 2 <= plan[2] and plan[1] <= (box[1] + box[3]) / 2 <= plan[3]


def ai_said(run: Path, now) -> dict[Text, str] | None:
    """What the AI calls each text (label.py names), by its id and place; None where it was not asked."""
    if not (run / "names.json").exists():
        return None
    had = {x["id"]: x for x in json.loads((run / "names.json").read_text(encoding="utf-8"))}
    if [(i, t.text, list(t.box)) for i, t in now] != [(i, x["text"], x["box"]) for i, x in had.items()]:
        raise SystemExit("names.json is of other texts than the plan's: run label.py names again")
    return {t: had[i]["said"] for i, t in now}
