"""The ring of the outside walls by their bodies (W1.505, design: architecture/design/bim-model-inside.md, "A ring by the walls' bodies"). Every plan is drawn here, in invented metres."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel import quantities as qty
from bim.bimmodel.body_ring import by_side

SRC = Source("drawn", 1, "drawn by the test")


def across(x0, x1, y0, y1):
    return ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))


def upright(y0, y1, x0, x1):
    return ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))


# a house 10 x 8 m over all, walls 0.3 m: at each corner one wall stops at the other's side, so no two middle lines end together
SOUTH, NORTH = across(0, 10, 0, 0.3), across(0, 10, 7.7, 8)
WEST, EAST = upright(0.3, 7.7, 0, 0.3), upright(0.3, 7.7, 9.7, 10)
BOX = (SOUTH, EAST, NORTH, WEST)


def model(outside, inside=()):
    m = BimModel()
    m.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), Value(2.5, Basis.DIMENSIONED), SRC))
    for walls, external in ((outside, True), (inside, False)):
        for a, b in walls:
            r = m.add_wall(WallIn(storey="00", face_a=a, face_b=b, external=external, status="existing", basis=Basis.SCALED, source=SRC,
                                  height=None if external else Value(2.4, Basis.DIMENSIONED)))
            assert r.accepted, r
    return m


def closed(m):
    assert m.close_storey("00").rule == "walls-close"         # today's check, as before
    q = m.ask("Do they go round?", "00", ("00",)).id
    r = m.close_storey("00", by_bodies=q)
    assert r.accepted, r
    return m


def outer(m):
    v = qty.outer_girth(m, "00")
    assert v.basis is Basis.ASSUMED
    return v.number


def test_walls_that_touch_all_round_shut_the_house_under_a_question():
    m = closed(model(BOX))
    assert outer(m) == pytest.approx(36, abs=0.003) and qty.centre_line(m, "00").number == pytest.approx(34.8, abs=0.003)
    areas = qty.outer_wall_areas(m, "00")
    assert sum(w.length.number for w in areas.walls) == pytest.approx(36, abs=0.003) and areas.gross.total.number == pytest.approx(90, abs=0.01)
    assert areas.gross.total.basis is Basis.ASSUMED


def places(m):
    return {(round(x, 2), round(y, 2)) for x, y in m.body_ring("00")[0].joins}


def test_each_join_that_only_the_bodies_make_has_its_place():
    """All four corners of the box; and in one whose walls meet end to end but at a step half way along the south side, that step alone."""
    assert places(closed(model(BOX))) == {(0.0, 0.3), (10.0, 0.3), (10.0, 7.7), (0.0, 7.7)}
    west, east = upright(0.15, 7.85, 0, 0.3), upright(0.05, 7.85, 9.7, 10)
    m = closed(model((across(0.15, 5, 0, 0.3), across(5, 9.85, -0.1, 0.2), east, across(0.15, 9.85, 7.7, 8), west)))
    assert places(m) == {(5.0, 0.0)}


def test_no_question_no_ring():
    m = model(BOX)
    before = m.snapshot()
    assert m.close_storey("00", by_bodies="Q9").rule == "basis-unanswered"
    assert m.snapshot() == before and not m.is_closed("00")


def test_a_ring_that_meets_end_to_end_is_measured_as_ever():
    s, e = across(0.15, 9.85, 0, 0.3), upright(0.15, 7.85, 9.7, 10)
    n, w = across(0.15, 9.85, 7.7, 8), upright(0.15, 7.85, 0, 0.3)
    m = model((s, e, n, w))
    q = m.ask("x", "00", ("00",)).id
    assert m.close_storey("00", by_bodies=q).accepted and m.body_ring("00") is None
    assert qty.outer_girth(m, "00").basis is not Basis.ASSUMED and qty.outer_girth(m, "00").number == pytest.approx(36, abs=0.003)


def test_a_real_step_of_both_faces_is_measured_as_drawn():
    """The south wall steps out by 0.1 m half way: the two pieces touch over 0.2 m, and the step is in the length twice, once for the step and none for the rest."""
    m = closed(model((across(0, 5, 0, 0.3), across(5, 10, -0.1, 0.2), upright(0.2, 7.7, 9.7, 10), NORTH, WEST)))
    assert outer(m) == pytest.approx(36.2, abs=0.003)


def test_a_wall_that_gets_thicker_steps_too():
    m = closed(model((across(0, 5, 0, 0.3), across(5, 10, -0.1, 0.3), upright(0.3, 7.7, 9.7, 10), NORTH, WEST)))
    assert outer(m) == pytest.approx(36.2, abs=0.003)


def test_an_inside_wall_that_stands_in_the_corner_joins_two_that_stop_at_it():
    """The south wall stops 0.02 m short of the west wall, at an inside wall that fills the corner: the south wall runs on to the west wall."""
    short = across(0.32, 10, 0, 0.3)
    west = upright(0, 7.7, 0, 0.3)
    assert model((short, EAST, NORTH, west)).ring_by_bodies("00") == "they shut no space"
    m = closed(model((short, EAST, NORTH, west), [(((0.3, 0.3), (3.3, 3.3)), ((0.37, 0.23), (3.37, 3.23)))]))
    assert outer(m) == pytest.approx(36, abs=0.003)


def ell(*inside):
    """A house 10 x 8 m with a corner of 4 x 3 m cut out. At the inner corner two outside walls stop at an inside wall, and neither has the other straight ahead."""
    return model((across(0, 10, 0, 0.3), upright(0.3, 4.7, 9.7, 10), across(6, 10, 4.7, 5), upright(5, 7.7, 5.7, 6), across(0, 6, 7.7, 8), upright(0.3, 7.7, 0, 0.3)), inside)


def test_a_piece_of_an_inside_wall_stands_in_where_two_stop_at_it_in_their_corner():
    """The case of the second review of W1.398: round it is 10 + 8 twice, 36 m, as for the whole box."""
    m = closed(ell(upright(0.3, 5, 5.7, 6)))
    ring, _ = m.body_ring("00")
    assert outer(m) == pytest.approx(36, abs=0.003) and ring.corners == ("W7",)
    assert sum(by_side(ring.inner).values()) == pytest.approx(ring.inside, abs=1e-6)          # what shows of W7 inside is a part of a side too
    assert "W7" not in {i for _, i in m.loop("00")} | {e.id for e in ring.edges} | {w.id for w in qty.outer_wall_areas(m, "00").walls}


def test_without_that_piece_the_same_house_stays_open():
    assert ell().ring_by_bodies("00") == "W3 and W4 touch at a point only"


@pytest.mark.parametrize("wide", [0.1, 0.3])
def test_an_inside_wall_in_a_gap_where_an_outside_wall_is_missing_keeps_it_open(wide):
    m = model((across(0, 5, 0, 0.3), across(5 + wide, 10, 0, 0.3), EAST, NORTH, WEST), [upright(0, 7.7, 5, 5 + wide)])
    assert isinstance(m.ring_by_bodies("00"), str)


def test_a_porch_open_at_its_front_stays_open():
    """Two outside walls stand out from the house with nothing between their far ends."""
    assert "stands out of the ring" in model((*BOX, upright(-2, 0, 3, 3.2), upright(-2, 0, 5.8, 6))).ring_by_bodies("00")


def test_a_step_of_one_face_at_a_window_is_no_gap():
    """The south wall is thinner under a window, 5 to 7 m, flush inside: three pieces that touch, and the way round goes in and out of the niche."""
    m = closed(model((across(0, 5, 0, 0.3), across(5, 7, 0.1, 0.3), across(7, 10, 0, 0.3), EAST, NORTH, WEST)))
    assert outer(m) == pytest.approx(36.2, abs=0.003)


def spine(far=4):
    """The south wall in two pieces, and between them a wall called outside that shows 0.3 m on the way round and runs on into the house to y = `far`."""
    return model((across(0, 5, 0, 0.3), across(5.3, 10, 0, 0.3), EAST, NORTH, WEST, upright(0, far, 5, 5.3)))


def test_an_outside_wall_that_runs_on_into_the_house_is_named_with_how_far():
    m = closed(spine())
    (wall, far), = m.body_ring("00")[0].runs_in
    assert outer(m) == pytest.approx(36, abs=0.003) and (wall, round(far, 2)) == ("W6", 3.7) and qty.centre_line(m, "00").number == pytest.approx(34.8, abs=0.01)
    assert closed(model(BOX)).body_ring("00")[0].runs_in == ()


def test_a_gap_stays_open():
    for gap in (0.02, 0.2, 2.0):
        m = model((across(0, 5, 0, 0.3), across(5 + gap, 10, 0, 0.3), EAST, NORTH, WEST))
        assert m.ring_by_bodies("00") == "they shut no space"
        q = m.ask("x", "00", ("00",)).id
        assert m.close_storey("00", by_bodies=q).rule == "walls-close" and not m.is_closed("00")


def test_walls_that_touch_at_a_corner_point_only_stay_open():
    # the south wall stops at x 9.7 with its top right corner on the bottom left corner of the east wall
    m = model((across(0, 9.7, 0, 0.3), EAST, NORTH, WEST))
    assert "touch at a point only" in m.ring_by_bodies("00")


@pytest.mark.parametrize("garden", [across(10, 14, 0, 0.3), across(10, 14, 3, 3.2), upright(-3, 0, 4, 4.2)])
def test_a_garden_wall_that_touches_the_house_stays_open(garden):
    assert "stands out of the ring" in model((*BOX, garden)).ring_by_bodies("00")


def test_a_terrace_screen_on_two_sides_stays_open():
    m = model((*BOX, upright(-2, 0, 3, 3.1), across(3, 6, -2.1, -2)))
    assert "stands out of the ring" in m.ring_by_bodies("00")


def test_two_buildings_on_one_plan_stay_open():
    far = [(tuple((x + 20, y) for x, y in a), tuple((x + 20, y) for x, y in b)) for a, b in BOX]
    assert "two spaces" in model((*BOX, *far)).ring_by_bodies("00")
    shed = (across(20, 22, 0, 0.1), across(20, 22, 1.9, 2), upright(0.1, 1.9, 20, 20.1), upright(0.1, 1.9, 21.9, 22))
    r = model((*BOX, *shed)).ring_by_bodies("00")
    assert not isinstance(r, str) and [round(x.area, 2) for x in r.beside] == [3.24] and r.outer == pytest.approx(36, abs=0.003)


def test_a_wall_across_the_house_called_outside_stays_open():
    assert "two spaces" in model((*BOX, upright(0.3, 7.7, 5, 5.3))).ring_by_bodies("00")


def test_a_wall_that_stands_free_in_the_house_stays_open():
    assert isinstance(model((*BOX, upright(3, 5, 5, 5.3))).ring_by_bodies("00"), str)


def test_a_porch_is_held_outside_and_named():
    porch = (upright(-2, 0, 3, 3.2), across(3, 6, -2.2, -2), upright(-2, 0, 5.8, 6))
    m = closed(model((*BOX, *porch)))
    ring, _ = m.body_ring("00")
    assert outer(m) == pytest.approx(36, abs=0.003)
    assert [(round(b.area, 2), b.walls) for b in ring.beside] == [(5.2, ("W5", "W6", "W7"))] and ring.left_out == ("W5", "W6", "W7")
    areas = qty.outer_wall_areas(m, "00")                     # the porch's own walls are in no area, and the totals say so
    for total in (areas.gross, areas.net):
        assert not total.is_whole and [x.id for x in total.left_out] == ["W5", "W6", "W7"] and total.total.number == pytest.approx(90, abs=0.01)
    (x, y), = [b.at for b in ring.beside]
    assert 3.2 < x < 5.8 and -2 < y < 0


def test_a_small_shut_pocket_goes_with_the_house():
    """A nib wall 0.8 m inside the south-west corner, called outside, shuts a pocket of 0.64 m2: it is no part of the way round."""
    m = closed(model((*BOX, upright(0.3, 1.2, 1.1, 1.2), across(0.3, 1.1, 1.1, 1.2))))
    assert outer(m) == pytest.approx(36, abs=0.003) and m.body_ring("00")[0].left_out == ("W5", "W6")


def test_the_length_is_the_same_whichever_way_the_walls_are_added_and_turned():
    lengths = set()
    for k in range(4):
        for turn in (0.0, 0.7):
            c, s = math.cos(turn), math.sin(turn)
            walls = [tuple(tuple((x * c - y * s, x * s + y * c) for x, y in f) for f in w) for w in (*BOX[k:], *BOX[:k])]
            lengths.add(round(outer(closed(model(walls))), 2))
    assert lengths == {36.0}


@pytest.mark.parametrize("gap, shut", [(0.0, True), (0.008, True), (0.05, False), (0.2, False)])
def test_mitred_walls_stay_open_over_a_gap(gap, shut):
    """The same box, its corners cut at 45 degrees; the west wall is cut short of the south one by the gap."""
    s, e = ((0, 0), (10, 0)), ((10, 0), (10, 8))
    m = model(((s, ((0.3, 0.3), (9.7, 0.3))), (e, ((9.7, 0.3), (9.7, 7.7))), (((10, 8), (0, 8)), ((9.7, 7.7), (0.3, 7.7))),
               (((0, 8), (0, gap)), ((0.3, 7.7), (0.3, 0.3 + gap)))))
    assert (not isinstance(m.ring_by_bodies("00"), str)) == shut


def test_a_part_of_the_building_with_no_wall_in_the_ring_is_still_refused():
    m = model(BOX)
    m.add_storey(StoreyIn("wing 00", Value(0.0, Basis.DIMENSIONED), Value(2.5, Basis.DIMENSIONED), SRC, part="wing"))
    q = m.ask("x", "00", ("00",)).id
    r = m.close_storey("00", ("wing 00",), by_bodies=q)
    assert r.rule == "walls-close" and "wing 00" in r.message and not m.is_closed("00")


def around(m):
    """The way round as the lengths have it (W1.551): `way_round`, checked against them."""
    out, near = qty.way_round(m, "00")
    long = {i: sum(math.dist(a, b) for j, a, b in out if j == i) for i, *_ in out}
    assert sum(long.values()) == pytest.approx(qty.outer_girth(m, "00").number, abs=1e-6)
    assert long == pytest.approx({i: x for i, (_, x) in qty.ring_parts(m, "00").items()}, abs=1e-6)
    assert all(math.dist(b, a2) < 1e-6 for (_, _, b), (_, a2, _) in zip(out, [*out[1:], out[0]], strict=True))                # one line, with no gap
    return out, near


def test_the_way_round_holds_the_end_of_a_wall_that_shows_at_a_corner():
    """WEST is 7.4 m long and stops at SOUTH and NORTH, whose ends of 0.3 m show in its line: its side is 8 m, and 7.4 m in the room."""
    out, near = around(closed(model(BOX)))
    west = [(a, b) for i, a, b in out if i == "W4"]
    assert sum(math.dist(a, b) for a, b in west) == pytest.approx(8, abs=0.003)
    assert {i: round(math.dist(a, b), 2) for i, a, b in near} == {"W1": 9.4, "W2": 7.4, "W3": 9.4, "W4": 7.4}


def test_the_way_round_of_a_ring_that_meets_end_to_end_turns_at_the_corners_of_both_faces():
    """10 x 8 m over all, each wall drawn to the middle of the next: 36 m round, and 9.4 and 7.4 m in the room. The south wall is 0.4 m thick, its inner face 0.1 m further in."""
    m = model((across(0.15, 9.85, 0, 0.4), upright(0.2, 7.85, 9.7, 10), across(9.85, 0.15, 7.7, 8), upright(7.85, 0.2, 0, 0.3)))
    assert m.close_storey("00").accepted
    out, near = around(m)
    assert sum(math.dist(a, b) for _, a, b in out) == pytest.approx(36) and [round(math.dist(a, b), 2) for _, a, b in near] == [9.4, 7.3, 9.4, 7.3]


def test_an_open_storey_has_no_way_round():
    assert qty.way_round(model(BOX[:3]), "00") is None
