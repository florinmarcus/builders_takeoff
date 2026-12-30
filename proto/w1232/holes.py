"""Scratch (W1.420): the open pieces of an upper floor, beside or between the flights, and voids. Code cuts each room into closed pieces; a fresh AI session says what each is; code measures.

    python proto/w1232/holes.py CONFIG.json RUN_DIR find
    python proto/w1232/holes.py CONFIG.json RUN_DIR ask [--model opus]      two blind looks at each room that has a piece
    python proto/w1232/holes.py CONFIG.json RUN_DIR measure                 writes RUN_DIR/holes.json, which the list reads
    python proto/w1232/holes.py HOUSE.json RUN_DIR house                    find on every upper storey and reading of a house, no AI; each run and its CONFIG in a folder

CONFIG: as for stairs.py, of the same plan, and whether it is the top floor read, and three files of the same reading: {..., "top": true, "rooms": answers.json, "doors": doors.json, "stairs": stairs.json}. It and the run stay outside git.
Once a reading, after stairs.py, on every storey but the lowest read. Design: architecture/design/stair-holes.md.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
from bim.bimmodel import geometry as g
from bim.joblist.stairs import seen, where_it_starts
from bim.reader.job.stair_holes import LABELS, TOO_MUCH, Door, Face, Hole, Space, pieces, settle
from stairs import COLOURS, PT, WIDE_PX, read
from trace_walls import PROMPTS, ask, wrong

NOW, LOOKS = "v1", ("look_1", "look_2")
ROUND_M = 0.6                 # so much of the plan is shown round a room
SCRAP_M2 = 0.25               # a smaller space is no room of the list
WALLS = ("wall", "end", "other")


def spaces(config: dict) -> list[Space]:
    """The rooms the list counts floor in: not a stair's or a void's own space, nor a scrap."""
    a, k = json.loads(Path(config["rooms"]).read_text()), config["scale"] / 1000
    names = tuple((n["name"], (n["at"][0] * k, -n["at"][1] * k)) for n in a["names_read"])
    return [Space(i, tuple(tuple(tuple(e["from"]) for e in loop) for loop in x["loops"]), tuple((tuple(e["from"]), tuple(e["to"])) for loop in x["loops"] for e in loop if e["kind"] in WALLS), names)
            for i, x in a["rooms"].items() if x["ceiling"] != "none" and x["outline_m2"] >= SCRAP_M2]


def outlines(config: dict) -> list[tuple]:
    """The stairs as the list takes them off: one that starts on this floor only up to its break line, so what is past it may be a piece, or a store with its floor."""
    return [where_it_starts(s, False, config["top"]).outline for s in seen(json.loads(Path(config["stairs"]).read_text()))]


def doors(config: dict) -> list[Door]:
    d = json.loads(Path(config["doors"]).read_text())
    return [Door(tuple(x["at"]), (x.get("hole_w") or x.get("hole") or [None])[0] or 0.9) for x in (*d["doors"], *d["outside"])]


def draw(config: dict, space: Space, faces: list[Face], k: float, out: Path) -> None:
    """The room as printed (plan.png), and paler with each piece offered in a colour and its id on it (ids.png)."""
    page = pymupdf.open(config["pdf"])[config.get("page", 0)]
    xs, ys = zip(*(p for loop in space.loops for p in loop), strict=True)
    clip = pymupdf.Rect((min(xs) - ROUND_M) / k * PT, -(max(ys) + ROUND_M) / k * PT, (max(xs) + ROUND_M) / k * PT, -(min(ys) - ROUND_M) / k * PT)
    zoom = WIDE_PX / max(clip.width, clip.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip)
    pix.save(out / "plan.png")

    def at(p) -> pymupdf.Point:
        return pymupdf.Point((p[0] / k * PT - clip.x0) * zoom, (-p[1] / k * PT - clip.y0) * zoom)
    p = pymupdf.open().new_page(width=pix.width, height=pix.height)
    p.insert_image(p.rect, pixmap=pix)
    p.draw_rect(p.rect, color=None, fill=(1, 1, 1), fill_opacity=0.5)
    for i, f in enumerate(faces):
        shape = p.new_shape()
        for loop in f.loops:
            shape.draw_polyline([at(q) for q in (*loop, loop[0])])
        shape.finish(color=COLOURS[i % len(COLOURS)], fill=COLOURS[i % len(COLOURS)], fill_opacity=0.3, width=2, even_odd=True)
        shape.commit()
    for i, f in enumerate(faces):
        q = at(g.area_where([[list(x) for x in f.loops]], all)[1])
        spot = pymupdf.Rect(q.x - 5 * len(f.id) - 3, q.y - 11, q.x + 5 * len(f.id) + 3, q.y + 11)
        p.draw_rect(spot, color=COLOURS[i % len(COLOURS)], fill=(1, 1, 1))
        p.insert_text((spot.x0 + 3, spot.y1 - 5), f.id, fontsize=16, color=COLOURS[i % len(COLOURS)])
    p.get_pixmap().save(out / "ids.png")


def find(config: dict, run: Path) -> list[Face]:
    """The pieces, a folder for each room that has one to look at."""
    drawn, words, k, _ = read(config)
    rooms = spaces(config)
    faces = pieces(rooms, outlines(config), doors(config), drawn, [(w.text, w.at) for w in words], config["scale"])
    run.mkdir(parents=True, exist_ok=True)
    (run / "pieces.json").write_text(json.dumps([vars(f) for f in faces]))
    offered = {x.id: [f for f in faces if f.room == x.id and f.id] for x in rooms}
    for x in (x for x in rooms if offered[x.id]):
        out = run / x.id
        out.mkdir(exist_ok=True)
        draw(config, x, offered[x.id], k, out)
    n = sum(map(bool, offered.values()))
    print(f"{sum(map(len, offered.values()))} pieces offered in {n} rooms, so {n * len(LOOKS)} looks: " + "; ".join(f"{f.id} {f.area:.2f} m2 ({', '.join(f.why) or 'touches one'})" for of in offered.values() for f in of))
    for f in (f for f in faces if TOO_MUCH in f.why):
        print(f"  {f.room} is not cut: {TOO_MUCH}. The list asks about it as if this step had not run.")
    return faces


def found(run: Path) -> list[Face]:
    return [Face(x["room"], tuple(tuple(map(tuple, loop)) for loop in x["loops"]), x["id"], tuple(x["why"]), x["floor"]) for x in json.loads((run / "pieces.json").read_text())]


def label(run: Path, model: str) -> None:
    """Two blind looks at each room, each by a fresh session that sees the two pictures and nothing else."""
    prompt, by = (PROMPTS / f"holes.{NOW}.md").read_text(), {}
    for f in found(run):
        if f.id:
            by.setdefault(f.room, []).append(f.id)
    for room, ids in by.items():
        for look in LOOKS:
            own = run / room / look
            own.mkdir(exist_ok=True)
            for f in (run / room).glob("*.png"):
                shutil.copy(f, own)
            ask(own, prompt + ", ".join(ids), model, "said", lambda x, ids=ids: wrong(x["H"], ids, set(LABELS)))


def measure(config: dict, run: Path) -> list[Hole]:
    """What the two looks give, for the list."""
    _, words, _, _ = read(config)
    faces = found(run)
    said = [{i: w for room in {f.room for f in faces if f.id} for i, w in json.loads((run / room / look / "said.json").read_text())["H"].items()} for look in LOOKS]
    holes = settle(faces, said, spaces(config), [(w.text, w.at) for w in words], outlines(config))
    (run / "holes.json").write_text(json.dumps([{"id": h.name, "room": h.room, "outline": h.outline, "m2": h.area, "why": h.why, "said": {i: [x[i] for x in said] for i in h.ids}, "off": h.off, "against": h.against, "beside": h.beside} for h in holes], indent=1))
    for h in holes:
        print(f"{h.name} in {h.room}: {h.area:.2f} m2, {'comes off, assumed and asked' if h.off else f'asked: {h.against}'}")
    print(f"{len(holes)} places")
    return holes


def configs(house: dict) -> list[tuple[str, int, dict]]:
    """The settings of `find` for each upper storey and reading of a HOUSE.json (`proto/w1272/house.py`): storey, reading, config."""
    out = []
    for s in house["storeys"][1:]:
        page = (s["page"] if "page" in s else house["page"]) - 1
        size = pymupdf.open(s["plan"])[page].rect
        box = [v * PT / d for v, d in zip(s["box_mm"], (size.width, size.height) * 2, strict=True)]
        for n, (rooms, own_doors) in enumerate(s["readings"]):
            out.append((s["name"], n, {"pdf": s["plan"], "page": page, "scale": s["scale"], "box": box, "top": s is house["storeys"][-1], "rooms": rooms, "doors": own_doors, "stairs": s["stairs"][n]}))
    return out


def find_all(house: dict, run: Path) -> None:
    """`find` on every upper storey of a house, both readings: no AI. The settings stay beside each run, for `ask` and `measure`."""
    for name, n, config in configs(house):
        out, began = run / f"{house['storeys'].index(next(s for s in house['storeys'] if s['name'] == name))}_{n + 1}", time.time()
        out.mkdir(parents=True, exist_ok=True)
        (out / "config.json").write_text(json.dumps(config))
        print(f"{out.name}, {name}, reading {n + 1}: ", end="")
        find(config, out)
        print(f"  {time.time() - began:.1f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("step", choices=["find", "ask", "measure", "house"])
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    what = json.loads(a.config.read_text())
    if a.step == "ask":
        label(a.run, a.model)
    else:
        {"find": find, "measure": measure, "house": find_all}[a.step](what, a.run)
