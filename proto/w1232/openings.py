"""Scratch (W1.318): the windows and outside doors of a floor. Code finds each stretch of a held outside wall from jamb to jamb, and each tag the plan prints; a
fresh AI session says, by id, what each is; code puts tag, place and printed size together and offers the opening to the BIM model (design: reader-windows.md,
"Windows and outside doors").

    python proto/w1232/openings.py CONFIG.json RUN_DIR SHEETS.json OUT_DIR [--model VERSION] [--saved]
    python proto/w1232/openings.py --storeys OUT_DIR OUT_DIR ...

Reads RUN_DIR after build.py's last run and changes nothing in it. SHEETS: {"schedules": [pdf ...], "found": what schedules.py wrote}, either or none. CONFIG may give "other_plans_mm":
the boxes of other plans on the same sheet, whose tags are not this floor's. Writes OUT_DIR: openings_said.json (the AI's
answer) and openings.json. `--saved`: the answer that is there already, no AI call. `--storeys`: once every floor is read, also when there is only one: a tag on
more than one floor's plan becomes a question on each, and the schedule's rows that stand on no plan read become one question of the job, by name.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from doors import held_again
from schedules import by_hand, sheets_of

from bim import faults
from bim.bimmodel import Basis, OpeningIn, Source, Value
from bim.bimmodel import geometry as g
from bim.faults import Refused
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, wrong
from bim.reader.floor.pictures import around, tiles, units
from bim.reader.job.door_offer import offset
from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.doors import Host, point_on
from bim.reader.job.opening_schedule import read_rows, settle, values
from bim.reader.job.opening_sheet import read_printed
from bim.reader.job.opening_tags import (
    OUT_M,
    Tag,
    apart,
    give,
    on_no_plan,
    on_two_storeys,
    status_of,
    status_words,
    tags_on,
)
from bim.reader.job.openings import TOGETHER_M, joined, places, strip, widths
from bim.reader.job.schedule_sheets import Picked, all_rows, pick

KINDS = {"window": "window", "outside door": "door", "garage door": "door", "open way": "opening"}       # what is held, and as what
ASKED = {"curtain wall": "a curtain wall: is it glazing in this wall, or a wall of its own?",
         "wall and opening": "an opening is drawn here and its ends are not found",
         "cannot tell": "the drawing does not show clearly what stands here"}
K_WORDS = {*KINDS, *ASKED, "inside door", "wall"}
OURS, ROOF = "window or outside door", "roof light"
T_WORDS = {OURS, "inside door", ROOF, "something else", "cannot tell"}


def look(cfg: dict, a: dict, new: Path, model: str, k: float, at: dict, hosts: dict, tags: dict[str, Tag]) -> int:
    """Asks the AI about every place and tag; writes openings_said.json; gives the calls it took."""
    def down(p):
        return p[0] / k, -p[1] / k
    shutil.rmtree(new / "pictures6", ignore_errors=True)
    (new / "pictures6").mkdir()
    walls = [([*around(*[[down(p) for p in a["walls"][i][f]] for f in ("face_a", "face_b")]), down(a["walls"][i]["face_a"][0])], (0.9, 0.4, 0)) for i in hosts]
    lines, spots, listed = [], [], []
    for n, (i, c) in enumerate(at.items()):
        h = hosts[c.wall]
        p, q = down(point_on(h, c.start + 0.03)), down(point_on(h, c.end - 0.03))
        far = math.dist(p, q)
        u = ((q[0] - p[0]) / far, (q[1] - p[1]) / far)
        lines += [([p, q], (0.9, 0, 0)), *(([(e[0] - u[1], e[1] + u[0]), (e[0] + u[1], e[1] - u[0])], (0.9, 0, 0)) for e in (p, q))]
        off = g.distance_to_line(h.face_a[0], h.face_b) / 2 / k + 2 + 3 * (n % 2)          # beside the wall, two in a row not on one another
        spots.append((((p[0] + q[0]) / 2 - u[1] * off - 1.5, (p[1] + q[1]) / 2 + u[0] * off + 1), i))
        listed.append(f"- {i}: from {units(point_on(h, c.start), k)} to {units(point_on(h, c.end), k)}")
    for i, t in tags.items():
        x, y = down(t.at)
        spots.append(((x + 3, y - 2), i))
        listed.append(f"- {i}: the code \"{t.mark}\" at {units(t.at, k)}")
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    far = [down(t.at) for t in tags.values()]
    box = [min([x0, *(p[0] - 5 for p in far)]), min([y0, *(p[1] - 5 for p in far)]), max([x1, *(p[0] + 5 for p in far)]), max([y1, *(p[1] + 5 for p in far)])]
    tiles(Path(cfg["plan"]), box, [], new / "pictures6", "plan", [*walls, *lines], places=spots)

    def refused(y: dict) -> str | None:
        return wrong({i: x.get("what") for i, x in y.get("K", {}).items()}, at, K_WORDS) or wrong({i: x.get("what") for i, x in y.get("T", {}).items()}, tags, T_WORDS)
    got = ask(new, (PROMPTS / "openings.v1.md").read_text(encoding="utf-8") + "\n".join(listed), model, "openings_said", refused, "openings.v1.md",
              shape={"K?": {"*": {"what?": str}}, "T?": {"*": {"what?": str}}})
    (new / "openings_said.json").write_text(json.dumps(got, indent=1), encoding="utf-8")
    return 1 + (new / "openings_said_refused.json").exists()


def main(config: Path, run: Path, sheets: Path, new: Path, model: str, saved: bool) -> None:
    cfg, more = json.loads(config.read_text(encoding="utf-8")), json.loads(sheets.read_text(encoding="utf-8"))
    a, found = [json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in ("answers", "found")]
    scale, st = found["scale"], cfg["storey"]
    k = scale / 1000
    plan = Path(cfg["plan"])
    hosts = {i: Host(i, *(tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))) for i, w in a["walls"].items() if w["external"]}
    drawn = read_door_sheet(plan).lines(scale)
    at = {f"K{n}": p for n, p in enumerate(places(list(hosts.values()), drawn), 1)}
    printed = read_printed(plan)
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    ends = [(p[0] / k, -p[1] / k) for h in hosts.values() for f in (h.face_a, h.face_b) for p in f] or [(x0, y0), (x1, y1)]
    others = cfg.get("other_plans_mm", [])

    def near(p):
        """On this plan: in its box, or no further out from its walls than a tag may stand."""
        far = OUT_M / k
        return (x0 <= p[0] <= x1 and y0 <= p[1] <= y1) or (min(e[0] for e in ends) - far <= p[0] <= max(e[0] for e in ends) + far
                and min(e[1] for e in ends) - far <= p[1] <= max(e[1] for e in ends) + far and not any(b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] for b in others))
    tags = {f"T{n}": Tag(t.mark, (t.at[0] * k, -t.at[1] * k)) for n, t in enumerate([t for t in tags_on(printed) if near(t.at)], 1)}
    listed = by_hand(more)                                   # none: the finder's list is given, and its rules hold
    sheets = sheets_of(more) if listed is None else []
    rows = all_rows(sheets) if listed is None else read_rows(p for x in listed.values() for p in x)

    def row_of(tag, wide):
        return pick(tag, sheets, wide, "outside" if wide else "") if listed is None else Picked(rows.get(tag))
    new.mkdir(parents=True, exist_ok=True)
    calls = 0 if saved else look(cfg, a, new, model, k, at, hosts, tags)
    said = json.loads((new / "openings_said.json").read_text(encoding="utf-8"))
    kinds, names = ({i: x["what"] for i, x in said[n].items()} for n in ("K", "T"))
    if why := wrong(kinds, at, K_WORDS) or wrong(names, tags, T_WORDS):
        raise Refused(f"the answer is refused: {why}")

    named = {i: tags[i] for i, w in names.items() if w in (OURS, "cannot tell")}
    made = joined({i: w for i, w in kinds.items() if w not in ("wall", "inside door")}, at)
    ours = {f"O{n}": x for n, x in enumerate(apart(made, at, named, hosts), 1)}
    stand = {i: p for i, (_, _, p) in ours.items()}
    given = give(named, stand, hosts)
    words = [(t, (x * k, -y * k)) for t, (x, y) in status_words(printed)]

    m, _ = held_again(a, st)
    q = {n: m.ask(c, st, (st,)).id for n, c in {"sill": "how high the openings start is not read", "height": "no height is printed for the openings of this storey"}.items()}
    src = Source(cfg["plan_number"], 1, f"place from the plan, scaled at 1:{scale}; size from the schedule by its tag")
    any_tag = bool(given.given or given.no_place)
    shared = []
    if ours and not rows:
        shared.append("no schedule prints the sizes of the windows and outside doors")
    if ours and not any_tag:
        shared.append("the plan prints no tag for any window or outside door")
    for c in shared:
        m.ask(c, st, tuple(ours))
    out, not_held = [], []
    for i, (what, ids, p) in ours.items():
        h, mark = hosts[p.wall], tags[given.given[i]].mark if i in given.given else None
        got = row_of(tags[given.given[i]].key, widths(p, h, drawn)) if mark else Picked(None)
        row = got.row
        why = [ASKED[what]] if what in ASKED else []
        if mark is None and any_tag:
            why.append(given.doubts.get(i, "no tag stands at it"))
        whose = [given.far[i]] if i in given.far else []                 # is the tag this opening's?
        if mark and names[given.given[i]] != OURS:
            whose.append(f"the AI cannot tell what {mark} names: is it this opening's tag?")
        why += whose
        spots = [point_on(h, (p.start + p.end) / 2), *([tags[given.given[i]].at] if mark else [])]
        state = [*dict.fromkeys(s for x in spots if (s := status_of(x, words))), *(row.status if row else ())]
        why += [f'the sheet says "{s}" of it: is it there, and is it new?' for s in state]
        size = settle(row, widths(p, h, drawn)) if row and not got.why else None
        if got.why:
            why.append(got.why)
        elif size:
            why += size.doubts
        elif mark and rows:
            why.append(f"tag {mark} is in no schedule")
        if strip(ids, at) > TOGETHER_M and not (size and size.sure and size.width is not None):         # one tag and a printed width that fits say it is one
            why.append("a strip narrower than 0.25 m parts it: is it one opening, or two beside each other?")
        if size and whose:                                      # whose tag it is is not sure, so neither is its size
            size = replace(size, sure=False)
        asked = [m.ask(w, st, (i, p.wall)).id for w in why]
        used = got.used if size and listed is None else ""
        line = {"id": i, "what": what, "wall": p.wall, "places": ids, "at": point_on(h, (p.start + p.end) / 2), "drawn_m": p.width, "mark": mark, "why": why, **({"picked": got.how} if got.how else {}), **({"size_of": used} if used else {}), **({"frame": got.frame} if size and got.frame else {})}
        if what in ASKED:
            not_held.append({**line, "message": "asked first"})
            continue

        def offered(size, h=h, p=p, what=what, mark=mark, asked=asked, got=got, used=used):
            wide, high = values(size, p.width, asked[-1] if asked else None, q["height"], q["height"])
            return OpeningIn(wall=p.wall, kind=KINDS[what], offset=Value(offset(g.length(h.axis), (p.start + p.end) / 2, wide.number), Basis.SCALED),
                             sill=Value(None, Basis.MISSING, q["sill"]), width=wide, height=high, source=replace(src, how="; ".join(x for x in (src.how, used if size else "", got.how) if x)), mark=mark)
        r = m.add_opening(offered(size))
        if not r.accepted and size and size.width is not None:           # the printed size does not go into this wall: the opening is there, its size is a question
            why.append(f"its printed size does not fit: {r.message}")
            m.ask(why[-1], st, (i, p.wall))
            r = m.add_opening(offered(None))
        if r.accepted:
            o = m.openings[r.id]
            out.append({**line, "opening": r.id, "kind": o.kind, "width": [o.width.number, o.width.basis.value], "height": [o.height.number, o.height.basis.value]})
        else:
            why.append(f"found but not held: {r.message}")
            m.ask(why[-1], st, (i, p.wall))
            not_held.append({**line, "message": r.message})
    loose: dict[str, dict] = {}
    beside: list[str] = []
    here = {tags[n].key for n in given.given.values()}
    untold: set[str] = set()
    for n, reason in given.no_place.items():
        t = tags[n]
        x, y = t.at[0] / k, -t.at[1] / k
        if names[n] != OURS:
            untold.add(t.mark)
            continue
        if not (x0 <= x <= x1 and y0 <= y <= y1):                        # a schedule, a note or a detail beside the plan: one question for them all
            beside.append(t.mark)
            continue
        why = [f"tag {t.mark}: {reason}"]
        m.ask(why[0], st, (n,))
        got = row_of(t.key, None)
        size = settle(got.row) if got.row and not got.why else None
        if got.why:
            why.append(got.why)
            m.ask(got.why, st, (n,))
        loose.setdefault(t.key, {"mark": t.mark, "at": t.at, "prints": [], "again": t.key in here, "why": why,
                                 "width": [size.width if size else None, "schedule" if size and size.sure else "assumed"], "height": [size.height if size else None, "schedule" if size and size.sure else "assumed"]})["prints"].append(t.at)
    if beside := sorted(set(beside)):
        shared.append("tags printed beside the plan stand at no opening of it: are they of this storey?")
        m.ask(shared[-1], st, tuple(beside))
    if untold:
        shared.append(f"the AI cannot tell what these codes name, and they stand at no opening found: {', '.join(sorted(untold))}. Is one a window or an outside door?")
        m.ask(shared[-1], st, tuple(sorted(untold)))
    roof = sorted({tags[n].key for n, w in names.items() if w == ROOF})
    seen = {*here, *loose, *roof, *(tags[n].key for n, w in names.items() if w == "inside door")}
    result = {"storey": st, "openings": out, "not_held": not_held, "loose_tags": list(loose.values()), "tags_beside_the_plan": beside, "roof_lights": roof, "storey_questions": shared,
              "tags_not_told": sorted(tags[n].mark for n, w in names.items() if w == "cannot tell"), "rows_seen_on_no_plan_here": sorted(rows[x].mark for x in set(rows) - seen), "marks_seen": sorted(seen),
              "second_prints": [{"mark": tags[n].mark, "at": tags[n].at, "of": i} for n, i in given.again.items()],
              "questions": len(m.questions), "places": len(at), "tags": len(tags), "ai_calls": calls}
    (new / "openings.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"{st}: {len(at)} places, {len(tags)} tags; held {len(out)}, asked and not held {len(not_held)}, tags at no opening {len(loose)}, roof lights {len(roof)}; "
          f"with a question of their own {sum(bool(x['why']) for x in (*out, *not_held))}")


def storeys(folders: list[Path]) -> None:
    """A tag on the plans of two storeys: a question on each opening that has it. A schedule row on none of the plans: one question of the job, by name.
    Written into each openings.json, once."""
    every = [json.loads((f / "openings.json").read_text(encoding="utf-8")) for f in folders]
    marks = {str(n): [x["mark"] for x in (*r["openings"], *r["not_held"], *r["loose_tags"]) if x["mark"]] for n, r in enumerate(every)}
    both = on_two_storeys(marks)
    none = on_no_plan([r["rows_seen_on_no_plan_here"] for r in every], [r["marks_seen"] for r in every])
    asked = [f"the schedule prints {', '.join(none)}, and no plan read ({', '.join(r['storey'] for r in every)}) shows an opening of that name: where does each stand, or is it left out?"] if none else []
    for f, r in zip(folders, every, strict=True):
        for x in (*r["openings"], *r["not_held"], *r["loose_tags"]):
            if x["mark"] and Tag(x["mark"], (0, 0)).key in both:
                why = f"tag {x['mark']} is on the plans of more than one storey: which is it?"
                if why not in x["why"]:
                    x["why"].append(why)
        (f / "openings.json").write_text(json.dumps({**r, "rows_on_no_plan": none, "job_questions": asked}, indent=1), encoding="utf-8")
    print(f"{len(both)} tags on more than one storey, {len(none)} rows of the schedule on no plan read")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--storeys"]:
        storeys([Path(x) for x in sys.argv[2:]])
        sys.exit()
    ap = argparse.ArgumentParser()
    for n in ("config", "run", "sheets", "out"):
        ap.add_argument(n, type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--saved", action="store_true")
    z = ap.parse_args()
    with faults.command():
        main(z.config, z.run, z.sheets, z.out, z.model, z.saved)
