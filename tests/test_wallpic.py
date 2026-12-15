"""Wall runs from a plan picture with no CAD layers (extract/wallpic.py), on a made-up 1:50 plan in paper mm."""
import pytest

from extract import wallpic as P
from extract import wallruns as WR

S = 50
k = 1000 / S              # paper mm per real metre (20)


def line(x0, y0, x1, y1, solid=True):
    return (x0, y0, x1, y1, solid)


def rect(x0, y0, x1, y1):
    return [line(x0, y0, x1, y0), line(x1, y0, x1, y1), line(x1, y1, x0, y1), line(x0, y1, x0, y0)]


def hatch_v(x0, x1, y0, y1, step=2.0, cross=False):
    """Strokes face to face across a vertical wall band (x0..x1), every `step` paper mm; crossed both ways."""
    out, y, w = [], y0, x1 - x0
    while y + w < y1:
        out.append(line(x0 + 0.05, y, x1 - 0.05, y + w - 0.1, solid=False))
        if cross:
            out.append(line(x0 + 0.05, y + w - 0.1, x1 - 0.05, y, solid=False))
        y += step
    return out


def hatch_h(y0, y1, x0, x1, step=2.0):
    out, x, w = [], x0, y1 - y0
    while x + w < x1:
        out.append(line(x, y0 + 0.05, x + w - 0.1, y1 - 0.05, solid=False))
        x += step
    return out


def plan():
    """8 x 4 m inside, 300 mm hatched external walls; a crossed-hatch 100 mm block wall at x = 3 m; a 100 mm stud
    wall at x = 6 m with board lines 12.5 mm inside both faces; a dining table (a box, not a wall)."""
    t, p = 0.3 * k, 0.1 * k
    W, H = 8 * k + 2 * t, 4 * k + 2 * t
    segs = rect(0, 0, W, H) + rect(t, t, W - t, H - t)
    segs += hatch_h(0, t, t, W - t) + hatch_h(H - t, H, t, W - t) + hatch_v(0, t, t, H - t) + hatch_v(W - t, W, t, H - t)
    xb = t + 3 * k
    segs += [line(xb - p / 2, t, xb - p / 2, H - t), line(xb + p / 2, t, xb + p / 2, H - t)]
    segs += hatch_v(xb - p / 2, xb + p / 2, t, H - t, cross=True)
    xs = t + 6 * k
    segs += [line(xs - p / 2, t, xs - p / 2, H - t), line(xs + p / 2, t, xs + p / 2, H - t)]
    b = 0.0125 * k
    segs += [line(xs - p / 2 + b, t, xs - p / 2 + b, H - t), line(xs + p / 2 - b, t, xs + p / 2 - b, H - t)]
    segs += rect(t + 1 * k, t + 1 * k, t + 1.9 * k, t + 2.8 * k)
    return segs


def runs_of(segs, words=()):
    ix = P.Index(segs, list(words))
    runs = P.bands(P.pairs(segs, ix, S, ("cross", "hatch", "board")), S)
    titles = [{"text": "Ground Floor Plan", "at": (100.0, 120.0)}]
    pl = P.plans(runs, titles, S)
    for x in pl:
        P.sides(x["runs"], S)
    return pl


def by(pl, side, kind):
    return round(sum(r["length_m"] for x in pl for r in x["runs"] if r["side"] == side and r["kind"] == kind), 2)


def test_crossed_hatch_one_way_hatch_and_board_lines_are_told_apart():
    pl = runs_of(plan())
    assert len(pl) == 1 and pl[0]["title"] == "Ground Floor Plan"
    assert 3.8 <= by(pl, "internal", "cross") <= 4.1           # the block wall, inner face to inner face
    assert 3.8 <= by(pl, "internal", "board") <= 4.1           # the stud wall
    assert by(pl, "internal", "hatch") == 0
    assert by(pl, "external", "hatch") >= 20                   # the external walls round 8 x 4 m


def test_a_box_with_nothing_drawn_between_its_lines_is_not_a_wall():
    pl = runs_of(plan())
    assert by(pl, "internal", "empty") == 0
    assert all(r["kind"] in ("cross", "hatch", "board") for x in pl for r in x["runs"])


def test_what_lies_between_the_faces_decides_the_kind():
    assert P.kind_of({"ways": {1: 6.0, 2: 6.0}, "board": 0, "inner": 0, "words": 0}) == "cross"
    assert P.kind_of({"ways": {1: 6.0, 2: 1.0}, "board": 0, "inner": 0, "words": 0}) == "hatch"
    assert P.kind_of({"ways": {}, "board": 0.9, "inner": 0, "words": 0}) == "board"
    assert P.kind_of({"ways": {}, "board": 0.1, "inner": 0, "words": 2}) == "words"
    assert P.kind_of({"ways": {}, "board": 0.0, "inner": 0, "words": 0}) == "empty"
    assert P.kind_of({"ways": {1: 9.0}, "board": 0.9, "inner": 1, "words": 0}) == "split"   # another wall inside


def test_a_sparse_hatch_still_counts():
    assert P.kind_of({"ways": {1: P.HATCH_PER_M}, "board": 0, "inner": 0, "words": 0}) == "hatch"


def test_picture_sheets_are_used_only_where_a_storey_has_no_cad_runs():
    sheets = {"P1": {"title": "GA ground floor", "storey": "gf", "room_perimeter_m": 40, "internal_wall_m": 20},
              "P2:gf": {"basis": "picture", "storey": "gf", "internal_wall_m": 30},
              "P2:ff": {"basis": "picture", "storey": "ff", "internal_wall_m": 25},
              "P3:ff": {"basis": "picture", "storey": "ff", "internal_wall_m": 12}}
    WR.pick_per_storey(sheets)
    assert not sheets["P1"].get("question")
    assert "CAD wall runs" in sheets["P2:gf"]["question"]
    assert not sheets["P2:ff"].get("question")
    assert "P2:ff is used" in sheets["P3:ff"]["question"]


# W1.60 C8 part a (tech golden L2 style, ADR 0066): the plan key read wrong from the picture. Golden bug (deep dive
# of saved runs, 15 Dec; numbers only, 2.7): 8 key rows read into 3 fills, hatch = facing brick AND a block, a
# material written over 2 lines read as 2 rows, a "Comments" row read as a fill. A two storey box drawn by code,
# 10 x 8 m inside, 1:50: key of 4 rows (brick: hatch; block A: hatch; block B: cross; stud: board), the stud row's
# words over 2 lines, a "Comments" cell under the key.
EXT, T2, BRD = 0.3, 0.1, 0.0125          # external wall, partition, board inset (m)
FF_DX = 14.0                              # the first floor plan drawn this far right of the ground floor (m)
OX, OY = 30.0, 40.0                       # paper mm of the GF inside corner


def m2p(x, y):
    return OX + x * k, OY + y * k


def ln(x0, y0, x1, y1, solid=True):
    a, b = m2p(x0, y0), m2p(x1, y1)
    return (a[0], a[1], b[0], b[1], solid)


def box_m(x0, y0, x1, y1):
    return [ln(x0, y0, x1, y0), ln(x1, y0, x1, y1), ln(x1, y1, x0, y1), ln(x0, y1, x0, y0)]


def strokes(x0, y0, x1, y1, step=0.15, back=False):
    """45 degree strokes face to face across a band (x0..x1 by y0..y1), along its longer side."""
    out = []
    if x1 - x0 >= y1 - y0:
        w, x = y1 - y0, x0
        while x + w <= x1:
            out.append(ln(x + w, y0 + 0.002, x, y1 - 0.002, False) if back else ln(x, y0 + 0.002, x + w, y1 - 0.002, False))
            x += step
    else:
        w, y = x1 - x0, y0
        while y + w <= y1:
            out.append(ln(x0 + 0.002, y + w, x1 - 0.002, y, False) if back else ln(x0 + 0.002, y, x1 - 0.002, y + w, False))
            y += step
    return out


def wall(x0, y0, x1, y1, kind):
    """A partition between (x0, y0) and (x1, y1) along x or y, centred on the line: hatch, cross or board."""
    h = T2 / 2
    if y0 == y1:
        a, b = (x0, y0 - h), (x1, y0 + h)
        faces = [ln(x0, y0 - h, x1, y0 - h), ln(x0, y0 + h, x1, y0 + h)]
        boards = [ln(x0, y0 - h + BRD, x1, y0 - h + BRD), ln(x0, y0 + h - BRD, x1, y0 + h - BRD)]
    else:
        a, b = (x0 - h, y0), (x0 + h, y1)
        faces = [ln(x0 - h, y0, x0 - h, y1), ln(x0 + h, y0, x0 + h, y1)]
        boards = [ln(x0 - h + BRD, y0, x0 - h + BRD, y1), ln(x0 + h - BRD, y0, x0 + h - BRD, y1)]
    if kind == "board":
        return faces + boards
    out = faces + strokes(*a, *b)
    return out + (strokes(*a, *b, back=True) if kind == "cross" else [])


def storey(dx, walls):
    """One plan: the brick external wall (hatch) round 10 x 8 m, and its partitions, `dx` m to the right."""
    segs = box_m(dx, 0, dx + 10, 8) + box_m(dx - EXT, -EXT, dx + 10 + EXT, 8 + EXT)
    segs += strokes(dx, -EXT, dx + 10, 0) + strokes(dx, 8, dx + 10, 8 + EXT)
    segs += strokes(dx - EXT, 0, dx, 8) + strokes(dx + 10, 0, dx + 10 + EXT, 8)
    for x0, y0, x1, y1, kind in walls:
        segs += wall(dx + x0, y0, dx + x1, y1, kind)
    return segs


def txt(t, x, y):
    px, py = m2p(x, y)
    return {"text": t, "bbox": (px, py - 1.5, px + 2.0 * len(t), py + 1.5), "dir": (1, 0)}


H = T2 / 2
GF_WALLS = [(0, 4, 10, 4, "cross"), (3, 4 + H, 3, 8, "board"), (3 + H, 6, 5, 6, "board")]
FF_WALLS = [(4, 0, 4, 4 - H, "hatch"), (0, 4, 10, 4, "board"), (7, 4 + H, 7, 6, "board")]
KEY4 = [("Facing brick outer leaf", "hatch"), ("100mm dense block type A", "hatch"),
        ("100mm aircrete block type B", "cross"), (("70 metal studs lined each side", "with 12.5 plasterboard"), "board")]


def key4_page() -> dict:
    segs = storey(0, GF_WALLS) + storey(FF_DX, FF_WALLS)
    kx, ky = 2 * FF_DX + 2.0, 0.0
    lines = [txt("KEY - Wall Types", kx, ky)]
    for i, (words, kind) in enumerate(KEY4):
        y = ky + 0.8 + i * 0.8
        x0s, x1s, ys0, ys1 = kx, kx + 0.8, y - 0.06, y + 0.06
        segs += [ln(x0s, ys0, x1s, ys0), ln(x0s, ys1, x1s, ys1)]
        if kind == "board":
            segs += [ln(x0s, ys0 + 0.02, x1s, ys0 + 0.02), ln(x0s, ys1 - 0.02, x1s, ys1 - 0.02)]
        else:
            segs += strokes(x0s, ys0, x1s, ys1, step=0.1) + (strokes(x0s, ys0, x1s, ys1, step=0.1, back=True)
                                                             if kind == "cross" else [])
        for j, w in enumerate((words,) if isinstance(words, str) else words):   # wrapped words: the next line
            lines.append(txt(w, x1s + 0.4, y + j * 0.18))
    yc = ky + 0.8 + len(KEY4) * 0.8                                            # a Comments cell: an empty box
    segs += box_m(kx, yc - 0.06, kx + 0.8, yc + 0.06)
    lines.append(txt("Comments", kx + 1.2, yc))
    lines += [txt("Ground Floor Plan", 4.0, 9.5), txt("First Floor Plan", FF_DX + 4.0, 9.5),
              txt("Scale 1:50 @ A1", 4.0, 10.0)]
    words = [((b["bbox"][0] + b["bbox"][2]) / 2, (b["bbox"][1] + b["bbox"][3]) / 2, b["text"]) for b in lines]
    return {"segs": segs, "words": words, "lines": lines}


KEY4_ROWS = {"hatch": ["Facing brick outer leaf", "100mm dense block type A"],
             "cross": ["100mm aircrete block type B"], "board": ["70 metal studs lined each side with 12.5 plasterboard"]}
KEY4_KNOWN = {("gf", "cross"): 10.0, ("gf", "board"): (8 - 4 - H) + (5 - 3 - H),
              ("ff", "hatch"): 4 - H, ("ff", "board"): 10.0 + (6 - 4 - H)}


def test_key_rows_join_a_wrapped_row_and_drop_a_comments_cell():
    rows = P.key_rows(key4_page(), S)
    got = {}
    for r in rows:
        got.setdefault(r["kind"], []).append(r["row"])
    assert got == KEY4_ROWS, rows                                # 4 rows: not 5 (wrap), not 6 (Comments)


def test_a_fill_two_key_rows_share_is_flagged_so_the_house_asks():
    sh = P.from_data(key4_page())
    assert sh["kinds_ambiguous"] == ["hatch"]
    ff = next(p for p in sh["plans"] if p["storey"] == "ff")
    hatch = next(b for b in ff["by_kind"] if b["side"] == "internal" and b["kind"] == "hatch")
    assert hatch["ambiguous"] is True and len(hatch["key_rows"]) == 2
    assert "hatch" in ff["doubt"] and "ask" in ff["doubt"]
    gf = next(p for p in sh["plans"] if p["storey"] == "gf")
    assert all(not b.get("ambiguous") for b in gf["by_kind"] if b["side"] == "internal")


@pytest.mark.parametrize("st,kind", sorted(KEY4_KNOWN))
def test_key4_internal_runs_by_kind_per_storey(st, kind):
    sh = P.from_data(key4_page())
    p = next(p for p in sh["plans"] if p["storey"] == st)
    got = sum(b["length_m"] for b in p["by_kind"] if b["side"] == "internal" and b["kind"] == kind)
    assert abs(got - KEY4_KNOWN[(st, kind)]) <= 0.1, (st, kind, got)
