"""Scratch (W1.232): small made-up cases for each slip met on the real plan. Run: python proto/w1232/cases.py"""
from __future__ import annotations

import math

from build import Lines, boxed, square_cut, traced


def drawn(*segs):
    lines = Lines.__new__(Lines)
    lines.all = [((a, b), (c, d)) for a, b, c, d in segs]
    return lines


def test_a_face_drawn_in_pieces_is_one_line_through_them_all():
    """One short piece leans a little; run on over the whole wall it made the wall's thickness run by 8 mm."""
    page = drawn((10, 0, 10, 60), (10, 80, 10, 160), (12.8, 0, 12.8, 20), (12.82, 60, 12.86, 100),
                 (12.8, 120, 12.8, 160), (10, 0, 12.8, 0), (10, 160, 12.8, 160))
    faces, _ = traced({"face_a": [100, 0, 100, 1600], "face_b": [128, 0, 128, 1600]}, page, [])
    a, b = faces
    assert abs(math.dist(a[0], b[0]) - math.dist(a[1], b[1])) * 50 < 5


def test_a_wall_that_is_nearly_all_door_is_measured_on_its_stubs():
    page = drawn((0, 10, 2.5, 10), (0, 12, 1.6, 12), (0, 0, 0, 30), (20, 0, 20, 30))
    faces, note = traced({"face_a": [0, 100, 200, 100], "face_b": [0, 120, 200, 120]}, page, [])
    assert faces is not None and note == ""
    assert math.dist(*faces[0]) == 20.0


def test_a_strip_that_runs_into_another_is_cut_square():
    a, b = square_cut(((11.7, 0), (11.7, 60)), ((0, 0), (0, 60)), [[(-2, 57), (8, 57), (8, 200), (-2, 200)]])
    assert a == ((11.7, 0), (11.7, 57)) and b == ((0, 0), (0, 57))


def test_a_pier_beside_a_wall_that_leans_leaves_no_slit():
    page = drawn((10, 0, 10.1, 100), (14, 40, 14, 60), (10, 40, 14, 40), (10, 60, 14, 60))
    wall = [(8, 0), (10.001, 0), (10.101, 100), (8.1, 100)]
    pier = boxed((10, 40, 14, 60), page, [wall])
    assert min(p[0] for p in pier) <= 10.03


def test_an_end_stops_at_a_line_square_across_not_at_a_hatch_line():
    page = drawn((0, 10, 50, 10), (0, 14, 50, 14), (0.4, 0, 0.4, 30), (50, 0, 50, 30), (-8, 20, 8, 4))
    faces, _ = traced({"face_a": [0, 100, 500, 100], "face_b": [0, 140, 500, 140]}, page, [])
    assert faces[0][0] == (0.4, 10) and faces[1][0] == (0.4, 14)


if __name__ == "__main__":
    for name, case in list(globals().items()):
        if name.startswith("test_"):
            try:
                case()
                print("pass", name)
            except (AssertionError, TypeError) as e:
                print("FAIL", name, repr(e))
