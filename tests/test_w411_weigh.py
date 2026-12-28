"""The rough weighing of jobs by money (W4.11): invented lines."""
import pytest

from proto.w411.weigh import REST, points, shares, step


def line(node, unit, quantity):
    return {"node": node, "unit": unit, "quantity": quantity}


def test_a_kind_with_no_points_stops_it_and_is_never_nothing():
    with pytest.raises(KeyError):
        points("int_wall.block", "t")
    with pytest.raises(KeyError):
        points("no_such_family.block", "m2")


def test_its_own_points_go_before_its_familys():
    assert points("floor_finish.timber_skirting_m", "m") != points("floor_finish.skirting_paint_m", "m")
    assert points("floor_finish.any_other_m", "m") == points("floor_finish.timber_skirting_m", "m")


@pytest.mark.parametrize("node, unit, want", [
    ("ext_wall.brick", "m2", "outside wall areas"),
    ("ext_wall.lintel_nr", "nr", "windows, outside doors"),
    ("ext_wall.coping_m", "m", REST),
    ("alter.make_good_wall_m2", "m2", "wall finishes"),
    ("floor_finish.timber_skirting_m", "m", "rooms and inside doors"),
    ("low_floor.edge_insulation", "m", "foundations"),
    ("stair.timber_nr", "nr", REST),
])
def test_the_step_that_gives_a_line_its_number(node, unit, want):
    assert step(node, unit) == want


def test_a_big_job_counts_no_more_than_a_small_one():
    small = [line("int_wall.block", "m2", 1), line("roof_cover.slate", "m2", 0)]
    big = [line("int_wall.block", "m2", 0), line("roof_cover.slate", "m2", 500)]
    s = shares({"a": small, "b": big})
    assert s["inside wall areas"] == s["roof"] == 0.5 and sum(s.values()) == pytest.approx(1)
