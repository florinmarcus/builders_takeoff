"""A roof read off its sheets, offered to the BIM model (design: architecture/design/bim-reader-job.md, "Roofs"). Plain code.

What the BIM model refuses is said back, for the AI to pick again; what still stands at the end becomes a question. Few questions, grouped:
one for the shape, one for dormers whose own roof is not read, and one for each different doubt on a pitch. The AI's picks are never sure by
themselves: all that rests on them is `assumed`, with the one question on the shape, until a person says yes or picks the sides.
"""
from __future__ import annotations

import copy
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

from bim.bimmodel import BimModel, RoofIn, RoofPart, RoofPartIn, RoofSide, Source, Value
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import UNANSWERED, Basis, Refused
from bim.bimmodel.roof_elements import SHARED_SIDES
from bim.bimmodel.roof_rules import MEET_DEG, TOUCH_M, fall, off_pitch, pitch_beside, roof_cover, shared_with, sides_shared
from bim.reader.job.pitches import PitchRead
from bim.reader.job.roof_sides import STANDING, Part, RoofPicks

ROOF = "roof"                 # stands for the storey in a question: a roof has none
SHAPE = "Part of the roof's shape is not sure. Do these slopes, and their sides, look right?"
IS_THIS = "Is this the roof? The AI picked its shape, line by line, and nobody has checked it yet: look at the picture of its slopes and their sides."
BARE = "The dormers' own roofs are not read, so they are in no area. What are their sizes and pitch?"
NO_PITCH = PitchRead(None, Basis.MISSING, "", "no sheet given shows its pitch")
BESIDE_M = 0.05               # how far across a side its neighbour is looked for
ON_M = 0.02                   # a corner this near a line is on it
STEP_M = 0.1                  # how finely a side is walked for what lies across it


@dataclass(frozen=True)
class Pitch:
    value: Value
    how: str                  # what it was read from, or worked out from
    beside: str | None = None  # the slope it was worked out from


@dataclass(frozen=True)
class RoofReport:
    held: dict[str, str]              # the AI's name of a part -> its id in the BIM model
    problems: tuple[str, ...]         # what to pick again; none: the shape is sure


@dataclass(frozen=True)
class NotHeld:
    """The parts the AI named that the BIM model does not hold, for the checks of the whole roof: each one's fault is said already."""
    refused: tuple[RoofPart, ...]     # slopes and flats with an outline: they count as if they lay there
    unplaced: tuple[str, ...]         # those with no outline, or said to be on a dormer they are not on, by the AI's name: a gap may be one of them
    lost_slope: frozenset[str | None]  # where a slope with no outline belongs: a dormer's id, or None for the roof itself
    sizes: Mapping[str, float | None]  # every one of them, dormers and chimneys too, and its area on plan; None: no outline


def offer_roof(model: BimModel, name: str, picks: RoofPicks, pitches: Mapping[str, PitchRead], source: Source, *, person: bool = False) -> RoofReport:
    """Adds the roof and closes it. Whatever is in doubt is held with a question, never left out in silence. `person`: a person picked the sides, or
    said yes to them; else they are the AI's, and a guess."""
    shape = SHAPE if person else IS_THIS
    _, short = _put(copy.deepcopy(model), name, picks, pitches, source, person, shape)       # a trial, so that the one question on the shape can say where the roof is short
    return _put(model, name, picks, pitches, source, person, shape + short)[0]


def _put(model: BimModel, name: str, picks: RoofPicks, pitches: Mapping[str, PitchRead], source: Source, person: bool, shape: str) -> tuple[RoofReport, str]:
    """The adds and the close, with `shape` as the one question on the shape. Also where the roof is short, in words for a person."""
    problems = list(picks.problems)
    refused = None
    if picks.outline:
        doubt = None if person and not picks.outline_guessed else _ask(model, shape, name)
        refused = _bad(model.add_roof(RoofIn(name, picks.outline, source, Basis.ASSUMED if doubt else Basis.SCALED, doubt)))
    if refused or not picks.outline:
        _ask(model, "The roof's outline could not be read. Is there a clearer roof plan?", name)
        return RoofReport({}, (*problems, *([f"outline: {_said(refused)}"] if refused else []))), ""

    parts = {p.name: p for p in sorted(picks.parts, key=lambda p: (p.kind == "slope", p.on is not None))}       # a dormer before its slopes
    slopes = {n: _offer(name, p, _sides(p, picks.parts), source) for n, p in parts.items() if p.kind == "slope"}
    settled = _pitches(model, name, slopes, pitches)
    offers: dict[str, RoofPartIn] = {}
    for p in parts.values():
        offer = slopes.get(p.name) or _offer(name, p, _sides(p, ()), source)
        if pitch := settled.get(p.name):
            offer = replace(offer, pitch=pitch.value, source=replace(source, how=f"{source.how}; pitch: {pitch.how}"))
        if p.guessed or not person:
            offer = replace(offer, basis=Basis.ASSUMED, question=_ask(model, shape, name, *([f"{name}:{p.name}"] if p.guessed else [])))
        offers[p.name] = offer
    held: dict[str, str] = {}
    dormers = {p.name for p in (*picks.parts, *picks.no_shape) if p.kind == "dormer"}
    no_shape = [replace(p, on=p.on if p.on in dormers else None) for p in picks.no_shape if p.kind not in STANDING]
    not_held, unplaced = [], [p.name for p in no_shape if p.on is None]
    sizes: dict[str, float | None] = {p.name: None for p in picks.no_shape}

    def leave_out(p: Part, misplaced: bool) -> None:
        sizes[p.name] = g.shoelace_area(list(p.corners))
        if p.kind not in STANDING:
            not_held.append(RoofPart(**vars(replace(offers[p.name], on=held.get(p.on) or (p.on and f"{p.on}, not held"))), id=f"refused {p.name}"))
            unplaced.extend([p.name] if misplaced else [])
    for p in parts.values():
        if p.on is not None and p.on not in held:
            leave_out(p, p.on not in dormers)
            problems.append(f"{p.name}: it is on {p.on}, which is not a dormer that is held")
            continue
        offer = offers[p.name]
        if p.kind == "dormer" and not _has_a_roof(model, offer, [offers[o.name] for o in parts.values() if o.on == p.name]):
            offer = replace(offer, basis=Basis.ASSUMED, question=_ask(model, BARE, f"{name}:{p.name}"))      # it takes area off and gives none back
        got = model.add_roof_part(replace(offer, on=held.get(p.on)))
        if isinstance(got, Refused):
            problems.append(f"{p.name}: {_said(got)}{_named(got, held)}")
            leave_out(p, got.rule == "roof-part-on")
        else:
            held[p.name] = got.id
    left = NotHeld(tuple(not_held), tuple(unplaced), frozenset(held.get(p.on) for p in no_shape if p.kind != "flat" and (p.on is None or p.on in held)), sizes)
    gap = _gap(model, name, left, picks.outline_short)
    problems += _close(model, name, shape, gap, bool(problems) or _guessed(picks), left, held)
    return RoofReport(held, tuple(problems)), _short(model, name, gap, left)


def _guessed(picks: RoofPicks) -> bool:
    return picks.outline_guessed or any(p.guessed for p in picks.parts)


def _parts(model: BimModel, name: str) -> list[RoofPart]:
    return [p for p in model.roof_parts.values() if p.roof == name]


def _has_a_roof(model: BimModel, dormer: RoofPartIn, own: Sequence[RoofPartIn]) -> bool:
    """Whether the BIM model would hold any of a dormer's own slopes: tried on a copy, for the dormer is held before them.
    A dormer that is refused itself takes nothing off, so nothing is asked of it."""
    trial = copy.deepcopy(model)
    on = trial.add_roof_part(dormer)
    return isinstance(on, Refused) or any(trial.add_roof_part(replace(o, on=on.id)).accepted for o in own)


def _offer(roof: str, p: Part, sides: tuple[RoofSide, ...], source: Source) -> RoofPartIn:
    return RoofPartIn(roof, p.kind, sides, source, Basis.SCALED, on=p.on)


def _sides(p: Part, parts: Sequence[Part]) -> tuple[RoofSide, ...]:
    """The part's sides with their kinds. One drawn line can be a ridge for a while and then the edge of a flat: a ridge or a top is cut where
    another part has a corner on it, and each piece is what lies across it says."""
    out = []
    for i, s in enumerate(p.sides):
        a, b = p.corners[i], p.corners[(i + 1) % len(p.corners)]
        if s.kind not in ("ridge", "top"):
            out.append(RoofSide(a, b, s.kind))
            continue
        beside = [o for o in parts if o is not p and o.on == p.on and o.kind in ("slope", "flat")]
        on = {c for o in beside for c in o.corners if g.distance_to_segment(c, (a, b)) <= ON_M and min(math.dist(c, a), math.dist(c, b)) > ON_M}
        cuts = [a, *sorted(on, key=lambda c: math.dist(a, c)), b]
        pieces: list[RoofSide] = []
        for c, d in zip(cuts, cuts[1:], strict=False):
            if d != b and math.dist(c, d) <= ON_M:
                continue
            kind = _across(p, (pieces[-1].end if pieces else a, d), s.kind, beside)
            if pieces and pieces[-1].kind == kind:
                pieces[-1] = RoofSide(pieces[-1].start, d, kind)
            else:
                pieces.append(RoofSide(pieces[-1].end if pieces else a, d, kind))
        out += pieces
    return tuple(out)


def _across(p: Part, piece: tuple[tuple[float, float], tuple[float, float]], kind: str, beside: Sequence[Part]) -> str:
    """A flat across a level top makes it a `top`; a slope that has the same line as its own level top makes it a `ridge`."""
    mid = g.midpoint(*piece)
    out = [q for q in _both_ways(*piece) if not g.point_in(q, [p.corners])]
    for o in beside if len(out) == 1 else ():
        if g.point_in(out[0], [o.corners]):
            if o.kind == "flat":
                return "top"
            if any(s.kind in ("ridge", "top") and g.distance_to_segment(mid, (o.corners[i], o.corners[(i + 1) % len(o.corners)])) <= ON_M for i, s in enumerate(o.sides)):
                return "ridge"
    return kind


def _both_ways(a: tuple[float, float], b: tuple[float, float]) -> list[tuple[float, float]]:
    """A point just off the middle of a line, on each side of it."""
    n, mid = math.dist(a, b), g.midpoint(a, b)
    return [(mid[0] - (b[1] - a[1]) / n * k, mid[1] + (b[0] - a[0]) / n * k) for k in (BESIDE_M, -BESIDE_M)]


def _close(model: BimModel, name: str, shape: str, gap: Refused | None, doubted: bool, left: NotHeld, held: Mapping[str, str]) -> list[str]:
    """Closed as it is when nothing is wrong, else with a question on its shape. The pitches were settled before. A close with a question runs no check on
    the cover or the shared sides, so for a roof in doubt both are asked by the reader, each by itself: the first does not hide the second."""
    refused = [_counted(gap, left), _alone(model, name, left)] if doubted else [_bad(model.close_roof(name))]
    if not (doubted or any(refused)):
        return []
    again = _bad(model.close_roof(name, _ask(model, shape, name)))
    return [f"whole roof: {_said(r)}{_named(r, held)}" for r in (*refused, again) if r]


# ---- the whole roof, with parts that are not held ---------------------------------------------------------------

def _gap(model: BimModel, name: str, left: NotHeld, outline_short: bool) -> Refused | None:
    """What `roof-cover` refuses when each refused part counts as if it lay there: its own gap is its fault, said already."""
    roof = model.roofs[name]
    bad = roof_cover(roof, [*_parts(model, name), *left.refused])
    if bad is None:
        return None
    says = [bad.message]
    if not _inside(bad, roof):
        says += ["This may be a loop of the outline that could not be made."] if outline_short else []
    elif left.unplaced:
        says.append(f"All or part of this may be {' or '.join(left.unplaced)}, which could not be placed.")
    return replace(bad, message=" ".join(says))


def _inside(gap: Refused, roof: RoofIn) -> bool:
    """Whether it is the outline that is not covered; else slopes lie outside it."""
    return g.point_in((gap.numbers["x"], gap.numbers["y"]), roof.outline)


def _counted(gap: Refused | None, left: NotHeld) -> Refused | None:
    """For the AI: which refused parts the gap counts as if they lay there."""
    says = [f"{p.id.removeprefix('refused ')} is counted here as if it lay there, but it was refused and is not held." for p in left.refused if p.on is None]
    return gap and replace(gap, message=" ".join([gap.message, *says]))


def _short(model: BimModel, name: str, gap: Refused | None, left: NotHeld) -> str:
    """For the person, after the question on the shape: the gap, then each part that is not held, once. One the gap may be is named there already."""
    says = [f"In metres on the plan: {gap.message}"] if gap else []
    bare = gap is not None and _inside(gap, model.roofs[name])
    counted = {p.id.removeprefix("refused ") for p in left.refused if p.on is None} if gap and not bare else set()
    for n, area in left.sizes.items():
        if not (bare and n in left.unplaced):
            how = ", not counted in the gap above" if bare else ", counted above as if it lay there" if n in counted else ""
            says.append(f"{n} is not held in the roof: {'no outline of it could be made' if area is None else f'{area:.2f} m2 on plan{how}'}.")
    return "".join(f" {s}" for s in says)


def _alone(model: BimModel, name: str, left: NotHeld) -> Refused | None:
    """What `sides-shared` refuses, but for a side that is alone only because its neighbour is not held. Such a neighbour is stood in for by one that agrees
    with every side along it: a refused part all round, and a slope with no outline wherever a side has nothing across it."""
    parts = _parts(model, name)
    stand_ins = [replace(p, id=f"{p.id}, {kind}", sides=tuple(replace(s, kind=kind) for s in p.sides if math.dist(s.start, s.end) > TOUCH_M))
                 for p in left.refused if p.kind == "slope" for kind in SHARED_SIDES]
    lying = [p for p in (*parts, *left.refused) if p.kind not in STANDING]
    for p in parts:
        if p.kind == "slope" and p.on in left.lost_slope:
            within = model.roofs[name].outline if p.on is None else [model.roof_parts[p.on].points]
            bare = _nothing_across(p, within, [o.points for o in lying if o.on == p.on])
            stand_ins += [replace(p, id=f"across {p.id}", sides=bare)] if bare else []
    bad = sides_shared([*parts, *stand_ins])                # the held parts come first, so a stand-in is named only when none of them is at fault
    return bad if bad and bad.nearby[0] in {p.id for p in parts} else None


def _nothing_across(p: RoofPart, within: Sequence[Sequence[g.Pt]], others: Sequence[Sequence[g.Pt]]) -> tuple[RoofSide, ...]:
    """The stretches of a slope's shared sides with no other part across them, inside the roof or the dormer it is on."""
    out = []
    for s in p.sides:
        n = max(1, math.ceil(math.dist(s.start, s.end) / STEP_M)) if s.kind in SHARED_SIDES else 0
        way = [(s.start[0] + (s.end[0] - s.start[0]) * k / n, s.start[1] + (s.end[1] - s.start[1]) * k / n) for k in range(n + 1)] if n else []
        for a, b in pairwise(way):
            across = [q for q in _both_ways(a, b) if not g.point_in(q, [p.points])]
            if len(across) == 1 and g.point_in(across[0], within) and not any(g.point_in(across[0], [o]) for o in others):
                out.append(RoofSide(a, b, s.kind))
    return tuple(out)


# ---- pitches ----------------------------------------------------------------------------------------------------

def _pitches(model: BimModel, roof: str, slopes: Mapping[str, RoofPartIn], read: Mapping[str, PitchRead]) -> dict[str, Pitch]:
    """Each slope's pitch as read; with none, from the slope beside it over a hip or a valley; two that cannot both be right are guesses."""
    out: dict[str, Pitch] = {}
    for n in slopes:
        r = read.get(n) or NO_PITCH
        if r.basis not in UNANSWERED:
            out[n] = Pitch(Value(r.number, r.basis), r.how)
        elif r.number is not None:
            out[n] = Pitch(Value(r.number, Basis.ASSUMED, _ask(model, f"A roof pitch is {r.doubt}. Which is right?", f"{roof}:{n}")), r.how)
    while more := _from_beside(model, roof, _trial(slopes, out), out):
        out.update(more)
    for n in slopes:
        if n not in out:
            out[n] = Pitch(Value(None, Basis.MISSING, _ask(model, "No sheet given shows the pitch of these slopes. What is it?", f"{roof}:{n}")), "on no sheet given")
    if clash := _clashes(_trial(slopes, out)):               # every slope in one, not the worst two: nothing says which is right
        ids = tuple(n for n in slopes if n in clash)
        q = _ask(model, f"The pitches of slopes that meet do not fit each other: {max(clash.values()):.0f} degrees off. Which is right?", *(f"{roof}:{n}" for n in ids))
        out.update({n: replace(out[n], value=replace(out[n].value, basis=Basis.ASSUMED, question=q)) for n in ids})
    while late := {n: p for n, p in out.items() if p.beside and p.value.basis not in UNANSWERED and out[p.beside].value.basis in UNANSWERED}:
        out.update({n: replace(p, value=replace(p.value, basis=Basis.ASSUMED, question=out[p.beside].value.question)) for n, p in late.items()})
    return out


def _trial(slopes: Mapping[str, RoofPartIn], pitches: Mapping[str, Pitch]) -> dict[str, RoofPart]:
    """The slopes as the BIM model would hold them, under the AI's names."""
    return {n: RoofPart(**vars(replace(o, pitch=pitches[n].value if n in pitches else None)), id=n) for n, o in slopes.items()}


def _from_beside(model: BimModel, roof: str, held: Mapping[str, RoofPart], known: Mapping[str, Pitch]) -> dict[str, Pitch]:
    """The first slope with no pitch that a slope across a hip or a valley gives one, a sure one before a guess. Both are flat, so they rise the same
    along the line, whatever level their eaves are at. That holds only if the line drawn is where they truly meet: it is taken as sure where it starts
    at the corner of both their eaves, and asked about where it does not."""
    found = []
    for n, p in held.items():
        for s in p.sides if n not in known and p.kind == "slope" else ():
            for o, _ in shared_with(p, s, list(held.values())) if s.kind in ("hip", "valley") else ():
                falls, beside = fall(p), fall(o)
                if o.id not in known or falls is None or beside is None:
                    continue
                number = pitch_beside(known[o.id].value.number, s, falls, beside)
                if number is not None:
                    found.append((known[o.id].value.basis in UNANSWERED, not _from_eaves_corner(p, o, s), n, o.id, s.kind, number))
    if not found:
        return {}
    guess, loose, n, other, kind, number = min(found, key=lambda f: f[:4])
    how = f"worked out over the {kind} shared with {other}"
    if guess:
        return {n: Pitch(Value(number, Basis.ASSUMED, known[other].value.question), how, other)}
    if loose:
        q = _ask(model, f"A roof pitch is on no sheet: {number:.0f} degrees is worked out from the slope beside it, along a line that does not start where their eaves meet. Is it right?", f"{roof}:{n}")
        return {n: Pitch(Value(number, Basis.ASSUMED, q), how, other)}
    return {n: Pitch(Value(number, Basis.CALCULATED), f"{how}, which starts at the corner of both eaves", other)}


def _from_eaves_corner(p: RoofPartIn, o: RoofPartIn, line: RoofSide) -> bool:
    return any(all(any(math.dist(end, q) <= ON_M for s in part.sides if s.kind == "eaves" for q in (s.start, s.end)) for part in (p, o)) for end in (line.start, line.end))


def _clashes(held: Mapping[str, RoofPart]) -> dict[str, float]:
    """Each slope whose sure pitch cannot stand beside a neighbour's, and by how many degrees at most."""
    out: dict[str, float] = {}
    for p, o, by in off_pitch([p for p in held.values() if fall(p)]):
        for n in (p.id, o.id) if by > MEET_DEG else ():
            out[n] = max(by, out.get(n, 0.0))
    return out


# ---- words ------------------------------------------------------------------------------------------------------

def _ask(model: BimModel, cause: str, *ids: str) -> str:
    return model.ask(cause, ROOF, ids).id


def _bad(got) -> Refused | None:
    return got if isinstance(got, Refused) else None


def _said(r: Refused) -> str:
    return f"{r.rule}: {r.message} {r.hint}"


def _named(r: Refused, held: Mapping[str, str]) -> str:
    """The BIM model's ids in a refusal, as the AI's names."""
    names = {i: n for n, i in held.items()}
    return "".join(f" ({i} is your {names[i]}.)" for i in r.nearby if i in names)
