"""Scratch (W1.272): the first list of a whole house from its saved readings; its checks printed; the list saved for the workbook and the marked plans.

    python proto/w1272/house.py HOUSE.json OUT_DIR

HOUSE.json (outside git): {"job", "sheet", "page", "storeys": [{"name", "plan", "box_mm", "scale", "readings": [[answers.json, doors.json], [..]]}]}.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import Basis
from bim.bimmodel.floor_check import floor_check
from bim.joblist import held, needs, nrm
from bim.joblist import lines as li
from bim.joblist.compare import DIFFER, compare, pair_rooms

NO_SCALING = re.compile(r"(do not scale|not to be scaled|no dimensions (are|is) to be scaled)", re.I)


def shown(i: str) -> str:
    """An id as a person reads it. The sheet's own window tags are W1, W2 ...: our walls must not look like them."""
    return re.sub(r"^([WRO])(\d+)$", lambda x: {"W": "wall ", "R": "room ", "O": "door "}[x[1]] + x[2], i)


def reading(house: dict, n: int) -> list[held.Reading]:
    out = []
    for s in house["storeys"]:
        text = " ".join(pymupdf.open(s["plan"])[house["page"] - 1].get_text().split())
        out.append(held.Reading(s["name"], *(json.loads(Path(f).read_text()) for f in s["readings"][n]), s["scale"], house["sheet"], house["page"],
                                no_scaling=bool(NO_SCALING.search(text))))
    return out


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


def main(path: Path, out: Path) -> None:
    house = json.loads(path.read_text())
    both = [held.hold(reading(house, n)) for n in (0, 1)]
    a, b = (x.model for x in both)
    one, two = li.lines(a), li.lines(b)
    pairs = pair_rooms(a, b)
    lines, rows, extra = compare(one, two, pairs)
    storeys = [s["name"] for s in house["storeys"]]
    missing = needs.not_measured(lines, storeys)
    fault = []

    def check(name: str, ok: bool, said: str = "") -> None:
        print(("ok    " if ok else "MISSED"), name, said)
        if not ok:
            fault.append(name)
    print("refused by the validator:", [x.refused for x in both])
    known = {*a.walls, *a.rooms, *a.openings}
    check("every line has an element id held", all(x.elements and set(x.elements) <= known for x in lines), f"{len(lines)} lines")
    check("every line has a source", all(x.sources for x in lines))
    check("no number without a basis", all(isinstance(x.basis, Basis) and x.basis is not Basis.MISSING for x in lines))
    check("every line that is not sure has a question", all(x.sure or x.questions for x in lines), f"sure {sum(x.sure for x in lines)}, question {sum(not x.sure for x in lines)}")
    counted = Counter(e for x in lines if x.item in (li.INSIDE_DOOR, li.OUTSIDE_DOOR) for e in x.elements)
    doors = {i for i, o in a.openings.items() if o.kind == "door"}
    check("every door held is counted once", set(counted) == doors and set(counted.values()) == {1}, f"{len(doors)} doors")
    marks = Counter(o.mark for o in a.openings.values())
    check("no door tag twice", max(marks.values()) == 1, f"{sorted(k or '-' for k in marks)}")
    roomed = {x.room for x in lines if x.item == li.FLOOR and x.room}
    asked = {e for q in a.questions.values() if q.cause in (held.STAIR, held.SCRAP) for e in q.elements}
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
    causes: dict[str, dict] = {}
    for q in a.questions.values():
        x = causes.setdefault(q.cause, {"cause": q.cause, "storeys": [], "elements": [], "lines": []})
        x["storeys"] += [q.storey] if q.storey not in x["storeys"] else []
        x["elements"] += [e for e in q.elements if e in known]
    for n, x in enumerate(lines, 1):
        for c in x.questions:
            q = causes.setdefault(c, {"cause": c, "storeys": [], "elements": [], "lines": []})
            q["lines"].append(n)
            if c == DIFFER and x.what != li.TOTAL:            # raised here, not in the BIM model: say where
                q["storeys"] += [x.storey] if x.storey not in q["storeys"] else []
                q["elements"] += [e for e in ((x.room,) if x.room else x.elements) if e not in q["elements"]]
    for x in extra:
        causes[f"The second reading found this and the first did not: {x.storey}, {x.item.lower()}, {x.what}, {x.quantity:.2f} {x.unit}. Is it there?"] = {
            "cause": f"The second reading found this and the first did not: {x.storey}, {x.item.lower()}, {x.what}, {x.quantity:.2f} {x.unit}. Is it there?",
            "storeys": [x.storey], "elements": [], "lines": []}
    for x in causes.values():
        x["by"] = "our code"
    for x in house.get("seen", ()):                           # what a look at the marked plans found: questions only, never a number
        on = [n for n, y in enumerate(lines, 1) if y.storey == x["storey"] and y.item in x["items"] and (y.room in x["elements"] or set(x["elements"]) & set(y.elements) and y.room is None)]
        q = causes.setdefault(x["cause"], {"cause": x["cause"], "storeys": [], "elements": [], "lines": [], "by": "a look at the marked plan"})
        for k, v in (("storeys", [x["storey"]]), ("elements", x["elements"]), ("lines", on)):
            q[k] += v
        for n in on:
            lines[n - 1] = replace(lines[n - 1], basis=Basis.ASSUMED, questions=(*lines[n - 1].questions, x["cause"]))
    lines = li.totals_again(lines)
    out.mkdir(parents=True, exist_ok=True)
    (out / "list.json").write_text(json.dumps({
        "job": house["job"], "sheet": house["sheet"],
        "lines": [{"n": n, "storey": x.storey, "item": x.item, "what": x.what, "quantity": x.quantity, "unit": x.unit, "sure": x.sure, "basis": x.basis.value, "elements": x.elements,
                   "how": x.how, "sources": sorted({f"{s.drawing}, page {s.page}" for s in x.sources}), "questions": x.questions, "nrm1": nrm.section(x)} for n, x in enumerate(lines, 1)],
        "questions": list(causes.values()), "not_measured": [vars(x) for x in missing],
        "rooms": {i: {"storey": r.storey, "name": li.called(a, r), "loops": r.points, "listed": li.is_listed(r), "sure": i in roomed and next(
            x.sure for x in lines if x.item == li.FLOOR and x.room == i)} for i, r in a.rooms.items()},
        "walls": {i: {"storey": w.storey, "external": w.external, "start": w.start, "end": w.end, "faces": [w.face_a, w.face_b]} for i, w in a.walls.items()},
        "doors": {i: {"storey": o.storey, "mark": o.mark, "at": _at(a, o), "sure": not any(c.startswith("Please check") for c in li._asked(a, i))} for i, o in a.openings.items()},
        "missed_marks": fault}, indent=1))
    print("missed:", fault or "none", "| questions", len(causes))


def _at(m, o):
    w = m.walls[o.wall]
    t = (o.offset.number + o.width.number / 2) / w.length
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
    main(Path(sys.argv[1]), Path(sys.argv[2]))
