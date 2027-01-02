"""Stairs, lifts, voids and other holes in a floor or a ceiling
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from dataclasses import replace
from itertools import pairwise

from bim.bimmodel import Basis, HoleIn, Source, Under, rules
from bim.bimmodel import geometry as g
from bim.bimmodel.hole_rules import bad_hole_geometry, hole_in_storey
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist import stairs as sr
from bim.joblist.held.reading import Reading, rooms_called, shape_of, texts_printed
from bim.joblist.held.state import Held, is_listed

WORDS = ((re.compile(r"\blift\b", re.IGNORECASE), "lift_in"), (re.compile(r"\bstair(s|case|well)?\b", re.IGNORECASE), "stair_in"), (re.compile(r"\bvoid\b", re.IGNORECASE), "void_in"))


def ask_open_above(h: Held, done: Sequence[Reading]) -> None:
    """What a stair, a lift or a void on one storey may take off the ceilings of the storey below."""
    for low, r in pairwise(done):
        shift = pl.shift_down(h.model, r.storey, low.storey)
        for _, room, at in dict.fromkeys(x for x in h.open_up if x[0] == r.storey):
            below = pl.under(h.model, shift, low.storey, h.model.rooms.get(room), at)
            h.note_below(low.storey, "open_above", below, shift is not None and (room, at) != (None, None))


def hole_word(t: str) -> str | None:
    """The doubt that a printed word raises by itself: a lift, a stair or a void."""
    return next((k for find, k in WORDS if find.search(t)), None)


def hold_hole(h: Held, x: eye.Hole, r: Reading, low: Reading | None) -> None:
    """A hole read by eye into the BIM model. What cannot be held, or not placed over the storey below, is a question on the rooms it cuts."""
    st, m = r.storey, h.model
    here = [i for i in rooms_called(r, x.room) if (st, i) in h.ids]
    shape = eye.outline(x, shape_of(r.answers["rooms"][here[0]])[0]) if here else None
    shift = pl.shift_down(m, st, low.storey) if low else None
    size = f"{x.source.drawing}, page {x.source.page}, prints an opening {x.sides[0] * 1000:.0f} x {x.sides[1] * 1000:.0f} mm ({x.sides[0] * x.sides[1]:.2f} m2) in the floor "
    hole = HoleIn(st, shape, x.source, Basis.BY_EYE, under=Under(low.storey, shift, Basis.CALCULATED) if shift else None) if shape else None
    walls = [w for w in m.walls.values() if w.storey == st]
    out = hole_in_storey(hole, [m.rooms[h.ids[st, here[0]]]], walls) if hole else None      # the validator lets it lie in any room; this one is named for one
    got = m.add_hole(hole) if hole and not out else None
    held = got is not None and h.answer(got, st, "hole")
    if not held:
        why = f"it does not lie in that room: {out.numbers['outside']:.2f} m2 of it is beyond the walls round it" if out else "we could not place it in the room" if got is None else f"it could not be held: {got.message}"
        h.note(st, "floor_hole", f"{size}here, read by eye, and {why}", about=[h.ids[st, i] for i in here])
    if low and not (held and shift):
        h.note(low.storey, "ceiling_hole", f"{size}above this space, read by eye. The part under it has no ceiling.",
               about=[h.ids[low.storey, i] for ref in x.below for i in rooms_called(low, ref) if (low.storey, i) in h.ids])


def ask_open_spaces(h: Held, r: Reading, low: Reading, top: bool, whole: Collection[str]) -> None:
    """A space with no floor is a hole over the storey below, by its own outline: a lift, a void, or a stair on the top storey, where the sheet prints that word in it. The label
    alone will not do: it calls a dead space between two walls a void too. A stair with a storey above may only go up, and a shaft may start here: those, one with no known place
    below, and one whose outline is a guess, stay a question. `whole`: said to be all floor, so no hole."""
    m, shift = h.model, pl.shift_down(h.model, r.storey, low.storey)
    for i, x in r.answers["rooms"].items():
        room = m.rooms.get(h.ids.get((r.storey, i), ""))
        if shift is None or room is None or room.id in whole or room.ceiling != "none" or room.outline_basis is Basis.ASSUMED or (x["is"] == "stair" and not top):
            continue
        printed = [*x["names"], *(t for t, p in texts_printed(r) if g.point_in(p, room.points))]
        if not any(kind == f"{x['is']}_in" and find.search(t) for find, kind in WORDS for t in printed):
            continue
        if m.add_hole(HoleIn(r.storey, tuple(room.points[0]), room.source, room.outline_basis, room.outline_question, Under(low.storey, shift, Basis.CALCULATED))).accepted:
            h.open_up.remove((r.storey, room.id, None))


def hold_stairs(h: Held, r: Reading, low: Reading | None, top: bool) -> None:
    """Each stair comes off the floor of the room it is drawn in, on whatever storey: a hole, assumed and asked about. One not sure takes nothing off. Rooms and stairs that touch are
    one group with one question, so no room is in two. A stair in its own walls stands in no room of the list, so nothing comes off for it."""
    st, m = r.storey, h.model
    here = [x for x in m.rooms.values() if x.storey == st]
    listed, own = {x.id: x.points for x in here if is_listed(x)}, [x.points for x in here if x.ceiling == "none"]
    taken: list[HoleIn] = [x for x in m.holes.values() if x.storey == st]
    found, stood = [], set()                                  # `stood`: the rooms a real stair stands in
    for s in sorted((sr.where_it_starts(s, low is None, top) for s in r.stairs or ()), key=lambda s: (not s.sure, -s.area)):          # the sure and large first, so that a part of one is not taken in its place
        about = sr.rooms_of(s, listed)
        if not about or sr.in_its_own(s, listed, own):
            continue
        (stood if s.is_stair else h.stair_not).update(about)
        over = [(x, n) for x in taken if (n := g.shared_area([list(s.outline)], [list(x.outline)])) >= OVERLAP_M2 - rules.EPS]
        if same := [x for x, n in over if (x.basis is Basis.BY_EYE or x.source.how == sr.DRAWN) and n >= sr.SAME * s.area]:
            off = {i for x in same for i in sr.rooms_of(sr.Seen(x.outline, True, True), listed)}
            h.stair_told.update(i for i in about if i in off)                    # read by eye with its two printed sizes, or drawn twice: off already
            if not (about := tuple(i for i in about if i not in off)):
                continue                                      # else nothing is off in the other rooms it stands in: asked there (W1.452)
        why = "a part of it is off already, with another hole" if over else sr.why_not(s, {i: listed[i] for i in about}, low is None, top)
        if not why:
            hole = _stair_hole(st, r, s)
            if no := bad_hole_geometry(hole) or hole_in_storey(hole, here, [w for w in m.walls.values() if w.storey == st]):
                why = f"its outline could not be held: {no.message}"                 # asked here first: the BIM model keeps no question about a hole it refuses
            else:
                taken.append(hole)
        found.append((s, about, why))
    for x in sr.groups(found):
        off, kept = sr.said_of(x, own)
        if off:
            asked = h.note(st, "stair_more" if kept else "stair_off", off, *([kept] if kept else []), about=x.rooms)
            for s in x.off:
                h.answer(m.add_hole(replace(_stair_hole(st, r, s), question=asked)), st, "stair")
        else:
            h.note(st, "stair_in", about=x.rooms, said=f"This area may hold a stair, and we did not take it off, so the area may be too big: {kept}.")
        h.stair_told.update(x.rooms)
        h.open_up.extend((st, i, None) for i in x.rooms)
    h.stair_not -= stood | {i for x, i in h.stair_parts if x == st}
    for i in (i for x, i in h.stair_parts if x == st and i not in h.stair_told):
        h.note(st, "stair_in", about=(i,))


def _stair_hole(st: str, r: Reading, s: sr.Seen) -> HoleIn:
    return HoleIn(st, s.outline, Source(r.sheet, r.page, sr.DRAWN), Basis.ASSUMED)
