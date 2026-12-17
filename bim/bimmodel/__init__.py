"""The BIM model: one add API, every add checked by plain code (ADR 0094 decision 5; design: bim-model.md).

An add returns `Accepted` with an id, or `Refused` with the rule broken, its numbers, nearby ids and a hint; a
refused add leaves the BIM model unchanged. Domain code: no file, no network, no AI.
"""
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import (
    Accepted,
    DimensionString,
    Refused,
    Source,
    Wall,
    WallIn,
)

__all__ = ["Accepted", "BimModel", "DimensionString", "Refused", "Source", "Wall", "WallIn"]
