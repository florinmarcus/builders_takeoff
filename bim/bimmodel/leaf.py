"""The hole from the leaf (W1.254; design: architecture/design/bim-model-inside.md, "The hole from the leaf")."""
from __future__ import annotations

from bim.bimmodel.elements import Basis, Value

FRAME_M = 0.050    # the frame above the leaf


def hole_height_from_leaf(leaf_height: Value, question: str) -> Value:
    """The hole's height where only the leaf's is printed: the leaf's plus 50 mm, assumed, under `question`. A leaf
    height that is missing leaves the hole's missing, with the leaf's question."""
    if leaf_height.number is None:
        return leaf_height
    return Value(leaf_height.number + FRAME_M, Basis.ASSUMED, question)
