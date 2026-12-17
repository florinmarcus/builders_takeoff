"""The BIM model: one add API, every add checked (ADR 0094 decision 5; design: architecture/design/bim-model.md).

The one owner of this state (ADR 0067): code outside adds through `add_wall`, `add_dimensions` and `close_storey`
only. Each returns `Accepted` or `Refused`; after a refusal the BIM model is exactly as it was.
"""
from __future__ import annotations

from bim.bimmodel import geometry as g
from bim.bimmodel import rules
from bim.bimmodel.elements import (
    Accepted,
    DimensionString,
    Line,
    Pt,
    Refused,
    Result,
    Wall,
    WallIn,
)

NEAR_M = 1.0
NEAR_MAX = 5


class BimModel:
    def __init__(self) -> None:
        self._walls: dict[str, Wall] = {}
        self._dimensions: dict[str, DimensionString] = {}
        self._closed: set[str] = set()
        self._areas: dict[str, float] = {}
        self._next = {"W": 1, "D": 1}

    # ---- reads ----------------------------------------------------------------------------------------------
    @property
    def walls(self) -> dict[str, Wall]:
        return dict(self._walls)

    @property
    def dimensions(self) -> dict[str, DimensionString]:
        return dict(self._dimensions)

    def is_closed(self, storey: str) -> bool:
        return storey in self._closed

    def footprint_area(self, storey: str) -> float:
        """The area inside the external walls' axes, m2; only for a closed storey (raises KeyError else)."""
        return self._areas[storey]

    def snapshot(self) -> tuple:
        """The whole state as a value: equal snapshots, equal BIM models."""
        return (tuple(self._walls.items()), tuple(self._dimensions.items()), tuple(sorted(self._closed)),
                tuple(sorted(self._areas.items())), tuple(sorted(self._next.items())))

    # ---- adds -----------------------------------------------------------------------------------------------
    def add_wall(self, w: WallIn) -> Result:
        refused = (rules.source_missing(w.source) or rules.storey_closed(w.storey, self._closed)
                   or rules.bad_wall_geometry(w))
        if refused:
            return refused
        face_a, face_b = w.face_a, _run_as(w.face_b, w.face_a)
        axis: Line = (g.midpoint(face_a[0], face_b[0]), g.midpoint(face_a[1], face_b[1]))
        t = (g.distance_to_line(face_b[0], face_a) + g.distance_to_line(face_b[1], face_a)) / 2
        near = self._near(w.storey)
        if g.length(axis) < rules.MIN_FACE_M:
            return Refused("bad-geometry", "The wall's axis is shorter than 10 mm.", {"length": g.length(axis)},
                           near(axis), "Measure the wall's ends again.")
        refused = (rules.faces_parallel(face_a, face_b, near) or rules.thickness(t, axis, near)
                   or rules.printed_length(g.length(axis), w.printed_length, axis, near)
                   or rules.no_crossing(axis, t, self._on(w.storey), near))
        if refused:
            return refused
        wid = self._take("W")
        self._walls[wid] = Wall(wid, w.storey, axis[0], axis[1], t, w.external, w.source, w.printed_length)
        return Accepted(wid)

    def add_dimensions(self, d: DimensionString) -> Result:
        refused = (rules.source_missing(d.source) or rules.storey_closed(d.storey, self._closed)
                   or rules.bad_dimension_geometry(d) or rules.chain_sum(d))
        if refused:
            return refused
        did = self._take("D")
        self._dimensions[did] = d
        return Accepted(did)

    def close_storey(self, storey: str) -> Result:
        """Checks 1 and 5 on the storey's external walls; once closed, the storey takes no more elements."""
        refused = rules.storey_closed(storey, self._closed)
        if refused:
            return refused
        near = self._near(storey)
        loop = rules.walls_close(storey, [w for w in self._on(storey) if w.external], near)
        if isinstance(loop, Refused):
            return loop
        area = g.shoelace_area(loop)
        refused = rules.footprint_area(storey, area, near, loop[0])
        if refused:
            return refused
        self._closed.add(storey)
        self._areas[storey] = area
        return Accepted(storey)

    # ---- helpers --------------------------------------------------------------------------------------------
    def _take(self, kind: str) -> str:
        n = self._next[kind]
        self._next[kind] = n + 1
        return f"{kind}{n}"

    def _on(self, storey: str) -> list[Wall]:
        return [w for w in self._walls.values() if w.storey == storey]

    def _near(self, storey: str) -> rules.Near:
        walls = self._on(storey)

        def near(focus: Pt | Line) -> tuple[str, ...]:
            def dist(w: Wall) -> float:
                axis = (w.start, w.end)
                if isinstance(focus[0], tuple):
                    return g.segment_distance(focus, axis)  # type: ignore[arg-type]
                return g.distance_to_segment(focus, axis)  # type: ignore[arg-type]
            ranked = sorted((dist(w), w.id) for w in walls)
            return tuple(i for d, i in ranked if d <= NEAR_M + rules.EPS)[:NEAR_MAX]
        return near


def _run_as(face: Line, like: Line) -> Line:
    """`face` turned, if need be, to run the same way as `like`."""
    if g.dot(g.sub(face[1], face[0]), g.sub(like[1], like[0])) < 0:
        return (face[1], face[0])
    return face


__all__ = ["BimModel"]
