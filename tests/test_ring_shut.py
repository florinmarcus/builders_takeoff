"""An open ring of outside walls cut another way (W1.331). Each case is drawn first, with invented sizes, and read the way real plans were:
the expected figures are the drawn ones, worked out by hand."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.reader.job.corners import corners
from bim.reader.job.doors import Swing
from bim.reader.job.pocket import stands_in
from bim.reader.job.ring import shut
from bim.reader.job.settle import Strip


def across(i, x0, x1, y0, y1):
    return Strip(i, ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)))


def upright(i, y0, y1, x0, x1):
    return Strip(i, ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))


# drawn: 12 x 9 m outside less 5 x 3 m at the top right, walls 0.3 m. Outer face 42 m; inside the middle lines 11.7 x 8.7 - 5 x 3 = 86.79 m2
SOUTH, EAST, WEST, NORTH = across("S", 0, 12, 0, 0.3), upright("E", 0.3, 6, 11.7, 12), upright("W", 0.3, 8.7, 0, 0.3), across("N", 0, 7, 8.7, 9)
NOOK, SIDE = across("K", 7, 11.7, 5.7, 6), upright("D", 5.7, 8.7, 6.7, 7)       # the two walls that meet at the corner that turns inwards


def body(s):
    return [s.face_a[0], s.face_a[1], s.face_b[1], s.face_b[0]]


def covered(*groups):
    return g.area_where([[b] for group in groups for b in group], any)[0]


def held(got, length, area):
    """The walls go into a BIM model, whose own checks must take every one of them and close the floor."""
    m = BimModel()
    src, high = Source("made up", 1, "drawn by code"), Value(2.5, Basis.DIMENSIONED)
    m.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), high, src))
    for s, outside in (*((s, True) for s in got.outside.walls), *((s, False) for s in (*got.others, *got.inside))):
        r = m.add_wall(WallIn(storey="00", face_a=s.face_a, face_b=s.face_b, external=outside, status="existing", height=high, basis=Basis.SCALED, source=src))
        assert r.accepted, (s.id, r)
    assert m.close_storey("00").accepted
    assert qty.outer_girth(m, "00").number == pytest.approx(length) and m.footprint_area("00") == pytest.approx(area)
    return m


def as_before(got, walls, others=()):
    assert not got.shut and got.outside == corners(walls, others) and got.others == tuple(others)
    assert got.inside == got.piers == got.changes == ()


def test_a_ring_that_closes_already_is_left_as_it_is():
    walls = [SOUTH, EAST, WEST, NORTH, NOOK, SIDE]
    got = shut(walls)
    assert got.shut and got.outside == corners(walls) and got.changes == ()
    held(got, 42, 86.79)


@pytest.mark.parametrize("on", [0.05, 1.2, 5.4])
def test_an_outside_wall_that_runs_on_into_the_house_is_cut_at_the_corner(on):
    walls = [SOUTH, EAST, WEST, NORTH, NOOK, upright("D", 5.7 - on, 8.7, 6.7, 7)]
    assert any(x.why == "the wall it stops at runs on past it" for x in corners(walls).loose)
    got = shut(walls)
    assert got.shut and got.outside.loose == ()
    held(got, 42, 86.79)
    piece, = got.inside
    assert piece.id == "D/in" and sorted(p[1] for p in body(piece)) == pytest.approx([5.7 - on] * 2 + [5.7] * 2)
    assert covered([body(s) for s in (*got.outside.walls, *got.inside)]) == pytest.approx(covered([body(s) for s in walls]))
    assert [(c.what, c.wall) for c in got.changes] == [("runs on inside the ring: cut at the corner, the rest is an inside wall", "D")]
    assert got.changes[0].length == pytest.approx(on)


def test_an_inside_wall_that_takes_the_corner_is_cut_back():
    # the wall across the house, in line with an outside one, is read right through the corner
    inner = across("P", 0.3, 7, 5.7, 6)
    walls = [SOUTH, EAST, WEST, NORTH, NOOK, SIDE]
    assert {x.why for x in corners(walls, [inner]).loose} == {"another wall stands in the corner"}
    got = shut(walls, [inner])
    held(got, 42, 86.79)
    assert [c for p in body(got.others[0]) for c in p] == pytest.approx([c for p in body(across("P", 0.3, 6.7, 5.7, 6)) for c in p])
    assert [(c.wall, round(c.length, 6)) for c in got.changes] == [("P", 0.3)]


@pytest.mark.parametrize("inner_foot", [0.3, 0.5])
def test_two_walls_set_apart_with_an_inside_wall_at_the_joint_get_a_short_return(inner_foot):
    # drawn: a 12 x 9 m house whose front steps back by 0.2 m at x = 5, where an inside wall 0.3 m thick runs into it. Outer face still 42 m
    front, back = across("F", 0, 5, 0, 0.3), across("B", 5, 12, 0.2, 0.5)
    walls = [front, back, upright("E", 0.5, 8.7, 11.7, 12), WEST, across("N", 0, 12, 8.7, 9)]
    inner = upright("P", 0.3, 8.7, 4.7, 5)
    if inner_foot == 0.5:                                      # read in two pieces: the lower one is all return
        others = [upright("P", 0.5, 8.7, 4.7, 5), upright("Q", 0.3, 0.5, 4.7, 5)]
    else:
        others = [inner]
    got = shut(walls, others)
    # middle line: 11.7 x 8.7 less the strip 0.2 m deep from x = 4.85 to 11.85
    m = held(got, 42, 11.7 * 8.7 - 0.2 * 7)
    assert len(got.outside.walls) == 6 and got.outside.walls[-1].id.endswith("/out")
    assert sorted(round(w.length.number, 6) for w in qty.outer_wall_areas(m, "00").walls) == [0.2, 5, 7, 8.8, 9, 12]
    assert min(p[1] for p in body(got.others[0])) == pytest.approx(0.5)


def test_one_inside_wall_at_two_joints_gives_two_returns():
    # drawn: a 12 x 9 m house, front and back both set back by 0.2 m at x = 5, where one inside wall runs from front to back. Outer face still 42 m
    walls = [across("F", 0, 5, 0, 0.3), across("B", 5, 12, 0.2, 0.5), upright("E", 0.5, 8.5, 11.7, 12), WEST, across("N1", 0, 5, 8.7, 9), across("N2", 5, 12, 8.5, 8.8)]
    got = shut(walls, [upright("P", 0.3, 8.7, 4.7, 5)])
    held(got, 42, 11.7 * 8.7 - 2 * 0.2 * 7)
    assert sorted(w.id for w in got.outside.walls if w.id.startswith("P/")) == ["P/out", "P/out2"]
    assert sorted(p[1] for p in body(got.others[0])) == pytest.approx([0.5, 0.5, 8.5, 8.5])


def test_an_outside_wall_that_runs_on_at_both_ends_gives_two_pieces():
    # drawn: a plan like an H on its side: the middle's back wall runs on into both wings, 1 m each. Outer face 2 x (12 + 9) + 2 x 3 = 48 m
    walls = [SOUTH, WEST, upright("E", 0.3, 8.7, 11.7, 12), across("N1", 0, 4, 8.7, 9), across("N2", 8, 12, 8.7, 9),
             upright("A", 5.7, 8.7, 3.7, 4), upright("C", 5.7, 8.7, 8, 8.3), across("M", 2.7, 9.3, 5.7, 6)]
    got = shut(walls)
    held(got, 48, 11.7 * 8.7 - 4.3 * 3)
    assert sorted(w.id for w in got.inside) == ["M/in", "M/in2"]


@pytest.mark.parametrize("thick, length", [
    (across("M", 4, 6, 0, 0.55), 42),                         # thicker on the inside: the outside does not know it
    (across("M", 4, 6, -0.12, 0.3), 42)])                     # on the outside: held as a pier, in no outer length, and listed as such
def test_a_thicker_stretch_is_a_wall_and_a_pier(thick, length):
    walls = [across("S1", 0, 4, 0, 0.3), thick, across("S2", 6, 12, 0, 0.3), EAST, WEST, NORTH, NOOK, SIDE]
    assert {x.why for x in corners(walls).loose} == {"the middle line steps to the next wall"}
    got = shut(walls)
    held(got, length, 86.79)
    pier, = got.piers
    assert pier.wall == "M" and pier.outside is (thick.face_a[0][1] < 0) and (pier.length, pier.depth) == pytest.approx((2, 0.12 if pier.outside else 0.25))
    assert g.area_where([[list(pier.corners)]], all)[0] == pytest.approx(2 * (0.25 if not pier.outside else 0.12))
    assert covered([body(s) for s in got.outside.walls], [list(pier.corners)]) == pytest.approx(covered([body(s) for s in corners(walls).walls]))


def test_a_thicker_stretch_in_two_steps_and_one_at_a_corner():
    walls = [across("S1", 0, 4, 0, 0.3), across("M1", 4, 5, 0, 0.4), across("M2", 5, 6, 0, 0.6), across("S2", 6, 12, 0, 0.3),
             upright("E1", 0.3, 2, 11.5, 12), upright("E2", 2, 6, 11.7, 12), WEST, NORTH, NOOK, SIDE]
    got = shut(walls)
    held(got, 42, 86.79)
    assert sorted({p.wall for p in got.piers}) == ["E1", "M1", "M2"]


def test_a_wall_that_stops_at_a_thicker_stretch_runs_on_to_the_wall_behind_it():
    # the thick stretch E1 stands at the corner, and the south wall was read up to its inner face, 0.4 m short of the wall itself
    walls = [across("S", 0, 11.3, 0, 0.3), upright("E1", 0, 2, 11.3, 12), upright("E2", 2, 6, 11.7, 12), WEST, NORTH, NOOK, SIDE]
    got = shut(walls)
    held(got, 42, 86.79)
    pier, = got.piers
    assert (pier.wall, pier.outside) == ("E1", False)
    assert ("runs on through the pier to the wall behind it", "S", 0.4) in [(c.what, c.wall, round(c.length, 6)) for c in got.changes]


@pytest.mark.parametrize("walls", [
    [across("S1", 0.3, 0.4, 0, 0.12), across("S2", 0.4, 12, 0, 0.3), upright("W", 0, 8.7, 0, 0.3)],        # a scrap of a leaf beside a whole wall
    [across("S1", 0, 5, 0, 0.3), across("S2", 5, 12, 0, 0.45), WEST]])                # more than half of the front is thicker: a real change
def test_a_wall_is_never_made_as_thin_as_a_shorter_one(walls):
    walls = [*walls, EAST, NORTH, NOOK, SIDE]
    as_before(shut(walls), walls)


def test_a_garden_wall_that_runs_on_outside_is_not_cut():
    walls = [SOUTH, upright("E", -2, 6, 11.7, 12), WEST, NORTH, NOOK, SIDE]
    walls[0] = across("S", 0, 11.7, 0, 0.3)
    as_before(shut(walls), walls)


@pytest.mark.parametrize("missing", ["N", "W", "K"])
def test_a_wall_that_is_missing_leaves_everything_as_it_was(missing):
    walls = [w for w in (SOUTH, EAST, WEST, NORTH, NOOK, upright("D", 4, 8.7, 6.7, 7)) if w.id != missing]
    as_before(shut(walls), walls)


def test_a_hole_in_the_ring_is_never_closed_over():
    walls = [across("S1", 0, 5, 0, 0.3), across("S2", 5.9, 12, 0, 0.3), EAST, WEST, NORTH, NOOK, SIDE]
    as_before(shut(walls), walls)
    short = [SOUTH, EAST, WEST, NORTH, NOOK, upright("D", 6.07, 8.7, 6.7, 7)]            # 70 mm of nothing at a corner
    as_before(shut(short), short)


def test_two_walls_set_apart_with_nothing_at_the_joint_stay_open():
    walls = [across("F", 0, 5, 0, 0.3), across("B", 5, 12, 0.2, 0.5), upright("E", 0.5, 8.7, 11.7, 12), WEST, across("N", 0, 12, 8.7, 9)]
    as_before(shut(walls), walls)


def test_a_new_wall_held_with_its_type_is_never_cut():
    walls = [SOUTH, EAST, WEST, NORTH, NOOK, replace(upright("D", 4, 8.7, 6.7, 7), kept=True)]
    as_before(shut(walls), walls)
    inner = replace(across("P", 0.3, 7, 5.7, 6), kept=True)
    walls = [SOUTH, EAST, WEST, NORTH, NOOK, SIDE]
    as_before(shut(walls, [inner]), walls, [inner])


# a porch's parapet, 3.3 x 2.3 m over all, stands against the south wall: two ways round
PORCH = [upright("P1", -2, 0, 3, 3.3), across("P2", 3, 6.3, -2.3, -2), upright("P3", -2, 0, 6, 6.3)]


def test_two_ways_round_and_nobody_says_the_pocket_is_empty_stays_open():
    walls = [SOUTH, EAST, WEST, NORTH, NOOK, SIDE, *PORCH]
    as_before(shut(walls), walls)
    as_before(shut(walls, empty=lambda _: False), walls)


@pytest.mark.parametrize("south", [[SOUTH], [across("S1", 0, 3.3, 0, 0.3), across("S2", 3.3, 6, 0, 0.3), across("S3", 6, 12, 0, 0.3)]])
def test_an_empty_pocket_beside_the_house_is_passed_by(south):
    walls = [*south, EAST, WEST, NORTH, NOOK, SIDE, *PORCH]
    got = shut(walls, empty=lambda quad: max(p[1] for p in quad) < 1)
    held(got, 42, 86.79)
    pocket, = got.pockets
    assert pocket.walls == ("P1", "P2", "P3")
    assert g.area_where([[list(pocket.corners)]], all)[0] == pytest.approx(3 * 2.3)          # its middle lines: x 3.15 to 6.15, y -2.15 to 0.15
    assert {"P1", "P2", "P3"}.isdisjoint(w.id for w in got.outside.walls)


def test_two_ways_that_could_both_be_the_pocket_stay_open():
    walls = [across("S1", 0, 3.3, 0, 0.3), across("S2", 3.3, 6, 0, 0.3), across("S3", 6, 12, 0, 0.3), EAST, WEST, NORTH, NOOK, SIDE, *PORCH]
    as_before(shut(walls, empty=lambda _: True), walls)


def test_a_wall_that_stands_round_no_pocket_keeps_the_ring_open():
    walls = [across("S1", 0, 3.3, 0, 0.3), across("S2", 3.3, 6, 0, 0.3), across("S3", 6, 12, 0, 0.3), EAST, WEST, NORTH, NOOK, SIDE, *PORCH, upright("X", -5, -3, 8, 8.3)]
    as_before(shut(walls, empty=lambda quad: max(p[1] for p in quad) < 1), walls)


POCKET = [(3.15, -2.15), (6.15, -2.15), (6.15, 0.15), (3.15, 0.15)]
IN, OUT = (4.5, -1.0), (9.0, 4.0)


def swing(x, y):
    return Swing((x, y), 0.8, ((x + 0.8, y), (x, y + 0.8)), ((x + 0.8, y), (x + 0.57, y + 0.57), (x, y + 0.8)))


@pytest.mark.parametrize("texts, names, swings, said, why", [
    ([("RWO", IN)], [], [], [("cannot tell", IN)], None),
    ([("STORE", OUT)], [OUT], [swing(9, 4)], [("void", IN), ("room", OUT)], None),
    ([("Cycle store", IN)], [], [], [("cannot tell", IN)], "a room word is printed in it"),
    ([("12.4", IN)], [IN], [], [("cannot tell", IN)], "a room's name is printed in it"),
    ([], [], [swing(4, -1)], [("cannot tell", IN)], "a door stands in it or in its walls"),
    ([], [], [swing(4, 0.3)], [("cannot tell", IN)], "a door stands in it or in its walls"),        # opens into the house from it
    ([], [], [], [("room", IN)], "the AI calls it a room"),                                         # a basin or a bath, with no name printed
    ([], [], [], [("cannot tell", OUT)], "nobody has said what stands in it")])
def test_what_stands_in_a_pocket(texts, names, swings, said, why):
    assert stands_in(POCKET, texts, names, swings, said) == why


@pytest.mark.parametrize("deep, why", [(0.9, None), (0.5, "a door stands in it or in its walls")])
def test_a_curve_that_never_leaves_its_wall_is_no_door(deep, why):
    # scraps of a window's frame on one circle, all inside the wall; the same curve in a thinner wall opens out of it, as a leaf does
    wall = [(3, 0.0), (6.3, 0.0), (6.3, deep), (3, deep)]
    assert stands_in(POCKET, [], [], [swing(4, 0.05)], [("cannot tell", IN)], [wall]) == why
