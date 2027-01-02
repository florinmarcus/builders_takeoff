"""Scratch (W1.232): measure the walls on the drawn lines, offer them, find the rooms, offer those, run the floor check.

    python proto/w1232/build.py CONFIG.json RUN_DIR

Reads found.json, trace.json and, when it is there, words.json (look_gaps, look_rooms). Writes gaps.json (what is left to name) and
answers.json: every wall and room one by one, each number read from the BIM model. Nothing refused is in a total.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "proto" / "w1228"), str(ROOT / "proto" / "w1232")]
from bim import faults
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.regions import body_of
from bim.reader.floor import left_out, names, spaces
from bim.reader.floor.pictures import tiles
from bim.reader.floor.rooms import read_rooms
from bim.reader.floor.space_doubts import doubts
from bim.reader.floor.walls import FloorBuild, read_walls
from bim.reader.job.grid_step import grid_step
from bim.reader.job.level_sheet import read_level_sheet
from bim.reader.job.open_lines import (
    no_length,
)


def main(config: Path, run: Path, out: frozenset[str] = frozenset()) -> None:          # `out`: the walls our code cannot finish with (`left_out.build`)
    b = FloorBuild.open(config, run)
    trace = left_out.without(out, b.found, json.loads((run / "trace.json").read_text(encoding="utf-8")))
    cfg, found, words, k, src = b.cfg, b.found, b.words, b.k, b.src
    # W1.354: how far off a length measured on this drawing may be; the walls handed on (`new_walls`) were measured on another sheet, so they carry none
    step = grid_step(read_level_sheet(Path(cfg["plan"]), 0, tuple(cfg["plan_box_mm"]), found["scale"], src).segments)
    w = read_walls(b, trace, step and step * k)
    model, down, held, not_held, log = b.model, b.down, b.held, b.not_held, b.log
    gaps, ends, cut, ring = w.ends.gaps, w.ends.run, w.cut, w.cut.outside
    walls, piers, arcs, odd, layers, done = model.walls, w.piers, w.arcs, w.odd, w.layers, w.done
    closing = spaces.closing(b, w, run)
    read = names.read(b, run)
    s = spaces.found(b, w, closing, read)
    shut, glass, printed, named, doubtful, too_large = closing.shut, closing.glass, read.sheet, s.names, s.doubtful, s.too_large
    opened, regions, was_seen = s.opened, s.regions, s.was_seen
    d = doubts(b, w, closing, read, s)
    got = read_rooms(b, w, read, s, d)
    rooms, area_from, closed, check = got.rooms, {x.id: x.area_from for x in got.spaces}, got.closed, got.check

    out = {"walls": {i: {**held[i], "external": w.external, "status": w.status,
                         "type": model.wall_types[w.type].mark if w.type else None, "length_m": w.length,
                         "thickness_m": w.thickness, "basis": w.basis.value, "question": w.question, "grid_step_m": w.grid_step, "axis": [w.start, w.end], "face_a": w.face_a, "face_b": w.face_b,
                         "source": w.source.how} for i, w in model.walls.items()},
           "piers": [{"id": p.id, "corners": p.corners, "how_found": "a thicker stretch of an outside wall" if "/more" in p.id else "traced"} for p in piers],
           "rooms": {i: {"region": rooms[i], "is": words["RG"].get(rooms[i], {}).get("is"), "names": r.names, "outline_m2": r.outline_area,
                         "outline_basis": r.outline_basis.value,
                         "printed_m2": r.printed_area.number if r.printed_area else None,
                         "printed_from": area_from[rooms[i]],
                         "floor_m2": qty.floor_area(model, i).number, "floor_basis": qty.floor_area(model, i).basis.value,
                         "floor_from": f"no safe outline, so the area the sheet gives: {area_from[rooms[i]]}"
                         if qty.floor_is_printed(model, i) else
                         f"area inside the walls, scaled at 1:{found['scale']}",
                         "ceiling": r.ceiling, "height_m": r.height.number, "loops": [[
                             {"from": e.start, "to": e.end, "kind": e.kind, "id": e.id, "face": e.face} for e in loop]
                             for loop in r.loops], "source": r.source.how} for i, r in model.rooms.items()},
           "names_read": [plain(n) for n in named.all], "names_in_doubt": [plain(n) for n in doubtful.values()], "homes": [plain(n) for n in printed.homes], "names_denied": [plain(n) for n in printed.denied], "names_asked": (run / "names.json").exists(),
           "prints_not_own": [{"region": f"RG{i + 1}", "space_m2": regions[i].area, "names": [plain(n) for n in ns]} for i, ns in too_large.items()],
           "room_list": [vars(x) for x in printed.room_list],
           "unsure_texts": [{"id": i, "text": t.text, "box": t.box} for i, t in printed.unsure],
           "area_read_no_name": [{"id": i, "text": t.text, "box": t.box, "on_plan": names.inside(t.box, cfg["plan_box_mm"])}
                                 for i, t in printed.lone_areas],
           "not_held": not_held, "gaps": [{**x, "closed_as": shut.get(x["id"])} for x in gaps],
           "open_at_a_refused_wall": d.ends.at_refused, "closed_at_a_held_corner": d.ends.at_corner, "open_stretches_gone": opened.gone, "joined_not_proven": opened.joined, "seen_with_no_length": [i for i, f in was_seen.items() if no_length(f)], "open_kept_by_a_sign": [{"line": x.line.id, "between": [f"RG{i + 1}" for i in x.sides], "why": x.why} for x in opened.kept], "curved": [vars(c) for c in arcs], "boxed": [vars(w) for w in odd], "said_closed_still_open": d.ends.still_open, "glass": glass, "second_space": [vars(s) for s in d.second], "voids": d.voids,
           "ends_run_on": {"added_m": sum(r.by for r in ends.ran), "ran": [vars(r) for r in ends.ran],
                           "asked": [vars(x) for x in ends.left]},
           "outside": {"closed": closed.accepted, "why_not": None if closed.accepted else vars(closed),
                       "corners": [vars(c) for c in ring.corners], "covered": ring.covered, "loose": [vars(x) for x in ring.loose],
                       "cut_another_way": [vars(c) for c in cut.changes], "projections": [vars(p) for p in cut.piers]},
           "refusals_by_rule": dict(Counter(x["answer"] for x in log if not re.fullmatch(r"[WR]\d+", x["answer"]))),
           "layers": {"walls": {w.id: ids for w, ids in layers.walls}, "unclear": [vars(u) for u in layers.unclear]}, "settled": [{"id": a, "by": b} for a, b in done.gave_way], "log": log, "questions_from_check": got.asked_by_check,
           "questions": [{"id": x.id, "cause": x.cause, "elements": x.elements} for x in model.questions.values()],
           "floor_check": {**{f: getattr(check, f) for f in ("space_checked", "open_checked", "why_not", "space",
                                                             "rooms", "bodies", "held", "with_area", "with_name", "with_dimension", "names_read",
                                                             "not_checked")},
                           "asks": [vars(a) for a in check.asks]},
           "totals": [{"storey": t.storey, "rooms": t.rooms, **{n: {
               "m2": getattr(t, n).total.number, "whole": getattr(t, n).is_whole, "covers": getattr(t, n).covered,
               "left_out": [vars(x) for x in getattr(t, n).left_out]} for n in ("floor", "ceiling")},
               "no_floor": t.no_floor} for t in qty.rooms_by_storey(model)]}
    (run / "answers.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (run / "gaps.json").write_text(json.dumps({"gaps": gaps, "regions": [
        {"id": x.id, "names": x.names, "area_m2": x.region.area, "at": x.middle, "is": x.word.get("is"), "points": x.region.points} for x in got.spaces]}, indent=1), encoding="utf-8")
    pics = run / "pictures2"
    pics.mkdir(exist_ok=True)
    drawings = [([down(p) for p in (*body_of(w), body_of(w)[0])], (0.9, 0.4, 0) if held[i]["how_found"] == "traced" else (
        0.6, 0, 0.6)) for i, w in walls.items()] + [([down(p) for p in (*x.corners, x.corners[0])], (0, 0.5, 0.9))
                                                    for x in piers]
    tags = [(down(g.midpoint(x["start"], x["end"]) if x["end"] else x["start"]), x["id"]) for x in gaps] + [
        (down(x.middle), x.id) for x in got.spaces]
    tiles(Path(cfg["plan"]), cfg["plan_box_mm"], tags, pics, "plan", drawings)
    share = Counter()
    for w in out["walls"].values():
        share[w["how_found"]] += w["length_m"]
    print("walls", len(walls), {n: round(v, 1) for n, v in share.items()}, "refused", out["refusals_by_rule"])
    for x in not_held:
        print("  not held:", x["id"], x["rule"], x.get("message"), x.get("names", x.get("where", "")))
    for i, r in out["rooms"].items():
        print(i, r["region"], r["names"], round(r["outline_m2"], 2), "printed", r["printed_m2"], r["outline_basis"],
              "sides", Counter(e["kind"] for loop in r["loops"] for e in loop))
    for a in check.asks:
        print("ask:", a.kind, a.names, a.cause)
    print("ends run on", len(ends.ran), f"{sum(r.by for r in ends.ran):.3f} m;", "left and asked", len(ends.left))
    print("outside walls", "close" if closed.accepted else f"do not close: {closed.message}", len(ring.corners), "corners", len(ring.loose), "ends at none")
    print("gaps", [(x["id"], x["from"], x["to"], round(x["length_m"], 2) if x["length_m"] else None) for x in gaps])


def plain(n) -> dict:
    return {k: v for k, v in vars(n).items() if k != "lines"}


if __name__ == "__main__":
    with faults.command():
        left_out.build(main, Path(sys.argv[1]), Path(sys.argv[2]))
