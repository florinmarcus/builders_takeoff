"""Scratch (W1.272): the first list of a whole house from its saved readings; its checks printed; the list saved for the workbook and the marked plans.

    python proto/w1272/house.py HOUSE.json OUT_DIR [ANSWERS.json]       # the one command: list, checks, marked plans, workbook, draft take-off

ANSWERS.json: {"answers": [{"question", "spots": {place: choice}, "seconds", "date"}, ..]}, in the order they were given, as the page of questions saves it;
a choice may be "unknown". Never who.
"m2" may stand beside "spots" (W1.498): {place: how many m2 have no floor, or {room: m2} where the place is of several rooms}.
The first shape, {"3": {"answer": "apart", "date": "2026-12-27"}}, still reads.

HOUSE.json (outside git): {"job", "sheet", "page", "storeys": [{"name", "plan", "box_mm", "scale", "readings": [[answers.json, doors.json, openings.json], [..]],
"stairs": [stairs.json, one a reading; left out where the stairs step did not run],
"by_eye": [what a look at other sheets adds], "sheet", "page"}], "asks": [the questions to the estimator], "seen": [doubts from a look at the marked plans],
"notes": [what a person must know of this one house, printed on the first sheet]}.
"sheet" and "page" stand on a storey when it has its own (W1.294); a storey with none has the house's. A house needs none of its own when every storey has one.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import Basis, Source, quantities
from bim.bimmodel.floor_check import floor_check
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held, needs, nrm, old_walls
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist import stairs
from bim.joblist.compare import changed, only_second, pair_rooms
from bim.joblist.doubts import KINDS, ONE_BY_ONE, Doubt, as_data
from bim.joblist.floor_said import FloorAnswer
from bim.joblist.height_said import DoorSaid, HeightSaid
from bim.joblist.height_said import seen as seen_height
from bim.joblist.wall_types import TypesSaid
from bim.reader.not_supported import NotSupported
from bim.reader.not_supported import check as supported
from bim.run import far_off

SCALING = "scaling"                       # a question older HOUSE.json files hold about a "do not scale" note: no longer asked (ADR 0134)


def shown(i: str, kind: str = "door") -> str:
    """An id as a person reads it. `kind`: what an opening is; an open way is shown as a door. The sheet's own window tags are W1, W2 ...: our walls must not look like them."""
    return re.sub(r"^([WROH])(\d+)$", lambda x: {"W": "wall ", "R": "room ", "O": "window " if kind == "window" else "door ", "H": "hole "}[x[1]] + x[2], i)


def sheet(house: dict, s: dict) -> tuple[str, int]:
    """The sheet and page a storey is read from: its own, else the house's."""
    return tuple(s[k] if k in s else house[k] for k in ("sheet", "page"))


def plan_page(house: dict, s: dict) -> pymupdf.Page:
    return pymupdf.open(s["plan"])[sheet(house, s)[1] - 1]


def reading(house: dict, n: int, seen: bool = True) -> list[held.Reading]:
    """The start of the chain: settings in the shape of `proto/w1232` (plan, box, scale, readings a storey) to readings. A front door that finds
    the sheets, boxes, storeys and scale itself (W1.274) can feed it."""
    out = []
    for s in house["storeys"]:
        answers, doors = (json.loads(Path(f).read_text(encoding="utf-8")) for f in s["readings"][n][:2])
        found = next((r[2] for r in (s["readings"][n], *s["readings"]) if len(r) > 2), None)      # one look at the openings, given to both readings (W1.389)
        out.append(held.Reading(s["name"], answers, doors, s["scale"], *sheet(house, s), openings=json.loads(Path(found).read_text(encoding="utf-8")) if found else None,
                                stairs=stairs.seen(json.loads(Path(s["stairs"][n]).read_text(encoding="utf-8"))) if "stairs" in s else None,
                                seen=(*(map(_eye, s.get("by_eye", ())) if seen else ()), *height_of(s.get("height_said"), *sheet(house, s))), floor_said=tuple(FloorAnswer(**x) for x in s.get("floor_said", ())),
                                old=old_walls.read(json.loads(Path(s["old_walls"]).read_text(encoding="utf-8"))) if "old_walls" in s else None,
                                types=types_of(s.get("types_said"))))
    return out


def types_of(said: dict | None) -> TypesSaid | None:
    """The types a person gave the inside walls, as a file holds them."""
    return TypesSaid(said["when"], tuple((name, made, tuple(walls)) for name, made, walls in said["types"])) if said else None


def height_of(said: dict | None, number: str, page: int) -> tuple[eye.Height, ...]:
    """The height a person gave, as a file holds it, for the list."""
    if not said:
        return ()
    door = DoorSaid(**said["door"]) if said.get("door") else None
    return seen_height(HeightSaid(**{**said, "rooms": tuple((tuple(at), n) for at, n in said["rooms"]), "door": door}), number, page)


def _ref(x):
    return x if isinstance(x, str) else tuple(x)


def _eye(x: dict):
    """One thing read by eye: {"kind", its sizes, "sheet", "page", "how"}."""
    source = Source(x["sheet"], x["page"], f"read by eye: {x['how']}")
    if x["kind"] == "level":
        return eye.Level(x["number"], source)
    if x["kind"] == "ceiling":
        return eye.Ceiling(tuple(map(_ref, x["rooms"])), x["word"], source)
    if x["kind"] == "height":                                 # "of": "ceiling" (of "rooms", or of the whole storey) or "walls"; "how": the printed words
        return eye.Height(x["number"], source, tuple(map(_ref, x.get("rooms", ()))), {"ceiling": False, "walls": True}[x["of"]], tuple(map(_ref, x.get("printed", ()))))
    if x["kind"] == "hole":
        return eye.Hole(_ref(x["room"]), tuple(x["sides"]), source, tuple(x["corner"]) if "corner" in x else None, tuple(map(_ref, x["below"])))
    return eye.Bay(_ref(x["room"]), tuple(x["at"]), x["opening"], x["front"], x["out"], source)


def questions(house: dict, answers: dict) -> tuple[ak.Ask, ...]:
    def refs(x, k):
        return tuple((st, _ref(r)) for st, r in x.get(k, ()))
    return ak.answered([ak.Ask(x["number"], x["kind"], x["text"], x["says"], x["meanwhile"], refs(x, "rooms"), refs(x, "units"),
                               tuple(x["corner"]) if "corner" in x else None, x.get("along", "y")) for x in house.get("asks", ()) if x["kind"] != SCALING], answers)


def flood(walls, piers, bridge: float = 0.15, cell: float = 0.02) -> float | None:
    """The area no path from outside can reach, m2, walls and all inside the ring, with gaps up to `bridge` taken as shut. Knows nothing of the rooms.
    None: they span too much ground to lay a grid over (W1.554)."""
    import numpy as np

    from bim.bimmodel.regions import body_of
    shapes = [body_of(w) for w in walls] + [[tuple(p) for p in x["corners"]] for x in piers]
    if far_off.ground(shapes) > far_off.MOST_M2:
        return None
    xs, ys = [p[0] for s in shapes for p in s], [p[1] for s in shapes for p in s]
    x = np.arange(min(xs) - 1, max(xs) + 1, cell) + cell / 2
    y = np.arange(min(ys) - 1, max(ys) + 1, cell) + cell / 2
    xx, yy = np.meshgrid(x, y)

    def inside(shape):
        c = np.zeros(xx.shape, bool)
        for (x0, y0), (x1, y1) in zip(shape, shape[1:] + shape[:1], strict=True):
            if y0 != y1:
                c ^= ((yy < y0) != (yy < y1)) & (xx < (x1 - x0) * (yy - y0) / (y1 - y0) + x0)
        return c
    solid = np.zeros(xx.shape, bool)
    outer = np.zeros(xx.shape, bool)
    for s, w in zip(shapes, [*walls, *[None] * len(piers)], strict=True):
        here = inside(s)
        solid |= here
        if w is not None and w.external:
            outer |= here
    n = round(bridge / 2 / cell)

    def grown(a, by):
        for _ in range(by):
            b = a.copy()
            b[1:] |= a[:-1]
            b[:-1] |= a[1:]
            b[:, 1:] |= a[:, :-1]
            b[:, :-1] |= a[:, 1:]
            a = b
        return a
    shut = grown(solid, n)
    out = np.zeros(xx.shape, bool)
    out[0] = out[-1] = True
    out[:, 0] = out[:, -1] = True
    while True:                                               # spread along whole runs each way until nothing moves
        before = out.sum()
        for axis in (0, 1):
            for flip in (False, True):
                a = np.flip(out, axis) if flip else out
                b = np.flip(shut, axis) if flip else shut
                a, b = (a.T, b.T) if axis == 1 else (a, b)
                run = a[0].copy()
                for i in range(a.shape[0]):
                    run = (run | a[i]) & ~b[i]
                    a[i] |= run
        if out.sum() == before:
            break
    out = grown(out, n) & ~solid                              # back to the walls' real faces
    return float((~out & ~outer).sum()) * cell * cell


def _flooded(whole: float | None, rooms: float, solid: float) -> str:
    if whole is None:
        return "not looked at: its walls span too much ground"
    return f"inside {whole:.2f}, rooms {rooms:.2f}, inside walls and boxings {solid:.2f}, gap {whole - rooms - solid:.2f} m2"


def pair(house: dict, seen: bool = True) -> list[list[held.Reading]]:
    return [reading(house, n, seen) for n in (0, 1)]


def looks(house: dict) -> tuple[an.Seen, ...]:
    """What a look at the marked plans found: a question, never a number. `choices`: [key, words, the walls that come off]. HOUSE.json names elements as the
    marked plans with no answers do; from here on they go by the reading's own ids, which no other run changes."""
    if not house.get("seen"):
        return ()
    own = an.own_ids(held.hold(reading(house, 0), questions(house, {})))

    def ref(x, ids) -> tuple[str, ...]:
        if lost := [i for i in ids if own.get(i, ("",))[0] != x["storey"]]:
            raise ValueError(f"seen, {x['cause']!r}: {x['storey']} has no {', '.join(lost)}")
        return tuple(dict.fromkeys(own[i][1] for i in ids))
    return tuple(an.Seen(x["storey"], x["cause"], tuple(x["items"]), ref(x, x["elements"]), tuple(
        qs.Choice(k, words, qs.LESS if less else qs.KEPT, less=ref(x, less)) for k, words, less in x.get("choices", ()))) for x in house["seen"])


def given(path: Path | None, house: dict | None = None) -> tuple[list[an.Answer], dict[str, str]]:
    """The answers in the order they came, and each one's date. The first shape, {"3": {"answer", "date"}}, still reads. One about a "do not scale" note is
    said and left out: we always measure, whatever it was."""
    got = json.loads(path.read_text(encoding="utf-8")) if path else {}
    rows = got["answers"] if "answers" in got else [{"question": an.ASK + k, "spots": {an.ASK + k: v["answer"]}, **v} for k, v in got.items()]
    old = {"scale", *(f"{an.ASK}{x['number']}" for x in (house or {}).get("asks", ()) if x["kind"] == SCALING)}
    for x in (x for x in rows if x["question"] in old):
        print(f"not needed any more: the answer to {x['question']!r}, about a 'do not scale' note")
    rows = [x for x in rows if x["question"] not in old]
    dates = {x["question"]: x.get("date") for x in rows}
    return [an.Answer(x["question"], x["spots"], x.get("seconds"), x.get("m2", {})) for x in rows], dates


def said(x: li.Line | None) -> str:
    if x is None:
        return "no line"
    return f"{x.quantity:.2f} {x.unit}, {status(x)}" + (", listed apart" if x.apart else "")


def status(x: li.Line) -> str:
    """What stands against the line, apart from the answers it waits for."""
    return {Basis.ASSUMED: "question", Basis.BY_EYE: "read by eye", Basis.SAID: "said by the estimator"}.get(x.basis, "readings agree")


def total_in_words(lines: list[dict], item: str, number: dict[str, int]) -> str | None:
    """The house's total of an item, for the first sheet: how much of it is in doubt, and whether the total is a question, also by itself.
    `lines`: as `list.json` holds them; `number`: each question's number on the Questions sheet. None: there is no such total."""
    t = next((x for x in lines if (x["storey"], x["item"], x["what"]) == (li.HOUSE, item, li.TOTAL)), None)
    if t is None:
        return None
    rooms = [x for x in lines if x["item"] == item and x["what"] != li.TOTAL]
    part = {k: sum(x["quantity"] for x in rooms if x["status"] == k and not x["apart"]) for k in ("question", "read by eye")}
    out = [f"{item}, whole house: {t['quantity']:.1f} {t['unit']}.", f"Of it {part['question']:.1f} {t['unit']} is a question and {part['read by eye']:.1f} {t['unit']} rests on something read by eye."]
    if t["status"] == "question":
        see = sorted({number[c] for c in t["asked"]})
        out.append(f"The total itself is a question: see line {t['n']} of the Quantities sheet" + (f", question{'s' if len(see) > 1 else ''} {', '.join(map(str, see))}" if see else "") + ".")
    return " ".join([*out, *(f"Not in it: {x['what'].lower()}, {x['quantity']:.1f} {t['unit']}." for x in rooms if x["apart"])])


def _around(a) -> dict:
    """Of each storey whose outside walls close, the way round as its length has it, and where those walls show in the rooms: wall, from, to (W1.551)."""
    return {st: dict(zip(("outside", "inside"), way, strict=True)) for st in a.storeys if (way := quantities.way_round(a, st))}


def main(path: Path, out: Path, answers: Path | None = None) -> dr.Draft:
    """The list and its checks, saved; and the draft take-off made from it."""
    house = json.loads(path.read_text(encoding="utf-8"))
    try:                                                      # W1.312: one storey we do not support means no list, never a short one
        for s in house["storeys"]:
            supported(s["plan"], sheet(house, s)[1] - 1, s["box_mm"])
    except NotSupported as e:
        raise SystemExit(f"Stopped, no list made. {e}") from e
    scales: dict[tuple, dict[str, None]] = {}                 # what a person must know of a sheet's scale (W1.310): once, with its storeys
    for s, f in ((x, Path(r[0]).with_name("found.json")) for x in house["storeys"] for r in x["readings"]):
        got = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"scale": s["scale"], "scale_how": "from HOUSE.json; the reading keeps none to check it by"}
        if not (got["scale"] and s["scale"]):
            raise SystemExit(f"Stopped, no list made. {s['name']}: nobody knows the scale of its drawing ({got['scale_how']}), so nothing on it can be measured.")
        if got["scale"] != s["scale"]:
            raise SystemExit(f"Stopped, no list made. {s['name']}: HOUSE.json says 1:{s['scale']:g}, the reading was measured at 1:{got['scale']:g} ({got['scale_how']}). Which one is it?")
        if "; " in got["scale_how"]:
            scales.setdefault((*sheet(house, s), got["scale_how"]), {})[s["name"]] = None
    told, dates = given(answers, house)
    open_asks, read, looked = questions(house, {}), pair(house), looks(house)
    first, steps = an.play(read, open_asks, looked, told)
    now = steps[-1].work if steps else first
    asks, both, (lines, rows, extra) = now.asks, now.both, (_by_old_plan(now), now.rows, now.extra)
    a = both[0].model
    changes = []
    for name, was, after in (("read by eye from the other sheets", an.work(pair(house, False), open_asks, looked), first), ("your answers", first, now)):
        for x, y in changed(was.lines, after.lines, pair_rooms(was.both[0].model, after.both[0].model)) if was is not after else ():
            z = y or x
            changes.append({"by": name, "storey": z.storey, "item": z.item, "what": z.what, "before": said(x), "after": said(y), "number": None if not x or not y else [x.quantity, y.quantity]})
    storeys = [s["name"] for s in house["storeys"]]
    missing = needs.not_measured(lines, storeys, looked=both[0].looked) + needs.left_out(both[0])
    fault = []

    def check(name: str, ok: bool, said: str = "") -> None:
        print(("ok    " if ok else "MISSED"), name, said)
        if not ok:
            fault.append(name)
    print("refused by the validator:", [x.refused for x in both])
    known = {*a.walls, *a.rooms, *a.openings, *a.lone_doors, *a.holes}
    check("every line has an element id held", all(x.elements and set(x.elements) <= known for x in lines), f"{len(lines)} lines")
    check("every line has a source", all(x.sources for x in lines))
    check("no number without a basis", all(isinstance(x.basis, Basis) and x.basis is not Basis.MISSING for x in lines))
    check("every line that is not clear says why", all(x.clear or x.questions or x.waits or x.basis is Basis.BY_EYE for x in lines),
          f"apart from what waits: {dict(Counter(status(x) for x in lines))}; waiting for an answer: {sum(bool(x.waits) for x in lines)}")
    check("every total is as good as its worst line", li.with_totals(lines) == lines)
    check("what was read by eye names another sheet and is never clear", all("read by eye" in s.how for x in (*a.walls.values(), *a.rooms.values()) if getattr(x, "basis", None) is Basis.BY_EYE for s in [x.source])
          and not any(x.clear for x in lines if x.basis is Basis.BY_EYE))
    check("an answer is on its question in the BIM model", all(any(q.cause == x.text and q.answer == x.said for q in a.questions.values()) for x in asks if x.said), f"{sum(bool(x.said) for x in asks)} answered of {len(asks)}")
    counted = Counter(e for x in lines if x.item in (li.INSIDE_DOOR, li.OUTSIDE_DOOR) for e in x.elements)
    doors = {i for i, o in a.openings.items() if o.kind == "door"} | set(a.lone_doors)
    check("every door held is counted once", set(counted) == doors and set(counted.values()) <= {1}, f"{len(doors)} doors")
    seen = Counter(e for x in lines if x.item == li.WINDOW for e in x.elements)
    check("every window held is counted once", set(seen) == {i for i, o in a.openings.items() if o.kind == "window"} and set(seen.values()) <= {1}, f"{len(seen)} windows")
    marks = Counter(o.mark for o in (*(o for o in a.openings.values() if o.kind == "door"), *a.lone_doors.values()) if o.mark)
    check("no door tag twice", max(marks.values(), default=1) == 1, f"{sorted(marks)}")
    roomed = {x.room for x in lines if x.item == li.FLOOR and x.room}
    asked = {e for d in both[0].doubts if d.kind in ("stair", "scrap", "all_hole") for e in d.about}
    check("every room held is a line or a question", set(a.rooms) == roomed | (asked & set(a.rooms)), f"{len(roomed)} lines, {len(asked & set(a.rooms))} asked only")
    taken = {i for x in looked for c in x.choices if now.said.get(x.place) == c.key for i in now.held(x.storey, c.less)}
    walls = {e for x in lines if x.item in (li.INSIDE_WALL, li.OUTSIDE_WALL) for e in x.elements}
    check("every wall held is in a length", walls == set(a.walls) - taken, str(sorted(set(a.walls) - walls)))
    check("each need is a line or not measured", all(any(x.item == n.met_by and x.storey == s for x in lines) or any(
        z.name == n.name and z.storey in (None, s) for z in missing) for n in needs.NEEDS for s in storeys), f"{len(needs.NEEDS)} needs, {len(missing)} not measured")
    for s in house["storeys"]:
        piers = json.loads(Path(s["readings"][0][0]).read_text(encoding="utf-8"))["piers"]
        rooms = sum(r.outline_area for r in a.rooms.values() if r.storey == s["name"])
        inner = [w for w in a.walls.values() if w.storey == s["name"]]
        whole = flood(inner, piers)
        c = floor_check(a, s["name"], piers=[_pier(p) for p in piers])
        if c.space_checked:
            gap = c.space - c.rooms - c.bodies
            check(f"{s['name']}: rooms and walls fill the inside area", abs(gap) <= held.FILL * c.space, f"inside {c.space:.2f}, rooms {c.rooms:.2f}, walls and boxings {c.bodies:.2f}, gap {gap:.2f} m2")
        solid = _solid(inner, piers)
        print(f"      {s['name']}, by a flood from outside: {_flooded(whole, rooms, solid)}" + ("" if c.space_checked else f" (no ring to check against: {c.why_not})"))
    bad = [r for r in rows if not r.agrees]
    print(f"two readings: {len(rows)} lines, {len(rows) - len(bad)} within 2%, {len(bad)} not; only in the second: {[(x.storey, x.item, x.what, round(x.quantity, 2)) for x in extra]}")
    for r in rows:
        print("     ", "  " if r.agrees else "<>", r.line.storey, "|", r.line.item, "|", r.line.what, "|", round(r.line.quantity, 2), "|", round(r.other.quantity, 2) if r.other else None)
    causes = [{"id": q.id, "cause": q.text, "who": q.who, "storeys": list(dict.fromkeys(s.storey for s in q.spots)), "elements": [e for e in dict.fromkeys(e for s in q.spots for e in s.about[0]) if e in known],
               "lines": q.lines, "places": len(q.spots), "spots": [s.place for s in q.spots], "says": list(dict.fromkeys(s.text for s in q.spots)), "answers": [s.answer for s in q.spots],
               "warnings": [f"{KINDS[q.id].warns} {s.text}" for s in q.spots if KINDS[q.id].warns and not s.settled]} for q in now.questions if not q.id.startswith(an.ASK)]
    asked_on = {n: [q["id"] for q in causes if n in q["lines"]] for n in range(1, len(lines) + 1)}
    causes += [{"id": only_second(x), "cause": only_second(x), "who": "plan", "storeys": [x.storey], "elements": [], "lines": [], "places": 1, "spots": [only_second(x)], "says": [], "answers": [""], "warnings": []}
               for x in extra if x.item not in ONE_BY_ONE and not any(only_second(x) in q["says"] for q in causes)]
    check("every question on a line is on the questions page", all(asked_on[n] for n, x in enumerate(lines, 1) if x.questions))
    to = {v: k for k, v in pair_rooms(first.both[0].model, a).items()}
    waited = {k: x.waits for k, x in li.keyed(first.lines, lambda r: to.get(r, f"before {r}")).items()}
    waiting = [waited.get(x.key, ()) for x in lines]          # what each line would wait for with no answer: the lines an answer touches
    for x in asks:
        n = sum(x.number in y for y in waiting) if x.said else 0
        if n:
            changes.append({"by": "your answers", "storey": "", "item": f"Question {x.number}: {x.said[0].lower() + x.said[1:]}", "what": f"{n} lines waited for it", "before": "waiting", "after": "no longer waiting", "number": None})
    unsure = {e for x in lines if x.item in (li.INSIDE_DOOR, li.OUTSIDE_DOOR, li.WINDOW) and status(x) == "question" for e in x.elements} | {e for d in both[0].doubts if d.moves(li.PERIMETER) for e in d.about}
    out.mkdir(parents=True, exist_ok=True)
    (out / "list.json").write_text(json.dumps({
        "job": house["job"], "sheet": ", ".join(dict.fromkeys(sheet(house, s)[0] for s in house["storeys"])), "notes": [*house.get("notes", []), *(f"{x}, page {page} ({', '.join(on)}), scale {how}" for (x, page, how), on in scales.items())],
        "lines": [{"n": n, "storey": x.storey, "item": x.item, "what": x.what, "quantity": x.quantity, "unit": x.unit, "status": status(x), "waits": x.waits, "apart": x.apart, "basis": x.basis.value, "elements": x.elements,
                   "how": x.how, "sources": _sheets(x.sources), "questions": x.questions, "asked": asked_on[n], "nrm1": nrm.section(x), **_of_it(x)} for n, x in enumerate(lines, 1)],
        "asks": [{"number": x.number, "text": x.text, "says": dict(x.says), "meanwhile": x.says[x.meanwhile], "answer": x.answer, "said": x.said,
                  "date": dates.get(f"{an.ASK}{x.number}"),
                  "elements": [e for q in a.questions.values() if q.cause == x.text for e in q.elements if e in known],
                  "lines": [n for n, (y, z) in enumerate(zip(lines, waiting, strict=True), 1) if x.number in y.waits or x.number in z]} for x in asks],
        "changes": changes, "questions": causes, "steps": [_step(x) for x in steps], "stops": [_stop(x) for x in an.replay(first, steps)] if steps else [], "not_measured": [vars(x) for x in missing],
        "rooms": {i: {"storey": r.storey, "name": li.called(both[0], r), "loops": r.points, "listed": li.is_listed(r), "clear": i in roomed and next(
            status(x) in ("readings agree", "said by the estimator") for x in lines if x.item == li.FLOOR and x.room == i), "eye": any(status(x) == "read by eye" for x in lines if x.item == li.FLOOR and x.room == i)} for i, r in a.rooms.items()},
        "walls": {i: {"storey": w.storey, "external": w.external, "start": w.start, "end": w.end, "faces": [w.face_a, w.face_b]} for i, w in a.walls.items()},
        "around": _around(a), "holes": {i: {"storey": x.storey, "outline": x.outline} for i, x in a.holes.items()},
        "doors": {i: {"storey": o.storey, "kind": o.kind, "mark": o.mark, "at": pl.middle(a, o), "clear": i not in unsure} for i, o in a.openings.items()}
        | {i: {"storey": o.storey, "kind": "door", "mark": o.mark, "at": o.middle, "clear": False} for i, o in a.lone_doors.items()},
        "doubts": as_data(_every(both[0], lines)), "missed_marks": fault}, indent=1), encoding="utf-8")
    for x in changes:
        print("      changed by", x["by"], "|", x["storey"], "|", x["item"], "|", x["what"], "|", x["before"], "->", x["after"])
    print("missed:", fault or "none", "| questions to ask now:", len(now.open), "in", sum(len(q.spots) for q in now.open), "places")
    for n, q in enumerate(now.open, 1):
        print(f"      {n}. {q.id} ({q.who}), {len(q.spots)} places, {len(q.lines)} lines: {q.text}")
    for x in an.replay(first, steps) if steps else ():
        print("      stopped after", x.after, "|", x)
    second = [Doubt("only_second", x.storey, only_second(x)) for x in extra if any(q["id"] == only_second(x) for q in causes)]      # on no line, so said of the whole job
    return dr.draft(lines, missing, (*both[0].doubts, *second))


def _by_old_plan(w: an.Work) -> list[li.Line]:
    return old_walls.on_lines(w.lines, {st: (w.both[0].model, old) for st, old in w.both[0].old.items()})


def _of_it(x: li.Line) -> dict:
    """Of a length of walls with an old plan: how much of it stands, is new, is not clear (W1.529). No other line has a word of it."""
    return {"of_it": {"stands": x.of_it.stands, "new": x.of_it.new, "not clear": x.of_it.unclear}} if x.of_it else {}


def _step(x: an.Step) -> dict:
    return {"question": x.answer.question, "asked": x.asked, "chosen": x.chosen, "answers": dict(x.answer.spots), "m2": dict(x.answer.m2),
            "seconds": x.answer.seconds, "changes": [
        {"storey": (y or z).storey, "item": (y or z).item, "what": (y or z).what, "before": _waits(y), "after": _waits(z)} for y, z in x.changes]}


def _waits(x: li.Line | None) -> str:
    return said(x) + (", waits for an answer" if x and x.waits else "")


def _stop(x: an.Stop) -> dict:
    return {"after": x.after, "lines": x.lines, "clear": x.clear, "same": x.same, "bands": x.bands, "missing": x.missing,
            "worst": {"line": f"{x.worst[0].storey}, {x.worst[0].item.lower()}, {x.worst[0].what}", "then": x.worst[1], "all": x.worst[2], "unit": x.worst[0].unit} if x.worst else None}


def _every(h: held.Held, lines) -> list[Doubt]:
    """Each doubt once: those held, and those that only a line has, as where two readings differ."""
    return list(dict.fromkeys((*h.doubts, *(d for x in lines for d in (*x.doubts, *x.own)))))


def _sheets(sources) -> list[str]:
    """The sheets a line rests on; one read by eye says so, and what was read."""
    return sorted({f"{s.drawing}, page {s.page}" + (f" ({s.how})" if s.how.startswith("read by eye") else "") for s in sources})


def _pier(p):
    from bim.bimmodel.regions import Pier
    return Pier(p["id"], tuple(tuple(c) for c in p["corners"]))


def _solid(walls, piers) -> float:
    """What inside walls and boxings cover, m2, where no outside wall covers it too."""
    from bim.bimmodel import geometry as g
    from bim.bimmodel.regions import body_of
    outer = [[body_of(w)] for w in walls if w.external]
    inner = [[body_of(w)] for w in walls if not w.external] + [[[tuple(c) for c in p["corners"]]] for p in piers]
    return g.area_where([*outer, *inner], lambda s: any(s[len(outer):]) and not any(s[:len(outer)]))[0]


if __name__ == "__main__":
    from bim.draft import workbook as take_off
    from proto.w1272 import marked, workbook
    drafted = main(*map(Path, sys.argv[1:4]))
    marked.main(Path(sys.argv[1]), Path(sys.argv[2]))
    workbook.main(Path(sys.argv[2]))
    saved = json.loads((Path(sys.argv[2]) / "list.json").read_text(encoding="utf-8"))
    print(take_off.write(drafted, saved["job"], Path(sys.argv[2]) / f"{saved['job']} draft take-off.xlsx", saved["notes"]))
