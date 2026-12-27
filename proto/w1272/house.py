"""Scratch (W1.272): the first list of a whole house from its saved readings; its checks printed; the list saved for the workbook and the marked plans.

    python proto/w1272/house.py HOUSE.json OUT_DIR [ANSWERS.json]       # the one command: list, checks, marked plans, workbook

ANSWERS.json: {"3": {"answer": "apart", "date": "2026-12-27"}}: the question's number, one of its choices or "unknown", the date. Never who.

HOUSE.json (outside git): {"job", "sheet", "page", "storeys": [{"name", "plan", "box_mm", "scale", "readings": [[answers.json, doors.json], [..]],
"by_eye": [what a look at other sheets adds]}], "asks": [the questions to the estimator], "seen": [doubts from a look at the marked plans],
"notes": [what a person must know of this one house, printed on the first sheet]}.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import Basis, Source
from bim.bimmodel.floor_check import floor_check
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held, needs, nrm
from bim.joblist import lines as li
from bim.joblist.compare import changed, compare, pair_rooms

NO_SCALING = re.compile(r"(do not scale|not to be scaled|no dimensions (are|is) to be scaled)", re.IGNORECASE)


def shown(i: str) -> str:
    """An id as a person reads it. The sheet's own window tags are W1, W2 ...: our walls must not look like them."""
    return re.sub(r"^([WROH])(\d+)$", lambda x: {"W": "wall ", "R": "room ", "O": "door ", "H": "hole "}[x[1]] + x[2], i)


def reading(house: dict, n: int, seen: bool = True) -> list[held.Reading]:
    """The start of the chain: settings in the shape of `proto/w1232` (plan, box, scale, readings a storey) to readings. A front door that finds
    the sheets, boxes, storeys and scale itself (W1.274) can feed it."""
    out = []
    for s in house["storeys"]:
        text = " ".join(pymupdf.open(s["plan"])[house["page"] - 1].get_text().split())
        out.append(held.Reading(s["name"], *(json.loads(Path(f).read_text()) for f in s["readings"][n]), s["scale"], house["sheet"], house["page"],
                                no_scaling=bool(NO_SCALING.search(text)), seen=tuple(_eye(x) for x in s.get("by_eye", ())) if seen else ()))
    return out


def _ref(x):
    return x if isinstance(x, str) else tuple(x)


def _eye(x: dict):
    """One thing read by eye: {"kind", its sizes, "sheet", "page", "how"}."""
    source = Source(x["sheet"], x["page"], f"read by eye: {x['how']}")
    if x["kind"] == "level":
        return eye.Level(x["number"], source)
    if x["kind"] == "ceiling":
        return eye.Ceiling(tuple(map(_ref, x["rooms"])), x["word"], source)
    if x["kind"] == "hole":
        return eye.Hole(_ref(x["room"]), tuple(x["sides"]), source, tuple(x["corner"]) if "corner" in x else None, tuple(map(_ref, x["below"])))
    return eye.Bay(_ref(x["room"]), tuple(x["at"]), x["opening"], x["front"], x["out"], source)


def questions(house: dict, answers: dict) -> tuple[ak.Ask, ...]:
    def refs(x, k):
        return tuple((st, _ref(r)) for st, r in x.get(k, ()))
    return ak.answered([ak.Ask(x["number"], x["kind"], x["text"], x["says"], x["meanwhile"], refs(x, "rooms"), refs(x, "units"),
                               tuple(x["corner"]) if "corner" in x else None, x.get("along", "y")) for x in house.get("asks", ())], answers)


def flood(walls, piers, bridge: float = 0.15, cell: float = 0.02) -> float:
    """The area no path from outside can reach, m2, walls and all inside the ring, with gaps up to `bridge` taken as shut. Knows nothing of the rooms."""
    import numpy as np

    from bim.bimmodel.regions import body_of
    shapes = [body_of(w) for w in walls] + [[tuple(p) for p in x["corners"]] for x in piers]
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


def made(house: dict, asks, seen: bool = True):
    """The list, start to end: both readings held, their lines, compared, and what a look at the marked plans found: a question, never a number.
    Nothing changes a line after this."""
    both = [held.hold(reading(house, n, seen), asks) for n in (0, 1)]
    a, b = (x.model for x in both)
    lines, rows, extra = compare(li.lines(a, asks), li.lines(b, asks), pair_rooms(a, b))
    for x in house.get("seen", ()):
        lines = li.doubted(lines, lambda y, x=x: ("", x["cause"]) if y.storey == x["storey"] and y.what != li.TOTAL and y.item in x["items"] and set(x["elements"]) & set(y.elements) else None)
    return both, (lines, rows, extra)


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
        see = sorted({number[c] for c in t["questions"]})
        out.append(f"The total itself is a question: see line {t['n']} of the Quantities sheet" + (f", question{'s' if len(see) > 1 else ''} {', '.join(map(str, see))}" if see else "") + ".")
    return " ".join([*out, *(f"Not in it: {x['what'].lower()}, {x['quantity']:.1f} {t['unit']}." for x in rooms if x["apart"])])


def main(path: Path, out: Path, answers: Path | None = None) -> None:
    house = json.loads(path.read_text())
    told = {k: v["answer"] for k, v in json.loads(answers.read_text()).items()} if answers else {}
    asks, open_asks = questions(house, told), questions(house, {})
    both, (lines, rows, extra) = made(house, asks)
    a = both[0].model
    changes = []
    for name, (was, (old, *_)) in (("read by eye from the other sheets", made(house, open_asks, False)), ("your answers", made(house, open_asks))):
        if name == "your answers" and not any(x.said for x in asks):
            continue
        now = made(house, open_asks) if name != "your answers" else (both, (lines, rows, extra))
        for x, y in changed(old, now[1][0], pair_rooms(was[0].model, now[0][0].model)):
            z = y or x
            changes.append({"by": name, "storey": z.storey, "item": z.item, "what": z.what, "before": said(x), "after": said(y), "number": None if not x or not y else [x.quantity, y.quantity]})
    storeys = [s["name"] for s in house["storeys"]]
    missing = needs.not_measured(lines, storeys) + needs.left_out(a, asks)
    fault = []

    def check(name: str, ok: bool, said: str = "") -> None:
        print(("ok    " if ok else "MISSED"), name, said)
        if not ok:
            fault.append(name)
    print("refused by the validator:", [x.refused for x in both])
    known = {*a.walls, *a.rooms, *a.openings, *a.holes}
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
    doors = {i for i, o in a.openings.items() if o.kind == "door"}
    check("every door held is counted once", set(counted) == doors and set(counted.values()) <= {1}, f"{len(doors)} doors")
    marks = Counter(o.mark for o in a.openings.values() if o.mark)
    check("no door tag twice", max(marks.values(), default=1) == 1, f"{sorted(marks)}")
    roomed = {x.room for x in lines if x.item == li.FLOOR and x.room}
    asked = {e for q in a.questions.values() if q.cause in (held.STAIR, held.SCRAP, held.ALL_HOLE) for e in q.elements}
    check("every room held is a line or a question", set(a.rooms) == roomed | (asked & set(a.rooms)), f"{len(roomed)} lines, {len(asked & set(a.rooms))} asked only")
    walls = {e for x in lines if x.item in (li.INSIDE_WALL, li.OUTSIDE_WALL) for e in x.elements}
    check("every wall held is in a length", walls == set(a.walls), str(sorted(set(a.walls) - walls)))
    check("each need is a line or not measured", all(any(x.item == n.met_by and x.storey == s for x in lines) or any(
        z.name == n.name and z.storey in (None, s) for z in missing) for n in needs.NEEDS for s in storeys), f"{len(needs.NEEDS)} needs, {len(missing)} not measured")
    for s in house["storeys"]:
        piers = json.loads(Path(s["readings"][0][0]).read_text())["piers"]
        rooms = sum(r.outline_area for r in a.rooms.values() if r.storey == s["name"])
        inner = [w for w in a.walls.values() if w.storey == s["name"]]
        whole = flood(inner, piers)
        c = floor_check(a, s["name"], piers=[_pier(p) for p in piers])
        if c.space_checked:
            gap = c.space - c.rooms - c.bodies
            check(f"{s['name']}: rooms and walls fill the inside area", abs(gap) <= 0.02 * c.space, f"inside {c.space:.2f}, rooms {c.rooms:.2f}, walls and boxings {c.bodies:.2f}, gap {gap:.2f} m2")
        solid = _solid(inner, piers)
        print(f"      {s['name']}, by a flood from outside: inside {whole:.2f}, rooms {rooms:.2f}, inside walls and boxings {solid:.2f}, gap {whole - rooms - solid:.2f} m2"
              + ("" if c.space_checked else f" (no ring to check against: {c.why_not})"))
    bad = [r for r in rows if not r.agrees]
    print(f"two readings: {len(rows)} lines, {len(rows) - len(bad)} within 2%, {len(bad)} not; only in the second: {[(x.storey, x.item, x.what, round(x.quantity, 2)) for x in extra]}")
    for r in rows:
        print("     ", "  " if r.agrees else "<>", r.line.storey, "|", r.line.item, "|", r.line.what, "|", round(r.line.quantity, 2), "|", round(r.other.quantity, 2) if r.other else None)
    texts = {x.text for x in asks}
    causes: dict[str, dict] = {}
    for q in a.questions.values():
        if q.cause in texts:
            continue
        x = causes.setdefault(q.cause, {"cause": q.cause, "storeys": [], "elements": [], "lines": [], "by": "our code"})
        x["storeys"] += [q.storey] if q.storey not in x["storeys"] else []
        x["elements"] += [e for e in q.elements if e in known]
    for x in house.get("seen", ()):
        causes[x["cause"]] = {"cause": x["cause"], "storeys": [x["storey"]], "elements": x["elements"], "lines": [], "by": "a look at the marked plan"}
    for n, x in enumerate(lines, 1):
        for c in x.questions:
            q = causes.setdefault(c, {"cause": c, "storeys": [], "elements": [], "lines": [], "by": "our code"})
            q["lines"].append(n)
            if c not in {z.cause for z in a.questions.values()} and x.what != li.TOTAL and q["by"] == "our code":      # raised here, not in the BIM model: say where
                q["storeys"] += [x.storey] if x.storey not in q["storeys"] else []
                q["elements"] += [e for e in ((x.room,) if x.room else x.elements) if e not in q["elements"]]
    for x in extra:
        c = f"The second reading found this and the first did not: {x.storey}, {x.item.lower()}, {x.what}, {x.quantity:.2f} {x.unit}. Is it there?"
        causes[c] = {"cause": c, "storeys": [x.storey], "elements": [], "lines": [], "by": "our code"}
    open_lines = made(house, open_asks)
    to = {v: k for k, v in pair_rooms(open_lines[0][0].model, a).items()}
    waited = {k: x.waits for k, x in li.keyed(open_lines[1][0], lambda r: to.get(r, f"before {r}")).items()}
    waiting = [waited.get(x.key, ()) for x in lines]          # what each line would wait for with no answer: the lines an answer touches
    for x in asks:
        n = sum(x.number in y for y in waiting) if x.said else 0
        if n:
            changes.append({"by": "your answers", "storey": "", "item": f"Question {x.number}: {x.said[0].lower() + x.said[1:]}", "what": f"{n} lines waited for it", "before": "waiting", "after": "no longer waiting", "number": None})
    out.mkdir(parents=True, exist_ok=True)
    (out / "list.json").write_text(json.dumps({
        "job": house["job"], "sheet": house["sheet"], "notes": house.get("notes", []),
        "lines": [{"n": n, "storey": x.storey, "item": x.item, "what": x.what, "quantity": x.quantity, "unit": x.unit, "status": status(x), "waits": x.waits, "apart": x.apart, "basis": x.basis.value, "elements": x.elements,
                   "how": x.how, "sources": _sheets(x.sources), "questions": x.questions, "nrm1": nrm.section(x)} for n, x in enumerate(lines, 1)],
        "asks": [{"number": x.number, "text": x.text, "says": dict(x.says), "meanwhile": x.says[x.meanwhile], "answer": x.answer, "said": x.said,
                  "date": json.loads(answers.read_text())[str(x.number)].get("date") if answers and str(x.number) in told else None,
                  "elements": [e for q in a.questions.values() if q.cause == x.text for e in q.elements if e in known],
                  "lines": [n for n, (y, z) in enumerate(zip(lines, waiting, strict=True), 1) if x.number in y.waits or x.number in z]} for x in asks],
        "changes": changes, "questions": list(causes.values()), "not_measured": [vars(x) for x in missing],
        "rooms": {i: {"storey": r.storey, "name": li.called(a, r), "loops": r.points, "listed": li.is_listed(r), "clear": i in roomed and next(
            status(x) in ("readings agree", "said by the estimator") for x in lines if x.item == li.FLOOR and x.room == i), "eye": any(status(x) == "read by eye" for x in lines if x.item == li.FLOOR and x.room == i)} for i, r in a.rooms.items()},
        "walls": {i: {"storey": w.storey, "external": w.external, "start": w.start, "end": w.end, "faces": [w.face_a, w.face_b]} for i, w in a.walls.items()},
        "holes": {i: {"storey": x.storey, "outline": x.outline} for i, x in a.holes.items()},
        "doors": {i: {"storey": o.storey, "mark": o.mark, "at": _at(a, o), "clear": not any(c.startswith("Please check") for c in li._asked(a, i))} for i, o in a.openings.items()},
        "missed_marks": fault}, indent=1))
    for x in changes:
        print("      changed by", x["by"], "|", x["storey"], "|", x["item"], "|", x["what"], "|", x["before"], "->", x["after"])
    print("missed:", fault or "none", "| our questions", len(causes), "| to the estimator", len(asks))


def _sheets(sources) -> list[str]:
    """The sheets a line rests on; one read by eye says so, and what was read."""
    return sorted({f"{s.drawing}, page {s.page}" + (f" ({s.how})" if s.how.startswith("read by eye") else "") for s in sources})


def _at(m, o):
    w = m.walls[o.wall]
    t = (o.offset.number + (o.width.number or 0.0) / 2) / w.length
    return [p + (q - p) * t for p, q in zip(w.start, w.end, strict=True)]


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
    from proto.w1272 import marked, workbook
    main(*map(Path, sys.argv[1:4]))
    marked.main(Path(sys.argv[1]), Path(sys.argv[2]))
    workbook.main(Path(sys.argv[2]))
