"""The BIM model: one add API, every add checked by plain code (design: architecture/design/bim-model.md).

An add returns `Accepted` with an id, or `Refused` with the rule broken, its numbers, nearby ids and a hint; a
refused add leaves the BIM model unchanged. Every number carries a basis (bim-model.md). Domain code: no file, no
network, no AI.
"""
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import (
    Accepted,
    Basis,
    CeilingHole,
    CeilingHoleIn,
    DimensionString,
    Edge,
    Hole,
    HoleIn,
    LeafSize,
    LoneDoor,
    LoneDoorIn,
    Opening,
    OpeningIn,
    Question,
    Refused,
    Room,
    RoomIn,
    Source,
    StoreyIn,
    Told,
    Under,
    Value,
    Wall,
    WallIn,
    WallType,
    WallTypeIn,
)
from bim.bimmodel.floor_said import FloorSaid, FloorSaidIn
from bim.bimmodel.roof_elements import Roof, RoofIn, RoofPart, RoofPartIn, RoofSide
from bim.bimmodel.type_said import TypeSaidIn
from bim.bimmodel.wall_parts import WallPart, WallPartsIn

__all__ = ["Accepted", "Basis", "BimModel", "CeilingHole", "CeilingHoleIn", "DimensionString", "Edge", "FloorSaid", "FloorSaidIn", "Hole", "HoleIn", "LeafSize", "LoneDoor", "LoneDoorIn", "Opening", "OpeningIn", "Question", "Refused",
           "Roof", "RoofIn", "RoofPart", "RoofPartIn", "RoofSide", "Room", "RoomIn", "Source", "StoreyIn", "Told", "TypeSaidIn", "Under", "Value", "Wall", "WallIn", "WallPart", "WallPartsIn", "WallType", "WallTypeIn"]
