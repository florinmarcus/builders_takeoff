"""The area of the outside walls on their outer face (W1.331). Made-up buildings drawn by code; every expected figure is worked out by
hand from the drawn outside."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, OpeningIn, Source, StoreyIn, Value, WallIn
from bim.bimmodel import quantities as qty

SRC = Source("made up", 1, "drawn by code")


def dim(x):
    return Value(x, Basis.DIMENSIONED)


def wall(p, q, t=0.3, storey="00", **more):
    """A wall on the middle line p to q, the outside on its right, its ends mitred for a corner that turns left."""
    ux, uy = ((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q))
    h, nx, ny = t / 2, uy, -ux
    a = ((p[0] - ux * h + nx * h, p[1] - uy * h + ny * h), (q[0] + ux * h + nx * h, q[1] + uy * h + ny * h))
    b = ((p[0] + ux * h - nx * h, p[1] + uy * h - ny * h), (q[0] - ux * h - nx * h, q[1] - uy * h - ny * h))
    return WallIn(storey=storey, face_a=a, face_b=b, external=True, source=SRC, basis=Basis.SCALED, **more)


def ring(points, storey="00", **more):
    """The walls of a ring; one given clockwise has each wall drawn the other way, so that the outside stays on its right."""
    pairs = [(p, points[(i + 1) % len(points)]) for i, p in enumerate(points)]
    left = sum(p[0] * q[1] - p[1] * q[0] for p, q in pairs) > 0
    return [wall(p, q, storey=storey, **more) if left else wall(q, p, storey=storey, **more) for p, q in pairs]


def model_of(*walls, storeys=(("00", 0.0, 2.7),), close=True):
    m = BimModel()
    for name, level, height in storeys:
        q = None if height is not None else m.ask("storey height not read", name, (name,)).id
        assert m.add_storey(StoreyIn(name, dim(level), dim(height) if q is None else Value(None, Basis.MISSING, q), SRC)).accepted
    for w in walls:
        r = m.add_wall(w)
        assert r.accepted, r
    if close:
        for name, *_ in storeys:
            assert m.close_storey(name).accepted
    return m


BOX = [(0, 0), (9.7, 0), (9.7, 7.7), (0, 7.7)]                      # 10 x 8 m outside


@pytest.mark.parametrize("points", [BOX, BOX[::-1], BOX[2:] + BOX[:2]])
def test_a_box_is_measured_on_its_outside_whichever_way_it_is_walked(points):
    got = qty.outer_wall_areas(model_of(*ring(points)), "00")
    assert sorted(round(w.length.number, 6) for w in got.walls) == [8, 8, 10, 10]
    assert got.length == Value(pytest.approx(36), Basis.CALCULATED)
    assert got.gross.total == Value(pytest.approx(36 * 2.7), Basis.CALCULATED) and got.gross.is_whole
    assert got.net == got.gross


def test_an_l_shape_is_longer_outside_at_five_corners_and_shorter_at_one():
    ell = [(0, 0), (9.7, 0), (9.7, 4.7), (5.7, 4.7), (5.7, 7.7), (0, 7.7)]          # 10 x 8 m less 4 x 3 m
    m = model_of(*ring(ell))
    got = qty.outer_wall_areas(m, "00")
    assert [round(w.length.number, 6) for w in got.walls] == [10, 5, 4, 3, 6, 8]
    assert got.gross.total.number == pytest.approx(36 * 2.7)


def test_the_small_return_where_a_wall_gets_thicker_goes_with_the_thicker_wall():
    walls = [wall((0, 0), (4, 0)), wall((4, 0), (9.7, 0), 0.5), *ring(BOX)[1:]]
    m = model_of(*walls)
    got = qty.outer_wall_areas(m, "00")
    assert got.walls[0].length.number == pytest.approx(4.15)
    assert got.walls[1].length.number == pytest.approx(5.85 + 0.1)
    assert got.length.number == pytest.approx(qty.outer_girth(m, "00").number)


def test_each_wall_goes_from_its_foot_to_where_it_stops():
    # a lower wall at the back (its own height), and a front that stands 0.15 m below the floor
    walls = ring(BOX)
    walls[0] = wall(BOX[0], BOX[1], foot_below=dim(0.15))
    walls[2] = wall(BOX[2], BOX[3], height=dim(2.4))
    got = qty.outer_wall_areas(model_of(*walls), "00")
    assert [w.height.number for w in got.walls] == pytest.approx([2.85, 2.7, 2.4, 2.7])
    assert got.gross.total.number == pytest.approx(10 * 2.85 + 10 * 2.4 + 16 * 2.7)


def test_two_storeys_meet_with_nothing_missing_or_twice():
    m = model_of(*ring(BOX), *ring(BOX, storey="01"), storeys=(("00", 0.0, 2.8), ("01", 2.8, 2.5)))
    assert sum(qty.outer_wall_areas(m, s).gross.total.number for s in ("00", "01")) == pytest.approx(36 * 5.3)


def test_a_top_nobody_read_is_a_question_never_a_usual_height():
    m = model_of(*ring(BOX), storeys=(("00", 0.0, None),))
    got = qty.outer_wall_areas(m, "00")
    assert got.gross.total == Value(None, Basis.MISSING, "Q1") and got.gross.covered == ()
    assert [(x.id, x.question) for x in got.gross.left_out] == [(f"W{i}", "Q1") for i in range(1, 5)]
    assert got.length.number == pytest.approx(36)                  # the length needs no height
    # one wall whose height is printed counts; the total says it is not whole
    walls = ring(BOX)
    walls[1] = wall(BOX[1], BOX[2], height=dim(2.4))
    got = qty.outer_wall_areas(model_of(*walls, storeys=(("00", 0.0, None),)), "00")
    assert got.gross.total.number == pytest.approx(8 * 2.4) and got.gross.covered == ("W2",) and not got.gross.is_whole


def test_a_gable_is_left_out_with_its_length_and_place():
    walls = ring(BOX)
    walls[1] = wall(BOX[1], BOX[2], height=dim(5.4), spans="gable")
    got = qty.outer_wall_areas(model_of(*walls), "00")
    assert [(x.id, x.why) for x in got.gross.left_out] == [("W2", "a gable: no rectangle; 8.00 m of wall under it")]
    assert got.gross.total.number == pytest.approx(28 * 2.7)
    assert [c for p in sorted(got.walls[1].face) for c in p] == pytest.approx([9.85, -0.15, 9.85, 7.85])


def opening(wid, offset, width, height, sill=0.0, kind="window"):
    return OpeningIn(wall=wid, kind=kind, offset=dim(offset), sill=dim(sill), width=width, height=dim(height), source=SRC)


def test_openings_held_come_off_the_outer_face():
    m = model_of(*ring(BOX), close=False)
    # a window, and a sliding door as long as the outer face: 8 m, from 0.15 m before the middle line's end
    assert m.add_opening(opening("W1", 2, dim(1.2), 1.0, 0.9)).accepted
    assert m.add_opening(opening("W2", -0.15, dim(8), 2.1, kind="door")).accepted
    assert m.close_storey("00").accepted
    got = qty.outer_wall_areas(m, "00")
    assert [w.deducted.number for w in got.walls] == pytest.approx([1.2, 16.8, 0, 0])
    assert got.net.total.number == pytest.approx(36 * 2.7 - 1.2 - 16.8) and got.net.is_whole


def test_an_opening_of_no_known_size_leaves_its_wall_out_of_the_net_only():
    m = model_of(*ring(BOX), close=False)
    q = m.ask("window size not read", "00", ("K1",)).id
    assert m.add_opening(opening("W1", 2, Value(None, Basis.MISSING, q), 1.0, 0.9)).accepted
    assert m.close_storey("00").accepted
    got = qty.outer_wall_areas(m, "00")
    assert got.gross.is_whole and got.net.total.number == pytest.approx(26 * 2.7)
    assert [(x.id, x.why, x.question) for x in got.net.left_out] == [("W1", "an opening with no size", q)]


def test_a_doubt_on_a_wall_goes_into_the_total():
    m = BimModel()
    m.add_storey(StoreyIn("00", dim(0.0), dim(2.7), SRC))
    q = m.ask("a wall nobody drew", "00", ("G1",)).id
    walls = ring(BOX)
    walls[0] = WallIn("00", walls[0].face_a, walls[0].face_b, True, SRC, Basis.ASSUMED, question=q)
    assert all(m.add_wall(w).accepted for w in walls) and m.close_storey("00").accepted
    got = qty.outer_wall_areas(m, "00")
    assert got.gross.total == Value(pytest.approx(36 * 2.7), Basis.ASSUMED, q)


def test_an_open_floor_has_no_outside():
    with pytest.raises(KeyError):
        qty.outer_wall_areas(model_of(*ring(BOX), close=False), "00")


@pytest.mark.parametrize("spans", ["storey", "gable"])
def test_a_wall_whose_thickness_nobody_read_leaves_itself_and_the_walls_beside_it_out(spans):
    # both its neighbours end at its outer face, and nobody knows where that is; the wall across the house is sure
    m = BimModel()
    m.add_storey(StoreyIn("00", dim(0.0), dim(2.7), SRC))
    q = m.ask("thickness not read", "00", ("front",)).id
    walls = ring(BOX)
    walls[0] = replace(walls[0], thickness=Value(None, Basis.MISSING, q), **({"spans": "gable", "height": dim(5.0)} if spans == "gable" else {}))
    ids = []
    for w in walls:
        r = m.add_wall(w)
        assert r.accepted, r
        ids.append(r.id)
    assert m.close_storey("00").accepted
    got = qty.outer_wall_areas(m, "00")
    assert got.length == qty.outer_girth(m, "00") == Value(None, Basis.MISSING, q)
    assert got.gross.covered == (ids[2],) and got.gross.total == Value(pytest.approx(10 * 2.7), Basis.CALCULATED)
    left = {x.id: x for x in got.gross.left_out}
    assert set(left) == {ids[0], ids[1], ids[3]}
    assert left[ids[1]].why == left[ids[3]].why == "its thickness, or that of a wall beside it, is not read" and left[ids[1]].question == q
    assert "m of wall" not in left[ids[0]].why


@pytest.mark.parametrize("only", [(), ("W1", "W2", "W3")])
def test_the_outside_area_takes_the_height_it_is_given_and_names_a_gable(only):
    """W1.440: never the wall's own height, 2.7 or 5.4 m here. On the outer face 10, 8, 10, 8 m; `only` some walls: along the middle, 9.7 and 7.7 m."""
    walls = ring(BOX)
    walls[1] = wall(BOX[1], BOX[2], height=dim(5.4), spans="gable")
    up = (qty.UpTo((10.0, 9.4), dim(3.0)),)
    unknown = (qty.UpTo((8.0, 7.4), dim(3.0)), qty.UpTo((2.0, 2.0), dim(2.5)), qty.UpTo((0.0, 0.0), Value(None, Basis.MISSING)))
    got, area = qty.outside_area(model_of(*walls), "00", {"W1": up, "W2": up, "W3": unknown}, only)
    long = 9.7 if only else 10
    assert area.total == Value(pytest.approx(2 * long * 3.0 - 2.0 * 0.5), Basis.CALCULATED) and area.covered == ("W1", "W3")
    assert [(x.id, x.why) for x in area.left_out] == [("W2", "a gable: no rectangle"), *([] if only else [("W4", "no height is known")])] and len(got) == (3 if only else 4)


def test_a_stretch_with_no_height_is_left_out_by_name_and_the_rest_counts():
    up = (qty.UpTo((7.0, 6.4), dim(3.0)), qty.UpTo((3.0, 3.0), Value(None, Basis.MISSING)))
    area = qty.outside_area(model_of(*ring(BOX)), "00", {"W1": up})[1]
    assert area.total.number == pytest.approx(21.0) and ("W1", "no height is known for a stretch of it") in [(x.id, x.why) for x in area.left_out] and not area.is_whole
