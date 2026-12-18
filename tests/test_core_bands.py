"""The core (L1, closed) on hand-made Band objects, no drawing (design: bim-reader.md, "Today: the outline is
given"): every core change starts with a failing test here."""
from bim.reader.core.corners import meet
from bim.reader.core.resolver import Band, walls_on_outline


def band(i, u, t0, t1, s0, s1):
    w = (-u[1], u[0])
    return Band(f"B{i}", u, w, t0, t1, s0, s1, frozenset({"hand"}), (f"c{i}",))


BOX_OUTLINE = [(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)]      # 10 x 8 m outside, counter-clockwise


def box():
    """A 10 x 8 m box of 0.3 m walls, butt joints, in sheet metres (y up)."""
    return [band(1, (1.0, 0.0), 0.0, 0.3, 0.0, 10.0),        # south: t is y
            band(2, (1.0, 0.0), 7.7, 8.0, 0.0, 10.0),        # north
            band(3, (0.0, 1.0), -0.3, 0.0, 0.3, 7.7),        # west: w = (-1, 0), t = -x
            band(4, (0.0, 1.0), -10.0, -9.7, 0.3, 7.7)]      # east


def sides(points):
    return list(zip(points, points[1:] + points[:1]))


def test_each_side_of_a_given_outline_gets_its_wall_outer_face_on_the_side():
    got = walls_on_outline(sides(BOX_OUTLINE), box())
    assert [e.band.id for e in got] == ["B1", "B4", "B2", "B3"]        # in the outline's order
    assert [(e.outer, e.inner) for e in got] == [(0.0, 0.3), (-10.0, -9.7), (8.0, 7.7), (0.0, -0.3)]


def test_the_inner_face_that_runs_along_the_whole_side_wins_over_one_across_an_opening():
    glass = band(5, (1.0, 0.0), 0.0, 0.1, 4.0, 5.5)            # a window's glass line: outer face on the side, short
    got = walls_on_outline(sides(BOX_OUTLINE), box() + [glass])
    assert got[0].band.id == "B1" and got[0].inner == 0.3


def test_lines_off_the_outline_are_never_a_side_wall():
    kerb = band(6, (1.0, 0.0), -2.6, -2.5, -2.5, 12.5)          # a kerb 2.5 m outside: not on any side
    second = band(7, (1.0, 0.0), 0.0, 0.3, 13.0, 23.0)          # a second plan beside, on the south line: not on the side
    got = walls_on_outline(sides(BOX_OUTLINE), box() + [kerb, second])
    assert [e.band.id for e in got] == ["B1", "B4", "B2", "B3"]


def test_a_side_with_no_band_on_it_has_no_wall():
    got = walls_on_outline(sides(BOX_OUTLINE), [b for b in box() if b.id != "B2"])
    assert got[2] is None and [e.band.id for e in got if e] == ["B1", "B4", "B3"]


def test_an_inner_face_outside_the_building_is_never_a_side_wall():
    outside = band(8, (1.0, 0.0), -0.3, 0.0, 0.0, 10.0)         # on the south side's line, but its body lies outside
    got = walls_on_outline(sides(BOX_OUTLINE), [outside] + box()[1:])
    assert got[0] is None


def test_two_face_lines_meet_at_a_corner_and_parallel_lines_do_not():
    assert meet((0.0, 0.0), (1.0, 0.0), (5.0, -3.0), (0.0, 1.0)) == (5.0, 0.0)
    assert meet((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 0.0)) is None
