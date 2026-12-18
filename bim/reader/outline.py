"""The storey's outline, given (design: architecture/design/bim-reader.md, "Today: the outline is given"): a closed
polygon in sheet metres (y up, the page's own frame), in order round the building, and where it came from. An input
of the drawing reader beside the scale; nothing finds it yet (parking lot P238)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

Pt = tuple[float, float]
GIVEN = "given: test input"


@dataclass(frozen=True)
class BuildingOutline:
    points: tuple[Pt, ...]
    source: str = GIVEN

    def __post_init__(self):
        if len(self.points) < 3:
            raise ValueError("an outline needs 3 points or more")

    def sides(self) -> list[tuple[Pt, Pt]]:
        p = list(self.points)
        return list(zip(p, p[1:] + p[:1]))

    @classmethod
    def load(cls, path: Path | str) -> BuildingOutline:
        d = json.loads(Path(path).read_text())
        return cls(tuple((float(x), float(y)) for x, y in d["points"]), d.get("source", GIVEN))
