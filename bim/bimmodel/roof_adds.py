"""The adds of a roof and of a room's sloping ceiling, which is a roof seen from inside: the part of `BimModel` that holds them
(design: architecture/design/bim-model-roof.md, bim-model-ceiling.md). Used through `BimModel` only."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields, replace

from bim.bimmodel import ceiling_planes, ceiling_rules, roof_rules, rules
from bim.bimmodel.elements import Accepted, Basis, Opening, Question, Result, Room, Source, Value, Wall
from bim.bimmodel.roof_elements import Roof, RoofIn, RoofPart, RoofPartIn


class RoofAdds:
    _questions: dict[str, Question]
    _next: dict[str, int]
    _rooms: dict[str, Room]
    _walls: dict[str, Wall]
    _openings: dict[str, Opening]

    def _start_roofs(self) -> None:
        self._roofs: dict[str, Roof] = {}
        self._roof_parts: dict[str, RoofPart] = {}
        self._next["S"] = 1

    def _roof_snapshot(self) -> tuple:
        return tuple(self._roofs.items()), tuple(self._roof_parts.items())

    @property
    def roofs(self) -> dict[str, Roof]:
        return dict(self._roofs)

    @property
    def roof_parts(self) -> dict[str, RoofPart]:
        return dict(self._roof_parts)

    def add_roof(self, r: RoofIn) -> Result:
        """A roof, before its parts: its outline on plan (bim-model-roof.md)."""
        refused = (rules.source_missing(r.source) or roof_rules.bad_roof_geometry(r) or roof_rules.roof_twice(r.name, self._roofs)
                   or rules.basis_unanswered([("roof's outline", r.basis, r.question)], self._questions))
        if refused:
            return refused
        self._roofs[r.name] = Roof(**{f.name: getattr(r, f.name) for f in fields(RoofIn)})
        return Accepted(r.name)

    def add_ceiling(self, room: str, source: Source) -> Result:
        """The sloping ceiling of a room held, before its parts: its outline is the room's own. The id is the name its parts give as `roof`
        (bim-model-ceiling.md)."""
        refused = rules.source_missing(source) or ceiling_rules.ceiling_room(room, self._rooms, self._roofs.values())
        name = f"ceiling of {room}"
        refused = refused or roof_rules.roof_twice(name, self._roofs)
        if refused:
            return refused
        r = self._rooms[room]
        self._roofs[name] = Roof(name, tuple(tuple(e.start for e in loop) for loop in r.loops), source, r.outline_basis, r.outline_question, room=room)
        return Accepted(name)

    def add_roof_part(self, p: RoofPartIn) -> Result:
        """A slope, a flat, or a dormer or chimney standing over them (bim-model-roof.md, "The checks"). In a room's ceiling a slope and a flat
        say how high they are; a slope with two heights and no pitch gets the pitch they give (bim-model-ceiling.md)."""
        refused = rules.source_missing(p.source) or roof_rules.roof_open(p.roof, self._roofs)
        if refused:
            return refused
        held, ceiling = self._parts_of(p.roof), self._roofs[p.roof].room is not None
        # a slope without a pitch is looked at as if it had one, until its own shape is known to be sound
        shape = replace(p, pitch=Value(45.0, Basis.CALCULATED)) if ceiling and p.kind == "slope" and p.pitch is None else p
        refused = roof_rules.bad_part_geometry(shape) or roof_rules.slope_level(p) if ceiling else None
        refused = refused or ceiling_rules.plane_heights(p, ceiling)
        if refused:
            return refused
        p = ceiling_planes.with_pitch(p)
        measured = [("part's outline", p.basis, p.question)] + ([("pitch", p.pitch.basis, p.pitch.question)] if p.pitch else [])
        measured += [("height along a line", h.height.basis, h.height.question) for h in p.heights]
        refused = (roof_rules.bad_part_geometry(p) or rules.basis_unanswered(measured, self._questions) or roof_rules.roof_part_on(p, held)
                   or roof_rules.slope_pitch(p) or roof_rules.slope_level(p) or roof_rules.side_kind(p) or roof_rules.parts_overlap(p, held)
                   or ceiling_rules.heights_agree(p) or ceiling_rules.ceiling_height(p))
        if refused:
            return refused
        pid = f"S{self._next['S']}"
        self._next["S"] += 1
        self._roof_parts[pid] = RoofPart(**{f.name: getattr(p, f.name) for f in fields(RoofPartIn)}, id=pid)
        return Accepted(pid)

    def close_roof(self, name: str, question: str | None = None, cut: Mapping[str, str] | None = None) -> Result:
        """The checks on the whole roof, or ceiling. `question`: one held about a gap or a side that is still in doubt; the totals then carry it.
        `cut`, a ceiling only: each opening that rises above it, with the question that asks why."""
        refused = roof_rules.roof_open(name, self._roofs)
        if refused:
            return refused
        roof, parts, cut = self._roofs[name], self._parts_of(name), dict(cut or {})
        if question is None:
            refused = (ceiling_rules.ceiling_cover if roof.room else roof_rules.roof_cover)(roof, parts) or roof_rules.sides_shared(parts)
        else:
            refused = rules.basis_unanswered([("whole roof", Basis.ASSUMED, question)], self._questions)
        refused = refused or roof_rules.slopes_meet(parts)
        if roof.room is not None:
            refused = (refused or ceiling_rules.planes_close(parts)
                       or rules.basis_unanswered([("cut opening", Basis.ASSUMED, q) for q in cut.values()], self._questions)
                       or ceiling_rules.openings_under(self._rooms[roof.room], parts, self._walls, list(self._openings.values()), cut, question))
        if refused:
            return refused
        self._roofs[name] = replace(roof, closed=True, closed_with=question, cut=tuple(cut.items()) if roof.room is not None else ())
        return Accepted(name)

    def _parts_of(self, roof: str) -> list[RoofPart]:
        return [p for p in self._roof_parts.values() if p.roof == roof]
