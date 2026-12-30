"""The rules on a room's sloping ceiling, over the roof's own (design: architecture/design/bim-model-ceiling.md, "The checks"). Each returns a `Refused`
when it is broken, else None."""
from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence

from bim.bimmodel import ceiling_planes as pl
from bim.bimmodel import geometry as g
from bim.bimmodel.elements import UNANSWERED, Opening, Pt, Refused, Room, Wall
from bim.bimmodel.roof_elements import LEVEL_SIDES, HeightAt, Roof, RoofPart, RoofPartIn
from bim.bimmodel.roof_rules import LEVEL_DEG
from bim.bimmodel.rules import value_shape

AGREE_M = 0.05
HEIGHT_M = (0.0, 6.0)
COVER_M2 = 0.1
OVER_M = 0.02               # an opening is over the ceiling where it is higher by more than this


def ceiling_room(rid: str, rooms: Mapping[str, Room], held: Collection[Roof]) -> Refused | None:
    room = rooms.get(rid)
    why = (f"No room {rid} is held." if room is None else f"Room {rid} has no outline." if not room.loops else
           f"The ceiling of room {rid} is '{room.ceiling}', not sloping." if room.ceiling != "sloping or stepped" else
           f"Room {rid} has a ceiling already." if any(r.room == rid for r in held) else None)
    return why and Refused("ceiling-room", why, {}, (), "A room with an outline and a sloping ceiling takes one ceiling.")


def plane_heights(p: RoofPartIn, ceiling: bool) -> Refused | None:
    """A ceiling's slope has a pitch and a height, or two heights apart; its flat one height; nothing else has any."""
    def no(why: str, hint: str, **numbers: float) -> Refused:
        return Refused("plane-heights", why, numbers, (), hint)
    if not ceiling:
        return no("A roof's part has no heights.", "Heights are for a room's ceiling (add_ceiling).") if p.heights else None
    if p.kind == "chimney":
        return no("A chimney is no part of a ceiling.", "Take it out of the room's outline.")
    if p.kind == "dormer":
        return no("A dormer has no height of its own.", "Give it to the flat or the slopes on the dormer.") if p.heights else None
    if not p.heights:
        return no(f"Nothing says how high the {p.kind} is.", "Give a height along a line, or a missing one with a question.")
    for h in p.heights:
        if refused := value_shape("height along a line", h.height):
            return refused
        if not all(math.isfinite(c) for q in h.line for c in q) or g.length(h.line) < 0.01:
            return no("A height's line is a point.", "Give the line the height is printed on.")
    if p.kind == "flat":
        return None
    level = max(((s.start, s.end) for s in p.sides if s.kind in LEVEL_SIDES), key=g.length)
    turn = max(g.angle_between_deg(h.line, level) for h in p.heights)
    if turn > LEVEL_DEG:
        return no(f"A height's line is {turn:.1f} degrees off the slope's level side.", "A slope is one height along a level line only.", angle_deg=turn, max=LEVEL_DEG)
    if pl.with_pitch(p).pitch is None:
        return no(f"The slope has no pitch, and no two heights {pl.APART_M:g} m apart to give one.", "Give the pitch, or a second height.", min=pl.APART_M)
    return None


def heights_agree(p: RoofPartIn) -> Refused | None:
    """Every sure height is on the plane the slope is held as."""
    if p.pitch is not None and p.pitch.basis in UNANSWERED:
        return None
    for h in p.heights:
        z = pl.height_at(p, g.midpoint(*h.line)) if h.height.basis not in UNANSWERED else None
        if z is not None and abs(z - h.height.number) > AGREE_M:
            return Refused("heights-agree", f"A height of {h.height.number:.3f} m is where the {p.kind} is {z:.3f} m high.", {"height": h.height.number, "plane": z, "max": AGREE_M}, (),
                           "Two facts do not fit: a wrong line, height or pitch. Not sure which: hold them as assumed, with a question.")
    return None


def ceiling_height(p: RoofPartIn) -> Refused | None:
    for s in p.sides if p.heights else ():
        z = pl.height_at(p, s.start)
        if z is not None and not HEIGHT_M[0] - AGREE_M <= z <= HEIGHT_M[1]:
            return Refused("ceiling-height", f"The {p.kind} is {z:.2f} m above the floor near ({s.start[0]:.2f}, {s.start[1]:.2f}) ({HEIGHT_M[0]:g} to {HEIGHT_M[1]:g}).",
                           {"height": z, "x": s.start[0], "y": s.start[1], "max": HEIGHT_M[1]}, (), "Look at the height, the pitch and which way it falls.")
    return None


def ceiling_cover(r: Roof, parts: Sequence[RoofPart]) -> Refused | None:
    """The slopes and flats cover the room, and a dormer's own cover the dormer; neither goes past."""
    return next(iter(off_cover(r, parts).values()), None)


def off_cover(r: Roof, parts: Sequence[RoofPart]) -> dict[str, Refused]:
    """The room, and each dormer, whose cover is off, with the first fault of it."""
    out: dict[str, Refused] = {}
    for name, whole, on in [(r.room or r.name, list(r.outline), None), *((d.id, [d.points], d.id) for d in parts if d.kind == "dormer")]:
        lying = [[p.points] for p in pl.surfaces(parts) if p.on == on]
        for said, wanted in ((f"of {name} is under no slope or flat", lambda i: i[0] and not any(i[1:])), (f"of slopes and flats is outside {name}", lambda i: not i[0] and any(i[1:]))):
            area, at = g.area_where([whole, *lying], wanted)
            if area > COVER_M2 and at:
                out.setdefault(name, Refused("ceiling-cover", f"{area:.2f} m2 {said}, near ({at[0]:.2f}, {at[1]:.2f}).", {"area": area, "x": at[0], "y": at[1], "max": COVER_M2}, (),
                               "A part is missing, or a side is one line off. A dormer needs its own flat or slopes, with a missing height and a question where none is printed."))
    return out


def planes_close(parts: Sequence[RoofPart]) -> Refused | None:
    """Two parts side by side are as high along the line between them. A dormer's upright sides are not judged so: there the heights differ on
    purpose, and its own ceiling is only never under the slope it stands in."""
    def under(at: Pt) -> RoofPart | None:
        return pl.part_at(parts, at, None, pl.GAP_M)
    for p in pl.surfaces(parts):
        same = [o for o in pl.surfaces(parts) if o.on == p.on and o.id != p.id]

        def beside(at: Pt, same: list[RoofPart] = same, p: RoofPart = p) -> RoofPart | None:
            return pl.part_at(same, at, p.on, pl.GAP_M)
        for s in p.sides:
            for k in pl.stretches((s.start, s.end), same, beside, beside):
                if (o := k.left or k.right) and (refused := _step(p, o, k.start, k.end)):
                    return refused
        if p.on is not None:
            for s in p.sides:
                for k in pl.stretches((s.start, s.end), parts, under, under):
                    if (o := k.left or k.right) and (refused := _step(p, o, k.start, k.end, above=True)):
                        return refused
    return None


def _step(p: RoofPart, o: RoofPart, *ends: Pt, above: bool = False) -> Refused | None:
    if any(v.basis in UNANSWERED for q in (p, o) for v in pl.rests_on(q)):
        return None
    for at in ends:
        a, b = pl.height_at(p, at), pl.height_at(o, at)
        off = b - a if above else abs(a - b)
        if off > AGREE_M:
            why = f"The dormer's ceiling {p.id} is {off:.2f} m under {o.id}" if above else f"{p.id} and {o.id} are {off:.2f} m apart"
            return Refused("planes-close", f"{why} near ({at[0]:.2f}, {at[1]:.2f}).", {"off": off, "x": at[0], "y": at[1], "max": AGREE_M}, (p.id, o.id),
                           "One height, pitch or side is wrong. Not sure which: hold one as assumed, with a question. A step in the ceiling is not held yet: ask.")
    return None


def openings_under(room: Room, parts: Sequence[RoofPart], walls: Mapping[str, Wall], openings: Collection[Opening], cut: Mapping[str, str], question: str | None) -> Refused | None:
    """An opening higher than the ceiling over it is a sheet that disagrees with itself: never cut in silence."""
    for oid, over in over_ceiling(room, parts, walls, openings, question).items():
        if oid not in cut:
            return Refused("opening-over-ceiling", f"Opening {oid} is {over:.2f} m higher than the ceiling over it.", {"over": over, "max": OVER_M}, (oid,),
                           "Its height, its place or the ceiling is wrong, or its head slopes. Close with `cut`: the opening and the question that asks.")
    return None


def over_ceiling(room: Room, parts: Sequence[RoofPart], walls: Mapping[str, Wall], openings: Collection[Opening], question: str | None) -> dict[str, float]:
    """Each opening on the room's sides that rises above the ceiling, and by how much at most, metres. `question`: the one the ceiling is closed with."""
    out: dict[str, float] = {}
    seen = pl.seen_in(room.points, parts, pl.reach(question))
    for loop in room.loops:
        for e in loop:
            for o in openings if e.kind == "wall" else ():
                if o.wall != e.id or any(v.number is None for v in (o.offset, o.sill, o.width, o.height)):
                    continue
                run = opening_run(walls[o.wall], o, (e.start, e.end))
                for k in pl.stretches(run, parts, seen, seen) if run else ():
                    zs = [pl.height_at(p, q) for q in (k.start, k.end) if (p := k.left or k.right)]
                    by = o.sill.number + o.height.number - min((z for z in zs if z is not None), default=math.inf)
                    if by > OVER_M:
                        out[o.id] = max(by, out.get(o.id, 0.0))
    return out


def opening_run(w: Wall, o: Opening, edge: tuple[Pt, Pt]) -> tuple[Pt, Pt] | None:
    """The part of a room's side that the opening takes; none when it is on another part of the wall."""
    n, along = g.length(edge), g.sub(w.end, w.start)
    d = (g.sub(edge[1], edge[0])[0] / n, g.sub(edge[1], edge[0])[1] / n)
    ts = sorted(g.dot(g.sub((w.start[0] + along[0] / w.length * x, w.start[1] + along[1] / w.length * x), edge[0]), d) for x in (o.offset.number, o.offset.number + o.width.number))
    a, b = max(0.0, ts[0]), min(n, ts[1])
    return ((edge[0][0] + d[0] * a, edge[0][1] + d[1] * a), (edge[0][0] + d[0] * b, edge[0][1] + d[1] * b)) if b - a > 1e-6 else None


__all__ = ["HeightAt", "ceiling_cover", "ceiling_height", "ceiling_room", "heights_agree", "opening_run", "openings_under", "over_ceiling", "plane_heights", "planes_close"]
