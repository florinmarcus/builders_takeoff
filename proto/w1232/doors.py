"""Scratch (W1.254): the inside doors of a floor. Code finds each place on a held wall where a door may stand; a fresh AI session says, by id,
what it is; code gives the wall, the place, the tag and the printed size, and offers it to the BIM model (design: bim-reader-job.md, "Inside doors").

    python proto/w1232/doors.py CONFIG.json RUN_DIR SHEETS.json OUT_DIR [--model opus] [--saved | --keep EARLIER_OUT_DIR]

Reads RUN_DIR after build.py's last run and changes nothing in it. SHEETS: {"schedules": [pdf ...], "plans": [pdf ...]}: the door schedules, and
other plans of the same floor that may print the tags. Then, where a tag stands by no door found, its place is asked about too, in a second question (W1.314).
Writes OUT_DIR: words.json and words_by_tag.json (the AI's answers), columns.json (what it says of a schedule's headings
code does not know, asked only where there is one; W1.316) and doors.json. `--saved`: the answers that are there already, no AI call; with no answer to
the second question its places are listed (`by_tag`), and nothing is held from them. `--keep`: an earlier run of the same reading; its answers stand for the places that have not changed, and the AI is asked about the others only.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from label import units

sys.path.insert(0, str(HERE))        # label.py put proto/w1228 ahead, and that folder has a build.py of its own
from find import around, tiles
from trace_walls import PROMPTS, ask, wrong

from bim.bimmodel import Basis, BimModel, OpeningIn, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.reader.job.door_by_tag import LAID, no_door_by, places_by_tag, printed_width
from bim.reader.job.door_offer import (
    DOORS,
    OPEN,
    WHAT,
    doubts,
    kind_and_leaf,
    offset,
    sizes,
)
from bim.reader.job.door_schedule import NAMES, read_pages, together
from bim.reader.job.door_sheet import read_door_sheet, read_door_sheets
from bim.reader.job.door_tags import (
    Named,
    Tag,
    at_no_door,
    give_tags,
    printed_size,
    rooms_agree,
    tags_on,
)
from bim.reader.job.doors import Host, candidates, elsewhere, point_on, swings
from bim.reader.job.sheet_fit import fit
from bim.reader.scale import scale_of
from bim.reader.sheet_vectors import read_vectors

SAME_M = 0.005                       # a place this near an earlier one is that place
FROM_TAG = "place taken from its tag, not measured; size from the door schedule by its tag"
BESIDE_M = (0.15, 0.3, 0.5)          # how far past the wall's face to look for the room there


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


def same_places(places: dict, hosts: dict, before: dict, said: dict) -> dict[str, dict]:
    """The earlier answer for each place that stands where it stood, found the same way."""
    out = {}
    for i, c in places.items():
        p = point_on(hosts[c.wall], c.middle)
        old = [n for n, x in before.items() if (x["wall"], x["how"], x["leaves"], x["broken"]) == (c.wall, c.how, c.leaves, c.broken) and math.dist(x["at"], p) < SAME_M]
        if len(old) == 1 and old[0] in said:
            out[i] = {"what": said[old[0]]}
    return out


COLUMNS = {**{v: k for k, v in NAMES.items()}, "neither": "", "cannot tell": ""}        # what the AI may say a column's sizes are of


def columns(schedules: dict[str, list], new: Path, model: str, saved: bool, keep: Path | None) -> tuple[dict[str, dict[str, str]], int]:
    """For each schedule, the kind of each heading code does not know and the AI does; and the calls it took. A saved answer stands for the same heading of
    the same file; `saved` with none there: nothing is said."""
    found = {}
    for name, pages in schedules.items():
        asked: dict[str, dict] = {}
        read_pages(pages, asked=asked)
        found |= {(name, heading): x for heading, x in asked.items()}
    ids = {f"C{n}": k for n, k in enumerate(found, 1)}
    old = (new if saved or not keep else keep) / "columns.json"
    had = {(x["schedule"], x["heading"]): x for x in json.loads(old.read_text())["C"].values()} if (saved or keep) and old.exists() else {}
    got = {i: had[k] for i, k in ids.items() if k in had}

    def refused(y: dict, of: list[str]) -> str | None:
        x = {i: v.get("what") for i, v in y.get("C", {}).items()}
        return wrong(x, of, set(COLUMNS)) or "; ".join(f"{i}: its heading does not name a {w}" for i, w in x.items() if COLUMNS[w] not in ("", found[ids[i]]["kind"])) or None
    fresh, calls = [i for i in ids if i not in got], 0
    if fresh and not saved:
        listed = [f"- {i}: heading \"{found[ids[i]]['heading']}\"; the other headings: {'; '.join(x for x in found[ids[i]]['beside'] if x)}; some cells: {' | '.join(found[ids[i]]['cells'][:4])}" for i in fresh]
        got |= ask(new, (PROMPTS / "door_columns.v1.md").read_text() + "\n".join(listed), model, "columns", lambda y: refused(y, fresh))["C"]
        calls = 1 + (new / "columns_refused.json").exists()
    if why := refused({"C": got}, list(got)):
        raise SystemExit(f"the answer on the headings is refused: {why}")
    if ids and not saved:
        (new / "columns.json").write_text(json.dumps({"C": {i: {**x, "schedule": ids[i][0], "heading": ids[i][1]} for i, x in got.items()}}, indent=1))
    return {name: {h: COLUMNS[got[i]["what"]] for i, (n, h) in ids.items() if n == name and i in got} for name in schedules}, calls


def noted(rows: dict, mark: str | None, all_: bool = False) -> dict:
    """What the schedule itself puts in doubt on this mark's row, saved apart: on many doors it is one question. `all_`: its other doubts too."""
    r = rows.get(mark)
    why = [x for x in ((r.unread if all_ else ""), *r.notes) if x] if r else []
    return {"by_schedule": why} if why else {}


def main(config: Path, run: Path, sheets: Path, new: Path, model: str, saved: bool, keep: Path | None = None) -> None:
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
    before = [json.loads((keep / "doors.json").read_text())[n] for n in ("places", "said")] if keep else None

    def answers(asked: list[str], name: str, prompt: str, pictures: str) -> tuple[dict, int, int]:
        """What the AI says of these places, saved, kept from an earlier run or asked now; how many calls it took, and of how many places."""
        kept = {i: x for i, x in same_places({i: places[i] for i in asked}, hosts, *before).items()} if before else {}
        fresh = [i for i in asked if i not in kept]
        calls = int(not saved and bool(fresh))
        if not saved and not fresh:
            (new / f"{name}.json").write_text(json.dumps({"K": kept}, indent=1))
        if calls:
            shutil.rmtree(new / pictures, ignore_errors=True)
            (new / pictures).mkdir()
            lines = [([*around(*[[down(p) for p in w[f]] for f in ("face_a", "face_b")]), down(w["face_a"][0])],
                      (0.9, 0.4, 0) if w["how_found"] == "traced" else (0.6, 0, 0.6)) for w in a["walls"].values()]
            spots, listed = [], []
            for i in fresh:
                c, h = places[i], hosts[places[i].wall]
                p, q = point_on(h, c.start), point_on(h, c.end)
                lines.append(([down(p), down(q)], (0.9, 0, 0)))
                (x0, y0), (x1, y1) = down(p), down(q)
                n = math.dist((x0, y0), (x1, y1))
                side = -1 if c.curves and g.cross(g.sub(q, p), g.sub(c.curves[0].curve[len(c.curves[0].curve) // 2], p)) > 0 else 1
                off = side * 3.5                              # on the side the leaf does not open to, clear of the wall
                spots.append((((x0 + x1) / 2 - (y1 - y0) / n * off - 1.5, (y0 + y1) / 2 + (x1 - x0) / n * off + 1), i))
                listed.append(f"- {i}: from {units(p, k)} to {units(q, k)}")
            tiles(Path(cfg["plan"]), cfg["plan_box_mm"], [], new / pictures, "plan", lines, places=spots)
            got = ask(new, (PROMPTS / prompt).read_text() + "\n".join(listed), model, name,
                      lambda y: wrong({i: x["what"] for i, x in y.get("K", {}).items()}, fresh, WHAT))["K"]
            calls += (new / f"{name}_refused.json").exists()
            (new / f"{name}.json").write_text(json.dumps({"K": {**kept, **got}}, indent=1))
        said = json.loads((new / f"{name}.json").read_text())["K"]
        if why := wrong({i: x["what"] for i, x in said.items()}, asked, WHAT):        # saved, or kept from an earlier run
            raise SystemExit(f"the answer is refused: {why}")
        return said, calls, len(fresh) if calls else 0
    said, calls, asked_now = answers(asked, "words", "doors.v1.md", "pictures5")

    # the tags: on this sheet first, then on the others that line up with it
    schedules = {f: [(s.words, s.rules) for s in read_door_sheets(Path(f))] for f in more["schedules"]}
    kinds, column_calls = columns({Path(f).name: x for f, x in schedules.items()}, new, model, saved, keep)
    calls += column_calls
    rows = together(r for f, x in schedules.items() for r in read_pages(x, kinds[Path(f).name]).values())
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
    stands = {i: point_on(hosts[c.wall], c.middle) for i, c in places.items() if i in outside or said[i]["what"] not in ("not a door", OPEN)}
    given = give_tags(tags, stands, {i: c.swept for i, c in places.items()})

    # a tag no door was found by: its place is asked about too, and it goes to no other door
    no_door = [c for i, c in places.items() if i in asked and said[i]["what"] == "not a door"]
    by_tag = {f"T{n}": x for n, x in enumerate(((t, c) for t, c in places_by_tag(
        no_door_by(tags, given, rows), {i: printed_width(r) for i, r in rows.items()}, list(hosts.values()), page.lines(scale), page.ink(scale),
        [c for c in places.values() if c not in no_door], no_door) if not (a["walls"][c.wall]["external"] and None in sides(a, hosts[c.wall], c.middle))), 1)}
    second = bool(by_tag) and (not saved or (new / "words_by_tag.json").exists())
    if second:
        places |= {i: c for i, (_, c) in by_tag.items()}
        more_said, more_calls, more_now = answers(list(by_tag), "words_by_tag", "doors.v2.md", "pictures6")
        said, calls, asked_now = said | more_said, calls + more_calls, asked_now + more_now
        beside |= {i: sides(a, hosts[c.wall], c.middle) for i, (_, c) in by_tag.items()}
        doors_of = {i: t.mark for i, (t, _) in by_tag.items() if said[i]["what"] in DOORS}
        times = Counter(doors_of.values())                    # one mark at two doors: neither is held, each tag stays a question
        given.given.update({i: mark for i, mark in doors_of.items() if times[mark] == 1})
        asked += [i for i, (_, c) in by_tag.items() if (i in given.given if i in doors_of else said[i]["what"] != OPEN or c.how == "frame")]       # a way laid at a tag has no width

    m, q = held_again(a, st)
    names = {i: tuple(r["names"]) for i, r in a["rooms"].items()}
    src = Source(cfg["plan_number"], 1, f"place from the plan, scaled at 1:{scale}; size from the door schedule by its tag")
    doors, not_held = [], []
    for i in asked:
        c, what = places[i], said[i]["what"]
        if what not in DOORS and what != OPEN:
            continue
        h, n = hosts[c.wall], g.length(hosts[c.wall].axis)
        kind, leaf, leaves = kind_and_leaf(what, c.leaves)
        mark = given.given.get(i) if kind == "door" else None
        other_sheet, laid, s, agree = mark is not None and mark not in here, c.how == "tag", None, None
        if mark is not None:
            agree = rooms_agree(rows[mark].rooms, tuple(Named(names.get(r, ())) for r in beside[i]))
            s = printed_size(rows[mark], leaves, *((c.end - c.start, None) if c.leaves else (None, None if laid else c.end - c.start)))
        why = [LAID] * laid + list(doubts(what, c.leaves, c.broken, mark, second_sheet=other_sheet, rooms=agree or "", size=s,
                          no_tag=given.doubts.get(i, "no tag stands by it" if rows else "")))
        ids = [m.ask(d, st, (i, c.wall)).id for d in why]
        start, end = c.hole or (c.start, c.end)

        def offered(s, ids=ids, laid=laid, c=c, n=n, kind=kind, leaf=leaf, mark=mark, start=start, end=end, how=s.how if s else ""):
            width, height, size = sizes(s, ids[0] if ids else None, None if laid else end - start, q["head"], q["frame"])
            return OpeningIn(wall=c.wall, kind=kind, offset=Value(offset(n, (start + end) / 2, width.number), *((Basis.ASSUMED, ids[0]) if laid else (Basis.SCALED,))), sill=Value(0.0, Basis.ASSUMED, q["sill"]),
                             width=width, height=height, source=replace(src, how="; ".join(x for x in (FROM_TAG if laid else src.how, how) if x)), mark=mark, leaf=leaf, leaf_size=size, fire=rows[mark].fire if mark else "not said",
                             status_question=q["status"])
        r = m.add_opening(offered(s))
        if not r.accepted and s is not None and not laid:     # the printed size does not go into this wall: the door is there, its size is a question
            why.append(f"its printed size does not fit: {r.message}")
            m.ask(why[-1], st, (i, c.wall))
            r = m.add_opening(offered(None))
        row = {"id": i, "wall": c.wall, "at": point_on(h, c.middle), "kind": kind, "what": what, "how": c.how, "curves": c.leaves, "leaf": leaf, "mark": mark,
               "drawn_m": None if laid else c.end - c.start, "second_sheet": other_sheet, "rooms_agree": agree, "settled": s.how if s else "", "sides": beside[i], "doubts": why, **noted(rows, mark, all_=True)}
        if r.accepted:
            o = m.openings[r.id]
            doors.append({**row, "opening": r.id, "hole_w": [o.width.number, o.width.basis.value], "hole_h": [o.height.number, o.height.basis.value],
                          "leaf_w": [o.leaf_size.width.number, o.leaf_size.width.basis.value] if o.leaf_size else None,
                          "leaf_h": [o.leaf_size.height.number, o.leaf_size.height.basis.value] if o.leaf_size else None, "fire": o.fire, "source": o.source.how})
        else:
            m.ask(f"a door found but not held: {r.message}", st, (i, c.wall))
            not_held.append({**row, "rule": r.rule, "message": r.message})
    no = {i for i in asked if said[i]["what"] == "not a door"}
    stand = [(point_on(hosts[c.wall], c.start), point_on(hosts[c.wall], c.end)) for i, c in places.items() if i not in no and (c.leaves or i in asked or i in given.given)]
    swung = [{"id": i, "at": p} for i in asked if i in no for p in elsewhere(places[i], hosts[places[i].wall], stand)]
    net = {}
    for w in dict.fromkeys(d["wall"] for d in doors):
        n = qty.wall_areas(m, w).net
        net[w] = [{"m2": v.number, "basis": v.basis.value, "question": m.questions[v.question].cause if v.question else None} for v in n]
    unplaced = [*(t for t in given.no_door if t not in given.given.values()), *not_carried]
    for t in unplaced:
        m.ask(f"tag {t} is on a plan and no door was found by it", st, (t,))
    by_size = [vars(t) | {"sources": len(t.sources), "measured_widths": [v.number for v in t.measured_widths]} for t in qty.inside_doors_by_size(m)]
    out = {"doors": doors, "not_held": not_held, "outside": [{"id": i, "wall": places[i].wall, "at": point_on(hosts[places[i].wall], places[i].middle), "mark": given.given.get(i),
                                                                "hole": [rows[given.given[i]].hole_w, rows[given.given[i]].hole_h] if i in given.given else None, **noted(rows, given.given.get(i))} for i in outside],
           "loose_tags": [{"mark": t.mark, "at": t.at, "hole": [rows[t.mark].hole_w, rows[t.mark].hole_h], "why": sorted(
               {w for w in given.doubts.values() if f" {t.mark} " in f" {w} "}), **noted(rows, t.mark)} for t in at_no_door(tags, {*(d["mark"] for d in (*doors, *not_held)), *(given.given.get(i) for i in outside)})],
           "loose_swings": swung, "said": {i: x["what"] for i, x in said.items()}, "places": {i: {"wall": c.wall, "at": point_on(hosts[c.wall], c.middle), "how": c.how, "leaves": c.leaves, "broken": c.broken} for i, c in places.items()},
           "fits": fits, "tags": len(tags), "schedule_rows": len(rows), "tags_with_no_door": unplaced, "net_areas": net, "by_size": by_size,
           "questions": len(m.questions), "ai_calls": calls, "asked_now": asked_now}
    if by_tag:
        out["by_tag"] = {i: {"mark": t.mark, "tag_at": t.at, "wall": c.wall, "at": point_on(hosts[c.wall], c.middle), "how": c.how, "wide_m": c.end - c.start, "asked": second} for i, (t, c) in by_tag.items()}
    (new / "doors.json").write_text(json.dumps(out, indent=1))
    clean = [d for d in doors if d["kind"] == "door" and not d["doubts"]]
    print(f"{len(places)} places, {len(outside)} outside; held {len(doors)}, sure {len(clean)}, not held {len(not_held)}; tags {len(tags)}, no door {len(unplaced)}; "
          f"fits {[(f['ok'], round(f.get('share', 0), 2)) for f in fits]}; questions {len(m.questions)}" + (f"; by a tag {len(by_tag)}, {sum(d['how'] in ('frame', 'tag') for d in doors)} held" if by_tag else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for n in ("config", "run", "sheets", "out"):
        ap.add_argument(n, type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--saved", action="store_true")
    ap.add_argument("--keep", type=Path)
    z = ap.parse_args()
    main(z.config, z.run, z.sheets, z.out, z.model, z.saved, z.keep)
