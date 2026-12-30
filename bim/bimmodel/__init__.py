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
from bim.bimmodel.roof_elements import Roof, RoofIn, RoofPart, RoofPartIn, RoofSide
from bim.bimmodel.staircase import Staircase, StaircaseIn

__all__ = ["Accepted", "Basis", "BimModel", "CeilingHole", "CeilingHoleIn", "DimensionString", "Edge", "Hole", "HoleIn", "LeafSize", "LoneDoor", "LoneDoorIn", "Opening", "OpeningIn", "Question", "Refused",
           "Roof", "RoofIn", "RoofPart", "RoofPartIn", "RoofSide", "Room", "RoomIn", "Source", "Staircase", "StaircaseIn", "StoreyIn", "Told", "Under", "Value", "Wall", "WallIn", "WallType", "WallTypeIn"]
