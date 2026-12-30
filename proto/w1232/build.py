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
from dataclasses import replace
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "proto" / "w1228"), str(ROOT / "proto" / "w1232")]
from find import page_texts, tiles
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
from bim.bimmodel.regions import ClosingLine, Pier, body_of, free_ends
from bim.bimmodel.room_rules import AREA_PCT
from bim.bimmodel.rules import JOIN_M
from bim.reader.job import second_space
from bim.reader.job.boxed import boxed_in
from bim.reader.job.curved import curved, run_together
from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.doors import Host, swings
from bim.reader.job.ends import CLOSED, THROUGH, run_on, strips_of
from bim.reader.job.faces import faces, moved_out
from bim.reader.job.grid_step import grid_step
from bim.reader.job.hatched import hatched
from bim.reader.job.layers import join, layered
from bim.reader.job.left_open import (
    end_at,
    in_a_corner,
    left_open,
    refused_at,
    thicker,
)
from bim.reader.job.level_sheet import read_level_sheet
from bim.reader.job.meets import IN_LINE_DEG, meet, slanted
from bim.reader.job.open_lines import not_held as walls_not_held
from bim.reader.job.open_lines import (
    Printed,
    Seen,
    along_walls,
    fits,
    no_length,
    open_lines,
    splits,
)
from bim.reader.job.ring import shut as shut_ring
from bim.reader.job.room_names import (
    Text,
    area_to_check,
    fits_no_room,
    room_names,
    rooms_among,
)
from bim.reader.job.room_names import asked as texts_asked
from bim.reader.job.screens import one_side_unnamed
from bim.reader.job.settle import Strip, settle
from bim.reader.sheet_vectors import read_vectors

FACE_MM = 1.2                   # a pier's side snaps to a drawn line this close on paper
END_MM = 1.6                    # a traced end snaps to a line drawn across it this close
BESIDE_MM = 0.4
PRINTED = {"printed at the name": Basis.DIMENSIONED, "from the sheet's room list": Basis.SCHEDULE,
           "calculated from the printed sizes": Basis.CALCULATED, "summed": Basis.CALCULATED}
# what the AI may say stands in a gap, and the edge it makes; anything else closes nothing
KINDS = {"open between rooms": "open", "glazed screen": "other", "not sure": "assumed",
         THROUGH: "assumed"}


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


def stem(i: str) -> str:
    """The found or traced wall a part came from: T3.2/1 is of T3."""
    return i.split("/")[0].split(".")[0]


def rough(t):
    """A trace's two faces in paper mm, face b running as face a does."""
    a, b = [((f[0] / 10, f[1] / 10), (f[2] / 10, f[3] / 10)) for f in (t["face_a"], t["face_b"])]
    return a, (b[1], b[0]) if g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) < 0 else b


def traced(t, lines: Lines, bodies, scale):
    """The traced wall measured on drawn lines, as walls end to end where a face steps (W1.239): each face on one line, each
    end on the line drawn across there, or on the face of a wall held that it runs up to. Says what it could not find, and which face, a or b, is only
    the edge of its hatch (W1.394)."""
    a, b = rough(t)
    walls, edge = faces(a, b, lines.all, scale), None
    if not walls:
        if (one := hatched(a, b, lines.all, scale)) is None:
            return None, "no drawn line along a face", None
        walls, edge = [one.faces], "ab"[one.edge]
    loose = 0
    for i, at in ((0, 0), (-1, 1)):
        la, lb = walls[i]
        mid = g.midpoint(la[at], lb[at])
        cut = lines.across(la, lb, mid, END_MM)
        for body, *near in at_faces(la, lb, mid, bodies):     # up to a wall held, or into it: stop at its face
            # W1.367: a slanted wall that reaches a held one ends along its side: a line drawn square across it just before is a window's end, or a door's
            if cut is None or g.point_in(g.midpoint(*cut), [body]) or IN_LINE_DEG < g.angle_between_deg(la, near) < 90 - IN_LINE_DEG:
                cut = tuple(near)
        done = cut and tuple((c, f[1]) if at == 0 else (f[0], c) for f, c in zip((la, lb), cut, strict=True))
        if done and min(map(g.length, done)) * scale / 1000 > JOIN_M:
            walls[i] = done
        else:                                                 # W1.336: nor is a wall shorter than the reach cut to nothing at its other end
            loose += 1
    return walls, "" if not loose else f"{loose} end(s) as traced: no line drawn across there", edge


def at_faces(la, lb, mid, bodies):
    """Where a wall's two faces, run on or cut short, meet a side of a held wall near `mid`, the middle of its end."""
    for body in bodies:
        for k, p in enumerate(body):
            q = body[(k + 1) % len(body)]
            if g.angle_between_deg(la, (p, q)) > 30:
                pa, pb = meet(la, (p, q)), meet(lb, (p, q))
                if g.distance_to_segment(g.midpoint(pa, pb), (p, q)) < 0.2 and math.dist(g.midpoint(pa, pb), mid) <= END_MM:
                    yield body, pa, pb


def main(config: Path, run: Path) -> None:
    cfg = json.loads(config.read_text())
    found, trace = [json.loads((run / f"{n}.json").read_text()) for n in ("found", "trace")]
    words = json.loads((run / "words.json").read_text()) if (run / "words.json").exists() else {"G": {}, "RG": {}}
    k, src, st = found["scale"] / 1000, cfg["plan_number"], cfg["storey"]
    lines = Lines(Path(cfg["plan"]))
    # W1.354: how far off a length measured on this drawing may be; the walls handed on (`new_walls`) were measured on another sheet, so they carry none
    step = grid_step(read_level_sheet(Path(cfg["plan"]), 0, tuple(cfg["plan_box_mm"]), found["scale"], src).segments)
    step = step and step * k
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

    def offer(wid, how, more, question=None, **w):
        wall = WallIn(**{"storey": st, "basis": Basis.ASSUMED if question else Basis.SCALED, "question": question, "source": Source(src, 1, more), **w})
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
            a, b = moved_out(a, b, lines.all, found["scale"]), moved_out(b, a, lines.all, found["scale"])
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
                                  status="existing", height=Value(None, Basis.MISSING, q), face_a=a, face_b=b, grid_step=step))
    how, pieces, traces, alone = {}, [Strip(w.id, w.face_a, w.face_b, kept=True) for w in model.walls.values()], [], []
    new_walls = {p.id for p in pieces}
    # W1.266: an outside wall drawn in layers, each found as a strip of its own, is one wall. As found: a layer is not cut by the layer beside it
    layers = layered(*([Strip(s["id"], tuple(map(up, a)), tuple(map(up, b))) for s, a, b, outside in strips if outside is side] for side in (True, False)))
    as_found = {}                                             # W1.349: each strip by its faces on the paper: the cut below may run one of them far off, or leave none
    for s, a, b, outside in strips:
        as_found[s["id"]] = tuple(map(up, a)), tuple(map(up, b))
        a, b = square_cut(a, b, [list(map(down, body_of(w))) for w in trial.walls.values()])
        strip = Strip(s["id"], tuple(map(up, a)), tuple(map(up, b)))
        how[strip.id] = ("found", (f"strip found by the drawing reader's {s['finder']} finder ({s['finder_id']}), its faces on "
                         f"the plaster lines; scaled at 1:{found['scale']}"), outside, "")
        tried(trial, strip.face_a, strip.face_b, outside)
        (pieces if tried(deepcopy(empty), strip.face_a, strip.face_b, outside).accepted else alone).append(strip)
    sheet, bent, judged, by_hatch = read_door_sheet(Path(cfg["plan"])), [], {}, {}
    for t in trace["walls"]:
        now = settle(pieces, traces)
        measured, note, edge = traced(t, lines, [list(map(down, body_of(w))) for w in (*now.pieces, *now.traces)], found["scale"])
        if measured is None:
            bent.append((t, note))
            continue
        if edge:                                              # W1.394: no line on that side: the wall is as thick as its hatch
            by_hatch[t["id"]] = edge
            judged[t["id"]] = f"{t['id']}, a wall with no line drawn on one side, measured there to the edge of its hatch: is that all of its thickness?"
        how[t["id"]] = ("traced", f"traced by the AI, {'one face measured on a drawn line, the other on the edge of its hatch,' if edge else 'both faces measured on drawn lines'} at 1:{found['scale']}"
                         + (f"; {note}" if note else ""), t["side"] == "outside", note)
        for n, wall in enumerate(measured, 1):                # a wall cut at a step: T3.1, T3.2
            strip = Strip(t["id"] + (f".{n}" if len(measured) > 1 else ""), *(tuple(map(up, f)) for f in wall))
            (traces if tried(deepcopy(empty), strip.face_a, strip.face_b, t["side"] == "outside").accepted else alone).append(strip)
    # W1.367: traced walls that end at one point, one of them slanted, meet face to face there: from where the AI ended them, on their measured lines
    ended = {t["id"]: tuple(tuple(map(up, f)) for f in rough(t)) for t in trace["walls"]}
    whole_ = {s.id: (s.face_a, s.face_b) for s in traces if s.id in ended}               # one cut at a step has ends the AI did not give
    met = slanted(whole_, END_MM * k, ended)
    traces = [replace(s, face_a=met[s.id][0], face_b=met[s.id][1]) if s.id in met else s for s in traces]
    # W1.336: what no straight line gives may be a curved wall: two arcs round one centre, held as short straight walls
    outside_of = {t["id"]: t["side"] == "outside" for t, _ in bent}
    arcs = curved({t["id"]: rough(t) for t, _ in bent}, sheet.drawn, found["scale"], {i for i, out in outside_of.items() if out})
    ways = []                                                 # W1.413: each opening in a curved wall: the piece before it, the piece after it, and what would fill it
    solid = [list(map(down, body_of(w))) for w in (*pieces, *traces)]
    for c in arcs:
        how[c.traces[0]] = ("traced", f"a curved wall traced by the AI ({', '.join(c.traces)}), both faces measured on drawn arcs at 1:{found['scale']}"
                            ", held as short straight walls", any(outside_of[i] for i in c.traces), "")
        for start, stretch in zip(c.starts, c.stretches, strict=True):
            ends = list(stretch)
            for n, at in ((0, 0), (-1, 1)):                   # an end just short of a held wall, or in it: at its face, as any trace's
                (la, lb), mid = ends[n], g.midpoint(*(f[at] for f in ends[n]))
                if near := min(at_faces(la, lb, mid, solid), key=lambda x: math.dist(g.midpoint(*x[1:]), mid), default=None):
                    ends[n] = tuple((p, f[1]) if at == 0 else (f[0], p) for f, p in zip((la, lb), near[1:], strict=True))
            walls_, moved = run_together([tuple(tuple(map(up, f)) for f in wall) for wall in ends],
                                         {s.id: (s.face_a, s.face_b) for s in (*pieces, *traces) if not s.kept}, END_MM * k)
            pieces, traces = ([replace(s, face_a=moved[s.id][0], face_b=moved[s.id][1]) if s.id in moved else s for s in x] for x in (pieces, traces))
            traces += [Strip(f"{c.traces[0]}.{start + n}", *wall) for n, wall in enumerate(walls_, 1)]
        ways += [(f"{c.traces[0]}.{n}", f"{c.traces[0]}.{n + 1}", way) for n, way in zip(c.starts[1:], c.ways, strict=True)]
    # W1.383: a wall straight on one face and curved on the other: each face on what is drawn along it, held as short pieces, assumed, with one question
    odd = boxed_in({t["id"]: rough(t) for t, _ in bent if not any(t["id"] in c.traces for c in arcs)}, lines.all, sheet.drawn,
                   [tuple(tuple(map(down, f)) for f in (s.face_a, s.face_b)) for s in (*pieces, *traces)], found["scale"])
    for w in odd:
        how[w.traces[0]] = ("traced", f"a wall traced by the AI ({', '.join(w.traces)}), one face measured on a drawn line, the other on a drawn arc, at "
                            f"1:{found['scale']}; held as short straight walls, each at its average thickness", any(outside_of[i] for i in w.traces), "")
        judged[w.traces[0]] = (f"{', '.join(w.traces)}, a wall straight on one side and curved on the other, held as short pieces, each at its average "
                                  "thickness: is it solid between the two sides?")
        ask(judged[w.traces[0]], *w.traces)
        traces += [Strip(f"{w.traces[0]}.{n}", *(tuple(map(up, f)) for f in wall)) for n, wall in enumerate(w.walls, 1)]
    not_held += [{"id": t["id"], "what": "wall", "rule": "not measured", "message": note, "where": t["where"]} for t, note in bent
                 if not any(t["id"] in c.traces for c in (*arcs, *odd))]
    whole = join(layers, pieces, traces, lambda w: tried(deepcopy(empty), w.face_a, w.face_b, True).accepted)
    done, layers = whole.settled, whole.layers
    alone += [wall for wall, _ in whole.refused]
    for wall, ids in (*layers.walls, *whole.refused):
        how[wall.id] = ("found", f"one wall of the layers {', '.join(ids)}, found by code side by side; scaled at 1:{found['scale']}", True, "")
    for u in layers.unclear:
        ask(f"{', '.join(u.strips)}, strips of an outside wall side by side: {u.why}. Are they one wall?", *u.strips)
    where = {t["id"]: t["where"] for t in trace["walls"]}
    settled = sorted((x for x in (*done.pieces, *alone) if x.id not in new_walls and how[stem(x.id)][0] == "found"),
                     key=lambda x: -g.length(x.face_a)) + [*done.traces, *(x for x in alone if how[stem(x.id)][0] == "traced")]
    # the gaps: each free wall end and what stands ahead, one for each pair. Seen on a copy first: an end the AI says is already
    # closed is run on over a slit to the wall it stops short of, and only then is the wall offered (W1.246)
    first = deepcopy(model)
    own = {i: held[i]["id"] for i in first.walls}
    for s in settled:
        if (r := tried(first, s.face_a, s.face_b, how[stem(s.id)][2])).accepted:
            own[r.id] = s.id
    over_to = {end: to for a, b, _ in ways for end, to in (((a, 1), (b, 0)), ((b, 0), (a, 1)))}      # W1.413: over an opening a curved wall leads to its own next stretch
    ids = {i: w for w, i in own.items()}
    gaps, gap_of = gaps_of(first.walls, {(ids[i], at): (ids[to], back) for (i, at), (to, back) in over_to.items() if i in ids and to in ids})
    said_of, leads = {}, {}                                   # for each wall's end: the word, and the wall its gap leads to
    for (w, at), i in gap_of.items():
        gap = gaps[int(i[1:]) - 1]
        said_of[own[w], at] = word_at(words["G"], i, gap["start"]).get("what")
        leads[own[w], at] = own.get(gap["to"] if gap["from"] == w else gap["from"])
    ends = run_on(strips_of(first.walls, own), lambda w, at: said_of.get((w, at)), lambda w, at: leads.get((w, at)),
                  {i for i in own.values() if stem(i) not in how or not how[stem(i)][2]} - {i for i, _ in over_to})
    # W1.247: outside walls run to where their middle lines cross; a scrap a longer one covers is not offered. W1.331: where the ring is still open,
    # it is cut another way at its corners and thicker stretches, if that closes it
    outer = {s.id for s in ends.walls if not s.kept and how[stem(s.id)][2]}
    cut = shut_ring([s for s in ends.walls if s.id in outer], [s for s in ends.walls if s.id not in outer])
    ring = cut.outside
    scraps = dict(ring.covered)
    longer = {s.id: s for s in (*(s for s in ends.walls if s.id in {r.wall for r in ends.ran}), *(
        s for s in ring.walls if s.id in {i for c in ring.corners for i, _ in c.ends} | {c.wall for c in cut.changes}), *(
        s for s in cut.others if s.id in {c.wall for c in cut.changes}))}
    gone = {c.wall for c in cut.changes} - {s.id for s in (*ring.walls, *cut.others)}         # an inside wall that was all corner
    returns = [s for s in ring.walls if s.id not in outer]
    for s in (*(s for s in settled if s.id not in scraps and s.id not in gone), *returns, *cut.inside):
        s = longer.get(s.id, s)
        kind, said, outside, note = how[stem(s.id)]
        outside = True if s in returns else outside and s not in cut.inside
        said += "".join(f"; {c.what} ({c.to}, {c.length * 1000:.0f} mm)" for c in cut.changes if c.wall == s.id)
        moved = sum(r.by for r in ends.ran if r.wall == s.id)
        said += f"; an end run on {moved * 1000:.0f} mm to the wall it meets" if moved else ""
        at_corner = [by for c in ring.corners for (i, _), by in zip(c.ends, c.by, strict=True) if i == s.id]
        said += f"; run to the outside corner: {sum(at_corner) * 1000:+.0f} mm" if at_corner else ""
        r = offer(s.id, kind, said, external=outside, status="existing", grid_step=step, question=ask(judged[i], i) if (i := stem(s.id)) in judged else None, height=Value(None, Basis.MISSING, ask(
            "existing wall's height not printed", s.id)), face_a=s.face_a, face_b=s.face_b)
        if kind == "traced":
            (held[r.id] if r.accepted else not_held[-1]).update(
                {"note": note} if r.accepted else {"where": where[stem(s.id)]})
    # W1.356: an inside wall whose trace stopped at an opening runs on over it, as a stretch of its own: nobody drew or traced it, so it is assumed
    over = {}                                                 # the gaps so closed, and the walls held in them
    gap_at = {(own[w], at): i for (w, at), i in gap_of.items()}
    for x in ends.stretches:
        q = ask("a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", x.wall.id)
        r = offer(x.wall.id, how[stem(x.of)][0], f"{x.of} run on {x.by * 1000:.0f} mm through an opening ({gap_at[x.of, x.at]}) to {x.to}; not drawn as a wall there",
                  basis=Basis.ASSUMED, question=q, external=False, status="existing", grid_step=step,
                  height=Value(None, Basis.MISSING, ask("existing wall's height not printed", x.wall.id)), face_a=x.wall.face_a, face_b=x.wall.face_b)
        if r.accepted:
            over |= dict.fromkeys({gap_at[x.of, x.at], gap_at.get((x.to, x.back)) if leads.get((x.to, x.back)) == x.of else None} - {None}, r.id)
    # W1.413: the same for a curved wall, along its own arcs: the pieces that fill the opening, all or none
    filled = set(over.values())
    for a, b, way in ways:
        i = gap_at.get((a, 1))
        if i is None or gap_at.get((b, 0)) != i or said_of.get((a, 1)) != THROUGH:
            continue
        way = [tuple(tuple(map(up, f)) for f in wall) for wall in way]
        trial = deepcopy(model)
        if not all(tried(trial, *wall, False).accepted for wall in way):
            ask(f"{i}, a wall line through an opening in a curved wall: the wall is not run on there. What stands there?", i)
            continue
        q = ask("a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", f"{a}/on1")
        for n, wall in enumerate(way, 1):
            r = offer(f"{a}/on1.{n}", "traced", f"{stem(a)} run on along its arcs through an opening ({i}); not drawn as a wall there",
                      basis=Basis.ASSUMED, question=q, external=False, status="existing", grid_step=step,
                      height=Value(None, Basis.MISSING, ask("existing wall's height not printed", f"{a}/on1.{n}")), face_a=wall[0], face_b=wall[1])
            over[i] = r.id
            filled.add(r.id)

    walls = model.walls
    bodies = [list(map(down, body_of(w))) for w in walls.values()]
    piers = [Pier(p["id"], tuple(map(up, boxed([v / 10 for v in p["box"]], lines, bodies)))) for p in trace["piers"]] + [
        Pier(f"{p.wall}/more{n}", p.corners) for n, p in enumerate(cut.piers, 1)]
    for i, x in {gap_at[x.wall, x.end]: x for x in ends.left if x.through}.items():
        ask(f"{i}, a wall line through an opening, {x.gap:.2f} m: the wall is not run on there ({x.why}). What stands there?", i)
    for x in (x for x in ends.left if not x.through):
        ask(f"a wall's end stops {x.gap * 1000:.0f} mm short of the next wall ({x.why}): do they meet?", x.wall, x.to)
    ran = {(r.wall, r.at) for r in ends.ran}
    closing, shut = [], {i: "run on to the wall it meets" for (w, at), i in gap_of.items() if (own[w], at) in ran} | dict.fromkeys(over, "wall run on through an opening")
    for gap in gaps:
        word = word_at(words["G"], gap["id"], gap["start"]).get("what")
        if gap["end"] and word in KINDS and gap["id"] not in over:
            kind = KINDS[word]
            closing.append(ClosingLine(gap["start"], gap["end"], kind, gap["id"] if kind in ("open", "other") else None))
            shut[gap["id"]] = word

    # W1.249: a thin glass screen is an edge between two rooms, never a wall: it has no thickness here
    glass = json.loads((run / "glass.json").read_text()) if (run / "glass.json").exists() else []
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
    was_seen = {**{i: as_read.get(i, (w.face_a, w.face_b)) for i, w in refused if w.basis is not Basis.ASSUMED}, **{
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
    code_drew = [any(e.kind == "assumed" or (e.kind in ("wall", "end") and e.id in filled) for loop in loops for e in loop) for loops in outlines]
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
    print("ends run on", len(ends.ran), f"{sum(r.by for r in ends.ran):.3f} m;", "left and asked", len(ends.left))
    print("outside walls", "close" if closed.accepted else f"do not close: {closed.message}", len(ring.corners), "corners", len(ring.loose), "ends at none")
    print("gaps", [(x["id"], x["from"], x["to"], round(x["length_m"], 2) if x["length_m"] else None) for x in gaps])


def ends_of(w, at):
    return w.face_a[at], w.face_b[at]


def gaps_of(walls, next_=None):
    """The gaps at the free wall ends, one for each pair of ends; and for each end (wall, 0 or 1) the gap it is at. `next_`: the ends that lead
    to another wall's end, and not to what stands straight ahead."""
    gaps, seen, at = [], {}, {}
    for e in free_ends(walls.values()):
        w = walls[e.wall]
        side = min((0, 1), key=lambda k: math.dist(e.start, g.midpoint(*ends_of(w, k))))
        if to := (next_ or {}).get((e.wall, side)):
            end = g.midpoint(*ends_of(walls[to[0]], to[1]))
            e = replace(e, ahead=to[0], end=end, length=math.dist(e.start, end))
        key = tuple(sorted((round(e.start[0] + e.end[0], 2), round(e.start[1] + e.end[1], 2)))) if e.end else tuple(e.start)
        if key not in seen:
            seen[key] = f"G{len(gaps) + 1}"
            gaps.append({"id": seen[key], "from": e.wall, "to": e.ahead, "start": e.start, "end": e.end, "length_m": e.length})
        at[e.wall, side] = seen[key]
    return gaps, at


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
        mid, way = [(x0 + x1) / 2, (y0 + y1) / 2], -1 if n in (0, 2) else 1
        into = [v]
        for body in bodies:                                               # each from the same place: many short pieces side by side do not push it on and on (W1.383)
            for out in (0.0, 0.4, 0.8, 1.2, 1.6):
                probe = list(mid)
                probe[c] = v + out * way
                if g.point_in(tuple(probe), [body]):
                    into.append(probe[c] + 0.1 * way)                     # clear of a face that leans a little
                    break
        at.append(min(into[1:] or into, key=lambda x: x * way))
    return ((at[0], at[2]), (at[1], at[2]), (at[1], at[3]), (at[0], at[3]))


def inside(box, plan) -> bool:
    return plan[0] <= (box[0] + box[2]) / 2 <= plan[2] and plan[1] <= (box[1] + box[3]) / 2 <= plan[3]


def plain(n) -> dict:
    return {k: v for k, v in vars(n).items() if k != "lines"}


def ai_said(run: Path, now) -> dict[Text, str] | None:
    """What the AI calls each text (label.py names), by its id and place; None where it was not asked."""
    if not (run / "names.json").exists():
        return None
    had = {x["id"]: x for x in json.loads((run / "names.json").read_text())}
    if [(i, t.text, list(t.box)) for i, t in now] != [(i, x["text"], x["box"]) for i, x in had.items()]:
        raise SystemExit("names.json is of other texts than the plan's: run label.py names again")
    return {t: had[i]["said"] for i, t in now}


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
