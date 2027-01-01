"""The number of doors by house, one by one, by place alone: inside doors and outside doors (W1.551; design: architecture/design/evals.md, "Doors, one by one"). Our file,
a blind set in two parts and the verdict are those of `net_gross.py`.

    uv run python -m evals.net_gross_doors MEASURE.json --new OURS.json [OURS_2.json] [--old OURS.json [OURS_2.json]] [--saved]

MEASURE.json: {"form": "w1551-doors-1", "houses": {"P-999": {"floors": [{"floor": "Ground floor", "doors": [{"id": "T1", "kind": "inside", "at": [2.0, -3.0]}]}]}}}, in
metres of the page with y up: the middle of the opening, for a pair the middle of both leaves. `kind`: inside, outside or either way, which nobody can tell; `doors` is
null where nobody counted them."""
from __future__ import annotations

import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from evals.net_gross import EPS, Floor, Stopped, Sums, compared, floors, warns
from evals.our_doors import DOORS

TRUTH = "w1551-doors-1"
TABLES = DOORS                            # by kind, the item of the list
EITHER = "either way"                     # in neither table
HELD_M, FAR_M = 0.50, 0.25                # one of ours this near to a true door is that door (a guess); further off than the second it is told
SAYS_NO_DOOR = ("openings_asked",)        # it asks for all the openings of a floor, and names none


@dataclass
class Doors(Sums):
    far: int = 0                          # held, but over 0.25 m off
    either: int = 0                       # true doors of a kind that nobody can tell. Those of ours that hold one are `aside`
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


def _told(missed: Mapping[str, Sequence[Mapping]], got: Mapping) -> set[str]:
    """The missed doors of both tables that the draft speaks of: all where it says that the floor was not measured; else for each question on a door that is not in it
    one: that at its place, or with no place any one of a kind it may be."""
    if got.get("told") and not got["ran"]:
        return {t["id"] for of in missed.values() for t in of}
    out: set[str] = set()
    for x in sorted(got.get("lost_doors", ()), key=lambda x: x["at"] is None):             # those with a place first
        may = [t for kind, of in missed.items() if x["kind"] not in SAYS_NO_DOOR and warns(x["kind"], True, TABLES[kind]) for t in of if t["id"] not in out]
        near = sorted((math.dist(t["at"], x["at"]) if x["at"] else 0.0, t["id"]) for t in may)
        out |= {i for off, i in near[:1] if off <= HELD_M + EPS}
    return out


def _floor(house: str, f: Mapping, got: Mapping, kind: str) -> OneFloor | None:
    if (true := f["doors"]) is None:
        return None
    if "doors" not in got and got["ran"]:
        raise Stopped(f"{house}, {f['floor']}: our file has no doors: make it again with `net_gross plain`")
    ours = got.get("doors", ())
    for of, kinds in ((true, (*TABLES, EITHER)), (ours, TABLES)):
        if len({x["id"] for x in of}) < len(of) or any(x["kind"] not in kinds for x in of):
            raise Stopped(f"{house}, {f['floor']}: a door stands twice, or is of a kind that is not known here")
    tables, other = {k: _table(true, ours, k) for k in TABLES}, next(k for k in TABLES if k != kind)
    held, missed, over = tables[kind]
    right, told = [x for x in held if x[0]["kind"] == kind], _told({k: x[1] for k, x in tables.items()}, got)
    asked = {o["id"]: {k for k in o["asks"] if warns(k, False, TABLES[kind])} for o in ours if o["kind"] == kind}
    out = OneFloor(house=house, name=f["floor"], true=len(right) + len(missed), ours=len(right) + len(over), missed=len(missed), over=len(over), aside=len(held) - len(right),
                   warned=sum(t["id"] in told for t in missed) + sum(bool(asked[o["id"]]) for o in over), vague=sum(asked[o["id"]] == {"reader"} for o in over),
                   asked_though_right=sum(bool(asked[o["id"]]) for _, o, _ in right), far=sum(off > FAR_M + EPS for _, _, off in right), either=sum(t["kind"] == EITHER for t in true),
                   missed_as=+Counter({other: len(_held(missed, tables[other][2]))}), over_as=+Counter({other: len(_held(tables[other][1], over))}))
    out.silent = out.gross - out.warned
    return out


def score(measure: Mapping, ours: Mapping, kind: str = "inside") -> list[OneFloor]:
    return floors(measure, ours, TRUTH, lambda house, f, got: _floor(house, f, got, kind))


def not_measured(measure: Mapping) -> list[str]:
    return [f"{h}, floor {n}" for h, x in measure["houses"].items() for n, f in enumerate(x["floors"], 1) if f["doors"] is None]


def table(title: str, houses: Mapping[str, Doors], kind: str) -> list[str]:
    def share(x: float, of: float, sign: str = "") -> str:
        return f"{x:{sign}g} ({f'{100 * x / of:{sign}.0f}%' if of else 'nothing true'})"
    all_ = sum(houses.values(), Doors())
    out = [f"{title}: {kind} doors, number", "| House | True | Ours | NET | GROSS | over | missed | warned of | SILENT |", "|" + "---|" * 9]
    for name, x in (*houses.items(), ("all", all_)):
        out.append(f"| {name} | {x.true:g} | {x.ours:g} | {share(x.net, x.true, '+')} | {share(x.gross, x.true)} | {x.over:g} | {x.missed:g} | {x.warned:g} | {share(x.silent, x.true)} |")
    same = [*(f"{n:g} of the missed are called {k} by us" for k, n in all_.missed_as.items()), *(f"{n:g} of the over are truly {k}" for k, n in all_.over_as.items())]
    return [*out, f"Beside it: {all_.far:g} held further off than 0.25 m; {all_.asked_though_right:g} held rightly, and asked about; {all_.vague:g} warned of by `reader` alone; "
            f"{all_.either:g} true doors of a kind that nobody can tell, and {all_.aside:g} of ours there, in neither table.",
            *([f"The same doors in two tables, which are never added together: {'; '.join(same)}."] if same else [])]


def main(argv: Sequence[str] | None = None) -> int:
    for kind in TABLES:
        compared(sys.argv[1:] if argv is None else argv, lambda m, o, k=kind: score(m, o, k), lambda t, h, k=kind: table(t, h, k), f"the number of {kind} doors", "doors", not_measured)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
