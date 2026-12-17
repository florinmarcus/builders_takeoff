"""Architect-style sheets from a storey plan (design: bim.md, stage 1 step 2). Plain code, no model.

One A1 landscape sheet per storey, the plan at 1:100 (as `bim.plans` draws it: 10 paper mm per metre), centred in
the drawing area, with a title, the printed scale and a 0-5 m scale bar. Sheet style, fixed before any drawing reader ran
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


def sheet(plan: Plan) -> bytes:
    """The storey's A1 sheet as SVG (sizes in mm)."""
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
    return ET.tostring(root, xml_declaration=True, encoding="utf-8")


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
    bodies give a footprint of 0 (broken solids), and the plan is what a drawing reader sees."""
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
