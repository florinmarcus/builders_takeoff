"""Why the stair stays in the floor: every stair of one saved run, what came of it, and every reason that keeps it in (W1.484, issue 421 step 1). A count: nothing in
the product changes, and no rule is copied here. The list is made again from the saved readings by the product's own code, which is watched while it does so, and its own
`why_not` is asked again with each reason it gave put aside, so that the next one shows.

    PYTHONPATH=. uv run python tools/why_stairs.py RUN [RUN ...] [--json OUT.json]

RUN: a folder as `proto/w1451/run.py` leaves it, with its `list/` and `floors/`, and nobody's answer at stop 3: the runs of the blind test have none, and one with
answers is refused. Prints ids, numbers and our own words only: no room's name, no text off a sheet.
Rules: architecture/design/quantities.md, "A stair drawn in a room". Metres."""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from bim.bimmodel import geometry as g
from bim.bimmodel.hole_rules import bad_hole_geometry, hole_in_storey
from bim.joblist import held as h
from bim.joblist import nrm
from bim.joblist import stairs as sr
from bim.joblist.floor_said import FloorAnswer

OFF, PART, OTHER, IN = "taken off", "only a part came off", "off already, with another hole", "left in"
SMALL = "found right, but so small that the standard leaves it in the floor"
OWN, NOWHERE, NONE, NOT_RUN = "in a space of its own, on no floor line", "in no room of the list", "no stair found on this floor", "the stairs step did not run"
SHARES = "a part of it is off already, with another hole"
NO_STAIR, NO_SIZE, UNSAID = "not sure: the AI does not say that it is a stair", "not sure: no outline could be measured", "not sure, and no doubt is saved with it"
UNKNOWN = "not known"
SPECK = 0.005                             # m2: less is rounding


@dataclass(frozen=True)
class Row:
    """One stair of one floor. `found`: the m2 of its outline as the stairs step drew it, or of the box round its treads where it measured none (`measured` false).
    `on_floor`: what of that lies in rooms of the list. `off`: what of that is a hole in their floor. `left`: the rest, still counted as floor; what
    two outlines share is left once, with the first."""
    run: str
    floor: str
    stair: str
    end: str
    found: float
    measured: bool
    on_floor: float
    off: float
    left: float
    reasons: tuple[str, ...] = ()


# ---- the reasons ----------------------------------------------------------------------------------------------------------------------------------

def unsure(s: sr.Seen) -> list[str]:
    """Why the stairs step was not sure of it, by the doubts saved with it."""
    out = [f"not sure: {d}" for d in s.doubts] + [NO_STAIR] * (not s.is_stair) + [NO_SIZE] * (not s.measured)
    return list(dict.fromkeys(out)) or [UNSAID]


def every_why(s: sr.Seen, rooms: Mapping[str, list], lowest: bool, top: bool) -> list[str]:
    """Every reason of `why_not` that holds. It stops at the first, so each reason it gives is put aside, by the one change that takes that reason away and no other,
    and it is asked again."""
    out = unsure(s) if not s.sure else []
    s = replace(s, sure=True, doubts=())
    if lowest and not s.cuts:                                 # asked as on a floor between two, a stair with no break line is judged by its place alone
        if first := sr.why_not(s, rooms, lowest, top):
            out.append(first)
        lowest = False
    elif (first := sr.why_not(s, rooms, lowest, top)) != sr.why_not(replace(s, ended=True), rooms, lowest, top):
        out.append(first)
    s = replace(s, ended=True)
    if first := sr.why_not(s, rooms, lowest, top):
        out.append(first)
        alone = (sr.why_not(s, {i: shape}, lowest, top) for i, shape in rooms.items())                   # over more than one room, and over nearly all of any of them
        out += [x for x in dict.fromkeys(alone) if x and x != first]
    return out


# ---- one floor, as the product holds it -------------------------------------------------------------------------------------------------------------

def held_with(read: list) -> tuple[h.Held, dict[str, list]]:
    """The list's own BIM model of these readings, and what its stairs rule settled on each floor: (stair, rooms it stands in, why it stays)."""
    seen: dict[str, list] = {}
    now, rule, grouped = [""], h._stairs, sr.groups

    def watch(held, r, low, top):
        now[0] = r.storey
        return rule(held, r, low, top)

    def note(found):
        seen[now[0]] = list(found)
        return grouped(seen[now[0]])
    h._stairs, sr.groups = watch, note
    try:
        return h.hold(read), seen
    finally:
        h._stairs, sr.groups = rule, grouped


def on(shape: Iterable, others: Iterable) -> float:
    return sum(g.shared_area([list(shape)], [list(p) for p in x]) for x in others)


def of_floor(run: str, r, held: h.Held, settled: list, lowest: bool, top: bool) -> list[Row]:
    st, m = r.storey, held.model
    if r.stairs is None:
        return [Row(run, st, "-", NOT_RUN, 0, False, 0, 0, 0)]
    here = [x for x in m.rooms.values() if x.storey == st]
    listed, own = {x.id: x.points for x in here if h.is_listed(x)}, [x.points for x in here if x.ceiling == "none"]
    held_, rooms = [x for x in m.holes.values() if x.storey == st], [x for x in here if h.is_listed(x)]
    small = [x for x in held_ if (stands := [k for k in rooms if g.shared_area([list(x.outline)], k.points) > SPECK]) and all(nrm.HOLES.stays(k, x.outline) for k in stands)]
    holes = [x for x in held_ if x not in small]
    walls = [w for w in m.walls.values() if w.storey == st]
    out = []
    for n, s in enumerate(r.stairs, 1):
        cut = sr.where_it_starts(s, lowest, top)
        said = next(((about, why) for x, about, why in settled if x == cut), None)
        floor = {i: listed[i] for i in sr.rooms_of(s, listed)}
        on_floor = on(s.outline, floor.values())
        gone, before = [x.outline for x in holes], [x.outline for x in r.stairs[:n - 1]]
        off = on_floor - _outside(s.outline, floor.values(), gone)
        left = x if (x := _outside(s.outline, floor.values(), [*gone, *before])) > SPECK else 0.0
        why: list[str] = []
        if said and said[1]:
            about = {i: listed[i] for i in said[0]}
            why = every_why(cut, about, lowest, top)
            if said[1] == SHARES:
                why.insert(0, SHARES)
            hole = h._stair_hole(st, r, cut)
            if no := bad_hole_geometry(hole) or hole_in_storey(hole, here, walls):
                why.append(f"its outline could not be held: {no.message}")
            why = list(dict.fromkeys(map(_plain, why))) or [UNKNOWN]
            end = PART if off > SPECK else IN
        elif said:
            end = SMALL if any(tuple(x.outline) == tuple(cut.outline) for x in small) else PART if left > max(SPECK, sr.SPILL * s.area) else OFF
            why = [_plain(f"only the steps up to its break line came off, {cut.area:.2f} m2")] if end == PART and cut.ended else [UNKNOWN] if end == PART else []
        elif not floor:
            end = OWN if on(s.outline, own) > SPECK else NOWHERE
        elif sr.in_its_own(cut, listed, own):
            end = OWN
        elif off > SPECK:
            end = OTHER if left <= max(SPECK, sr.SPILL * s.area) else PART
            why = [SHARES] if end == PART else []
        else:                                                 # nothing covers it and the rule passed it over, as where only the part past its break line lies in a room
            end, why = IN if left else OTHER, [UNKNOWN] if left else []
        out.append(Row(run, st, f"S{n}", end, round(s.area, 2), s.measured, round(on_floor, 2), round(off, 2), round(left, 2), tuple(why)))
    return out or [Row(run, st, "-", NONE, 0, False, 0, 0, 0)]


def _outside(ring, rooms: Iterable, others: Iterable) -> float:
    """What of the stair lies in one of these rooms and in none of the other outlines."""
    rest = [[list(x)] for x in others]
    return sum(g.area_where([[list(ring)], [list(p) for p in x], *rest], lambda i: i[0] and i[1] and not any(i[2:]))[0] for x in rooms)


def _plain(words: str) -> str:
    """Our own reason, with no number that would part one reason into many."""
    return re.sub(r"\d+(?:\.\d+)?", "#", words)


# ---- a run ----------------------------------------------------------------------------------------------------------------------------------------

def lists(run: Path) -> list[Path]:
    found = sorted((run / "list").rglob("house.json"))
    if not found:
        raise SystemExit(f"{run}: no list/house.json, so no floor of it was listed")
    return found


def moved(path: str, run: Path) -> str:
    """A path of the machine the run was made on, as it lies here now."""
    return str(run / "floors" / path.replace("\\", "/").split("/floors/", 1)[1])


def readings(job: dict, run: Path) -> list[h.Reading]:
    """The first reading of each storey that the list was made from, lowest first."""
    def saved(path: str):
        return json.loads(Path(moved(path, run)).read_text())
    return [h.Reading(s["name"], *(saved(p) for p in s["readings"][0][:2]), s["scale"], s["sheet"], s["page"], stairs=sr.seen(saved(s["stairs"][0])) if "stairs" in s else None,
                      floor_said=tuple(FloorAnswer(**x) for x in s.get("floor_said", ()))) for s in job["storeys"]]


def rows(run: Path, name: str | None = None) -> list[Row]:
    out = []
    for f in lists(run):
        answers = f.with_name("answers.json")
        if answers.exists() and (given := [x for x in json.loads(answers.read_text())["answers"] if set(x["spots"].values()) - {"unknown"}]):
            raise SystemExit(f"{run}: its list was made with {len(given)} answers at stop 3. One may take a wall or a door out, and the stairs are then judged in other rooms. This counts only runs that nobody answered there.")
        read = readings(json.loads(f.read_text()), run)
        held, settled = held_with(read)
        for n, r in enumerate(read):
            out += of_floor(name or f"{run.parent.name}/{run.name}", r, held, settled.get(r.storey, []), n == 0, n == len(read) - 1)
    return out


def table(found: Iterable[Row]) -> dict[str, dict]:
    """By reason: the stairs, the runs that show it, their m2 left in, what of that is only the box round a stair nobody measured, and the m2 where it is the only reason."""
    out: dict[str, dict] = defaultdict(lambda: {"stairs": 0, "runs": set(), "m2": 0.0, "of_boxes_m2": 0.0, "alone_stairs": 0, "alone_m2": 0.0})
    for x in found:
        for why in x.reasons:
            t = out[why]
            t["stairs"] += 1
            t["runs"].add(x.run)
            t["m2"] += x.left
            t["of_boxes_m2"] += 0 if x.measured else x.left
            if len(x.reasons) == 1:
                t["alone_stairs"] += 1
                t["alone_m2"] += x.left
    return {k: {**t, "runs": len(t["runs"]), "m2": round(t["m2"], 2), "of_boxes_m2": round(t["of_boxes_m2"], 2), "alone_m2": round(t["alone_m2"], 2)} for k, t in sorted(out.items(), key=lambda kv: (-kv[1]["alone_m2"], -kv[1]["m2"]))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path, nargs="+")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    found = [x for run in a.runs for x in rows(run)]
    for x in found:
        print(f"{x.run} | {x.floor} | {x.stair} | {x.end} | found {x.found:.2f}{'' if x.measured or x.stair == '-' else ' (the box: not measured)'} | on a floor line {x.on_floor:.2f} | off {x.off:.2f} | left {x.left:.2f} | {' + '.join(x.reasons) or '-'}")
    ends: dict[str, list] = defaultdict(lambda: [0, 0.0])
    for x in found:
        ends[x.end][0] += 1
        ends[x.end][1] += x.left
    print("\nEnds:", *(f"  {k}: {n}, {m2:.2f} m2 left in the floor" for k, (n, m2) in ends.items()), sep="\n")
    by = table(found)
    print("\nReason | stairs | runs | m2 left | of that by a box, not measured | stairs where it is the only one | m2 of those", *(f"{k} | {t['stairs']} | {t['runs']} | {t['m2']:.2f} | {t['of_boxes_m2']:.2f} | {t['alone_stairs']} | {t['alone_m2']:.2f}" for k, t in by.items()), sep="\n")
    if a.json:
        a.json.write_text(json.dumps({"stairs": [asdict(x) for x in found], "reasons": by}, indent=1))


if __name__ == "__main__":
    main()
