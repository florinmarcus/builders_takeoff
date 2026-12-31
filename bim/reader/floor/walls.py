"""The walls of one floor, read off what the finder found and what the AI traced: measured on the drawn lines, settled, and offered to the BIM model one by
one (design: architecture/design/bim-reader-job.md). Metres, y up, but where a name says paper mm."""
from __future__ import annotations

import json
import math
from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn, WallTypeIn
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import Pier, body_of
from bim.reader.floor.gaps import gaps_of, word_at
from bim.reader.floor.lines import (
    END_MM,
    Lines,
    at_faces,
    boxed,
    rough,
    square_cut,
    stem,
    traced,
)
from bim.reader.job.boxed import boxed_in
from bim.reader.job.curved import curved, run_together
from bim.reader.job.door_sheet import DoorSheet, read_door_sheet
from bim.reader.job.ends import run_on, strips_of
from bim.reader.job.faces import moved_out
from bim.reader.job.layers import join, layered
from bim.reader.job.meets import slanted
from bim.reader.job.ring import shut as shut_ring
from bim.reader.job.settle import Strip, settle


@dataclass(frozen=True)
class FloorBuild:
    """What all the steps of one floor's build share: the sheet, the AI's words, and the BIM model they fill. A step asks and offers through it alone."""
    cfg: dict
    found: dict
    words: dict
    k: float                                                  # metres for one mm of paper
    src: str
    st: str
    lines: Lines
    sheet: DoorSheet
    model: BimModel = field(default_factory=BimModel)
    held: dict = field(default_factory=dict)                  # each wall the BIM model took: the id it was offered by, and how it was found
    not_held: list = field(default_factory=list)
    refused: list = field(default_factory=list)
    log: list = field(default_factory=list)

    @classmethod
    def open(cls, config: Path, run: Path) -> FloorBuild:
        cfg = json.loads(config.read_text(encoding="utf-8"))
        found = json.loads((run / "found.json").read_text(encoding="utf-8"))
        words = json.loads((run / "words.json").read_text(encoding="utf-8")) if (run / "words.json").exists() else {"G": {}, "RG": {}}
        b = cls(cfg, found, words, found["scale"] / 1000, cfg["plan_number"], cfg["storey"], Lines(Path(cfg["plan"])), read_door_sheet(Path(cfg["plan"])))
        q = b.ask("storey height and floor level not printed on the plan", b.st)
        b.model.add_storey(StoreyIn(b.st, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), Source(b.src, 1, "the plan's title")))
        return b

    def ask(self, cause, *ids):
        return self.model.ask(cause, self.st, ids).id

    def up(self, p):
        """Paper mm, y down, to metres, y up."""
        return (p[0] * self.k, -p[1] * self.k)

    def down(self, p):
        return (p[0] / self.k, -p[1] / self.k)

    def offer(self, wid, how, more, question=None, **w):
        wall = WallIn(**{"storey": self.st, "basis": Basis.ASSUMED if question else Basis.SCALED, "question": question, "source": Source(self.src, 1, more), **w})
        r = self.model.add_wall(wall)
        self.log.append({"id": wid, "answer": r.id if r.accepted else r.rule})
        if r.accepted:
            self.held[r.id] = {"id": wid, "how_found": how}
        else:
            self.not_held.append({"id": wid, "what": "wall", "rule": r.rule, "message": r.message})
            self.refused.append((wid, wall))
        return r


@dataclass(frozen=True)
class WallsRead:
    """What the reading of the walls gives on, beside the walls held in the BIM model."""
    gaps: list
    gap_of: dict
    own: dict
    ends: Any
    cut: Any
    over: dict
    piers: list
    bent: list
    arcs: Any
    odd: Any
    judged: dict
    by_hatch: dict
    as_found: dict
    settled: list
    layers: Any
    done: Any


def read_walls(b: FloorBuild, trace: dict, step: float | None) -> WallsRead:
    cfg, found, words, k, src, st, lines, sheet, model, held, not_held = b.cfg, b.found, b.words, b.k, b.src, b.st, b.lines, b.sheet, b.model, b.held, b.not_held
    ask, up, down, offer = b.ask, b.up, b.down, b.offer
    # 1. the new walls W1.228 found and held; 2. the hatched strips the AI calls walls; 3. the traced ones
    old = json.loads(Path(cfg["new_walls"]).read_text(encoding="utf-8"))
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
    bent, judged, by_hatch = [], {}, {}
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
    arcs = curved({t["id"]: rough(t) for t, _ in bent}, sheet.drawn, found["scale"])
    outside_of = {t["id"]: t["side"] == "outside" for t, _ in bent}
    solid = [list(map(down, body_of(w))) for w in (*pieces, *traces)]
    for c in arcs:
        ends = list(c.walls)
        for n, at in ((0, 0), (-1, 1)):                       # an end just short of a held wall, or in it: at its face, as any trace's
            (la, lb), mid = ends[n], g.midpoint(*(f[at] for f in ends[n]))
            if near := min(at_faces(la, lb, mid, solid), key=lambda x: math.dist(g.midpoint(*x[1:]), mid), default=None):
                ends[n] = tuple((p, f[1]) if at == 0 else (f[0], p) for f, p in zip((la, lb), near[1:], strict=True))
        how[c.traces[0]] = ("traced", f"a curved wall traced by the AI ({', '.join(c.traces)}), both faces measured on drawn arcs at 1:{found['scale']}"
                            ", held as short straight walls", any(outside_of[i] for i in c.traces), "")
        walls_, moved = run_together([tuple(tuple(map(up, f)) for f in wall) for wall in ends],
                                     {s.id: (s.face_a, s.face_b) for s in (*pieces, *traces) if not s.kept}, END_MM * k)
        pieces, traces = ([replace(s, face_a=moved[s.id][0], face_b=moved[s.id][1]) if s.id in moved else s for s in x] for x in (pieces, traces))
        had = sum(s.id.startswith(f"{c.traces[0]}.") for s in traces)             # W1.452: that trace may run over a way through, with a wall on each side of it
        traces += [Strip(f"{c.traces[0]}.{n}", *wall) for n, wall in enumerate(walls_, had + 1)]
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
    gaps, gap_of = gaps_of(first.walls)
    said_of, leads = {}, {}                                   # for each wall's end: the word, and the wall its gap leads to
    for (w, at), i in gap_of.items():
        gap = gaps[int(i[1:]) - 1]
        said_of[own[w], at] = word_at(words["G"], i, gap["start"]).get("what")
        leads[own[w], at] = own.get(gap["to"] if gap["from"] == w else gap["from"])
    ends = run_on(strips_of(first.walls, own), lambda w, at: said_of.get((w, at)), lambda w, at: leads.get((w, at)),
                  {i for i in own.values() if stem(i) not in how or not how[stem(i)][2]})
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

    walls = model.walls
    bodies = [list(map(down, body_of(w))) for w in walls.values()]
    piers = [Pier(p["id"], tuple(map(up, boxed([v / 10 for v in p["box"]], lines, bodies)))) for p in trace["piers"]] + [
        Pier(f"{p.wall}/more{n}", p.corners) for n, p in enumerate(cut.piers, 1)]
    for i, x in {gap_at[x.wall, x.end]: x for x in ends.left if x.through}.items():
        ask(f"{i}, a wall line through an opening, {x.gap:.2f} m: the wall is not run on there ({x.why}). What stands there?", i)
    for x in (x for x in ends.left if not x.through):
        ask(f"a wall's end stops {x.gap * 1000:.0f} mm short of the next wall ({x.why}): do they meet?", x.wall, x.to)
    return WallsRead(gaps, gap_of, own, ends, cut, over, piers, bent, arcs, odd, judged, by_hatch, as_found, settled, layers, done)


__all__ = ["FloorBuild", "WallsRead", "read_walls"]
