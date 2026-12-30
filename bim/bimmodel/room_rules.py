"""The BIM model's rules on rooms, one function each (design: architecture/design/bim-model-inside.md, "The checks").

Each returns a `Refused` when it is broken, else None. They measure the room offered against the walls held; they do
not use `regions.py`, which finds rooms, so they can catch its slips.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import (
    CEILINGS,
    EDGE_KINDS,
    Basis,
    Edge,
    Pt,
    Refused,
    Room,
    RoomIn,
    StoreyIn,
    Wall,
)
from bim.bimmodel.rules import EPS, bad_geometry, value_shape

FIT_M = 0.010                # ends that meet; an edge on its face; a wall body this far inside an outline still fits
TOUCH_M = 1e-6               # room-closed: two edges that are not neighbours never come this close
OVERLAP_M2 = 0.01            # rooms-overlap: two outlines share less than this
AREA_PCT = 5.0               # room-area: outline against printed
PRINT_MOST = 2.0             # a print over this many times the space measures more of somewhere else than of the space
ROOM_H_M = (1.8, 6.0)        # room-height: floor to ceiling


def room_unknown(room: str, rooms: Mapping[str, Room]) -> Refused | None:
    if room in rooms:
        return None
    return Refused("room-unknown", f"Room {room} is not in the BIM model; a hole in a ceiling belongs to a room held.", {}, (), "Add the room first.")


def bad_room_geometry(r: RoomIn) -> Refused | None:
    if r.ceiling not in CEILINGS:
        return bad_geometry(f"The ceiling is '{r.ceiling}'.", {}, f"Say one of: {', '.join(CEILINGS)}.")
    if any(not n.strip() for n in r.names):
        return bad_geometry("A room's name is blank.", {}, "Give the name as printed, or no name with a question.")
    kinds = [e.kind for loop in r.loops for e in loop if e.kind not in EDGE_KINDS]
    if kinds:
        return bad_geometry(f"An edge is '{kinds[0]}'.", {}, f"Say what is there: {', '.join(EDGE_KINDS)}.")
    points = [p for loop in r.loops for e in loop for p in (e.start, e.end)] + list(r.label_at)
    bad = [c for p in points for c in p if not math.isfinite(c)]
    if bad:
        return bad_geometry("A room's point is not finite.", {"value": bad[0]}, "Measure the outline again.")
    for name, v in (("room's height", r.height), ("printed area", r.printed_area)):
        broken = None if v is None else value_shape(name, v)
        if broken:
            return broken
    if r.printed_area is not None and r.printed_area.number is not None and r.printed_area.number <= 0:
        return bad_geometry("The printed area is not above 0.", {"printed": r.printed_area.number},
                            "Read the area printed by the name again, or give none.")
    return None


def room_assumed(r: RoomIn) -> Refused | None:
    """An assumed edge makes the outline assumed; no outline is a missing one. (Its question: `basis-unanswered`.)"""
    if not r.loops and r.outline_basis is not Basis.MISSING:
        return Refused("room-assumed", f"The room has no outline, but the outline is {r.outline_basis.value}.", {}, (),
                       "Say missing, with its question.")
    if r.loops and r.outline_basis is Basis.MISSING:
        return Refused("room-assumed", "The room has an outline that is said to be missing.", {}, (),
                       "Give the outline's basis, or offer the room with no outline.")
    drawn = [e for loop in r.loops for e in loop if e.kind == "assumed"]
    if not drawn or r.outline_basis is Basis.ASSUMED:
        return None
    return Refused("room-assumed", f"{len(drawn)} edge(s) of the outline are assumed; the outline is "
                   f"{r.outline_basis.value}.", {"assumed_length": sum(math.dist(e.start, e.end) for e in drawn)}, (),
                   "One assumed edge makes the whole outline assumed, with a question.")


def room_closed(r: RoomIn) -> Refused | None:
    """Each loop has 3 or more edges whose ends meet, and touches neither itself nor another loop; the loops after the
    first lie inside it and in no other. A room with no outline has a printed area at least."""
    def broken(message: str, numbers: dict[str, float], hint: str) -> Refused:
        return Refused("room-closed", message, numbers, (), hint)
    if not r.loops:
        if r.printed_area is not None and r.printed_area.number is not None:
            return None
        return broken("The room has neither an outline nor a printed area.", {},
                      "Do not hold it: list it as 'room found, not closed'.")
    for loop in r.loops:
        if len(loop) < 3:
            return broken(f"A loop has {len(loop)} edges; it needs 3.", {"edges": float(len(loop))},
                          "Give every edge of the outline, in order.")
        for i, e in enumerate(loop):
            after = loop[(i + 1) % len(loop)]
            gap = math.dist(e.end, after.start)
            if gap > FIT_M + EPS:
                return broken(f"The outline is open by {gap:.3f} m at ({e.end[0]:.3f}, {e.end[1]:.3f}).",
                              {"gap": gap, "x": e.end[0], "y": e.end[1]},
                              "Look along the gap: a wall missed, or an edge open or assumed.")
    rings = [[e.start for e in loop] for loop in r.loops]
    sides = [(k, i, (ring[i], ring[(i + 1) % len(ring)])) for k, ring in enumerate(rings) for i in range(len(ring))]
    for n, (k, i, s) in enumerate(sides):
        if math.dist(*s) <= TOUCH_M:
            return broken(f"An edge at ({s[0][0]:.3f}, {s[0][1]:.3f}) has no length.", {"x": s[0][0], "y": s[0][1]},
                          "Leave out an edge with no length.")
        for m, j, t in sides[:n]:
            neighbours = m == k and (i - j) % len(rings[k]) in (1, len(rings[k]) - 1)
            if neighbours:
                a, mid, b = (s[0], s[1], t[1]) if s[1] == t[0] else (t[0], t[1], s[1])
                back = g.dot(g.sub(a, mid), g.sub(b, mid)) > 0 and abs(g.cross(g.sub(a, mid), g.sub(b, mid))) <= \
                    TOUCH_M * max(math.dist(a, mid), math.dist(b, mid))
                if not back:
                    continue
            if neighbours or g.segment_distance(s, t) <= TOUCH_M:
                return broken(f"Two edges of the outline touch or cross near ({s[0][0]:.3f}, {s[0][1]:.3f}).",
                              {"x": s[0][0], "y": s[0][1]},
                              "Put the edges in order round the room; two spaces that touch are two rooms.")
    for k, ring in enumerate(rings[1:], 1):
        if not g.point_in(ring[0], [rings[0]]) or any(g.point_in(ring[0], [o]) for j, o in enumerate(rings)
                                                      if j not in (0, k)):
            return broken(f"Loop {k + 1} does not lie inside the first loop alone.", {"x": ring[0][0], "y": ring[0][1]},
                          "The first loop is the outline; the others go round what stands free inside it.")
    return None


def room_edge(r: RoomIn, walls: dict[str, Wall]) -> Refused | None:
    """Every edge lies on what it names, within 10 mm: a wall's face, along that face; a wall's end. An edge that names
    no wall (open, assumed, other) does not run along one."""
    mine = {i: w for i, w in walls.items() if w.storey in r.storeys}
    for e in (e for loop in r.loops for e in loop):
        where = f"The edge from ({e.start[0]:.3f}, {e.start[1]:.3f}) to ({e.end[0]:.3f}, {e.end[1]:.3f})"
        if e.kind == "lining":
            return Refused("room-edge", f"{where} names lining {e.id}; the BIM model holds no linings yet.", {}, (),
                           "Name the wall behind the lining, and say on the list that the lining is left out.")
        if e.kind == "other" and not (e.id or "").strip():
            return Refused("room-edge", f"{where} is 'other' and does not say what.", {}, (),
                           "Give the candidate id of the pier or column.")
        if e.kind in ("open", "assumed", "other"):
            continue                                     # that it runs along no wall: edge_along_wall
        if e.id not in mine or (e.kind == "wall" and e.face not in ("a", "b")):
            return Refused("room-edge", f"{where} names {e.kind} {e.id} face {e.face}, which is not held on "
                           f"{', '.join(r.storeys)}.", {}, (), "Give a wall held on the room's floor, and its face a or b.")
        w = mine[e.id]
        faces = [w.face_a if e.face == "a" else w.face_b] if e.kind == "wall" else _ends(w)
        off = min(max(g.distance_to_segment(p, face) for p in (e.start, e.end)) for face in faces)
        if off > FIT_M + EPS:
            return Refused("room-edge", f"{where} is {off * 1000:.0f} mm off {e.id}'s "
                           f"{'face ' + e.face if e.kind == 'wall' else 'end'}.", {"off": off}, (e.id,),
                           "Measure the outline on the wall's face; past its end the edge is another thing.")
    return edge_along_wall(r, list(mine.values()))


def edge_along_wall(r: RoomIn | Room, walls: Sequence[Wall]) -> Refused | None:
    """An edge that names no wall (open, assumed, other) runs along no face and no end of one."""
    for e in (e for loop in r.loops for e in loop if e.kind in ("open", "assumed", "other")):
        on = next((w.id for w in walls for side in (w.face_a, w.face_b, *_ends(w)) if _runs_along(e, side)), None)
        if on:
            return Refused("room-edge", f"The edge from ({e.start[0]:.3f}, {e.start[1]:.3f}) to ({e.end[0]:.3f}, "
                           f"{e.end[1]:.3f}) is {e.kind}, but it runs along {on}.", {}, (on,),
                           "Name the wall and its face, or its end: an open or assumed edge carries no finish.")
    return None


def _ends(w: Wall) -> list:
    return [(w.face_a[0], w.face_b[0]), (w.face_a[1], w.face_b[1])]


def _runs_along(e: Edge, face) -> bool:
    """The edge lies on the face, within 10 mm, along more than 10 mm of it."""
    d, n = g.sub(face[1], face[0]), g.length(face)
    ends = sorted((g.dot(g.sub(p, face[0]), d) / n, g.distance_to_line(p, face)) for p in (e.start, e.end))
    return min(ends[1][0], n) - max(ends[0][0], 0.0) > FIT_M + EPS and max(o for _, o in ends) <= FIT_M + EPS


def room_hides_wall(r: RoomIn | Room, walls: Sequence[Wall]) -> Refused | None:
    """No wall body lies inside the outline: an outline that names a wall goes round it. A body may be 10 mm in."""
    if not r.loops:
        return None
    outline = _points(r)
    box = _box(outline[0])
    for w in walls:
        body = [w.face_a[0], w.face_a[1], w.face_b[1], w.face_b[0]]
        b = _box(body)
        core = [] if b[0] > box[2] or box[0] > b[2] or b[1] > box[3] or box[1] > b[3] else g.drawn_in(body, FIT_M)
        hidden = g.shared_area(outline, [core]) if core else 0.0
        if hidden > EPS:
            return Refused("room-hides-wall", f"Wall {w.id} lies inside {_called(r)}'s outline.", {"area": hidden},
                           (w.id,), "Two rooms offered as one, or a wall that stands free: go round it.")
    return None


def room_label(r: RoomIn | Room, others: Sequence[Room], questions: Collection[str]) -> Refused | None:
    """Each name has a place, inside this outline and in no other room; one place names one room. Two names, or none,
    carry a question."""
    def broken(message: str, near: tuple[str, ...], hint: str) -> Refused:
        return Refused("room-label", message, {}, near, hint)
    if len(r.names) != 1 and r.names_question not in questions:
        return broken(f"The room has {len(r.names) or 'no'} names and no question about it.", (),
                      "Ask (BimModel.ask): open plan, or a wall missed? No name: cupboard, shaft, or not read?")
    if len(r.label_at) < len(r.names) or (r.label_at and not r.names):
        return broken(f"The room has {len(r.names)} name(s) and {len(r.label_at)} place(s) for them.", (),
                      "Give where each name is printed.")
    for p in r.label_at:
        if r.loops and not g.point_in(p, _points(r)):
            return broken(f"The name at ({p[0]:.3f}, {p[1]:.3f}) is outside the room's outline.", (),
                          "Another room's name, or a name printed outside its room with a leader.")
    return labels_apart(r, others)


def labels_apart(r: RoomIn | Room, others: Sequence[Room]) -> Refused | None:
    """No name of one room is printed in the other, either way round; no printed name is used by both."""
    for o in others:
        for p, a, b in [(p, r, o) for p in r.label_at] + [(p, o, r) for p in o.label_at]:
            if (b.loops and g.point_in(p, _points(b))) or any(math.dist(p, q) <= FIT_M for q in b.label_at):
                return Refused("room-label", f"The name of {_called(a)} at ({p[0]:.3f}, {p[1]:.3f}) is in "
                               f"{_called(b)}.", {"x": p[0], "y": p[1]}, (o.id,),
                               "One name, one room: the same room read twice, or an outline that takes in two.")
    return None


def rooms_overlap(r: RoomIn | Room, others: Sequence[Room]) -> Refused | None:
    for o in others:
        shared = g.shared_area(_points(r), _points(o)) if r.loops and o.loops else 0.0
        if shared >= OVERLAP_M2 - EPS:
            return Refused("rooms-overlap", f"{_called(r).capitalize()} and {o.id} share {shared:.2f} m2.",
                           {"shared": shared}, (o.id,), "The same room read twice, or one outline too large.")
    return None


def room_area(r: RoomIn, outline: float | None) -> Refused | None:
    """The outline's area and the printed one agree within 5%, unless the outline is assumed."""
    printed = None if r.printed_area is None else r.printed_area.number
    if printed is None or outline is None or r.outline_basis is Basis.ASSUMED:
        return None
    pct = abs(outline - printed) / printed * 100
    if pct <= AREA_PCT + EPS:
        return None
    return Refused("room-area", f"The outline is {outline:.2f} m2; the drawing prints {printed:.2f} m2 ({pct:.1f}% off, "
                   "most 5%).", {"outline": outline, "printed": printed, "diff_pct": pct}, (),
                   "Larger than printed: a wall missed. Smaller: a wall that is none. Looked at three times: hold the "
                   "outline as assumed, with a question that gives both areas.")


def room_height(r: RoomIn, storeys: Sequence[StoreyIn]) -> Refused | None:
    """Floor to ceiling is 1.8 to 6.0 m and not over the storey's height, within 10 mm."""
    h, (lo, hi) = r.height.number, ROOM_H_M
    if h is None:
        return None
    if not lo - EPS <= h <= hi + EPS:
        return Refused("room-height", f"The room is {h:.3f} m high (1.8 to 6.0 m).", {"height": h, "min": lo, "max": hi},
                       (), "Check the ceiling height and its unit.")
    for s in storeys:
        if s.height.number is not None and h > s.height.number + FIT_M + EPS:
            return Refused("room-height", f"The room is {h:.3f} m high; storey {s.name} is {s.height.number:.3f} m.",
                           {"height": h, "storey_height": s.height.number}, (),
                           "Check the ceiling height, the storey's height and the storey.")
    return None


def rooms_held(storey: str, rooms: Sequence[Room]) -> Refused | None:
    """No wall is added to a storey whose walls a held room was found between: it could cut that room in two."""
    ids = tuple(r.id for r in rooms if storey in r.storeys)
    if not ids:
        return None
    return Refused("rooms-held", f"Storey {storey} holds rooms ({len(ids)}); a wall added now could cut one in two.",
                   {"rooms": float(len(ids))}, ids[:5],
                   "Add every wall before the rooms. A wall found later: build the BIM model again.")


def rooms_across(rooms: Sequence[Room], walls: Sequence[Wall]) -> Refused | None:
    """The rooms of storeys that close together, against all their walls and each other: on add each room was judged
    on the storeys it names."""
    for n, r in enumerate(rooms):
        refused = edge_along_wall(r, walls) or room_hides_wall(r, walls) or labels_apart(r, rooms[:n]) or rooms_overlap(r, rooms[:n])
        if refused:
            return refused
    return None


def _points(r: RoomIn | Room) -> list[list[Pt]]:
    return [[e.start for e in loop] for loop in r.loops]


def _box(pts: Sequence[Pt]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _called(r: RoomIn | Room) -> str:
    return r.id if isinstance(r, Room) else "the room"
