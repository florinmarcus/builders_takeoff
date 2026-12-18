"""Corners: where two face lines meet (L1 core, closed; design: architecture/design/bim-reader.md, "Layers").
Pure geometry, sheet metres."""
from __future__ import annotations

Pt = tuple[float, float]


def meet(p: Pt, d: Pt, q: Pt, e: Pt) -> Pt | None:
    """The point where the line through p along d meets the line through q along e; None when they are parallel."""
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    k = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * k, p[1] + d[1] * k)
