"""The BIM model's rules, one function each (design: architecture/design/bim-model.md, tolerances fixed there).

Each rule returns a `Refused` when it is broken, else None. `near` gives the ids of walls within 1 m of a point or
a line, nearest first. D17 numbers in brackets.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Collection, Mapping, Sequence
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import (
    FRAMES,
    LEAVES,
    OPENING_KINDS,
    OPENING_SHAPES,
    SPANS,
    STATUSES,
    TYPE_USES,
    UNANSWERED,
    Basis,
    DimensionString,
    Line,
    Opening,
    OpeningIn,
    Pt,
    Question,
    Refused,
    Source,
    StoreyIn,
    Value,
    Wall,
    WallIn,
    WallType,
    WallTypeIn,
)

JOIN_M = 0.010               # ends this close meet (rules 1 and 4)
MIN_FACE_M = 0.010
PARALLEL_DEG = 0.5           # rule 4
STEADY_M = 0.005             # rule 6: thickness at the two ends
UNEVEN_PCT = 10.0            # rule 6: over STEADY_M, up to this share of the average thickness: held, but only as assumed. No cap for thick walls (W1.520)
UNEVEN = ("Slightly uneven walls, held at their average thickness, and walls a hair thinner or thicker than a wall may be: is each one wall, as thick as "
          "that all along?")
THICK_M = (0.100, 0.600)     # rule 2: a new outside wall, or one whose status nobody has said or asked about
THICK_INSIDE_M = (0.050, 0.600)     # rule 2: a new inside wall, or one of that kind (W1.228)
THICK_EXISTING_M = (0.050, 1.000)   # rule 2: an existing wall, inside or outside (W1.228); also where the status is asked about (W1.299, W1.578)
GRID_MOST_M = 0.005          # rule 2: a measured thickness outside its range by one step of its sheet's grid, never more than this, is held as assumed (W1.354)
THICKEST_M = 1.500            # rule 2: an existing wall with both faces on drawn lines; the list asks of it (W1.578)
TYPE_THICK_M = 0.025         # type-thickness: one drawn line at 1:100
BESIDE_GAP_M = 0.150         # lining-is-wall: body to body
OWN_WALL_GAP_M = 0.010       # lining-is-wall: up to this gap `own_wall` does not help
BESIDE_SHARE = 0.5           # lining-is-wall: along more than this share of the new wall
BESIDE_DEG = 5.0             # lining-is-wall: a rough trace is seldom exactly parallel
PRINTED_PCT = 1.0            # rule 3
CLEAR_M = 0.001              # rule 4: bodies overlap when closer than half the thicknesses less this
OVERLAP_M = 0.010            # rule 4: along more than this
CHAIN_PER_PART_M = 0.001     # rule 7
AREA_M2 = (10.0, 2000.0)     # rule 5
STOREY_H_M = (2.0, 6.0)      # storey-height: floor to floor (bim-model.md, "Storeys and wall heights")
STACK_M = 0.010              # storeys-stack: a floor this far into the storey below still stacks
WALL_H_M = (0.0, 15.0)       # wall-height: above 0, at most 15 m
TALLER_M = 0.010             # wall-taller: a wall this much taller than its storey still fits
FOOT_BELOW_M = 1.0           # wall-foot: a wall's foot is at most this far below its storey's floor level
LEAF_SCALED_M = 0.025       # leaf-size: over a hole measured off the plan; over any other hole OPENING_FIT_M
OPENING_FIT_M = 0.010        # opening-in-wall, opening-in-height, openings-overlap: this much over still fits
EPS = 1e-9                   # float noise on every tolerance

Near = Callable[[Pt | Line], tuple[str, ...]]


def source_missing(source: Source) -> Refused | None:
    if source.drawing.strip() and source.page >= 1 and source.how.strip():
        return None
    return Refused("source-missing", "Every element needs its source: drawing, page and how it was measured.",
                   {}, (), "Give the drawing, its page (from 1) and how the element was measured.")


def basis_unanswered(measured: Sequence[tuple[str, Basis, str | None]], questions: Collection[str]
                     ) -> Refused | None:
    """An assumed or missing number carries the id of a question the BIM model holds; a number the estimator said, the id
    of one that is answered (bim-model.md)."""
    for name, basis, question in measured:
        if basis in UNANSWERED and (question is None or question not in questions):
            known = "no question id" if question is None else f"question {question}, which is not asked"
            return Refused("basis-unanswered", f"The {name} is {basis.value} with {known}.", {}, (),
                           "Ask the question first (BimModel.ask: cause, storey, ids), then give its id.")
        held = questions.get(question) if basis is Basis.SAID and isinstance(questions, Mapping) else None
        if basis is Basis.SAID and (held is None or held.answer is None):
            return Refused("basis-unanswered", f"The {name} is said by the estimator, and question {question} holds no answer.", {}, (),
                           "Put the answer on its question first (BimModel.answer), then give the question's id.")
    return None


def value_shape(name: str, v: Value) -> Refused | None:
    """A missing value has no number; every other value has a finite one."""
    if v.basis is Basis.MISSING:
        if v.number is not None:
            return bad_geometry(f"The {name} is missing but has a number.", {"value": v.number},
                        "A missing value has no number: give the number with its basis, or none.")
        return None
    if v.number is None or not math.isfinite(v.number):
        return bad_geometry(f"The {name} has no finite number.", {"value": math.nan if v.number is None else v.number},
                    "Give the number, or mark it missing with a question.")
    return None


def bad_geometry(message: str, numbers: dict[str, float], hint: str) -> Refused:
    return Refused("bad-geometry", message, numbers, (), hint)


def bad_wall_geometry(w: WallIn) -> Refused | None:
    if w.basis is Basis.MISSING:
        return bad_geometry("A wall's faces cannot be missing: a wall offered has points.", {},
                    "Offer the wall when its faces are measured; raise a question for a wall not drawn.")
    for name, v in (("printed length", w.printed_length), ("wall's height", w.height), ("wall's foot", w.foot_below),
                    ("wall's thickness", w.thickness)):
        if v is not None:
            bad_value = value_shape(name, v)
            if bad_value:
                return bad_value
    if w.status is not None and w.status not in STATUSES:
        return bad_geometry(f"The wall's status is '{w.status}'; it is 'new' or 'existing', or none.", {},
                    "A wall to be removed is not held: list it in the run report. Not told: none, with a question.")
    if w.spans is not None and (w.spans not in SPANS or w.height is None):
        return bad_geometry(f"The wall spans '{w.spans}' needs a height and is 'storeys' or 'gable'.", {},
                    "Say spans only for a wall taller than its storey, and give the wall's height.")
    values = [c for line in (w.face_a, w.face_b) for p in line for c in p]
    if w.grid_step is not None:
        if not w.grid_step > 0:
            return bad_geometry("The step of the sheet's grid is not above zero.", {"grid_step": w.grid_step}, "Say none where no step was measured.")
        values.append(w.grid_step)
    bad = [v for v in values if not math.isfinite(v)]
    if bad:
        return bad_geometry("A wall number is not finite.", {"value": bad[0]}, "Measure the faces again.")
    for face in (w.face_a, w.face_b):
        if g.length(face) < MIN_FACE_M:
            return bad_geometry("A wall face is shorter than 10 mm.", {"face_length": g.length(face)},
                        "A face is two different points; measure it again.")
    t = (g.distance_to_line(w.face_b[0], w.face_a) + g.distance_to_line(w.face_b[1], w.face_a)) / 2
    if t <= EPS:
        return bad_geometry("The two faces lie on one line: the wall has no thickness.", {"thickness": t},
                    "Give the wall's two faces, one on each side.")
    printed = None if w.printed_length is None else w.printed_length.number
    if printed is not None and printed <= 0:
        return bad_geometry("The printed length is not above 0.", {"printed": printed},
                    "Read the printed dimension again, or give none.")
    return None


def bad_dimension_geometry(d: DimensionString) -> Refused | None:
    for name, v in [("overall dimension", d.overall)] + [(f"chain part {i + 1}", c) for i, c in enumerate(d.chain)]:
        bad_value = value_shape(name, v)
        if bad_value:
            return bad_value
    values = [v.number for v in (d.overall, *d.chain) if v.number is not None]
    if len(d.chain) < 2:
        return bad_geometry("A chain needs two parts or more.", {"parts": float(len(d.chain))},
                    "Give every part of the chain, in order.")
    low = [v for v in values if v <= 0]
    if low:
        return bad_geometry("A dimension is not above 0.", {"value": low[0]}, "Read the dimension string again.")
    return None


def bad_storey_geometry(s: StoreyIn) -> Refused | None:
    if not s.name.strip():
        return bad_geometry("A storey needs a name.", {}, "Name the storey as the drawings do (00, 01, Ground floor).")
    if s.part is not None and not s.part.strip():
        return bad_geometry("A storey's part has a blank name.", {},
                    "Name the part as the drawings do (main block, wing), or give none.")
    return value_shape("floor level", s.floor_level) or value_shape("storey height", s.height)


def storey_unknown(storey: str, storeys: Collection[str]) -> Refused | None:
    if storey in storeys:
        return None
    return Refused("storey-unknown", f"Storey {storey} is not in the BIM model; add it first.", {}, (),
                   "Add the storey (BimModel.add_storey: name, floor level, height), then its elements.")


def storey_twice(name: str, storeys: Collection[str]) -> Refused | None:
    if name not in storeys:
        return None
    return Refused("storey-twice", f"Storey {name} is already in the BIM model.", {}, (),
                   "Each storey is added once: check its name, or that it was read twice.")


def storey_height(height: float | None) -> Refused | None:
    """A storey is 2.0 to 6.0 m floor to floor (bim-model.md gives why)."""
    lo, hi = STOREY_H_M
    if height is None or lo - EPS <= height <= hi + EPS:
        return None
    return Refused("storey-height", f"The storey is {height:.3f} m floor to floor (2.0 to 6.0 m).",
                   {"height": height, "min": lo, "max": hi}, (),
                   "Check the level marks and the scale: a ceiling void, a mm-for-m slip, or two storeys read as one.")


def storeys_stack(new: StoreyIn, storeys: Sequence[StoreyIn]) -> Refused | None:
    """Within one part of the building: sorted by floor level, each floor is at or above the floor below plus that
    storey's height, within 10 mm. Each part has its own stack, so storeys of other parts are not looked at.
    Storeys whose level or height is missing wait."""
    known = [s for s in (*storeys, new) if s.part == new.part
             and s.floor_level.number is not None and s.height.number is not None]
    if not any(s is new for s in known):
        return None
    known.sort(key=lambda s: s.floor_level.number)
    for below, above in pairwise(known):
        top = below.floor_level.number + below.height.number
        overlap = top - above.floor_level.number
        if overlap > STACK_M + EPS and (new is below or new is above):
            other = above if new is below else below
            return Refused("storeys-stack", f"Storey {above.name}'s floor at {above.floor_level.number:.3f} m is "
                           f"{overlap * 1000:.0f} mm inside storey {below.name} (top {top:.3f} m).",
                           {"floor_level": above.floor_level.number, "below_top": top, "overlap": overlap}, (other.name,),
                           "Check both storeys' floor levels and heights on the elevations and sections.")
    return None


def thickness_judged(w: WallIn) -> Refused | None:
    """A thickness the AI judged (not printed, not measured) is assumed, with a question; never scaled."""
    if not w.thickness_judged:
        return None
    if w.thickness is not None and w.thickness.basis is Basis.ASSUMED:
        return None
    got = "no thickness" if w.thickness is None else f"basis {w.thickness.basis.value}"
    return Refused("thickness-judged", f"A thickness the AI judged is assumed, with a question; this one has {got}.",
                   {}, (), "Give the judged thickness as assumed and ask its question; scaled means measured.")


def wall_height(height: float | None, axis: Line, near: Near) -> Refused | None:
    """A wall's own height is above 0 and at most 15 m."""
    lo, hi = WALL_H_M
    if height is None or lo + EPS < height <= hi + EPS:
        return None
    return Refused("wall-height", f"The wall is {height:.3f} m high (above 0, at most 15 m).",
                   {"height": height, "min": lo, "max": hi}, near(axis),
                   "Check the level marks and the scale on the elevation or section.")


def wall_taller(height: float | None, storey_h: float | None, spans: str | None, axis: Line, near: Near
                ) -> Refused | None:
    """A wall is not taller than its storey, unless it spans storeys or is a gable."""
    if height is None or storey_h is None or spans is not None or height <= storey_h + TALLER_M + EPS:
        return None
    return Refused("wall-taller", f"The wall is {height:.3f} m high; its storey is {storey_h:.3f} m.",
                   {"height": height, "storey_height": storey_h}, near(axis),
                   "Say spans 'storeys' or 'gable' if it is taller; else check the height and the storey.")


def storeys_under(storey: StoreyIn, storeys: Sequence[StoreyIn]) -> list[str]:
    """The storeys of the same part with a known floor level below this storey's (by more than 10 mm)."""
    level = storey.floor_level.number
    return [s.name for s in storeys if s.part == storey.part and s.name != storey.name and level is not None
            and s.floor_level.number is not None and s.floor_level.number < level - STACK_M - EPS]


def deepest_foot(storey: StoreyIn, storeys: Sequence[StoreyIn]) -> float:
    """The deepest foot `wall-foot` allows a wall on this storey: 0 where a storey of its part lies below, else
    1.0 m. A foot not read yet is taken at this depth by `opening-in-height`."""
    return 0.0 if storeys_under(storey, storeys) else FOOT_BELOW_M


def wall_foot(foot: float | None, storey: StoreyIn, storeys: Sequence[StoreyIn], axis: Line, near: Near
              ) -> Refused | None:
    """A wall's foot is at its storey's floor level or up to 1.0 m below it (a garage door's threshold, a step down
    at an outside door), and only where no storey of its part lies below: there the strip is that storey's wall."""
    if foot is None:
        return None
    if foot < -EPS or foot > FOOT_BELOW_M + EPS:
        return Refused("wall-foot", f"The wall's foot is {foot:.3f} m below its storey's floor level (0 to 1.0 m).",
                       {"foot_below": foot, "min": 0.0, "max": FOOT_BELOW_M}, near(axis),
                       "Give how far the foot is below the floor level, 0 or more; a deeper wall is a wall of the "
                       "storey below or a wall below ground, not this one.")
    under = storeys_under(storey, storeys)
    if foot > EPS and under:
        return Refused("wall-foot", f"The wall's foot is {foot:.3f} m below the floor of storey {storey.name}, but "
                       f"storey {under[0]} lies below it: that strip is a wall of the storey below.",
                       {"foot_below": foot}, near(axis),
                       "Give a foot below the floor level only on the lowest storey of its part.")
    return None


def storey_under_feet(new: StoreyIn, storeys: dict[str, StoreyIn], walls: Sequence[Wall],
                      openings: Sequence[Opening]) -> Refused | None:
    """`wall-foot` for a storey added after the walls above it (W1.229): it does not lie below a storey of its part
    that holds a wall whose foot is below its floor. A foot not read yet waits, unless an opening in the wall fits
    only a foot below the floor (`opening-in-height`, with no foot allowed): then that foot is certain."""
    for w in walls:
        above = storeys[w.storey]
        if w.foot_below is None or not storeys_under(above, [new]):
            continue
        numbers, ids = {}, ()
        if w.foot_below.number is None:
            wall_h = (w.height if w.height is not None else above.height).number
            for o in openings:
                lower = opening_in_height(o, wall_h, w, 0.0) if o.wall == w.id else None
                if lower:
                    numbers, ids = lower.numbers, (w.id, o.id)
                    what = f"opening {o.id} in wall {w.id} needs a foot"
                    break
        elif w.foot_below.number > EPS:
            low = [x for x in walls if x.storey == w.storey and x.foot_below is not None
                   and x.foot_below.number is not None and x.foot_below.number > EPS]
            numbers, ids = {"foot_below": w.foot_below.number}, tuple(x.id for x in low[:5])
            what = f"wall {w.id}'s foot is {w.foot_below.number:.3f} m"
        if ids:
            return Refused("wall-foot", f"Storey {new.name} lies below storey {above.name}, where {what} below the "
                           "floor: that strip would be a wall of both storeys.",
                           {**numbers, "floor_level": new.floor_level.number,
                            "level_above": above.floor_level.number}, ids,
                           "Check both floor levels and the storeys' part. Add the storeys lowest first: a wall "
                           "above another storey stands on its own floor.")
    return None


def parts_apart(group: Sequence[StoreyIn]) -> Refused | None:
    """Storeys that close together are one floor of the building: each named once, each of another part."""
    names = [s.name for s in group]
    twice = next((n for n in names if names.count(n) > 1), None)
    if twice is not None:
        return Refused("parts-apart", f"Storey {twice} is named twice in one close.", {}, (),
                       "Name each storey of the floor once.")
    seen: dict[str | None, str] = {}
    for s in group:
        if s.part in seen:
            part = "the unnamed part" if s.part is None else f"part '{s.part}'"
            return Refused("parts-apart", f"Storeys {seen[s.part]} and {s.name} are both of {part}; one floor has "
                           "one storey of each part.", {}, (seen[s.part], s.name),
                           "Two storeys of one part stack; they close apart. Check each storey's part.")
        seen[s.part] = s.name
    return None


def floor_levels(group: Sequence[StoreyIn]) -> Refused | None:
    """Storeys that close together sit on one floor level, within 10 mm. A level that is missing waits (it carries
    its own question)."""
    known = [s for s in group if s.floor_level.number is not None]
    if len(known) < 2:
        return None
    low = min(known, key=lambda s: s.floor_level.number)
    high = max(known, key=lambda s: s.floor_level.number)
    diff = high.floor_level.number - low.floor_level.number
    if diff <= STACK_M + EPS:
        return None
    return Refused("floor-levels", f"Storey {high.name}'s floor at {high.floor_level.number:.3f} m is "
                   f"{diff * 1000:.0f} mm above storey {low.name}'s ({low.floor_level.number:.3f} m); storeys that "
                   "close together sit on one floor level.",
                   {"low": low.floor_level.number, "high": high.floor_level.number, "diff": diff},
                   (low.name, high.name),
                   "Check both floor levels on the sections. A part on another level is another floor of its part; "
                   "a stepped floor is not held yet.")


def storey_closed(storey: str, closed: frozenset[str] | set[str]) -> Refused | None:
    if storey not in closed:
        return None
    return Refused("storey-closed", f"Storey {storey} is closed; it takes no more elements.", {}, (),
                   "Add every element of a storey before closing it.")


def faces_parallel(face_a: Line, face_b: Line, near: Near) -> Refused | None:
    """(6) One rule for a wall short or long, thin or thick (W1.520): the thickness at its two ends differs by 5 mm at most, or by a share of the average
    (`uneven`)."""
    t0, t1 = _ends(face_a, face_b)
    most = max(STEADY_M, (t0 + t1) / 2 * UNEVEN_PCT / 100)
    if abs(t0 - t1) <= most + EPS:
        return None
    numbers = {"angle_deg": g.angle_between_deg(face_a, face_b), "thickness_start": t0, "thickness_end": t1}
    if t1 < 0:
        return Refused("faces-parallel", "The wall's two faces cross.", numbers, near(face_a), "Check both faces belong to one wall.")
    return Refused("faces-parallel", f"The wall's thickness runs from {t0 * 1000:.0f} to {t1 * 1000:.0f} mm "
                   f"(most {most * 1000:.0f} mm apart).", numbers, near(face_a),
                   "Check both faces belong to one wall: a thickening, a pier, a splay or a lining is another element.")


def uneven(face_a: Line, face_b: Line) -> bool:
    """(6) The ends differ by more than 5 mm: a wall `faces_parallel` lets by is then held at its average thickness, assumed, with a question."""
    t0, t1 = _ends(face_a, face_b)
    return abs(t0 - t1) > STEADY_M + EPS


def _ends(face_a: Line, face_b: Line) -> tuple[float, float]:
    """The wall's thickness at the two ends of face b; the second is below zero where that end lies on the other side of face a: the faces cross."""
    d = g.sub(face_a[1], face_a[0])
    t0, t1 = (g.cross(d, g.sub(p, face_a[0])) / g.length(face_a) for p in face_b)
    return (-t0, -t1) if t0 < 0 or t0 == 0 > t1 else (t0, t1)


def new_range(external: bool) -> tuple[float, float]:
    """(2) How thick a new wall may be."""
    return THICK_M if external else THICK_INSIDE_M


def thickness_range(w: WallIn, questions: Collection[str]) -> tuple[float, float]:
    """(2) The range depends on where the wall is and on its status: thin stud partitions and thick old walls are
    real, and the thickest only where both its faces are measured on drawn lines (W1.578). While its status is asked about, a wall
    may be as thick as an old one (W1.299), and as thin (W1.578)."""
    if w.status == "existing" or w.status is None and w.status_question in questions:
        return THICK_EXISTING_M[0], THICKEST_M if w.basis is Basis.SCALED else THICK_EXISTING_M[1]
    return new_range(w.external)


def sure_range(w: WallIn, questions: Collection[str]) -> tuple[float, float]:
    """(2) Within it a wall is as sure as it was measured. One beyond an end of it by no more than its sheet's grid is at that limit: held, and assumed
    (`in_noise`), also where the wider range of a wall that is asked about would take it as it is (W1.578)."""
    lo, hi = thickness_range(w, questions)
    return (lo if w.status == "existing" else new_range(w.external)[0]), min(hi, THICK_EXISTING_M[1])


def in_noise(t: float, limits: tuple[float, float], step: float | None) -> bool:
    """(2) A measured thickness outside its range, but by no more than one step of its own sheet's grid: the drawing cannot say on
    which side of the limit it lies. No step measured: never. The limits do not move, and the cap is not the caller's (W1.354)."""
    out = max(limits[0] - t, t - limits[1])
    return step is not None and EPS < out <= min(step, GRID_MOST_M) + EPS


def thickness(t: float, limits: tuple[float, float], axis: Line, near: Near) -> Refused | None:
    """(2) Thickness within the range for this kind of wall (`thickness_range`)."""
    lo, hi = limits
    if lo - EPS <= t <= hi + EPS:
        return None
    return Refused("thickness", f"The wall is {t * 1000:.0f} mm thick ({lo * 1000:.0f} to {hi * 1000:.0f} mm).",
                   {"thickness": t, "min": lo, "max": hi}, near(axis),
                   "Check the scale, and that both faces are this wall's (not a lining or a frame).")


def printed_length(measured: float, printed: float | None, axis: Line, near: Near) -> Refused | None:
    """(3) Axis length = printed dimension within 1%."""
    if printed is None:
        return None
    pct = abs(measured - printed) / printed * 100
    if pct <= PRINTED_PCT + EPS:
        return None
    return Refused("printed-length", f"The wall measures {measured:.3f} m; the drawing prints {printed:.3f} m "
                   f"({pct:.1f}% off, most 1%).", {"measured": measured, "printed": printed, "diff_pct": pct},
                   near(axis), "Check the wall's ends, the scale, and whether the dimension is to the axis.")


def no_crossing(axis: Line, t: float, others: Sequence[Wall], near: Near) -> Refused | None:
    """(4) The axis crosses no other wall's axis; a parallel wall's body does not lie on another's."""
    for o in others:
        oaxis = (o.start, o.end)
        p = g.crossing_point(axis, oaxis)
        if p is not None and min(math.dist(p, e) for e in axis) > JOIN_M and \
                min(math.dist(p, e) for e in oaxis) > JOIN_M:
            return Refused("no-crossing", f"The wall crosses {o.id} at ({p[0]:.3f}, {p[1]:.3f}).",
                           {"x": p[0], "y": p[1]}, near(p),
                           "Walls meet at their ends; check where each wall stops.")
    for o in others:
        oaxis = (o.start, o.end)
        if g.angle_between_deg(axis, oaxis) > PARALLEL_DEG + EPS:
            continue
        gap = (g.distance_to_line(axis[0], oaxis) + g.distance_to_line(axis[1], oaxis)) / 2
        d = g.sub(oaxis[1], oaxis[0])
        olen = math.hypot(*d)
        u = (d[0] / olen, d[1] / olen)
        s0, s1 = sorted(g.dot(g.sub(e, oaxis[0]), u) for e in axis)
        overlap = min(s1, olen) - max(s0, 0.0)
        if gap < (t + o.thickness) / 2 - CLEAR_M - EPS and overlap > OVERLAP_M + EPS:
            return Refused("no-crossing", f"The wall lies on {o.id}: {gap * 1000:.0f} mm apart along "
                           f"{overlap:.3f} m.", {"gap": gap, "overlap": overlap}, near(axis),
                           "One wall read twice, or a wall and its lining: keep one.")
    return None


def _is_new_inside(w: WallIn | Wall) -> bool:
    return w.status == "new" and not w.external


def _is_lining_host(w: WallIn | Wall) -> bool:
    """A wall a new lining may stand against: existing, outside, or not said."""
    return w.external or w.status != "new"


def _run_beside(partition: Line, pt: float, host: Line, ht: float) -> tuple[float, tuple[float, float]] | None:
    """The gap between the two bodies, and the part of the partition (metres from its start) that lies beside the
    host, when the two run the same way with a gap of 150 mm or less; None when they do not."""
    if g.angle_between_deg(partition, host) > BESIDE_DEG + EPS:
        return None
    d, plen = g.sub(partition[1], partition[0]), g.length(partition)
    u = (d[0] / plen, d[1] / plen)
    ends = sorted((g.dot(g.sub(e, partition[0]), u), g.cross(u, g.sub(e, partition[0]))) for e in host)
    (s0, off0), (s1, off1) = ends
    lo, hi = max(s0, 0.0), min(s1, plen)
    if hi <= lo:
        return None
    off = off0 + (off1 - off0) * ((lo + hi) / 2 - s0) / (s1 - s0)      # how far apart, halfway along the shared run
    gap = abs(off) - (pt + ht) / 2
    return (gap, (lo, hi)) if gap <= BESIDE_GAP_M + EPS else None


def _reads_as_lining(partition: WallIn | Wall, p_axis: Line, pt: float, hosts, held: Wall | None) -> Refused | None:
    """The refusal when the partition runs beside the hosts (each a wall, its axis, its thickness) along more than
    half its length; `held` is the partition when it is in the BIM model already: the refusal then names it."""
    runs = []
    for h, h_axis, ht in hosts:
        run = _run_beside(p_axis, pt, h_axis, ht)
        if run and (run[0] <= OWN_WALL_GAP_M + EPS or not (partition.own_wall or h.own_wall)):
            runs.append((run[0], run[1], getattr(h, "id", None)))
    along, top = 0.0, -math.inf
    for lo, hi in sorted(r[1] for r in runs):
        along += max(0.0, hi - max(lo, top))
        top = max(top, hi)
    length = g.length(p_axis)
    if along <= length * BESIDE_SHARE + EPS:
        return None
    gap = min(r[0] for r in runs)
    beside = [r[2] for r in sorted(runs, key=lambda r: r[0])]                # None: the wall being offered
    ids = ([] if held is None else [held.id]) + [i for i in beside if i is not None]
    return Refused("lining-is-wall", f"{'A new inside wall' if held is None else f'New inside wall {held.id}'} runs "
                   f"beside {', '.join(i or 'the wall offered' for i in beside[:5])} along {along:.3f} m of its "
                   f"{length:.3f} m, {gap * 1000:.0f} mm off: it reads as a lining.",
                   {"gap": gap, "along": along, "length": length}, tuple(ids[:5]),
                   "Offer it as a lining of that wall. If it is a wall of its own with a space behind it, look "
                   "at it twice and say own_wall.")


def lining_is_wall(w: WallIn, axis: Line, t: float, others: Sequence[Wall]) -> Refused | None:
    """A new inside wall does not run beside an existing, outside or not-said wall along more than half its length
    with a gap of 150 mm or less: it is that wall's lining. Over 10 mm it passes when either of the two says
    `own_wall`. Both orders: also when such a wall comes after the new one. A host read in pieces counts as one."""
    held = [(o, (o.start, o.end), o.thickness) for o in others]
    if _is_new_inside(w):
        return _reads_as_lining(w, axis, t, [h for h in held if _is_lining_host(h[0])], None)
    if not _is_lining_host(w):
        return None
    for o, o_axis, ot in held:                       # the wall offered may be the last piece of a held wall's host
        if not _is_new_inside(o) or _run_beside(o_axis, ot, axis, t) is None:
            continue
        refused = _reads_as_lining(o, o_axis, ot, [h for h in held if _is_lining_host(h[0])] + [(w, axis, t)], o)
        if refused:
            return refused
    return None


def lining_is_wall_across(walls: Sequence[Wall]) -> Refused | None:
    """`lining-is-wall` over the storeys that close together (W1.229): on add each wall was judged on its own storey
    only, so a new partition of one part beside a wall of another part is judged when the parts meet."""
    hosts = [(h, (h.start, h.end), h.thickness) for h in walls if _is_lining_host(h)]
    for p in walls:
        refused = _reads_as_lining(p, (p.start, p.end), p.thickness, hosts, p) if _is_new_inside(p) else None
        if refused:
            return refused
    return None


def bad_wall_type(t: WallTypeIn) -> Refused | None:
    if not t.mark.strip():
        return bad_geometry("A wall type needs a mark.", {}, "Give the mark as printed, or the legend row's number (row 1).")
    if t.use not in TYPE_USES or t.frame not in FRAMES:
        return bad_geometry(f"The wall type's use is '{t.use}' and its frame '{t.frame}'.", {},
                    f"Use: {', '.join(TYPE_USES)}. Frame: {', '.join(FRAMES)}.")
    if t.thickness is None:
        return None
    bad_value = value_shape("type's thickness", t.thickness)
    if bad_value is None and t.thickness.number is not None and t.thickness.number <= 0:
        return bad_geometry("The wall type's thickness is not above 0.", {"thickness": t.thickness.number},
                    "Read the legend row again, or give no thickness.")
    return bad_value


def type_twice(t: WallTypeIn, held: Sequence[WallType]) -> Refused | None:
    """One type for each mark and use; case and outer spaces do not make a new mark."""
    for o in held:
        if (o.mark.strip().casefold(), o.use) == (t.mark.strip().casefold(), t.use):
            return Refused("type-twice", f"Wall type '{t.mark}' ({t.use}) is already held as {o.id}.", {}, (o.id,),
                           "The same legend read from two drawings: use the type held. If the two rows differ, ask.")
    return None


def type_unknown(w: WallIn, held: dict[str, WallType]) -> Refused | None:
    if w.type is None or (w.type in held and held[w.type].use == "partition"):
        return None
    why = "is not in the BIM model" if w.type not in held else "is a lining's type"
    return Refused("type-unknown", f"Wall type {w.type} {why}.", {}, (),
                   "Add the type first (BimModel.add_wall_type), or pick a partition's type; a lining is no wall.")


def type_unanswered(w: WallIn, questions: Collection[str]) -> Refused | None:
    """A new inside wall says its type, or carries the question that it has none."""
    if not _is_new_inside(w) or w.type is not None or w.type_question in questions:
        return None
    return Refused("type-unanswered", "A new inside wall has no type and no question about it.", {}, (),
                   "Give its type (T id), or ask the question (BimModel.ask) and give its id.")


def status_unanswered(w: WallIn, questions: Collection[str]) -> Refused | None:
    """An inside wall says whether it is new or existing, or carries the question that it does not."""
    if w.external or w.status is not None or w.status_question in questions:
        return None
    return Refused("status-unanswered", "An inside wall is neither new nor existing, with no question about it.", {},
                   (), "Give its status, or ask the question (BimModel.ask) and give its id.")


def inside_height(w: WallIn) -> Refused | None:
    """An inside wall gives its own height, or `missing` with a question; never its storey's by default: a partition
    seldom stops where the storey does."""
    if w.external or w.height is not None:
        return None
    return Refused("inside-height", "An inside wall gives no height of its own.", {}, (),
                   "Give the printed height, or a missing Value with its question; the storey's height is not used.")


def type_thickness(t: float | None, type_t: float | None, axis: Line, near: Near) -> Refused | None:
    """The wall's thickness is within 25 mm of its type's; waits when either is not there."""
    if t is None or type_t is None or abs(t - type_t) <= TYPE_THICK_M + EPS:
        return None
    return Refused("type-thickness", f"The wall is {t * 1000:.0f} mm thick; its type is {type_t * 1000:.0f} mm "
                   "(most 25 mm apart).", {"thickness": t, "type_thickness": type_t, "diff": abs(t - type_t)},
                   near(axis), "Check the tag, the faces and the scale: another type, or a wall and its lining.")


def chain_sum(d: DimensionString) -> Refused | None:
    """(7) The chain's parts sum to the overall dimension, within 1 mm per part. Runs only when every number is
    there (a missing part already carries its question)."""
    numbers = [v.number for v in (d.overall, *d.chain)]
    if any(n is None for n in numbers):
        return None
    overall, total = numbers[0], sum(numbers[1:])
    diff = total - overall
    if abs(diff) <= CHAIN_PER_PART_M * len(d.chain) + EPS:
        return None
    return Refused("chain-sum", f"The chain sums to {total:.3f} m; the overall dimension is {overall:.3f} m.",
                   {"chain_sum": total, "overall": overall, "diff": diff}, (),
                   "Read each part again: a part missed or read twice, or the overall read wrong.")


def bad_question(cause: str, storey: str, elements: Sequence[str]) -> Refused | None:
    if cause.strip() and storey.strip() and all(e.strip() for e in elements):
        return None
    return Refused("bad-question", "A question needs a cause, a storey, and ids that are not blank.", {}, (),
                   "Name the cause in words, the storey, and the ids it covers.")


def bad_answer(question: str, said: str, questions: Mapping[str, Question]) -> Refused | None:
    """An answer has words and goes on a question held, which has no other answer yet."""
    held = questions.get(question)
    if held is not None and said.strip() and held.answer in (None, said):
        return None
    why = "is not asked" if held is None else "is answered already" if said.strip() else "has a blank answer"
    return Refused("bad-answer", f"Question {question} {why}.", {}, (),
                   "Give the id of a question held and the answer in words. A changed answer: build the BIM model again.")


def walls_close(storey: str, walls: Sequence[Wall], near: Near) -> Refused | list[tuple[Pt, Wall]]:
    """(1) The external walls make one loop: 3 or more, each end meets exactly one other end, one loop.
    Returns the loop when they do: each corner, in order, with the wall that runs from it to the next corner."""
    if len(walls) < 3:
        return Refused("walls-close", f"Storey {storey} has {len(walls)} external walls; a loop needs 3 or more.",
                       {"walls": float(len(walls))}, (), "Add every external wall of the storey, then close it.")
    ends = [(i, k, (w.start, w.end)[k]) for i, w in enumerate(walls) for k in (0, 1)]
    met: dict[tuple[int, int], tuple[int, int]] = {}
    for i, k, p in ends:
        others = [(j, m, q) for j, m, q in ends if j != i]
        joined = [(j, m) for j, m, q in others if math.dist(p, q) <= JOIN_M + EPS]
        if len(joined) != 1:
            numbers = {"x": p[0], "y": p[1], "ends_met": float(len(joined))}
            if not joined:
                numbers["gap"] = min(math.dist(p, q) for _, _, q in others)
                msg = f"An end of {walls[i].id} at ({p[0]:.3f}, {p[1]:.3f}) meets no other wall's end."
                hint = "A wall missing, or read too short: look along the gap."
            else:
                msg = f"An end of {walls[i].id} meets {len(joined)} other ends; a loop meets one."
                hint = "An extra external wall, or one read twice."
            return Refused("walls-close", msg, numbers, near(p), hint)
        met[(i, k)] = joined[0]
    loops, seen, corners = 0, set(), []
    for start in range(len(walls)):
        if start in seen:
            continue
        loops += 1
        i, k = start, 0                       # walk from wall `start`, its start end
        while i not in seen:
            seen.add(i)
            if loops == 1:
                corners.append(((walls[i].start, walls[i].end)[k], walls[i]))
            i, k = met[(i, 1 - k)]
    if loops > 1:
        return Refused("walls-close", f"Storey {storey}'s external walls make {loops} loops; one is expected.",
                       {"loops": float(loops), "walls": float(len(walls))}, (),
                       "Check which loop is the building: another may be a garage, a scale bar or a key plan.")
    return corners


def loose_ends(walls: Sequence[Wall]) -> list[tuple[Pt, float | None]]:
    """The ends of these walls that meet no other wall's end, by the join of `walls_close`, each with how far the nearest other such end is; None: there is
    none. It refuses nothing: it says what an open ring lacks. Which end belongs to which it does not say, as a wall may be missing between them."""
    ends = [(i, p) for i, w in enumerate(walls) for p in (w.start, w.end)]
    loose = [(i, p) for i, p in ends if all(j == i or math.dist(p, q) > JOIN_M + EPS for j, q in ends)]
    return [(p, min((math.dist(p, q) for j, q in loose if j != i), default=None)) for i, p in loose]


def each_part_in_loop(group: Sequence[str], loop: Sequence[tuple[Pt, Wall]]) -> Refused | None:
    """(1) Every storey named in one close has an external wall in the floor's loop: a part that adds no wall to
    the loop is not part of that floor's outline, and must not close on another part's walls."""
    owners = {w.storey for _, w in loop}
    for name in group:
        if name not in owners:
            return Refused("walls-close", f"Storey {name} has no external wall in the loop of {' + '.join(group)}.",
                           {"walls": float(len(loop))}, (),
                           "Add the part's external walls first, or close the floor without this storey.")
    return None


def footprint_area(storey: str, area: float, near: Near, corner: Pt) -> Refused | None:
    """(5) The area inside the external walls' axes is 10 to 2,000 m2."""
    lo, hi = AREA_M2
    if lo - EPS <= area <= hi + EPS:
        return None
    return Refused("footprint-area", f"Storey {storey}'s footprint is {area:.1f} m2 (10 to 2,000 m2).",
                   {"area": area, "min": lo, "max": hi}, near(corner),
                   "Check the scale first; then that the loop is the building, not a detail.")


# ---- openings in walls (W1.216; bim-model.md, "Openings in walls") -------------------------------------------

def wall_unknown(wall: str, walls: Collection[str]) -> Refused | None:
    if wall in walls:
        return None
    return Refused("wall-unknown", f"Wall {wall} is not in the BIM model; an opening sits in a wall held.", {}, (),
                   "Add the wall first and give its id; an opening whose wall was refused is a question.")


def bad_opening_geometry(o: OpeningIn) -> Refused | None:
    if o.kind not in OPENING_KINDS:
        return bad_geometry(f"An opening is a window, a door or an opening with neither, not '{o.kind}'.", {},
                            f"Kind: {', '.join(OPENING_KINDS)}.")
    if o.shape not in OPENING_SHAPES:
        return bad_geometry(f"An opening's shape is rectangle or arched, not '{o.shape}'.", {},
                    "Say arched for an arched head; any other shape is a question.")
    if o.leaf not in LEAVES:
        return bad_geometry(f"The door's leaf is '{o.leaf}'.", {}, f"Leaf: {', '.join(LEAVES)}.")
    if o.kind != "door" and (o.leaf != "not said" or o.leaf_size is not None):
        return bad_geometry(f"The {o.kind} is given a leaf; only a door has one.", {},
                            "Say door, or give no leaf and no leaf size.")
    if o.status is not None and o.status not in STATUSES:
        return bad_geometry(f"The opening's status is '{o.status}'; it is 'new' or 'existing', or none.", {},
                            "One to be removed is not held: list it in the run report. Not told: none, with a question.")
    if (o.mark is not None and not o.mark.strip()) or not o.fire.strip():
        return bad_geometry("The opening's mark or fire rating is blank.", {},
                            "Give it as printed. No tag: no mark. No rating told: 'not said'.")
    for name, v in [*opening_values(o), *leaf_values(o)]:
        bad_value = value_shape(name, v)
        if bad_value:
            return bad_value
    return None


def opening_values(o: OpeningIn | Opening) -> list[tuple[str, Value]]:
    return [("opening's offset", o.offset), ("opening's sill", o.sill), ("opening's width", o.width),
            ("opening's height", o.height)]


def leaf_values(o: OpeningIn) -> list[tuple[str, Value]]:
    if o.leaf_size is None:
        return []
    return [("leaf's width", o.leaf_size.width), ("leaf's height", o.leaf_size.height)]


def size_judged(o: OpeningIn) -> Refused | None:
    """A size the AI judged from a picture (not printed, not measured) is assumed, with a question."""
    if not o.size_judged:
        return None
    for name, v in (("width", o.width), ("height", o.height)):
        if v.basis is not Basis.ASSUMED:
            return Refused("size-judged", f"An opening size the AI judged is assumed, with a question; the {name} "
                           f"has basis {v.basis.value}.", {}, (o.wall,),
                           "Give the judged width and height as assumed and ask their question; scaled means "
                           "measured.")
    return None


def arched_head(o: OpeningIn, questions: set[str] | frozenset[str]) -> Refused | None:
    """An arched opening is held as its rectangle to the crown, so it carries a question the BIM model holds."""
    if o.shape != "arched" or (o.shape_question is not None and o.shape_question in questions):
        return None
    known = "no question" if o.shape_question is None else f"question {o.shape_question}, which is not asked"
    return Refused("arched-head", f"An arched opening is held as a rectangle to its crown, with a question; this "
                   f"one has {known}.", {}, (o.wall,),
                   "Ask the question first (BimModel.ask: arched head, the storey, ids), then give its id.")


def opening_size(o: OpeningIn) -> Refused | None:
    """Width and height are above 0."""
    for name, v in (("width", o.width), ("height", o.height)):
        if v.number is not None and v.number <= EPS:
            return Refused("opening-size", f"The opening's {name} is {v.number:.3f} m; it must be above 0.",
                           {name: v.number}, (o.wall,), "Read the size again, on the schedule or the elevation.")
    return None


def opening_status_unanswered(o: OpeningIn, w: Wall, questions: Collection[str]) -> Refused | None:
    """An opening in an inside wall says whether it is new or existing, or carries the question that it does not, as
    the wall does (W1.254). One in an outside wall may say neither."""
    if w.external or o.status is not None or o.status_question in questions:
        return None
    return Refused("status-unanswered", f"An opening in inside wall {w.id} is neither new nor existing, with no "
                   "question about it.", {}, (w.id,),
                   "Give its status, or ask the question (BimModel.ask) and give its id.")


def leaf_size(o: OpeningIn) -> Refused | None:
    """A leaf's sides are above 0, and it is not wider or taller than its hole: within 10 mm, or 25 mm where that side
    of the hole was measured off the plan. A sliding leaf runs past its hole, so only the first holds. A number that is
    missing waits; the other side is still checked (W1.254)."""
    if o.leaf_size is None:
        return None
    for name, leaf, hole in (("width", o.leaf_size.width, o.width), ("height", o.leaf_size.height, o.height)):
        if leaf.number is None:
            continue
        if leaf.number <= EPS:
            return Refused("leaf-size", f"The leaf's {name} is {leaf.number:.3f} m; it must be above 0.",
                           {f"leaf_{name}": leaf.number}, (o.wall,), "Read the leaf's size again.")
        fit = LEAF_SCALED_M if hole.basis is Basis.SCALED else OPENING_FIT_M
        if o.leaf != "sliding" and hole.number is not None and leaf.number > hole.number + fit + EPS:
            return Refused("leaf-size", f"The leaf's {name} is {leaf.number:.3f} m in a hole of {hole.number:.3f} m.",
                           {f"leaf_{name}": leaf.number, name: hole.number}, (o.wall,),
                           "Check the schedule row is this door's, and which printed size is the leaf's and which "
                           "the hole's.")
    return None


def wall_runs(w: Wall) -> list[tuple[float, float]]:
    """Where an opening may lie along the wall, metres from `Wall.start` along its axis: the axis itself, then each
    face as measured. A face that runs past the axis at an outside corner starts below 0 or ends past the length."""
    runs = [(0.0, w.length)]
    ux, uy = (w.end[0] - w.start[0]) / w.length, (w.end[1] - w.start[1]) / w.length
    for face in (w.face_a, w.face_b):
        if face is not None:
            s = sorted((p[0] - w.start[0]) * ux + (p[1] - w.start[1]) * uy for p in face)
            runs.append((s[0], s[1]))
    return runs


def opening_in_wall(o: OpeningIn, w: Wall) -> Refused | None:
    """The opening lies within the wall's axis or within one of its two faces, within 10 mm (W1.219): the offset is
    along the axis from the wall's start, so an opening on a face that runs past the axis at an outside corner
    starts below 0 or ends past the wall's length. It lies within one of the three whole; one as long as its wall
    or its face fits. Each number that is there is checked on its own: an offset outside every face or a width
    longer than the longest of them is refused even while the other is missing."""
    start, width = o.offset.number, o.width.number
    end = None if start is None or width is None else start + width
    runs = wall_runs(w)
    lo, hi = min(a for a, _ in runs), max(b for _, b in runs)
    longest = max(b - a for a, b in runs)
    fit = OPENING_FIT_M + EPS
    numbers = {k: v for k, v in (("offset", start), ("width", width), ("end", end)) if v is not None}
    numbers.update({"wall_length": w.length, "reach_from": lo, "reach_to": hi})
    reach = f"the wall's faces reach from {lo:.3f} to {hi:.3f} m"
    if start is not None and start < lo - fit or start is not None and start > hi + fit:
        where = f"starts at {start:.3f} m; {reach}"
    elif width is not None and width > longest + fit:
        where = f"is {width:.3f} m wide; the wall's longest face is {longest:.3f} m"
    elif end is not None and not any(a - fit <= start and end <= b + fit for a, b in runs):
        where = f"runs from {start:.3f} to {end:.3f} m, within neither the axis nor one face; {reach}"
    else:
        return None
    return Refused("opening-in-wall", f"The opening is not within wall {w.id}: it {where}.", numbers, (w.id,),
                   "Check which wall it sits in, and the offset along the axis from the wall's start; an opening "
                   "across two walls is two openings or a question.")


def opening_in_height(o: OpeningIn | Opening, wall_h: float | None, w: Wall, deepest: float = FOOT_BELOW_M
                      ) -> Refused | None:
    """The sill is at or above the wall's foot and the head at or below the wall's head, within 10 mm. Sill and head
    are above the storey's floor level; the wall's foot is at it, or `foot_below` it (W1.219), so a sill may be
    below 0 down to the foot. Each number that is there is checked on its own: a sill above the wall's head or a
    height taller than the wall's face is refused even while the other is missing. A wall height that is missing
    waits. A foot that is missing is taken at `deepest`, the deepest `wall-foot` allows on the wall's storey
    (`deepest_foot`: 1.0 m, or 0 where a storey of its part lies below), so what could fit waits and what cannot fit
    any allowed foot is refused."""
    sill, height = o.sill.number, o.height.number
    foot = 0.0 if w.foot_below is None else w.foot_below.number
    if foot is None:
        foot = deepest               # a foot not read yet: nothing may sit below the deepest foot `wall-foot` allows
    if sill is not None and sill < -foot - OPENING_FIT_M - EPS:
        numbers = {"sill": sill} if w.foot_below is None else {"sill": sill, "wall_foot": -foot}
        return Refused("opening-in-height", f"The opening's sill is {-foot - sill:.3f} m below the foot of wall "
                       f"{w.id}.", numbers, (w.id,),
                       "Check the sill level and the storey: the opening may sit on the storey below, or the wall's "
                       "foot may be below the floor level (give it on the wall).")
    if wall_h is None:
        return None
    head = None if sill is None or height is None else sill + height
    fit = wall_h + OPENING_FIT_M + EPS
    numbers = {k: v for k, v in (("sill", sill), ("height", height), ("head", head)) if v is not None}
    numbers["wall_height"] = wall_h
    if w.foot_below is not None:
        numbers["wall_foot"] = -foot
    if sill is not None and sill > fit:
        what = f"sill at {sill:.3f} m is"
    elif height is not None and height > fit + foot:
        what = f"height of {height:.3f} m is"
    elif head is not None and head > fit:
        what = f"head at {head:.3f} m is"
    else:
        return None
    return Refused("opening-in-height", f"The opening's {what} above the head of wall {w.id} ({wall_h:.3f} m).",
                   numbers, (w.id,), "Check the sill and the height, the drawing's scale, and the wall's height.")


def openings_overlap(o: OpeningIn, others: Sequence[Opening]) -> Refused | None:
    """Two openings in one wall do not overlap (by more than 10 mm each way). When a number up the wall is not
    there, overlap along the wall alone refuses: the same opening read twice is the common slip."""
    a = _span(o.offset, o.width)
    if a is None:
        return None
    for p in others:
        b = _span(p.offset, p.width)
        if b is None:
            continue
        along = min(a[1], b[1]) - max(a[0], b[0])
        if along <= OPENING_FIT_M + EPS:
            continue
        va, vb = _span(o.sill, o.height), _span(p.sill, p.height)
        up = None if va is None or vb is None else min(va[1], vb[1]) - max(va[0], vb[0])
        if up is not None and up <= OPENING_FIT_M + EPS:
            continue
        numbers = {"overlap_along": along}
        if up is not None:
            numbers["overlap_up"] = up
        return Refused("openings-overlap", f"The opening overlaps {p.id} in wall {o.wall} along {along:.3f} m.",
                       numbers, (p.id, o.wall), "One opening read twice, or a wrong offset: keep one, or measure "
                       "the offsets again.")
    return None


def _span(start: Value, size: Value) -> tuple[float, float] | None:
    if start.number is None or size.number is None:
        return None
    return start.number, start.number + size.number
