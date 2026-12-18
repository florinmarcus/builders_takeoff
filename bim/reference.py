"""The reference storey's walls and openings, read from the reference BIM model (full circle step 1, part B).

The answer key the generated sheet is drawn from and our BIM model is scored against. Plain code, no AI. Metres,
the model's own plan frame (x east, y north). Design: architecture/design/bim.md, "a sheet in a firm's style".
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.unit

from bim.plans import CUT_M, hull, outline

Pt = tuple[float, float]
TOUCH_M = 0.010          # a wall touches the outer hull when a corner is this close to a hull side


@dataclass(frozen=True)
class RefOpening:
    guid: str
    kind: str                # "IfcDoor", "IfcWindow", or "" for an opening with no filling
    outline: tuple[Pt, ...]  # seen from above, metres
    bottom: float
    top: float


@dataclass(frozen=True)
class RefWall:
    guid: str
    name: str
    outline: tuple[Pt, ...]  # convex outline seen from above, metres
    bottom: float
    top: float
    elevation: float         # its storey's elevation, metres
    is_external: bool        # the IFC flag (Pset_WallCommon.IsExternal)
    openings: tuple[RefOpening, ...]

    def is_cut(self) -> bool:
        return self.bottom <= self.elevation + CUT_M <= self.top


def _settings():
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    return s


def storey_of(model: ifcopenshell.file, name: str):
    found = [s for s in model.by_type("IfcBuildingStorey") if s.Name == name]
    if len(found) != 1:
        raise KeyError(f"storey {name!r}: {len(found)} found")
    return found[0]


def elevation_of(model: ifcopenshell.file, storey) -> float:
    return float(storey.Elevation or 0.0) * ifcopenshell.util.unit.calculate_unit_scale(model)


def storey_walls(model: ifcopenshell.file, name: str) -> list[RefWall]:
    """Every wall of the storey with a body, in the file's order, each with its openings."""
    storey = storey_of(model, name)
    elev = elevation_of(model, storey)
    s = _settings()
    out = []
    for obj in sorted(ifcopenshell.util.element.get_decomposition(storey), key=lambda o: o.id()):   # a set: file order
        if not obj.is_a("IfcWall"):
            continue
        got = outline(model, obj.GlobalId, s)
        if got is None or len(got[0]) < 3:
            continue
        openings = []
        for rel in obj.HasOpenings:
            op = rel.RelatedOpeningElement
            og = outline(model, op.GlobalId, s)
            if og is None or len(og[0]) < 3:
                continue
            kind = next((f.RelatedBuildingElement.is_a() for f in op.HasFillings), "")
            openings.append(RefOpening(op.GlobalId, kind, tuple(og[0]), og[1], og[2]))
        ext = bool(ifcopenshell.util.element.get_pset(obj, "Pset_WallCommon", "IsExternal"))
        out.append(RefWall(obj.GlobalId, obj.Name or "", tuple(got[0]), got[1], got[2], elev, ext, tuple(openings)))
    return out


def _near_side(p: Pt, poly: list[Pt]) -> bool:
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2))
        if math.dist(p, (a[0] + dx * t, a[1] + dy * t)) <= TOUCH_M:
            return True
    return False


STRAIGHT_M = 0.001       # a hull corner this close to the line of its neighbours is no corner (float noise)


def outer_hull(walls: list[RefWall]) -> list[Pt]:
    """The convex hull of the walls' outlines, counter-clockwise, corners that are straight within 1 mm merged."""
    pts = hull([p for w in walls for p in w.outline])
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i, p in enumerate(pts):
            a, b = pts[i - 1], pts[(i + 1) % len(pts)]
            base = math.dist(a, b)
            if base > 0 and abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / base <= STRAIGHT_M:
                pts = pts[:i] + pts[i + 1:]
                changed = True
                break
    return pts


def external_walls(model: ifcopenshell.file, name: str) -> list[RefWall]:
    """The storey's external walls: flagged IsExternal, and on the outer hull of all flagged walls (a party wall is
    flagged too, but sits inside the building)."""
    flagged = [w for w in storey_walls(model, name) if w.is_external]
    if not flagged:
        return []
    h = outer_hull(flagged)
    return [w for w in flagged if any(_near_side(p, h) for p in w.outline)]


def storey_doors(model: ifcopenshell.file, name: str) -> list[RefOpening]:
    """Door openings in the storey's walls that the cut passes through."""
    out = []
    for w in storey_walls(model, name):
        out += [o for o in w.openings if o.kind == "IfcDoor" and o.bottom <= w.elevation + CUT_M <= o.top]
    return out
