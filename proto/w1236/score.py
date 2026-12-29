"""Scratch (W1.236): one reading's rooms against the frozen count of its plan, by place. The only step that opens a count.

    python proto/w1236/score.py CONFIG.json RUN_DIR COUNTS_DIR PLAN_ID

Rules: requirements/briefs/W1.236.md, "Scoring rules, fixed before the first run". Reads answers.json (build.py) and the
count; changes neither. Writes score.json and marked.png in the run folder: rooms coloured by result, misses marked. Plain
rectangles with printed sizes are named in rectangles.json beside the job folders. It also offers the held walls to a new
BIM model and asks it to close the storey, which build.py never does.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bim.bimmodel import (
    Basis,
    BimModel,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.bimmodel import geometry as g
from proto.w1236.merged import merged_with_no_flag

MM = 25.4 / 72
APART = {"outside", "stair", "lift", "shaft", "void"}
COLOURS = {"held": (0.2, 0.7, 0.3), "held, more than 10% out": (0.95, 0.75, 0.1), "assumed": (0.3, 0.5, 0.95),
           "not held": (0.85, 0, 0), "apart": (0.5, 0.5, 0.5)}


def counted(folder: Path, plan_id: str) -> dict:
    file = folder / f"{plan_id.split('_')[0]}.json"
    if hashlib.sha256(file.read_bytes()).hexdigest() not in (folder / "SHA256SUMS").read_text():
        raise SystemExit("the count is not the frozen one")
    return next(p for p in json.loads(file.read_text())["plans"] if p["plan"] == plan_id)


def together(rooms: list[dict]) -> dict[str, set]:
    """Each counted room's group: the rooms the count says are open to each other, directly or through a third."""
    group = {r["id"]: {r["id"]} for r in rooms}
    for r in rooms:
        for o in r["open_to"]:
            if o in group:
                both = group[r["id"]] | group[o]
                for i in both:
                    group[i] = both
    return group


def silent(a: dict, k: float) -> list[str]:
    """Names code read that no held room holds and no question names."""
    asked = {n for x in a["floor_check"]["asks"] for n in x["names"]}
    return [n["name"] for n in a["names_read"] if n["name"] not in asked and not any(
        n["name"] in r["names"] and g.point_in((n["at"][0] * k, -n["at"][1] * k), [[e["from"] for e in lp] for lp in r["loops"]])
        for r in a["rooms"].values())]


def closes(a: dict, st: str) -> dict:
    m = BimModel()
    src = Source("held walls", 1, "offered again as held")
    q = m.ask("not read", st, (st,)).id
    none = Value(None, Basis.MISSING, q)
    m.add_storey(StoreyIn(st, none, none, src))
    for w in a["walls"].values():
        r = m.add_wall(WallIn(storey=st, face_a=tuple(map(tuple, w["face_a"])), face_b=tuple(map(tuple, w["face_b"])),
                              external=w["external"], source=src, basis=Basis.SCALED, status="existing", height=none,
                              own_wall=True, grid_step=w.get("grid_step_m")))
        if not r.accepted:
            return {"closed": False, "why": f"a held wall was refused when offered again: {r.rule}"}
    r = m.close_storey(st)
    return {"closed": r.accepted, "why": "" if r.accepted else f"{r.rule}: {r.message}",
            "outside_walls": sum(w["external"] for w in a["walls"].values())}


def main(config: Path, run: Path, counts: Path, plan_id: str) -> None:
    cfg, a = json.loads(config.read_text()), json.loads((run / "answers.json").read_text())
    k = json.loads((run / "found.json").read_text())["scale"] / 1000
    page = pymupdf.open(cfg["plan"])[0]
    width, height = page.rect.width * MM, page.rect.height * MM
    rooms = counted(counts, plan_id)["rooms"]
    plain = json.loads((run.parents[1] / "rectangles.json").read_text()).get(plan_id, [])
    group = together(rooms)
    at = {r["id"]: (r["centre"][0] * width * k, -r["centre"][1] * height * k) for r in rooms}
    loops = {i: [[e["from"] for e in lp] for lp in r["loops"]] for i, r in a["rooms"].items()}
    home = {i: [h for h, lp in loops.items() if g.point_in(p, lp)] for i, p in at.items()}
    printed = {r["id"]: float(re.search(r"\d+(\.\d+)?", r["area"])[0]) if r["area"] else None for r in rooms}
    rows = []
    for r in rooms:
        i = r["id"]
        row = {"id": i, "name": r["name"], "scored": bool(r["name"]) and r["kind"] not in APART, "kind": r["kind"],
               "printed_m2": printed[i], "room": None, "result": "not held", "joint": False, "sharing": []}
        if len(home[i]) == 1:
            h = home[i][0]
            mates = [o for o in at if home[o] == [h]]
            row |= {"room": h, "sharing": [o for o in mates if o != i], "outline_m2": a["rooms"][h]["outline_m2"],
                    "basis": a["rooms"][h]["outline_basis"], "name_read": r["name"] in a["rooms"][h]["names"]}
            if set(mates) <= group[i]:
                assumed = row["basis"] in ("assumed", "missing")
                row |= {"result": "assumed" if assumed else "held", "joint": len(mates) > 1}
                areas = [printed[o] for o in mates]
                if all(areas):
                    row["off_percent"] = 100 * (row["outline_m2"] / sum(areas) - 1)
                    if row["result"] == "held" and abs(row["off_percent"]) > 10:
                        row["result"] = "held, more than 10% out"
            if i in plain and row["result"] != "not held":
                a_, b_ = [float(d) / 1000 for d in r["dimensions"]]
                row["off_sizes_percent"] = 100 * (row["outline_m2"] / (a_ * b_) - 1)
        rows.append(row)
    mine = [r for r in rows if r["scored"]]
    held = [r for r in mine if r["result"].startswith("held")]
    band = Counter(next((n for lim, n in ((5, "within 5%"), (10, "within 10%"), (25, "within 25%"))
                         if abs(r["off_percent"]) <= lim), "worse") for r in held if "off_percent" in r)
    metres = Counter()
    for w in a["walls"].values():
        metres[w["how_found"]] += w["length_m"]
    merged = merged_with_no_flag(rows, a["rooms"], group)
    off = [r["id"] for r in rows if r["result"] == "held, more than 10% out"]
    out = {"plan": plan_id, "counted": len(rows), "scored": len(mine), "held_not_assumed": len(held),
           "of_which_joint": sum(r["joint"] for r in held), "held_assumed": sum(r["result"] == "assumed" for r in mine),
           "not_held": sum(r["result"] == "not held" for r in mine), "area_bands": band,
           "printed_area_known": sum(r["printed_m2"] is not None for r in mine),
           "plain_rectangles": {"asked": len(plain), "off_percent": {r["id"]: round(r["off_sizes_percent"], 1)
                                                                     for r in rows if "off_sizes_percent" in r}},
           "held_checked": sum(r["room"] not in a["floor_check"]["not_checked"] for r in held),
           "held_not_checked": sum(r["room"] in a["floor_check"]["not_checked"] for r in held),
           "held_out_with_no_flag": off, "merged_with_no_flag": merged, "wrong_with_no_flag": len(off) + len(merged),
           "names_no_room_holds_and_nobody_asks": silent(a, k), "names_read_by_code": len(a["names_read"]),
           "names_on_their_room": sum(r.get("name_read", False) for r in held),
           "apart": Counter(f"{r['kind'] if r['name'] else 'no name'}: {r['result'].split(',')[0]}" for r in rows if not r["scored"]),
           "rooms_in_model": len(a["rooms"]), "rooms_in_model_with_no_counted_point": sorted(
               set(a["rooms"]) - {h for hs in home.values() for h in hs}),
           "walls_held": len(a["walls"]), "metres": metres, "refusals": a["refusals_by_rule"],
           "not_held_by_rule": Counter(f"{x['what']}: {x['rule']}" for x in a["not_held"]),
           "close": closes(a, cfg["storey"]), "floor_check": {
               **{n: a["floor_check"][n] for n in ("space_checked", "with_area", "with_name", "names_read")},
               "not_checked": len(a["floor_check"]["not_checked"]),
               "asks": [x["kind"] for x in a["floor_check"]["asks"]]}, "rows": rows}
    (run / "score.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({n: v for n, v in out.items() if n != "rows"}, indent=1))
    marked(page, cfg, a, rows, at, k, run / "marked.png")


def marked(page, cfg, a, rows, at, k, dest: Path) -> None:
    un = page.derotation_matrix

    def pt(p):
        return pymupdf.Point(p[0] / k / MM, -p[1] / k / MM) * un
    best = {}
    for r in rows:
        if r["room"]:
            best.setdefault(r["room"], r["result"] if r["scored"] else "apart")
    for i, r in a["rooms"].items():
        shape = page.new_shape()
        for lp in r["loops"]:
            shape.draw_polyline([pt(e["from"]) for e in lp] + [pt(lp[0]["from"])])
        colour = COLOURS[best.get(i, "apart")]
        shape.finish(color=colour, fill=colour, fill_opacity=0.35, width=1.2, even_odd=True)
        shape.commit()
    for w in a["walls"].values():
        page.draw_line(pt(w["axis"][0]), pt(w["axis"][1]), color=(0.6, 0, 0.6) if w["how_found"] == "found" else (
            0.95, 0.45, 0), width=1.6)
    for r in rows:
        x, y = at[r["id"]][0] / k / MM, -at[r["id"]][1] / k / MM
        bad = r["scored"] and r["result"] != "held"
        colour = COLOURS["apart" if not r["scored"] else r["result"]]
        text = r["id"] + (" X" if r["scored"] and r["result"] == "not held" else " ?" if bad else "")
        page.draw_rect(pymupdf.Rect(x - 2, y - 7, x + 4.6 * len(text) + 2, y + 2.5) * un, color=colour, fill=(1, 1, 1),
                       width=1.4 if bad else 0.5)
        page.insert_text(pymupdf.Point(x, y) * un, text, fontsize=8, color=colour, rotate=page.rotation, fontname="hebo")
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    page.get_pixmap(dpi=round(150 * 420 / (x1 - x0)), clip=pymupdf.Rect(x0 / MM, y0 / MM, x1 / MM, y1 / MM)).save(dest)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
