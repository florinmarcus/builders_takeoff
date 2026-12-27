"""W1.268: the scratch wall scorer, on made-up floors."""
import importlib.util
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("w1268_score", Path(__file__).parents[1] / "proto/w1268/score.py")
sc = importlib.util.module_from_spec(spec)
sys.modules["w1268_score"] = sc
spec.loader.exec_module(sc)
W = sc.Wall
BOX = [(0, 0), (10, 0), (10, 6), (0, 6)]


def outside(corners=BOX, thick=0.3, printed=None, court=False):
    return sc.ring_walls(corners, printed, thick, "O1", court)


def test_an_outer_line_is_measured_on_its_centre_line_whichever_way_it_goes_round():
    for corners in (BOX, BOX[::-1]):
        assert sc.total(sc.lay(outside(corners)), True) == pytest.approx(32 - 4 * 0.3, abs=0.01)


def test_a_courtyard_is_measured_outward_and_a_step_changes_nothing():
    assert sc.total(sc.lay(outside(court=True)), True) == pytest.approx(32 + 4 * 0.3, abs=0.01)
    step = [(0, 0), (10, 0), (10, 4), (8, 4), (8, 6), (0, 6)]
    assert sc.total(sc.lay(outside(step)), True) == pytest.approx(32 - 4 * 0.3, abs=0.01)


def ring(across, up):
    """Four held walls; the two pairs start and stop this far inside the outer corner."""
    return [W("W1", True, (across, .15), (10 - across, .15), .3), W("W2", True, (across, 5.85), (10 - across, 5.85), .3),
            W("W3", True, (.15, up), (.15, 6 - up), .3), W("W4", True, (9.85, up), (9.85, 6 - up), .3)]


@pytest.mark.parametrize("ends", [(0, .3), (.3, 0), (.15, .15), (0, 0), (0, .15)])
def test_however_the_held_walls_meet_at_a_corner_the_girth_is_the_same(ends):
    assert sc.total(sc.lay(ring(*ends)), True) == pytest.approx(30.8, abs=0.1)


def test_a_corner_left_open_is_not_filled():
    assert sc.total(sc.lay(ring(.3, .3)), True) == pytest.approx(2 * 9.4 + 2 * 5.4, abs=0.1)


def test_an_inside_wall_that_runs_to_the_middle_of_an_outside_one_stops_at_its_face():
    walls = [*ring(0, .3), W("I1", False, (5, .15), (5, 5.85), .1)]
    assert sc.total(sc.lay(walls), False) == pytest.approx(5.4, abs=0.03)


def test_a_printed_length_wins():
    assert sc.total(sc.lay(outside(printed=[11000, None, None, None])), True) == pytest.approx(31.8, abs=0.01)


def test_no_length_is_counted_twice_and_a_wall_stops_in_the_one_it_meets():
    long, on_it = W("A", False, (0, 0), (5, 0), .1), W("B", False, (1, 0), (3, 0), .1)
    across = W("C", False, (2, -1), (2, 1), .1)
    assert sc.total(sc.lay([long, on_it, across]), False) == pytest.approx(5 + 1.9, abs=0.03)


def test_missed_extra_and_the_cause_go_by_place():
    truth = [*outside(), W("I1", False, (3, .3), (3, 5.7), .1), W("I2", False, (6, .3), (6, 5.7), .1),
             W("I3", False, (8, .3), (8, 5.7), .1), W("I4", False, (4.5, .3), (4.5, 5.7), .1)]
    ours = [*outside(), W("W5", False, (3.1, .3), (3.1, 5.7), .1), W("W6", True, (6, .3), (6, 5.7), .1),
            W("W7", False, (1, 1), (2, 1), .1)]
    got = sc.compare(ours, truth, offered=[W("T1", True, (8, .3), (8, 5.7), .1)],
                     refused=[W("H1", True, (4.5, .3), (4.5, 5.7), .1)], asked=[(8, 0.3)])
    inside = got["inside"]
    assert inside["found_m"] == pytest.approx(5.4, abs=0.01)
    assert inside["causes"] == pytest.approx({"held as the other kind": 5.4, "called no wall": 5.4,
                                              "offered, not held": 5.4, "nothing there": 0}, abs=0.01)
    assert inside["missed_asked_m"] == pytest.approx(1.0, abs=0.03)
    assert inside["extra_at"] == pytest.approx({"W7": 1.0})
    assert got["outside"]["missed_m"] == 0 and got["outside"]["extra_at"] == pytest.approx({"W6": 5.4}, abs=0.01)


def test_a_wall_across_is_not_beside():
    assert sc.beside(sc.Bit(W("a", False, (0, 0), (4, 0), .1), (2, 0), .02), [W("b", False, (2, -1), (2, 1), .1)]) is None
