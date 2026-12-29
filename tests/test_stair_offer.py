"""The opening a stair makes, offered to the BIM model (W1.326). The floor of `test_bim_holes.py`: the west room 3.0 x 4.0 m on two storeys, storey 01 drawn 20 m
east of storey 00; the stairs are drawn here with made-up sizes.
Design: architecture/design/bim-reader-job.md, "Stairs and their openings"."""
from __future__ import annotations

from dataclasses import replace

import pytest

pytest.importorskip("numpy")  # needs the bim dependency group: uv sync --group bim
from bim.bimmodel import Basis  # noqa: E402
from bim.bimmodel import quantities as qty  # noqa: E402
from bim.reader.job.stair_labels import LOOKS, ROW, SIDE, SIGN, settle  # noqa: E402
from bim.reader.job.stair_offer import Below, offer, opening  # noqa: E402
from tests.test_bim_holes import DX, EYE, house  # noqa: E402
from tests.test_stair_labels import at as place_of  # noqa: E402
from tests.test_stairs import arrow, flight  # noqa: E402

WIDE, GOING = 0.9, 0.25


def stair(x=0.5, y=0.5, n=9, **said):
    """A straight flight with its arrow, as both looks give it."""
    treads = flight(n, GOING, WIDE, (x, y), rails=False)
    place, words = place_of(treads)
    found, = settle(place, [words, words], treads + arrow(n, GOING, x + WIDE / 2, y))
    return replace(found, **said)


def asks(m, ids):
    return [m.questions[i].cause for i in ids]


LOW = Below("00", [stair()], (-DX, 0.0))


def test_a_sure_stair_over_a_stair_opens_its_floor_and_the_ceiling_below():
    m = house()
    holes, asked = offer(m, "01", [stair(DX + 0.5)], EYE, LOW)
    assert asked == [] and holes == list(m.holes)
    size = 8 * GOING * WIDE
    assert qty.floor_area(m, "R3").number == pytest.approx(12 - size) and qty.ceiling_area(m, "R1").number == pytest.approx(12 - size)
    assert m.holes[holes[0]].basis is Basis.SCALED


def test_the_lower_plan_stops_at_the_cut_line_and_is_the_same_stair():
    m = house()
    assert offer(m, "01", [stair(DX + 0.5)], EYE, replace(LOW, found=[stair(n=5)]))[0]


@pytest.mark.parametrize("here, below, said", [
    ({"outline_sure": False, "doubts": (LOOKS,)}, LOW, LOOKS),
    ({"is_stair": False, "outline_sure": False, "doubts": (SIGN,)}, LOW, "Is this a stair?"),
    ({}, replace(LOW, shift=None), "how storey 00 stands under this one is not known"),
    ({}, replace(LOW, found=[]), "none was found under it"),
])
def test_what_is_not_sure_is_a_question_with_its_place_and_no_hole(here, below, said):
    m = house()
    holes, asked = offer(m, "01", [stair(DX + 0.5, **here)], EYE, below)
    assert holes == [] and not m.holes
    cause, = asks(m, asked)
    assert said in cause and "(near 20.9, 1.5)" in cause


def test_a_stair_beside_the_one_below_is_not_over_it():
    m = house()
    holes, asked = offer(m, "01", [stair(DX + 1.9)], EYE, LOW)
    assert not holes and len(asked) == 2


def test_a_hole_the_validator_refuses_is_a_question():
    m = house()
    holes, asked = offer(m, "01", [stair(DX - 0.4)], EYE, replace(LOW, found=[stair(-0.4)]))
    assert not holes and "was refused" in asks(m, asked)[0]


def test_a_stair_below_with_none_here_is_a_question():
    m = house()
    holes, asked = offer(m, "01", [], EYE, LOW)
    assert not holes and "none was found on this one" in asks(m, asked)[0]


def test_a_stair_below_with_none_here_is_a_question_too_where_the_two_plans_cannot_be_laid_over_each_other():
    m = house()
    holes, asked = offer(m, "01", [], EYE, Below("00", [stair()], None))
    assert holes == [] and len(asked) == 1 and "on that plan" in asks(m, asked)[0]


def test_something_that_is_no_stair_does_not_answer_for_the_stair_below():
    m = house()
    here = [replace(stair(), stair=None, is_stair=False, outline_sure=False, doubts=(ROW,))]
    holes, asked = offer(m, "01", here, EYE, Below("00", [stair()], None))
    assert holes == [] and [w for w in ("Is this a stair?", "on that plan") if any(w in c for c in asks(m, asked))] == ["Is this a stair?", "on that plan"]


def test_two_stairs_below_and_one_here_leave_none_out_where_the_two_plans_cannot_be_laid_over_each_other():
    m = house()
    two = [stair(), stair(2.0)]
    holes, asked = offer(m, "01", [stair(DX + 0.5)], EYE, Below("00", two, None))
    said = asks(m, asked)
    assert holes == [] and sum("on that plan" in c for c in said) == 2 and len(said) == 3
    assert not any("on that plan" in c for c in asks(m, offer(m, "01", [stair(DX + 0.5)], EYE, Below("00", two[:1], None))[1]))


def test_a_well_that_does_not_lie_on_the_outline_is_a_question_and_no_hole():
    m = house()
    f = stair(DX + 0.5)
    off = replace(f, stair=replace(f.stair, well=((DX + 1.6, 1.0), (DX + 1.8, 1.0), (DX + 1.8, 2.0), (DX + 1.6, 2.0))))
    holes, asked = offer(m, "01", [off], EYE, LOW)
    assert holes == [] and "space between its flights could not be measured" in asks(m, asked)[0]


def test_on_the_lowest_storey_no_stair_makes_a_hole_and_one_not_sure_is_asked_about():
    m = house()
    assert offer(m, "00", [stair()], EYE, None) == ([], [])
    assert len(offer(m, "00", [stair(is_stair=False, outline_sure=False)], EYE, None)[1]) == 1


def test_on_the_lowest_storey_a_stair_whose_outline_is_not_sure_is_asked_about():
    m = house()
    holes, asked = offer(m, "00", [stair(outline_sure=False, doubts=(LOOKS,))], EYE, None)
    assert holes == [] and len(asked) == 1 and LOOKS in asks(m, asked)[0]


def test_a_stair_with_no_outline_is_asked_about_beside_one_that_is_sure():
    m = house()
    lost = replace(stair(2.0), stair=None, box=(2.0, 0.5, 2.9, 2.5), is_stair=False, outline_sure=False, doubts=(ROW,))
    _, asked = offer(m, "00", [stair(), lost], EYE, None)
    assert len(asked) == 1 and "near 2.5, 1.5" in asks(m, asked)[0]


def test_a_place_with_no_outline_at_all_is_asked_about_on_the_lowest_storey_too():
    m = house()
    holes, asked = offer(m, "00", [replace(stair(), stair=None, is_stair=False, outline_sure=False, doubts=(ROW,))], EYE, None)
    assert holes == [] and len(asked) == 1 and "near" in asks(m, asked)[0] and ROW in asks(m, asked)[0]


def test_the_opening_of_a_stair_that_turns_back_takes_its_well_in():
    up, down = flight(5, rails=False), flight(5, at=(1.2, 0.0), rails=False)
    place, said = place_of(up + down, [(((0.92, 0.0), (0.92, 1.0)), SIDE), (((1.18, 0.0), (1.18, 1.0)), SIDE), (((0, 1.9), (2.1, 1.9)), SIDE)])
    s = settle(place, [said, said], [o.line for o in place.lines])[0].stair
    assert s.well and s.area == pytest.approx(1.9 * 2.1 - 1.0 * 0.3)
    ring = opening(s)
    assert len(ring) == 4 and {(round(x, 3), round(y, 3)) for x, y in ring} == {(0, 0), (0, 1.9), (2.1, 1.9), (2.1, 0)}
