"""The adds of a roof: the part of `BimModel` that holds roofs (design: architecture/design/bim-model-roof.md). Used through `BimModel` only."""
from __future__ import annotations

from dataclasses import fields, replace

from bim.bimmodel import roof_rules, rules
from bim.bimmodel.elements import Accepted, Basis, Question, Result
from bim.bimmodel.roof_elements import Roof, RoofIn, RoofPart, RoofPartIn


class RoofAdds:
    _questions: dict[str, Question]
    _next: dict[str, int]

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

    def add_roof_part(self, p: RoofPartIn) -> Result:
        """A slope, a flat, or a dormer or chimney standing over them (bim-model-roof.md, "The checks")."""
        refused = rules.source_missing(p.source) or roof_rules.roof_open(p.roof, self._roofs)
        if refused:
            return refused
        held = self._parts_of(p.roof)
        measured = [("part's outline", p.basis, p.question)] + ([("pitch", p.pitch.basis, p.pitch.question)] if p.pitch else [])
        refused = (roof_rules.bad_part_geometry(p) or rules.basis_unanswered(measured, self._questions) or roof_rules.roof_part_on(p, held)
                   or roof_rules.slope_pitch(p) or roof_rules.slope_level(p) or roof_rules.side_kind(p) or roof_rules.parts_overlap(p, held))
        if refused:
            return refused
        pid = f"S{self._next['S']}"
        self._next["S"] += 1
        self._roof_parts[pid] = RoofPart(**{f.name: getattr(p, f.name) for f in fields(RoofPartIn)}, id=pid)
        return Accepted(pid)

    def close_roof(self, name: str, question: str | None = None) -> Result:
        """The checks on the whole roof. `question`: one held about a gap or a side that is still in doubt; the totals then carry it."""
        refused = roof_rules.roof_open(name, self._roofs)
        if refused:
            return refused
        roof, parts = self._roofs[name], self._parts_of(name)
        if question is None:
            refused = roof_rules.roof_cover(roof, parts) or roof_rules.sides_shared(parts)
        else:
            refused = rules.basis_unanswered([("whole roof", Basis.ASSUMED, question)], self._questions)
        refused = refused or roof_rules.slopes_meet(parts)
        if refused:
            return refused
        self._roofs[name] = replace(roof, closed=True, closed_with=question)
        return Accepted(name)

    def _parts_of(self, roof: str) -> list[RoofPart]:
        return [p for p in self._roof_parts.values() if p.roof == roof]
