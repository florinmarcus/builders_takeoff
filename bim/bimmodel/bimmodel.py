"""The BIM model: one add API, every add checked (design: architecture/design/bim-model.md).

The one owner of this state (design: code-guidelines.md, one validator per state): code outside adds through
`add_storey`, `add_wall_type`, `add_wall`, `add_opening`, `add_lone_door`, `add_room`, `add_hole`, `add_ceiling_hole`, `add_roof`, `add_roof_part`, `say_floor`, `add_wall_parts`, `say_type`, `add_dimensions`, `ask`, `answer`, `close_storey` and `close_roof` only. Each returns `Accepted` or `Refused`; after a refusal the BIM model is exactly as it was.
"""
from __future__ import annotations

from dataclasses import fields, replace

from bim.bimmodel import geometry as g
from bim.bimmodel import hole_rules, lone_door_rules, room_rules, rules
from bim.bimmodel.body_ring import BodyRing, body_ring
from bim.bimmodel.elements import (
    Accepted,
    Basis,
    CeilingHole,
    CeilingHoleIn,
    DimensionString,
    Hole,
    HoleIn,
    Line,
    LoneDoor,
    LoneDoorIn,
    Opening,
    OpeningIn,
    Pt,
    Question,
    Refused,
    Result,
    Room,
    RoomIn,
    StoreyIn,
    Value,
    Wall,
    WallIn,
    WallType,
    WallTypeIn,
)
from bim.bimmodel.floor_said import FloorSaidAdds
from bim.bimmodel.roof_adds import RoofAdds
from bim.bimmodel.type_said import TypeSaidAdds
from bim.bimmodel.wall_parts import WallPartAdds

NEAR_M = 1.0
NEAR_MAX = 5


class BimModel(RoofAdds, FloorSaidAdds, WallPartAdds, TypeSaidAdds):
    def __init__(self) -> None:
        self._storeys: dict[str, StoreyIn] = {}
        self._wall_types: dict[str, WallType] = {}
        self._walls: dict[str, Wall] = {}
        self._dimensions: dict[str, DimensionString] = {}
        self._openings: dict[str, Opening] = {}
        self._lone_doors: dict[str, LoneDoor] = {}
        self._rooms: dict[str, Room] = {}
        self._holes: dict[str, Hole] = {}
        self._ceiling_holes: dict[str, CeilingHole] = {}
        self._closed: set[str] = set()
        self._areas: dict[str, float] = {}
        self._loops: dict[str, tuple[tuple[Pt, str], ...]] = {}
        self._rings: dict[str, tuple[BodyRing, str]] = {}     # a ring that only the walls' bodies make, and its question
        self._questions: dict[str, Question] = {}
        self._next = {"W": 1, "D": 1, "Q": 1, "O": 1, "T": 1, "R": 1, "H": 1, "L": 1}
        self._start_roofs()
        self._start_floor_said()
        self._start_wall_parts()
        self._start_types_said()

    # ---- reads ----------------------------------------------------------------------------------------------
    @property
    def storeys(self) -> dict[str, StoreyIn]:
        return dict(self._storeys)

    @property
    def wall_types(self) -> dict[str, WallType]:
        return dict(self._wall_types)

    @property
    def walls(self) -> dict[str, Wall]:
        return dict(self._walls)

    @property
    def openings(self) -> dict[str, Opening]:
        return dict(self._openings)

    @property
    def lone_doors(self) -> dict[str, LoneDoor]:
        """The doors held with no wall (W1.377): never among the openings, which each have one."""
        return dict(self._lone_doors)

    @property
    def rooms(self) -> dict[str, Room]:
        return dict(self._rooms)

    @property
    def holes(self) -> dict[str, Hole]:
        return dict(self._holes)

    @property
    def ceiling_holes(self) -> dict[str, CeilingHole]:
        return dict(self._ceiling_holes)

    @property
    def dimensions(self) -> dict[str, DimensionString]:
        return dict(self._dimensions)

    @property
    def questions(self) -> dict[str, Question]:
        return dict(self._questions)

    def is_closed(self, storey: str) -> bool:
        return storey in self._closed

    def footprint_area(self, storey: str) -> float:
        """The area inside the external walls' axes, m2; only for a closed storey (raises KeyError else). Storeys
        closed together (one floor, several parts) share the one area and the one loop."""
        return self._areas[storey]

    def loop(self, storey: str) -> tuple[tuple[Pt, str], ...]:
        """The closed storey's loop of external walls: each corner, in order, with the id of the wall that runs from
        it to the next corner: on the walls' middle lines, or for a ring by bodies (`body_ring`) on their outer faces. Only for a closed storey
        (raises KeyError else)."""
        return self._loops[storey]

    def body_ring(self, storey: str) -> tuple[BodyRing, str] | None:
        """The closed storey's ring with its question, where only the walls' bodies make it; else None. An open storey raises KeyError."""
        self._loops[storey]                                   # an open storey has none
        return self._rings.get(storey)

    def snapshot(self) -> tuple:
        """The whole state as a value: equal snapshots, equal BIM models."""
        return (tuple(self._storeys.items()), tuple(self._walls.items()), tuple(self._dimensions.items()),
                tuple(self._openings.items()), tuple(sorted(self._closed)), tuple(sorted(self._areas.items())), tuple(sorted(self._loops.items())),
                tuple(sorted((n, q) for n, (_, q) in self._rings.items())),
                tuple(self._questions.items()), tuple(self._wall_types.items()),
                tuple(self._rooms.items()), tuple(self._holes.items()), tuple(self._ceiling_holes.items()), tuple(self._lone_doors.items()),
                self._roof_snapshot(), tuple(self._floor_said.items()), tuple(self._wall_parts.items()),
                tuple(self._types_said.items()), tuple(sorted(self._next.items())))

    # ---- adds -----------------------------------------------------------------------------------------------
    def add_storey(self, s: StoreyIn) -> Result:
        """A storey, before any element on it: its floor level and floor-to-floor height, each a `Value`."""
        refused = (rules.source_missing(s.source) or rules.bad_storey_geometry(s)
                   or rules.storey_twice(s.name, self._storeys)
                   or rules.basis_unanswered([("floor level", s.floor_level.basis, s.floor_level.question),
                                              ("storey height", s.height.basis, s.height.question)],
                                             self._questions)
                   or rules.storey_height(s.height.number) or rules.storeys_stack(s, list(self._storeys.values()))
                   or rules.storey_under_feet(s, self._storeys, list(self._walls.values()),
                                              list(self._openings.values())))
        if refused:
            return refused
        self._storeys[s.name] = s
        return Accepted(s.name)

    def add_wall_type(self, t: WallTypeIn) -> Result:
        """A row of the wall legend, before the walls drawn as it (bim-model-inside.md)."""
        thick = [] if t.thickness is None else [("type's thickness", t.thickness.basis, t.thickness.question)]
        refused = (rules.source_missing(t.source) or rules.bad_wall_type(t)
                   or rules.basis_unanswered(thick, self._questions)
                   or rules.type_twice(t, list(self._wall_types.values())))
        if refused:
            return refused
        tid = self._take("T")
        self._wall_types[tid] = WallType(tid, t.mark, t.use, t.frame, t.source, t.thickness)
        return Accepted(tid)

    def add_wall(self, w: WallIn) -> Result:
        questions = self._questions
        refused = (rules.source_missing(w.source) or rules.storey_unknown(w.storey, self._storeys)
                   or rules.storey_closed(w.storey, self._closed)
                   or room_rules.rooms_held(w.storey, list(self._rooms.values())) or rules.bad_wall_geometry(w)
                   or rules.thickness_judged(w) or rules.basis_unanswered(_measured_wall(w), questions)
                   or rules.status_unanswered(w, questions) or rules.type_unknown(w, self._wall_types)
                   or rules.type_unanswered(w, questions) or rules.inside_height(w))
        if refused:
            return refused
        face_a, face_b = w.face_a, _run_as(w.face_b, w.face_a)
        axis: Line = (g.midpoint(face_a[0], face_b[0]), g.midpoint(face_a[1], face_b[1]))
        t = (g.distance_to_line(face_b[0], face_a) + g.distance_to_line(face_b[1], face_a)) / 2
        near = self._near(w.storey)
        if g.length(axis) < rules.MIN_FACE_M:
            return Refused("bad-geometry", "The wall's axis is shorter than 10 mm.", {"length": g.length(axis)},
                           near(axis), "Measure the wall's ends again.")
        given_t = _number(w.thickness)
        limits = rules.thickness_range(w, questions)
        type_t = _number(self._wall_types[w.type].thickness) if w.type is not None else None
        noise = any(rules.in_noise(t, x, w.grid_step) for x in (limits, rules.sure_range(w, questions)))
        refused = (rules.faces_parallel(face_a, face_b, near) or (not noise and rules.thickness(t, limits, axis, near))
                   or (given_t is not None and rules.thickness(given_t, limits, axis, near))
                   or rules.type_thickness(t, type_t, axis, near) or rules.type_thickness(given_t, type_t, axis, near)
                   or rules.printed_length(g.length(axis), _number(w.printed_length), axis, near)
                   or rules.no_crossing(axis, t, self._on(w.storey), near)
                   or rules.lining_is_wall(w, axis, t, self._on(w.storey))
                   or rules.wall_height(_number(w.height), axis, near)
                   or rules.wall_taller(_number(w.height), self._storeys[w.storey].height.number, w.spans, axis,
                                        near)
                   or rules.wall_foot(_number(w.foot_below), self._storeys[w.storey],
                                      list(self._storeys.values()), axis, near))
        if refused:
            return refused
        wid = self._take("W")
        basis, question = w.basis, w.question
        if noise or rules.uneven(face_a, face_b):             # W1.346, W1.354: never the caller's to say or to skip
            basis, question = Basis.ASSUMED, self.ask(rules.UNEVEN, w.storey, (wid,)).id
            if w.question in self._questions:                 # what the wall came with stays asked, and names it
                q = self._questions[w.question]
                self._questions[q.id] = replace(q, elements=tuple(dict.fromkeys((*q.elements, wid))))
        tv = w.thickness if w.thickness is not None else Value(t, basis, question)
        self._walls[wid] = Wall(wid, w.storey, axis[0], axis[1], t, w.external, w.source, basis,
                                 w.printed_length, question, face_a, face_b, w.height, w.spans, tv, w.foot_below, w.type,
                                 w.type_question, w.status, w.status_question, w.own_wall, w.grid_step)
        return Accepted(wid)

    def add_opening(self, o: OpeningIn) -> Result:
        """A window, a door or a hole with neither in a wall held (bim-model.md, "Openings in walls"): it lies within the
        wall's axis or one of its faces, between the wall's foot and head, and overlaps no other opening in that wall.
        In an inside wall it says its status; a door's leaf fits its hole (bim-model-inside.md, "The checks")."""
        refused = rules.source_missing(o.source) or rules.wall_unknown(o.wall, self._walls)
        if refused:
            return refused
        w = self._walls[o.wall]
        questions = self._questions
        refused = (rules.storey_closed(w.storey, self._closed) or rules.bad_opening_geometry(o)
                   or rules.size_judged(o) or rules.basis_unanswered(_measured_opening(o), questions)
                   or rules.arched_head(o, questions) or rules.opening_status_unanswered(o, w, questions)
                   or rules.opening_size(o) or rules.leaf_size(o) or rules.opening_in_wall(o, w)
                   or rules.opening_in_height(o, self._wall_height(w), w, rules.deepest_foot(
                       self._storeys[w.storey], list(self._storeys.values())))
                   or rules.openings_overlap(o, [p for p in self._openings.values() if p.wall == o.wall]))
        if refused:
            return refused
        oid = self._take("O")
        self._openings[oid] = Opening(oid, w.storey, o.wall, o.kind, o.offset, o.sill, o.width, o.height, o.source,
                                      o.size_judged, o.shape, o.shape_question, o.mark, o.leaf, o.leaf_size, o.fire,
                                      o.status, o.status_question)
        return Accepted(oid)

    def add_lone_door(self, d: LoneDoorIn) -> Result:
        """A door drawn where no wall is held (bim-model.md, "A door that stands by itself"): assumed, with its question; no wall held runs along it and
        no other door stands there. Its id is of the openings' row."""
        refused = rules.source_missing(d.source) or rules.storey_unknown(d.storey, self._storeys) or rules.storey_closed(d.storey, self._closed)
        refused = (refused or lone_door_rules.bad_door_geometry(d) or lone_door_rules.never_sure(d, self._questions)
                   or lone_door_rules.has_wall(d, self._on(d.storey))
                   or lone_door_rules.door_there(d, [o for o in self._lone_doors.values() if o.storey == d.storey],
                                                 [o for o in self._openings.values() if o.storey == d.storey], self._walls))
        if refused:
            return refused
        oid = self._take("O")
        self._lone_doors[oid] = LoneDoor(**{f.name: getattr(d, f.name) for f in fields(LoneDoorIn)}, id=oid)
        return Accepted(oid)

    def add_room(self, r: RoomIn) -> Result:
        """A room between walls held (bim-model-inside.md, "Rooms"): its edges lie on what they name, no wall and no
        other room lies in it. Every wall of its storeys comes before it."""
        refused = rules.source_missing(r.source) or (rules.source_missing(r.ceiling_told.source) if r.ceiling_told else None)
        for name in r.storeys:
            refused = refused or rules.storey_unknown(name, self._storeys) or rules.storey_closed(name, self._closed)
        if refused:
            return refused
        storeys = [self._storeys[n] for n in r.storeys]
        questions = self._questions
        refused = (rules.parts_apart(storeys) or rules.floor_levels(storeys) or room_rules.bad_room_geometry(r)
                   or room_rules.room_assumed(r) or rules.basis_unanswered(_measured_room(r), questions)
                   or room_rules.room_closed(r))
        if refused:
            return refused
        near = [o for o in self._rooms.values() if set(o.storeys) & set(r.storeys)]
        area = g.shoelace_area([e.start for e in r.loops[0]]) - sum(
            g.shoelace_area([e.start for e in loop]) for loop in r.loops[1:]) if r.loops else None
        refused = (room_rules.room_edge(r, self._walls)
                   or room_rules.room_hides_wall(r, [w for w in self._walls.values() if w.storey in r.storeys])
                   or room_rules.room_label(r, near, questions) or room_rules.rooms_overlap(r, near)
                   or room_rules.room_area(r, area) or room_rules.room_height(r, storeys))
        if refused:
            return refused
        rid = self._take("R")
        self._rooms[rid] = Room(**{f.name: getattr(r, f.name) for f in fields(RoomIn)}, id=rid, outline_area=area)
        return Accepted(rid)

    def add_hole(self, h: HoleIn) -> Result:
        """A hole in a storey's floor (bim-model-inside.md, "A hole in a floor"): inside the rooms held on it, over no other hole."""
        refused = rules.source_missing(h.source) or rules.storey_unknown(h.storey, self._storeys) or rules.storey_closed(h.storey, self._closed)
        if refused:
            return refused
        measured = [("hole's outline", h.basis, h.question)] + ([("hole's place over the storey below", h.under.basis, h.under.question)] if h.under else [])
        refused = (hole_rules.bad_hole_geometry(h) or rules.basis_unanswered(measured, self._questions)
                   or hole_rules.hole_in_storey(h, [r for r in self._rooms.values() if h.storey in r.storeys], self._on(h.storey))
                   or hole_rules.holes_overlap(h, [o for o in self._holes.values() if o.storey == h.storey])
                   or hole_rules.hole_under(h, self._storeys))
        if refused:
            return refused
        hid = self._take("H")
        self._holes[hid] = Hole(**{f.name: getattr(h, f.name) for f in fields(HoleIn)}, id=hid)
        return Accepted(hid)

    def add_ceiling_hole(self, h: CeilingHoleIn) -> Result:
        """A hole in a room's own ceiling, such as a roof light (bim-model-inside.md, "A hole in a ceiling"): in that room, over no other one."""
        refused = rules.source_missing(h.source) or room_rules.room_unknown(h.room, self._rooms)
        if refused:
            return refused
        room = self._rooms[h.room]
        rooms = [r for r in self._rooms.values() if set(r.storeys) & set(room.storeys)]
        refused = (rules.storey_closed(room.storey, self._closed) or hole_rules.bad_ceiling_hole(h)
                   or rules.basis_unanswered([("outline of the hole in the ceiling", h.basis, h.question)], self._questions)
                   or hole_rules.ceiling_hole_slope(h, room) or hole_rules.ceiling_hole_in_room(h, room, rooms)
                   or hole_rules.ceiling_holes_overlap(h, [o for o in self._ceiling_holes.values() if o.room in {r.id for r in rooms}]))
        if refused:
            return refused
        lid = self._take("L")
        self._ceiling_holes[lid] = CeilingHole(**{f.name: getattr(h, f.name) for f in fields(CeilingHoleIn)}, id=lid)
        return Accepted(lid)

    def add_dimensions(self, d: DimensionString) -> Result:
        refused = (rules.source_missing(d.source) or rules.storey_unknown(d.storey, self._storeys)
                   or rules.storey_closed(d.storey, self._closed)
                   or rules.bad_dimension_geometry(d)
                   or rules.basis_unanswered(_measured_dimensions(d), self._questions) or rules.chain_sum(d))
        if refused:
            return refused
        did = self._take("D")
        self._dimensions[did] = d
        return Accepted(did)

    def ask(self, cause: str, storey: str, elements: tuple[str, ...]) -> Result:
        """A grouped question: one per cause and storey (bim-model.md). Asking again with the same cause and storey
        answers the same id and adds the new element ids (in order, no repeats)."""
        refused = rules.bad_question(cause, storey, elements)
        if refused:
            return refused
        for q in self._questions.values():
            if q.cause == cause and q.storey == storey:
                more = tuple(e for e in dict.fromkeys(elements) if e not in q.elements)
                self._questions[q.id] = replace(q, elements=q.elements + more)
                return Accepted(q.id)
        qid = self._take("Q")
        self._questions[qid] = Question(qid, cause, storey, tuple(dict.fromkeys(elements)))
        return Accepted(qid)

    def answer(self, question: str, said: str) -> Result:
        """The estimator's answer, kept on its question (bim-model.md). One answer a question: another is a new run."""
        refused = rules.bad_answer(question, said, self._questions)
        if refused:
            return refused
        self._questions[question] = replace(self._questions[question], answer=said)
        return Accepted(question)

    def ring_by_bodies(self, storey: str, with_parts: tuple[str, ...] = ()) -> BodyRing | str:
        """The ring the outside walls make by their bodies, or why they make none. It changes nothing: whoever closes the storey by it
        asks a question first and gives its id to `close_storey`."""
        walls = [w for w in self._walls.values() if w.storey in (storey, *with_parts)]
        return body_ring([w for w in walls if w.external], [w for w in walls if not w.external])

    def close_storey(self, storey: str, with_parts: tuple[str, ...] = (), by_bodies: str | None = None) -> Result:
        """Checks 1 and 5 on the storey's external walls; once closed, the storey takes no more elements.
        `with_parts` names the storeys of the building's other parts on the same floor (W1.211): their external
        walls and this storey's make the one loop, and all of them close together. `by_bodies`: the question under which a ring that only the
        walls' bodies make is taken (`ring_by_bodies`); its lengths are then assumed. With none given such a floor stays open."""
        group = (storey, *with_parts)
        refused = None
        for name in group:
            refused = refused or rules.storey_unknown(name, self._storeys) or rules.storey_closed(name, self._closed)
        held = [self._storeys[n] for n in group] if refused is None else []
        refused = refused or rules.parts_apart(held) or rules.floor_levels(held)
        if refused:
            return refused
        near = self._near(*group)
        walls = [w for w in self._walls.values() if w.storey in group]
        for i, w in enumerate(walls):                      # rule 4 across the parts: on add it ran per storey
            others = [o for o in walls[:i] if o.storey != w.storey]
            refused = rules.no_crossing((w.start, w.end), w.thickness, others, near)
            if refused:
                return refused
        refused = rules.lining_is_wall_across(walls) or room_rules.rooms_across(      # the same: on add, per storey
            [r for r in self._rooms.values() if set(r.storeys) & set(group)], walls)
        if refused:
            return refused
        label = " + ".join(group)
        loop = rules.walls_close(label, [w for w in walls if w.external], near)
        ring = None
        if isinstance(loop, Refused):
            ring = self._asked_ring(loop, group, by_bodies)
            if isinstance(ring, Refused):
                return ring
            loop = [(e.start, self._walls[e.id]) for e in ring.edges]
        refused = rules.each_part_in_loop(group, loop)
        if refused:
            return refused
        corners = [c for c, _ in loop]
        area = ring.area if ring else g.shoelace_area(corners)
        refused = rules.footprint_area(label, area, near, corners[0])
        if refused:
            return refused
        for name in group:
            self._closed.add(name)
            self._areas[name] = area
            self._loops[name] = tuple((c, w.id) for c, w in loop)
            if ring:
                self._rings[name] = ring, by_bodies
        return Accepted(storey)

    def _asked_ring(self, no: Refused, group: tuple[str, ...], question: str | None) -> BodyRing | Refused:
        """The ring by bodies where the middle lines make none, `no`: only under a question."""
        if question is None:
            return no
        if refused := rules.basis_unanswered([("ring by the walls' bodies", Basis.ASSUMED, question)], self._questions):
            return refused
        ring = self.ring_by_bodies(group[0], group[1:])
        return ring if isinstance(ring, BodyRing) else replace(no, hint=f"{no.hint} By the walls' bodies: {ring}.")

    # ---- helpers --------------------------------------------------------------------------------------------
    def _take(self, kind: str) -> str:
        n = self._next[kind]
        self._next[kind] = n + 1
        return f"{kind}{n}"

    def _wall_height(self, w: Wall) -> float | None:
        """The wall's own height, else its storey's; None while it is missing."""
        return _number(w.height if w.height is not None else self._storeys[w.storey].height)

    def _on(self, storey: str) -> list[Wall]:
        return [w for w in self._walls.values() if w.storey == storey]

    def _near(self, *storeys: str) -> rules.Near:
        walls = [w for w in self._walls.values() if w.storey in storeys]

        def near(focus: Pt | Line) -> tuple[str, ...]:
            def dist(w: Wall) -> float:
                axis = (w.start, w.end)
                if isinstance(focus[0], tuple):
                    return g.segment_distance(focus, axis)  # type: ignore[arg-type]
                return g.distance_to_segment(focus, axis)  # type: ignore[arg-type]
            ranked = sorted((dist(w), w.id) for w in walls)
            return tuple(i for d, i in ranked if d <= NEAR_M + rules.EPS)[:NEAR_MAX]
        return near


def _number(v: Value | None) -> float | None:
    return None if v is None else v.number


def _measured_wall(w: WallIn) -> list[tuple[str, Basis, str | None]]:
    out = [("wall's faces", w.basis, w.question)]
    for name, v in (("printed length", w.printed_length), ("wall's height", w.height),
                    ("wall's foot", w.foot_below), ("wall's thickness", w.thickness)):
        if v is not None:
            out.append((name, v.basis, v.question))
    return out


def _measured_opening(o: OpeningIn) -> list[tuple[str, Basis, str | None]]:
    return [(name, v.basis, v.question) for name, v in [*rules.opening_values(o), *rules.leaf_values(o)]]


def _measured_room(r: RoomIn) -> list[tuple[str, Basis, str | None]]:
    out = [("room's outline", r.outline_basis, r.outline_question), ("room's height", r.height.basis, r.height.question)]
    if r.printed_area is not None:
        out.append(("printed area", r.printed_area.basis, r.printed_area.question))
    if r.ceiling_told is not None:
        out.append(("room's ceiling", r.ceiling_told.basis, r.ceiling_told.question))
    return out


def _measured_dimensions(d: DimensionString) -> list[tuple[str, Basis, str | None]]:
    return [("overall dimension", d.overall.basis, d.overall.question)] + [
        (f"chain part {i + 1}", c.basis, c.question) for i, c in enumerate(d.chain)]


def _run_as(face: Line, like: Line) -> Line:
    """`face` turned, if need be, to run the same way as `like`."""
    if g.dot(g.sub(face[1], face[0]), g.sub(like[1], like[0])) < 0:
        return (face[1], face[0])
    return face


__all__ = ["BimModel"]
