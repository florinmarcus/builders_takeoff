"""A traced wall with a straight line along one face and an arc along the other (W1.383). Made-up lines in paper mm."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.rules import JOIN_M, THICK_EXISTING_M, UNEVEN_M, faces_parallel
from bim.reader.job.boxed import boxed_in
from bim.reader.job.curved import curved
from tests.test_curved import SCALE, arc

MM = 1000 / SCALE                                             # a metre on paper


def at(x, y):
    """Metres from the middle of the round stair, on paper."""
    return 200 + x * MM, 200 + y * MM


def line(*p):
    return at(*p[:2]), at(*p[2:])


# a stair 2 m wide with a round end of 1 m, boxed in square: walls 0.2 m thick along it, the box's far side at x = 1.2, its lower side at y = 1.35
ROUND = arc(1.0, -90, 90)
TOP = line(-2, -1, 0, -1), line(-2, -1.2, 0, -1.2)
LOW = line(-2, 1, 0, 1), line(-2, 1.35, 0, 1.35)
SIDE, UNDER = line(1.2, -1.2, 1.2, 1.35), line(-2, 1.35, 1.2, 1.35)
STRAIGHT = [*TOP, *LOW, SIDE, UNDER]
RIGHT = line(1.2, 0, 1.2, 0.6), line(1.0, 0, 0.8, 0.6)         # the AI's two stretches: beside the box's far side, and over its lower side
BELOW = line(0, 1.35, 0.7, 1.35), line(0, 1.0, 0.72, 0.7)


def got(traces, straight=STRAIGHT, round_=ROUND, held=(TOP, LOW)):
    return boxed_in(traces, straight, [*straight, *round_], held, SCALE)


def area(walls):
    return sum(g.length(a) / MM * g.distance_to_line(b[0], a) / MM for a, b in walls)


def under_the_arc(far, s0, s1):
    """The floor between a straight side `far` from the middle and the circle of 1 m, from s0 to s1 along it."""
    def f(s):
        return far * s - (s * math.sqrt(1 - s * s) + math.asin(s)) / 2
    return f(s1) - f(s0)


@pytest.mark.parametrize("turned", [False, True])
def test_each_face_is_measured_on_what_is_drawn_along_it(turned):
    a, b = RIGHT
    wall, = got({"T1": (b, a) if turned else (a, b)})
    assert wall.traces == ("T1",)
    assert sum(g.length(a) for a, _ in wall.walls) / MM == pytest.approx(0.6, abs=0.001)
    assert all(g.distance_to_line(p, SIDE) < 1e-6 for a, _ in wall.walls for p in a)
    assert area(wall.walls) == pytest.approx(under_the_arc(1.2, 0, 0.6), abs=0.0005)


def test_each_piece_is_a_wall_the_bim_model_takes_at_the_average_depth_of_its_stretch():
    wall, = got({"T1": RIGHT})
    ends = []
    for a, b in wall.walls:
        assert faces_parallel(*(tuple((x / MM, y / MM) for x, y in f) for f in (a, b)), lambda *_: ()) is None
        thick = g.distance_to_line(b[0], a) / MM
        assert THICK_EXISTING_M[0] <= thick <= THICK_EXISTING_M[1] and g.length(a) / MM > JOIN_M
        for p in (*a, g.midpoint(*a)):
            assert abs(1.2 - math.sqrt(1 - ((p[1] - 200) / MM) ** 2) - thick) <= UNEVEN_M + 0.001
        ends += [a[0], a[1]]
    assert all(math.dist(p, q) < 1e-6 for p, q in zip(ends[1:-1:2], ends[2:-1:2], strict=True))      # no slit between two pieces


def test_two_sides_of_the_box_are_two_walls_and_two_stretches_of_one_side_are_one():
    a, b = RIGHT
    cut = {"T1": ((a[0], at(1.2, 0.3)), (b[0], at(0.95, 0.3))), "T2": ((at(1.2, 0.3), a[1]), (at(0.95, 0.3), b[1])), "T3": BELOW}
    assert sorted(w.traces for w in got(cut)) == [("T1", "T2"), ("T3",)]
    assert next(w for w in got(cut) if "T1" in w.traces).walls == got({"T1": RIGHT})[0].walls


def test_the_wall_runs_up_to_the_end_of_the_one_beside_it():
    """The AI stopped 40 mm short of the straight wall: the pieces start where that wall ends."""
    a, b = BELOW
    wall, = got({"T1": ((at(0.04, 1.35), a[1]), (at(0.04, 1.0), b[1]))})
    assert min(p[0] for f, _ in wall.walls for p in f) == pytest.approx(at(0, 0)[0], abs=1e-6)


def test_the_wall_runs_on_as_far_as_both_its_faces_are_drawn():
    """The AI left 0.3 m out between its stretch and the straight wall: line and arc are drawn there. Where the line is not, nothing is held."""
    late = {"T1": ((at(0.3, 1.35), at(0.7, 1.35)), (at(0.3, 0.95), at(0.72, 0.7)))}
    start = lambda got: min(p[0] for w in got for f, _ in w.walls for p in f)                         # noqa: E731
    assert start(got(late)) == pytest.approx(at(0, 0)[0], abs=1e-6)
    broken = [s for s in STRAIGHT if s != UNDER] + [line(-2, 1.35, -0.1, 1.35), line(0.3, 1.35, 1.2, 1.35)]
    assert start(got(late, broken)) == pytest.approx(at(0.3, 0)[0], abs=1e-6)


def test_the_last_piece_runs_on_to_the_side_of_the_wall_it_meets():
    """Down to the lower wall, held whole to the box's corner: near it the arc is over 1 m off, yet no slit is left, and no piece is as short as a join."""
    low = line(-2, 1, 1.2, 1), line(-2, 1.35, 1.2, 1.35)
    wall, = got({"T1": (line(1.2, 0, 1.2, 0.98), line(1.0, 0, 0.3, 0.95))}, held=(TOP, low))
    ends = [p for a, _ in wall.walls for p in a]
    assert max(p[1] for p in ends) == pytest.approx(at(0, 1)[1], abs=1e-6)
    assert min(g.length(a) for a, _ in wall.walls) / MM > JOIN_M
    assert all(math.dist(p, q) < 1e-6 for p, q in zip(ends[1:-1:2], ends[2:-1:2], strict=True))


def test_a_door_swing_beside_a_wall_is_no_face_of_it():
    """A leaf of 0.9 m hung on a wall 0.1 m thick, open against nothing: the swing runs along the wall behind it, 0.3 m off."""
    behind = line(-1, 1.2, 1.5, 1.2)
    wall = line(0, -1, 0, 0), line(-0.1, -1, -0.1, 0)
    leaf = line(0, 0, 0, 0.9)
    swing = arc(0.9, 0, 90)
    trace = line(0, 1.2, 0.5, 1.2), line(0, 0.9, 0.5, 0.75)
    straight = [behind, *wall, leaf]
    assert got({"T1": trace}, straight, swing, held=(wall,)) == []
    side = line(-0.05, 0, -0.05, 1.2), line(-0.15, 0, -0.15, 1.2)                                     # and open against a wall: the swing meets it square
    assert got({"T1": trace}, [*straight, *side], swing, held=(wall, side)) == []


def test_the_round_end_of_a_bath_is_no_face_of_the_wall_behind_it():
    """A big bath, 1.1 m wide with a round end, along one wall and 0.1 m off the next: its far side goes on into no wall."""
    along = line(-3, -0.55, 0.75, -0.55), line(-3, -0.65, 0.75, -0.65)
    behind = line(0.75, -0.55, 0.75, 2)
    bath = [line(-1.2, -0.55, 0, -0.55), line(-1.2, 0.55, 0, 0.55), line(-1.2, -0.55, -1.2, 0.55)]
    trace = line(0.75, -0.25, 0.75, 0.25), line(0.53, -0.25, 0.53, 0.25)
    assert got({"T1": trace}, [*along, behind, *bath], arc(0.55, -90, 90), held=(along,)) == []


@pytest.mark.parametrize(("straight", "round_", "held", "why"), [
    ([*TOP, *LOW], ROUND, (TOP, LOW), "no line along the straight face"),
    (STRAIGHT, [], (TOP, LOW), "no arc along the other"),
    (STRAIGHT, arc(1.0, -90, 40), (TOP, LOW), "the arc stops in the room"),
    (STRAIGHT, ROUND, (TOP,), "the wall it should go on into is not held"),
    (STRAIGHT, arc(1.0, 0, 360), (TOP, LOW), "a whole circle"),
])
def test_what_is_no_boxed_wall_stays_not_measured(straight, round_, held, why):
    assert got({"T1": RIGHT}, straight, round_, held) == [], why


def test_a_wall_with_an_arc_on_both_faces_is_the_curved_walls_affair():
    both = [*arc(1.0, -90, 90), *arc(1.2, -90, 90)]
    trace = line(1.0, -0.2, 1.0, 0.2), line(1.2, -0.2, 1.2, 0.2)
    assert curved({"T1": trace}, both, SCALE) and got({"T1": trace}, [*TOP, *LOW], both) == []
