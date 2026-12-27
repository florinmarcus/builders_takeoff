"""The rooms scorer sees two counted rooms in one space held as sure under one name (W1.250). Made-up rows, standard library only."""
from __future__ import annotations

import pytest

from proto.w1236.merged import merged_with_no_flag

GROUP = {i: {i} for i in "abc"}


def held(names=("Bath",), basis="calculated"):
    return {"R1": {"names": list(names), "outline_basis": basis}}


def row(i, room="R1"):
    return {"id": i, "room": room}


def test_a_bathroom_that_runs_into_the_hall_is_a_wrong_area_with_no_flag():
    # W1.249: one name, two counted rooms, held as sure; it was only "not held"
    assert merged_with_no_flag([row("a"), row("b"), row("c", None)], held(), GROUP) == {"R1": ["a", "b"]}


@pytest.mark.parametrize("rows, rooms, group, why", [
    ([row("a")], held(), GROUP, "one counted room"),
    ([row("a"), row("b")], held(basis="assumed"), GROUP, "held as assumed: flagged"),
    ([row("a"), row("b")], held(("Bath", "Hall")), GROUP, "two names: the BIM model asks"),
    ([row("a"), row("b")], held(()), GROUP, "no name: the BIM model asks"),
    ([row("a"), row("b")], held(), {"a": {"a", "b"}, "b": {"a", "b"}}, "the count says they are open to each other"),
])
def test_what_is_flagged_or_right(rows, rooms, group, why):
    assert merged_with_no_flag(rows, rooms, group) == {}, why
