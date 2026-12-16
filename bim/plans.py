"""Floor plans from a BIM model (ADR 0094, stage 1 of the full-circle test). Plain code, no model.

One plan per storey, cut at the architect's height (1.2 m above the storey, IfcOpenShell's default). Each object of
the storey is marked by how its plan shows it:

- `cut`: the cut passes through it (solid). Drawn by IfcOpenShell, or by us when IfcOpenShell leaves it off.
- `symbol`: IfcOpenShell draws it as a symbol only (a door swing), not cut; replaced by `above` when the object is
  wholly above the cut.
- `above`: wholly above the cut: its outline seen from below, dashed (Florin, 16 Dec, option b).
- `below`: wholly below the cut: its outline seen from above, solid.

Outlines we draw are the convex hull of the object's body seen from above, placed with the storey's own drawing
matrix. Flow doc: architecture/design/bim.md.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import ifcopenshell
import ifcopenshell.draw
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.shape
import ifcopenshell.util.unit

SVG = "{http://www.w3.org/2000/svg}"
IFC_NS = "{http://www.ifcopenshell.org/ns}"
CUT_M = 1.2          # IfcOpenShell's storey cut height (section-height-from-storeys), metres above the storey
DASH = "1.5,1"       # paper mm: dash and gap of an object above the cut
KINDS = ("IfcSpace", "IfcWall", "IfcDoor", "IfcWindow")   # what each plan must show; the test's answer key

ET.register_namespace("", SVG[1:-1])
ET.register_namespace("ifc", IFC_NS[1:-1])


@dataclass
class Plan:
    """One storey's drawing: its SVG group, and how each object (by GlobalId) is shown on it."""
    storey: str
    guid: str
    svg: ET.Element
    shown: dict[str, str] = field(default_factory=dict)


def _draw(model: ifcopenshell.file) -> ET.Element:
    settings = ifcopenshell.draw.draw_settings(auto_floorplan=True, space_names=True, door_arcs=True,
                                               scale=1 / 100, width=1189, height=841)
    return ET.fromstring(ifcopenshell.draw.main(settings, [model]))


def hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Convex hull, counter-clockwise, no repeated end point (monotone chain)."""
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


def outline(model: ifcopenshell.file, guid: str, settings) -> tuple[list[tuple[float, float]], float, float] | None:
    """(plan outline in model metres, bottom, top) of an object's body, or None when it has no body."""
    try:
        shape = ifcopenshell.geom.create_shape(settings, model.by_guid(guid))
    except RuntimeError:
        return None
    geom = shape.geometry   # read while `shape` is alive: its buffers are freed with it
    v = ifcopenshell.util.shape.get_vertices(geom)
    return (hull([(float(x), float(y)) for x, y, _ in v]),
            float(ifcopenshell.util.shape.get_bottom_elevation(geom)),
            float(ifcopenshell.util.shape.get_top_elevation(geom)))


def to_paper(matrix: list[list[float]], pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Model metres to paper mm. IfcOpenShell's `matrix3` leaves out the SVG's y flip (paper y runs down): checked
    against its own cut walls, 16 Dec (test_our_outlines_land_where_ifcopenshell_draws)."""
    return [(matrix[0][0] * x + matrix[0][1] * y + matrix[0][2],
             matrix[1][2] - (matrix[1][0] * x + matrix[1][1] * y)) for x, y in pts]


def _drop(svg: ET.Element, guid: str) -> None:
    """Remove IfcOpenShell's groups for one object from a storey's drawing."""
    for parent in list(svg.iter()):
        for child in list(parent):
            if child.get(IFC_NS + "guid") == guid:
                parent.remove(child)


def _add(plan: Plan, obj, mark: str, paper: list[tuple[float, float]]) -> None:
    g = ET.SubElement(plan.svg, SVG + "g", {"class": f"{mark} {obj.is_a()}", IFC_NS + "guid": obj.GlobalId,
                                            IFC_NS + "name": obj.Name or ""})
    d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in paper) + " Z"
    style = {"d": d, "fill": "none", "stroke": "#222222", "stroke-width": "0.3"}
    if mark == "above":
        style["stroke-dasharray"] = DASH
    ET.SubElement(g, SVG + "path", style)
    plan.shown[obj.GlobalId] = mark


def storey_plans(model: ifcopenshell.file) -> dict[str, Plan]:
    """{storey GlobalId: Plan} for every storey the drawing has; every room, wall, door, window it holds is shown."""
    root = _draw(model)
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    plans = {}
    for g in root.findall(SVG + "g"):
        guid = g.get(IFC_NS + "guid")
        if g.get("class") != "IfcBuildingStorey" or not guid:
            continue
        plan = Plan(storey=g.get(IFC_NS + "name") or guid, guid=guid, svg=g)
        for e in g.iter(SVG + "g"):
            cls = (e.get("class") or "").split()
            eg = e.get(IFC_NS + "guid")
            if not eg:
                continue
            if "cut" in cls or "IfcSpace" in cls:
                plan.shown[eg] = "cut"
            elif plan.shown.get(eg) != "cut":
                plan.shown[eg] = "symbol"
        storey = model.by_guid(guid)
        cut = float(storey.Elevation or 0.0) * ifcopenshell.util.unit.calculate_unit_scale(model) + CUT_M
        matrix = json.loads(g.get(IFC_NS + "matrix3"))
        for obj in ifcopenshell.util.element.get_decomposition(storey):
            if not any(obj.is_a(k) for k in KINDS):
                continue
            if plan.shown.get(obj.GlobalId) == "cut":
                continue
            got = outline(model, obj.GlobalId, settings)
            if got is None or len(got[0]) < 3:
                continue
            pts, bottom, top = got
            mark = "above" if bottom >= cut else "below" if top <= cut else "cut"
            if plan.shown.get(obj.GlobalId) == "symbol":
                if mark != "above":
                    continue                      # a door swing at floor level: IfcOpenShell's symbol stands
                _drop(plan.svg, obj.GlobalId)     # the swing of a door above the cut is not drawn solid
            _add(plan, obj, mark, to_paper(matrix, pts))
        plans[guid] = plan
    return plans
