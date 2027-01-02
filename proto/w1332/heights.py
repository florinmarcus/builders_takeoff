"""Scratch (W1.332): the ceiling heights and storey levels of a house, off its sheets (design: architecture/design/heights.md).

    python proto/w1332/heights.py CONFIG.json RUN_DIR [--model VERSION] [--only list|ask|settle]

CONFIG.json (outside git): {"job", "sheets": the folder of the job's PDFs, "storeys": [{"name", "plan", "page", "box_mm", "scale"}]}; a HOUSE.json with "sheets" will do.
`list`: which sheets, their numbers with ids, the pictures. `ask`: two blind sessions a storey; an answer that is there is kept. `settle`: heights.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "w1232"), str(Path(__file__).resolve().parents[1] / "w1228"), str(Path(__file__).resolve().parents[2])]
from bim import faults
from bim.faults import Refused
from bim.reader.floor.ask import AI, ask, exact
from bim.reader.floor.texts import page_texts as plan_texts
from bim.reader.job.heights.hand_on import hand_on
from bim.reader.job.heights.labels import fault
from bim.reader.job.heights.printed import (
    CEILING_PLAN,
    PrintedNumber,
    marks,
    may_hold,
    printed_numbers,
)
from bim.reader.job.heights.settle import Room, settle
from bim.reader.job.heights.sheets import (
    Left,
    choose,
    near_copies,
    storeys_in,
    storeys_named,
)
from bim.reader.job.level_sheet import LevelSheet, page_texts, read_level_sheet
from bim.reader.job.room_names import room_names

ASKED = Path(__file__).parent / "prompts" / "heights.v3.md"
SHAPE = {"heights": {"*": {"id?": str, "is?": str, "less?": [str]}}, "rooms": {"*": {"ceiling?": str, "height?": str, "against?": [str]}},
         "storey": {"floor?": str, "floor_to_floor?": (dict, str)}, "rest_of_storey": str}              # of an answer, as `labels.fault` counts on it
PROMPT = ASKED.read_text()
MM = 25.4 / 72
SMALL_MM = 290                                        # the short side of an A3 sheet: anything less is a report's page
TILE_MM, TILE_PX, LAP = 290.0, 1900, 0.12
PURPLE = (0.6, 0, 0.6)


def pages(folder: Path) -> tuple[list[LevelSheet], int]:
    """Every page of A3 or more, its text only; and how many were smaller."""
    out, small = [], 0
    for f in sorted(p for p in folder.iterdir() if p.suffix.lower() == ".pdf"):
        for n, pg in enumerate(pymupdf.open(f)):
            if min(pg.rect.width, pg.rect.height) * MM < SMALL_MM:
                small += 1
            else:
                out.append(LevelSheet(f.name, n + 1, (0.0, 0.0, pg.rect.width * MM, pg.rect.height * MM), None, page_texts(pg), ()))
    return out, small


def rooms_of(s: dict) -> list[Room]:
    found = room_names(plan_texts(s["plan"], s["page"] - 1), tuple(s["box_mm"]))
    boxes = [(t.text, ((t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2)) for _, t in found.unsure]
    return [Room(f"RM{n}", name, at) for n, (name, at) in enumerate([*((x.name, x.at) for x in found.names), *boxes], 1)]


def mark(page, box_mm, words: str, size: float) -> None:
    """A box round a text and its id beside it, on the sheet as it is shown."""
    un = page.derotation_matrix
    x0, y0, x1, y1 = (v / MM for v in box_mm)
    page.draw_rect(pymupdf.Rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1) * un, color=PURPLE, width=0.6)
    wide = pymupdf.get_text_length(words, "hebo", size)
    at = pymupdf.Point(x1 + 2, (y0 + y1) / 2 + size * 0.35) if x1 - x0 >= y1 - y0 else pymupdf.Point((x0 + x1) / 2 - wide / 2, y0 - 3)
    page.draw_rect(pymupdf.Rect(at.x - 1, at.y - size * 0.85, at.x + wide + 1, at.y + size * 0.25) * un, color=PURPLE, fill=(1, 1, 1), width=0.4)
    page.insert_text(at * un, words, fontsize=size, color=PURPLE, rotate=page.rotation, fontname="hebo")


def picture(page, out: Path, name: str, box_mm) -> None:
    """The whole box, and overlapping tiles of it."""
    x0, y0, x1, y1 = box_mm
    whole = pymupdf.Rect(*(v / MM for v in box_mm)) & page.rect
    page.get_pixmap(matrix=pymupdf.Matrix(*[TILE_PX / whole.width] * 2), clip=whole).save(out / f"{name}_whole.png")
    cols, rows = (max(1, round((b - a) / TILE_MM + 0.2)) for a, b in ((x0, x1), (y0, y1)))
    if cols * rows == 1:
        return
    w, h = (x1 - x0) / cols, (y1 - y0) / rows
    for r in range(rows):
        for c in range(cols):
            clip = pymupdf.Rect(*(v / MM for v in (x0 + (c - LAP) * w, y0 + (r - LAP) * h, x0 + (c + 1 + LAP) * w, y0 + (r + 1 + LAP) * h))) & whole
            page.get_pixmap(matrix=pymupdf.Matrix(*[TILE_PX / clip.width] * 2), clip=clip).save(out / f"{name}_{'abcdefgh'[r]}{c + 1}.png")


def one_sheet(folder: Path, pics: Path, i: str, s: LevelSheet, kind: str, title: str, rooms: list[str]) -> tuple[dict, list[PrintedNumber]] | None:
    """A sheet's numbers, and its pictures with their ids; None when none of them may be a height."""
    full = read_level_sheet(folder / s.drawing, s.page - 1, None, None, s.drawing)
    got = printed_numbers(full, i, kind, rooms)
    if not may_hold(got):
        return None
    page = pymupdf.open(folder / s.drawing)[s.page - 1]
    near = marks(got)
    for box, ids in near:
        mark(page, box, ids, 7 if full.box[2] < 500 else 9)
    around = tuple(f(box[k] for box, _ in near) for k, f in enumerate((min, min, max, max)))
    picture(page, pics, i, tuple(max(full.box[k], around[k] - 60) if k < 2 else min(full.box[k], around[k] + 60) for k in range(4)))
    return {"id": i, "sheet": s.drawing, "page": s.page, "kind": kind, "title": title, "storeys": sorted(storeys_named(s)) if kind == CEILING_PLAN else []}, got


def list_all(cfg: dict, run: Path) -> None:
    folder = Path(cfg["sheets"])
    found, small = pages(folder)
    used, left = choose(found)
    pics = run / "pictures"
    pics.mkdir(parents=True, exist_ok=True)
    sheets, numbers = [], []
    rooms = {s["name"]: rooms_of(s) for s in cfg["storeys"]}
    names = [r.name for v in rooms.values() for r in v]
    with ProcessPoolExecutor() as pool:               # a big sheet takes half a minute, and none needs another
        jobs = [(s, kind, title, pool.submit(one_sheet, folder, pics, f"S{n}", s, kind, title, names)) for n, (s, kind, title) in enumerate(used, 1)]
        for s, kind, title, job in jobs:
            if job.result() is None:
                left.append(Left(s.drawing, s.page, f"{kind} ({title}), and no number on it may be a height"))
            else:
                sheets.append(job.result()[0])
                numbers += job.result()[1]
    for s in cfg["storeys"]:
        page = pymupdf.open(s["plan"])[s["page"] - 1]
        for r in rooms[s["name"]]:
            mark(page, (r.at[0] - 2, r.at[1] - 2, r.at[0] + 2, r.at[1] + 2), r.id, 9 if page.rect.width * MM > 500 else 7)
        out = pics / key(s["name"])
        out.mkdir(exist_ok=True)
        picture(page, out, "plan", s["box_mm"])
    kept = {s["id"] for s in sheets}
    issues = near_copies([(f"S{n}", s) for n, (s, _, _) in enumerate(used, 1) if f"S{n}" in kept])
    (run / "listed.json").write_text(json.dumps({"sheets": sheets, "near_copies": issues, "left": [asdict(x) for x in left], "small_pages": small, "numbers": [asdict(x) for x in numbers],
                                                 "rooms": {k: [asdict(r) for r in v] for k, v in rooms.items()}}, indent=1))
    print(f"{len(sheets)} sheets used, {len(left)} left out, {small} small pages not looked at; {len(numbers)} numbers; rooms " + ", ".join(f"{k} {len(v)}" for k, v in rooms.items()))


def key(storey: str) -> str:
    return storey.lower().replace(" ", "_")


def for_storey(listed: dict, storey: str) -> list[dict]:
    """The sheets shown for a storey: every one, but a ceiling plan whose title names another."""
    mine = storeys_in(storey)
    return [s for s in listed["sheets"] if not s["storeys"] or not mine or mine & set(s["storeys"])]


def number(x: dict) -> PrintedNumber:
    return PrintedNumber(**{**x, "beside": tuple(x["beside"]), "box": tuple(x["box"])})


def prompt_for(listed: dict, storey: str) -> tuple[str, set[str]]:
    shown, rows, ids = for_storey(listed, storey), [], set()
    for s in shown:
        rows.append(f"\n{s['id']}: a sheet of kind \"{s['kind']}\", titled \"{s['title']}\"")
        for x in (number(x) for x in listed["numbers"] if x["id"].startswith(s["id"] + ".")):
            ids.add(x.id)
            rows.append(x.listed())
    here = {s["id"] for s in shown}
    rows += [f"\n{a} and {b}: two issues of one sheet" for a, b in listed["near_copies"] if {a, b} <= here]
    rooms = "\n".join(f"- {r['id']}: {r['name']}" for r in listed["rooms"][storey])
    return PROMPT.replace("{storey}", storey) + f"\nRooms:\n{rooms}\n\nSheets and their printed numbers:" + "\n".join(rows), ids


def ask_all(cfg: dict, run: Path, model: str) -> None:
    listed = json.loads((run / "listed.json").read_text())

    def one(job: tuple[str, int]) -> str:
        storey, n = job
        here = run / f"{key(storey)}_look{n}"
        prompt, ids = prompt_for(listed, storey)

        def refused(x: dict) -> str | None:
            return fault(x, ids, [r["id"] for r in listed["rooms"][storey]])
        if (old := here / "heights.json").exists() and not refused(json.loads(old.read_text())):     # a refused answer stays on disk
            return f"{storey}, look {n}: kept"
        pics = here / "pictures"
        pics.mkdir(parents=True, exist_ok=True)       # its own folder: a look never sees the other's answer
        for f in (*(run / "pictures" / key(storey)).glob("*.png"), *(p for s in for_storey(listed, storey) for p in (run / "pictures").glob(f"{s['id']}_*.png"))):
            if not (pics / f.name).exists():
                (pics / f.name).write_bytes(f.read_bytes())
        ask(here, prompt, model, "heights", refused, ASKED.name, shape=SHAPE)
        return f"{storey}, look {n}: done"
    with ThreadPoolExecutor(4) as pool:
        for said in pool.map(one, [(s["name"], n) for s in cfg["storeys"] for n in (1, 2)]):
            print(said)


def settle_all(cfg: dict, run: Path) -> None:
    listed = json.loads((run / "listed.json").read_text())
    numbers = {x["id"]: number(x) for x in listed["numbers"]}
    done = []
    house = {k: [Room(r["id"], r["name"], tuple(r["at"])) for r in v] for k, v in listed["rooms"].items()}
    for s in cfg["storeys"]:
        looks = [json.loads((run / f"{key(s['name'])}_look{n}" / "heights.json").read_text()) for n in (1, 2)]
        for n, x in enumerate(looks, 1):
            if why := fault(x, prompt_for(listed, s["name"])[1], [r["id"] for r in listed["rooms"][s["name"]]]):
                raise Refused(f"{s['name']}, look {n}, was refused, so nothing is settled: {why}")
        rooms = house[s["name"]]
        done.append((settle(s["name"], rooms, looks, numbers, [r for k, v in house.items() if k != s["name"] for r in v]), rooms, s["scale"]))
    out = hand_on(done)
    (run / "heights.json").write_text(json.dumps(out, indent=1))
    for st in out["storeys"]:
        for x in st["by_eye"]:
            print(st["name"], "|", x["number"], "|", x.get("rooms", "the whole storey"), "|", x["how"], "|", x["sheet"])
        for x in st["assumed"]:
            print(st["name"], "| ASSUMED", x["number"], "|", x["rooms"], "|", x["how"])
        print(st["name"], "| not one height:", [c["rooms"] for c in st["ceilings"]], "| levels:", st["levels"])
    for q in out["questions"]:
        print("?", q["text"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--only", choices=["list", "ask", "settle"])
    a = ap.parse_args()
    config = json.loads(a.config.read_text())
    a.run.mkdir(parents=True, exist_ok=True)
    (a.run / "config.json").write_text(json.dumps(config, indent=1))
    with faults.command():
        if a.only in (None, "list"):
            list_all(config, a.run)
        if a.only in (None, "ask"):
            ask_all(config, a.run, a.model)
        if a.only in (None, "settle"):
            settle_all(config, a.run)
