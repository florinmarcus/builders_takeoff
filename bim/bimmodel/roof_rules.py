"""The BIM model's rules on roofs, one function each (design: architecture/design/bim-model-roof.md, "The checks").

Each returns a `Refused` when it is broken, else None. Plane geometry on plan, metres; a pitch is in degrees.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Iterator, Mapping, Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import UNANSWERED, Basis, Pt, Refused
from bim.bimmodel.roof_elements import LEVEL_SIDES, ROOF_PARTS, SHARED_SIDES, SIDE_KINDS, Roof, RoofIn, RoofPart, RoofPartIn, RoofSide
from bim.bimmodel.rules import bad_geometry, value_shape

PITCH_DEG = (5.0, 75.0)
LEVEL_DEG = 2.0
MEET_DEG = 2.0
OVERLAP_M2 = 0.05
COVER_SHARE, COVER_M2 = 0.01, 0.5
SHARED_SHARE, SHARED_M = 0.05, 0.3
SAME_LINE_M = 0.02
TOUCH_M = 0.001


# ---- geometry of a slope ----------------------------------------------------------------------------------------

def fall(p: RoofPartIn) -> Pt | None:
    """The way a slope falls on plan, a unit vector: square to its longest level side. None: it has no level side."""
    level = [s for s in p.sides if s.kind in LEVEL_SIDES]
    if not level:
        return None
    s = max(level, key=lambda s: math.dist(s.start, s.end))
    out = _outward(p, s)
    return out if s.kind == "eaves" else (-out[0], -out[1])


def _outward(p: RoofPartIn, s: RoofSide) -> Pt:
    """Square to the side, out of the part."""
    d, n = g.sub(s.end, s.start), math.dist(s.start, s.end)
    turn = 1 if _signed([q.start for q in p.sides]) > 0 else -1
    return (d[1] / n * turn, -d[0] / n * turn)


def _signed(points: Sequence[Pt]) -> float:
    return sum(g.cross(a, points[(i + 1) % len(points)]) for i, a in enumerate(points))


def rise_along(p: RoofPartIn, s: RoofSide) -> float | None:
    """How far the slope rises from the side's start to its end, metres. None: no pitch, or no known fall."""
    f = fall(p)
    if f is None or p.pitch is None or p.pitch.number is None:
        return None
    return -math.tan(math.radians(p.pitch.number)) * g.dot(g.sub(s.end, s.start), f)


def shared_with(p: RoofPart, s: RoofSide, others: Sequence[RoofPart]) -> Iterator[tuple[RoofPart, float]]:
    """The slopes across a side that call it the same, each with the length they share."""
    for o in others:
        if o.id != p.id and o.kind == "slope":
            along = sum(_together(s, t) for t in o.sides if t.kind == s.kind)
            if along > SAME_LINE_M:
                yield o, along


def _together(s: RoofSide, t: RoofSide) -> float:
    """The length two sides share, when they lie on one line."""
    line = (s.start, s.end)
    if max(g.distance_to_line(q, line) for q in (t.start, t.end)) > SAME_LINE_M:
        return 0.0
    n = math.dist(*line)
    a, b = sorted(g.dot(g.sub(q, s.start), g.sub(s.end, s.start)) / n for q in (t.start, t.end))
    return max(0.0, min(b, n) - max(a, 0.0))


def pitch_beside(pitch: float, along: RoofSide, falls: Pt, beside: Pt) -> float | None:
    """The pitch of a slope that falls `falls`, from the slope across the side `along`, which falls `beside` at `pitch`. None where
    the side does not say: a ridge, or the two slopes rise opposite ways along it."""
    d = g.sub(along.end, along.start)
    own, other = g.dot(d, falls), g.dot(d, beside)
    if min(abs(own), abs(other)) < math.sin(math.radians(LEVEL_DEG)) * math.hypot(*d) or own * other < 0:
        return None
    return math.degrees(math.atan(math.tan(math.radians(pitch)) * other / own))


# ---- the rules --------------------------------------------------------------------------------------------------

def bad_roof_geometry(r: RoofIn) -> Refused | None:
    if not r.name.strip():
        return bad_geometry("A roof has no name.", {}, "Give the roof a name.")
    if r.basis is Basis.MISSING or not r.outline:
        return bad_geometry("A roof's outline is missing.", {}, "Hold no roof: ask for its outline.")
    return next((bad for loop in r.outline if (bad := _bad_loop(loop, "roof's outline"))), None)


def bad_part_geometry(p: RoofPartIn) -> Refused | None:
    if p.kind not in ROOF_PARTS:
        return bad_geometry(f"A roof part of kind {p.kind!r}.", {}, f"One of {', '.join(ROOF_PARTS)}.")
    if p.basis is Basis.MISSING:
        return bad_geometry("A roof part's outline is missing.", {}, "Hold no part: ask for its outline.")
    if bad := [s.kind for s in p.sides if s.kind not in SIDE_KINDS]:
        return bad_geometry(f"A side of kind {bad[0]!r}.", {}, f"One of {', '.join(SIDE_KINDS)}.")
    if (p.kind == "slope") != (p.pitch is not None):
        return bad_geometry(f"A {p.kind} {'needs a pitch, or a missing one with a question' if p.kind == 'slope' else 'has no pitch'}.", {}, "Only a slope has a pitch.")
    if p.pitch is not None and (refused := value_shape("pitch", p.pitch)):
        return refused
    for i, s in enumerate(p.sides):
        if math.dist(s.end, p.sides[(i + 1) % len(p.sides)].start) > TOUCH_M:
            return bad_geometry("A part's sides do not run on from each other.", {"x": s.end[0], "y": s.end[1]}, "Give the sides in order round the part.")
    return _bad_loop([s.start for s in p.sides], f"{p.kind}'s outline")


def _bad_loop(points: Sequence[Pt], what: str) -> Refused | None:
    n = len(points)
    if n < 3 or not all(math.isfinite(c) for q in points for c in q):
        return bad_geometry(f"The {what} needs 3 corners, every one a finite point.", {"corners": float(n)}, "Give every corner, in order.")
    sides = [(points[i], points[(i + 1) % n]) for i in range(n)]
    for i, s in enumerate(sides):
        if math.dist(*s) <= TOUCH_M or any(j - i not in (1, n - 1) and g.segment_distance(s, sides[j]) <= TOUCH_M for j in range(i + 1, n)):
            return bad_geometry(f"The {what} touches or crosses itself near ({s[0][0]:.3f}, {s[0][1]:.3f}).", {"x": s[0][0], "y": s[0][1]}, "Give the sides in order round it.")
    if g.shoelace_area(list(points)) < OVERLAP_M2:
        return bad_geometry(f"The {what} has next to no area.", {"area": g.shoelace_area(list(points))}, "Pick its sides again.")
    return None


def roof_twice(name: str, roofs: Collection[str]) -> Refused | None:
    return Refused("roof-twice", f"Roof {name} is held already.", {}, (), "One roof of a name.") if name in roofs else None


def roof_open(name: str, roofs: Mapping[str, Roof]) -> Refused | None:
    if name not in roofs:
        return Refused("roof-unknown", f"No roof {name} is held.", {}, (), "Add the roof first (add_roof).")
    if roofs[name].closed:
        return Refused("roof-closed", f"Roof {name} is closed.", {}, (), "Add every part before the roof is closed.")
    return None


def roof_part_on(p: RoofPartIn, held: Sequence[RoofPart]) -> Refused | None:
    if p.on is None:
        return None
    dormer = next((o for o in held if o.id == p.on and o.kind == "dormer"), None)
    if dormer is None:
        return Refused("roof-part-on", f"{p.on} is no dormer held on this roof.", {}, (), "Add the dormer first, then its slopes.")
    outside, _ = g.area_where([[_points(p)], [dormer.points]], lambda i: i[0] and not i[1])
    if p.kind not in ("slope", "flat") or outside > OVERLAP_M2:
        return Refused("roof-part-on", f"{outside:.2f} m2 of the {p.kind} lies outside the dormer {p.on}.", {"outside": outside}, (p.on,), "Only a slope or a flat is on a dormer, inside its outline.")
    return None


def slope_pitch(p: RoofPartIn) -> Refused | None:
    if p.pitch is None or p.pitch.number is None or PITCH_DEG[0] <= p.pitch.number <= PITCH_DEG[1]:
        return None
    return Refused("slope-pitch", f"The pitch is {p.pitch.number:.1f} degrees ({PITCH_DEG[0]:g} to {PITCH_DEG[1]:g}).", {"pitch": p.pitch.number, "min": PITCH_DEG[0], "max": PITCH_DEG[1]}, (),
                   "Less is a flat roof, more is a wall: look at the pitch again.")


def slope_level(p: RoofPartIn) -> Refused | None:
    if p.kind != "slope":
        return None
    level = [(s.start, s.end) for s in p.sides if s.kind in LEVEL_SIDES]
    if not level:
        return Refused("slope-level", "The slope has no ridge, eaves or top, so nothing says which way it falls.", {}, (), "Say which of its sides is level.")
    longest = max(level, key=g.length)
    turn = max(g.angle_between_deg(longest, s) for s in level)
    if turn <= LEVEL_DEG:
        return None
    return Refused("slope-level", f"Two level sides of the slope are {turn:.1f} degrees apart.", {"angle_deg": turn, "max": LEVEL_DEG}, (), "A flat slope's ridge and eaves run the same way: two slopes in one, or a hip called eaves?")


def side_kind(p: RoofPartIn) -> Refused | None:
    """A slope falls away from its ridges, hips and tops, and to its valleys and eaves."""
    f = fall(p) if p.kind == "slope" else None
    least = math.sin(math.radians(LEVEL_DEG))
    for s in p.sides if f else ():
        to = g.dot(f, _outward(p, s))
        if (s.kind in ("ridge", "hip", "top") and to > -least) or (s.kind in ("valley", "eaves") and to < least):
            return Refused("side-kind", f"The side near ({s.start[0]:.2f}, {s.start[1]:.2f}) is called {s.kind}, and the slope does not fall {'to' if s.kind in ('valley', 'eaves') else 'away from'} it.",
                           {"x": s.start[0], "y": s.start[1]}, (), "A side kind is wrong: a slope falls away from ridge, hip and top, and to valley and eaves. Along it: verge or other.")
    return None


def parts_overlap(p: RoofPartIn, held: Sequence[RoofPart]) -> Refused | None:
    lying = ("slope", "flat")
    for o in held:
        if o.on == p.on and (p.kind in lying) == (o.kind in lying):
            shared = g.shared_area([_points(p)], [o.points])
            if shared > OVERLAP_M2:
                return Refused("parts-overlap", f"The {p.kind} and {o.id} share {shared:.2f} m2.", {"shared": shared}, (o.id,), "One place read twice, or a side picked one line too far?")
    return None


def roof_cover(r: Roof, parts: Sequence[RoofPart]) -> Refused | None:
    lying = [[p.points] for p in parts if p.kind in ("slope", "flat") and p.on is None]
    whole = g.area_where([r.outline], all)[0]
    most = max(COVER_SHARE * whole, COVER_M2)
    for said, wanted in (("of the outline is in no slope or flat", lambda i: i[0] and not any(i[1:])), ("of its slopes and flats is outside the outline", lambda i: not i[0] and any(i[1:]))):
        area, at = g.area_where([r.outline, *lying], wanted)
        if area > most and at:
            return Refused("roof-cover", f"{area:.2f} m2 {said}, near ({at[0]:.2f}, {at[1]:.2f}).", {"area": area, "x": at[0], "y": at[1], "max": most}, (), "A part is missing, or a side is picked one line off.")
    return None


def sides_shared(parts: Sequence[RoofPart]) -> Refused | None:
    for p in parts:
        for s in p.sides if p.kind == "slope" else ():
            if s.kind not in SHARED_SIDES:
                continue
            n = math.dist(s.start, s.end)
            on = next((o for o in parts if o.id == p.on), None)
            along = sum(k for _, k in shared_with(p, s, parts)) + (sum(_together(s, t) for t in on.sides) if on else 0.0)
            if n - along > max(SHARED_SHARE * n, SHARED_M):
                return Refused("sides-shared", f"{n - along:.2f} m of a {s.kind} of {p.id} has no slope on its other side that says so, near ({s.start[0]:.2f}, {s.start[1]:.2f}).",
                               {"alone": n - along, "length": n, "x": s.start[0], "y": s.start[1]}, (p.id,), "Give both slopes the same line and the same kind there.")
    return None


def slopes_meet(parts: Sequence[RoofPart]) -> Refused | None:
    """Along a side two slopes share, both rise the same."""
    for p, o, by in off_pitch(parts):
        if by > MEET_DEG:
            return Refused("slopes-meet", f"{p.id} and {o.id} do not meet along the side they share: one pitch is {by:.1f} degrees off what the other gives.", {"off_deg": by, "max": MEET_DEG}, (p.id, o.id),
                           "One of the two pitches is wrong, or the side is not theirs. Not sure which: hold one as assumed, with a question.")
    return None


def off_pitch(parts: Sequence[RoofPart]) -> Iterator[tuple[RoofPart, RoofPart, float]]:
    """For each two slopes that share a side and both have a sure pitch: how many degrees the first is off what the second gives."""
    sure = {p.id: p for p in parts if p.kind == "slope" and p.pitch and p.pitch.number is not None and p.pitch.basis not in UNANSWERED}
    for p in sure.values():
        for s in p.sides:
            for o, _ in shared_with(p, s, list(sure.values())) if s.kind in ("hip", "valley") else ():
                gives = pitch_beside(o.pitch.number, s, fall(p), fall(o))
                yield p, o, 90.0 if gives is None else abs(gives - p.pitch.number)


def _points(p: RoofPartIn) -> list[Pt]:
    return [s.start for s in p.sides]
