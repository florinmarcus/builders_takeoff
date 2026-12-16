"""Doors and windows of one storey, in their host walls, read from its plan sheet (ADR 0094, increment 3).
Plain code, no model.

Method (architecture/design/bim-reader.md):
1. An opening is a gap in a wall's poche: between two stretches its shapes cover along its axis (`Wall.cover`),
   at least MIN_GAP_M wide. Its centre is the gap's middle on the axis; its width the gap's length; its host the wall.
2. A door when a door swing is drawn beside the gap: a black stroked path of at least SWING_LINES segments (an arc
   drawn as short lines), roughly square (sides within SWING_ASPECT of each other), its side within SWING_SIZE of
   the gap's width or of half of it (a double door), its middle within SWING_REACH of the gap's middle. Else a window.
Frame: metres on the sheet, as `bim.reader.walls`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from bim.reader.walls import BLACK, MM_PER_PT, Pt, Wall

MIN_GAP_M = 0.25
SWING_LINES = 6
SWING_ASPECT = 1.33
SWING_SIZE = 0.25          # side within 25% of the width (or half the width)
SWING_REACH = 1.0          # times the gap's width


@dataclass(frozen=True)
class Opening:
    kind: str                # "IfcDoor" or "IfcWindow"
    centre: Pt               # metres on the sheet
    width: float             # metres along the host wall
    host: tuple[Pt, Pt]      # the host wall's (start, end)

    def as_dict(self) -> dict:
        return {"kind": self.kind, "centre": list(self.centre), "width": self.width,
                "host": [list(self.host[0]), list(self.host[1])]}


def gaps(wall: Wall) -> list[tuple[Pt, float]]:
    """(centre, width) of each gap between the stretches the wall's shapes cover."""
    ln = math.dist(wall.start, wall.end)
    u = ((wall.end[0] - wall.start[0]) / ln, (wall.end[1] - wall.start[1]) / ln)
    out = []
    for (_, b0), (a1, _) in zip(wall.cover, wall.cover[1:]):
        if a1 - b0 >= MIN_GAP_M:
            m = (b0 + a1) / 2
            out.append(((round(wall.start[0] + m * u[0], 4), round(wall.start[1] + m * u[1], 4)), round(a1 - b0, 4)))
    return out


def swings(pdf: Path, page: int = 0) -> list[tuple[Pt, float, float]]:
    """(middle, width, height) in sheet metres of each black stroked path of SWING_LINES or more line segments."""
    pg = pymupdf.open(str(pdf))[page]
    scale = _scale(pg)
    k = MM_PER_PT * scale / 1000.0
    out = []
    for d in pg.get_drawings():
        col = d.get("color")
        if d["type"] == "s" and col and len(col) >= 3 and max(col) < BLACK:
            if sum(1 for it in d["items"] if it[0] in ("l", "c")) >= SWING_LINES:
                r = d["rect"]
                out.append((((r.x0 + r.x1) / 2 * k, (r.y0 + r.y1) / 2 * k), r.width * k, r.height * k))
    return out


def _scale(pg) -> float:
    from extract.vectors import scale_of
    scale, how = scale_of([ln for ln in pg.get_text().splitlines() if ln.strip()])
    if not scale:
        raise ValueError(f"no printed scale on the sheet ({how})")
    return scale


def _is_swing(centre: Pt, width: float, sw: tuple[Pt, float, float]) -> bool:
    (mid, w, h) = sw
    if min(w, h) <= 0 or max(w, h) / min(w, h) > SWING_ASPECT:
        return False
    side = (w + h) / 2
    sized = any(abs(side - t) <= SWING_SIZE * t for t in (width, width / 2))
    return sized and math.dist(mid, centre) <= SWING_REACH * width


def read_openings(pdf: Path, walls: list[Wall], page: int = 0) -> list[Opening]:
    """The doors and windows in the walls read from the same sheet."""
    sws = swings(pdf, page)
    out = []
    for w in walls:
        for centre, width in gaps(w):
            kind = "IfcDoor" if any(_is_swing(centre, width, s) for s in sws) else "IfcWindow"
            out.append(Opening(kind, centre, width, (w.start, w.end)))
    return sorted(out, key=lambda o: (o.centre, o.kind))
