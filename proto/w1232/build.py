"""Scratch (W1.232): measure the walls on the drawn lines, offer them, find the rooms, offer those, run the floor check.

    python proto/w1232/build.py CONFIG.json RUN_DIR

Reads found.json, trace.json and, when it is there, words.json (label.py). Writes gaps.json (what is left to name) and
answers.json: every wall and room one by one, each number read from the BIM model. Nothing refused is in a total.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "proto" / "w1228"), str(ROOT / "proto" / "w1232")]
from bim.bimmodel import (
    Basis,
    RoomIn,
    Source,
    Value,
)
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.floor_check import floor_check
from bim.bimmodel.regions import ClosingLine, body_of
from bim.bimmodel.room_rules import AREA_PCT
from bim.bimmodel.rules import JOIN_M
from bim.reader.floor.gaps import word_at
from bim.reader.floor.lines import (
    END_MM,
    rough,
    stem,
)
from bim.reader.floor.pictures import tiles
from bim.reader.floor.texts import page_texts
from bim.reader.floor.walls import FloorBuild, read_walls
from bim.reader.job import second_space
from bim.reader.job.doors import Host, swings
from bim.reader.job.ends import CLOSED, THROUGH
from bim.reader.job.grid_step import grid_step
from bim.reader.job.left_open import (
    end_at,
    in_a_corner,
    left_open,
    refused_at,
    thicker,
)
from bim.reader.job.level_sheet import read_level_sheet
from bim.reader.job.open_lines import (
    Printed,
    Seen,
    along_walls,
    fits,
    no_length,
    open_lines,
    splits,
)
from bim.reader.job.open_lines import not_held as walls_not_held
from bim.reader.job.room_names import (
    Text,
    area_to_check,
    fits_no_room,
    room_names,
    rooms_among,
)
from bim.reader.job.room_names import asked as texts_asked
from bim.reader.job.screens import one_side_unnamed

PRINTED = {"printed at the name": Basis.DIMENSIONED, "from the sheet's room list": Basis.SCHEDULE,
           "calculated from the printed sizes": Basis.CALCULATED, "summed": Basis.CALCULATED}
# what the AI may say stands in a gap, and the edge it makes; anything else closes nothing
KINDS = {"open between rooms": "open", "glazed screen": "other", "not sure": "assumed",
         THROUGH: "assumed"}


def main(config: Path, run: Path) -> None:
    b = FloorBuild.open(config, run)
    trace = json.loads((run / "trace.json").read_text(encoding="utf-8"))
    cfg, found, words, k, src, st, sheet = b.cfg, b.found, b.words, b.k, b.src, b.st, b.sheet
    # W1.354: how far off a length measured on this drawing may be; the walls handed on (`new_walls`) were measured on another sheet, so they carry none
    step = grid_step(read_level_sheet(Path(cfg["plan"]), 0, tuple(cfg["plan_box_mm"]), found["scale"], src).segments)
    w = read_walls(b, trace, step and step * k)
    model, ask, up, down, held, not_held, log, refused = b.model, b.ask, b.up, b.down, b.held, b.not_held, b.log, b.refused
    gaps, gap_of, own, ends, cut, ring, over = w.ends.gaps, w.ends.gap_of, w.ends.own, w.ends.run, w.cut, w.cut.outside, w.over
    walls, piers, bent, arcs, odd, judged, by_hatch = model.walls, w.piers, w.bent, w.arcs, w.odd, w.judged, w.by_hatch
    as_found, settled, layers, done = w.as_found, w.settled, w.layers, w.done
    ran = {(r.wall, r.at) for r in ends.ran}
    closing, shut = [], {i: "run on to the wall it meets" for (w, at), i in gap_of.items() if (own[w], at) in ran} | dict.fromkeys(over, "wall run on through an opening")
    for gap in gaps:
        word = word_at(words["G"], gap["id"], gap["start"]).get("what")
        if gap["end"] and word in KINDS and gap["id"] not in over:
            kind = KINDS[word]
            closing.append(ClosingLine(gap["start"], gap["end"], kind, gap["id"] if kind in ("open", "other") else None))
            shut[gap["id"]] = word

    # W1.249: a thin glass screen is an edge between two rooms, never a wall: it has no thickness here
    glass = json.loads((run / "glass.json").read_text(encoding="utf-8")) if (run / "glass.json").exists() else []
    screens = [ClosingLine(tuple(x["start"]), tuple(x["end"]), "other", x["id"]) for x in glass if x["what"] == "glass screen"]
    for x in glass:
        if x["what"] == "not sure":
            ask(f"{x['id']}, a line drawn from wall to wall across {x['space']}: is it a glass screen between two rooms?", x["id"])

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

    def read_in(r):                                           # the names printed inside a space, and the rooms they name
        mine = [n for n in names if g.point_in(up(n.at), r.points)]
        return mine, rooms_among(mine)

    def says(r):
        who = read_in(r)[1]
        area = area_to_check(who)
        return Printed(len(who), area[0] if area else None, any(g.point_in(p, r.points) for p in other))

    def place(t):
        return up(((t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2))
    other = [place(t) for _, t in (*printed.unsure, *printed.lone_areas)]
    # W1.244, W1.336: a line of ours cuts no room the sheet says is whole, and none where nothing stands there
    # W1.349: but it stays, and is asked about, where a wall was seen that is not held, or a door is drawn
    drawn = sheet.lines(found["scale"])
    leaves = swings(drawn)
    as_read = {s.id: (s.face_a, s.face_b) for s in settled} | as_found        # before any end was moved
    nobody_saw = {x.wall.id for x in ends.stretches}           # W1.452: any other wall was read, one that is assumed too
    was_seen = {**{i: as_read.get(i, (w.face_a, w.face_b)) for i, w in refused if i not in nobody_saw}, **{
        t["id"]: tuple(tuple(map(up, f)) for f in rough(t)) for t, _ in bent if not any(t["id"] in c.traces for c in arcs)}}
    unheld = walls_not_held(was_seen, list(walls.values()))
    opened = open_lines(list(walls.values()), closing, piers, says, screens, Seen(unheld, leaves, END_MM * k))
    regions = opened.regions
    outlines = [along_walls(r.loops, list(walls.values())) for r in regions]
    # W1.337: a text the AI cannot tell is the name, with a question, of a space that prints no other
    doubtful = {n.at: n for r in regions if not read_in(r)[0] for n in printed.maybe if g.point_in(up(n.at), r.points)}
    names = [*names, *doubtful.values()]
    # a print that cannot be its space's own, over twice the space or fitting the whole floor instead, is no area of a room
    floor_m2, too_large = sum(r.area for r in regions), {}
    for i, r in enumerate(regions):
        for n in read_in(r)[0]:
            if (own := area_to_check([n])) and fits_no_room(own[0], r.area, floor_m2, len(regions) == 1):
                too_large.setdefault(i, []).append(replace(n, area=own[0]))
    not_own = {(n.name, n.at) for ns in too_large.values() for n in ns}
    names = [replace(n, area=None, size=None, area_from=None) if (n.name, n.at) in not_own else n for n in names]
    unproven = {}                                             # W1.245: a room that rests on an open line, and its first question
    for s in splits(regions, outlines, list(walls.values()), says):
        who = {i: f"RG{i + 1} ({', '.join(n.name for n in read_in(regions[i])[1]) or 'no name'})" for i in s.whole}
        q = ask(f"{s.line}, an open line: where does it stand? Nothing printed checks {' or '.join(who[i] for i in s.marked)}. Beside it: "
                f"{', '.join(who[i] for i in s.sides)}. " + (
                    f"Sure: {', '.join(who.values())} together, {s.area:.2f} m2; only the split is assumed" if s.area else
                    "No area is sure: another side is open or assumed too, or a printed area disagrees"), *(f"RG{i + 1}" for i in s.sides))
        for i in s.marked:
            unproven.setdefault(i, q)
    for i, r in enumerate(regions):                           # W1.336, W1.349: one space by its walls, where a line of ours stood
        if stood := [s for s in opened.joined if g.point_in(g.midpoint(*s), r.points)]:
            given = says(r).area                              # the sum, where every name in it has an area or a size
            q = ask(f"RG{i + 1} ({', '.join(n.name for n in read_in(r)[1]) or 'no name'}), {r.area:.2f} m2, is held as one space: no wall is read "
                    f"where a line of ours stood ({len(stood)} place(s)). " + (
                        "Not every name in it prints an area, so none is compared" if given is None else
                        f"The areas printed in it come to {given:g} m2, which {'agrees' if fits(r.area, given) else 'does not agree'}")
                    + ". Is it one room?", f"RG{i + 1}")
            unproven.setdefault(i, q)
    for why, sides in {(x.why, x.sides): None for x in opened.kept}:
        ids = [f"RG{i + 1}" for i in sides]
        ask(f"{' and '.join(ids)}: no wall is held between them, but {why}. Is it open there, or do they stay two?", *ids)
    named = [len(read_in(r)[1]) > 0 for r in regions]
    for i, s in one_side_unnamed(regions, named, {x["id"] for x in glass}).items():
        if i not in unproven and not fits(regions[i].area, says(regions[i]).area):
            unproven[i] = ask(f"{s}, a glass screen: no room is named on one side of it, and no printed area says so. Does it stand inside a room?", f"RG{i + 1}")
    # W1.250: "already closed", said of a gap that still stands open: asked by its id, and no room it touches is sure
    # W1.395: where a wall that was seen and refused touches the end, the question is about that wall, once; at a corner that is held there is none
    whys = {n["id"]: n["message"].rstrip(".") for n in not_held if n["what"] == "wall"}
    not_in = {i: f for i, f in was_seen.items() if i in whys and (i in unheld or thicker(f, [(w.face_a, w.face_b) for w in walls.values()]))}
    at_refused, at_corner_ = {}, []
    still_open, solids = {}, [*(body_of(w) for w in walls.values()), *(p.corners for p in piers)]
    for gap in gaps:
        if gap["id"] in shut or word_at(words["G"], gap["id"], gap["start"]).get("what") != CLOSED:
            continue
        there = left_open((gap["start"], gap["end"]), regions, solids)
        if there is None:
            continue
        end = end_at(gap["start"], {i: (w.face_a, w.face_b) for i, w in walls.items()}, END_MM * k)
        seen_ = end and refused_at((walls[end[0]].face_a, walls[end[0]].face_b), end[1], not_in, END_MM * k)
        if end and not seen_ and not there and in_a_corner(end[2], [*(body_of(w) for i, w in walls.items() if i != end[0])]):
            at_corner_.append(gap["id"])
            continue
        still_open[gap["id"]] = [f"RG{i + 1}" for i in there]
        wide = f"{gap['length_m'] * 1000:.0f} mm to the next wall" if gap["end"] else "no wall ahead"
        if seen_:
            at_refused[gap["id"]] = seen_
            q = ask(f"{seen_}, a wall that was read and is not held ({whys[seen_]}): the next wall's end stands open at it. Is it a wall, and how thick?",
                    seen_, *still_open[gap["id"]])
        else:
            q = ask(f"{gap['id']}, a wall's end that stands open, {wide}: the AI calls it already closed, and nothing held closes it. What stands there?",
                    gap["id"], *still_open[gap["id"]])
        for i in there:
            if not fits(regions[i].area, says(regions[i]).area):
                unproven.setdefault(i, q)
    # W1.265: a sign that a second space stands inside a room held under one name. A printed area that fits does not clear it: it says how
    # large the whole is, not that it is one room. No name, or two, is a question already
    spaces = {f"RG{i + 1}": [[e.start for e in loop] for loop in r.loops] for i, r in enumerate(regions)}
    second, asked = second_space.ask(spaces,
                                     {f"RG{i + 1}": [n.name for n in read_in(r)[1]] for i, r in enumerate(regions)},
                                     [Host(w.id, w.face_a, w.face_b) for w in walls.values()], drawn, leaves, sheet.ink(found["scale"]), ask)
    for i in range(len(regions)):
        if f"RG{i + 1}" in asked:
            unproven.setdefault(i, asked[f"RG{i + 1}"])
    # W1.336: a void inside a room: its floor is not all of the space. Not asked of a space that is the void itself
    voids = []
    for v in second_space.voids(spaces, [(t.text, place(t)) for t in texts], drawn):
        r = regions[i := int(v.space[2:]) - 1]
        called = [n.name for n in read_in(r)[1] if n.at not in doubtful]      # a text the AI cannot tell does not say that the space is a void
        if all(second_space.VOID.fullmatch(n) for n in called) and (called or words["RG"].get(v.space, {}).get("is") == "void"):
            continue
        q = ask(f"{v.space} ({', '.join(called) or 'no name'}), {r.area:.2f} m2: {v.what}. Part of this space looks like a void: is there floor there?", v.space)
        voids.append(vars(v))
        unproven.setdefault(i, q)
    # W1.337: beside a room's name, a text that may be a second one: the AI cannot tell, or denies what code reads. As above, one room or two?
    beside = {i: also for i, r in enumerate(regions) if (mine := read_in(r)[0]) and (also := [
        n for n in (*printed.maybe, *printed.denied) if n.at not in {m.at for m in mine} and g.point_in(up(n.at), r.points)])}
    if beside:
        q = ask("beside the room's name the sheet prints a text that may name a second room: is a wall missed there? " + "; ".join(
            f"RG{i + 1} {', '.join(n.name for n in also)}" for i, also in beside.items()), *(f"RG{i + 1}" for i in beside))
        for i in beside:
            unproven.setdefault(i, q)
    # one question a storey for each of these causes, whatever the number of rooms
    def ask_of(cause: str, each: dict[int, str]) -> dict[int, str]:
        q = ask(f"{cause} " + "; ".join(f"RG{i + 1} {what}" for i, what in each.items()), *(f"RG{i + 1}" for i in each)) if each else None
        return dict.fromkeys(each, q)
    code_drew = [any(e.kind == "assumed" or (e.kind in ("wall", "end") and e.id in over.values()) for loop in loops for e in loop) for loops in outlines]
    not_sure = ask_of("is this text its space's name? The AI cannot tell:", {
        i: mine[0].name for i, r in enumerate(regions) if (mine := read_in(r)[0]) and mine[0].at in doubtful and len(read_in(r)[1]) == 1})
    placed = {t for n in (*(read_in(regions[i])[0][0] for i in not_sure), *(n for also in beside.values() for n in also)) for t in n.lines}
    placed |= {t for _, t in printed.unsure if second_space.VOID.search(t.text) and any(g.point_in(place(t), spaces[v["space"]]) for v in voids)}
    if left := [f"{i} {t.text}" for i, t in printed.unsure if t not in placed]:        # those asked about at their space are not asked again
        ask("which of these printed texts is a room's name? " + "; ".join(left), st)
    not_its = ask_of("the sheet prints an area here that is not this space's own: whose is it, or is a wall here none?", {
        i: f"prints {' and '.join(f'{n.name} {n.area:g} m2' for n in ns)}, the space is {regions[i].area:.2f} m2" for i, ns in too_large.items()})
    larger = ask_of("the sheet gives more area than the space has: which is right?", {
        i: f"{own[0]:g} m2 ({own[1]}), the space is {r.area:.2f} m2" for i, r in enumerate(regions)
        if i not in too_large and (code_drew[i] or i in unproven) and (own := area_to_check(read_in(r)[1])) and own[0] > r.area * (1 + AREA_PCT / 100)})
    print_asked = larger | not_its
    rooms, rg, area_from = {}, [], {}
    for i, r in enumerate(regions):
        rid = f"RG{i + 1}"
        mine, who = read_in(r)
        labels, check_m2 = [n.name for n in who], area_to_check(who)
        area = Value(check_m2[0], PRINTED[check_m2[1].split(":")[0]]) if check_m2 else None
        area_from[rid] = check_m2[1] if check_m2 else None
        middle = g.area_where([r.points], all)[1]
        word = word_at(words["RG"], rid, middle)
        rg.append({"id": rid, "names": labels, "area_m2": r.area, "at": middle, "is": word.get("is"),
                   "points": r.points})
        ceiling = word.get("ceiling", "not said")
        v = words.get("heights_mm", {}).get(word.get("height"))
        qn = not_sure.get(i) if len(labels) == 1 else ask("room with no name, or with two: cupboard, shaft, open plan, or a wall "
                                               "missed?", rid)
        loops = outlines[i]
        assumed = code_drew[i]
        qo = ask("a side of the outline is a line code drew: what stands there?", rid) if assumed else None
        if not assumed and i in unproven:
            assumed, qo = True, unproven[i]
        for cause in dict.fromkeys(judged[n] for loop in loops for e in loop if e.id in held and (n := stem(held[e.id]["id"])) in judged
                                   and (n not in by_hatch or e.face == by_hatch[n] and math.dist(e.start, e.end) > JOIN_M)):         # a room on the side with the drawn line is as sure as any
            q = ask(cause, rid)                               # W1.383: the wall's own question names each room beside it, and the room is as assumed as the wall
            assumed, qo = True, qo or q
        if i in print_asked:                                  # its other questions name it too, and stand
            assumed, qo = True, print_asked[i]
        room = dict(  # noqa: C408
                    storey=st, loops=loops, names=tuple(labels), label_at=tuple(up(n.at) for n in mine),
                    names_question=qn, ceiling=ceiling if ceiling != "cannot tell" else "not said",
                    height=Value(v / 1000, Basis.DIMENSIONED) if v else Value(None, Basis.MISSING, ask(
                        "ceiling height not printed or not told for this room", rid)),
                    printed_area=area,
                    source=Source(src, 1, f"empty space {rid} between the walls held, found by code"
                                  + (f"; ceiling from {cfg['ceilings_number']}" if word else "")))
        r_ = model.add_room(RoomIn(**room, outline_basis=Basis.ASSUMED if assumed else Basis.CALCULATED,
                                   outline_question=qo))
        log.append({"id": rid, "answer": r_.id if r_.accepted else r_.rule})
        if not r_.accepted:
            not_held.append({"id": rid, "what": "room", "names": labels, "rule": r_.rule, "message": r_.message,
                             "outline_m2": r.area, "printed_m2": area.number if area else None,
                             "printed_from": area_from[rid]})
            if r_.rule == "room-area":                        # the third look changes nothing here: held, marked
                r_ = model.add_room(RoomIn(**room, outline_basis=Basis.ASSUMED, outline_question=ask(
                    f"outline {r.area:.2f} m2, the sheet gives {area.number:g} m2 ({area_from[rid]})", rid)))
        if r_.accepted:
            rooms[r_.id] = rid
    homes = [n.area for n in printed.homes if n.area is not None]
    if homes and abs(sum(homes) - floor_m2) > sum(homes) * AREA_PCT / 100:
        ask(f"the homes or the storey print {' + '.join(f'{a:g}' for a in homes)} = {sum(homes):g} m2 and this floor's spaces come to {floor_m2:.1f} m2: do they hold more than this floor?", st)
    closed = model.close_storey(st)                           # after the rooms: a closed storey takes no more
    if not closed.accepted:
        ask("the outside walls do not close: " + closed.message, *(x.end[0] for x in ring.loose) or (st,))
    check = floor_check(model, st, names_read=[(n.name, up(n.at)) for n in names], piers=piers,
                        refused=refused)
    before = len(model.questions)
    for a in check.asks:
        ask(a.cause, *a.ids)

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
           "names_read": [plain(n) for n in names], "names_in_doubt": [plain(n) for n in doubtful.values()], "homes": [plain(n) for n in printed.homes], "names_denied": [plain(n) for n in printed.denied], "names_asked": (run / "names.json").exists(),
           "prints_not_own": [{"region": f"RG{i + 1}", "space_m2": regions[i].area, "names": [plain(n) for n in ns]} for i, ns in too_large.items()],
           "room_list": [vars(x) for x in printed.room_list],
           "unsure_texts": [{"id": i, "text": t.text, "box": t.box} for i, t in printed.unsure],
           "area_read_no_name": [{"id": i, "text": t.text, "box": t.box, "on_plan": inside(t.box, cfg["plan_box_mm"])}
                                 for i, t in printed.lone_areas],
           "not_held": not_held, "gaps": [{**x, "closed_as": shut.get(x["id"])} for x in gaps],
           "open_at_a_refused_wall": at_refused, "closed_at_a_held_corner": at_corner_, "open_stretches_gone": opened.gone, "joined_not_proven": opened.joined, "seen_with_no_length": [i for i, f in was_seen.items() if no_length(f)], "open_kept_by_a_sign": [{"line": x.line.id, "between": [f"RG{i + 1}" for i in x.sides], "why": x.why} for x in opened.kept], "curved": [vars(c) for c in arcs], "boxed": [vars(w) for w in odd], "said_closed_still_open": still_open, "glass": glass, "second_space": [vars(s) for s in second], "voids": voids,
           "ends_run_on": {"added_m": sum(r.by for r in ends.ran), "ran": [vars(r) for r in ends.ran],
                           "asked": [vars(x) for x in ends.left]},
           "outside": {"closed": closed.accepted, "why_not": None if closed.accepted else vars(closed),
                       "corners": [vars(c) for c in ring.corners], "covered": ring.covered, "loose": [vars(x) for x in ring.loose],
                       "cut_another_way": [vars(c) for c in cut.changes], "projections": [vars(p) for p in cut.piers]},
           "refusals_by_rule": dict(Counter(x["answer"] for x in log if not re.fullmatch(r"[WR]\d+", x["answer"]))),
           "layers": {"walls": {w.id: ids for w, ids in layers.walls}, "unclear": [vars(u) for u in layers.unclear]}, "settled": [{"id": a, "by": b} for a, b in done.gave_way], "log": log, "questions_from_check": len(model.questions) - before,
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
    (run / "gaps.json").write_text(json.dumps({"gaps": gaps, "regions": rg}, indent=1), encoding="utf-8")
    pics = run / "pictures2"
    pics.mkdir(exist_ok=True)
    drawings = [([down(p) for p in (*body_of(w), body_of(w)[0])], (0.9, 0.4, 0) if held[i]["how_found"] == "traced" else (
        0.6, 0, 0.6)) for i, w in walls.items()] + [([down(p) for p in (*x.corners, x.corners[0])], (0, 0.5, 0.9))
                                                    for x in piers]
    tags = [(down(g.midpoint(x["start"], x["end"]) if x["end"] else x["start"]), x["id"]) for x in gaps] + [
        (down(x["at"]), x["id"]) for x in rg]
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


def inside(box, plan) -> bool:
    return plan[0] <= (box[0] + box[2]) / 2 <= plan[2] and plan[1] <= (box[1] + box[3]) / 2 <= plan[3]


def plain(n) -> dict:
    return {k: v for k, v in vars(n).items() if k != "lines"}


def ai_said(run: Path, now) -> dict[Text, str] | None:
    """What the AI calls each text (label.py names), by its id and place; None where it was not asked."""
    if not (run / "names.json").exists():
        return None
    had = {x["id"]: x for x in json.loads((run / "names.json").read_text(encoding="utf-8"))}
    if [(i, t.text, list(t.box)) for i, t in now] != [(i, x["text"], x["box"]) for i, x in had.items()]:
        raise SystemExit("names.json is of other texts than the plan's: run label.py names again")
    return {t: had[i]["said"] for i, t in now}


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
