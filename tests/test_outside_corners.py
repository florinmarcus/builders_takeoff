"""Outside walls run to where their middle lines cross (W1.247). Each case is drawn first; the walls are then given the way they are
read, one running through and the other stopping at its side. The expected figures are the drawn ones, worked out by hand."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.reader.job.corners import corners
from bim.reader.job.settle import Strip


def across(i, x0, x1, y0, y1, **more):
    return Strip(i, ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), **more)


def upright(i, y0, y1, x0, x1):
    return Strip(i, ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))


# drawn: 10 x 8 m outside, walls 0.3 m. Middle line 9.7 + 7.7 twice = 34.8 m; outer face 36 m, inner face 33.6 m
BOX = [across("T1", 0, 10, 0, 0.3), across("T2", 0, 10, 7.7, 8), upright("T3", 0.3, 7.7, 0, 0.3), upright("T4", 0.3, 7.7, 9.7, 10)]
# the same outside, T3 and T4 0.5 m thick. Middle line (10 - 0.5) + (8 - 0.3) twice = 34.4 m; inner face 9 + 7.4 twice = 32.8 m
UNEVEN = [across("T1", 0, 10, 0, 0.3), across("T2", 0, 10, 7.7, 8), upright("T3", 0.3, 7.7, 0, 0.5), upright("T4", 0.3, 7.7, 9.5, 10)]
# an L: the 10 x 8 m box less 4 x 3 m at one corner. Outer face still 36 m, and one corner turns inwards
ELL = [across("T1", 0, 10, 0, 0.3), upright("T2", 0.3, 5, 9.7, 10), across("T3", 6, 9.7, 4.7, 5), upright("T4", 4.7, 8, 5.7, 6),
       across("T5", 0, 5.7, 7.7, 8), upright("T6", 0.3, 7.7, 0, 0.3)]


def model_of(strips, more=()):
    model = BimModel()
    source, high = Source("made up", 1, "drawn by code"), Value(2.5, Basis.DIMENSIONED)
    model.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), high, source))
    for s in (*strips, *more):
        r = model.add_wall(WallIn(storey="00", face_a=s.face_a, face_b=s.face_b, external=s not in more, status="existing", height=high,
                                  basis=Basis.SCALED, source=source))
        assert r.accepted, r
    return model


@pytest.mark.parametrize("drawn, middle, outer, inner", [(BOX, 34.8, 36, 33.6), (UNEVEN, 34.4, 36, 32.8), (ELL, 34.8, 36, 33.6)])
def test_a_ring_read_with_butted_corners_closes_and_measures_what_is_drawn(drawn, middle, outer, inner):
    assert model_of(drawn).close_storey("00").rule == "walls-close"
    done = corners(drawn)
    assert len(done.corners) == len(drawn) and done.loose == () and done.covered == ()
    model = model_of(done.walls)
    assert model.close_storey("00").accepted
    assert qty.centre_line(model, "00").number == pytest.approx(middle)
    assert qty.outer_girth(model, "00").number == pytest.approx(outer)
    # no length and no area is added over the drawn figures: wall by wall they add up to the ring's
    assert sum(w.length for w in model.walls.values()) == pytest.approx(middle)
    areas = [sorted(v.number for v in qty.face_areas(model, i)) for i in model.walls]
    assert sum(map(sum, areas)) == pytest.approx((outer + inner) * 2.5)
    if drawn is not ELL:
        assert sum(a for a, _ in areas) == pytest.approx(inner * 2.5) and sum(b for _, b in areas) == pytest.approx(outer * 2.5)
    assert qty.total_wall_areas(model).gross.number == pytest.approx(middle * 2.5)


def test_only_ends_move_and_the_length_moved_is_listed():
    done = corners(UNEVEN)
    for w, was in zip(done.walls, UNEVEN, strict=True):
        for f, h in ((w.face_a, was.face_a), (w.face_b, was.face_b)):
            assert g.distance_to_line(f[0], h) == pytest.approx(0) and g.distance_to_line(f[1], h) == pytest.approx(0)
    lengths = [sum(map(lambda s: math.dist(g.midpoint(s.face_a[0], s.face_b[0]), g.midpoint(s.face_a[1], s.face_b[1])), x))
               for x in (UNEVEN, done.walls)]
    assert sum(sum(c.by) for c in done.corners) == pytest.approx(lengths[1] - lengths[0])
    # at each corner the wall read through gives up half the other's thickness, and the one that stopped gains half of its
    assert {tuple(sorted(round(b, 3) for b in c.by)) for c in done.corners} == {(-0.25, 0.15)}


def test_the_space_inside_and_what_the_walls_cover_do_not_change():
    inside = across("P1", 0.3, 9.7, 4, 4.1)
    done = corners(BOX)

    def covered(strips):
        return g.area_where([[[s.face_a[0], s.face_a[1], s.face_b[1], s.face_b[0]]] for s in strips], any)[0]
    assert covered(BOX) == pytest.approx(80 - 9.4 * 7.4) and covered(done.walls) == pytest.approx(80 - 9.4 * 7.4)
    model = model_of(done.walls, [inside])
    assert model.close_storey("00").accepted


def test_a_sloped_corner_is_run_to_where_the_middle_lines_cross():
    # a triangle: 6 m and 6 m outside, the third side at 45 degrees; the walls that meet it are cut on its face or run past it
    r = math.sqrt(0.5) * 0.3
    slope = Strip("T3", ((6, 0), (0, 6)), ((6 - r, -r), (-r, 6 - r)))
    done = corners([across("T1", 0.3, 5.7 - 0.13, 0, 0.3), upright("T2", 0, 5.7 - 0.13, 0, 0.3), slope])
    assert len(done.corners) == 3 and done.loose == ()
    assert model_of(done.walls).close_storey("00").accepted


def test_a_scrap_in_the_thickness_of_a_longer_wall_is_left_out_as_an_outside_wall():
    # T1 stops short of the corner square and T3 too: a leaf found in the corner is all that is held there
    read = [across("T1", 0.3, 10, 0, 0.3), *BOX[1:], across("H1", 0.05, 0.3, 0.02, 0.12)]
    done = corners(read)
    assert done.covered == (("H1", "T1"),) and [w.id for w in done.walls] == ["T1", "T2", "T3", "T4"]
    model = model_of(done.walls)
    assert model.close_storey("00").accepted and qty.centre_line(model, "00").number == pytest.approx(34.8)


def test_a_short_wall_in_line_with_a_longer_one_and_no_part_of_it_stays():
    # one wall read as two pieces, a door 1 m wide between them that nobody holds: the short piece is a wall, not a scrap
    read = [across("T1", 0, 7, 0, 0.3), across("T5", 8, 10, 0, 0.3), *BOX[1:]]
    done = corners(read)
    assert done.covered == () and {x.end for x in done.loose} == {("T1", 1), ("T5", 0)}
    assert {x.why for x in done.loose} == {"it meets no outside wall"}


def test_a_nib_that_runs_on_past_the_corner_is_not_cut():
    # T3 ends 0.2 m past the wall that stops at its side: that length is drawn, so nothing moves there
    read = [across("T1", 0.3, 10, 0.2, 0.5), upright("T3", 0, 7.7, 0, 0.3), across("T2", 0, 10, 7.7, 8), upright("T4", 0.5, 7.7, 9.7, 10)]
    done = corners(read)
    assert [(x.end, x.why, x.to) for x in done.loose] == [(("T1", 0), "the wall it stops at runs on past it", "T3"),
                                                          (("T3", 0), "it meets no outside wall", None)]
    assert done.walls[1].face_a[0] == (0, 0) and len(done.corners) == 3


def test_a_wall_that_gets_thicker_on_one_side_steps_and_is_left():
    # the outer face runs on; the middle line steps by half of what the thickness changes, 0.05 m
    read = [across("T1", 0, 6, 0, 0.3), across("T5", 6, 10, 0, 0.4), BOX[1], BOX[2], upright("T4", 0.4, 7.7, 9.7, 10)]
    done = corners(read)
    assert {x.end for x in done.loose} == {("T1", 1), ("T5", 0)} and {x.why for x in done.loose} == {"the middle line steps to the next wall"}
    assert model_of(done.walls).close_storey("00").rule == "walls-close"


def test_two_pieces_of_one_wall_in_line_need_no_corner():
    read = [across("T1", 0, 6, 0, 0.3), across("T5", 6, 10, 0, 0.3), *BOX[1:]]
    done = corners(read)
    assert done.covered == () and done.loose == ()
    assert model_of(done.walls).close_storey("00").accepted


def test_an_end_that_meets_two_walls_is_left_and_listed():
    read = [*BOX, across("T5", -3, 0, 0, 0.3)]                                     # a garden wall that ends at the corner
    done = corners(read)
    assert ("T5", 1) in {x.end for x in done.loose} and any("2 walls meet it" == x.why for x in done.loose)
    assert model_of(done.walls).close_storey("00").rule == "walls-close"


def test_every_end_at_a_corner_of_three_is_listed():
    # the same garden wall, but T3 runs through the corner: T1 and T5 each meet T3 only, and T3 meets both
    read = [across("T1", 0.3, 10, 0, 0.3), BOX[1], upright("T3", 0, 7.7, 0, 0.3), BOX[3], across("T5", -3, 0, 0, 0.3)]
    done = corners(read)
    assert {x.end: x.why for x in done.loose} == {("T1", 0): "the wall it meets there meets another too", ("T3", 0): "2 walls meet it",
                                                  ("T5", 0): "it meets no outside wall", ("T5", 1): "the wall it meets there meets another too"}
    assert len(done.corners) == 3 and {c for x in done.corners for c in x.ends}.isdisjoint({x.end for x in done.loose})


def test_a_new_wall_held_with_its_type_is_never_moved_or_left_out():
    kept = across("W1", 0, 10, 0, 0.3, kept=True)
    done = corners([kept, *BOX[1:]])
    assert done.walls[0] == kept and {x.why for x in done.loose} >= {"a new wall, held with its type"}


def test_no_corner_is_made_over_an_inside_wall_that_stands_in_it():
    # both outside walls stop at the corner square, and the inside wall in line with one of them was read right through it
    outside = [across("T1", 0.3, 10, 4, 4.3), upright("T2", 4.3, 9, 0, 0.3)]
    inside = upright("P1", 0, 4.3, 0, 0.3)
    done = corners(outside, [inside])
    assert done.walls == tuple(outside) and done.corners == ()
    assert [(x.end, x.to) for x in done.loose if x.why == "another wall stands in the corner"] == [(("T1", 0), "P1"), (("T2", 0), "P1")]
    assert len(corners(outside, [upright("P1", 0, 4, 0, 0.3)]).corners) == 1
