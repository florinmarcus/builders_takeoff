"""The BIM model's rules on holes in a floor and in a ceiling, one function each (design: architecture/design/bim-model-inside.md, "A hole in a floor", "A hole in a ceiling").

Each returns a `Refused` when it is broken, else None. A hole is judged against the rooms held on its storey, so it comes after them.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import CEILING_HOLES, Basis, CeilingHole, CeilingHoleIn, Hole, HoleIn, Pt, Refused, Room, StoreyIn, Wall
from bim.bimmodel.regions import body_of
from bim.bimmodel.room_rules import FIT_M, OVERLAP_M2, TOUCH_M
from bim.bimmodel.rules import EPS, bad_geometry, storey_unknown


def bad_hole_geometry(h: HoleIn) -> Refused | None:
    """Three corners or more, every number finite, the sides cross nowhere, an area worth holding."""
    if any(b is Basis.MISSING for b in (h.basis, *([h.under.basis] if h.under else []))):
        return bad_geometry("A hole's outline or its place over the storey below is said to be missing.", {}, "Hold no hole: ask where it is.")
    return _bad_outline(h.outline, h.under.shift if h.under else ())


def _bad_outline(outline: Sequence[Pt], more: Sequence[float] = ()) -> Refused | None:
    bad = [c for c in (*(c for p in outline for c in p), *more) if not math.isfinite(c)]
    if bad:
        return bad_geometry("A hole's point is not finite.", {"value": bad[0]}, "Measure the hole again.")
    n = len(outline)
    if n < 3:
        return bad_geometry(f"A hole has {n} corners; it needs 3.", {"corners": float(n)}, "Give every corner, in order.")
    sides = [(outline[i], outline[(i + 1) % n]) for i in range(n)]
    for i, s in enumerate(sides):
        if math.dist(*s) <= TOUCH_M or any(j - i not in (1, n - 1) and g.segment_distance(s, sides[j]) <= TOUCH_M for j in range(i + 1, n)):
            return bad_geometry(f"The hole's sides touch or cross near ({s[0][0]:.3f}, {s[0][1]:.3f}).", {"x": s[0][0], "y": s[0][1]}, "Give the corners in order round the hole.")
    area = g.shoelace_area(list(outline))
    if area < OVERLAP_M2:
        return bad_geometry("The hole has next to no area.", {"area": area}, "Measure the hole again.")
    return None


def hole_in_storey(h: HoleIn, rooms: Sequence[Room], walls: Sequence[Wall]) -> Refused | None:
    """The hole lies in the rooms held on its storey and the inside walls between them, within 10 mm: never under an outside wall or beyond it."""
    floor = [r.points for r in rooms if r.loops] + [[body_of(w)] for w in walls if not w.external]
    outside, at = g.area_where([[_moved_in(h.outline, FIT_M)], *floor], lambda s: s[0] and not any(s[1:]))
    if outside < OVERLAP_M2:
        return None
    return Refused("hole-in-storey", f"{outside:.2f} m2 of the hole lies in no room of storey {h.storey}, near ({at[0]:.3f}, {at[1]:.3f}).", {"outside": outside, "x": at[0], "y": at[1]}, (),
                   "Add the storey's rooms first; then check the hole's size and which corner it stands in.")


def holes_overlap(h: HoleIn, others: Sequence[Hole]) -> Refused | None:
    for o in others:
        shared = g.shared_area([h.outline], [o.outline])
        if shared >= OVERLAP_M2 - EPS:
            return Refused("holes-overlap", f"The hole and {o.id} share {shared:.2f} m2.", {"shared": shared}, (o.id,), "One hole read twice, from two sheets?")
    return None


def hole_under(h: HoleIn, storeys: Mapping[str, StoreyIn]) -> Refused | None:
    """The storey below is held, is of the same part, and its floor is lower; a level not read waits."""
    if h.under is None:
        return None
    if refused := storey_unknown(h.under.storey, storeys):
        return refused
    own, below = storeys[h.storey], storeys[h.under.storey]
    top, low = own.floor_level.number, below.floor_level.number
    if own.name != below.name and own.part == below.part and (top is None or low is None or low < top):
        return None
    return Refused("hole-under", f"Storey {below.name} does not lie below storey {own.name}.", {k: v for k, v in (("floor_level", top), ("below", low)) if v is not None}, (),
                   "Name the storey whose ceiling the hole opens.")


def bad_ceiling_hole(h: CeilingHoleIn) -> Refused | None:
    if h.kind not in CEILING_HOLES:
        return bad_geometry(f"The hole in the ceiling is '{h.kind}'.", {}, f"Say one of: {', '.join(CEILING_HOLES)}.")
    if h.basis is Basis.MISSING:
        return bad_geometry("The outline of a hole in a ceiling is said to be missing.", {}, "Hold no hole: ask where it is.")
    return _bad_outline(h.outline)


def ceiling_hole_in_room(h: CeilingHoleIn, room: Room, rooms: Sequence[Room]) -> Refused | None:
    """The hole lies in its room, within 10 mm; it may run on into a space with no ceiling of its own, as over a stair. Over a wall, or into another room's ceiling, it is
    refused: whose it is, is a question."""
    may = [room.points] + [r.points for r in rooms if r.id != room.id and r.ceiling == "none" and r.loops]
    outside, at = g.area_where([[_moved_in(h.outline, FIT_M)], *may], lambda s: s[0] and not any(s[1:]))
    mine = g.shared_area(room.points, [list(h.outline)])
    if outside < OVERLAP_M2 and mine >= OVERLAP_M2:
        return None
    x, y = at or h.outline[0]
    return Refused("ceiling-hole-in-room", f"{outside:.2f} m2 of the hole in the ceiling lies outside room {room.id}, near ({x:.3f}, {y:.3f}).", {"outside": outside, "x": x, "y": y}, (room.id,),
                   "Does it cross a wall or run into another room? Then ask which room it is in, or whether a wall was misread; do not cut it in two.")


def ceiling_holes_overlap(h: CeilingHoleIn, others: Sequence[CeilingHole]) -> Refused | None:
    for o in others:
        shared = g.shared_area([h.outline], [o.outline])
        if shared >= OVERLAP_M2 - EPS:
            return Refused("ceiling-holes-overlap", f"The hole in the ceiling and {o.id} share {shared:.2f} m2.", {"shared": shared}, (o.id,), "One roof light read twice?")
    return None


def ceiling_hole_slope(h: CeilingHoleIn, room: Room) -> Refused | None:
    """On plan a hole in a slope is smaller than it is."""
    if room.ceiling != "sloping or stepped" or h.basis is Basis.ASSUMED:
        return None
    return Refused("ceiling-hole-slope", f"The ceiling of room {room.id} slopes, so the hole's size on plan is not its true size.", {}, (room.id,), "Offer it as assumed, with a question on the slope.")


def _moved_in(ring: Sequence[Pt], by: float) -> list[Pt]:
    """The ring with every side moved in by `by`; its corners where the moved sides meet."""
    pts = list(ring) if sum(g.cross(p, q) for p, q in zip(ring, (*ring[1:], ring[0]), strict=True)) > 0 else list(ring)[::-1]
    out = []
    for i, p in enumerate(pts):
        ways = []
        for a, b in ((pts[i - 1], p), (p, pts[(i + 1) % len(pts)])):
            d = math.dist(a, b)
            ways.append((-(b[1] - a[1]) / d, (b[0] - a[0]) / d))
        k = by / max(1 + g.dot(*ways), 0.1)                   # a needle of a corner: not moved far beyond itself
        out.append((p[0] + (ways[0][0] + ways[1][0]) * k, p[1] + (ways[0][1] + ways[1][1]) * k))
    return out
