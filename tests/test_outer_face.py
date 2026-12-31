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


# ---- two walls nearly in line, unlike in thickness (W1.506) -----------------------------------------------------------------------------------

def side_of(p, q, t, short=(0.0, 0.0)):
    """A wall whose outer face runs from p to q, the inside on its left; its inner face is shorter at each end by so much."""
    d = math.dist(p, q)
    ux, uy = (q[0] - p[0]) / d, (q[1] - p[1]) / d
    b = ((p[0] - uy * t + ux * short[0], p[1] + ux * t + uy * short[0]), (q[0] - uy * t - ux * short[1], q[1] + ux * t - uy * short[1]))
    return WallIn(storey="00", face_a=(p, q), face_b=b, external=True, source=SRC, basis=Basis.SCALED)


def front_of_two(last, off, back):
    """10 x 8 m outside, so 36 m round. The front's outer face is one line; its last `last` m are 0.362 thick, the rest 0.376, and end `off` m out of line, as a
    rough drawing has them. `back`: the ring is given the other way round."""
    x = 10 - last
    walls = [side_of((0, 0), (x, 0), 0.376, (0.3, 0)), side_of((x, 0), (10, off), 0.362, (0, 0.3)), side_of((10, 0), (10, 8), 0.3, (0.362, 0.3)),
             side_of((10, 8), (0, 8), 0.3, (0.3, 0.3)), side_of((0, 8), (0, 0), 0.3, (0.3, 0.376))]
    return [replace(w, face_a=w.face_a[::-1], face_b=w.face_b[::-1]) for w in walls[::-1]] if back else walls


@pytest.mark.parametrize("back", [False, True])
@pytest.mark.parametrize("last", [0.45, 0.6, 0.9, 2.0, 5.0])
@pytest.mark.parametrize("off", [0.0, 0.002, 0.004, 0.006])
def test_a_front_of_two_walls_nearly_in_line_is_as_long_as_it_is_drawn(last, off, back):
    """Before, 0.6 m and 4 mm gave 36.37 m: the two outer lines crossed 0.19 m past the house's corner, and the way round went there and back."""
    got = qty.outer_wall_areas(model_of(*front_of_two(last, off, back)), "00")
    assert got.length.number == pytest.approx(36, abs=0.02)
    of = {w.id: w.length.number for w in got.walls}
    front = [of[i] for i in (("W5", "W4") if back else ("W1", "W2"))]
    assert front == [pytest.approx(10 - last, abs=0.04), pytest.approx(last, abs=0.04)]                  # each wall its own length, too
    assert sum(of.values()) == pytest.approx(got.length.number)


def corner_at(turn, t1, t2):
    """The outer corner, 5 m on, of a wall along x and one that turns by so many degrees, left as +, the outside on the right."""
    a = math.radians(turn)
    c = (5 + 5 * math.cos(a), 5 * math.sin(a))
    loop = [((0, 0), "A"), ((5, 0), "B"), (c, "C"), ((c[0], c[1] + 40), "D"), ((0, c[1] + 40), "E")]
    return qty._outer(loop, {"A": t1, "B": t2} | dict.fromkeys("CDE", 0.3))[1]


THICK = [(0.3, 0.3), (0.376, 0.362), (0.362, 0.376), (0.3, 0.5), (0.5, 0.3), (0.1, 0.5), (0.5, 0.1)]


@pytest.mark.parametrize(("t1", "t2"), THICK)
def test_the_corner_does_not_jump_at_any_angle(t1, t2):
    """In steps of 0.05 degrees, through the 0.5 where it once did: a step in line, then a corner."""
    before = corner_at(-89.0, t1, t2)
    for n in range(-1779, 1781):
        now = corner_at(n / 20, t1, t2)
        assert max(math.dist(p, q) for p, q in zip(before, now, strict=True)) < 0.02, n / 20
        before = now


@pytest.mark.parametrize("turn", [-135, -90, -45, -30, -21, 21, 30, 45, 90, 135])
@pytest.mark.parametrize(("t1", "t2"), THICK)
def test_a_true_corner_sharp_or_blunt_is_where_the_two_outer_lines_cross(turn, t1, t2):
    a = math.radians(turn)
    x = 5 + (t2 / 2 - t1 / 2 * math.cos(a)) / math.sin(a)       # on the first wall's outer line, y = -t1 / 2
    assert [c for p in corner_at(turn, t1, t2) for c in p] == pytest.approx([x, -t1 / 2] * 2)


@pytest.mark.parametrize(("t1", "t2"), THICK)
def test_walls_in_line_have_their_step_at_the_joint(t1, t2):
    assert [c for p in corner_at(0, t1, t2) for c in p] == pytest.approx([5, -t1 / 2, 5, -t2 / 2])


@pytest.mark.parametrize(("t1", "t2"), [*THICK, (0.3, 0.30000000000000004)])
def test_walls_in_line_on_a_slant_have_it_there_too(t1, t2):
    """No rounding of the directions may throw the joint along the wall: a house turned on its page, a wall of it given in two."""
    for turned in range(1, 360, 7):
        for part in (0.1, 1 / 3, 0.7, 0.9):
            a = math.radians(turned)
            u = (math.cos(a), math.sin(a))
            p, q, r = (3.3, 7.1), (3.3 + 9.7 * part * u[0], 7.1 + 9.7 * part * u[1]), (3.3 + 9.7 * u[0], 7.1 + 9.7 * u[1])
            far = (r[0] - 30 * u[1], r[1] + 30 * u[0])
            loop = [(p, "A"), (q, "B"), (r, "C"), (far, "D")]
            one, two = qty._outer(loop, {"A": t1, "B": t2, "C": 0.3, "D": 0.3})[1]
            assert max(math.dist(x, (q[0] + u[1] * t / 2, q[1] - u[0] * t / 2)) for x, t in ((one, t1), (two, t2))) < 1e-6, (turned, part)
