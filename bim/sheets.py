"""Architect-style sheets from a storey plan (ADR 0094, stage 1 step 2). Plain code, no model.

One A1 landscape sheet per storey, the plan at 1:100 (as `bim.plans` draws it: 10 paper mm per metre), centred in
the drawing area, with a title, the printed scale and a 0-5 m scale bar. Sheet style, fixed before any reader ran
(16 Dec): cut walls filled black (the poche of a Revit sheet, as on B-004; other cut objects outlined); room labels as IfcOpenShell prints them
(LongName and Name); objects above the cut dashed (step 1). Printing to PDF is outside this module (headless
Chromium keeps vectors and the text layer). Flow doc: architecture/design/bim.md.
"""
from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET

import json

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element

from bim.compare import Obj
from bim.plans import IFC_NS, KINDS, SVG, Plan, outline, to_paper

A1 = (841.0, 594.0)        # paper mm, landscape
MARGIN = 20.0              # paper mm: border to the drawing area
TITLE_H = 40.0             # paper mm: title strip along the bottom
BAR_M = 5                  # scale bar length, metres (1 m = 10 paper mm at 1:100)
# Sheet style as (ancestor class, property, value) rules, applied in order, written inline on every path and text so
# any PDF printer draws the same sheet (PyMuPDF ignores a <style> sheet; 16 Dec). Inline beats the path's own
# attributes, as a CSS sheet would; a path no rule names keeps SVG's default fill, black. "a+b": both classes.
# Poche (black fill) on cut walls only, as architects draw (16 Dec, increment 1): cut windows, doors, stairs and
# railings are outlined; step 2a's first sheets filled every cut object.
PATH_RULES = [
    ("", "stroke-width", "0.25"),
    ("cut", "fill", "none"), ("cut", "stroke", "#000000"), ("cut", "fill-rule", "evenodd"),
    ("cut+IfcWall", "fill", "#000000"), ("cut+IfcWallStandardCase", "fill", "#000000"),   # poche: cut walls only
    ("projection", "fill", "none"), ("projection", "stroke", "#555555"), ("projection", "stroke-width", "0.18"),
    ("IfcSpace", "fill", "none"), ("IfcSpace", "stroke", "none"),
    ("IfcDoor", "fill", "none"), ("IfcDoor", "stroke", "#000000"),
    ("Symbol", "fill", "none"), ("Symbol", "stroke", "#000000"),
    ("above", "fill", "none"),
]
TEXT_STYLE = {"": "font-family:Arial, Helvetica, sans-serif;font-size:2.5px;fill:#000000",
              "title": "font-family:Arial, Helvetica, sans-serif;font-size:7px;fill:#000000",
              "scale": "font-family:Arial, Helvetica, sans-serif;font-size:4px;fill:#000000"}
NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def extent(group: ET.Element) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) paper mm of every path in a plan group."""
    xs, ys = [], []
    for p in group.iter(SVG + "path"):
        n = [float(v) for v in NUM.findall(p.get("d") or "")]
        xs += n[0::2]
        ys += n[1::2]
    return min(xs), min(ys), max(xs), max(ys)


def offset(plan: Plan) -> tuple[float, float]:
    """Shift (dx, dy) that centres the plan in the sheet's drawing area: sheet mm = plan paper mm + shift."""
    x0, y0, x1, y1 = extent(plan.svg)
    area_w, area_h = A1[0] - 2 * MARGIN, A1[1] - 2 * MARGIN - TITLE_H
    return MARGIN + (area_w - (x1 - x0)) / 2 - x0, MARGIN + (area_h - (y1 - y0)) / 2 - y0


def sheet(plan: Plan, style: str = "clean", seed: int = 0) -> bytes:
    """The storey's A1 sheet as SVG (sizes in mm). `style="export"` draws it the way a real CAD or BIM export often
    does (W1.151 increment 2b): all cut walls in one compound path, hatch lines inside the poche, door swings as
    polylines of 3 to 24 segments, every drawn coordinate shifted at random by up to JITTER_MM (seeded: the same
    sheet every run; 0 since 2b-c measured a real export's noise)."""
    ET.register_namespace("", SVG[1:-1])
    w, h = A1
    root = ET.Element(SVG + "svg", {"width": f"{w:g}mm", "height": f"{h:g}mm", "viewBox": f"0 0 {w:g} {h:g}"})
    ET.SubElement(root, SVG + "rect", {"x": f"{MARGIN / 2:g}", "y": f"{MARGIN / 2:g}", "width": f"{w - MARGIN:g}",
                                       "height": f"{h - MARGIN:g}", "fill": "none", "stroke": "#000000",
                                       "stroke-width": "0.5"})
    dx, dy = offset(plan)
    g = ET.SubElement(root, SVG + "g", {"transform": f"translate({dx:.3f},{dy:.3f})"})
    g.append(copy.deepcopy(plan.svg))
    ty = h - MARGIN - TITLE_H + 15
    _text(root, MARGIN, ty, f"{plan.storey.upper()} FLOOR PLAN", "title")
    _text(root, MARGIN, ty + 10, "SCALE 1:100 @ A1", "scale")
    bx, by = w - MARGIN - BAR_M * 10 - 10, ty
    for i in range(BAR_M):                     # alternate black and open 1 m blocks
        ET.SubElement(root, SVG + "rect", {"x": f"{bx + i * 10:g}", "y": f"{by:g}", "width": "10", "height": "2",
                                           "fill": "#000000" if i % 2 == 0 else "none", "stroke": "#000000",
                                           "stroke-width": "0.25"})
    for i in range(BAR_M + 1):
        _text(root, bx + i * 10 - 1, by + 6, str(i), "scale")
    _text(root, bx + BAR_M * 10 + 3, by + 2, "m", "scale")
    _inline(root)
    if style == "export":
        _export(g, seed)
    elif style == "layers":
        _layers(g)
    elif style != "clean":
        raise ValueError(f"unknown sheet style {style!r}")
    return ET.tostring(root, xml_declaration=True, encoding="utf-8")


LAYER_MM = (12.7, 50.8, 38.1, 23.3, 10.6)   # real mm, B-004's most common layer strips (2b-c), repeated across a wall
MIN_LAYER_MM = 5.0                           # a remainder thinner than this joins the strip before it
JITTER_MM = 0.0            # 2b-c: measured on B-004 P003 (a Revit export): axis edges exact, 0 mm (cap was 0.1 mm)
HATCH_MM = 1.0             # paper mm between hatch lines, 45 degrees to the wall
SWING_SEGMENTS = (3, 4, 5, 8, 12, 24)


def _parse(d: str) -> list[list[tuple[float, float]]]:
    """Subpaths of an M/L/Z path as point lists (a Z closes back to the start: not repeated)."""
    out, cur = [], []
    for cmd, body in re.findall(r"([MLZmlz])([^MLZmlz]*)", d):
        n = [float(v) for v in NUM.findall(body)]
        if cmd in "Mm":
            if cur:
                out.append(cur)
            cur = list(zip(n[0::2], n[1::2]))
        elif cmd in "Ll":
            cur += list(zip(n[0::2], n[1::2]))
    if cur:
        out.append(cur)
    return out


def _fmt(subpaths: list[list[tuple[float, float]]], close: bool) -> str:
    return " ".join("M" + " L".join(f"{x:.4f},{y:.4f}" for x, y in sp) + (" Z" if close else "") for sp in subpaths)


def _hatch(sp: list[tuple[float, float]]) -> list[list[tuple[float, float]]]:
    """45-degree hatch lines inside a four-cornered wall piece (others get none)."""
    pts = sp[:-1] if len(sp) == 5 and sp[0] == sp[-1] else sp
    if len(pts) != 4:
        return []
    (ax, ay), (bx, by), (cx, cy) = pts[0], pts[1], pts[2]
    e1, e2 = (bx - ax, by - ay), (cx - bx, cy - by)
    l1, l2 = (e1[0] ** 2 + e1[1] ** 2) ** 0.5, (e2[0] ** 2 + e2[1] ** 2) ** 0.5
    if l1 < 1e-6 or l2 < 1e-6:
        return []
    (u, L), (w, T) = ((e1[0] / l1, e1[1] / l1), l1), ((e2[0] / l2, e2[1] / l2), l2)
    if L < T:                     # long side is b->c: start at b, step back towards a across the piece
        (u, L), (w, T) = (w, T), ((-u[0], -u[1]), L)
        ax, ay = pts[1]
    lines, s = [], -T
    while s < L:
        s0, s1 = max(s, 0.0), min(s + T, L)
        if s1 > s0:
            p0 = (ax + s0 * u[0] + (s0 - s) * w[0], ay + s0 * u[1] + (s0 - s) * w[1])
            p1 = (ax + s1 * u[0] + (s1 - s) * w[0], ay + s1 * u[1] + (s1 - s) * w[1])
            lines.append([p0, p1])
        s += HATCH_MM
    return lines


def _resample(pts: list[tuple[float, float]], n: int) -> list[tuple[float, float]]:
    if len(pts) <= n + 1:
        return pts
    return [pts[round(i * (len(pts) - 1) / n)] for i in range(n + 1)]


def _strips(sp: list[tuple[float, float]]) -> list[list[tuple[float, float]]]:
    """A rectangle cut across its thickness into LAYER_MM strips (paper mm at 1:100); [] when sp is not a rectangle."""
    pts = sp[:-1] if len(sp) == 5 and sp[0] == sp[-1] else sp
    if len(pts) != 4:
        return []
    e = [(pts[(i + 1) % 4][0] - pts[i][0], pts[(i + 1) % 4][1] - pts[i][1]) for i in range(4)]
    n = [(x * x + y * y) ** 0.5 for x, y in e]
    if min(n) < 1e-9 or any(abs(e[i][0] * e[i + 1][0] + e[i][1] * e[i + 1][1]) > 1e-6 * n[i] * n[i + 1] for i in range(3)):
        return []
    a = pts[0] if n[0] >= n[1] else pts[1]
    along, across = (e[0], e[1]) if n[0] >= n[1] else (e[1], (-e[0][0], -e[0][1]))
    T = (across[0] ** 2 + across[1] ** 2) ** 0.5
    w = (across[0] / T, across[1] / T)
    cuts, t, i = [0.0], 0.0, 0
    while True:
        step = LAYER_MM[i % len(LAYER_MM)] / 100.0
        i += 1
        if T - (t + step) < MIN_LAYER_MM / 100.0:
            break
        t += step
        cuts.append(t)
    cuts.append(T)
    out = []
    for t0, t1 in zip(cuts, cuts[1:]):
        p0 = (a[0] + w[0] * t0, a[1] + w[1] * t0)
        p1 = (p0[0] + along[0], p0[1] + along[1])
        out.append([p0, p1, (p1[0] + w[0] * (t1 - t0), p1[1] + w[1] * (t1 - t0)),
                    (p0[0] + w[0] * (t1 - t0), p0[1] + w[1] * (t1 - t0))])
    return out


def _layers(group: ET.Element) -> None:
    """Draw each cut wall's rectangles as layer strips, each its own path (as B-004's Revit export, 2b-c); other
    shapes (mitres, notched outlines) stay in the wall's path."""
    parents = {c: p for p in group.iter() for c in p}
    for path in list(group.iter(SVG + "path")):
        classes, node = set(), path
        while node is not None:
            classes |= set((node.get("class") or "").split())
            node = parents.get(node)
        if not ("cut" in classes and classes & {"IfcWall", "IfcWallStandardCase"}):
            continue
        keep, parent = [], parents[path]
        for sp in _parse(path.get("d") or ""):
            strips = _strips(sp)
            if not strips:
                keep.append(sp)
            for st in strips:
                parent.append(ET.Element(SVG + "path", {"d": _fmt([st], True), "class": "layer",
                                                        "style": path.get("style") or ""}))
        if keep:
            path.set("d", _fmt(keep, True))
        else:
            parent.remove(path)


def _export(group: ET.Element, seed: int) -> None:
    """Redraw the plan group as a real export: see `sheet`."""
    import random
    rnd = random.Random(seed)
    walls, parents, door_i = [], {c: p for p in group.iter() for c in p}, 0
    for path in list(group.iter(SVG + "path")):
        classes = set()
        node = path
        while node is not None:
            classes |= set((node.get("class") or "").split())
            node = parents.get(node)
        d = path.get("d") or ""
        if "cut" in classes and classes & {"IfcWall", "IfcWallStandardCase"}:
            walls += _parse(d)
            parents[path].remove(path)
        elif "IfcDoor" in classes and not classes & {"cut", "above"} and "Z" not in d:
            sps = _parse(d)
            n = SWING_SEGMENTS[door_i % len(SWING_SEGMENTS)]
            door_i += 1
            path.set("d", _fmt([sps[0][:2] + _resample(sps[0][1:], n)[1:]] + sps[1:], False))
    if walls:
        plan_root = next(iter(group))
        ET.SubElement(plan_root, SVG + "path", {"d": _fmt(walls, True), "class": "export-walls",
                                                "style": "fill:#000000;stroke:#000000;stroke-width:0.25;"
                                                         "fill-rule:nonzero"})
        hatch = [ln for sp in walls for ln in _hatch(sp)]
        if hatch:
            ET.SubElement(plan_root, SVG + "path", {"d": _fmt(hatch, False), "class": "export-hatch",
                                                    "style": "fill:none;stroke:#000000;stroke-width:0.13"})
    for path in group.iter(SVG + "path"):
        sps = _parse(path.get("d") or "")
        closed = "Z" in (path.get("d") or "")
        path.set("d", _fmt([[(x + rnd.uniform(-JITTER_MM, JITTER_MM), y + rnd.uniform(-JITTER_MM, JITTER_MM))
                             for x, y in sp] for sp in sps], closed))


def _inline(root: ET.Element) -> None:
    """Resolve PATH_RULES and TEXT_STYLE onto each path and text as a `style` attribute."""
    def walk(e: ET.Element, classes: set[str]) -> None:
        here = classes | set((e.get("class") or "").split())
        if e.tag == SVG + "path":
            props = {k: v for k, v in (("stroke", e.get("stroke")), ("fill", e.get("fill")),
                                       ("stroke-width", e.get("stroke-width"))) if v}
            for cls, k, v in PATH_RULES:
                if not cls or all(c in here for c in cls.split("+")):
                    props[k] = v
            if e.get("stroke-dasharray"):
                props["stroke-dasharray"] = e.get("stroke-dasharray")
            e.set("style", ";".join(f"{k}:{v}" for k, v in props.items()))
        elif e.tag == SVG + "text":
            e.set("style", TEXT_STYLE.get(e.get("class") or "", TEXT_STYLE[""]))
        for c in e:
            walk(c, here)
    walk(root, set())


def _text(root: ET.Element, x: float, y: float, words: str, cls: str) -> None:
    t = ET.SubElement(root, SVG + "text", {"x": f"{x:g}", "y": f"{y:g}", "class": cls})
    t.text = words


def drawn_area(plan: Plan, guid: str) -> float | None:
    """m2 of a room as drawn on its plan: the largest closed outline of its group (paper mm2 / 100 at 1:100)."""
    best = 0.0
    for g in plan.svg.iter(SVG + "g"):
        if g.get(IFC_NS + "guid") != guid:
            continue
        for p in g.iter(SVG + "path"):
            for sub in re.split(r"(?=M)", p.get("d") or ""):
                n = [float(v) for v in NUM.findall(sub)]
                pts = list(zip(n[0::2], n[1::2]))
                if len(pts) >= 3:
                    a = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2
                    best = max(best, a)
    return best / 100.0 if best else None


def sheet_key(model: ifcopenshell.file, plan: Plan) -> list[Obj]:
    """The storey's rooms, walls, doors and windows placed on its sheet (sheet mm): the comparer's answer key.

    Outline: the object's body seen from above (bim.plans.outline), on paper, shifted like the sheet. A room's
    point is where its label is printed; its area is its outline as drawn on the plan (m2): the Duplex hallways'
    bodies give a footprint of 0 (broken solids), and the plan is what a reader sees."""
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    matrix = json.loads(plan.svg.get(IFC_NS + "matrix3"))
    dx, dy = offset(plan)
    labels = {}
    for g in plan.svg.iter(SVG + "g"):
        t = g.find(".//" + SVG + "text")
        if "IfcSpace" in (g.get("class") or "").split() and t is not None:
            labels[g.get(IFC_NS + "guid")] = (float(t.get("x")) + dx, float(t.get("y")) + dy)
    key = []
    for obj in ifcopenshell.util.element.get_decomposition(model.by_guid(plan.guid)):
        if not any(obj.is_a(k) for k in KINDS):
            continue
        got = outline(model, obj.GlobalId, settings)
        if got is None:
            continue
        poly = [(x + dx, y + dy) for x, y in to_paper(matrix, got[0])]
        area = drawn_area(plan, obj.GlobalId) if obj.is_a("IfcSpace") else None
        kind = next(k for k in KINDS if obj.is_a(k))
        key.append(Obj(obj.GlobalId, kind, obj.Name or "", poly, area, labels.get(obj.GlobalId)))
    return key
