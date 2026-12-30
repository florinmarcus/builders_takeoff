"""What one plan says of each stair found on it: its width, going, lines, printed numbers and turns (W1.352; design: architecture/design/bim-reader-job.md,
"One staircase across the floors"). Facts of `joblist.staircases.Run`, metres; nothing here knows another plan."""
from __future__ import annotations

import math
import re
import statistics
from collections.abc import Iterable, Sequence
from itertools import groupby, pairwise

from bim.bimmodel import geometry as g
from bim.reader.job.stair_labels import TWO, Found
from bim.reader.job.stairs import Word

NEAR_M = 0.3                              # a step's number stands in the stair, or this near its side
ROW = 3                                   # so many numbers that follow each other are step numbers; fewer may be door tags
LEVEL = re.compile(r"\b(?:level(?:\s*-?\d{1,2}\s*:|\s+-?\d{1,2}(?=\s+[+-]?\d)|\s*:)?|f\.?f\.?l\.?\s*:?)\s*([+-]?\d{1,3}\.\d{2,3})(?!\d)", re.IGNORECASE)


def run_of(found: Found, words: Iterable[Word], printed: Sequence[float]) -> dict:
    """The facts of one stair, as `Run` has them. Treads that gave no outline, or turns alone: handed on with no size, so the list can ask."""
    s = found.stair
    if s is None:
        return {"box": tuple(found.box), "width": None, "going": None, "treads": len(found.lines), "numbers": (), "flights": 1, "winders": False, "landings": (), "sure": found.is_stair, "outline_sure": False, "goes_on": False,
                "levels": tuple(printed)}
    goings = [math.dist(g.midpoint(*a), g.midpoint(*b)) for a, b, step in zip(s.treads, s.treads[1:], s.steps, strict=False) if step.kind == "go"]
    winders, landings = False, []
    row = [(kind == "go", list(of)) for kind, of in groupby(s.steps, key=lambda x: x.kind if x.kind == "go" else "turn")]
    for i, (going, of) in enumerate(row):
        if going:
            continue
        deep = [x.deep for x in of if x.deep]
        if deep:
            landings += deep
        elif len(of) > 1:
            winders = True
        elif 0 < i < len(row) - 1:
            landings.append(None)                             # a quarter landing: its size is not kept by the step
    return {"box": tuple(found.box), "width": statistics.median(map(g.length, s.treads)), "going": statistics.median(goings) if goings else None, "treads": len(s.treads), "numbers": _numbers(s, words), "flights": max(len(s.flights), len(landings) + 1),
            "winders": winders, "landings": tuple(landings), "sure": found.is_stair, "outline_sure": found.outline_sure, "goes_on": TWO in found.doubts, "levels": tuple(printed)}


def _numbers(s, words: Iterable[Word]) -> tuple[int, ...]:
    """The longest row of whole numbers, one after the other, printed on the stair. More than it has treads: they are not its own."""
    ring = list(s.outline)
    sides = list(pairwise((*ring, ring[0])))
    seen = sorted({int(w.text) for w in words if re.fullmatch(r"\d{1,2}", w.text) and (g.point_in(w.at, [ring]) or min(g.distance_to_segment(w.at, e) for e in sides) < NEAR_M)})
    rows = [[n for _, n in of] for _, of in groupby(enumerate(seen), key=lambda x: x[1] - x[0])]
    best = max(rows, key=len, default=[])
    return tuple(best) if ROW <= len(best) <= len(s.treads) + 1 else ()


def levels(texts: Iterable[str]) -> tuple[float, ...]:
    """The floor levels a plan prints, each once."""
    return tuple(sorted({float(m[1]) for t in texts for m in LEVEL.finditer(t)}))


__all__ = ["levels", "run_of"]
