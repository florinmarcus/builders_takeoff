"""The BIM model's rules on what a floor is made of, one function each (design: architecture/design/build-ups.md).

Each returns a `Refused` when it is broken, else None.
"""
from __future__ import annotations

import re
from collections.abc import Collection, Sequence

from bim.bimmodel.elements import Basis, BuildUp, BuildUpIn, Refused

SIZE_MM = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*mm\b", re.IGNORECASE)


def bad_build_up(b: BuildUpIn) -> Refused | None:
    """At least one storey, each once; at least one layer; no layer and no part without words."""
    why = None
    if not b.storeys or len(set(b.storeys)) != len(b.storeys):
        why = "names no storey, or one twice"
    elif not b.layers:
        why = "has no layer"
    elif not all(x.words.strip() for x in b.layers) or (b.part is not None and not b.part.strip()):
        why = "has a layer or a part with no words"
    return Refused("bad-build-up", f"The build-up {why}.", {}, (), "Give its storeys, and each layer's words as printed.") if why else None


def layer_printed(b: BuildUpIn) -> Refused | None:
    """A layer's thickness is printed in its own words, to the millimetre."""
    for x in b.layers:
        t = x.thickness
        if t is None:
            continue
        printed = [float(m) for m in SIZE_MM.findall(x.words)]
        if t.basis is not Basis.DIMENSIONED or t.number is None or not any(abs(t.number * 1000 - p) < 1e-6 for p in printed):
            return Refused("layer-printed", f"The thickness given for '{x.words}' is not printed in its words.", {} if t.number is None else {"thickness": t.number}, (),
                           "Give the size its words print, or none.")
    return None


def part_unplaced(b: BuildUpIn, questions: Collection[str]) -> Refused | None:
    if b.part is None or b.question in questions:
        return None
    return Refused("part-unplaced", f"The build-up is for a part of the floor ('{b.part}'), and no question asks which rooms that is.", {}, (),
                   "Ask first (BimModel.ask), then give the question's id.")


def build_up_twice(b: BuildUpIn, held: Sequence[BuildUp]) -> Refused | None:
    """Two build-ups of one whole floor stand only under one question, the same on both."""
    for o in held:
        both = sorted(set(o.storeys) & set(b.storeys))
        if b.part is None and o.part is None and both and (b.question is None or b.question != o.question):
            return Refused("build-up-twice", f"The floor of storey {both[0]} already has the build-up {o.id}.", {}, (o.id,),
                           "The same note read twice: hold it once. Two notes that differ: one question that names both.")
    return None
