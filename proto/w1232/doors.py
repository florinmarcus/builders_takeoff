"""Scratch (W1.254): the inside doors of a floor. Code finds each place on a held wall where a door may stand; a fresh AI session says, by id,
what it is; code gives the wall, the place, the tag and the printed size, and offers it to the BIM model (design: bim-reader-job.md, "Inside doors").

    python proto/w1232/doors.py CONFIG.json RUN_DIR SHEETS.json OUT_DIR [--model opus] [--saved]

Reads RUN_DIR after build.py's last run and changes nothing in it. SHEETS: {"schedules": [pdf ...], "plans": [pdf ...]}: the door schedules, and
other plans of the same floor that may print the tags. Writes OUT_DIR: words.json (the AI's answer) and doors.json. `--saved`: the answer that is there
already, no AI call.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from label import units

sys.path.insert(0, str(HERE))        # label.py put proto/w1228 ahead, and that folder has a build.py of its own
from find import around, tiles
from trace_walls import PROMPTS, ask

from bim.bimmodel import Basis, BimModel, LeafSize, OpeningIn, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.leaf import hole_height_from_leaf
from bim.reader.job.door_schedule import read_schedule
from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.door_tags import Named, Tag, give_tags, printed_size, rooms_agree, tags_on
from bim.reader.job.doors import Host, candidates, point_on, swings
from bim.reader.job.sheet_fit import fit
from bim.reader.scale import scale_of
from bim.reader.sheet_vectors import read_vectors

DOORS = {"single door": ("single", 1), "pair of doors": ("pair", 2), "sliding door": ("sliding", 0), "cannot tell": ("not said", 0)}
WHAT = {*DOORS, "opening with no door", "outside door or window", "lift door", "not a door"}
BESIDE_M = (0.15, 0.3, 0.5)          # how far past the wall's face to look for the room there
SHIFT_M = 0.15                       # a printed hole wider than the break is moved along by no more than this to stay in its wall


def held_again(a: dict, st: str) -> tuple[BimModel, dict[str, str]]:
    """The BIM model with the reading's walls, offered as they were held, and the storey's questions."""
    m = BimModel()
    src = Source("held walls", 1, "offered again as held")
    ask_ = {n: m.ask(c, st, (st,)).id for n, c in {
        "storey": "storey height and floor level not printed on the plan", "wall": "height not printed for the walls",
        "status": "the plan does not say whether a door is new or existing", "sill": "doors taken to stand on the floor",
        "head": "door height not printed", "frame": "a hole's height taken as its leaf's and 50 mm for the frame"}.items()}
    m.add_storey(StoreyIn(st, Value(None, Basis.MISSING, ask_["storey"]), Value(None, Basis.MISSING, ask_["storey"]), src))
    for i, w in a["walls"].items():
        r = m.add_wall(WallIn(storey=st, face_a=tuple(map(tuple, w["face_a"])), face_b=tuple(map(tuple, w["face_b"])), external=w["external"], source=src,
                              basis=Basis.SCALED, status=w["status"] or "existing", height=Value(None, Basis.MISSING, ask_["wall"]), own_wall=True,
                              type_question=ask_["wall"]))
        if not r.accepted or r.id != i:
            raise SystemExit(f"wall {i} is not held as it was: {r}")
    return m, ask_


def sides(a: dict, h: Host, at: float) -> list[str | None]:
    """The room held on each side of the wall at a place along it."""
    p, (s, e) = point_on(h, at), h.axis
    n, t = g.length(h.axis), g.distance_to_line(h.face_a[0], h.face_b) / 2
    v = (-(e[1] - s[1]) / n, (e[0] - s[0]) / n)
    out = []
    for way in (1, -1):
        spots = [(p[0] + v[0] * way * (t + d), p[1] + v[1] * way * (t + d)) for d in BESIDE_M]
        out.append(next((i for q in spots for i, r in a["rooms"].items() if g.point_in(q, [[tuple(x["from"]) for x in lp] for lp in r["loops"]])), None))
    return out


def main(config: Path, run: Path, sheets: Path, new: Path, model: str, saved: bool) -> None:
    cfg, more = json.loads(config.read_text()), json.loads(sheets.read_text())
    a, found = [json.loads((run / f"{n}.json").read_text()) for n in ("answers", "found")]
    scale, st = found["scale"], cfg["storey"]
    k = scale / 1000
    page = read_door_sheet(Path(cfg["plan"]))
    hosts = {i: Host(i, *(tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))) for i, w in a["walls"].items()}
    places = {f"K{n}": c for n, c in enumerate(candidates(list(hosts.values()), swings(page.lines(scale)), page.ink(scale)), 1)}
    beside = {i: sides(a, hosts[c.wall], c.middle) for i, c in places.items()}
    outside = [i for i, c in places.items() if a["walls"][c.wall]["external"] and None in beside[i]]      # nothing held on one side: not an inside door
    asked = [i for i in places if i not in outside]
    new.mkdir(parents=True, exist_ok=True)

    def down(p):
        return p[0] / k, -p[1] / k
    if not saved:
        shutil.rmtree(new / "pictures5", ignore_errors=True)
        (new / "pictures5").mkdir()
        lines = [([*around(*[[down(p) for p in w[f]] for f in ("face_a", "face_b")]), down(w["face_a"][0])],
                  (0.9, 0.4, 0) if w["how_found"] == "traced" else (0.6, 0, 0.6)) for w in a["walls"].values()]
        spots, listed = [], []
        for i in asked:
            c, h = places[i], hosts[places[i].wall]
            p, q = point_on(h, c.start), point_on(h, c.end)
            lines.append(([down(p), down(q)], (0.9, 0, 0)))
            (x0, y0), (x1, y1) = down(p), down(q)
            n = math.dist((x0, y0), (x1, y1))
            side = -1 if c.curves and g.cross(g.sub(q, p), g.sub(c.curves[0].curve[len(c.curves[0].curve) // 2], p)) > 0 else 1
            off = side * 3.5                                  # on the side the leaf does not open to, clear of the wall
            spots.append((((x0 + x1) / 2 - (y1 - y0) / n * off - 1.5, (y0 + y1) / 2 + (x1 - x0) / n * off + 1), i))
            listed.append(f"- {i}: from {units(p, k)} to {units(q, k)}")
        tiles(Path(cfg["plan"]), cfg["plan_box_mm"], [], new / "pictures5", "plan", lines, places=spots)
        got = ask(new, (PROMPTS / "doors.v1.md").read_text() + "\n".join(listed), model, "words")["K"]
    said = json.loads((new / "words.json").read_text())["K"]
    if set(said) != set(asked) or any(x["what"] not in WHAT for x in said.values()):
        raise SystemExit("the answer is refused: ids missing or unknown, or a word outside the set")

    # the tags: on this sheet first, then on the others that line up with it
    rows: dict = {}
    for f in more["schedules"]:
        s = read_door_sheet(Path(f))
        rows |= read_schedule(s.words, s.rules).rows
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    tags = [Tag(t.mark, (t.at[0] * k, -t.at[1] * k), own=True) for t in tags_on(page.words, rows) if x0 <= t.at[0] <= x1 and y0 <= t.at[1] <= y1]
    here = {t.mark for t in tags}
    fits, not_carried = [], []

    def labels(words, by):
        return [(t, ((b[0] + b[2]) / 2 * by, -(b[1] + b[3]) / 2 * by)) for t, b in words]
    for f in more["plans"]:
        s, by = read_door_sheet(Path(f)), scale_of(read_vectors(Path(f), 0).texts)[0]
        on = [t for t in tags_on(s.words, rows) if t.mark not in here]
        if by is None:
            fits.append({"ok": False, "why": "its scale is not printed", "tags": len(on)})
            not_carried += [t.mark for t in on]
            continue
        got = fit(labels(page.words, k), [x for h in hosts.values() for x in (h.face_a, h.face_b)], labels(s.words, by / 1000), s.lines(by))
        fits.append({**vars(got), "tags": len(on)})
        if not got.ok:
            not_carried += [t.mark for t in on]
            continue
        for t in on:
            p = (t.at[0] * by / 1000 - got.shift[0], -t.at[1] * by / 1000 - got.shift[1])
            if not any(o.mark == t.mark and math.dist(o.at, p) < 0.3 for o in tags):       # two halves of a floor both print it
                tags.append(Tag(t.mark, p))
    stands = {i: point_on(hosts[c.wall], c.middle) for i, c in places.items() if i in outside or said[i]["what"] not in ("not a door", "opening with no door")}
    given = give_tags(tags, stands, {i: c.swept for i, c in places.items()})

    m, q = held_again(a, st)
    names = {i: tuple(r["names"]) for i, r in a["rooms"].items()}
    src = Source(cfg["plan_number"], 1, f"place from the plan, scaled at 1:{scale}; size from the door schedule by its tag")
    doors, not_held = [], []
    for i in asked:
        c, what = places[i], said[i]["what"]
        if what not in DOORS and what != "opening with no door":
            continue
        doubts, h, n = [], hosts[c.wall], g.length(hosts[c.wall].axis)
        kind, (leaf, leaves) = ("door", DOORS[what]) if what in DOORS else ("opening", ("not said", 0))
        mark = given.given.get(i) if kind == "door" else None
        second = mark is not None and mark not in here
        if what == "cannot tell":
            doubts.append("the drawing does not show clearly what stands here")
        if kind == "door" and leaves and c.leaves and leaves != c.leaves:
            doubts.append(f"the AI says {leaf}, the curves show {c.leaves}")
        if not c.broken:
            doubts.append("the wall is drawn right through")
        if kind == "door" and not c.leaves and mark is None:
            doubts.append("no swing is drawn and no tag stands by it")
        start, end = c.hole or (c.start, c.end)
        width, height, size = Value(end - start, Basis.SCALED), Value(None, Basis.MISSING, q["head"]), None
        s = agree = None
        if mark is not None:
            row = rows[mark]
            agree = rooms_agree(row.rooms, tuple(Named(names.get(r, ())) for r in beside[i]))
            if agree == "disagree" or (agree == "cannot be read" and second):
                doubts.append(f"the schedule's rooms for tag {mark} and the plan's {agree}")
            s = printed_size(row, 2 if leaf == "pair" or (leaf == "not said" and c.leaves == 2) else 1, c.end - c.start if c.leaves else None)
            doubts += s.doubts
        elif kind == "door":
            doubts.append(given.doubts.get(i, "no tag stands by it" if rows else "no size is printed for it"))
        # a doubt makes its door's printed size an assumed one, so no count by size takes it for sure
        ids = [m.ask(d, st, (i, c.wall)).id for d in doubts]

        def printed(v, ids=ids):
            return Value(v, Basis.ASSUMED, ids[0]) if ids else Value(v, Basis.SCHEDULE)
        if s and s.leaf_w is not None:
            size = LeafSize(printed(s.leaf_w), printed(s.leaf_h) if s.leaf_h is not None else Value(None, Basis.MISSING, q["head"]))
        if s and s.hole_w is not None:
            width = printed(s.hole_w)
        if s and s.hole_h is not None:
            height = printed(s.hole_h)
        elif size is not None:
            height = hole_height_from_leaf(size.height, q["frame"])

        def offered(width, height, size, leaf=leaf, kind=kind, mark=mark, middle=(start + end) / 2, n=n, c=c, s=s):
            at = middle - width.number / 2
            fit_in = max(0.0, min(n - width.number, at))
            return OpeningIn(wall=c.wall, kind=kind, offset=Value(fit_in if abs(fit_in - at) <= SHIFT_M else at, Basis.SCALED), sill=Value(0.0, Basis.ASSUMED, q["sill"]),
                             width=width, height=height, source=src, mark=mark, leaf=leaf, leaf_size=size, fire=rows[mark].fire if mark else "not said",
                             status_question=q["status"])
        r = m.add_opening(offered(width, height, size))
        if not r.accepted and size is not None:               # the printed size does not go into this wall: the door is there, its size is a question
            doubts.append(f"its printed size does not fit: {r.message}")
            m.ask(doubts[-1], st, (i, c.wall))
            size, width, height = None, Value(end - start, Basis.SCALED), Value(None, Basis.MISSING, q["head"])
            r = m.add_opening(offered(width, height, size))
        row = {"id": i, "wall": c.wall, "at": point_on(h, c.middle), "kind": kind, "what": what, "how": c.how, "curves": c.leaves, "leaf": leaf, "mark": mark,
               "drawn_m": c.end - c.start, "second_sheet": second, "rooms_agree": agree, "sides": beside[i], "doubts": doubts}
        if r.accepted:
            o = m.openings[r.id]
            doors.append({**row, "opening": r.id, "hole_w": [o.width.number, o.width.basis.value], "hole_h": [o.height.number, o.height.basis.value],
                          "leaf_w": [o.leaf_size.width.number, o.leaf_size.width.basis.value] if o.leaf_size else None})
        else:
            m.ask(f"a door found but not held: {r.message}", st, (i, c.wall))
            not_held.append({**row, "rule": r.rule, "message": r.message})
    net = {}
    for w in dict.fromkeys(d["wall"] for d in doors):
        n = qty.wall_areas(m, w).net
        net[w] = [{"m2": v.number, "basis": v.basis.value, "question": m.questions[v.question].cause if v.question else None} for v in n]
    unplaced = [*given.no_door, *not_carried]
    for t in unplaced:
        m.ask(f"tag {t} is on a plan and no door was found by it", st, (t,))
    by_size = [vars(t) | {"sources": len(t.sources), "measured_widths": [v.number for v in t.measured_widths]} for t in qty.inside_doors_by_size(m)]
    out = {"doors": doors, "not_held": not_held, "outside": [{"id": i, "wall": places[i].wall, "at": point_on(hosts[places[i].wall], places[i].middle)} for i in outside],
           "said": {i: x["what"] for i, x in said.items()}, "places": {i: {"wall": c.wall, "at": point_on(hosts[c.wall], c.middle), "how": c.how, "leaves": c.leaves, "broken": c.broken} for i, c in places.items()},
           "fits": fits, "tags": len(tags), "schedule_rows": len(rows), "tags_with_no_door": unplaced, "net_areas": net, "by_size": by_size,
           "questions": len(m.questions), "ai_calls": 1}
    (new / "doors.json").write_text(json.dumps(out, indent=1))
    clean = [d for d in doors if d["kind"] == "door" and not d["doubts"]]
    print(f"{len(places)} places, {len(outside)} outside; held {len(doors)}, sure {len(clean)}, not held {len(not_held)}; tags {len(tags)}, no door {len(unplaced)}; "
          f"fits {[(f['ok'], round(f.get('share', 0), 2)) for f in fits]}; questions {len(m.questions)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for n in ("config", "run", "sheets", "out"):
        ap.add_argument(n, type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--saved", action="store_true")
    z = ap.parse_args()
    main(z.config, z.run, z.sheets, z.out, z.model, z.saved)
