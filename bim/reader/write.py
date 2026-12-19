"""Write walls as `walls.json` and `walls.ifc` (design: bim-reader.md, increment 1; the first reader that fed it,
`bim/reader/walls.py`, was removed in W1.180). Plain code.

IFC: one project, site, building and storey; each wall an IfcWall with an Axis (IfcPolyline) and a FootPrint
(the rectangle, IfcPolyline) in metres, x along the sheet, y up (the sheet's y down, turned). No body and no height:
a plan does not give one (rule 4). Ids come from the wall's own numbers and the timestamp is fixed, so two runs give
the same bytes.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid

Pt = tuple[float, float]


@dataclass(frozen=True)
class Wall:
    """A wall to write: its axis on the sheet (metres) and its thickness."""
    storey: str
    start: Pt                # metres on the sheet
    end: Pt
    thickness: float         # metres

    def as_dict(self) -> dict:
        return {"storey": self.storey, "start": list(self.start), "end": list(self.end),
                "thickness": self.thickness, "length": round(math.dist(self.start, self.end), 4)}

FIXED_TIME = 1765843200   # 16 Dec 2026 00:00 UTC: a fixed stamp, so the file is the same every run


def _gid(*parts: object) -> str:
    return ifcopenshell.guid.compress(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest())


def write_walls(walls: list[Wall], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "walls.json").write_text(json.dumps([w.as_dict() for w in walls], indent=1) + "\n")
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
    elems = []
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
    if elems:
        f.createIfcRelContainedInSpatialStructure(_gid("contains", storey_name), owner, None, None, elems, storey)
    text = f.to_string()
    lines = [ln if not ln.startswith("FILE_NAME(") else
             "FILE_NAME('walls.ifc','2026-12-16T00:00:00',(''),(''),'IfcOpenShell','bim.reader','');"
             for ln in text.splitlines()]
    (out / "walls.ifc").write_text("\n".join(lines) + "\n")
