"""What one plan says of a stair (W1.352; architecture/design/bim-reader-job.md, "One staircase across the floors"). Drawn cases, invented sizes."""
from __future__ import annotations

import pytest

pytest.importorskip("numpy")
from bim.reader.job.stair_labels import TWO, Found
from bim.reader.job.stair_runs import levels, run_of
from bim.reader.job.stairs import Stair, Step, Word

GO, TURN = Step("go"), Step("turn")


def flight(n, y=0.0, x=0.0, width=0.9):
    return [((x, y + 0.25 * i), (x + width, y + 0.25 * i)) for i in range(n)]


def found(treads, steps=None, **more):
    ring = ((0.0, 0.0), (0.9, 0.0), (0.9, 3.0), (0.0, 3.0))
    s = Stair(tuple(treads), tuple(steps or [GO] * (len(treads) - 1)), ring, ())
    return Found((0.0, 0.0, 0.9, 3.0), s, **{"is_stair": True, "outline_sure": True, "doubts": (), **more})


def words(*numbers, x=0.45):
    return [Word(str(n), (x, 0.1 + 0.25 * i)) for i, n in enumerate(numbers)]


def test_a_straight_flight_with_its_numbers():
    r = run_of(found(flight(9)), words(*range(1, 9)), (1.0,))
    assert (round(r["width"], 3), round(r["going"], 3), r["treads"], r["numbers"], r["flights"], r["winders"], r["landings"], r["levels"]) == (0.9, 0.25, 9, tuple(range(1, 9)), 1, False, (), (1.0,))


@pytest.mark.parametrize("given", [(17,), (3, 4), (30, 45, 70), (1, 3, 5, 7)])
def test_numbers_that_do_not_follow_each_other_are_no_step_numbers(given):
    assert run_of(found(flight(9)), words(*given), ())["numbers"] == ()


def test_a_door_tag_beside_the_numbers_is_left_out_and_so_are_numbers_away_from_the_stair():
    assert run_of(found(flight(9)), [*words(5, 6, 7, 8), Word("30", (0.5, 2.0)), Word("9", (5.0, 5.0))], ())["numbers"] == (5, 6, 7, 8)


def test_more_numbers_than_treads_are_not_its_own():
    assert run_of(found(flight(4)), words(*range(1, 12)), ())["numbers"] == ()


def test_turns_between_two_flights():
    half = [GO] * 4 + [Step("turn", 0, 0.95)] + [GO] * 4
    r = run_of(found([*flight(5), *flight(5, x=1.0)], half), [], ())
    assert r["flights"] == 2 and r["landings"] == (0.95,) and not r["winders"]
    quarter = run_of(found([*flight(5), *flight(5, x=1.0)], [*[GO] * 4, TURN, *[GO] * 4]), [], ())
    assert quarter["landings"] == (None,) and not quarter["winders"]
    wound = run_of(found([*flight(5), *flight(6, x=1.0)], [*[GO] * 4, TURN, TURN, TURN, *[GO] * 3]), [], ())
    assert wound["winders"] and wound["landings"] == ()


def test_one_turned_line_at_the_foot_is_no_landing_and_two_are_winders():
    assert run_of(found(flight(9), [TURN, *[GO] * 7]), [], ())["landings"] == ()
    assert run_of(found(flight(9), [TURN, TURN, *[GO] * 6]), [], ())["winders"]


def test_another_row_at_its_end_is_handed_on():
    assert run_of(found(flight(9), doubts=(TWO,)), [], ())["goes_on"] and not run_of(found(flight(9), doubts=("else",)), [], ())["goes_on"]


def test_treads_that_gave_no_outline_are_handed_on_with_no_size():
    r = run_of(Found((0, 0, 1, 1), None, True, False, ("no row",), tuple(flight(5))), words(1, 2, 3), ())
    assert (r["box"], r["width"], r["going"], r["treads"], r["numbers"], r["sure"]) == ((0, 0, 1, 1), None, None, 5, (), True)


def test_a_stair_of_turns_alone_has_a_width_and_no_going():
    """A spiral, or winders from foot to head."""
    r = run_of(found(flight(9), [TURN] * 8), words(*range(1, 9)), ())
    assert round(r["width"], 3) == 0.9 and r["going"] is None and r["winders"]


def test_the_levels_a_plan_prints():
    assert levels(["Level 1: 23.65m", "Level -1: 20.10m", "Level 1: 23.65m", "FFL 87.42", "Door 2.31", "LEVEL 3 27.35 m", "area 14.70 m", "Level  19.385m", "Level: 21.80m"]) == (19.385, 20.1, 21.8, 23.65, 27.35, 87.42)


def test_a_landing_after_two_steps_still_parts_two_flights():
    """The stairs step counts no flight of so few treads; the landing says there is one."""
    r = run_of(found([*flight(2), *flight(8, x=1.0)], [GO, TURN, *[GO] * 7]), [], ())
    assert r["landings"] == (None,) and r["flights"] == 2
