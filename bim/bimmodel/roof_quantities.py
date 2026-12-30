"""Quantities read from a roof in the BIM model: plain code, read only (design: architecture/design/bim-model-roof.md, "The quantities").

Each answer is a `Value`: `calculated`, or as weak as its weakest input.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel import roof_rules
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import UNANSWERED, Basis, Pt, Value
from bim.bimmodel.roof_elements import SHARED_SIDES, SIDE_KINDS, RoofPart


@dataclass(frozen=True)
class RoofTotals:
    """A whole roof, m2 and m. `sides`: the true length by kind of side, a shared side once."""
    slope_area: Value
    plan_area: Value                     # of the slopes
    flat_area: Value
    sides: dict[str, Value]


def slope_plan_area(model: BimModel, pid: str, holes: Sequence[Sequence[Pt]] = ()) -> Value:
    """The area on plan inside a slope's or a flat's outline, less what dormers and chimneys cover, and `holes`. What takes area off brings its doubt."""
    p = model.roof_parts[pid]
    over = [o for o in model.roof_parts.values() if o.roof == p.roof and o.kind in ("dormer", "chimney") and o.id != p.on and g.shared_area([p.points], [o.points]) > 1e-9]
    number = g.area_where([[p.points], *([o.points] for o in over), *([h] for h in holes)], lambda i: i[0] and not any(i[1:]))[0]
    return _value([Value(0.0, q.basis, q.question) for q in (p, *over)], number)


def slope_area(model: BimModel, pid: str, holes: Sequence[Sequence[Pt]] = ()) -> Value:
    """The true area: on plan, over the cosine of the pitch."""
    pitch = _pitch(model.roof_parts[pid])
    plan = slope_plan_area(model, pid, holes)
    return _value([pitch, plan], None if pitch.number is None else plan.number / math.cos(math.radians(pitch.number)))


def side_length(model: BimModel, pid: str, n: int) -> Value:
    """The true length of a slope's side `n`: on plan, and what it rises."""
    p = model.roof_parts[pid]
    s = p.sides[n]
    known = Value(0.0, p.basis, p.question)
    if s.kind in roof_rules.LEVEL_SIDES:
        return _value([known], math.dist(s.start, s.end))
    rise = roof_rules.rise_along(p, s)
    return _value([known, _pitch(p)], None if rise is None else math.hypot(math.dist(s.start, s.end), rise))


def roof_totals(model: BimModel, name: str) -> RoofTotals:
    """A closed roof only (raises ValueError else). A total is missing when one of its parts is, and when a roof closed in doubt holds none of them:
    nothing read is not nought."""
    roof = model.roofs[name]
    if roof.room is not None:
        raise ValueError(f"{name} is a room's ceiling: ceiling_quantities.ceiling_totals")
    if not roof.closed:
        raise ValueError(f"roof {name} is not closed: nothing says its slopes cover it")
    whole = [Value(0.0, roof.basis, roof.question)] + ([Value(0.0, Basis.ASSUMED, roof.closed_with)] if roof.closed_with else [])
    parts = [p for p in model.roof_parts.values() if p.roof == name]
    slopes = [p for p in parts if p.kind == "slope"]
    sides: dict[str, list[Value]] = {k: [] for k in SIDE_KINDS}
    for p in slopes:
        for n, s in enumerate(p.sides):
            v, plan = side_length(model, p.id, n), math.dist(s.start, s.end)
            twice = min(plan, sum(k for _, k in roof_rules.shared_with(p, s, slopes))) if s.kind in SHARED_SIDES else 0.0
            sides[s.kind].append(v if v.number is None else Value(v.number * (1 - twice / plan / 2), v.basis, v.question))
    flat = _sum(whole, [slope_plan_area(model, p.id) for p in parts if p.kind == "flat"])
    if roof.closed_with and not slopes:
        none = Value(None, Basis.MISSING, roof.closed_with)
        return RoofTotals(none, none, flat if any(p.kind == "flat" for p in parts) else none, dict.fromkeys(SIDE_KINDS, none))
    return RoofTotals(_sum(whole, [slope_area(model, p.id) for p in slopes]), _sum(whole, [slope_plan_area(model, p.id) for p in slopes]),
                      flat, {k: _sum(whole, v) for k, v in sides.items()})


def _pitch(p: RoofPart) -> Value:
    if p.pitch is None:
        raise ValueError(f"{p.id} is a {p.kind}: only a slope has a pitch")
    return p.pitch


def _sum(whole: list[Value], values: list[Value]) -> Value:
    return _value([*whole, *values], None if any(v.number is None for v in values) else sum(v.number for v in values))


def _value(inputs: list[Value], number: float | None) -> Value:
    """`number` with the weakest basis of its inputs: missing, assumed, then calculated."""
    weak = [v for b in (Basis.MISSING, *(b for b in UNANSWERED if b is not Basis.MISSING), Basis.BY_EYE, Basis.SAID) for v in inputs if v.basis is b]
    return Value(number, weak[0].basis, weak[0].question) if weak else Value(number, Basis.CALCULATED)
