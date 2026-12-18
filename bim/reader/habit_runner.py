"""The habit runner (beside L3, outside habits/ so a habit importing it imports no habit; design: architecture/design/bim-reader.md, "Layers: the core apart from drawing habits").

A habit is one drawing habit some firms have (a floor pattern, a window frame drawn as lines), one file in this
folder. Its `detect(drawing)` looks for evidence; only with evidence does the runner call its pure
`apply(items, evidence)`. Seams: A ink before the finders (items: the Drawing), B candidates after the finders,
C one plan region before the core (items: the candidates). Plain code; habits never import each other.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from bim.reader.candidates import Drawing
from bim.reader.sheet_pixels import BLANK

SEAMS = ("A", "B", "C")


@dataclass(frozen=True)
class Evidence:
    """Why a habit is switched on for this drawing: its witness primitives (PDF paths), the box they lie in (paper
    mm: x0, y0, x1, y1) and the items it marks (indices into the items it will be applied to). Goes in the trace."""
    habit: str
    witnesses: tuple[int, ...]
    box: tuple[float, float, float, float]
    marks: tuple[int, ...] = ()

    def trace(self) -> dict:
        return {"habit": self.habit, "witnesses": len(self.witnesses), "marks": len(self.marks),
                "box": [round(v, 1) for v in self.box]}


class Habit(Protocol):
    id: str                       # the habit's name, its file's name
    flavour: str                  # the Duplex flavour that draws it (bim/firm_sheet.py FLAVOURS)
    seam: str                     # "A", "B" or "C"
    media: tuple[str, ...]        # the media it reads: "vector", "picture"
    after: tuple[str, ...]        # habits that must come before it in the registry

    def detect(self, drawing: Drawing) -> Evidence | None: ...

    def apply(self, items: Any, evidence: Evidence) -> Any: ...


def media_of(drawing: Drawing) -> set[str]:
    """What the drawing holds: vectors (lines or outlines), a picture (pixels), or both."""
    got = set()
    if drawing.vectors.segments or drawing.vectors.outlines:
        got.add("vector")
    if drawing.pixels is not BLANK:
        got.add("picture")
    return got


def box_of(points) -> tuple[float, float, float, float]:
    pts = list(points)
    if not pts:
        return (0.0, 0.0, 0.0, 0.0)
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def check_order(registry) -> None:
    """Each habit's `after` names only habits earlier in the registry; seams in order A, B, C."""
    seen: list[str] = []
    for h in registry:
        late = [a for a in h.after if a not in seen]
        if late:
            raise ValueError(f"habit {h.id}: after {late}, which are not earlier in the registry")
        seen.append(h.id)
    seams = [SEAMS.index(h.seam) for h in registry]
    if seams != sorted(seams):
        raise ValueError("the registry lists habits out of seam order (A, B, C)")


def run_seam(seam: str, drawing: Drawing, items: Any, registry) -> tuple[Drawing, Any, list[Evidence]]:
    """Each habit of the seam, in the registry's order: detect on the drawing as it stands; apply only with evidence.
    At seam A the items are the drawing itself, so the drawing handed on is the one the habits made."""
    if seam not in SEAMS:
        raise ValueError(f"seam {seam!r}: one of {SEAMS}")
    found = []
    for h in registry:
        if h.seam != seam or not media_of(drawing) & set(h.media):
            continue
        ev = h.detect(drawing)
        if ev is None:
            continue
        items = h.apply(items, ev)
        if seam == "A":
            drawing = items
        found.append(ev)
    return drawing, items, found
