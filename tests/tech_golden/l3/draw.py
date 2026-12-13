"""Technical golden set, level 3: the box house T-L3 drawn by code as a vector PDF (tech-golden.md, L3).

One storey, 10 x 8 m outside, 300 mm cavity walls, 2.4 m to the ceiling, 4 windows 1.2 x 1.2 m, 2 doors 0.9 x 2.1 m,
a flat roof, strip foundations. Four A3 sheets at 1:100 with a scale bar and printed dimensions: plan, elevations,
section, door and window schedule. KNOWN is computed from the same numbers, so drawing and answer cannot drift.
The PDF is written to a folder the caller names (a temp folder), never into git (the gate blocks .pdf).

    python -m tests.tech_golden.l3.draw OUT_DIR
"""
from __future__ import annotations

import sys
import hashlib
from pathlib import Path

L, W = 10.0, 8.0                 # outside, m
T_WALL = 0.3                     # cavity wall, m
H = 2.4                          # floor to ceiling, m
WIN = (1.2, 1.2)                 # window w x h, m
DOOR = (0.9, 2.1)                # door w x h, m
N_WIN, N_DOOR = 4, 2
SCALE = 100                      # 1:100
MM = 72 / 25.4                   # points per mm
A3 = (420 * MM, 297 * MM)


def known() -> dict:
    girth = 2 * ((L - T_WALL) + (W - T_WALL))
    gross = girth * H
    win, door = N_WIN * WIN[0] * WIN[1], N_DOOR * DOOR[0] * DOOR[1]
    return {"wall_girth_m": round(girth, 3), "ext_wall_gross_m2": round(gross, 3),
            "windows_m2": round(win, 3), "doors_m2": round(door, 3),
            "ext_wall_net_m2": round(gross - win - door, 3), "windows_nr": N_WIN, "doors_nr": N_DOOR,
            "floor_m2": round((L - 2 * T_WALL) * (W - 2 * T_WALL), 3), "roof_m2": round(L * W, 3)}


KNOWN = known()


def _p(x_m: float, y_m: float, ox: float, oy: float):
    """Metres on the building to points on the sheet, at 1:100, from an origin in mm."""
    import pymupdf
    return pymupdf.Point((ox + x_m * 1000 / SCALE) * MM, (oy + y_m * 1000 / SCALE) * MM)


def _text(page, x_mm: float, y_mm: float, s: str, size: float = 9) -> None:
    import pymupdf
    page.insert_text(pymupdf.Point(x_mm * MM, y_mm * MM), s, fontsize=size, fontname="helv")


def _title(page, title: str, number: str) -> None:
    import pymupdf
    page.draw_rect(pymupdf.Rect(290 * MM, 250 * MM, 410 * MM, 287 * MM), width=0.8)
    _text(page, 293, 258, "Project: Box house (tech golden T-L3)", 8)
    _text(page, 293, 266, f"Drawing title: {title}", 10)
    _text(page, 293, 274, f"Drawing no: {number}   Rev: A", 8)
    _text(page, 293, 282, "Scale: 1:100 @ A3. All dimensions in mm.", 8)
    for i in range(6):                              # scale bar: 0 to 5 m, 1 m = 10 mm on paper
        r = pymupdf.Rect((20 + 10 * i) * MM, 280 * MM, (30 + 10 * i) * MM, 283 * MM)
        page.draw_rect(r, width=0.5, fill=(0, 0, 0) if i % 2 == 0 else None)
    _text(page, 20, 278, "0", 7)
    _text(page, 69, 278, "5 m", 7)


def _dim(page, a, b, label: str, off_mm: float, horizontal: bool) -> None:
    import pymupdf
    d = off_mm * MM
    if horizontal:
        a2, b2 = pymupdf.Point(a.x, a.y - d), pymupdf.Point(b.x, b.y - d)
        page.draw_line(a2, b2, width=0.4)
        page.draw_line(a, a2, width=0.2)
        page.draw_line(b, b2, width=0.2)
        _text(page, (a2.x + b2.x) / 2 / MM - 5, a2.y / MM - 1.5, label, 8)
    else:
        a2, b2 = pymupdf.Point(a.x - d, a.y), pymupdf.Point(b.x - d, b.y)
        page.draw_line(a2, b2, width=0.4)
        page.draw_line(a, a2, width=0.2)
        page.draw_line(b, b2, width=0.2)
        _text(page, a2.x / MM - 12, (a2.y + b2.y) / 2 / MM, label, 8)


# openings on the plan: (wall, distance along it from its left or top end in m, kind, tag)
OPENINGS = [("south", 2.0, "W", "W1"), ("south", 6.8, "W", "W2"), ("north", 2.0, "W", "W3"), ("north", 6.8, "W", "W4"),
            ("south", 4.55, "D", "D1"), ("east", 3.55, "D", "D2")]


def plan(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    ox, oy = 60, 60
    page.draw_rect(pymupdf.Rect(_p(0, 0, ox, oy), _p(L, W, ox, oy)), width=1.4)
    page.draw_rect(pymupdf.Rect(_p(T_WALL, T_WALL, ox, oy), _p(L - T_WALL, W - T_WALL, ox, oy)), width=1.4)
    for wall, at, kind, tag in OPENINGS:
        w = WIN[0] if kind == "W" else DOOR[0]
        if wall in ("north", "south"):
            y0 = 0 if wall == "north" else W - T_WALL
            r = pymupdf.Rect(_p(at, y0, ox, oy), _p(at + w, y0 + T_WALL, ox, oy))
            tx, ty = _p(at + w / 2, y0 + (-0.6 if wall == "north" else 0.9), ox, oy)
        else:
            x0 = L - T_WALL
            r = pymupdf.Rect(_p(x0, at, ox, oy), _p(x0 + T_WALL, at + w, ox, oy))
            tx, ty = _p(x0 + 0.6, at + w / 2, ox, oy)
        page.draw_rect(r, width=0.6, fill=(1, 1, 1))
        page.draw_line(pymupdf.Point(r.x0, (r.y0 + r.y1) / 2), pymupdf.Point(r.x1, (r.y0 + r.y1) / 2), width=0.3)
        _text(page, tx / MM - 3, ty / MM, tag, 8)
    _dim(page, _p(0, 0, ox, oy), _p(L, 0, ox, oy), f"{int(L * 1000)}", 12, True)
    _dim(page, _p(0, 0, ox, oy), _p(0, W, ox, oy), f"{int(W * 1000)}", 12, False)
    _dim(page, _p(T_WALL, T_WALL, ox, oy), _p(L - T_WALL, T_WALL, ox, oy), f"{int((L - 2 * T_WALL) * 1000)}", 5, True)
    _dim(page, _p(T_WALL, T_WALL, ox, oy), _p(T_WALL, W - T_WALL, ox, oy), f"{int((W - 2 * T_WALL) * 1000)}", 5,
         False)
    c = _p(L / 2 - 1.2, W / 2, ox, oy)
    _text(page, c.x / MM, c.y / MM, "OPEN PLAN ROOM", 9)
    _text(page, 200, 40, "Notes:", 9)
    _text(page, 200, 46, "1. External walls: 300 mm cavity wall, facing brick outer leaf, 100 mm block inner leaf.", 8)
    _text(page, 200, 52, "2. Floor: 150 mm concrete ground bearing slab on insulation, sand cement screed.", 8)
    _text(page, 200, 58, "3. Windows W1-W4 and doors D1-D2: see the door and window schedule, drawing 004.", 8)
    _text(page, 200, 64, "4. Floor to ceiling 2400 mm. Ceiling: 12.5 mm plasterboard and skim.", 8)
    _title(page, "Ground floor plan", "001")


def elevations(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    views = [("South elevation", L, 30, 30, [(2.0, "W"), (4.55, "D"), (6.8, "W")]),
             ("North elevation", L, 230, 30, [(2.0, "W"), (6.8, "W")]),
             ("East elevation", W, 30, 140, [(3.55, "D")]),
             ("West elevation", W, 230, 140, [])]
    for name, length, ox, oy, ops in views:
        base = oy + 60
        page.draw_rect(pymupdf.Rect(ox * MM, (base - H * 10) * MM, (ox + length * 10) * MM, base * MM), width=1.2)
        page.draw_line(pymupdf.Point((ox - 5) * MM, base * MM), pymupdf.Point((ox + length * 10 + 5) * MM, base * MM),
                       width=0.8)
        for at, kind in ops:
            w, h = WIN if kind == "W" else DOOR
            sill = 0.9 if kind == "W" else 0.0
            page.draw_rect(pymupdf.Rect((ox + at * 10) * MM, (base - (sill + h) * 10) * MM,
                                        (ox + (at + w) * 10) * MM, (base - sill * 10) * MM), width=0.6)
        _dim(page, pymupdf.Point(ox * MM, base * MM), pymupdf.Point(ox * MM, (base - H * 10) * MM), "2400", 6, False)
        _text(page, ox, base + 8, f"{name} 1:100", 9)
        _text(page, ox, base + 13, "Facing brick. Flat roof over the walls to their outside face, eaves trim, no parapet.", 7)
    _title(page, "Elevations", "002")


def section(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    ox, gl = 60, 150
    page.draw_line(pymupdf.Point((ox - 20) * MM, gl * MM), pymupdf.Point((ox + W * 10 + 20) * MM, gl * MM), width=0.8)
    for x in (0.0, W - T_WALL):
        page.draw_rect(pymupdf.Rect((ox + x * 10) * MM, (gl - H * 10) * MM, (ox + (x + T_WALL) * 10) * MM,
                                    (gl + 10) * MM), width=1.0)
        page.draw_rect(pymupdf.Rect((ox + (x - 0.15) * 10) * MM, (gl + 10) * MM, (ox + (x + 0.45) * 10) * MM,
                                    (gl + 12.25) * MM), width=1.0, fill=(0.8, 0.8, 0.8))
    page.draw_rect(pymupdf.Rect((ox + T_WALL * 10) * MM, (gl - 1.5) * MM, (ox + (W - T_WALL) * 10) * MM, gl * MM),
                   width=0.6)
    page.draw_rect(pymupdf.Rect((ox - 1) * MM, (gl - H * 10 - 2.5) * MM, (ox + W * 10 + 1) * MM,
                                (gl - H * 10) * MM), width=0.8)
    _dim(page, pymupdf.Point((ox + T_WALL * 10) * MM, gl * MM),
         pymupdf.Point((ox + T_WALL * 10) * MM, (gl - H * 10) * MM), "2400", -8, False)
    _text(page, 200, 60, "Section A-A 1:100", 10)
    _text(page, 200, 70, "Strip foundation 600 wide x 225 deep, concrete, underside 1000 below ground level.", 8)
    _text(page, 200, 76, "Cavity wall 300: 102.5 facing brick, 97.5 cavity with insulation, 100 block.", 8)
    _text(page, 200, 82, "Ground floor: 150 concrete slab on 100 insulation on DPM, 65 sand cement screed.", 8)
    _text(page, 200, 88, "Flat roof: single ply membrane on 150 insulation on 18 plywood deck on timber joists,", 8)
    _text(page, 200, 94, "the deck over the walls to their outside face: roof 10000 x 8000 on plan, no parapet.", 8)
    _text(page, 200, 100, "Ceiling: 12.5 plasterboard and skim. Floor to ceiling 2400.", 8)
    _title(page, "Section A-A", "003")


def schedule(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    _text(page, 30, 30, "Door and window schedule", 12)
    cols = ["Ref", "Type", "Width", "Height", "Material", "Location"]
    rows = [[f"W{i}", "Window", "1200", "1200", "PVCu", wall] for i, wall in
            zip(range(1, 5), ["South", "South", "North", "North"])]
    rows += [["D1", "External door", "900", "2100", "Timber", "South"],
             ["D2", "External door", "900", "2100", "Timber", "East"]]
    for j, row in enumerate([cols] + rows):
        y = 45 + 8 * j
        for i, cell in enumerate(row):
            page.draw_rect(pymupdf.Rect((30 + 35 * i) * MM, (y - 6) * MM, (65 + 35 * i) * MM, (y + 2) * MM),
                           width=0.4)
            _text(page, 32 + 35 * i, y, cell, 9)
    _title(page, "Door and window schedule", "004")


def draw(folder: Path) -> Path:
    import pymupdf
    folder.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for sheet in (plan, elevations, section, schedule):
        sheet(doc)
    doc.set_metadata({"title": "T-L3 box house", "producer": "tests/tech_golden/l3/draw.py", "creationDate": "",
                      "modDate": ""})
    path = folder / "T-L3 drawings.pdf"
    doc.save(str(path), no_new_id=True, garbage=0)      # the same bytes every time: the stored hash checks it
    return path


def pdf_hash(folder: Path) -> str:
    return hashlib.sha256(draw(folder).read_bytes()).hexdigest()


if __name__ == "__main__":
    print(draw(Path(sys.argv[1])))
    print(KNOWN)
