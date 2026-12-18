"""The walls stage's shapes: a drawing as the finders see it, its style profile, a wall candidate, the finder
interface (design: architecture/design/bim-reader.md, "Design for variation" and "Row 1 as built"). Plain code.

Paper mm, origin the page's top-left corner, y down. Candidates are immutable; the resolver makes new things.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

from bim.reader.sheet_pixels import BLANK, PagePixels
from bim.reader.sheet_vectors import SheetVectors
from bim.reader.tolerances import TOL

Pt = tuple[float, float]
Line = tuple[Pt, Pt]


@dataclass(frozen=True)
class StyleProfile:
    """One sheet's drawing style, read from its vectors (data the finders read; no thresholds of their own)."""
    weights: tuple[tuple[float, float], ...]       # (band width paper mm, total line length mm), heaviest first
    wall_weights: tuple[float, ...]                 # bands holding lines of wall length, the lightest band left out
    wall_weight: float | None                       # the heaviest of them; None: none
    fills: tuple[tuple[float, float, float], ...]   # fill colours of closed outlines that are not white, most area first
    hatch_angles: tuple[float, ...]                 # angles (degrees, 0-180) of the short thin lines that repeat


@dataclass(frozen=True)
class Drawing:
    """One page as every finder sees it: its vectors and its pictures as pixels (BLANK: none). A vector finder
    reads only `vectors`, the pixel finder only `pixels` (design: bim-reader.md, "Picture pages")."""
    vectors: SheetVectors
    scale: int
    profile: StyleProfile
    pixels: PagePixels = BLANK
    not_faces: frozenset[int] = frozenset()   # segments a seam-A habit marked as not a wall face (indices)

    def mm(self, metres: float) -> float:
        """Metres on the building as paper mm at this drawing's scale."""
        return metres * 1000.0 / self.scale


@dataclass(frozen=True)
class WallCandidate:
    """A wall, or a leaf of one, as one finder saw it: two face lines in paper mm."""
    id: str
    finder: str
    kind: str                       # "leaf", "whole" or "unknown"
    face_a: Line
    face_b: Line
    primitives: tuple[int, ...]     # the PDF paths it was built from
    style: str                      # for the trace only: the resolver never reads it


class WallFinder(Protocol):
    id: str

    def find(self, drawing: Drawing) -> list[WallCandidate]: ...


def angle_of(a: Pt, b: Pt) -> float:
    """Degrees 0-180, counter-clockwise on the page (paper y runs down)."""
    return math.degrees(math.atan2(a[1] - b[1], b[0] - a[0])) % 180.0


def style_profile(vec: SheetVectors, scale: int) -> StyleProfile:
    wall_mm = TOL["min_wall_m"] * 1000.0 / scale
    lengths: dict[float, float] = {}
    long_widths = set()
    short_angles: Counter = Counter()
    for s in vec.segments:
        n = math.dist(s.a, s.b)
        w = round(s.width, 3)
        lengths[w] = lengths.get(w, 0.0) + n
        if n >= wall_mm:
            long_widths.add(w)
        elif n > 0:
            short_angles[round(angle_of(s.a, s.b)) % 180] += 1
    bands: list[list] = []
    for w in sorted(lengths, reverse=True):
        if bands and w >= bands[-1][0] * (1 - TOL["weight_band"]):
            bands[-1][1] += lengths[w]
            bands[-1][2].add(w)
        else:
            bands.append([w, lengths[w], {w}])
    wall_weights = tuple(b[0] for b in bands[:-1] if b[2] & long_widths)   # a sheet in one weight shows none
    area: dict = {}
    for o in vec.outlines:
        if o.fill is None or min(o.fill) >= TOL["white"]:
            continue
        c = o.corners
        a = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(c, c[1:] + c[:1]))) / 2
        area[o.fill] = area.get(o.fill, 0.0) + a
    total = sum(short_angles.values())
    angles = tuple(sorted(float(a) for a, k in short_angles.items()
                          if k >= TOL["hatch_min"] and k >= 0.1 * total))
    return StyleProfile(tuple((b[0], round(b[1], 3)) for b in bands), wall_weights,
                        wall_weights[0] if wall_weights else None,
                        tuple(sorted(area, key=lambda f: -area[f])), angles)
