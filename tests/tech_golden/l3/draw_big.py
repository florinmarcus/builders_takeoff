"""Technical golden set, level 3: the bigger house T-L3B drawn by code as a vector PDF (tech-golden.md, L3B).

The box house (draw.py) has one storey and no external works, so it never met the groups rung 6 tripped on: internal
walls (2.7), paving (8.2), drainage and mains (8.6, 8.7), and a whole group the drawings do not dimension. T-L3B:
two storeys, 10 x 8 m outside, 300 mm cavity walls 5400 high, 8 windows, 2 doors, a timber first floor and stair,
one block wall (ground) and one stud partition (first), a flat roof, strip foundations; a site plan at 1:100 with a
dimensioned patio, a foul drain and a water main with printed lengths; and a landscape sketch NOT TO SCALE with a
boundary fence and no figure: the whole fence group must be questions, and the draft must still be written.

KNOWN is computed from the same numbers as the drawing. The PDF goes to a folder the caller names, never into git.

    python -m tests.tech_golden.l3.draw_big OUT_DIR
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from tests.tech_golden.l3.draw import A3, MM, _dim, _text

L, W = 10.0, 8.0                 # outside, m
T_WALL = 0.3                     # cavity wall, m
H_WALL = 5.4                     # ground to the top of the walls (roof deck), m
H_STOREY = 2.4                   # floor to ceiling, each storey, m
WIN = (1.2, 1.2)
DOOR = (0.9, 2.1)
N_WIN, N_DOOR = 8, 2             # 4 a storey; 2 doors on the ground floor
X_PART = 5.0                     # the internal wall on each storey: across the house at 5 m from the west face
PATIO = (6.0, 3.0)               # stone slab patio on the south side, m
DRAIN_M, CHAMBERS = 12.0, 2      # foul drain run printed on the site plan, inspection chambers
WATER_M = 15.0                   # water main printed on the site plan
SCALE = 100


def known() -> dict:
    girth = 2 * ((L - T_WALL) + (W - T_WALL))
    gross = girth * H_WALL
    win, door = N_WIN * WIN[0] * WIN[1], N_DOOR * DOOR[0] * DOOR[1]
    inside = (L - 2 * T_WALL) * (W - 2 * T_WALL)
    part = (W - 2 * T_WALL) * H_STOREY
    return {"wall_girth_m": round(girth, 3), "ext_wall_net_m2": round(gross - win - door, 3),
            "windows_m2": round(win, 3), "windows_nr": N_WIN, "doors_nr": N_DOOR,
            "floor_m2": round(inside, 3), "upper_floor_m2": round(inside, 3), "roof_m2": round(L * W, 3),
            "int_block_m2": round(part, 3), "int_stud_m2": round(part, 3), "stair_nr": 1,
            "patio_m2": round(PATIO[0] * PATIO[1], 3), "drain_m": DRAIN_M, "chambers_nr": CHAMBERS,
            "water_main_m": WATER_M}


KNOWN = known()
ASKED = ("fence.", "bnd_wall.")  # on the sketch with no scale and no figure: questions, never a quantity


def _p(x_m: float, y_m: float, ox: float, oy: float):
    import pymupdf
    return pymupdf.Point((ox + x_m * 1000 / SCALE) * MM, (oy + y_m * 1000 / SCALE) * MM)


def _title(page, title: str, number: str, scale: str = "1:100 @ A3") -> None:
    import pymupdf
    page.draw_rect(pymupdf.Rect(290 * MM, 250 * MM, 410 * MM, 287 * MM), width=0.8)
    _text(page, 293, 258, "Project: Two storey house (tech golden T-L3B)", 8)
    _text(page, 293, 266, f"Drawing title: {title}", 10)
    _text(page, 293, 274, f"Drawing no: {number}   Rev: A", 8)
    _text(page, 293, 282, f"Scale: {scale}. All dimensions in mm.", 8)
    if scale.startswith("1:"):
        for i in range(6):
            r = pymupdf.Rect((20 + 10 * i) * MM, 280 * MM, (30 + 10 * i) * MM, 283 * MM)
            page.draw_rect(r, width=0.5, fill=(0, 0, 0) if i % 2 == 0 else None)
        _text(page, 20, 278, "0", 7)
        _text(page, 69, 278, "5 m", 7)


# per storey: (wall, distance along it from its left or top end in m, kind, tag)
OPENINGS = {"ground": [("south", 1.5, "W", "W1"), ("south", 7.3, "W", "W2"), ("north", 1.5, "W", "W3"),
                       ("north", 7.3, "W", "W4"), ("south", 4.55, "D", "D1"), ("east", 3.55, "D", "D2")],
            "first": [("south", 1.5, "W", "W5"), ("south", 7.3, "W", "W6"), ("north", 1.5, "W", "W7"),
                      ("north", 7.3, "W", "W8")]}


def _floor_plan(doc, storey: str, number: str, part_note: str, rooms: tuple[str, str], notes: list[str]) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    ox, oy = 60, 60
    page.draw_rect(pymupdf.Rect(_p(0, 0, ox, oy), _p(L, W, ox, oy)), width=1.4)
    page.draw_rect(pymupdf.Rect(_p(T_WALL, T_WALL, ox, oy), _p(L - T_WALL, W - T_WALL, ox, oy)), width=1.4)
    page.draw_rect(pymupdf.Rect(_p(X_PART, T_WALL, ox, oy), _p(X_PART + 0.1, W - T_WALL, ox, oy)), width=0.8,
                   fill=(0.85, 0.85, 0.85))
    for wall, at, kind, tag in OPENINGS[storey]:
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
        _text(page, tx / MM - 3, ty / MM, tag, 8)
    _dim(page, _p(0, 0, ox, oy), _p(L, 0, ox, oy), f"{int(L * 1000)}", 12, True)
    _dim(page, _p(0, 0, ox, oy), _p(0, W, ox, oy), f"{int(W * 1000)}", 12, False)
    _dim(page, _p(T_WALL, T_WALL, ox, oy), _p(L - T_WALL, T_WALL, ox, oy), f"{int((L - 2 * T_WALL) * 1000)}", 5, True)
    _dim(page, _p(T_WALL, T_WALL, ox, oy), _p(T_WALL, W - T_WALL, ox, oy), f"{int((W - 2 * T_WALL) * 1000)}", 5,
         False)
    _dim(page, _p(X_PART + 0.1, T_WALL, ox, oy), _p(X_PART + 0.1, W - T_WALL, ox, oy),
         f"{int((W - 2 * T_WALL) * 1000)}", -8, False)
    _dim(page, _p(0, W, ox, oy), _p(X_PART, W, ox, oy), f"{int(X_PART * 1000)}", -10, True)
    nb = _p(X_PART + 0.4, W / 2 + 1.5, ox, oy)
    _text(page, nb.x / MM, nb.y / MM, part_note, 7)
    a, b = _p(1.5, W / 2, ox, oy), _p(6.5, W / 2 - 1.5, ox, oy)
    _text(page, a.x / MM, a.y / MM, rooms[0], 9)
    _text(page, b.x / MM, b.y / MM, rooms[1], 9)
    stair = pymupdf.Rect(_p(6.0, 4.5, ox, oy), _p(7.0, 7.4, ox, oy))
    page.draw_rect(stair, width=0.6)
    for i in range(1, 12):
        y = stair.y0 + (stair.y1 - stair.y0) * i / 12
        page.draw_line(pymupdf.Point(stair.x0, y), pymupdf.Point(stair.x1, y), width=0.2)
    _text(page, stair.x0 / MM, stair.y0 / MM - 2, "STAIR", 7)
    _text(page, 200, 40, "Notes:", 9)
    for i, n in enumerate(notes):
        _text(page, 200, 46 + 6 * i, n, 8)
    _title(page, f"{storey.capitalize()} floor plan", number)


def plans(doc) -> None:
    common = ["1. External walls: 300 mm cavity wall, facing brick outer leaf, 100 mm block inner leaf, 5400 high.",
              "2. Windows W1-W8 and doors D1-D2: see the door and window schedule, drawing 005.",
              "3. Floor to ceiling 2400 mm on each floor.",
              "4. Stair: one straight flight timber stair, ground to first floor."]
    _floor_plan(doc, "ground", "001", "100 BLOCK WALL", ("LIVING", "KITCHEN"),
                common + ["5. Internal wall: 100 mm blockwork, full storey height 2400, floor to ceiling.",
                          "6. Ground floor: 150 mm concrete ground bearing slab on insulation, sand cement screed."])
    _floor_plan(doc, "first", "002", "STUD PARTITION", ("BEDROOM 1", "BEDROOM 2"),
                common + ["5. Internal wall: 100 mm timber stud partition, plasterboard both sides, 2400 high.",
                          "6. First floor: 22 mm chipboard on 220 x 47 softwood joists at 400 centres."])


def elevations(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    views = [("South elevation", L, 30, 20, [(1.5, "W", 0.9), (7.3, "W", 0.9), (1.5, "W", 3.6), (7.3, "W", 3.6),
                                             (4.55, "D", 0.0)]),
             ("North elevation", L, 230, 20, [(1.5, "W", 0.9), (7.3, "W", 0.9), (1.5, "W", 3.6), (7.3, "W", 3.6)]),
             ("East elevation", W, 30, 140, [(3.55, "D", 0.0)]),
             ("West elevation", W, 230, 140, [])]
    for name, length, ox, oy, ops in views:
        base = oy + 70
        page.draw_rect(pymupdf.Rect(ox * MM, (base - H_WALL * 10) * MM, (ox + length * 10) * MM, base * MM),
                       width=1.2)
        page.draw_line(pymupdf.Point((ox - 5) * MM, base * MM), pymupdf.Point((ox + length * 10 + 5) * MM, base * MM),
                       width=0.8)
        for at, kind, sill in ops:
            w, h = WIN if kind == "W" else DOOR
            page.draw_rect(pymupdf.Rect((ox + at * 10) * MM, (base - (sill + h) * 10) * MM,
                                        (ox + (at + w) * 10) * MM, (base - sill * 10) * MM), width=0.6)
        _dim(page, pymupdf.Point(ox * MM, base * MM), pymupdf.Point(ox * MM, (base - H_WALL * 10) * MM),
             f"{int(H_WALL * 1000)}", 6, False)
        _text(page, ox, base + 8, f"{name} 1:100", 9)
        _text(page, ox, base + 13, "Facing brick, 5400 from ground to the top of the wall. Flat roof over the walls "
                                   "to their outside face, no parapet.", 7)
    _title(page, "Elevations", "003")


def section(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    ox, gl = 60, 150
    page.draw_line(pymupdf.Point((ox - 20) * MM, gl * MM), pymupdf.Point((ox + W * 10 + 20) * MM, gl * MM), width=0.8)
    for x in (0.0, W - T_WALL):
        page.draw_rect(pymupdf.Rect((ox + x * 10) * MM, (gl - H_WALL * 10) * MM, (ox + (x + T_WALL) * 10) * MM,
                                    (gl + 10) * MM), width=1.0)
        page.draw_rect(pymupdf.Rect((ox + (x - 0.15) * 10) * MM, (gl + 10) * MM, (ox + (x + 0.45) * 10) * MM,
                                    (gl + 12.25) * MM), width=1.0, fill=(0.8, 0.8, 0.8))
    page.draw_rect(pymupdf.Rect((ox + T_WALL * 10) * MM, (gl - 27) * MM, (ox + (W - T_WALL) * 10) * MM,
                                (gl - 24) * MM), width=0.6)
    page.draw_rect(pymupdf.Rect((ox - 1) * MM, (gl - H_WALL * 10 - 2.5) * MM, (ox + W * 10 + 1) * MM,
                                (gl - H_WALL * 10) * MM), width=0.8)
    _dim(page, pymupdf.Point((ox + T_WALL * 10) * MM, gl * MM),
         pymupdf.Point((ox + T_WALL * 10) * MM, (gl - 24) * MM), "2400", -8, False)
    _dim(page, pymupdf.Point((ox + W * 10) * MM, gl * MM),
         pymupdf.Point((ox + W * 10) * MM, (gl - H_WALL * 10) * MM), f"{int(H_WALL * 1000)}", -14, False)
    _text(page, 200, 50, "Section A-A 1:100", 10)
    for i, n in enumerate([
            "Strip foundation 600 wide x 225 deep, concrete, underside 1000 below ground level, under the external",
            "walls only: the internal walls stand on the ground floor slab, no foundation of their own.",
            "Cavity wall 300: 102.5 facing brick, 97.5 cavity with insulation, 100 block. 5400 high.",
            "Ground floor: 150 concrete slab on 100 insulation on DPM, 65 sand cement screed.",
            "First floor: 22 chipboard on 220 x 47 softwood joists at 400 centres, 9400 x 7400 inside the walls.",
            "Flat roof: single ply membrane on 150 insulation on 18 plywood deck on timber joists,",
            "the deck over the walls to their outside face: roof 10000 x 8000 on plan, no parapet.",
            "Ceilings: 12.5 plasterboard and skim. Floor to ceiling 2400 on each floor."]):
        _text(page, 200, 60 + 6 * i, n, 8)
    _title(page, "Section A-A", "004")


def schedule(doc) -> None:
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    _text(page, 30, 30, "Door and window schedule", 12)
    cols = ["Ref", "Type", "Width", "Height", "Material", "Location"]
    walls = ["South", "South", "North", "North"]
    rows = [[f"W{i}", "Window", "1200", "1200", "PVCu", f"{walls[(i - 1) % 4]}, {'ground' if i <= 4 else 'first'}"]
            for i in range(1, 9)]
    rows += [["D1", "External door", "900", "2100", "Timber", "South, ground"],
             ["D2", "External door", "900", "2100", "Timber", "East, ground"]]
    for j, row in enumerate([cols] + rows):
        y = 45 + 8 * j
        for i, cell in enumerate(row):
            page.draw_rect(pymupdf.Rect((30 + 35 * i) * MM, (y - 6) * MM, (65 + 35 * i) * MM, (y + 2) * MM),
                           width=0.4)
            _text(page, 32 + 35 * i, y, cell, 9)
    _title(page, "Door and window schedule", "005")


def site(doc) -> None:
    """The site plan at 1:100: the house outline, the patio dimensioned, the drain and the water main with lengths."""
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    ox, oy = 150, 60
    page.draw_rect(pymupdf.Rect(_p(0, 0, ox, oy), _p(L, W, ox, oy)), width=1.4, fill=(0.9, 0.9, 0.9))
    c = _p(L / 2 - 1.0, W / 2, ox, oy)
    _text(page, c.x / MM, c.y / MM, "HOUSE", 9)
    px0 = (L - PATIO[0]) / 2
    patio = pymupdf.Rect(_p(px0, W, ox, oy), _p(px0 + PATIO[0], W + PATIO[1], ox, oy))
    page.draw_rect(patio, width=0.8)
    _text(page, patio.x0 / MM + 5, (patio.y0 + patio.y1) / 2 / MM, "PATIO: natural stone slabs on sand bed", 7)
    _dim(page, _p(px0, W + PATIO[1], ox, oy), _p(px0 + PATIO[0], W + PATIO[1], ox, oy), f"{int(PATIO[0] * 1000)}",
         -6, True)
    _dim(page, _p(px0 + PATIO[0], W, ox, oy), _p(px0 + PATIO[0], W + PATIO[1], ox, oy), f"{int(PATIO[1] * 1000)}",
         -6, False)
    a, b = _p(-0.5, 2.0, ox, oy), _p(-0.5 - DRAIN_M, 2.0, ox, oy)       # west: the foul drain to the sewer
    page.draw_line(a, b, width=0.8, dashes="[4 2] 0")
    for pt in (a, b):
        page.draw_rect(pymupdf.Rect(pt.x - 2 * MM, pt.y - 2 * MM, pt.x + 2 * MM, pt.y + 2 * MM), width=0.6)
    _text(page, b.x / MM + 2, b.y / MM - 4, f"100 uPVC foul drain, {int(DRAIN_M * 1000)} long, "
                                            f"between {CHAMBERS} inspection chambers IC1 and IC2", 7)
    _text(page, a.x / MM - 6, a.y / MM + 6, "IC1", 7)
    _text(page, b.x / MM - 2, b.y / MM + 6, "IC2", 7)
    w0, w1 = _p(L + 0.5, 6.0, ox, oy), _p(L + 0.5 + WATER_M, 6.0, ox, oy)  # east: the water main to the road
    page.draw_line(w0, w1, width=0.8, dashes="[1 1] 0")
    _text(page, w0.x / MM + 2, w0.y / MM - 3, f"25 MDPE water main in 750 deep trench, {int(WATER_M * 1000)} long, "
                                              "house to the boundary stop tap", 7)
    _text(page, 30, 20, "Site plan 1:100. Lengths of drains and mains as printed.", 10)
    _title(page, "Site plan", "006")


def landscape(doc) -> None:
    """A sketch NOT TO SCALE: the boundary fence, no figure, no scale bar. Its group all questions, no quantity."""
    import pymupdf
    page = doc.new_page(width=A3[0], height=A3[1])
    pts = [(40, 40), (250, 40), (250, 200), (40, 200)]
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        page.draw_line(pymupdf.Point(a[0] * MM, a[1] * MM), pymupdf.Point(b[0] * MM, b[1] * MM), width=1.0,
                       dashes="[6 2] 0")
    page.draw_rect(pymupdf.Rect(110 * MM, 90 * MM, 180 * MM, 150 * MM), width=1.0, fill=(0.9, 0.9, 0.9))
    _text(page, 135, 122, "HOUSE", 9)
    _text(page, 120, 37, "boundary fence", 8)
    _text(page, 270, 50, "Landscape sketch. NOT TO SCALE.", 10)
    _text(page, 270, 58, "Boundary: timber close board fence on concrete posts,", 8)
    _text(page, 270, 64, "with concrete gravel boards, all round the plot.", 8)
    _text(page, 270, 70, "Fence lengths to be confirmed on site.", 8)
    _title(page, "Landscape sketch", "007", scale="NOT TO SCALE")


def draw(folder: Path) -> Path:
    import pymupdf
    folder.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for sheet in (plans, elevations, section, schedule, site, landscape):
        sheet(doc)
    doc.set_metadata({"title": "T-L3B two storey house", "producer": "tests/tech_golden/l3/draw_big.py",
                      "creationDate": "", "modDate": ""})
    path = folder / "T-L3B drawings.pdf"
    doc.save(str(path), no_new_id=True, garbage=0)
    return path


def pdf_hash(folder: Path) -> str:
    return hashlib.sha256(draw(folder).read_bytes()).hexdigest()


if __name__ == "__main__":
    print(draw(Path(sys.argv[1])))
    print(KNOWN)
