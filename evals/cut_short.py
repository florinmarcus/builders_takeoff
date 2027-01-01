"""A count, no product code (W1.564, issue 593): where an outside wall with both its faces drawn is not held, which step of the reading lost it, and what does that cost?
It takes the places that a person looked at (`evals/single_lines.py`), reads the walls of each floor again from the saved answers, with no AI, and asks of each place
what the reading had there. Design: architecture/design/evals.md, "Why a wall is not held there".

    uv run --group bim python -m evals.cut_short FOLDER P-036=RUN ...

FOLDER: of the count whose say.json is filled in. RUN: the run of that house, its list made by the code of today. What is printed holds ids, floors, rules and counts: no
size, no name, no place. Nothing is written."""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from evals.replay import saved_floors, slug
from evals.single_lines import ROUND, all_answered, far

if TYPE_CHECKING:
    from bim.bimmodel.elements import Line, Pt
    from bim.reader.floor.walls import FloorBuild, WallsRead

WHICH = "wall with both faces drawn"
NEAR_M = 0.30                             # what stands this near to a place is at it (a guess, for a count)
SAME_M = 0.15                             # an end of a wall held that stands this near to the place is the one the person saw
SHORT_M = 0.10                            # a wall that reached this much further before a step was cut short by it
NEVER, MEETS, GONE = "never offered: no finder and no trace has a wall there", "it meets another outside wall now", "no outside wall ends there now"
CLOSED, NO_READING = "the floor closes now", "not looked: no reading of it stands in the run"


@dataclass(frozen=True)
class Place:
    """Where a person said that such a wall stands: a loose end (`E1`, one point) or a drawn line (`L1`, its two ends)."""
    id: str
    at: tuple[Pt, ...]


def places(rows: Sequence[dict], says: dict[str, str]) -> dict[tuple[str, int], list[Place]]:
    all_answered(rows, says)
    out: dict[tuple[str, int], list[Place]] = {}
    for r in rows:
        its = [*(Place(f["id"], (tuple(f["a"]), tuple(f["b"]))) for gap in r["gaps"] for f in gap), *(Place(i, (tuple(p),)) for i, p in r["alone"])]
        if its := [x for x in its if says.get(x.id) == WHICH]:
            out[r["house"], r["number"]] = its
    return out


# ---- the walls of a floor, read again --------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Again:
    b: FloorBuild
    w: WallsRead
    trace: dict

    @classmethod
    def of(cls, at: Path) -> Again:
        """From the last look of a saved reading: what was found, what the AI traced and said. It writes nothing."""
        from bim.reader.floor.walls import FloorBuild, read_walls
        from bim.reader.job.grid_step import grid_step
        from bim.reader.job.level_sheet import read_level_sheet
        run = next(p for p in (at / "run" / "again" / "glass", at / "run" / "again", at / "run") if (p / "trace.json").exists())
        b, trace = FloorBuild.open(at / "config.json", run), json.loads((run / "trace.json").read_text(encoding="utf-8"))
        step = grid_step(read_level_sheet(Path(b.cfg["plan"]), 0, tuple(b.cfg["plan_box_mm"]), b.found["scale"], b.src).segments)
        return cls(b, read_walls(b, trace, step and step * b.k), trace)

    def stages(self, wid: str) -> list[tuple[str, tuple[Line, Line]]]:
        """One wall as it was after each step, the first as it was found or traced; of a part, or one held in parts, that is left out: each is shorter than the whole."""
        from bim.reader.floor.lines import rough, stem
        up = self.b.up
        first = next(((*[tuple(map(up, f)) for f in rough(t)],) for t in self.trace["walls"] if t["id"] == stem(wid)), None) or self.w.as_found.get(stem(wid))
        first = first if wid == stem(wid) and sum(stem(h["id"]) == stem(wid) for h in self.b.held.values()) < 2 else None
        sets = ((s, {x.id: (x.face_a, x.face_b) for x in of}) for s, of in (
            ("when it was measured and set beside the others", self.w.settled), ("when its ends were run on", self.w.ends.run.walls)))
        held = next(((x.face_a, x.face_b) for i, x in self.b.model.walls.items() if self.b.held[i]["id"] == wid), None)
        return [(s, f) for s, f in (("", first), *((s, of.get(wid)) for s, of in sets), ("when the ring of outside walls was cut", held)) if f]


def _corners(faces: tuple[Line, Line]) -> list[Pt]:
    (a, b), (c, d) = faces
    return [a, b, d, c] if math.dist(a, c) + math.dist(b, d) <= math.dist(a, d) + math.dist(b, c) else [a, b, c, d]


def why(x: Again, place: Place) -> str:
    """What the reading had at this place, the first that holds of: the wall that ends there was longer; a wall was offered there and refused, or held as an inside wall;
    a find there was called something else; an end was asked about; nothing."""
    from bim.bimmodel import geometry as g
    outside = {i: w for i, w in x.b.model.walls.items() if w.external}
    bodies = {i: _corners((w.face_a, w.face_b)) for i, w in outside.items()}
    line = place.at if len(place.at) == 2 else (place.at[0], place.at[0])
    ends = sorted((math.dist(p, q), i, k) for i, w in outside.items() for k, q in enumerate((w.start, w.end)) for p in place.at)
    here = {i: k for d, i, k in reversed(ends) if d <= SAME_M}
    if len(place.at) == 1:
        if not here:
            return GONE
        if all(any(far(_cap(outside[i], k), b) <= 0.05 for j, b in bodies.items() if j != i) for i, k in here.items()):
            return MEETS
    for i, k in here.items():
        if step := _cut(x, x.b.held[i]["id"], outside[i], k):
            return f"held, and cut short {step}"
    middle = g.midpoint(*line)

    def is_there(faces: tuple[Line, Line]) -> bool:
        shape = _corners(faces)
        return far((middle, middle), shape) <= NEAR_M or len(place.at) == 1 and far(line, shape) <= NEAR_M
    for wid, w in x.b.refused:
        if is_there((w.face_a, w.face_b)):
            return f"offered, and refused: {next(n['rule'] for n in x.b.not_held if n['id'] == wid)}"
    from bim.reader.floor.lines import rough
    up = x.b.up
    traced = {t["id"]: tuple(tuple(map(up, f)) for f in rough(t)) for t in x.trace["walls"]}
    unheld = {n["id"]: n["rule"] for n in x.b.not_held if n["what"] == "wall"}
    for wid, rule in unheld.items():
        if wid in traced and is_there(traced[wid]):
            return f"traced, and refused: {rule}"
    if any(is_there((w.face_a, w.face_b)) for w in x.b.model.walls.values() if not w.external):
        return "held, as an inside wall"
    found = {s["id"]: tuple(tuple(up(p) for p in s[f]) for f in ("face_a", "face_b")) for s in x.b.found["strips"]}
    for s, faces in found.items():
        if s not in _taken(x) and is_there(faces):
            return f"found, and called by the AI: {x.trace['H'].get(s, 'nothing')}"
    mine = {x.b.held[i]["id"]: (outside[i].start, outside[i].end)[k] for i, k in here.items()}
    if left := next((y for y in x.w.ends.run.left if y.wall in mine and math.dist(y.at, mine[y.wall]) <= SAME_M), None):
        return f"held, and its end is asked about: {left.why}"
    return NEVER


def _taken(x: Again) -> set[str]:
    """Every strip that is in a wall held: whole, in parts (`S3/1`), as one of its layers, or given way to another that lies over it."""
    from bim.reader.floor.lines import stem
    held = {h["id"] for h in x.b.held.values()} | {stem(h["id"]) for h in x.b.held.values()}
    held |= {i for wall, ids in x.w.layers.walls if wall.id in held for i in ids}
    return held | {stem(a) for a, by in x.w.done.gave_way if by in held or stem(by) in held}


def _cap(w: object, k: int) -> Line:
    return w.face_a[k], w.face_b[k]


def _cut(x: Again, wid: str, held: object, k: int) -> str:
    """The step that took most off this end of a wall, along its own middle; "" where none took as much as `SHORT_M`."""
    from bim.bimmodel import geometry as g
    out = g.sub(held.end, held.start) if k else g.sub(held.start, held.end)
    n = math.hypot(*out)
    reach = [(s, max(g.dot(p, out) / n for f in faces for p in f)) for s, faces in x.stages(wid)]
    lost = [(a - b, s) for (_, a), (s, b) in zip(reach, reach[1:], strict=False)]
    much, step = max(lost, default=(0.0, ""))
    return step if much >= SHORT_M else ""


# ---- what it costs ---------------------------------------------------------------------------------------------------------------------------------

ALONE, NOT_CHECKED = "the warning alone", "the warning, and no name was read, so nobody can tell if a room is lost"


def cost(got: dict, name: str, names: Sequence[Pt] | None) -> str:
    """What the floor lacks by its own list: a room, or nothing that we see but the warning. `names`: None or none: not read. Metres are the scorer's to say."""
    from bim.bimmodel import geometry as g
    rooms = [[list(map(tuple, loop)) for loop in r["loops"]] for r in got["rooms"].values() if r["storey"] == name and r["loops"]]
    bare = sum(not any(g.point_in(p, r) for r in rooms) for p in names or ())
    lost = Counter(d["kind"] for d in got["doubts"] if d["storey"] == name and not d["settled"])
    said = [*([f"{bare} room names in no room"] if bare else []), *([f"{lost['room_lost']} rooms refused"] if lost["room_lost"] else []), *([f"{lost['space']} spaces in no room"] if lost["space"] else []),
            *(["inside walls that may be outside"] if lost["faces_out"] else [])]
    return ", ".join(said) or (ALONE if names else NOT_CHECKED)


def name_places(at: Path, scale: float) -> list[Pt] | None:
    read = next((p for p in (at / "run" / "again" / "glass", at / "run" / "again", at / "run") if (p / "answers.json").exists()), None)
    got = json.loads((read / "answers.json").read_text(encoding="utf-8")).get("names_read") if read else None
    return None if got is None else [(n["at"][0] * scale / 1000, -n["at"][1] * scale / 1000) for n in got]


def outside_names(got: dict, name: str, names: Sequence[Pt] | None) -> tuple[int, int] | None:
    """Of a floor that closes: the room names printed outside its ring, in a room that we hold, and in none. None: no name was read, or the list has no ring."""
    from bim.bimmodel import geometry as g
    way = got.get("around", {}).get(name)
    if not way or not names:
        return None
    ring = [tuple(a) for _, a, _ in way["outside"]]
    rooms = [[list(map(tuple, loop)) for loop in r["loops"]] for r in got["rooms"].values() if r["storey"] == name and r["loops"]]
    out = [p for p in names if not g.point_in(p, [ring])]
    held = sum(any(g.point_in(p, r) for r in rooms) for p in out)
    return held, len(out) - held


# ---- what is said ----------------------------------------------------------------------------------------------------------------------------------

def floor_of(run: Path, name: str) -> tuple[dict | None, Path | None]:
    lists = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((run / "list").rglob("list.json"))]
    return next((x for x in lists if any(w["storey"] == name for w in x["walls"].values())), None), saved_floors(run).get(slug(name))


def count(house: str, run: Path, asked: dict[tuple[str, int], list[Place]], again: Callable[[Path], Again] = Again.of) -> tuple[list[tuple[str, int, str, str, str]], list[str]]:
    """A row for each place: house, floor, id, why, and what that floor lacks. And each closed floor with a name outside its ring."""
    rows, beyond = [], []
    names = [f["name"].strip() for f in json.loads((run / "gate1" / "answer.json").read_text(encoding="utf-8"))["floors"]]
    for n, name in enumerate(names, 1):
        its, (got, at) = asked.get((house, n), []), floor_of(run, name)
        if got is None or at is None:
            rows += [(house, n, x.id, NO_READING, "-") for x in its]
            continue
        scale = json.loads((at / "steps.json").read_text(encoding="utf-8"))["scale"]
        where = name_places(at, scale)
        if any(x["storey"] == name and x["item"] in ROUND for x in got["lines"]):
            rows += [(house, n, x.id, CLOSED, "-") for x in its]
            two = outside_names(got, name, where)
            if two is None:
                beyond.append(f"{house} floor {n} closes, and was not checked for names outside its ring")
            elif sum(two):
                beyond.append(f"{house} floor {n} closes, with names outside its ring: {two[0]} in a room that we hold, {two[1]} in none")
            continue
        if its:
            floor, lacks = again(at), cost(got, name, where)
            rows += [(house, n, x.id, why(floor, x), lacks) for x in its]
    return rows, beyond


def report(rows: Sequence[tuple[str, int, str, str, str]], beyond: Sequence[str]) -> list[str]:
    out = ["| Place | Why no wall is held there | What the floor lacks |", "|---|---|---|", *(f"| {i} | {y} | {c} |" for _, _, i, y, c in rows), "", "| Why | Places | Floors | Houses |", "|---|---|---|---|"]
    for y, k in Counter(r[3] for r in rows).most_common():
        of = [r for r in rows if r[3] == y]
        out.append(f"| {y} | {k} | {len({r[:2] for r in of})} | {len({r[0] for r in of})} |")
    open_ = {r[:2]: r[4] for r in rows if r[4] != "-"}
    by = Counter(open_.values())
    return [*out, "", f"{len(open_)} floors with such a place are open. {by[ALONE]} of them lack nothing that their list shows but the warning, and of {by[NOT_CHECKED]} nobody can tell: no name was read.",
            *beyond]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Why is no wall held where a person sees one, and what does it cost?")
    ap.add_argument("folder", type=Path)
    ap.add_argument("houses", nargs="+", metavar="ID=RUN")
    a = ap.parse_args(argv)
    asked = places(*(json.loads((a.folder / n).read_text(encoding="utf-8")) for n in ("rows.json", "say.json")))
    runs = dict(x.partition("=")[::2] for x in a.houses)
    if gone := sorted({h for h, _ in asked} - set(runs)):
        raise SystemExit(f"Stopped: no run is given for {', '.join(gone)}, where a person saw such a wall")
    both = [count(h, Path(run), asked) for h, run in runs.items()]
    rows = [r for its, _ in both for r in its]
    if lost := sorted({x.id for its in asked.values() for x in its} ^ {r[2] for r in rows}):                  # whatever the cause: no place leaves the count with no word
        raise SystemExit(f"Stopped: {len(lost)} places have no row, {lost[0]} first. Has that run as many floors as the one that was looked at?")
    print("\n".join(report(rows, [x for _, more in both for x in more])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
