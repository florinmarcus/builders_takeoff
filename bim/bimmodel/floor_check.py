"""The floor check: the rooms check the walls (design: architecture/design/bim-model-inside.md, "The floor check").

Plain code, read only. It asks, it never fixes: each misfit is an `Ask` that names the walls and rooms and a place; the
caller raises it with `BimModel.ask`. Rooms are found from the walls, so their shapes always fit them: the second
opinion is only what the drawing prints by itself, and the result says how many rooms had one.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Pt, Room, Wall, WallIn
from bim.bimmodel.regions import (
    Pier,
    Region,
    body_of,
    empty_regions,
    free_ends,
    open_spaces,
    region_at,
)
from bim.bimmodel.room_rules import AREA_PCT, FIT_M

# wall out of place: the rooms along it are all off by this or more, the same way (one drawn line at 1:100)
SHIFT_M = 0.025
PATCH_M2 = 0.1               # a smaller patch, or part of a room outside the walls, is not asked about
NEAR_MAX = 5


@dataclass(frozen=True)
class Ask:
    """One misfit. `kind`: leak, patch, open space, two names, name left out, outside, larger than printed, smaller
    than printed, wall out of place."""
    kind: str
    cause: str                          # the question's cause, one for each misfit
    ids: tuple[str, ...]                # the rooms and walls it is about
    at: Pt | None = None
    area: float | None = None           # m2: a patch's, an open space's (rough: to a straight line over its gap),
                                        # a room's part outside, or outline less printed
    names: tuple[str, ...] = ()         # names read there that the room, or any room, does not hold
    gaps: tuple[float, ...] = ()        # an open space's gaps, m, the widest first


@dataclass(frozen=True)
class FloorCheck:
    storeys: tuple[str, ...]
    space_checked: bool                 # the outside walls close, so rooms and walls were laid on the space inside them
    open_checked: bool                  # an outside wall is held, so spaces open where a wall is missing were looked for
    why_not: str | None
    space: float | None                 # m2 inside the outside walls' inner faces
    rooms: float | None                 # the part of it the rooms' outlines cover
    bodies: float | None                # the part of it inside walls and piers cover
    held: int                           # rooms held
    with_area: int                      # rooms whose outline was compared with a printed area
    with_name: int                      # rooms with exactly one printed name
    with_dimension: int                 # rooms with an edge along a wall that has a printed length
    names_read: int                     # names given by the reading; 0: no name that leaks or is left out can be seen
    not_checked: tuple[str, ...]        # rooms held with nothing printed to compare their outline with: they agree with nothing
    asks: tuple[Ask, ...]


def floor_check(model: BimModel, storey: str, with_parts: Sequence[str] = (),
                names_read: Sequence[tuple[str, Pt]] = (), piers: Sequence[Pier] = (),
                refused: Sequence[tuple[str, WallIn]] = ()) -> FloorCheck:
    """Compare one floor's rooms with its walls. `names_read`: every room name the reading found, with its place, so a
    name that ended in no room is asked about. `piers`: what the rooms were found round that is no wall held.
    `refused`: each wall offered and not held, with its candidate id; an open space beside one names it. What needs no
    closed ring of outside walls runs without one. A closed floor is always looked at whole, with every part it was
    closed with. Raises KeyError on a storey the BIM model does not hold, or one not of that closed floor."""
    group = _floor(model, storey, with_parts)
    walls = [w for w in model.walls.values() if w.storey in group]
    rooms = [r for r in model.rooms.values() if set(r.storeys) & set(group)]
    outlines = [r.points for r in rooms if r.loops]
    space = covered = bodies = why_not = None
    outside: list[Ask] = []
    open_: list[tuple[Ask, list]] = []
    fenced = any(w.external for w in walls)
    if model.is_closed(storey):
        space, covered, bodies = _fill(model, storey, walls, outlines, piers)
        outside = _outside(model, storey, rooms)
    else:
        why_not = "the outside walls are not closed: there is no space to fill" if fenced else (
            "no outside wall is held: there is no space to fill, and what is open cannot be told from what is outside")
        if fenced:
            open_ = _open(walls, rooms, names_read, piers, [(i, w) for i, w in refused if w.storey in group])
    asks = (outside + [a for a, _ in open_] + _unheld(walls, outlines, rooms, [
        n for n in names_read if not any(n in names for _, names in open_)], piers) + _left_out(rooms, names_read)
            + _by_print(rooms) + _by_side(walls, rooms))
    printed = [r for r in rooms if r.outline_area is not None and _printed(r) is not None]
    measured = {w.id for w in walls if w.printed_length is not None and w.printed_length.number is not None}
    return FloorCheck(group, why_not is None, fenced, why_not, space, covered, bodies, len(rooms), len(printed),
                      sum(len(r.names) == 1 for r in rooms),
                      sum(any(e.id in measured for loop in r.loops for e in loop) for r in rooms),
                      len(names_read), tuple(r.id for r in rooms if r not in printed), tuple(asks))


def _floor(model: BimModel, storey: str, with_parts: Sequence[str]) -> tuple[str, ...]:
    named = tuple(dict.fromkeys((storey, *with_parts)))
    for name in named:
        if name not in model.storeys:
            raise KeyError(f"no storey {name}")
    if not model.is_closed(storey):
        return named
    ring = tuple(dict.fromkeys(model.walls[w].storey for _, w in model.loop(storey)))
    other = [name for name in named if name not in ring]
    if other:
        raise KeyError(f"storey {storey} was not closed with {', '.join(other)}")
    return named + tuple(name for name in ring if name not in named)


def _fill(model: BimModel, storey: str, walls: Sequence[Wall], outlines, piers: Sequence[Pier]
          ) -> tuple[float, float, float]:
    ring = [[c for c, _ in model.loop(storey)]]
    outside = [[body_of(w)] for w in walls if w.external]
    inside = [[body_of(w)] for w in walls if not w.external] + [[p.corners] for p in piers]
    n, k = len(outside), len(inside)

    def clear(s: tuple[bool, ...]) -> bool:
        return s[0] and not any(s[1:1 + n])
    space, _ = g.area_where([ring, *outside], clear)
    covered, _ = g.area_where([ring, *outside, *outlines], lambda s: clear(s) and any(s[1 + n:]))
    bodies, _ = g.area_where([ring, *outside, *inside], lambda s: clear(s) and any(s[1 + n:1 + n + k]))
    return space, covered, bodies


def _outside(model: BimModel, storey: str, rooms: Sequence[Room]) -> list[Ask]:
    """Rooms, or parts of them, outside the ring of the outside walls. (In a wall's body: `room-hides-wall`.)"""
    ring = [[c for c, _ in model.loop(storey)]]
    asks = []
    for r in (r for r in rooms if r.loops):
        area, at = g.area_where([r.points, ring], lambda s: s[0] and not s[1])
        if area >= PATCH_M2:
            asks.append(Ask("outside", f"{area:.2f} m2 of {r.id} lies outside the outside walls: a room of another "
                            "building, or an outside wall in the wrong place?", (r.id, *_walls_of(r)), at, area))
    return asks


def _open(walls: Sequence[Wall], rooms: Sequence[Room], names_read, piers: Sequence[Pier], refused
          ) -> list[tuple[Ask, list]]:
    """Spaces inside the building, closed but for a gap, that no room holds; each with the names read in it that no room
    holds. A space is outside the building (a yard, a step in the outside face) when it meets outside walls only, and
    each has the inside of the building on its other face."""
    outer = {w.id for w in walls if w.external}
    spaces = open_spaces(walls, piers)

    def faces(s: Region) -> set[tuple[str, str]]:
        return {(e.id, e.face) for loop in s.loops for e in loop if e.kind == "wall"}
    within = {f for s in empty_regions(walls, piers=piers) + [s for s in spaces if {i for i, _ in faces(s)} - outer]
              for f in faces(s)}
    asks = []
    for s in spaces:
        area, at = g.area_where([s.points, *(r.points for r in rooms if r.loops)], lambda x: x[0] and not any(x[1:]))
        if area < PATCH_M2 or not any(i not in outer or (i, "ab"[f == "a"]) not in within for i, f in faces(s)):
            continue
        gaps = sorted((math.dist(e.start, e.end) for e in s.loops[0] if e.kind == "open"), reverse=True)
        gaps = tuple(n for n in gaps if n > FIT_M)
        sides = [(e.start, e.end) for e in s.loops[0]]
        near = tuple(i for i, w in refused if any(
            g.point_in(g.midpoint(*f), s.points) or g.segment_distance(f, e) <= FIT_M
            for f in (w.face_a, w.face_b) for e in sides))
        lost = [(n, p) for n, p in names_read if g.point_in(p, s.points) and not any(_held_at(r, n, p) for r in rooms)]
        cause = (f"about {area:.{0 if area >= 10 else 1}f} m2 at ({at[0]:.2f}, {at[1]:.2f}) is held as no room; it is open "
                 f"by {' and '.join(f'{n:.1f} m' for n in gaps)}: "
                 + (f"was the wall refused there ({', '.join(near)}) real?" if near else "is a wall missed there?"))
        asks.append((Ask("open space", cause, (*dict.fromkeys(i for i, _ in sorted(faces(s))), *near), at, area,
                         tuple(dict.fromkeys(n for n, _ in lost)), gaps), lost))
    return asks


def _held_at(r: Room, name: str, p: Pt) -> bool:
    """The room holds this printed name: its place, or a second place of a name it has inside its outline."""
    return any(math.dist(p, q) <= FIT_M for q in r.label_at) or (name in r.names and g.point_in(p, r.points))


def _left_out(rooms: Sequence[Room], names_read) -> list[Ask]:
    """Names read inside a held room's outline that no room holds."""
    asks = []
    for n, p in names_read:
        home = next((r for r in rooms if g.point_in(p, r.points)), None)
        if home is None or any(_held_at(r, n, p) for r in rooms):
            continue
        two = bool(home.names)
        asks.append(Ask("two names" if two else "name left out", f"a name is printed at ({p[0]:.2f}, {p[1]:.2f}) inside "
                        f"{home.id}, which {'has another name' if two else 'is held with no name'}: "
                        f"{'an inside wall missed, or open plan?' if two else 'is it the name of the room?'}",
                        (home.id, *_walls_of(home)), p, None, (n,)))
    return asks


def _unheld(walls: Sequence[Wall], outlines, rooms: Sequence[Room], names_read, piers: Sequence[Pier]
            ) -> list[Ask]:
    """Empty regions no room covers, and names read outside every room's outline that no room holds. A patch with such a
    name in it is asked about however small it is."""
    regions = empty_regions(walls, piers=piers)
    lost = [(n, p) for n, p in names_read if not any(g.point_in(p, o) for o in outlines)
            and not any(_held_at(r, n, p) for r in rooms)]
    asks = []
    for r in regions:
        area, at = g.area_where([r.points, *outlines], lambda s: s[0] and not any(s[1:]))
        names = tuple(dict.fromkeys(n for n, p in lost if g.point_in(p, r.points)))
        if area < PATCH_M2 and not names:
            continue
        at = at or next(p for n, p in lost if g.point_in(p, r.points))
        ids = tuple(dict.fromkeys(e.id for loop in r.loops for e in loop if e.id))
        asks.append(Ask("patch", f"an empty space of {area:.2f} m2 at ({at[0]:.2f}, {at[1]:.2f}) is no room: a room or a "
                        "shaft not held?", ids, at, area, names))
    ends = free_ends(walls)
    for n, p in lost:
        if region_at(regions, p) is None:
            near = tuple(dict.fromkeys(e.wall for e in sorted(ends, key=lambda e: math.dist(e.start, p))))[:NEAR_MAX]
            asks.append(Ask("leak", f"the space named at ({p[0]:.2f}, {p[1]:.2f}) runs out between the walls: a wall "
                            "missed or read short?", near, p, None, (n,)))
    return asks


def _by_print(rooms: Sequence[Room]) -> list[Ask]:
    asks = []
    for r in rooms:
        if len(r.names) > 1:
            asks.append(Ask("two names", f"{r.id} holds {len(r.names)} names: open plan, or an inside wall missed?",
                            (r.id, *_walls_of(r)), r.label_at[0]))
        printed = _printed(r)
        if printed is None or r.outline_area is None or abs(r.outline_area - printed) <= printed * AREA_PCT / 100:
            continue
        more = r.outline_area - printed
        asks.append(Ask(f"{'larger' if more > 0 else 'smaller'} than printed",
                        f"{r.id} is {r.outline_area:.2f} m2 between its walls and {printed:.2f} m2 printed: "
                        f"{'an inside wall missed?' if more > 0 else 'a wall that is none, or in the wrong place?'}",
                        (r.id, *_walls_of(r)), r.label_at[0] if r.label_at else None, more))
    return asks


def _by_side(walls: Sequence[Wall], rooms: Sequence[Room]) -> list[Ask]:
    """An outside wall along which two or more rooms are all off their printed areas the same way."""
    asks = []
    for w in (w for w in walls if w.external):
        shifts = {}
        for r in rooms:
            along = sum(math.dist(e.start, e.end) for loop in r.loops for e in loop if e.kind == "wall" and e.id == w.id)
            if along > 0 and _printed(r) is not None:
                shifts[r.id] = (r.outline_area - _printed(r)) / along
        off = list(shifts.values())
        if len(off) >= 2 and (min(off) >= SHIFT_M or max(off) <= -SHIFT_M):
            asks.append(Ask("wall out of place", f"the {len(off)} rooms along {w.id} are all "
                            f"{'larger' if off[0] > 0 else 'smaller'} than printed: is {w.id} in the right place?",
                            (w.id, *shifts), g.midpoint(w.start, w.end), None))
    return asks


def _printed(r: Room) -> float | None:
    return None if r.printed_area is None else r.printed_area.number


def _walls_of(r: Room) -> list[str]:
    return list(dict.fromkeys(e.id for loop in r.loops for e in loop if e.kind in ("wall", "end")))


__all__ = ["Ask", "FloorCheck", "floor_check"]
