"""Wall runs from a plan picture with no CAD layers (extract/wallpic.py), on a made-up 1:50 plan in paper mm."""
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
