"""An elevation and a section of the reference building, drawn as a firm would: outline, level lines, level marks and
vertical dimensions, in several marking styles. The upright partner of `bim.firm_sheet`; drawn apart from the level
finders, which it tests. Design: architecture/design/bim-reader-job.md, "5. Heights", "Level finders as built".

`building(model)` reads the geometry (needs IfcOpenShell); `upright_sheet(...)` is plain drawing.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from bim.firm_sheet import A1, FONT, MARGIN, PANEL_W, TEXT_H, W_DIM, W_OPEN, W_OUTLINE, _path, _text
from bim.plans import SVG

Rect = tuple[float, float, float, float]     # metres: left, foot, right, head

KINDS = ("elevation", "section")
# flag: a triangle on a solid line, the number above it. label: words and number at the end of a dash-dot line.
# stacked: name above a short line, number below, to a site datum. mm: "FFL +3100". Seen on real sheets (W1.230):
# pair: name above the line, a bare whole number below it, each on a white box. storey: "Level 1: 52.35m".
STYLES = ("flag", "label", "stacked", "mm", "pair", "storey")
DIM_ENDS = {"flag": "tick", "label": "arrow", "stacked": "dot", "mm": "open arrow", "pair": "half ticks",
            "storey": "arrow"}
SITE_DATUM = 52.35
MM_PER_M = 20.0                              # 1:50


@dataclass(frozen=True)
class Building:
    levels: tuple[tuple[str, float], ...]    # (name, metres above the ground floor), lowest first
    faces: tuple[Rect, ...]                  # the elevation: wall faces
    openings: tuple[Rect, ...]               # the elevation: windows and doors
    cut: tuple[Rect, ...]                    # the section: walls and slabs the cut passes through


@dataclass(frozen=True)
class DrawnMark:
    """One entry of the answer key: 'level' or 'dimension', its printed text and its number in metres."""
    kind: str
    printed: str
    metres: float


@dataclass(frozen=True)
class UprightSheet:
    svg: bytes
    marks: tuple[DrawnMark, ...]
    box: Rect                                # paper mm: the drawing's box on the page (x0, y0, x1, y1)
    scale: int


def _span(poly, k: int) -> tuple[float, float]:
    return min(p[k] for p in poly), max(p[k] for p in poly)


def building(model) -> Building:
    """The reference building seen from its side of least x, and cut through the middle."""
    import ifcopenshell.geom

    from bim.plans import outline
    from bim.reference import elevation_of, external_walls, storey_walls

    storeys = sorted(((s.Name, elevation_of(model, s)) for s in model.by_type("IfcBuildingStorey")),
                     key=lambda s: s[1])
    walls = [w for name, _ in storeys for w in storey_walls(model, name)]
    ext = [w for name, _ in storeys for w in external_walls(model, name)]
    front = min(_span(w.outline, 0)[0] for w in ext)
    middle = (front + max(_span(w.outline, 0)[1] for w in ext)) / 2
    faces, openings, cut = [], [], []
    for w in ext:
        y0, y1 = _span(w.outline, 1)
        if _span(w.outline, 0)[0] - front < 0.05 and y1 - y0 >= 1.0:
            faces.append((y0, w.bottom, y1, w.top))
            for o in w.openings:
                a, b = _span(o.outline, 1)
                openings.append((a, o.bottom, b, o.top))
    for w in walls:
        if _span(w.outline, 0)[0] <= middle <= _span(w.outline, 0)[1]:
            a, b = _span(w.outline, 1)
            cut.append((a, w.bottom, b, w.top))
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    for slab in model.by_type("IfcSlab"):
        got = outline(model, slab.GlobalId, settings)
        if got and len(got[0]) >= 3 and _span(got[0], 0)[0] <= middle <= _span(got[0], 0)[1]:
            a, b = _span(got[0], 1)
            cut.append((a, got[1], b, got[2]))
    return Building(tuple(storeys), tuple(faces), tuple(openings), tuple(cut))


def level_text(style: str, name: str, metres: float) -> str:
    if style == "flag":
        return "±0.000" if abs(metres) < 0.0005 else f"{metres:+.3f}"
    if style == "label":
        return f"{name} FFL {metres:.3f}"
    if style == "stacked":
        return f"{SITE_DATUM + metres:.3f}"
    if style == "pair":
        return f"{round(metres * 1000)}"
    if style == "storey":
        return f"Level {name.split()[-1] if name[-1:].isdigit() else 0}: {SITE_DATUM + metres:.2f}m"
    return f"FFL {round(metres * 1000):+d}"


def dimension_text(style: str, metres: float) -> str:
    mm = round(metres * 1000)
    return {"flag": f"{mm}", "label": f"{metres:.3f}", "stacked": f"{mm:,}", "mm": f"{mm}mm", "pair": f"{mm}",
            "storey": f"{mm}"}[style]


def _shape(parent, pts, fill="#000000") -> None:
    ET.SubElement(parent, SVG + "path", {"d": "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + " Z",
                                         "style": f"fill:{fill};stroke:#000000;stroke-width:{W_DIM}"})


def _mask(parent, x, y, words) -> None:
    """A white box with no outline behind a text, as some CAD prints it."""
    ET.SubElement(parent, SVG + "rect", {"x": f"{x:.3f}", "y": f"{y - TEXT_H:.3f}", "height": f"{TEXT_H * 1.3:.3f}",
                                         "width": f"{len(words) * TEXT_H * 0.6:.3f}", "style": "fill:#ffffff;stroke:none"})


def _words(parent, x, y, words, anchor="start", size=TEXT_H) -> None:
    ET.SubElement(parent, SVG + "text", {"x": f"{x:.3f}", "y": f"{y:.3f}", "style":
                                         f"{FONT};font-size:{size:g}px;fill:#000000;text-anchor:{anchor}"}).text = words


def _level(g, style: str, x0: float, x1: float, y: float, name: str, metres: float) -> DrawnMark:
    """One level: its line from x0 (the building) to x1 (the mark's end, on the right), and its mark."""
    words = level_text(style, name, metres)
    if style == "label":                                    # dash-dot, each dash its own line, as some CAD prints it
        x = x0
        while x < x1:
            _path(g, [(x, y), (min(x + 6, x1), y)], "level", W_DIM)
            if x + 7.5 < x1:
                _path(g, [(x + 7.5, y), (min(x + 8.5, x1), y)], "level", W_DIM)
            x += 10
        _words(g, x1 + 1.5, y + TEXT_H / 3, words)
    elif style == "stacked":
        _path(g, [(x1 - 22, y), (x1, y)], "level", W_DIM)
        _words(g, x1 - 21, y - 0.8, name.upper())
        _words(g, x1 - 21, y + TEXT_H + 0.3, words)
    elif style == "pair":
        _path(g, [(x0, y), (x1, y)], "level", W_DIM)
        _shape(g, [(x1 - 24, y), (x1 - 26, y - 2.3), (x1 - 22, y - 2.3)])
        for dy, t in ((-0.9, f"{name} FFL"), (TEXT_H + 0.6, words)):
            _mask(g, x1 - 21, y + dy, t)
            _words(g, x1 - 21, y + dy, t)
    else:
        _path(g, [(x0, y), (x1, y)], "level", W_DIM)
        if style == "storey":
            _words(g, x1 - 24, y - 2.5, words)
        elif style == "flag":
            _shape(g, [(x1 - 14, y), (x1 - 15.2, y - 2), (x1 - 12.8, y - 2)], "none")
            _words(g, x1 - 12, y - 0.8, words)
        else:
            _words(g, x1 - 18, y - 0.8, words)
    return DrawnMark("level", words, (SITE_DATUM if style in ("stacked", "storey") else 0.0) + metres)


def _end(g, how: str, x: float, y: float, up: int) -> None:
    """One end of a vertical dimension line at (x, y); `up` is -1 when the line runs up from here, 1 when down."""
    if how == "tick":
        _path(g, [(x - 1, y + 1), (x + 1, y - 1)], "tick", W_DIM)
    elif how == "half ticks":                               # one tick drawn as two strokes from the line outwards
        _path(g, [(x, y), (x - 0.8, y + 0.8)], "tick", W_DIM)
        _path(g, [(x, y), (x + 0.8, y - 0.8)], "tick", W_DIM)
    elif how == "arrow":
        _shape(g, [(x, y), (x - 0.5, y + up * 2.2), (x + 0.5, y + up * 2.2)])
    elif how == "open arrow":
        _path(g, [(x, y), (x - 0.6, y + up * 2.0)], "head", W_DIM)
        _path(g, [(x, y), (x + 0.6, y + up * 2.0)], "head", W_DIM)
    else:
        ET.SubElement(g, SVG + "circle", {"cx": f"{x:.3f}", "cy": f"{y:.3f}", "r": "0.6", "style": "fill:#000000"})


def _vertical_dimension(g, style: str, x: float, ys: list[float], metres: list[float]) -> list[DrawnMark]:
    """A chain up the drawing at paper x: its line, witness lines, ends, and one number per part."""
    out = []
    for y in ys:
        _path(g, [(x - 1.5, y), (x + 6, y)], "witness", W_DIM)
    for y_low, y_high, m_low, m_high in zip(ys, ys[1:], metres, metres[1:]):
        _path(g, [(x, y_low), (x, y_high)], "dim-line", W_DIM)
        _end(g, DIM_ENDS[style], x, y_low, -1)
        _end(g, DIM_ENDS[style], x, y_high, 1)
        words, mid = dimension_text(style, m_high - m_low), (y_low + y_high) / 2
        if style in ("label", "mm"):                        # upright beside the line
            _words(g, x - 1.2, mid + TEXT_H / 3, words, anchor="end")
        else:
            _text(g, x - 1.2, mid, words, turn=True)
        out.append(DrawnMark("dimension", words, round(m_high - m_low, 3)))
    return out


def _small_parts(g, style: str, x: float, y0: float) -> list[DrawnMark]:
    """A chain up from paper y0 with parts too small for their numbers (each number stands past its part) and a part
    to half a millimetre, as printed on real sheets (W1.230)."""
    out, y = [], y0
    for words, metres, past in (("150", 0.150, -1), ("2412.5", 2.4125, 0), ("215", 0.215, 1)):
        top = y - metres * MM_PER_M
        _path(g, [(x, y), (x, top)], "dim-line", W_DIM)
        _end(g, DIM_ENDS[style], x, y, -1 if past == 0 else 1)
        _end(g, DIM_ENDS[style], x, top, 1 if past == 0 else -1)
        _text(g, x - 1.2, (y + top) / 2 - past * 5.5, words, turn=True)
        out.append(DrawnMark("dimension", words, metres))
        y = top
    return out


def _clutter(g, x0: float, x1: float, y: float) -> None:
    """Numbers that are neither a level nor a height: a width in metres on a ticked line, an insulation value over a
    line, a date, a note with a height in it, a number beside a plain upright line."""
    _path(g, [(x0, y), (x1, y)], "dim-line", W_DIM)
    for x in (x0, x1):
        _path(g, [(x - 1, y + 1), (x + 1, y - 1)], "tick", W_DIM)
    _words(g, (x0 + x1) / 2, y - 0.8, f"{(x1 - x0) / MM_PER_M:.3f}", anchor="middle")
    for off, wide, words in ((0, 40, "WALL 0.18 W/m2K"), (60, 20, "12.05.2026"),
                             (100, 50, "DPC 150mm min above ground level")):
        _words(g, x0 + off, y + 12, words)
        _path(g, [(x0 + off, y + 12.8), (x0 + off + wide, y + 12.8)], "underline", W_DIM)
    _path(g, [(x0 + 170, y + 4), (x0 + 170, y + 18)], "leader", W_DIM)
    _words(g, x0 + 171, y + 12, "2100")
    x, top = x0 + 200, y + 4                                # a rafter's length on the slope, by a ticked upright line
    _path(g, [(x, top), (x, top + 30)], "dim-line", W_DIM)
    for at in (top, top + 30):
        _end(g, "tick", x, at, 1)
    _words(g, x - 1.5, top + 15, "1390", anchor="middle")
    g[-1].set("transform", f"rotate(-39 {x - 1.5:.3f} {top + 15:.3f})")


def upright_sheet(b: Building, kind: str, style: str, clutter: bool = True) -> UprightSheet:
    """The elevation or the section as an A1 sheet at 1:50 (sizes in mm) with its marks in one of STYLES, and the
    answer key: every level and vertical dimension on it."""
    if kind not in KINDS or style not in STYLES:
        raise ValueError(f"{kind!r}, {style!r}: one of {KINDS} and one of {STYLES}")
    shapes = b.faces if kind == "elevation" else b.cut
    left, right = min(r[0] for r in shapes), max(r[2] for r in shapes)
    foot = min(min(r[1] for r in shapes), b.levels[0][1])
    ox, oy = MARGIN + 60 - left * MM_PER_M, A1[1] - 150 + foot * MM_PER_M

    def p(x: float, z: float) -> tuple[float, float]:
        return round(ox + x * MM_PER_M, 3), round(oy - z * MM_PER_M, 3)

    ET.register_namespace("", SVG[1:-1])
    root = ET.Element(SVG + "svg", {"width": f"{A1[0]:g}mm", "height": f"{A1[1]:g}mm",
                                    "viewBox": f"0 0 {A1[0]:g} {A1[1]:g}"})
    g = ET.SubElement(root, SVG + "g", {"class": kind})
    for x0, z0, x1, z1 in shapes:
        _path(g, [p(x0, z0), p(x1, z0), p(x1, z1), p(x0, z1)], "outline", W_OUTLINE, closed=True)
    if kind == "elevation":
        for x0, z0, x1, z1 in b.openings:
            _path(g, [p(x0, z0), p(x1, z0), p(x1, z1), p(x0, z1)], "opening", W_OPEN, closed=True)
    marks = []
    xl, xr = p(left, 0)[0], p(right, 0)[0]
    for name, z in b.levels:
        marks.append(_level(g, style, xl - 5, xr + 45, p(0, z)[1], name, z))
    zs = [z for _, z in b.levels]
    marks += _vertical_dimension(g, style, xl - 15, [p(0, z)[1] for z in zs], zs)
    marks += _vertical_dimension(g, style, xl - 27, [p(0, zs[0])[1], p(0, zs[-1])[1]], [zs[0], zs[-1]])
    marks += _small_parts(g, style, xl - 39, p(0, 0)[1])
    if clutter:
        _clutter(g, xl, xr, p(0, foot)[1] + 25)
        for k in range(20):                                 # brick courses across the front
            y = p(0, 0.3)[1] - k * 1.5
            _path(g, [(xl, y), (xr, y)], "brick", W_DIM)
    x_panel = A1[0] - MARGIN / 2 - PANEL_W
    _path(g, [(x_panel, MARGIN / 2), (x_panel, A1[1] - MARGIN / 2)], "panel-edge", "0.5")
    _text(g, x_panel + PANEL_W / 2, A1[1] - 70, kind.upper(), 6)
    _text(g, x_panel + PANEL_W / 2, A1[1] - 60, "SCALE 1:50 @ A1", 4)
    return UprightSheet(ET.tostring(root, xml_declaration=True, encoding="utf-8"), tuple(marks),
                        (0.0, 0.0, x_panel - 1, A1[1]), 50)
