"""External walls and dimension strings of one storey, from a plan sheet's vectors (drawing reader).

Every finder runs (`bim.reader.finders`) -> the resolver (`bim.reader.resolver`): bands, clashes, the largest group,
the outer ring, the walk -> faces run to the corners -> candidates the BIM model validator can take; number rows ->
dimension strings. Plain code, no AI. Design: architecture/design/bim-reader.md, "Row 1 as built". Frame: metres on
the sheet, origin its top-left corner, y up.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from bim.bimmodel import Basis, DimensionString, Refused, Source, Value, WallIn
from bim.reader.candidates import Drawing, style_profile
from bim.reader.finders import FINDERS
from bim.reader.habits import REGISTRY, run_seam
from bim.reader.hashes import stage_hashes
from bim.reader.resolver import (
    External,
    Ring,
    bands_of,
    centre_of,
    largest_group,
    resolve,
    walk,
)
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


def _meet(p: Pt, d: Pt, q: Pt, e: Pt) -> Pt | None:
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    k = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * k, p[1] + d[1] * k)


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
                  habits=None) -> Found:
    """The external wall candidates C1, C2 ... (the walk, then the rest). With `only`: the same ids, but only those
    are measured and offered: their own outer ring, walk and corners (the drawing expert's outside walls). `pixels`:
    the page's pictures (BLANK: none); every finder runs on every page, the pixel finder reads only these. `habits`:
    the drawing habits to run (default: the registry), at seams A, B and C (design: bim-reader.md, "Layers")."""
    scale, how = scale_of(vec.texts)
    if scale is None:
        return Found(None, how, 0, 0, [], [], NO_SCALE)
    if not vec.title.strip():
        return Found(scale, how, 0, 0, [], [], NO_TITLE)
    habits = REGISTRY if habits is None else habits
    drawing = Drawing(vec, scale, style_profile(vec, scale), pixels)      # the style profile: read here, then frozen
    drawing, _, seen = run_seam("A", drawing, drawing, habits)
    found = [c for f in FINDERS for c in f.find(drawing)]
    for seam in ("B", "C"):
        drawing, found, more = run_seam(seam, drawing, found, habits)
        seen += more
    per = {f.id: sum(c.finder == f.id for c in found) for f in FINDERS}
    bands = bands_of(found, scale)
    if not bands:
        return Found(scale, how, len(found), 0, [], [], NO_WALLS, finders=per,
                     hashes=stage_hashes(found, bands, []), habits=seen)
    cm = centre_of(largest_group(bands))                       # the building's middle, not the sheet's
    pairs = dimension_pairs(vec, (cm[0] * 1000.0 / scale, -cm[1] * 1000.0 / scale))
    overalls = [(one.vertical, one.values[0] / 1000.0) for _, one in pairs]
    res = resolve(found, scale, overalls)
    ext = res.walk + res.rest
    if not ext:
        return Found(scale, how, len(found), res.bands, [], [], NO_WALLS, res.losers, res.disagree, per,
                     hashes=stage_hashes(found, bands, []), habits=seen)
    named = [(f"C{k + 1}", e) for k, e in enumerate(ext)]
    externals = list(named)
    hashes = stage_hashes(found, bands, externals)
    closed = res.closed
    n_walk = len(res.walk)
    if only is not None:
        chosen = [(i, e) for i, e in named if i in only]
        if not chosen:
            return Found(scale, how, len(found), res.bands, [], [], NO_WALLS, res.losers, res.disagree, per,
                         externals, hashes, seen)
        ring = Ring([e.band for _, e in chosen])
        centre = centre_of([e.band for _, e in chosen])
        again = []
        for i, e in chosen:
            f = ring.outer_face(e.band, centre) or (e.outer, e.inner)
            again.append(External(e.band, f[0], f[1]))
        order, closed, rest = walk(again)
        by_band = {id(x.band): i for (i, _), x in zip(chosen, again)}
        named = [(by_band[id(x.band)], x) for x in order + rest]
        n_walk = len(order)
    ids = [i for i, _ in named]
    ext = [e for _, e in named]
    source = Source(vec.title, 1,
                    f"faces of the wall shapes found ({', '.join(sorted(k for k, v in per.items() if v))}), "
                    f"scaled at 1:{scale}; corners where face lines meet")

    def line(e: External, t: float) -> tuple[Pt, Pt]:
        return (e.band.w[0] * t, e.band.w[1] * t), e.band.u

    corners_out: list[Pt | None] = [None] * len(ext)     # corner k: between ext[k] and the next on the walk
    corners_in: list[Pt | None] = [None] * len(ext)
    for k in range(n_walk):
        if k == n_walk - 1 and not closed:
            break
        a, b = ext[k], ext[(k + 1) % n_walk]
        po, d = line(a, a.outer)
        qo, e = line(b, b.outer)
        pi, _ = line(a, a.inner)
        qi, _ = line(b, b.inner)
        corners_out[k] = _meet(po, d, qo, e)
        corners_in[k] = _meet(pi, d, qi, e)
    dims, overall_at = [], []
    source_dims = source
    for chain, one in pairs:
        dims.append(DimensionString(storey, Value(one.values[0] / 1000.0, Basis.DIMENSIONED),
                                    tuple(Value(v / 1000.0, Basis.DIMENSIONED) for v in chain.values), source_dims))
        at_m = one.at * scale / 1000.0 * (1 if one.vertical else -1)
        overall_at.append((one.vertical, at_m, one.values[0] / 1000.0))
    cands = []
    for k, x in enumerate(ext):
        b, to, ti = x.band, x.outer, x.inner
        on_walk = k < n_walk
        prev = k - 1 if k > 0 else (n_walk - 1 if closed else None)
        start_o = corners_out[prev] if on_walk and prev is not None else None
        start_i = corners_in[prev] if on_walk and prev is not None else None
        end_o = corners_out[k] if on_walk else None
        end_i = corners_in[k] if on_walk else None
        drawn_o, drawn_i = (b.at(b.s0, to), b.at(b.s1, to)), (b.at(b.s0, ti), b.at(b.s1, ti))
        if start_o is not None and end_o is not None:
            # run the faces the way the walk goes: from the corner with the one before to the corner with the next
            pass
        else:
            # an open end keeps the drawn face's end nearest it
            if start_o is None and end_o is not None:
                far = max(drawn_o, key=lambda p: math.dist(p, end_o))
                start_o = far
                start_i = max(drawn_i, key=lambda p: math.dist(p, end_i))
            elif end_o is None and start_o is not None:
                end_o = max(drawn_o, key=lambda p: math.dist(p, start_o))
                end_i = max(drawn_i, key=lambda p: math.dist(p, start_i))
        vertical = abs(b.u[1]) > abs(b.u[0])
        outer_at = (b.at(0, to)[0] if vertical else b.at(0, to)[1])
        printed = None
        near = [o for o in overall_at if o[0] == vertical and abs(o[1] - outer_at) <= TIER_MM * scale / 1000.0 + 2]
        if near and on_walk and closed:
            near.sort(key=lambda o: abs(o[1] - outer_at))
            tp, tn = ext[(k - 1) % n_walk].band.thickness, ext[(k + 1) % n_walk].band.thickness
            printed = near[0][2] - (tp + tn) / 2
        full = None not in (start_o, end_o, start_i, end_i)
        if full and math.dist(start_o, end_o) < math.dist(*drawn_o) / 2:
            full = False
        outer = (start_o, end_o) if full else drawn_o
        inner = (start_i, end_i) if full else drawn_i
        cands.append(Candidate(ids[k], _looker(storey, source, outer, inner, drawn_o, drawn_i, printed),
                               b.thickness, outer, inner, printed))
    return Found(scale, how, len(found), res.bands, cands, dims, None, res.losers, res.disagree, per, externals,
                 hashes, seen)


def _looker(storey: str, source: Source, outer: Line, inner: Line, drawn_o: Line, drawn_i: Line,
            printed: float | None):
    """The rounds of look-again (design: 'Look again'): faces to the corners with the printed length; then without
    the printed length, or the faces as drawn; then the faces as drawn without the printed length."""
    def wall(o: Line, i: Line, with_print: bool) -> WallIn:
        pl = Value(printed, Basis.CALCULATED) if with_print and printed is not None else None
        return WallIn(storey=storey, face_a=o, face_b=i, external=True, source=source, basis=Basis.SCALED,
                      printed_length=pl)

    def look(rnd: int, refused: Refused | None) -> WallIn | None:
        if rnd == 1:
            return wall(outer, inner, True)
        if rnd == 2:
            if refused is not None and refused.rule == "printed-length":
                return wall(outer, inner, False)
            return wall(drawn_o, drawn_i, True)
        return wall(drawn_o, drawn_i, False)
    return look
