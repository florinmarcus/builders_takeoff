"""A staircase in the BIM model: the element, its rules, its add and its rise (design: architecture/design/bim-model-inside.md, "A staircase"). Used through `BimModel` only."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields

from bim.bimmodel import rules
from bim.bimmodel.elements import Accepted, Basis, Question, Refused, Result, Source, StoreyIn, Value

TURNS = ("straight", "with a landing", "with winders", "with a landing and winders")
SIZES = {"width": (0.6, 3.0), "going": (0.2, 0.45), "steps": (2, 60)}         # no size of a job: what is outside is a misread


@dataclass(frozen=True)
class StaircaseIn:
    """One staircase for each floor climbed, all its runs together (W1.352). `storey`: the floor it leaves; `up_to`: the one it reaches. `runs`: the runs of
    the two plans it was read from, as (storey, name); none where several are alike and nobody can say which. `drawn`: the tread lines on the plan that draws
    most of it, so it has about as many steps, or more. `basis`: how it is known that the two plans draw one."""
    storey: str
    up_to: str
    width: Value
    going: Value
    steps: Value
    flights: int
    turn: str
    source: Source
    basis: Basis
    question: str | None = None
    runs: tuple[tuple[str, str], ...] = ()
    drawn: int = 0
    source_up: Source | None = None


@dataclass(frozen=True)
class Staircase(StaircaseIn):
    id: str = ""


def bad_shape(s: StaircaseIn) -> Refused | None:
    if s.turn not in TURNS or s.flights < 1:
        return rules.bad_geometry(f"A staircase of {s.flights} flights, {s.turn!r}.", {"flights": float(s.flights)}, f"One flight or more, and one of {', '.join(TURNS)}.")
    return next((r for name in SIZES if (r := rules.value_shape(f"staircase's {name}", getattr(s, name)))), None)


def climbs(s: StaircaseIn, storeys: Mapping[str, StoreyIn]) -> Refused | None:
    """It goes up: to another storey of the same part, one added later, whose floor is not lower where both levels are known."""
    order, low, up = list(storeys), storeys[s.storey], storeys[s.up_to]
    a, b = low.floor_level.number, up.floor_level.number
    if order.index(s.up_to) > order.index(s.storey) and low.part == up.part and (a is None or b is None or b > a):
        return None
    return Refused("staircase-climbs", f"A staircase does not climb from {s.storey} to {s.up_to}.", {}, (), "Name the floor it leaves, then the one above that it reaches.")


def size(s: StaircaseIn) -> Refused | None:
    for name, (least, most) in SIZES.items():
        n = getattr(s, name).number
        if n is not None and (not least <= n <= most or name == "steps" and n != round(n)):
            return Refused("staircase-size", f"The staircase's {name} is {n:g}; {least} to {most} can be.", {name: float(n)}, (), "Measure it again, or give it as missing.")
    return None


def twice(s: StaircaseIn, others: Sequence[Staircase]) -> Refused | None:
    """Between the same two floors a run is of one staircase."""
    for o in others:
        if (o.storey, o.up_to) == (s.storey, s.up_to) and (shared := set(o.runs) & set(s.runs)):
            return Refused("staircase-twice", f"{o.id} is read from the same run, {sorted(shared)[0][1]}.", {}, (o.id,), "One run read twice?")
    return None


class StaircaseAdds:
    _questions: dict[str, Question]
    _storeys: dict[str, StoreyIn]
    _next: dict[str, int]

    def _start_staircases(self) -> None:
        self._staircases: dict[str, Staircase] = {}
        self._next["C"] = 1

    @property
    def staircases(self) -> dict[str, Staircase]:
        return dict(self._staircases)

    def add_staircase(self, s: StaircaseIn) -> Result:
        measured = [("staircase", s.basis, s.question), *((f"staircase's {n}", v.basis, v.question) for n in SIZES for v in (getattr(s, n),))]
        refused = (rules.source_missing(s.source) or (rules.source_missing(s.source_up) if s.source_up else None)
                   or rules.storey_unknown(s.storey, self._storeys) or rules.storey_unknown(s.up_to, self._storeys) or climbs(s, self._storeys)
                   or bad_shape(s) or rules.basis_unanswered(measured, self._questions) or size(s) or twice(s, list(self._staircases.values())))
        if refused:
            return refused
        cid = f"C{self._next['C']}"
        self._next["C"] += 1
        self._staircases[cid] = Staircase(**{f.name: getattr(s, f.name) for f in fields(StaircaseIn)}, id=cid)
        return Accepted(cid)

    def rise(self, staircase: str) -> float | None:
        """The height of one step, metres: from floor to floor, over its printed steps. None: a level or the number of steps is not known, or only about."""
        s = self._staircases[staircase]
        a, b = (self._storeys[n].floor_level for n in (s.storey, s.up_to))
        if s.steps.number is None or s.steps.basis is Basis.ASSUMED or None in (a.number, b.number) or Basis.ASSUMED in (a.basis, b.basis):
            return None
        up = (b.number - a.number) / s.steps.number
        return up if math.isfinite(up) else None
