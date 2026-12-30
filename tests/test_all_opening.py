"""An outside door traced as a thin wall is a wall as thick as those it ends on, all opening (W1.369). Drawn cases, invented sizes, metres."""
import math

import pytest

from bim.reader.job.all_opening import Placed, all_opening
from bim.reader.job.ring import shut
from bim.reader.job.settle import Strip


def flat(i, x0, x1, y0, y1):
    return Strip(i, ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)))


def up(i, x0, x1, y0, y1):
    return Strip(i, ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))


def box(*front):
    """A house 10.0 x 8.0 m, walls 0.35 m, its front (y = 0 to 0.35) as given; the outside is below it."""
    return [up("W", 0.0, 0.35, 0.0, 8.0), flat("N", 0.0, 10.0, 7.65, 8.0), up("E", 9.65, 10.0, 0.0, 8.0), *front]


def in_line(y0=-0.05, y1=0.13):
    """A folding door 4.0 m wide between two walls in line, drawn 0.18 m thick and out of their line."""
    return box(flat("F1", 0.0, 3.0, 0.0, 0.35), flat("D", 3.0, 7.0, y0, y1), flat("F2", 7.0, 10.0, 0.0, 0.35))


def porch():
    """Double doors 2.0 m wide, 0.05 m thick, at the back of a porch 1.2 m deep, between the inner ends of its two sides."""
    return box(flat("F1", 0.0, 4.0, 0.0, 0.35), up("P1", 3.65, 4.0, 0.0, 1.2), flat("D", 4.0, 6.0, 1.12, 1.17),
               up("P2", 6.0, 6.35, 0.0, 1.2), flat("F2", 6.0, 10.0, 0.0, 0.35))


def near(faces, *want):
    return [c for f in faces for p in f for c in p] == pytest.approx([c for f in want for p in f for c in p])


def turned(s, by):
    c, n = math.cos(by), math.sin(by)
    def t(f):
        return tuple((c * x - n * y, n * x + c * y) for x, y in f)
    return Strip(s.id, t(s.face_a), t(s.face_b), s.kept)


@pytest.mark.parametrize("y0", [-0.05, 0.1, 0.2])
def test_a_door_between_two_walls_in_line_stands_on_their_faces(y0):
    walls = in_line(y0, y0 + 0.18)
    made, = all_opening(walls, [Placed((5.0, y0 + 0.09), 3.9)])
    assert made.wall.id == "D" and near((made.wall.face_a, made.wall.face_b), ((3.0, 0.0), (7.0, 0.0)), ((3.0, 0.35), (7.0, 0.35)))
    assert made.was == pytest.approx(0.18) and set(made.ends_on) == {"F1", "F2"}
    assert shut([made.wall if w.id == "D" else w for w in walls]).shut


def test_doors_at_the_back_of_a_porch_keep_their_inner_face_and_the_porch_stays_outside():
    walls = porch()
    made, = all_opening(walls, [Placed((5.0, 1.145), 1.9)])
    assert near((made.wall.face_a, made.wall.face_b), ((4.0, 0.82), (6.0, 0.82)), ((4.0, 1.17), (6.0, 1.17)))
    assert made.was == pytest.approx(0.05) and set(made.ends_on) == {"P1", "P2"}


@pytest.mark.parametrize("by", [0.0, 0.4, math.pi / 2, math.pi, 4.0])
@pytest.mark.parametrize(("walls", "at"), [(in_line(), (5.0, 0.04)), (porch(), (5.0, 1.145))])
def test_it_does_not_hang_on_how_the_house_lies_on_the_sheet_or_which_face_came_first(walls, at, by):
    first, = all_opening(walls, [Placed(at, 4.0)])
    c, n = math.cos(by), math.sin(by)
    other = [Strip(w.id, w.face_b, w.face_a) if w.id == "D" else w for w in walls]
    for house in (walls, other):
        got, = all_opening([turned(w, by) for w in house], [Placed((c * at[0] - n * at[1], n * at[0] + c * at[1]), 4.0)])
        want = turned(first.wall, by)
        assert {tuple(round(v, 6) + 0.0 for v in p) for f in (got.wall.face_a, got.wall.face_b) for p in f} == {
            tuple(round(v, 6) + 0.0 for v in p) for f in (want.face_a, want.face_b) for p in f}


def test_a_garage_door_drawn_as_thick_as_its_walls_stays_as_it_is():
    assert all_opening(in_line(0.0, 0.33), [Placed((5.0, 0.1), 4.0)]) == []


def test_a_hall_front_set_back_with_a_door_in_it_stays_a_wall():
    # thinner and out of line, but the door is 1.8 of its 4.0 m
    assert all_opening(in_line(), [Placed((5.0, 0.04), 1.8)]) == []


def test_a_bay_of_glass_stays_as_it_is():
    # its three sides are thin and all glass; the front ends on its own thin sides, and each side on the front
    bay = box(flat("F1", 0.0, 3.0, 0.0, 0.35), up("B1", 3.0, 3.1, -1.0, 0.0), flat("B2", 3.0, 6.0, -1.1, -1.0), up("B3", 5.9, 6.0, -1.0, 0.0), flat("F2", 6.0, 10.0, 0.0, 0.35))
    glass = [Placed((3.05, -0.5), 1.0), Placed((4.5, -1.05), 3.0), Placed((5.95, -0.5), 1.0)]
    assert all_opening(bay, glass) == []


def test_with_no_opening_or_a_free_end_or_walls_out_of_line_nothing_changes():
    assert all_opening(in_line(), []) == []
    assert all_opening([w for w in in_line() if w.id != "F2"], [Placed((5.0, 0.04), 4.0)]) == []
    off = box(flat("F1", 0.0, 3.0, 0.0, 0.35), flat("D", 3.0, 7.0, 0.1, 0.28), flat("F2", 7.0, 10.0, 0.1, 0.45))
    assert all_opening(off, [Placed((5.0, 0.2), 4.0)]) == []


def test_a_wall_already_held_is_not_touched():
    walls = [Strip(w.id, w.face_a, w.face_b, kept=w.id == "D") for w in in_line()]
    assert all_opening(walls, [Placed((5.0, 0.04), 4.0)]) == []
