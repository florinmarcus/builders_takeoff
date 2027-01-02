"""What the stops ask of a part of a job, and what they take (W1.543; design: architecture/design/part-of-a-job.md). Every name and size is invented."""
from __future__ import annotations

import pytest

from bim.joblist import held as hh
from bim.joblist.scope import PartSaid
from bim.run import part
from bim.run.gates import Floor, Page, Refused
from tests import joblist_house as d
from tests.test_part_of_job import three_on_the_right
from tests.test_run_parts import F, G
from tests.test_shared_sides import AT

ROOMS = [{"place": "5.70 m2 at 6.50;1.00", "called": "Store, 5.70 m2", "at": [6.5, 1.0]}, {"place": "9.00 m2 at 2.00;2.00", "called": "a space with no name read, 9.00 m2", "at": [2.0, 2.0]}]
QUESTION = part.asked({"rooms": ROOMS}, True)
FLOORS = [Floor(n, Page(f"{n}.pdf", 1), (0, 0, 1, 1), "P-1") for n in (G, F)]


def test_the_first_stop_says_whether_all_of_it_is_theirs():
    assert part.not_my_floors({}, FLOORS) is None and part.not_my_floors({"only_a_part": False}, FLOORS) is None
    assert part.not_my_floors({"only_a_part": True}, FLOORS) == () and part.not_my_floors({"only_a_part": True, "not_my_floors": [F]}, FLOORS) == (F,)


@pytest.mark.parametrize(("got", "words"), [
    ({"only_a_part": "yes"}, "not true or false"), ({"not_my_floors": [F]}, "only_a_part is not true"), ({"only_a_part": True, "not_my_floors": "x"}, "must be a list"),
    ({"only_a_part": True, "not_my_floors": ["Loft"]}, "no floor of this answer"), ({"only_a_part": True, "not_my_floors": [F, G]}, "names every floor")])
def test_a_first_answer_that_cannot_be_is_refused(got, words):
    with pytest.raises(Refused, match=words):
        part.not_my_floors(got, FLOORS)


def test_the_question_numbers_each_room_and_an_answer_goes_by_its_place():
    assert [x["room"] for x in QUESTION["rooms"]] == [1, 2] and part.asked({"rooms": ROOMS}, False) == {} and part.asked({"rooms": []}, True) == {}
    a, b = (x["place"] for x in ROOMS)
    assert part.taken({**AT, "not_mine": [a]}, G, QUESTION) == PartSaid(((6.5, 1.0),), ((2.0, 2.0),))
    assert part.taken({**AT, "not_mine": "none"}, G, QUESTION) == PartSaid((), ((6.5, 1.0), (2.0, 2.0))) and part.taken(AT, G, QUESTION) is None
    assert part.typed({"not_mine": [b]}, part.taken({"not_mine": [b]}, G, QUESTION), QUESTION) == " Not your work here, as you said: a space with no name read, 9.00 m2."
    assert "Nobody said which of its rooms are not yours" in part.typed({}, None, QUESTION) and part.typed({}, None, {}) == ""


@pytest.mark.parametrize(("bad", "words"), [(["1"], "not by its number or name"), (["Store"], "what stands there is no room"), ([1], "not by its number or name"), ("all", "is no answer"), ("Kitchen", "what stands there is no answer"), ([], "is no answer"), ({"1": "x"}, "is no answer")])
def test_an_answer_that_cannot_be_is_refused(bad, words):
    with pytest.raises(Refused, match=words):
        part.taken({**AT, "not_mine": bad}, G, QUESTION)


def test_rooms_given_where_nobody_was_asked_are_refused():
    with pytest.raises(Refused, match="no room was asked about here"):
        part.taken({**AT, "not_mine": "none"}, G, {})


def test_each_listed_room_is_asked_about_by_its_place_from_the_top_of_the_plan_down():
    got = part.seen(hh.hold([hh.Reading(G, three_on_the_right(), d.doors(), 50, "P-1")]), G)
    assert len(got) == 4 == len({x["place"] for x in got}) and [round(x["at"][1]) for x in got] == sorted((round(x["at"][1]) for x in got), reverse=True)
    assert {x["called"].split(",")[0] for x in got} == {"Kitchen + Dining Room", "Utility", "Store", "Garage"}


def test_the_first_sheet_names_what_is_out_floor_by_floor():
    a, b = (1.0, 1.0), (2.0, 2.0)
    said, = part.notes(("Loft",), {G: PartSaid((a,), (b,)), F: PartSaid((a, b), ()), "Second floor": PartSaid((), (a,))})
    assert said.startswith("ONLY YOUR PART") and "Not your work, and not read, so its amounts are not known: Loft." in said
    assert f"No room is yours on: {F}. So its outside walls are not in your part either" in said and f"Some rooms are not yours on: {G}." in said and "Second floor" not in said
    assert part.notes(None, {}) == []
    held, = part.notes((), {F: PartSaid((a, b), ()), "Loft": PartSaid((a,), ())}, {F: "about 36.0 m2 and about 4.0 m2"})
    assert f"No room is yours on: Loft. So its outside walls" in held and f"No room is yours on: {F}" not in held
    assert f"On {F} none of the rooms we found is yours, but about 36.0 m2 and about 4.0 m2 there is in no room and may be yours: measure it by hand." in held
    assert f"The outside walls of {F} are on the sheet 'Not in this draft'." in held
    for none in ({}, {G: PartSaid((), (a, b))}):                                 # nobody left anything out: no word of "your part"
        assert part.notes((), none) == [part.NONE_LEFT_OUT]
