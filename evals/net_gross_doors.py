"""The number of doors by house, one by one, by place alone: inside doors and outside doors (W1.551; design: architecture/design/evals-by-house.md, "Doors, one by one"). Our file,
a blind set in two parts and the verdict are those of `net_gross.py`.

    uv run python -m evals.net_gross_doors MEASURE.json --new OURS.json [OURS_2.json] [--old OURS.json [OURS_2.json]] [--saved]

MEASURE.json: {"form": "w1551-doors-1", "houses": {"P-999": {"floors": [{"floor": "Ground floor", "doors": [{"id": "T1", "kind": "inside", "at": [2.0, -3.0]}]}]}}}, in
metres of the page with y up: the middle of the opening, for a pair the middle of both leaves. `kind`: inside, outside or either way, which nobody can tell; `doors` is
null where nobody counted them, {"inside": 5, "outside": 1} where we have numbers and no places (null for the one that nobody counted), and
"in part" where only some were counted, which gives no score. `"not_measured": ["inside"]` on a floor, or no
door of a kind on any floor of the house: nobody counted that kind there; `"looked_for": ["inside"]`: somebody looked, and there is none."""
from __future__ import annotations

import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from evals.net_gross import EPS, Floor, NoScore, Stopped, Sums, compared, floors, nobody_looked, warns
from evals.our_doors import DOORS

TRUTH = "w1551-doors-1"
TABLES = DOORS                            # by kind, the item of the list
EITHER = "either way"                     # in neither table
HELD_M, FAR_M = 0.50, 0.25                # one of ours this near to a true door is that door (a guess); further off than the second it is told
NEXT_M = 1.0                              # a question on one of ours speaks of a door missed this near to it
SAYS_NO_DOOR = ("openings_asked", "no_width", "schedule")                  # the first names none of the openings it asks for; the others are about how wide a door is
AT_OURS = ("door_in_front", "door_before_way")        # whether a second door stands at one opening of ours: of what is missed there, and of that door itself
IN_PART = "in part"
AT_LEAST = ", where we have numbers alone"


@dataclass
class Doors(Sums):
    far: int = 0                          # held, but over 0.25 m off
    either: int = 0                       # true doors of a kind that nobody can tell. Those of ours that hold one are `aside`
    by_door: int = 0                      # of the warned, what the kind `door` alone speaks of: it asks whether a door is there, or how wide it is
    missed_as: Counter = field(default_factory=Counter)    # of the missed, what we have as a door of the other kind: over in that table
    over_as: Counter = field(default_factory=Counter)

    def sums(self) -> type[Sums]:
        return Doors


@dataclass
class OneFloor(Floor, Doors):
    pass


def _held(true: Sequence[Mapping], ours: Sequence[Mapping]) -> list[tuple[Mapping, Mapping, float]]:
    """Which of ours is which true door: the nearest pair first, each once."""
    out, used = [], set()
    for off, t, o in sorted(((math.dist(t["at"], o["at"]), t["id"], o["id"]) for t in true for o in ours)):
        if off <= HELD_M + EPS and not {("true", t), ("ours", o)} & used:
            used |= {("true", t), ("ours", o)}
            out.append((t, o, off))
    by = [{x["id"]: x for x in of} for of in (true, ours)]
    return [(by[0][t], by[1][o], off) for t, o, off in out]


def _table(true: Sequence[Mapping], ours: Sequence[Mapping], kind: str) -> tuple[list, list, list]:
    """What is held, missed and over of one kind."""
    these, mine = [t for t in true if t["kind"] == kind], [o for o in ours if o["kind"] == kind]
    held = _held([*these, *(t for t in true if t["kind"] == EITHER)], mine)
    has = {id(x) for t, o, _ in held for x in (t, o)}
    return held, [t for t in these if id(t) not in has], [o for o in mine if id(o) not in has]


def _asks(kind: str, lacks: bool, item: str) -> bool:
    return kind not in SAYS_NO_DOOR and warns(kind, lacks or kind in AT_OURS, item)


def _may_be(x: Mapping, t: Mapping) -> bool:
    """Whether a question on a door that is not in the list may be about this true one: by its place, else by all the rooms it names, else any."""
    from bim.bimmodel import geometry as g
    at = tuple(t["at"])
    if x["at"]:
        return math.dist(at, x["at"]) <= HELD_M + EPS
    return all(g.point_in(at, [[tuple(p) for p in loop] for loop in room])
               or min(g.distance_to_segment(at, (tuple(a), tuple(b))) for loop in room for a, b in zip(loop, [*loop[1:], loop[0]], strict=True)) <= HELD_M + EPS
               for room in x["rooms"])


def _told(missed: Mapping[str, Sequence[Mapping]], ours: Sequence[Mapping], got: Mapping) -> dict[str, set[str]]:
    """The missed doors of both tables that the draft speaks of, each with the kinds of question that do: all where it says that the floor was not measured; those near
    one of ours that is asked about; and of the others one for each question on a door that is not in the list, as many as can be paired."""
    every = [(t, kind) for kind, of in missed.items() for t in of]
    if got.get("told") and not got["ran"]:
        return {t["id"]: {"told"} for t, _ in every}
    asked = [*((o["at"], o["asks"]) for o in ours), *((at, [x["kind"]]) for x in got.get("lost_doors", ()) if x["kind"] in AT_OURS for at in x["openings"])]
    near = {t["id"]: {k for at, asks in asked if math.dist(t["at"], at) <= NEXT_M + EPS for k in asks if _asks(k, False, TABLES[kind])} for t, kind in every}
    out = {i: kinds for i, kinds in near.items() if kinds}
    lost = [x for x in got.get("lost_doors", ()) if x["kind"] not in AT_OURS]
    may = [[t["id"] for t, kind in every if t["id"] not in out and _asks(x["kind"], True, TABLES[kind]) and _may_be(x, t)] for x in lost]
    by: dict[str, int] = {}

    def pair(n: int, seen: set[str]) -> bool:
        for i in may[n]:
            if i not in seen:
                seen.add(i)
                if i not in by or pair(by[i], seen):
                    by[i] = n
                    return True
        return False
    for n in range(len(lost)):
        pair(n, set())
    return out | {i: {lost[n]["kind"]} for i, n in by.items()}


def _numbers(true: Mapping[str, int], ours: Sequence[Mapping], got: Mapping, kind: str) -> dict[str, int]:
    """What numbers alone tell: the difference. Warned of: as many that lack as the draft names as lost, each once over both
    tables. One too many is silent: nobody knows which of ours it is."""
    mine = {k: [o for o in ours if o["kind"] == k] for k in TABLES}
    lack = {k: max(n - len(mine[k]), 0) if (n := true[k]) is not None else 0 for k in TABLES}                  # None: nobody counted that kind
    told, either = {}, 0
    may = [[k for k in TABLES if _asks(x["kind"], True, TABLES[k])] for x in got.get("lost_doors", ()) if x["kind"] not in AT_OURS]
    for k in TABLES:
        told[k] = min(lack[k], may.count([k]))
    either = sum(len(x) > 1 for x in may)
    for k in TABLES:
        more = min(lack[k] - told[k], either)
        told[k], either = told[k] + more, either - more
    if got.get("told") and not got["ran"]:
        told = lack
    over = max(len(mine[kind]) - true[kind], 0)
    return {"true": true[kind], "ours": len(mine[kind]), "over": over, "missed": lack[kind], "warned": told[kind]}


def _floor(house: str, f: Mapping, got: Mapping, kind: str, by_number: bool) -> OneFloor | None:
    true = f["doors"]
    if isinstance(true, str) and true != IN_PART:
        raise Stopped(f"{house}, {f['floor']}: the doors of the measure are {true!r}, and only {IN_PART!r} is known here")
    if true is None or true == IN_PART or isinstance(true, Mapping) != by_number:
        return None
    if "doors" not in got and got["ran"]:
        raise Stopped(f"{house}, {f['floor']}: our file has no doors: make it again with `net_gross plain`")
    if any(not {"rooms", "openings"} <= set(x) for x in got.get("lost_doors", ())):
        raise NoScore(f"our file of {house} was made before its lost doors named their rooms and openings: make it again with `net_gross plain`")
    if by_number and (set(true) != set(TABLES) or any(n is not None and (not isinstance(n, int) or n < 0) for n in true.values())):
        raise Stopped(f"{house}, {f['floor']}: doors by number are a number for inside and for outside, and no more")
    if by_number and true[kind] is None:
        return None
    ours = got.get("doors", ())
    for of, kinds in (((), ()) if by_number else (true, (*TABLES, EITHER)), (ours, TABLES)):
        if len({x["id"] for x in of}) < len(of) or any(x["kind"] not in kinds for x in of):
            raise Stopped(f"{house}, {f['floor']}: a door stands twice, or is of a kind that is not known here")
    if by_number:
        out = OneFloor(house=house, name=f["floor"], **_numbers(true, ours, got, kind))
        out.silent = out.gross - out.warned
        return out
    tables, other = {k: _table(true, ours, k) for k in TABLES}, next(k for k in TABLES if k != kind)
    held, missed, over = tables[kind]
    right, told = [x for x in held if x[0]["kind"] == kind], _told({k: x[1] for k, x in tables.items()}, ours, got)
    asked = {o["id"]: {k for k in o["asks"] if _asks(k, False, TABLES[kind])} for o in ours if o["kind"] == kind}
    out = OneFloor(house=house, name=f["floor"], true=len(right) + len(missed), ours=len(right) + len(over), missed=len(missed), over=len(over), aside=len(held) - len(right),
                   warned=len(why := [x for x in (*(told.get(t["id"]) for t in missed), *(asked[o["id"]] for o in over)) if x]), vague=sum(x == {"reader"} for x in why),
                   by_door=sum(x == {"door"} for x in why),
                   asked_though_right=sum(bool(asked[o["id"]]) for _, o, _ in right), far=sum(off > FAR_M + EPS for _, _, off in right), either=sum(t["kind"] == EITHER for t in true),
                   missed_as=+Counter({other: len(_held(missed, tables[other][2]))}), over_as=+Counter({other: len(_held(tables[other][1], over))}))
    out.silent = out.gross - out.warned
    return out


def score(measure: Mapping, ours: Mapping, kind: str = "inside", by_number: bool = False) -> list[OneFloor]:
    """The floors with a place for each true door; or, `by_number`, those where we have numbers alone: never in one sum."""
    none = nobody_looked(measure, "doors", kind, TABLES, (EITHER,)) if measure.get("form") == TRUTH else set()          # another form is refused by `floors`
    return floors(measure, ours, TRUTH, lambda house, f, got: None if (house, f["floor"]) in none else _floor(house, f, got, kind, by_number))


def not_measured(measure: Mapping, kind: str = "inside") -> list[str]:
    none = nobody_looked(measure, "doors", kind, TABLES, (EITHER,))
    return [f"{h}, floor {n}{' (counted in part)' if f['doors'] == IN_PART else ''}" for h, x in measure["houses"].items() for n, f in enumerate(x["floors"], 1)
            if f["doors"] in (None, IN_PART) or (h, f["floor"]) in none or isinstance(f["doors"], Mapping) and f["doors"].get(kind, 0) is None]


def table(title: str, houses: Mapping[str, Doors], kind: str, by_number: bool = False) -> list[str]:
    def share(x: float, of: float, sign: str = "") -> str:
        return f"{x:{sign}g} ({f'{100 * x / of:{sign}.0f}%' if of else 'nothing true'})"
    all_ = sum(houses.values(), Doors())
    least = ", at least" if by_number else ""
    out = [f"{title}: {kind} doors{AT_LEAST if by_number else ', number'}", f"| House | True | Ours | NET | GROSS{least} | over{least} | missed{least} | warned of | SILENT{least} |", "|" + "---|" * 9]
    for name, x in (*houses.items(), ("all", all_)):
        out.append(f"| {name} | {x.true:g} | {x.ours:g} | {share(x.net, x.true, '+')} | {share(x.gross, x.true)} | {x.over:g} | {x.missed:g} | {x.warned:g} | {share(x.silent, x.true)} |")
    if by_number:
        return [*out, "One that is missed and one that is made up cancel here, and nobody sees it."]
    same = [*(f"{n:g} of the missed are called {k} by us" for k, n in all_.missed_as.items()), *(f"{n:g} of the over are truly {k}" for k, n in all_.over_as.items())]
    return [*out, f"Beside it: {all_.far:g} held further off than 0.25 m; {all_.asked_though_right:g} held rightly, and asked about; {all_.vague:g} warned of by `reader` alone and {all_.by_door:g} warned of by `door` alone, which may ask about the width only; "
            f"{all_.either:g} true doors of a kind that nobody can tell, and {all_.aside:g} of ours there, in neither table.",
            *([f"The same doors in two tables, which are never added together: {'; '.join(same)}."] if same else [])]


def main(argv: Sequence[str] | None = None) -> int:
    for kind, by_number in ((k, n) for k in TABLES for n in (False, True)):
        compared(sys.argv[1:] if argv is None else argv, lambda m, o, k=kind, n=by_number: score(m, o, k, n), lambda t, h, k=kind, n=by_number: table(t, h, k, n),
                 f"the number of {kind} doors{AT_LEAST if by_number else ''}", "doors", (lambda _: []) if by_number else lambda m, k=kind: not_measured(m, k),
                 "of numbers alone nobody knows the gross" if by_number else "",
                 lambda m, o, k=kind: [*score(m, o, k), *score(m, o, k, True)], " whose doors were counted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
