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
from copy import deepcopy
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "proto" / "w1228"), str(ROOT / "proto" / "w1232")]
from find import tiles
from measure import displayed

from bim.bimmodel import (
    Basis,
    BimModel,
    RoomIn,
    Source,
    StoreyIn,
    Value,
    WallIn,
    WallTypeIn,
)
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.floor_check import floor_check
from bim.bimmodel.regions import ClosingLine, Pier, body_of, empty_regions, free_ends
from bim.reader.job.settle import Strip, settle
from bim.reader.sheet_vectors import read_vectors

FACE_MM = 1.2                   # a traced face snaps to a drawn line this close on paper
END_MM = 1.6                    # a traced end snaps to a line drawn across it this close
PLASTER_MM = 0.7                # a hatched wall's face moves out to a line drawn along it this close: its plaster
BESIDE_MM = 0.4
# what the AI may say stands in a gap, and the edge it makes; anything else closes nothing
KINDS = {"open between rooms": "open", "glazed screen": "other", "not sure": "assumed",
         "wall line through an opening": "assumed"}


class Lines:
    """The page's own drawn lines, paper mm on the sheet as displayed."""

    def __init__(self, plan: Path):
        page = pymupdf.open(plan)[0]
        show, vec = displayed(page), read_vectors(plan, 0)
        self.all = [(show(s.a), show(s.b)) for s in vec.segments] + [
            (show(p), show(q)) for o in vec.outlines for p, q in zip(o.corners, o.corners[1:] + o.corners[:1],
                                                                      strict=True)]
        self.all = [s for s in self.all if math.dist(*s) > 0.05]

    def along(self, face, reach, share):
        """The drawn line that runs along the face, nearest first: offset (left of the face is above 0) and line."""
        n = math.dist(*face)
        u = ((face[1][0] - face[0][0]) / n, (face[1][1] - face[0][1]) / n)
        groups: dict[float, list] = {}
        for a, b in self.all:
            if g.angle_between_deg(face, (a, b)) > 1.5:
                continue
            s = sorted((g.dot(g.sub(p, face[0]), u), g.cross(u, g.sub(p, face[0]))) for p in (a, b))
            over = min(s[1][0], n) - max(s[0][0], 0)
            off = (s[0][1] + s[1][1]) / 2
            if over > 0 and abs(off) <= reach:
                key = next((k for k in groups if abs(k - off) < 0.08), off)
                groups.setdefault(key, []).append((over, a, b))
        out = []
        for off, segs in groups.items():
            if sum(o for o, _, _ in segs) >= share * n:
                out.append((off, fitted([p for _, a, b in segs for p in (a, b)], face[0], u)))
        return sorted(out, key=lambda o: abs(o[0]))

    def across(self, face_a, face_b, at, reach):
        """Where a line drawn across the wall near `at` (a point on its middle) cuts its two faces."""
        best = None
        for a, b in self.all:
            if g.angle_between_deg(face_a, (a, b)) < 30:
                continue
            pa, pb = meet(face_a, (a, b)), meet(face_b, (a, b))
            mid = g.midpoint(pa, pb)
            lo, hi = sorted((g.dot(g.sub(p, a), g.sub(b, a)) / math.dist(a, b)) for p in (pa, pb))
            leans = g.angle_between_deg(face_a, (a, b)) < 85
            touches = min(hi, math.dist(a, b) + BESIDE_MM) - max(lo, -BESIDE_MM) > 0
            d = math.dist(mid, at)
            if touches and d <= reach and (best is None or (leans, d) < best[0]):
                best = ((leans, d), pa, pb)                  # a line square across before a hatch line
        return best and best[1:]


def fitted(pts, at, u):
    """The straight line that lies best through the ends of a face's pieces: a piece that leans a little does not turn
    the whole face."""
    st = [(g.dot(g.sub(p, at), u), g.cross(u, g.sub(p, at))) for p in pts]
    ms, mt = sum(s for s, _ in st) / len(st), sum(t for _, t in st) / len(st)
    lean = sum((s - ms) * (t - mt) for s, t in st) / sum((s - ms) ** 2 for s, _ in st)

    def on(s):
        t = mt + lean * (s - ms)
        return (at[0] + u[0] * s - u[1] * t, at[1] + u[1] * s + u[0] * t)
    return on(min(s for s, _ in st)), on(max(s for s, _ in st))


def meet(s, t):
    """Where the two endless lines meet."""
    d, e = g.sub(s[1], s[0]), g.sub(t[1], t[0])
    k = g.cross(g.sub(t[0], s[0]), e) / g.cross(d, e)
    return (s[0][0] + d[0] * k, s[0][1] + d[1] * k)


def foot(p, line):
    d = g.sub(line[1], line[0])
    k = g.dot(g.sub(p, line[0]), d) / g.dot(d, d)
    return (line[0][0] + d[0] * k, line[0][1] + d[1] * k)


def widened(face, other, lines: Lines):
    """A hatched wall's face, moved out to the plaster line drawn along it."""
    side = g.cross(g.sub(face[1], face[0]), g.sub(other[0], face[0])) > 0
    out = [ln for off, ln in lines.along(face, PLASTER_MM, 0.4) if (off > 0) != side and abs(off) > 0.05]
    return tuple(foot(p, out[-1]) for p in face) if out else face


def traced(t, lines: Lines, bodies):
    """The traced wall measured on drawn lines: each face on the line nearest to it, each end on the line drawn across
    there, or on the face of a wall held that it runs up to. Says what it could not find."""
    a, b = [((f[0] / 10, f[1] / 10), (f[2] / 10, f[3] / 10)) for f in (t["face_a"], t["face_b"])]
    if g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) < 0:
        b = (b[1], b[0])
    got = []
    for f, o in ((a, b), (b, a)):
        near = [ln for off, ln in lines.along(f, FACE_MM, 0.05) if g.distance_to_line(o[0], ln) > 0.6]
        if not near:
            return None, "no drawn line along a face"
        got.append(near[0])
    la, lb = got
    ends, loose = [], 0
    for at in (0, 1):
        mid = g.midpoint(foot(a[at], la), foot(b[at], lb))
        cut = lines.across(la, lb, mid, END_MM)
        for body in bodies:                                   # up to a wall held, or into it: stop at its face
            for i, p in enumerate(body):
                q = body[(i + 1) % len(body)]
                if g.angle_between_deg(la, (p, q)) > 30:
                    pa, pb = meet(la, (p, q)), meet(lb, (p, q))
                    if g.distance_to_segment(g.midpoint(pa, pb), (p, q)) < 0.2 and math.dist(
                            g.midpoint(pa, pb), mid) <= END_MM and (cut is None or g.point_in(
                                g.midpoint(*cut), [body])):
                        cut = (pa, pb)
        if cut is None:
            loose += 1
            cut = (foot(a[at], la), foot(b[at], lb))
        ends.append(cut)
    return ((ends[0][0], ends[1][0]), (ends[0][1], ends[1][1])), ("" if not loose else f"{loose} end(s) as traced: no "
                                                                  "line drawn across there")


def main(config: Path, run: Path) -> None:
    cfg = json.loads(config.read_text())
    found, trace = [json.loads((run / f"{n}.json").read_text()) for n in ("found", "trace")]
    words = json.loads((run / "words.json").read_text()) if (run / "words.json").exists() else {"G": {}, "RG": {}}
    k, src, st = found["scale"] / 1000, cfg["plan_number"], cfg["storey"]
    lines = Lines(Path(cfg["plan"]))
    model = BimModel()

    def ask(cause, *ids):
        return model.ask(cause, st, ids).id

    def up(p):                                                # paper mm, y down, to metres, y up
        return (p[0] * k, -p[1] * k)

    def down(p):
        return (p[0] / k, -p[1] / k)
    q = ask("storey height and floor level not printed on the plan", st)
    model.add_storey(StoreyIn(st, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q),
                              Source(src, 1, "the plan's title")))
    held, not_held, log, refused = {}, [], [], []

    def offer(wid, how, more, **w):
        wall = WallIn(storey=st, basis=Basis.SCALED, source=Source(src, 1, more), **w)
        r = model.add_wall(wall)
        log.append({"id": wid, "answer": r.id if r.accepted else r.rule})
        if r.accepted:
            held[r.id] = {"id": wid, "how_found": how}
        else:
            not_held.append({"id": wid, "what": "wall", "rule": r.rule, "message": r.message})
            refused.append((wid, wall))
        return r

    # 1. the new walls W1.228 found and held; 2. the hatched strips the AI calls walls; 3. the traced ones
    old = json.loads(Path(cfg["new_walls"]).read_text())
    types = {m: model.add_wall_type(WallTypeIn(m, "partition", t["frame"], Source(src, 1, "wall types legend"), Value(
        t["thickness_m"], Basis.CALCULATED))).id for m, t in old["types"].items()}
    q_h = "height not printed for this wall"
    for w in old["walls"].values():
        if w["existing"]:
            continue
        (p, q_), t = w["axis"], w["thickness_m"] / 2
        n = math.dist(p, q_)
        nx, ny = -(q_[1] - p[1]) / n * t, (q_[0] - p[0]) / n * t
        h = Value(w["height_m"], Basis.CALCULATED) if w["height_m"] else Value(None, Basis.MISSING, ask(q_h, w["id"]))
        offer(w["id"], "found", w["source"], external=False, status="new", type=types[w["type"]], height=h,
              face_a=((p[0] + nx, p[1] + ny), (q_[0] + nx, q_[1] + ny)),
              face_b=((p[0] - nx, p[1] - ny), (q_[0] - nx, q_[1] - ny)))
    strips = []
    for s in found["strips"]:
        if trace["H"].get(s["id"]) in ("outside wall", "inside wall"):
            a, b = [tuple(map(tuple, s[f])) for f in ("face_a", "face_b")]
            a, b = widened(a, b, lines), widened(b, a, lines)
            strips.append((s, a, b, trace["H"][s["id"]] == "outside wall"))
    strips.sort(key=lambda s: -math.dist(*s[1]))
    # pieces and traces that are one wall become one set before any of them is offered (W1.237); a strip whose own shape
    # the BIM model refuses takes no part, and is offered as it is, to be refused and listed
    trial, empty = deepcopy(model), BimModel()
    empty.add_storey(StoreyIn(st, *[Value(None, Basis.MISSING, empty.ask("not printed", st, (st,)).id)] * 2,
                              Source(src, 1, "tried on a copy")))

    def tried(on, a, b, outside):
        q = on.ask("existing wall's height not printed", st, ("a wall tried",)).id
        return on.add_wall(WallIn(storey=st, basis=Basis.SCALED, source=Source(src, 1, "tried on a copy"), external=outside,
                                  status="existing", height=Value(None, Basis.MISSING, q), face_a=a, face_b=b)).accepted
    how, pieces, traces, alone = {}, [Strip(w.id, w.face_a, w.face_b, kept=True) for w in model.walls.values()], [], []
    new_walls = {p.id for p in pieces}
    for s, a, b, outside in strips:
        a, b = square_cut(a, b, [list(map(down, body_of(w))) for w in trial.walls.values()])
        strip = Strip(s["id"], tuple(map(up, a)), tuple(map(up, b)))
        how[strip.id] = ("found", (f"strip found by the drawing reader's {s['finder']} finder ({s['finder_id']}), its faces on "
                         f"the plaster lines; scaled at 1:{found['scale']}"), outside, "")
        tried(trial, strip.face_a, strip.face_b, outside)
        (pieces if tried(deepcopy(empty), strip.face_a, strip.face_b, outside) else alone).append(strip)
    for t in trace["walls"]:
        now = settle(pieces, traces)
        faces, note = traced(t, lines, [list(map(down, body_of(w))) for w in (*now.pieces, *now.traces)])
        if faces is None:
            not_held.append({"id": t["id"], "what": "wall", "rule": "not measured", "message": note, "where": t["where"]})
            continue
        strip = Strip(t["id"], *(tuple(map(up, f)) for f in faces))
        how[strip.id] = ("traced", f"traced by the AI, both faces measured on drawn lines at 1:{found['scale']}"
                         + (f"; {note}" if note else ""), t["side"] == "outside", note)
        (traces if tried(deepcopy(empty), strip.face_a, strip.face_b, t["side"] == "outside") else alone).append(strip)
    done = settle(pieces, traces)
    where = {t["id"]: t["where"] for t in trace["walls"]}
    for s in sorted((x for x in (*done.pieces, *alone) if x.id not in new_walls and how[x.id.split("/")[0]][0] == "found"),
                    key=lambda x: -g.length(x.face_a)) + [*done.traces, *(x for x in alone if how[x.id][0] == "traced")]:
        kind, said, outside, note = how[s.id.split("/")[0]]
        r = offer(s.id, kind, said, external=outside, status="existing", height=Value(None, Basis.MISSING, ask(
            "existing wall's height not printed", s.id)), face_a=s.face_a, face_b=s.face_b)
        if kind == "traced":
            (held[r.id] if r.accepted else not_held[-1]).update(
                {"note": note} if r.accepted else {"where": where[s.id.split("/")[0]]})

    walls = model.walls
    bodies = [list(map(down, body_of(w))) for w in walls.values()]
    piers = [Pier(p["id"], tuple(map(up, boxed([v / 10 for v in p["box"]], lines, bodies)))) for p in trace["piers"]]
    # the gaps: each free wall end and what stands ahead, one for each pair
    gaps, seen = [], set()
    for e in free_ends(walls.values()):
        key = (e.wall, *sorted((round(e.start[0] + e.end[0], 2), round(e.start[1] + e.end[1], 2)))) if e.end else (
            e.wall, *e.start)
        if key[1:] in seen:
            continue
        seen.add(key[1:])
        gaps.append({"id": f"G{len(gaps) + 1}", "from": e.wall, "to": e.ahead, "start": e.start, "end": e.end,
                     "length_m": e.length})
    closing, shut = [], {}
    for gap in gaps:
        word = word_at(words["G"], gap["id"], gap["start"]).get("what")
        if gap["end"] and word in KINDS:
            kind = KINDS[word]
            closing.append(ClosingLine(gap["start"], gap["end"], kind, gap["id"] if kind == "other" else None))
            shut[gap["id"]] = word
    regions = empty_regions(walls.values(), closing, piers)

    names = named(found["texts"])
    rooms, rg = {}, []
    for i, r in enumerate(regions):
        rid = f"RG{i + 1}"
        mine = [n for n in names if g.point_in(up(n["at"]), r.points)]
        labels = list(dict.fromkeys(n["name"] for n in mine))
        printed = {n["area"] for n in mine if n["area"]}
        middle = g.area_where([r.points], all)[1]
        word = word_at(words["RG"], rid, middle)
        rg.append({"id": rid, "names": labels, "area_m2": r.area, "at": middle, "is": word.get("is"),
                   "points": r.points})
        ceiling = word.get("ceiling", "not said")
        v = words.get("heights_mm", {}).get(word.get("height"))
        qn = None if len(labels) == 1 else ask("room with no name, or with two: cupboard, shaft, open plan, or a wall "
                                               "missed?", rid)
        assumed = any(e.kind == "assumed" for loop in r.loops for e in loop)
        qo = ask("a side of the outline is a line code drew: what stands there?", rid) if assumed else None
        room = dict(  # noqa: C408
                    storey=st, loops=r.loops, names=tuple(labels), label_at=tuple(up(n["at"]) for n in mine),
                    names_question=qn, ceiling=ceiling if ceiling != "cannot tell" else "not said",
                    height=Value(v / 1000, Basis.DIMENSIONED) if v else Value(None, Basis.MISSING, ask(
                        "ceiling height not printed or not told for this room", rid)),
                    printed_area=Value(printed.pop(), Basis.DIMENSIONED) if len(printed) == 1 else None,
                    source=Source(src, 1, f"empty space {rid} between the walls held, found by code"
                                  + (f"; ceiling from {cfg['ceilings_number']}" if word else "")))
        r_ = model.add_room(RoomIn(**room, outline_basis=Basis.ASSUMED if assumed else Basis.CALCULATED,
                                   outline_question=qo))
        log.append({"id": rid, "answer": r_.id if r_.accepted else r_.rule})
        if not r_.accepted:
            not_held.append({"id": rid, "what": "room", "names": labels, "rule": r_.rule, "message": r_.message,
                             "outline_m2": r.area, "printed_m2": sorted({n["area"] for n in mine if n["area"]})})
            if r_.rule == "room-area":                        # the third look changes nothing here: held, marked
                r_ = model.add_room(RoomIn(**room, outline_basis=Basis.ASSUMED, outline_question=ask(
                    f"outline {r.area:.2f} m2, printed {room['printed_area'].number} m2", rid)))
        if r_.accepted:
            rooms[r_.id] = rid
    check = floor_check(model, st, names_read=[(n["name"], up(n["at"])) for n in names], piers=piers,
                        refused=refused)
    before = len(model.questions)
    for a in check.asks:
        ask(a.cause, *a.ids)

    out = {"walls": {i: {**held[i], "external": w.external, "status": w.status,
                         "type": model.wall_types[w.type].mark if w.type else None, "length_m": w.length,
                         "thickness_m": w.thickness, "axis": [w.start, w.end], "face_a": w.face_a, "face_b": w.face_b,
                         "source": w.source.how} for i, w in model.walls.items()},
           "piers": [{"id": p.id, "corners": p.corners, "how_found": "traced"} for p in piers],
           "rooms": {i: {"region": rooms[i], "is": words["RG"].get(rooms[i], {}).get("is"), "names": r.names, "outline_m2": r.outline_area,
                         "outline_basis": r.outline_basis.value,
                         "printed_m2": r.printed_area.number if r.printed_area else None,
                         "floor_m2": qty.floor_area(model, i).number, "floor_basis": qty.floor_area(model, i).basis.value,
                         "ceiling": r.ceiling, "height_m": r.height.number, "loops": [[
                             {"from": e.start, "to": e.end, "kind": e.kind, "id": e.id, "face": e.face} for e in loop]
                             for loop in r.loops], "source": r.source.how} for i, r in model.rooms.items()},
           "names_read": names, "not_held": not_held, "gaps": [{**x, "closed_as": shut.get(x["id"])} for x in gaps],
           "refusals_by_rule": dict(Counter(x["answer"] for x in log if not re.fullmatch(r"[WR]\d+", x["answer"]))),
           "settled": [{"id": a, "by": b} for a, b in done.gave_way], "log": log, "questions_from_check": len(model.questions) - before,
           "questions": [{"id": x.id, "cause": x.cause, "elements": x.elements} for x in model.questions.values()],
           "floor_check": {**{f: getattr(check, f) for f in ("space_checked", "open_checked", "why_not", "space",
                                                             "rooms", "bodies", "held", "with_area", "with_name", "with_dimension", "names_read")},
                           "asks": [vars(a) for a in check.asks]},
           "totals": [{"storey": t.storey, "rooms": t.rooms, **{n: {
               "m2": getattr(t, n).total.number, "whole": getattr(t, n).is_whole, "covers": getattr(t, n).covered,
               "left_out": [vars(x) for x in getattr(t, n).left_out]} for n in ("floor", "ceiling")},
               "no_floor": t.no_floor} for t in qty.rooms_by_storey(model)]}
    (run / "answers.json").write_text(json.dumps(out, indent=1))
    (run / "gaps.json").write_text(json.dumps({"gaps": gaps, "regions": rg}, indent=1))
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
    print("gaps", [(x["id"], x["from"], x["to"], round(x["length_m"], 2) if x["length_m"] else None) for x in gaps])


def word_at(words, i, at):
    """The AI's word for an id, given for this very place: ids move when the reading changes."""
    w = words.get(i, {})
    if w and math.dist(w["at"], at) > 0.05:
        raise SystemExit(f"{i} has moved since it was labelled: label again")
    return w


def square_cut(a, b, bodies):
    """A strip that runs into a wall held stops at that wall's side, both faces at one line."""
    for body in bodies:
        for at in (0, 1):
            hits = []
            for face in (a, b):
                x, y = face[at], face[1 - at]
                if g.point_in(x, [body]):
                    hits += [(math.dist(c, y), (p, body[(i + 1) % 4])) for i, p in enumerate(body)
                             if (c := g.crossing_point((x, y), (p, body[(i + 1) % 4])))]
            if hits:
                side = min(hits)[1]
                a, b = [(meet(f, side), f[1]) if at == 0 else (f[0], meet(f, side)) for f in (a, b)]
    return a, b


def boxed(box, lines: Lines, bodies):
    """A traced pier's sides, each on the drawn line nearest to it; a side at a wall held runs just into that wall."""
    x0, y0, x1, y1 = min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])
    sides = [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)), ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))]
    at = []
    for n, s in enumerate(sides):
        c = 0 if n < 2 else 1
        near = lines.along(s, FACE_MM, 0.25)
        v = g.midpoint(*near[0][1])[c] if near else s[0][c]
        mid = [(x0 + x1) / 2, (y0 + y1) / 2]
        for body in bodies:
            for out in (0.0, 0.4, 0.8, 1.2, 1.6):
                probe = list(mid)
                probe[c] = v + out * (-1 if n in (0, 2) else 1)
                if g.point_in(tuple(probe), [body]):
                    v = probe[c] + 0.1 * (-1 if n in (0, 2) else 1)       # clear of a face that leans a little
                    break
        at.append(v)
    return ((at[0], at[2]), (at[1], at[2]), (at[1], at[3]), (at[0], at[3]))


def named(texts):
    """Room names: the line printed straight above an area in m2. The area is the page's own text."""
    out = []
    for t in texts:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*m(?:²|2)", t["text"])
        if not m:
            continue
        mid = (t["box"][0] + t["box"][2]) / 2
        above = [o for o in texts if o is not t and abs((o["box"][0] + o["box"][2]) / 2 - mid) < 2
                 and -1 < t["box"][1] - o["box"][3] < 2]
        if above:
            o = max(above, key=lambda o: o["box"][3])
            out.append({"name": o["text"], "area": float(m[1]), "at": [mid, (o["box"][1] + o["box"][3]) / 2]})
    return out


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
