"""External walls and dimension strings of one storey, from a plan sheet's vectors (drawing reader).

The storey's outline is given (`bim.reader.outline`). Every finder runs (`bim.reader.finders`) -> bands -> the core
(`bim.reader.core`): per side of the outline, its wall -> faces run to the corners -> one candidate per side, its
printed length the side's axis length; number rows -> dimension strings. Plain code, no AI. Design:
architecture/design/bim-reader.md, "Today: the outline is given". Frame: metres on the sheet, origin its top-left
corner, y up.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from bim.bimmodel import Basis, DimensionString, Refused, Source, Value, WallIn
from bim.reader.candidates import Drawing, style_profile
from bim.reader.core.corners import meet
from bim.reader.core.resolver import External, bands_of, walls_on_outline
from bim.reader.finders import FINDERS
from bim.reader.habits import REGISTRY, run_seam
from bim.reader.hashes import stage_hashes
from bim.reader.outline import BuildingOutline
from bim.reader.scale import scale_of
from bim.reader.sheet_pixels import BLANK, PagePixels
from bim.reader.sheet_vectors import SheetVectors

Pt = tuple[float, float]
Line = tuple[Pt, Pt]
ROW_MM = 0.5
TIER_MM = 20.0
NO_SCALE = "no scale on the drawing"          # causes of a drawing the reader stops on: each a question
NO_TITLE = "no drawing title"
NO_WALLS = "no external walls found"
NO_OUTLINE = "no outline given"
NO_PRINTED = "no printed length"


@dataclass
class Candidate:
    id: str
    look: object              # Callable[[int, Refused | None], WallIn | None]
    thickness: float
    outer: Line
    inner: Line
    printed_length: float | None


@dataclass
class Found:
    scale: int | None
    scale_how: str
    shapes: int                # candidates from all finders
    walls: int                 # bands after merging
    candidates: list[Candidate]
    dimensions: list[DimensionString]
    problem: str | None = None  # why the drawing stops here (a question's cause), or None
    losers: list[dict] = field(default_factory=list)
    disagree: list[str] = field(default_factory=list)
    finders: dict[str, int] = field(default_factory=dict)
    externals: list[tuple[str, External]] = field(default_factory=list)   # every external candidate, by id
    hashes: dict[str, str] = field(default_factory=dict)    # stage hashes: candidates, bands, externals
    habits: list = field(default_factory=list)              # the drawing habits' evidence (trace)


# ---- dimension rows ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Row:
    vertical: bool
    at: float                  # paper mm: y of a horizontal row, x of a vertical one
    values: tuple[int, ...]    # in order along the row
    along: tuple[float, ...]


def _rows(vec: SheetVectors) -> list[_Row]:
    rows: list[list] = []
    for n in sorted(vec.numbers, key=lambda n: (n.vertical, n.centre[0] if n.vertical else n.centre[1],
                                                 n.centre[1] if n.vertical else n.centre[0])):
        at = n.centre[0] if n.vertical else n.centre[1]
        for r in rows:
            if r[0] == n.vertical and abs(r[1] - at) <= ROW_MM:
                r[2].append(n)
                break
        else:
            rows.append([n.vertical, at, [n]])
    out = []
    for vertical, at, ns in rows:
        ns.sort(key=lambda n: n.centre[1] if vertical else n.centre[0])
        out.append(_Row(vertical, at, tuple(n.value for n in ns),
                        tuple(n.centre[1] if vertical else n.centre[0] for n in ns)))
    return out


def dimension_pairs(vec: SheetVectors, centre_mm: Pt) -> list[tuple[_Row, _Row]]:
    """(chain row, overall row) pairs: a row of 2 or more beside a single number farther out, within 20 mm."""
    rows = _rows(vec)
    pairs = []
    for chain in rows:
        if len(chain.values) < 2:
            continue
        mid = centre_mm[0] if chain.vertical else centre_mm[1]
        best = None
        for one in rows:
            if one.vertical != chain.vertical or len(one.values) != 1:
                continue
            gap = abs(one.at - chain.at)
            farther = abs(one.at - mid) > abs(chain.at - mid)
            within = min(chain.along) - TIER_MM <= one.along[0] <= max(chain.along) + TIER_MM
            if gap <= TIER_MM and farther and within and (best is None or gap < best[0]):
                best = (gap, one)
        if best:
            pairs.append((chain, best[1]))
    return pairs


# ---- candidates ----------------------------------------------------------------------------------------------

def candidates_of(vec: SheetVectors, storey: str, only: set[str] | None = None, pixels: PagePixels = BLANK,
                  habits=None, outline: BuildingOutline | None = None) -> Found:
    """One candidate per side of the given outline, ids C1, C2 ... by side (a side with no wall has no candidate).
    With `only`: only those are measured and offered (the drawing expert's outside walls). `pixels`: the page's
    pictures (BLANK: none); every finder runs on every page, the pixel finder reads only these. `habits`: the drawing
    habits to run (default: the registry), at seams A, B and C. No outline: the drawing stops with a question."""
    scale, how = scale_of(vec.texts)
    if scale is None:
        return Found(None, how, 0, 0, [], [], NO_SCALE)
    if not vec.title.strip():
        return Found(scale, how, 0, 0, [], [], NO_TITLE)
    if outline is None:
        return Found(scale, how, 0, 0, [], [], NO_OUTLINE)
    habits = REGISTRY if habits is None else habits
    drawing = Drawing(vec, scale, style_profile(vec, scale), pixels)      # the style profile: read here, then frozen
    drawing, _, seen = run_seam("A", drawing, drawing, habits)
    found = [c for f in FINDERS for c in f.find(drawing)]
    for seam in ("B", "C"):
        drawing, found, more = run_seam(seam, drawing, found, habits)
        seen += more
    per = {f.id: sum(c.finder == f.id for c in found) for f in FINDERS}
    bands = bands_of(found, scale)
    sides = outline.sides()
    on_side = walls_on_outline(sides, bands)
    externals = [(f"C{k + 1}", e) for k, e in enumerate(on_side) if e is not None]
    hashes = stage_hashes(found, bands, externals)
    if not externals:
        return Found(scale, how, len(found), len(bands), [], [], NO_WALLS, finders=per, hashes=hashes, habits=seen)
    if only is not None:
        on_side = [e if e is not None and f"C{k + 1}" in only else None for k, e in enumerate(on_side)]
        if not any(on_side):
            return Found(scale, how, len(found), len(bands), [], [], NO_WALLS, [], [], per, externals, hashes, seen)
    xs, ys = [p[0] for p in outline.points], [p[1] for p in outline.points]
    cm = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    pairs = dimension_pairs(vec, (cm[0] * 1000.0 / scale, -cm[1] * 1000.0 / scale))
    dims = [DimensionString(storey, Value(one.values[0] / 1000.0, Basis.DIMENSIONED),
                            tuple(Value(v / 1000.0, Basis.DIMENSIONED) for v in chain.values),
                            Source(vec.title, 1, "printed dimension string"))
            for chain, one in pairs]
    source = Source(vec.title, 1,
                    f"faces of the wall shapes found ({', '.join(sorted(k for k, v in per.items() if v))}), "
                    f"scaled at 1:{scale}, one per side of the outline ({outline.source}); corners where face lines "
                    f"meet")
    n = len(sides)

    def line(e: External, t: float) -> tuple[Pt, Pt]:
        return (e.band.w[0] * t, e.band.w[1] * t), e.band.u

    def side_axis(k: int, e: External) -> tuple[Pt, Pt]:
        """The side offset inward by half the wall's thickness: the axis the printed length is measured on."""
        a = sides[k][0]
        mid = (e.outer + e.inner) / 2
        off = mid - (a[0] * e.band.w[0] + a[1] * e.band.w[1])
        return (a[0] + e.band.w[0] * off, a[1] + e.band.w[1] * off), e.band.u

    def foot(p: Pt, q: Pt, d: Pt) -> Pt:
        """Point p dropped on the line through q along d."""
        k = (p[0] - q[0]) * d[0] + (p[1] - q[1]) * d[1]
        return (q[0] + d[0] * k, q[1] + d[1] * k)

    def end(k: int, nb_k: int, vertex: Pt, mine: tuple[Pt, Pt], theirs) -> Pt | None:
        """Where line `mine` stops at side k's neighbour: where it meets the neighbour's same line, or, when that side
        has no wall, at the given outline's corner."""
        nb = on_side[nb_k % n]
        if nb is None:
            return foot(vertex, *mine)
        return meet(*mine, *theirs(nb_k % n, nb))

    cands = []
    for k, e in enumerate(on_side):
        if e is None:
            continue
        b = e.band
        a_v, b_v = sides[k]
        drawn_o, drawn_i = (b.at(b.s0, e.outer), b.at(b.s1, e.outer)), (b.at(b.s0, e.inner), b.at(b.s1, e.inner))
        lo, li, ax = line(e, e.outer), line(e, e.inner), side_axis(k, e)
        outer = (end(k, k - 1, a_v, lo, lambda j, x: line(x, x.outer)),
                 end(k, k + 1, b_v, lo, lambda j, x: line(x, x.outer)))
        inner = (end(k, k - 1, a_v, li, lambda j, x: line(x, x.inner)),
                 end(k, k + 1, b_v, li, lambda j, x: line(x, x.inner)))
        axis = (end(k, k - 1, a_v, ax, side_axis), end(k, k + 1, b_v, ax, side_axis))
        if None in (*outer, *inner):
            outer, inner = drawn_o, drawn_i
        printed = math.dist(*axis) if None not in axis else None
        cid = f"C{k + 1}"
        cands.append(Candidate(cid, _looker(storey, source, outer, inner, drawn_o, drawn_i, printed),
                               b.thickness, outer, inner, printed))
    return Found(scale, how, len(found), len(bands), cands, dims, None, [], [], per, externals, hashes, seen)


def _looker(storey: str, source: Source, outer: Line, inner: Line, drawn_o: Line, drawn_i: Line,
            printed: float | None):
    """The rounds of look-again (design: 'Today: the outline is given'): round 1 the faces to the corners, then the
    faces as drawn; the printed length (the side's axis length) is always passed and never dropped. No printed
    length: nothing is offered (None), the reader asks."""
    def look(rnd: int, refused: Refused | None) -> WallIn | None:
        if printed is None:
            return None
        o, i = (outer, inner) if rnd == 1 else (drawn_o, drawn_i)
        return WallIn(storey=storey, face_a=o, face_b=i, external=True, source=source, basis=Basis.SCALED,
                      printed_length=Value(printed, Basis.CALCULATED))
    return look
