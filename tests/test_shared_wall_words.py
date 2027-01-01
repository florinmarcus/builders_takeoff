"""The lines of the walls say what they cannot tell apart: a wall shared with a neighbour (W1.530; design: architecture/design/run.md, "Outside walls in the draft").
Words alone: no number, no question and no doubt. Every house is drawn by code, every value made up."""
from __future__ import annotations

from bim.joblist import lines as li
from tests import joblist_house as h
from tests.test_outside_in_draft import F, G, drafted, short, storeys

OUTSIDE = "a wall shared with a neighbour is counted in, if this floor has one"
INSIDE = "a wall between two houses of the same job is counted in, if there is one"


def hows(of):
    return [(x.line.storey, x.line.item, x.how) for x in drafted(of).lines]


def test_a_closed_ring_says_it_on_both_its_lengths():
    got = {(st, item): how for st, item, how in hows(storeys()) if OUTSIDE in how}
    assert set(got) == {(st, item) for st in (G, F) for item in (li.OUTSIDE_WALL, li.ROUND)}


def test_an_open_ring_says_it_on_its_one_length():
    got = {item for st, item, how in hows(storeys(short(h.upper()))) if st == F and OUTSIDE in how}
    assert got == {li.OUTSIDE_WALL}


def test_the_length_of_the_inside_walls_says_the_other_half_and_no_other_line_says_either():
    of = hows(storeys())
    assert {item for _, item, how in of if INSIDE in how} == {li.INSIDE_WALL} and all(INSIDE in how for _, item, how in of if item == li.INSIDE_WALL)
    assert all(how.count(OUTSIDE) + how.count(INSIDE) == (item in (li.INSIDE_WALL, li.OUTSIDE_WALL, li.ROUND)) for _, item, how in of)
