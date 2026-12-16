"""Floor plans from a BIM model (ADR 0094, stage 1 of the full-circle test). Plain code, no model.

One plan per storey, cut at the architect's height (1.2 m above the storey, IfcOpenShell's default). Each object of
the storey is marked by how the plan shows it: `cut` (the plane passes through it, solid). Flow doc:
architecture/design/bim.md.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import ifcopenshell
import ifcopenshell.draw

SVG = "{http://www.w3.org/2000/svg}"
IFC_NS = "{http://www.ifcopenshell.org/ns}"
CUT_M = 1.2          # IfcOpenShell's storey cut height (section-height-from-storeys), metres above the storey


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


def storey_plans(model: ifcopenshell.file) -> dict[str, Plan]:
    """{storey GlobalId: Plan} for every storey the drawing has."""
    root = _draw(model)
    plans = {}
    for g in root.findall(SVG + "g"):
        guid = g.get(IFC_NS + "guid")
        if g.get("class") != "IfcBuildingStorey" or not guid:
            continue
        plan = Plan(storey=g.get(IFC_NS + "name") or guid, guid=guid, svg=g)
        for e in g.iter(SVG + "g"):
            cls = (e.get("class") or "").split()
            eg = e.get(IFC_NS + "guid")
            if eg and "cut" in cls:
                plan.shown[eg] = "cut"
            elif eg and "IfcSpace" in cls:
                plan.shown[eg] = "cut"
        plans[guid] = plan
    return plans
