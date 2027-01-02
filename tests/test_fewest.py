"""W1.558: the smallest set of walls that a floor has to do without, by halves."""
import random
from itertools import combinations

import pytest

from bim.reader.floor.fewest import fewest

NAMES = [f"T{n}" for n in range(1, 65)]


class Step:
    """A step that trips while any of these sets is whole: one wall alone, or two only where they meet."""

    def __init__(self, *faults):
        self.faults, self.tried = [frozenset(x) for x in faults], []

    def __call__(self, out):
        self.tried.append(out)
        return not any(f.isdisjoint(out) for f in self.faults)


@pytest.mark.parametrize("bad", ["T1", "T2", "T33", "T64"])
def test_one_wall_is_found_in_few_tries(bad):
    step = Step([bad])
    assert fewest(NAMES, step) == {bad} and len(step.tried) <= 13 and len({*step.tried}) == len(step.tried)


def test_what_the_fault_had_in_hand_is_tried_first():
    step = Step(["T40"])
    assert fewest(NAMES, step, first=["T40"]) == {"T40"} and len(step.tried) == 1
    assert fewest(NAMES, step, first=["R1", "T7"]) == {"T40"}


def test_of_two_that_trip_only_together_the_one_in_hand_goes_before_a_shorter_one():
    step = Step(["T3", "T40"])
    assert fewest(NAMES, step) == {"T3"} and fewest(NAMES, step, first=["T40"]) == {"T40"}


def test_two_causes_in_different_halves_are_both_left_out_and_nothing_else():
    assert fewest(NAMES, Step(["T3"], ["T60"])) == {"T3", "T60"}


def test_how_many_tries_it_takes_with_64_walls():
    """The numbers that reader-walls.md tells."""
    def tries(causes):
        out = []
        for c in causes:
            fewest(NAMES, step := Step(*([x] for x in c)))
            out.append(len(step.tried))
        return round(sum(out) / len(out)), max(out)
    assert tries([(x,) for x in NAMES]) == (10, 13) and tries(combinations(NAMES, 2)) == (17, 23)


def test_of_two_walls_that_trip_only_together_the_cheaper_one_goes():
    assert fewest(NAMES, Step(["T5", "T50"])) == {"T5"}


def test_a_fault_that_no_wall_has_part_in_is_told_after_one_try():
    step = Step([])
    step.faults = [frozenset(["the scale"])]
    assert fewest(NAMES, step) is None and len(step.tried) == 1
    assert fewest([], step) is None


def test_a_fault_that_comes_back_with_less_left_out_is_no_answer():
    def ends(out):
        return len(out) > 40
    got = fewest(NAMES, ends)
    assert got is None or ends(got)


def test_time_that_runs_out_goes_through():
    def ends(out):
        raise TimeoutError
    with pytest.raises(TimeoutError):
        fewest(NAMES, ends)


def test_nothing_is_left_out_that_the_floor_can_be_read_with():
    r = random.Random(1)
    for _ in range(200):
        step = Step(*(r.sample(NAMES, r.choice([1, 1, 2, 3])) for _ in range(r.randint(1, 4))))
        got = fewest(NAMES, step)
        assert step(got) and not any(step(got - {x}) for x in got)
