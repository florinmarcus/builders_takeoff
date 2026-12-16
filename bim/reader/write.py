"""Write what the reader found: `walls.json` and `walls.ifc` (ADR 0094, increment 1). Plain code.

IFC: one project, site, building and storey; each wall an IfcWall with an Axis (IfcPolyline) and a FootPrint
(the rectangle, IfcPolyline) in metres, x along the sheet, y up (the sheet's y down, turned). No body and no height:
a plan does not give one (rule 4). Ids come from the wall's own numbers and the timestamp is fixed, so two runs give
the same bytes.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid

from bim.reader.walls import Wall


FIXED_TIME = 1765843200   # 16 Dec 2026 00:00 UTC: a fixed stamp, so the file is the same every run


def _gid(*parts: object) -> str:
    return ifcopenshell.guid.compress(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest())


def write_walls(walls: list[Wall], out: Path, openings: tuple | list = ()) -> None:
    """walls.json (and openings.json when there are openings) and walls.ifc. Each opening: an IfcOpeningElement
    voiding its host IfcWall (IfcRelVoidsElement), filled by its IfcDoor or IfcWindow (IfcRelFillsElement), with
    the width read; no height (a plan does not give one)."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "walls.json").write_text(json.dumps([w.as_dict() for w in walls], indent=1) + "\n")
    if openings:
        (out / "openings.json").write_text(json.dumps([o.as_dict() for o in openings], indent=1) + "\n")
    f = ifcopenshell.file(schema="IFC4")
    person = f.createIfcPerson(None, None, "bim.reader")
    org = f.createIfcOrganization(None, "builders-takeoff")
    app = f.createIfcApplication(org, "0.1", "bim.reader", "bim.reader")
    owner = f.createIfcOwnerHistory(f.createIfcPersonAndOrganization(person, org), app, None, "NOCHANGE", None, None,
                                    None, FIXED_TIME)
    origin = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    ctx = f.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, origin, None)
    plan = f.createIfcGeometricRepresentationSubContext("Axis", "Model", None, None, None, None, ctx, None,
                                                       "MODEL_VIEW", None)
    units = f.createIfcUnitAssignment([f.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")])
    storey_name = walls[0].storey if walls else "storey"
    project = f.createIfcProject(_gid("project", storey_name), owner, "read from plan sheets", None, None, None,
                                 None, [ctx], units)
    place = f.createIfcLocalPlacement(None, origin)
    site = f.createIfcSite(_gid("site", storey_name), owner, "site", None, None, place, None, None, "ELEMENT")
    bld = f.createIfcBuilding(_gid("building", storey_name), owner, "building", None, None, place, None, None,
                              "ELEMENT")
    storey = f.createIfcBuildingStorey(_gid("storey", storey_name), owner, storey_name, None, None, place, None,
                                       None, "ELEMENT", None)
    f.createIfcRelAggregates(_gid("agg1", storey_name), owner, None, None, project, [site])
    f.createIfcRelAggregates(_gid("agg2", storey_name), owner, None, None, site, [bld])
    f.createIfcRelAggregates(_gid("agg3", storey_name), owner, None, None, bld, [storey])
    elems, wall_of = [], {}
    for w in walls:
        a, b = (w.start[0], -w.start[1]), (w.end[0], -w.end[1])
        ln = math.dist(a, b)
        nx, ny = (-(b[1] - a[1]) / ln * w.thickness / 2, (b[0] - a[0]) / ln * w.thickness / 2) if ln else (0, 0)
        pt = f.createIfcCartesianPoint
        axis = f.createIfcShapeRepresentation(plan, "Axis", "Curve2D", [f.createIfcPolyline([pt(a), pt(b)])])
        foot = f.createIfcShapeRepresentation(plan, "FootPrint", "Curve2D", [f.createIfcPolyline(
            [pt((a[0] + nx, a[1] + ny)), pt((b[0] + nx, b[1] + ny)), pt((b[0] - nx, b[1] - ny)),
             pt((a[0] - nx, a[1] - ny)), pt((a[0] + nx, a[1] + ny))])])
        key = (w.storey, w.start, w.end, w.thickness)
        elems.append(f.createIfcWall(_gid("wall", *key), owner, None, f"thickness {w.thickness:.3f} m", None,
                                     place, f.createIfcProductDefinitionShape(None, None, [axis, foot]), None, None))
        wall_of[(w.start, w.end)] = (elems[-1], w)
    for o in openings:
        host, w = wall_of[o.host]
        c = (o.centre[0], -o.centre[1])
        a, b = (w.start[0], -w.start[1]), (w.end[0], -w.end[1])
        ln = math.dist(a, b)
        u = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
        n = (-u[1] * w.thickness / 2, u[0] * w.thickness / 2)
        h = (u[0] * o.width / 2, u[1] * o.width / 2)
        corners = [(c[0] - h[0] + n[0], c[1] - h[1] + n[1]), (c[0] + h[0] + n[0], c[1] + h[1] + n[1]),
                   (c[0] + h[0] - n[0], c[1] + h[1] - n[1]), (c[0] - h[0] - n[0], c[1] - h[1] - n[1])]
        pt = f.createIfcCartesianPoint
        foot = f.createIfcShapeRepresentation(plan, "FootPrint", "Curve2D", [f.createIfcPolyline(
            [pt(p) for p in corners + corners[:1]])])
        okey = (o.kind, o.centre, o.width)
        op = f.createIfcOpeningElement(_gid("opening", *okey), owner, None, f"width {o.width:.3f} m", None, place,
                                       f.createIfcProductDefinitionShape(None, None, [foot]), None, "OPENING")
        f.createIfcRelVoidsElement(_gid("voids", *okey), owner, None, None, host, op)
        make = f.createIfcDoor if o.kind == "IfcDoor" else f.createIfcWindow
        filling = make(_gid("filling", *okey), owner, None, None, None, place, None, None, None, o.width)
        f.createIfcRelFillsElement(_gid("fills", *okey), owner, None, None, op, filling)
        elems.append(filling)
    if elems:
        f.createIfcRelContainedInSpatialStructure(_gid("contains", storey_name), owner, None, None, elems, storey)
    text = f.to_string()
    lines = [ln if not ln.startswith("FILE_NAME(") else
             "FILE_NAME('walls.ifc','2026-12-16T00:00:00',(''),(''),'IfcOpenShell','bim.reader','');"
             for ln in text.splitlines()]
    (out / "walls.ifc").write_text("\n".join(lines) + "\n")
