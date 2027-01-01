"""The table by house: net, gross, and what of the gross was warned of (W1.551; design: architecture/design/evals.md, "The table by house").
Every size is invented, and each sum is worked out by hand beside it. 1:50, so 20 mm of the page is 1 m."""
from __future__ import annotations

import json

import pytest

from evals import net_gross as ng

F = "Ground floor"


def box(x, y, wide, high):
    """A rectangle in metres from the top left, as mm of the page."""
    return [[20 * a, 20 * b] for a, b in ((x, y), (x + wide, y), (x + wide, y + high), (x, y + high))]


def true(i, x, y, wide, high, kind="floor", m2=None):
    return {"id": i, "kind": kind, "m2": None if kind == "not_measured" else m2 or wide * high, "outline_mm": box(x, y, wide, high), "holes_mm": []}


def ours(i, x, y, wide, high, *asks, m2=None):
    return {"id": i, "m2": m2 or wide * high, "outline_mm": box(x, y, wide, high), "holes_mm": [], "asks": list(asks)}


def measure(*spaces, house="P-999", floor=F):
    return {"form": ng.TRUTH, "houses": {house: {"floors": [{"floor": floor, "scale": 50, "spaces": list(spaces)}]}}}


def reading(*lines, house="P-999", floor=F, **more):
    return {"form": ng.OURS, "houses": {house: {"floors": [{"floor": floor, "lines": list(lines), **more}]}}}


def score(spaces, lines, **more):
    got, = ng.score(measure(*spaces), reading(*lines, **more))
    return got


def parts(x):
    return tuple(round(v, 3) for v in (x.over, x.under, x.missed, x.net, x.gross, x.warned, x.small, x.silent))


CASES = {
    # what: (true, ours, more), (over, under, missed, net, gross, warned, small, silent)
    "two rooms run together: 20 over 12 and 7, one row, 1 too many of 19, 5.3%": (
        ([true("G1", 0, 0, 4, 3), true("G2", 4, 0, 3.5, 2)], [ours("R1", 0, 0, 7.5, 3, m2=20.0)], {}), (1, 0, 0, 1, 1, 0, 0, 1)),
    "a space that is no room": (([], [ours("R1", 0, 0, 1.5, 1)], {}), (1.5, 0, 0, 1.5, 1.5, 0, 0, 1.5)),
    "the same with a question on what it is": (([], [ours("R1", 0, 0, 1.5, 1, "walked")], {}), (1.5, 0, 0, 1.5, 1.5, 1.5, 0, 0)),
    "a stair counted as floor": (([true("G1", 0, 0, 2, 2, "no_floor")], [ours("R1", 0, 0, 2, 2)], {}), (4, 0, 0, 4, 4, 0, 0, 4)),
    "a missed room": (([true("G1", 0, 0, 2, 2)], [], {}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "a missed room that the draft names as not counted": (([true("G1", 0, 0, 2, 2)], [], {"left_out": [{"id": "R9", "outline_mm": box(0, 0, 1.2, 2)}]}), (0, 0, 4, -4, 4, 4, 0, 0)),
    "one whose named space covers less than half of it": (([true("G1", 0, 0, 2, 2)], [], {"left_out": [{"id": "R9", "outline_mm": box(0, 0, 0.9, 2)}]}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "a missed room, and a question at a point in it": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [20, 20]}]}), (0, 0, 4, -4, 4, 4, 0, 0)),
    "a question at a point beside it": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [60, 20]}]}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "two missed rooms, 4 and 6, and a question with an amount of 7": (
        ([true("G1", 0, 0, 2, 2), true("G2", 2, 0, 3, 2)], [], {"amounts": [{"kind": "unfilled", "m2": 7.0}]}), (0, 0, 10, -10, 10, 7, 0, 3)),
    "an amount of 30 warns of no more than is missed": (([true("G1", 0, 0, 2, 2)], [], {"amounts": [{"kind": "unfilled", "m2": 30.0}]}), (0, 0, 4, -4, 4, 4, 0, 0)),
    "two of ours on one true room, 9 and 2 of 12, a question on one of them": (
        ([true("G1", 0, 0, 4, 3)], [ours("R1", 0, 0, 3, 3), ours("R2", 3, 0, 1, 2, "side")], {}), (0, 1, 0, -1, 1, 1, 0, 0)),
    "a space that lies on a room by 9% only touches it": (
        ([true("G1", 0, 0, 2, 2)], [ours("R1", 1.82, 0, 2, 2)], {}), (4, 0, 4, 0, 8, 0, 0, 8)),
    "one that lies on it by 11% is that room": (([true("G1", 0, 0, 2, 2)], [ours("R1", 1.78, 0, 2, 2, m2=5.0)], {}), (1, 0, 0, 1, 1, 0, 0, 1)),
    "a room covered by 49% is missed": (
        ([true("G1", 0, 0, 4, 4), true("G2", 4, 0, 2, 2)], [ours("R1", 0, 0, 4.98, 4, m2=16.0)], {}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "a room covered by 51% is in that row: 16 of 20": (
        ([true("G1", 0, 0, 4, 4), true("G2", 4, 0, 2, 2)], [ours("R1", 0, 0, 5.02, 4, m2=16.0)], {}), (0, 4, 0, -4, 4, 0, 0, 4)),
    "0.4 of 10, 4% and under 1 m2, is small": (([true("G1", 0, 0, 5, 2)], [ours("R1", 0, 0, 5, 2, m2=10.4)], {}), (0.4, 0, 0, 0.4, 0.4, 0, 0.4, 0)),
    "0.6 of 10, 6%, is silent": (([true("G1", 0, 0, 5, 2)], [ours("R1", 0, 0, 5, 2, m2=10.6)], {}), (0.6, 0, 0, 0.6, 0.6, 0, 0, 0.6)),
    "1.2 of 30, 4% and over 1 m2, is silent": (([true("G1", 0, 0, 6, 5)], [ours("R1", 0, 0, 6, 5, m2=31.2)], {}), (1.2, 0, 0, 1.2, 1.2, 0, 0, 1.2)),
    "over and under that cancel: net 0, gross 10": (
        ([true("G1", 0, 0, 5, 4), true("G2", 5, 0, 5, 4)], [ours("R1", 0, 0, 5, 4, m2=25.0), ours("R2", 5, 0, 5, 4, m2=15.0)], {}), (5, 5, 0, 0, 10, 0, 0, 10)),
    "a floor that stopped is missed whole, and told": (([true("G1", 0, 0, 2, 2)], [], {"told": "step 05 rooms"}), (0, 0, 4, -4, 4, 4, 0, 0)),
}


@pytest.mark.parametrize("case", CASES)
def test_each_drawn_case_gives_the_sum_by_hand(case):
    (spaces, lines, more), want = CASES[case]
    assert parts(score(spaces, lines, **more)) == want


@pytest.mark.parametrize("kind", ["finish", "ceiling", "status", "ask apart", "no_name", "open_plan", "level", "at_hole", "no_stair", "ring_bodies"])
def test_a_question_that_stands_there_anyway_or_moves_no_floor_warns_of_nothing(kind):
    assert score([true("G1", 0, 0, 5, 4)], [ours("R1", 0, 0, 5, 4, kind, m2=25.0)]).silent == 5


def test_a_kind_nobody_knows_stops_the_count():
    with pytest.raises(ng.Stopped, match="wobble"):
        score([true("G1", 0, 0, 5, 4)], [ours("R1", 0, 0, 5, 4, "wobble")])


def test_what_lies_on_ground_nobody_measured_is_taken_out_and_told():
    """Ours is 6 x 2 m: 4 m of it on the room, 2 m on ground not measured."""
    x = score([true("G1", 0, 0, 4, 2), true("G2", 4, 0, 4, 2, "not_measured")], [ours("R1", 0, 0, 6, 2)])
    assert parts(x) == (0, 0, 0, 0, 0, 0, 0, 0) and round(x.aside, 3) == 4


def test_a_measured_room_wins_where_it_lies_on_such_ground():
    x = score([true("G1", 0, 0, 4, 2), true("G2", 2, 0, 4, 2, "not_measured")], [ours("R1", 0, 0, 4, 2)])
    assert parts(x) == (0, 0, 0, 0, 0, 0, 0, 0) and x.aside == 0


def test_beside_it_stand_the_rooms_run_together_and_the_questions_on_what_was_right():
    x = score([true("G1", 0, 0, 4, 3), true("G2", 4, 0, 4, 2), true("G3", 0, 5, 2, 2)], [ours("R1", 0, 0, 8, 3, m2=20.0), ours("R2", 0, 5, 2, 2, "side")])
    assert (x.joined, x.asked_though_right) == (1, 1)


def test_a_floor_and_a_house_that_were_not_read_are_missed_whole():
    got = ng.score(measure(true("G1", 0, 0, 2, 2)), {"form": ng.OURS, "houses": {}})
    assert [parts(x) for x in got] == [(0, 0, 4, -4, 4, 0, 0, 4)]
    with pytest.raises(ng.Stopped, match="First floor"):                     # a floor that the measure does not have
        ng.score(measure(true("G1", 0, 0, 2, 2)), reading(ours("R1", 0, 0, 2, 2), floor="First floor"))


def test_a_house_the_measure_does_not_have_or_a_floor_named_twice_stops_it():
    one, two = measure(true("G1", 0, 0, 2, 2)), reading(ours("R1", 0, 0, 2, 2))
    with pytest.raises(ng.Stopped, match="P-998"):
        ng.score(one, reading(ours("R1", 0, 0, 2, 2), house="P-998"))
    for x in (one, two):
        floors = x["houses"]["P-999"]["floors"]
        floors.append(floors[0])
        with pytest.raises(ng.Stopped, match="twice"):
            ng.score(one, two)
        floors.pop()
    assert parts(ng.score(one, two)[0]) == (0,) * 8


@pytest.mark.parametrize("wrong", [{"form": "other"}, {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": F, "lines": [ours("R1", 0, 0, 2, 2), ours("R1", 2, 0, 2, 2)]}]}}}])
def test_a_file_in_another_form_or_with_one_id_twice_stops_it(wrong):
    with pytest.raises(ng.Stopped):
        ng.score(measure(true("G1", 0, 0, 2, 2)), wrong)


# ---- better, worse, not proven ---------------------------------------------------------------------------------------------------------------

def houses(**gross_silent):
    """Houses of 100 m2 true with this much gross, and this much of it silent."""
    return {h.replace("_", "-"): ng.Sums(true=100.0, over=g, warned=g - s, silent=s) for h, (g, s) in gross_silent.items()}


V = {
    "better: two houses down, none up": ((houses(P_1=(10, 5), P_2=(8, 4), P_3=(3, 1)), houses(P_1=(7, 3), P_2=(6, 4), P_3=(3, 1))), "better", ""),
    "one house only": ((houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(8, 4))), "not proven", "one house"),
    "nothing moved": ((houses(P_1=(10, 5)), houses(P_1=(10.05, 5))), "not proven", "nothing moved"),
    "some down and others up": ((houses(P_1=(10, 5), P_2=(8, 4), P_3=(3, 1)), houses(P_1=(7, 3), P_2=(6, 3), P_3=(4, 1))), "not proven", "P-3"),
    "all together up": ((houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(9, 5), P_2=(12, 4))), "worse", "P-2"),
    "the silent part of one house up, though its gross went down": ((houses(P_1=(10, 2), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(6, 4))), "worse", "P-1"),
}


@pytest.mark.parametrize("case", V)
def test_the_verdict_on_saved_answers(case):
    (old, new), verdict, why = V[case]
    got = ng.verdict([old], [new], saved=True)
    assert got.word == verdict and why in got.why


def test_fresh_readings_need_two_a_side_and_their_own_difference_is_the_noise():
    """P-1 goes from 10 and 14 to 9 and 9: 3 less on the mean, and two readings of the old side differ by 4."""
    one, two, new = houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(14, 5), P_2=(8, 4)), houses(P_1=(9, 5), P_2=(5, 4))
    assert ng.verdict([one], [new], saved=False).word == "not proven" and "two readings a side" in ng.verdict([one], [new], saved=False).why
    got = ng.verdict([one, two], [new, new], saved=False)
    assert got.word == "not proven" and got.noise["P-1"] == 4


# ---- out of our own list ---------------------------------------------------------------------------------------------------------------------

def listed(**more):
    """What `list.json` holds of one floor: 4 x 3 m with a hole of 1 x 1 m, a garage listed apart, a stair not listed."""
    square = [[0.0, 0.0], [4.0, 0.0], [4.0, -3.0], [0.0, -3.0]]
    return {"lines": [
        {"storey": F, "item": "Floor area", "what": "Hall", "quantity": 11.0, "elements": ["R1", "H1"], "questions": ["The stair may run on."], "asked": ["stair_beside", "finish"], "apart": False},
        {"storey": F, "item": "Floor area", "what": "Garage", "quantity": 4.0, "elements": ["R2"], "questions": [], "asked": [], "apart": True},
        {"storey": F, "item": "Floor area", "what": "All rooms listed", "quantity": 11.0, "elements": ["R1", "H1"], "questions": ["The stair may run on."], "asked": ["stair_beside"], "apart": False},
        {"storey": F, "item": "Ceiling area", "what": "Hall", "quantity": 12.0, "elements": ["R1"], "questions": [], "asked": [], "apart": False}],
        "rooms": {"R1": {"storey": F, "listed": True, "loops": [square]}, "R2": {"storey": F, "listed": True, "loops": [[[4.0, 0.0], [6.0, 0.0], [6.0, -2.0], [4.0, -2.0]]]},
                  "R3": {"storey": F, "listed": False, "loops": [[[6.0, 0.0], [7.0, 0.0], [7.0, -2.0], [6.0, -2.0]]]}},
        "holes": {"H1": {"storey": F, "outline": [[1.0, -1.0], [2.0, -1.0], [2.0, -2.0], [1.0, -2.0]]}},
        "questions": [{"id": "stair_beside", "storeys": [F], "elements": ["R1"], "says": ["The stair may run on."]}, {"id": "finish", "storeys": [F], "elements": ["R1"], "says": ["Which finish?"]},
                      {"id": "space", "storeys": [F], "elements": [], "says": ["About 5.0 m2 between these walls is in no room."]}], **more}


def test_our_own_list_becomes_the_plain_file():
    floor, = ng.plain(listed(), {F: 50}, {F: [{"at": [8.0, -1.0], "area": 5.0}]})
    line, = floor["lines"]
    assert line == {"id": "R1", "m2": 11.0, "outline_mm": [[0, 0], [80, 0], [80, 60], [0, 60]], "holes_mm": [[[20, 20], [40, 20], [40, 40], [20, 40]]], "asks": ["stair_beside"]}
    assert [x["id"] for x in floor["left_out"]] == ["R2", "R3"] and floor["points"] == [{"kind": "space", "at_mm": [160, 20]}] and "told" not in floor


def test_an_answered_question_is_open_no_more_and_one_on_another_room_names_this_one_not():
    got = listed()
    got["lines"][0]["questions"] = []
    assert ng.plain(got, {F: 50}, {})[0]["lines"][0]["asks"] == []
    got = listed()
    got["questions"][0]["elements"] = ["R2"]
    assert ng.plain(got, {F: 50}, {})[0]["lines"][0]["asks"] == []


def test_an_answer_to_a_question_on_what_is_missing_stops_it_as_the_list_does_not_say_whether_it_settled_it():
    """Answered "outside the house", the space warns of nothing; answered "a room", it still does. Only the list's own code knows which."""
    got = listed()
    got["questions"][2]["answers"] = [""]
    assert ng.plain(got, {F: 50}, {})[0]["amounts"] == [{"kind": "space", "m2": 5.0}]
    got["questions"][2]["answers"] = ["Outside the house"]
    with pytest.raises(ng.Stopped, match="space"):
        ng.plain(got, {F: 50}, {})


def test_the_names_it_looks_for_are_those_of_the_list():
    from bim.joblist import lines as li
    from bim.joblist.doubts import KINDS
    assert (ng.FLOOR, ng.TOTAL) == (li.FLOOR, li.TOTAL) and set(ng.SAYS_NOTHING) <= set(KINDS)


def test_the_lines_must_add_up_to_the_lists_own_total():
    got = listed()
    got["lines"][2]["quantity"] = 15.0
    with pytest.raises(ng.Stopped, match="total"):
        ng.plain(got, {F: 50}, {})


def test_a_floor_with_no_line_says_why_it_is_missed():
    floor = ng.plain(listed(), {F: 50, "First floor": 50}, {}, told={"First floor": "step 05 rooms"})[1]
    assert floor == {"floor": "First floor", "lines": [], "left_out": [], "points": [], "amounts": [], "told": "step 05 rooms"}


def test_a_list_that_the_product_wrote_becomes_the_plain_file_and_is_scored(tmp_path):
    """The drawn house of the list's own tests: 25.59 and 4.0 m2 on the ground floor, the garage listed apart; 30.0 and 17.4 m2 above. The measure is that, but for
    the Utility, 5.0 there, which has a question, and the garage, missed and named."""
    from pathlib import Path

    from tests.test_joblist import drawn_house
    house, setting, saved = drawn_house(tmp_path)
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    floors = ng.plain(got, {F: 50, "First floor": 50}, {})
    size = {("R2", F): 5.0}
    rooms = {F: [], "First floor": []}
    for i, r in got["rooms"].items():
        outline = [[x * 20, -y * 20] for x, y in r["loops"][0]]
        m2 = next(x["quantity"] for x in got["lines"] if x["item"] == "Floor area" and x["elements"][0] == i and x["what"] != ng.TOTAL)
        rooms[r["storey"]].append({"id": i, "kind": "floor", "m2": size.get((i, r["storey"]), m2), "outline_mm": outline, "holes_mm": []})
    measured = {"form": ng.TRUTH, "houses": {"P-999": {"floors": [{"floor": st, "scale": 50, "spaces": of} for st, of in rooms.items()]}}}
    ground, first = ng.score(measured, {"form": ng.OURS, "houses": {"P-999": {"floors": floors}}})
    assert parts(ground) == (0, 1, 17.4, -18.4, 18.4, 18.4, 0, 0) and parts(first) == (0,) * 8


# ---- the command -----------------------------------------------------------------------------------------------------------------------------

def test_the_command_prints_the_table_and_the_verdict(tmp_path, capsys):
    def file(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return str(tmp_path / name)
    room = true("G1", 0, 0, 5, 4)
    old, new = (reading(ours("R1", 0, 0, 5, 4, m2=m2)) for m2 in (25.0, 21.0))
    assert ng.main([file("m.json", measure(room)), "--old", file("o.json", old), "--new", file("n.json", new), "--saved"]) == 0
    got = capsys.readouterr().out
    assert "P-999" in got and "+5.0 (+25%)" in got and "not proven" in got and "One house only" in got
