"""The walls of one floor, read off what the finder found and what the AI traced: measured on the drawn lines, settled, and offered to the BIM model one by
one (design: architecture/design/reader-walls.md). Metres, y up, but where a name says paper mm."""
from __future__ import annotations

import json
import math
from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import NamedTuple

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn, WallTypeIn
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Accepted, Refused
from bim.bimmodel.regions import body_of
from bim.reader.floor.gaps import gaps_of, word_at
from bim.reader.floor.lines import (
    END_MM,
    Lines,
    at_faces,
    rough,
    square_cut,
    stem,
    traced,
)
from bim.reader.floor.wall_ends import as_cut, over_openings, piers_and_ends, what_moved
from bim.reader.floor.words import by_place
from bim.reader.job.boxed import boxed_in
from bim.reader.job.curved import curved, run_together
from bim.reader.job.door_sheet import DoorSheet, read_door_sheet
from bim.reader.job.ends import Ends as Run
from bim.reader.job.ends import run_on, strips_of
from bim.reader.job.faces import moved_out
from bim.reader.job.layers import Layered, join, layered
from bim.reader.job.meets import is_none, slanted
from bim.reader.job.ring import Ring
from bim.reader.job.ring import shut as shut_ring
from bim.reader.job.settle import Settled, Strip, settle

FAR_MM = 1_000_000              # a km of paper: a cut that leaves a strip longer has gone off along another's side, and a floor with it never ends (W1.553)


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
    moved: bool = False                                       # W1.558: a wall is left out, or was when the AI was asked: its words go by their places

    @classmethod
    def open(cls, config: Path, run: Path, moved: bool = False) -> FloorBuild:
        cfg = json.loads(config.read_text(encoding="utf-8"))
        found = json.loads((run / "found.json").read_text(encoding="utf-8"))
        words = json.loads((run / "words.json").read_text(encoding="utf-8")) if (run / "words.json").exists() else {"G": {}, "RG": {}}
        b = cls(cfg, found, words, found["scale"] / 1000, cfg["plan_number"], cfg["storey"], Lines(Path(cfg["plan"])), read_door_sheet(Path(cfg["plan"])),
                moved=moved)
        q = b.ask("storey height and floor level not printed on the plan", b.st)
        b.model.add_storey(StoreyIn(b.st, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), Source(b.src, 1, "the plan's title")))
        return b

    def place_words(self, of: str, places) -> None:
        """Each word of the AI to the id that stands at its place now, where ids may have moved."""
        if self.moved:
            self.words[of] = by_place(self.words[of], places)

    def ask(self, cause, *ids):
        return self.model.ask(cause, self.st, ids).id

    def up(self, p):
        """Paper mm, y down, to metres, y up."""
        return (p[0] * self.k, -p[1] * self.k)

    def down(self, p):
        return (p[0] / self.k, -p[1] / self.k)

    def offer(self, wid, how, more, question=None, noted=None, lost=None, **w):
        """One wall to the BIM model. `noted`: what is kept beside it where it is held; `lost`: where it is refused."""
        wall = WallIn(**{"storey": self.st, "basis": Basis.ASSUMED if question else Basis.SCALED, "question": question,
                         "source": Source(self.src, 1, more), **w})
        r = self.model.add_wall(wall)
        self.log.append({"id": wid, "answer": r.id if r.accepted else r.rule})
        if r.accepted:
            self.held[r.id] = {"id": wid, "how_found": how, **(noted or {})}
        else:
            self.not_held.append({"id": wid, "what": "wall", "rule": r.rule, "message": r.message, **(lost or {})})
            self.refused.append((wid, wall))
        return r

    def not_measured(self, wid, message, where):
        self.not_held.append({"id": wid, "what": "wall", "rule": "not measured", "message": message, "where": where})


class How(NamedTuple):
    """How a wall was found, by the id of its strip or trace: `kind` is "found" or "traced", `said` goes with it into the BIM model."""
    kind: str
    said: str
    outside: bool
    note: str = ""


@dataclass(frozen=True)
class Strips:
    pieces: list                                              # those of the finder, and the walls handed on, which never give way
    alone: list                                               # those whose own shape the BIM model refuses: they take no part, and are offered as they are
    layers: Layered
    as_found: dict                                            # W1.349: each by its faces on the paper: the cut may run one of them far off, or leave none
    how: dict[str, How]


@dataclass(frozen=True)
class Traces:
    traces: list
    alone: list
    bent: list                                                # the traces that no straight line gives, each with why
    how: dict[str, How]
    judged: dict[str, str]                                    # the question that a wall is held with
    by_hatch: dict


@dataclass(frozen=True)
class Round:
    arcs: list
    pieces: list
    traces: list
    alone: list                                               # those left with no length, which the BIM model refuses (W1.553)
    how: dict[str, How]


@dataclass(frozen=True)
class Bowed:
    odd: list
    traces: list
    how: dict[str, How]
    judged: dict[str, str]


@dataclass(frozen=True)
class Whole:
    done: Settled
    layers: Layered
    settled: list                                             # every wall to offer, in the order it is offered
    how: dict[str, How]


@dataclass(frozen=True)
class Ends:
    """The walls as they are to be offered, seen on a copy. An end is (wall, 0 or 1), the wall by its strip's or trace's id;
    `gap_of` alone has the ids of the copy. `leads`: the wall that an end's gap leads to; it is for the walls alone, no room is read with it."""
    gaps: list
    gap_of: dict
    own: dict                                                 # each wall of the copy: its strip's or trace's id
    leads: dict
    run: Run

    @property
    def gap_at(self) -> dict:
        return {(self.own[w], at): i for (w, at), i in self.gap_of.items()}


@dataclass(frozen=True)
class WallsRead:
    """What the reading of the walls gives on, beside the walls held in the BIM model. `over`: the gaps closed by a wall run on over them."""
    ends: Ends
    cut: Ring
    over: dict
    piers: list
    bent: list
    arcs: list
    odd: list
    judged: dict[str, str]
    by_hatch: dict
    as_found: dict
    settled: list
    layers: Layered
    done: Settled


def read_walls(b: FloorBuild, trace: dict, step: float | None) -> WallsRead:
    """The walls of the floor, in this order; the questions get their ids in it.
    Where two parts say how one wall was found, or ask of it, the later one counts."""
    handed_on(b)
    strips = from_strips(b, trace, step)
    drawn = from_traces(b, trace, strips.pieces, step)
    arcs = round_ones(b, drawn.bent, strips.pieces, drawn.traces)
    bow = bowed(b, drawn.bent, arcs)
    how, judged = strips.how | drawn.how | arcs.how | bow.how, drawn.judged | bow.judged
    whole = joined(b, strips.layers, arcs.pieces, bow.traces, [*strips.alone, *drawn.alone, *arcs.alone], how, step)
    how |= whole.how
    ends = ends_and_gaps(b, whole.settled, how, step)
    cut = ring(ends, how)
    offered(b, trace, whole.settled, ends, cut, how, judged, step)
    over = over_openings(b, ends, how, step)
    piers = piers_and_ends(b, trace, ends, cut)
    return WallsRead(ends, cut, over, piers, drawn.bent, arcs.arcs, bow.odd, judged, drawn.by_hatch, strips.as_found, whole.settled, whole.layers, whole.done)


def handed_on(b: FloorBuild) -> None:
    """The new walls that an earlier step found and held (W1.228)."""
    old = json.loads(Path(b.cfg["new_walls"]).read_text(encoding="utf-8"))
    types = {m: b.model.add_wall_type(WallTypeIn(m, "partition", t["frame"], Source(b.src, 1, "wall types legend"), Value(
        t["thickness_m"], Basis.CALCULATED))).id for m, t in old["types"].items()}
    q_h = "height not printed for this wall"
    for w in old["walls"].values():
        if w["existing"]:
            continue
        (p, q), t = w["axis"], w["thickness_m"] / 2
        n = math.dist(p, q)
        nx, ny = -(q[1] - p[1]) / n * t, (q[0] - p[0]) / n * t
        h = Value(w["height_m"], Basis.CALCULATED) if w["height_m"] else Value(None, Basis.MISSING, b.ask(q_h, w["id"]))
        b.offer(w["id"], "found", w["source"], external=False, status="new", type=types[w["type"]], height=h,
                face_a=((p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny)),
                face_b=((p[0] - nx, p[1] - ny), (q[0] - nx, q[1] - ny)))


def from_strips(b: FloorBuild, trace: dict, step: float | None) -> Strips:
    """The hatched strips the AI calls walls, the longest first, each cut at the walls before it."""
    strips, lines, scale = [], b.lines.all, b.found["scale"]
    for s in b.found["strips"]:
        if trace["H"].get(s["id"]) in ("outside wall", "inside wall"):
            one, two = [tuple(map(tuple, s[f])) for f in ("face_a", "face_b")]
            if not is_none((one, two)):                       # W1.553: one of no length is offered as it is, and refused
                one, two = moved_out(one, two, lines, scale), moved_out(two, one, lines, scale)
            strips.append((s, one, two, trace["H"][s["id"]] == "outside wall"))
    strips.sort(key=lambda s: -math.dist(*s[1]))
    trial = deepcopy(b.model)
    how, pieces, alone, as_found = {}, [Strip(w.id, w.face_a, w.face_b, kept=True) for w in b.model.walls.values()], [], {}
    # W1.266: an outside wall drawn in layers, each found as a strip of its own, is one wall. As found: a layer is not cut by the layer beside it
    layers = layered(*([Strip(s["id"], up_(b, one), up_(b, two)) for s, one, two, outside in strips if outside is side and not is_none((one, two))]
                       for side in (True, False)))
    for s, one, two, outside in strips:
        as_found[s["id"]] = up_(b, one), up_(b, two)
        if not is_none((one, two)):
            one, two = square_cut(one, two, [body_mm(b, w) for w in trial.walls.values()])
        strip = Strip(s["id"], up_(b, one), up_(b, two))
        how[strip.id] = How("found", (f"strip found by the drawing reader's {s['finder']} finder ({s['finder_id']}), its faces on "
                            f"the plaster lines; scaled at 1:{scale}"), outside)
        stands = can_stand(b, strip, outside, step)
        if stands and max(map(g.length, (one, two))) > FAR_MM:
            b.not_measured(strip.id, "it runs along a wall already held, and cut there it came out over a km long on the sheet", "")
            continue
        tried(b, trial, strip, outside, step)
        (pieces if stands else alone).append(strip)
    return Strips(pieces, alone, layers, as_found, how)


def from_traces(b: FloorBuild, trace: dict, pieces: list, step: float | None) -> Traces:
    """The walls the AI traced, each measured on the drawn lines beside the walls before it."""
    how, traces, alone, bent, judged, by_hatch, scale = {}, [], [], [], {}, {}, b.found["scale"]
    for t in trace["walls"]:
        if is_none(rough(t)):
            b.not_measured(t["id"], "traced with a face of no length", t["where"])
            continue
        now = settle(pieces, traces)
        measured, note, edge = traced(t, b.lines, [body_mm(b, w) for w in (*now.pieces, *now.traces)], scale)
        if measured is None:
            bent.append((t, note))
            continue
        if edge:                                              # W1.394: no line on that side: the wall is as thick as its hatch
            by_hatch[t["id"]] = edge
            judged[t["id"]] = f"{t['id']}, a wall with no line drawn on one side, measured there to the edge of its hatch: is that all of its thickness?"
        sides = "one face measured on a drawn line, the other on the edge of its hatch," if edge else "both faces measured on drawn lines"
        outside = t["side"] == "outside"
        how[t["id"]] = How("traced", f"traced by the AI, {sides} at 1:{scale}" + (f"; {note}" if note else ""), outside, note)
        for n, wall in enumerate(measured, 1):                # a wall cut at a step: T3.1, T3.2
            strip = Strip(t["id"] + (f".{n}" if len(measured) > 1 else ""), *(up_(b, f) for f in wall))
            (traces if can_stand(b, strip, outside, step) else alone).append(strip)
    # W1.367: traced walls that end at one point, one of them slanted, meet face to face there: from where the AI ended them, on their measured lines
    ended = {t["id"]: tuple(up_(b, f) for f in rough(t)) for t in trace["walls"]}
    whole = {s.id: (s.face_a, s.face_b) for s in traces if s.id in ended}               # one cut at a step has ends the AI did not give
    met = slanted(whole, END_MM * b.k, ended)
    return Traces([with_faces(s, met) for s in traces], alone, bent, how, judged, by_hatch)


def round_ones(b: FloorBuild, bent: list, pieces: list, traces: list) -> Round:
    """W1.336: what no straight line gives may be a curved wall: two arcs round one centre, held as short straight walls."""
    how, scale, reach = {}, b.found["scale"], END_MM * b.k
    arcs = curved({t["id"]: rough(t) for t, _ in bent}, b.sheet.drawn, scale)
    outside_of = {t["id"]: t["side"] == "outside" for t, _ in bent}
    solid = [body_mm(b, w) for w in (*pieces, *traces)]
    for c in arcs:
        ends = list(c.walls)
        for n, at in ((0, 0), (-1, 1)):                       # an end just short of a held wall, or in it: at its face, as any trace's
            (la, lb), mid = ends[n], g.midpoint(*(f[at] for f in ends[n]))
            if near := min(at_faces(la, lb, mid, solid), key=lambda x: math.dist(g.midpoint(*x[1:]), mid), default=None):
                ends[n] = tuple((p, f[1]) if at == 0 else (f[0], p) for f, p in zip((la, lb), near[1:], strict=True))
        how[c.traces[0]] = How("traced", f"a curved wall traced by the AI ({', '.join(c.traces)}), both faces measured on drawn arcs at 1:{scale}"
                               ", held as short straight walls", any(outside_of[i] for i in c.traces))
        walls, moved = run_together([tuple(up_(b, f) for f in wall) for wall in ends],
                                    {s.id: (s.face_a, s.face_b) for s in (*pieces, *traces) if not s.kept}, reach)
        pieces, traces = ([with_faces(s, moved) for s in x] for x in (pieces, traces))
        had = sum(s.id.startswith(f"{c.traces[0]}.") for s in traces)   # W1.452: one trace over a way through is a wall on each side of it
        traces += [Strip(f"{c.traces[0]}.{n}", *wall) for n, wall in enumerate(walls, had + 1)]
    alone = [s for s in (*pieces, *traces) if is_none((s.face_a, s.face_b))]
    pieces, traces = ([s for s in x if s not in alone] for x in (pieces, traces))
    return Round(arcs, pieces, traces, alone, how)


def bowed(b: FloorBuild, bent: list, before: Round) -> Bowed:
    """W1.383: a wall straight on one face and curved on the other: each face on what is drawn along it, held as short pieces, assumed, with one question."""
    how, judged, traces, scale = {}, {}, list(before.traces), b.found["scale"]
    odd = boxed_in({t["id"]: rough(t) for t, _ in bent if not any(t["id"] in c.traces for c in before.arcs)}, b.lines.all, b.sheet.drawn,
                   [tuple(tuple(map(b.down, f)) for f in (s.face_a, s.face_b)) for s in (*before.pieces, *traces)], scale)
    outside_of = {t["id"]: t["side"] == "outside" for t, _ in bent}
    for w in odd:
        how[w.traces[0]] = How("traced", f"a wall traced by the AI ({', '.join(w.traces)}), one face measured on a drawn line, the other on a drawn arc, at "
                               f"1:{scale}; held as short straight walls, each at its average thickness", any(outside_of[i] for i in w.traces))
        judged[w.traces[0]] = (f"{', '.join(w.traces)}, a wall straight on one side and curved on the other, held as short pieces, each at its average "
                               "thickness: is it solid between the two sides?")
        b.ask(judged[w.traces[0]], *w.traces)
        traces += [Strip(f"{w.traces[0]}.{n}", *(up_(b, f) for f in wall)) for n, wall in enumerate(w.walls, 1)]
    for t, note in bent:
        if not any(t["id"] in c.traces for c in (*before.arcs, *odd)):
            b.not_measured(t["id"], note, t["where"])
    return Bowed(odd, traces, how, judged)


def joined(b: FloorBuild, layers: Layered, pieces: list, traces: list, alone: list, before: dict[str, How], step: float | None) -> Whole:
    """Pieces and traces that are one wall become one set before any of them is offered (W1.237)."""
    whole = join(layers, pieces, traces, lambda w: can_stand(b, w, True, step))
    done, layers = whole.settled, whole.layers
    alone, how = [*alone, *(wall for wall, _ in whole.refused)], {}
    for wall, ids in (*layers.walls, *whole.refused):
        how[wall.id] = How("found", f"one wall of the layers {', '.join(ids)}, found by code side by side; scaled at 1:{b.found['scale']}", True)
    for u in layers.unclear:
        b.ask(f"{', '.join(u.strips)}, strips of an outside wall side by side: {u.why}. Are they one wall?", *u.strips)
    kind = {i: h.kind for i, h in (before | how).items()}
    settled = sorted((x for x in (*done.pieces, *alone) if x.id not in b.model.walls and kind[stem(x.id)] == "found"),
                     key=lambda x: -g.length(x.face_a)) + [*done.traces, *(x for x in alone if kind[stem(x.id)] == "traced")]
    return Whole(done, layers, settled, how)


def ends_and_gaps(b: FloorBuild, settled: list, how: dict[str, How], step: float | None) -> Ends:
    """The gaps: each free wall end and what stands ahead, one for each pair. Seen on a copy first: an end the AI says is already closed is run on over a slit
    to the wall it stops short of, and only then is the wall offered (W1.246)."""
    first = deepcopy(b.model)
    own = {i: b.held[i]["id"] for i in first.walls}
    for s in settled:
        if (r := tried(b, first, s, how[stem(s.id)].outside, step)).accepted:
            own[r.id] = s.id
    gaps, gap_of = gaps_of(first.walls)
    b.place_words("G", ((x["id"], x["start"]) for x in gaps))
    said_of, leads = {}, {}
    for (w, at), i in gap_of.items():
        gap = gaps[int(i[1:]) - 1]
        said_of[own[w], at] = word_at(b.words["G"], i, gap["start"]).get("what")
        leads[own[w], at] = own.get(gap["to"] if gap["from"] == w else gap["from"])
    run = run_on(strips_of(first.walls, own), lambda w, at: said_of.get((w, at)), lambda w, at: leads.get((w, at)),
                 {i for i in own.values() if stem(i) not in how or not how[stem(i)].outside})
    return Ends(gaps, gap_of, own, leads, run)


def outer_of(ends: Ends, how: dict[str, How]) -> set[str]:
    return {s.id for s in ends.run.walls if not s.kept and how[stem(s.id)].outside}


def ring(ends: Ends, how: dict[str, How]) -> Ring:
    """W1.247: outside walls run to where their middle lines cross; a scrap a longer one covers is not offered. W1.331: where the ring is still open,
    it is cut another way at its corners and thicker stretches, if that closes it."""
    outer = outer_of(ends, how)
    return shut_ring([s for s in ends.run.walls if s.id in outer], [s for s in ends.run.walls if s.id not in outer])


def offered(b: FloorBuild, trace: dict, settled: list, ends: Ends, cut: Ring, how: dict[str, How], judged: dict[str, str], step: float | None) -> None:
    """Each wall to the BIM model, as its ends and the outside ring leave it."""
    where = {t["id"]: t["where"] for t in trace["walls"]}
    outer, scraps, now = outer_of(ends, how), dict(cut.outside.covered), as_cut(ends, cut)
    gone = {c.wall for c in cut.changes} - {s.id for s in (*cut.outside.walls, *cut.others)}         # an inside wall that was all corner
    returns = [s for s in cut.outside.walls if s.id not in outer]
    for s in (*(s for s in settled if s.id not in scraps and s.id not in gone), *returns, *cut.inside):
        s = now.get(s.id, s)
        kind, said, outside, note = how[i := stem(s.id)]
        outside = True if s in returns else outside and s not in cut.inside
        q = b.ask(judged[i], i) if i in judged else None
        b.offer(s.id, kind, said + what_moved(s.id, ends, cut), q, *(({"note": note}, {"where": where[i]}) if kind == "traced" else ()),
                external=outside, status="existing", grid_step=step, height=Value(None, Basis.MISSING, b.ask("existing wall's height not printed", s.id)),
                face_a=s.face_a, face_b=s.face_b)


def up_(b: FloorBuild, line):
    return tuple(map(b.up, line))


def body_mm(b: FloorBuild, wall) -> list:
    """The corners of a wall, paper mm."""
    return list(map(b.down, body_of(wall)))


def with_faces(s: Strip, moved: dict) -> Strip:
    return replace(s, face_a=moved[s.id][0], face_b=moved[s.id][1]) if s.id in moved else s


def tried(b: FloorBuild, on: BimModel, s: Strip, outside: bool, step: float | None) -> Accepted | Refused:
    """A wall offered to a copy, never to the BIM model of the floor."""
    q = on.ask("existing wall's height not printed", b.st, ("a wall tried",)).id
    return on.add_wall(WallIn(storey=b.st, basis=Basis.SCALED, source=Source(b.src, 1, "tried on a copy"), external=outside,
                              status="existing", height=Value(None, Basis.MISSING, q), face_a=s.face_a, face_b=s.face_b, grid_step=step))


def can_stand(b: FloorBuild, s: Strip, outside: bool, step: float | None) -> bool:
    """Whether the BIM model takes the wall's own shape, with no other wall there."""
    empty = BimModel()
    empty.add_storey(StoreyIn(b.st, *[Value(None, Basis.MISSING, empty.ask("not printed", b.st, (b.st,)).id)] * 2, Source(b.src, 1, "tried on a copy")))
    return tried(b, empty, s, outside, step).accepted


__all__ = ["FloorBuild", "WallsRead", "read_walls"]
