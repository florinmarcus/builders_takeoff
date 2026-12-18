"""The reference storey drawn as a firm would: 1:50 on A1, walls hatched by type, door swings, dimension chains.

Full circle step 1, part B, increment 2. Drawn by plain code straight from the reference BIM model's geometry
(`bim.reference`), not from IfcOpenShell's 1:100 plan. Rules fixed before the code: architecture/design/bim.md,
"a sheet in a firm's style". Printing to PDF is outside this module (PyMuPDF in tests).
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import ifcopenshell

from bim.plans import CUT_M, SVG
from bim.reference import RefWall, external_walls, outer_hull, storey_walls

Pt = tuple[float, float]
A1 = (841.0, 594.0)           # paper mm, landscape
MM_PER_M = 20.0               # 1:50
MARGIN = 20.0                 # paper mm: sheet edge to the drawing area
PANEL_W = 120.0               # paper mm: title panel on the right
HATCH = {"brick": ((45.0,), 1.5), "block": ((45.0, 135.0), 2.0)}   # angles (degrees), spacing (paper mm)
W_OUTLINE, W_HATCH, W_OPEN, W_DIM = "0.35", "0.13", "0.18", "0.13"
TIER_M = (1.0, 1.6)           # chain, overall: metres outside the outer face
TICK = 2.0                    # paper mm
TEXT_H = 2.5                  # paper mm
MIN_PIECE_M = 0.001
SAME_M = 0.001                # break points this close are one
ON_SIDE_M = 0.010             # an opening corner this close to a hull side lies on that side
FONT = "font-family:Arial, Helvetica, sans-serif"


@dataclass(frozen=True)
class FirmSheet:
    svg: bytes
    origin: Pt                # sheet mm of the model's (0, 0)
    hull: tuple[Pt, ...] = ()  # the storey's outer outline, model metres (the reader's given outline, W1.180)

    def given(self, turn: float = 0.0, size: float = 1.0, centre: Pt | None = None):
        """The reader's given outline (`BuildingOutline`) of this sheet, also when the drawing is turned about `centre`
        (paper mm) by `turn` degrees and drawn at `size` (0.5: 1:100), as the tests turn it."""
        from bim.reader.outline import BuildingOutline
        if not turn and size == 1.0:
            return BuildingOutline(self.outline(), "given: the reference BIM model's outer hull")
        a = math.radians(-turn)
        scale = 50.0 / size
        pts = []
        for x, y in self.hull:
            px, py = self.to_sheet(x, y)
            dx, dy = (px - centre[0]) * size, (py - centre[1]) * size
            qx, qy = centre[0] + dx * math.cos(a) - dy * math.sin(a), centre[1] + dx * math.sin(a) + dy * math.cos(a)
            pts.append((round(qx * scale / 1000.0, 6), round(-qy * scale / 1000.0, 6)))
        return BuildingOutline(tuple(pts), "given: the reference BIM model's outer hull")

    def outline(self) -> tuple[Pt, ...]:
        """The hull in the drawing reader's frame: sheet metres at 1:50, y up (paper mm x 50 / 1000, y negated)."""
        return tuple((round(x + self.origin[0] / MM_PER_M, 6), round(y - self.origin[1] / MM_PER_M, 6))
                     for x, y in self.hull)

    def to_sheet(self, x: float, y: float) -> Pt:
        return (self.origin[0] + x * MM_PER_M, self.origin[1] - y * MM_PER_M)


def hatch_of(name: str) -> str:
    """'brick', 'block' or '' (outline only) from the wall type's name."""
    low = name.lower()
    if "brick" in low:
        return "brick"
    if "cmu" in low or "block" in low:
        return "block"
    return ""


# ---- geometry ------------------------------------------------------------------------------------------------

def _frame(poly: tuple[Pt, ...]) -> tuple[Pt, Pt, float, float, float, float]:
    """(u, w, s0, s1, t0, t1): the minimum rectangle around poly, u along its long side."""
    best = None
    pts = list(poly)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n = math.dist(a, b)
        if n < 1e-12:
            continue
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        w = (-u[1], u[0])
        s = [p[0] * u[0] + p[1] * u[1] for p in pts]
        t = [p[0] * w[0] + p[1] * w[1] for p in pts]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best[0] - 1e-12:
            best = (area, u, w, min(s), max(s), min(t), max(t))
    _, u, w, s0, s1, t0, t1 = best
    if s1 - s0 < t1 - t0:
        u, w, s0, s1, t0, t1 = w, (-u[0], -u[1]), t0, t1, -s1, -s0
    return u, w, s0, s1, t0, t1


def _at(u: Pt, w: Pt, s: float, t: float) -> Pt:
    return (u[0] * s + w[0] * t, u[1] * s + w[1] * t)


def _span(u: Pt, poly: tuple[Pt, ...]) -> tuple[float, float]:
    s = [p[0] * u[0] + p[1] * u[1] for p in poly]
    return min(s), max(s)


def _pieces(s0: float, s1: float, gaps: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out, at = [], s0
    for a, b in sorted(gaps):
        a, b = max(a, s0), min(b, s1)
        if b <= a:
            continue
        if a - at > MIN_PIECE_M:
            out.append((at, a))
        at = max(at, b)
    if s1 - at > MIN_PIECE_M:
        out.append((at, s1))
    return out


def _clip(poly: list[Pt], p0: Pt, d: Pt) -> tuple[Pt, Pt] | None:
    """The part of the line p0 + t d inside a convex polygon (paper mm), or None."""
    lo, hi = -math.inf, math.inf
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    sign = 1.0 if area > 0 else -1.0
    for a, b in zip(poly, poly[1:] + poly[:1]):
        e = (b[0] - a[0], b[1] - a[1])
        # inside: sign * cross(e, p - a) >= 0
        c0 = sign * (e[0] * (p0[1] - a[1]) - e[1] * (p0[0] - a[0]))
        c1 = sign * (e[0] * d[1] - e[1] * d[0])
        if abs(c1) < 1e-12:
            if c0 < 0:
                return None
            continue
        t = -c0 / c1
        if c1 > 0:
            lo = max(lo, t)
        else:
            hi = min(hi, t)
    if hi - lo <= 1e-9:
        return None
    return (p0[0] + d[0] * lo, p0[1] + d[1] * lo), (p0[0] + d[0] * hi, p0[1] + d[1] * hi)


def _hatch(poly: list[Pt], kind: str) -> list[tuple[Pt, Pt]]:
    if not kind:
        return []
    angles, gap = HATCH[kind]
    out = []
    for ang in angles:
        d = (math.cos(math.radians(ang)), -math.sin(math.radians(ang)))     # paper y runs down
        n = (-d[1], d[0])
        proj = [p[0] * n[0] + p[1] * n[1] for p in poly]
        k = math.ceil(min(proj) / gap)
        while k * gap <= max(proj):
            c = k * gap
            seg = _clip(poly, (n[0] * c, n[1] * c), d)
            if seg and math.dist(*seg) > 0.05:
                out.append(seg)
            k += 1
    return out


# ---- drawing -------------------------------------------------------------------------------------------------

def _path(parent: ET.Element, pts: list[Pt], cls: str, width: str, closed: bool = False) -> ET.Element:
    d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + (" Z" if closed else "")
    return ET.SubElement(parent, SVG + "path", {"d": d, "class": cls,
                                                "style": f"fill:none;stroke:#000000;stroke-width:{width}"})


def _text(parent: ET.Element, x: float, y: float, words: str, size: float = TEXT_H, turn: bool = False,
          cls: str = "") -> None:
    attrs = {"x": f"{x:.3f}", "y": f"{y:.3f}", "style": f"{FONT};font-size:{size:g}px;fill:#000000;"
             "text-anchor:middle"}
    if turn:
        attrs["transform"] = f"rotate(-90 {x:.3f} {y:.3f})"
    if cls:
        attrs["class"] = cls
    ET.SubElement(parent, SVG + "text", attrs).text = words


class _Sheet:
    def __init__(self, origin: Pt):
        self.origin = origin

    def p(self, q: Pt) -> Pt:
        return (round(self.origin[0] + q[0] * MM_PER_M, 3), round(self.origin[1] - q[1] * MM_PER_M, 3))


def _cut(wall: RefWall, o) -> bool:
    return o.bottom <= wall.elevation + CUT_M <= o.top


STYLES = ("hatch", "fill", "two-line")
FILL_GREY = "#9a9a9a"


def _piece(root: ET.Element, poly: list[Pt], kind: str, style: str) -> None:
    """One wall piece in a style: 'hatch' (outline + hatch by type), 'fill' (grey filled outline), 'two-line' (its
    sides as separate lines, no fill, no hatch)."""
    g = ET.SubElement(root, SVG + "g", {"class": "wall-piece"})
    if style == "two-line":
        for a, b in zip(poly, poly[1:] + poly[:1]):
            _path(g, [a, b], "outline", W_OUTLINE)
        return
    p = _path(g, poly, "outline", W_OUTLINE, closed=True)
    if style == "fill":
        p.set("style", f"fill:{FILL_GREY};stroke:#000000;stroke-width:{W_OUTLINE}")
        return
    for a, b in _hatch(poly, kind):
        _path(g, [a, b], "hatch", W_HATCH)


def _draw_wall(root: ET.Element, sh: _Sheet, wall: RefWall, inside: Pt, style: str = "hatch",
               leaves: bool = False, frames: bool = False, glass: bool = False) -> None:
    """One wall in a style; with `leaves`, as two leaves with an empty cavity between (each a third of the wall);
    with `frames`, each window's frame also as two lines from the outer face FRAME_M in, across the opening; with
    `glass`, each window's ink as a real plan draws it (GLASS): a sill line outside, frame stubs at the jambs, glass
    lines and an inner sill, all at a wall weight."""
    kind = hatch_of(wall.name)
    if len(wall.outline) > 4:            # not a rectangle: drawn whole
        _piece(root, [sh.p(q) for q in wall.outline], kind, style)
        return
    u, w, s0, s1, t0, t1 = _frame(wall.outline)
    cut = [o for o in wall.openings if _cut(wall, o)]
    bands = [(t0, t0 + (t1 - t0) / 3), (t1 - (t1 - t0) / 3, t1)] if leaves else [(t0, t1)]
    for a, b in _pieces(s0, s1, [_span(u, o.outline) for o in cut]):
        for ta, tb in bands:
            _piece(root, [sh.p(_at(u, w, s, t)) for s, t in ((a, ta), (b, ta), (b, tb), (a, tb))], kind, style)
    t_in = t1 if (inside[0] * w[0] + inside[1] * w[1]) > (t0 + t1) / 2 else t0
    t_out = t0 if t_in == t1 else t1
    for o in cut:
        a, b = _span(u, o.outline)
        a, b = max(a, s0), min(b, s1)
        if o.kind == "IfcDoor":
            g = ET.SubElement(root, SVG + "g", {"class": "door"})
            hinge = _at(u, w, a, t_in)
            leaf = _at(u, w, a, t_in + (b - a) * (1 if t_in == t1 else -1))
            far = _at(u, w, b, t_in)
            h, e, f = sh.p(hinge), sh.p(leaf), sh.p(far)
            _path(g, [h, e], "leaf", W_OPEN)
            cross = (e[0] - h[0]) * (f[1] - h[1]) - (e[1] - h[1]) * (f[0] - h[0])
            r = math.dist(h, e)
            ET.SubElement(g, SVG + "path", {
                "d": f"M{e[0]:.3f},{e[1]:.3f} A{r:.3f},{r:.3f} 0 0 {1 if cross > 0 else 0} {f[0]:.3f},{f[1]:.3f}",
                "class": "swing", "style": f"fill:none;stroke:#000000;stroke-width:{W_OPEN}"})
            for s in (a, b):
                _path(g, [sh.p(_at(u, w, s, t_out)), sh.p(_at(u, w, s, t_in))], "jamb", W_OPEN)
        else:
            g = ET.SubElement(root, SVG + "g", {"class": "window"})
            _path(g, [sh.p(_at(u, w, s, t)) for s, t in ((a, t0), (b, t0), (b, t1), (a, t1))], "frame",
                  W_OPEN, closed=True)
            _path(g, [sh.p(_at(u, w, a, (t0 + t1) / 2)), sh.p(_at(u, w, b, (t0 + t1) / 2))], "glass", W_OPEN)
            if glass:                  # the real-plan habit: window ink near the outer face, at a wall weight
                f = ET.SubElement(root, SVG + "g", {"class": "glass-lines"})
                inward = 1 if t_in > t_out else -1
                at_t = lambda d, inward=inward: t_out + d * inward
                for d, s_a, s_b in ((-GLASS["sill_out_m"], a - GLASS["edge_m"], b + GLASS["edge_m"]),
                                    (GLASS["stub_m"], a - GLASS["edge_m"] * 2 / 3, a),
                                    (GLASS["stub_m"], b, b + GLASS["edge_m"] * 2 / 3),
                                    *((g, a, b) for g in GLASS["glass_m"]),
                                    (GLASS["sill_in_m"], a - GLASS["edge_m"], b + GLASS["edge_m"])):
                    _path(f, [sh.p(_at(u, w, s_a, at_t(d))), sh.p(_at(u, w, s_b, at_t(d)))], "glass-line", W_FLAVOUR)
            if frames:                 # the real-plan habit: a frame as two lines at a wall weight
                f = ET.SubElement(root, SVG + "g", {"class": "frame-lines"})
                t_f = t_out + FRAME_M * (1 if t_in > t_out else -1)
                for t in (t_out, t_f):
                    _path(f, [sh.p(_at(u, w, a, t)), sh.p(_at(u, w, b, t))], "frame-line", W_FLAVOUR)


def _side_breaks(a: Pt, b: Pt, walls: list[RefWall]) -> list[float]:
    """Metres along the side a->b: its ends and the edges of every cut opening lying on it."""
    length = math.dist(a, b)
    u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    n = (-u[1], u[0])
    out = [0.0, length]
    for wall in walls:
        for o in wall.openings:
            if not _cut(wall, o):
                continue
            on = [p for p in o.outline if abs((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]) <= ON_SIDE_M]
            if len(on) < 2:
                continue
            s = [(p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] for p in o.outline]
            out += [min(max(v, 0.0), length) for v in (min(s), max(s))]
    out.sort()
    keep = [out[0]]
    for v in out[1:]:
        if v - keep[-1] > SAME_M:
            keep.append(v)
    return keep


def _dimension(root: ET.Element, sh: _Sheet, a: Pt, b: Pt, breaks: list[float], tier: float, cls: str,
               side: int) -> None:
    length = math.dist(a, b)
    u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    out = (u[1], -u[0])                       # the outward normal of a counter-clockwise hull side
    g = ET.SubElement(root, SVG + "g", {"class": cls, "data-side": str(side)})
    at = lambda s, off: (a[0] + u[0] * s + out[0] * off, a[1] + u[1] * s + out[1] * off)
    _path(g, [sh.p(at(breaks[0], tier)), sh.p(at(breaks[-1], tier))], "dim-line", W_DIM)
    pu = sh.p((u[0], u[1])), sh.p((0.0, 0.0))
    du = ((pu[0][0] - pu[1][0]) / MM_PER_M, (pu[0][1] - pu[1][1]) / MM_PER_M)       # u on paper
    po = sh.p((out[0], out[1])), sh.p((0.0, 0.0))
    do = ((po[0][0] - po[1][0]) / MM_PER_M, (po[0][1] - po[1][1]) / MM_PER_M)       # out on paper
    tick = ((du[0] + do[0]) / math.sqrt(2) * TICK / 2, (du[1] + do[1]) / math.sqrt(2) * TICK / 2)
    for s in breaks:
        c = sh.p(at(s, tier))
        _path(g, [sh.p(at(s, 0.2)), sh.p(at(s, tier + 0.2))], "witness", W_DIM)
        _path(g, [(round(c[0] - tick[0], 3), round(c[1] - tick[1], 3)),
                  (round(c[0] + tick[0], 3), round(c[1] + tick[1], 3))], "tick", W_DIM)
    mm = [round(s * 1000) for s in breaks]
    vertical = abs(du[1]) > abs(du[0])
    for s_a, s_b, m_a, m_b in zip(breaks, breaks[1:], mm, mm[1:]):
        c = sh.p(at((s_a + s_b) / 2, tier))
        x, y = c[0] + do[0] * 1.2, c[1] + do[1] * 1.2
        _text(g, x + (TEXT_H / 3 if vertical else 0.0), y + (0.0 if vertical else TEXT_H / 3), str(m_b - m_a),
              turn=vertical)


FLAVOURS = ("floor_pattern", "site_line", "cavity_leaves", "second_plan", "frame_lines", "glass_lines")   # real plans' (testing.md)
W_FLAVOUR = W_OPEN                            # the door-leaf weight: it holds lines of wall length, so it is a wall weight
PATTERN = {"dash_m": 0.15, "gap_m": 0.25, "row_m": 0.6, "pair_m": 0.08, "past_m": 1.0, "deg": 45.0}
SITE = {"off_m": 2.5, "apart_m": 0.1}
SECOND_GAP_M = 3.0          # a second plan on the same sheet: this far to the right, its walls lined up
FRAME_M = 0.1               # a window frame drawn as two lines: this deep from the wall's outer face
GLASS = {"sill_out_m": 0.07, "stub_m": 0.10, "glass_m": (0.15, 0.20), "sill_in_m": 0.30, "edge_m": 0.15}   # F-009


def firm_sheet(model: ifcopenshell.file, storey: str, style: str = "hatch", flavours: tuple[str, ...] = ()
               ) -> FirmSheet:
    """The storey's A1 sheet at 1:50 as SVG (sizes in mm), and where the model's origin lands on it. Walls in one of
    STYLES (drawn apart from the drawing reader, from the drawing survey's styles); FLAVOURS draw what real plans draw,
    each found on a real plan: things that are not walls, walls as two leaves, a second plan on the same sheet."""
    if style not in STYLES:
        raise ValueError(f"style {style!r}: one of {STYLES}")
    bad = [f for f in flavours if f not in FLAVOURS]
    if bad:
        raise ValueError(f"flavours {bad}: each one of {FLAVOURS}")
    walls = storey_walls(model, storey)
    cut = [w for w in walls if w.bottom <= w.elevation + CUT_M <= w.top]
    ext = external_walls(model, storey)
    hull = outer_hull(ext) if ext else outer_hull(cut)
    xs, ys = [p[0] for p in hull], [p[1] for p in hull]
    pad = TIER_M[1] + 0.6
    x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
    area_w, area_h = A1[0] - 2 * MARGIN - PANEL_W, A1[1] - 2 * MARGIN
    ox = MARGIN + (area_w - (x1 - x0) * MM_PER_M) / 2 - x0 * MM_PER_M
    oy = MARGIN + (area_h - (y1 - y0) * MM_PER_M) / 2 + y1 * MM_PER_M
    sh = _Sheet((round(ox, 3), round(oy, 3)))
    ET.register_namespace("", SVG[1:-1])
    w_, h_ = A1
    root = ET.Element(SVG + "svg", {"width": f"{w_:g}mm", "height": f"{h_:g}mm", "viewBox": f"0 0 {w_:g} {h_:g}"})
    ET.SubElement(root, SVG + "rect", {"x": f"{MARGIN / 2:g}", "y": f"{MARGIN / 2:g}", "width": f"{w_ - MARGIN:g}",
                                       "height": f"{h_ - MARGIN:g}",
                                       "style": "fill:none;stroke:#000000;stroke-width:0.5"})
    inside = (sum(xs) / len(xs), sum(ys) / len(ys))
    ext_ids = {w.guid for w in ext} if "cavity_leaves" in flavours else set()
    frames, glass = "frame_lines" in flavours, "glass_lines" in flavours
    for wall in cut:
        _draw_wall(root, sh, wall, inside, style, leaves=wall.guid in ext_ids, frames=frames, glass=glass)
    if "second_plan" in flavours:              # the same plan again beside it, as on a sheet with two floors
        again = _Sheet((round(sh.origin[0] + (max(xs) - min(xs) + SECOND_GAP_M) * MM_PER_M, 3), sh.origin[1]))
        for wall in cut:
            _draw_wall(root, again, wall, inside, style, leaves=wall.guid in ext_ids, frames=frames, glass=glass)
    for i, (a, b) in enumerate(zip(hull, hull[1:] + hull[:1])):
        breaks = _side_breaks(a, b, ext)
        _dimension(root, sh, a, b, breaks, TIER_M[0], "dim-chain", i)
        _dimension(root, sh, a, b, [breaks[0], breaks[-1]], TIER_M[1], "dim-overall", i)
    box = (min(xs), min(ys), max(xs), max(ys))
    if "floor_pattern" in flavours:
        _floor_pattern(root, sh, box)
    if "site_line" in flavours:
        _site_line(root, sh, box)
    _panel(root, storey)
    return FirmSheet(ET.tostring(root, xml_declaration=True, encoding="utf-8"), sh.origin, tuple(hull))


def _floor_pattern(root: ET.Element, sh: _Sheet, box: tuple[float, float, float, float]) -> None:
    """A floor finish drawn as short dashes in pairs at 45 degrees over the floor plate and past it (the real-plan
    cause: a pattern's dashes read as wall pairs)."""
    g = ET.SubElement(root, SVG + "g", {"class": "floor-pattern"})
    p = PATTERN
    x0, y0, x1, y1 = box[0] - p["past_m"], box[1] - p["past_m"], box[2] + p["past_m"], box[3] + p["past_m"]
    a = math.radians(p["deg"])
    u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    reach = math.hypot(x1 - x0, y1 - y0) / 2
    t = -reach
    while t <= reach:
        for side in (0.0, p["pair_m"]):
            s = -reach
            while s <= reach:
                q0 = (cx + u[0] * s + n[0] * (t + side), cy + u[1] * s + n[1] * (t + side))
                q1 = (q0[0] + u[0] * p["dash_m"], q0[1] + u[1] * p["dash_m"])
                if all(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in (q0, q1)):
                    _path(g, [sh.p(q0), sh.p(q1)], "pattern", W_FLAVOUR)
                s += p["dash_m"] + p["gap_m"]
        t += p["row_m"]


def _site_line(root: ET.Element, sh: _Sheet, box: tuple[float, float, float, float]) -> None:
    """A kerb outside the building: two lines a short way apart, all round (the real-plan cause: a line outside the
    building read as a wall pushes the outer ring out)."""
    g = ET.SubElement(root, SVG + "g", {"class": "site-line"})
    for off in (SITE["off_m"], SITE["off_m"] + SITE["apart_m"]):
        c = [(box[0] - off, box[1] - off), (box[2] + off, box[1] - off), (box[2] + off, box[3] + off),
             (box[0] - off, box[3] + off)]
        for a, b in zip(c, c[1:] + c[:1]):
            _path(g, [sh.p(a), sh.p(b)], "kerb", W_FLAVOUR)


def _panel(root: ET.Element, storey: str) -> None:
    w, h = A1
    x0 = w - MARGIN / 2 - PANEL_W
    g = ET.SubElement(root, SVG + "g", {"class": "title-panel"})
    _path(g, [(x0, MARGIN / 2), (x0, h - MARGIN / 2)], "panel-edge", "0.5")
    cx = x0 + PANEL_W / 2
    _text(g, cx, h - 70, f"{storey.upper()} FLOOR PLAN", 6)
    _text(g, cx, h - 60, "SCALE 1:50 @ A1", 4)
    _text(g, cx, h - 52, "Drawn by code from a public BIM model (CC BY 4.0)", 2.5)
    bx, by = x0 + (PANEL_W - 5 * MM_PER_M) / 2, h - 40
    for i in range(5):
        ET.SubElement(g, SVG + "rect", {"x": f"{bx + i * MM_PER_M:g}", "y": f"{by:g}", "width": f"{MM_PER_M:g}",
                                        "height": "2", "style": "fill:%s;stroke:#000000;stroke-width:0.25"
                                        % ("#000000" if i % 2 == 0 else "none")})
    for i in range(6):
        _text(g, bx + i * MM_PER_M, by + 6, str(i), 3)
    _text(g, bx + 5 * MM_PER_M + 6, by + 2, "m", 3)
