"""The table by house: net, gross, and what of the gross was warned of (W1.551; design: architecture/design/evals-by-house.md, "The table by house").
Every size is invented, and each sum is worked out by hand beside it. 1:50, so 20 mm of the page is 1 m."""
from __future__ import annotations

import json

import pytest

from evals import net_gross as ng
from evals import our_walls as ow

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
    return {"form": ng.OURS, "houses": {house: {"floors": [{"floor": floor, "lines": list(lines), "ran": True, "scale": 50, **more}]}}}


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
    "one open space that holds three missed rooms, 4, 3 and 2, asked about as 8 m2 at a place in the first": (
        ([true("G1", 0, 0, 2, 2), true("G2", 2, 0, 1.5, 2), true("G3", 4, 0, 1, 2)], [], {"points": [{"kind": "space", "at_mm": [20, 20], "m2": 8.0}]}),
        (0, 0, 9, -9, 9, 8, 0, 1)),
    "8 m2 asked about beside the only missed room, in none of them": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [60, 20], "m2": 8.0}]}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "8 m2 asked about in a missed room that is named there already, and another missed": (
        ([true("G1", 0, 0, 2, 2), true("G2", 4, 0, 1.5, 2)], [], {"points": [{"kind": "space", "at_mm": [20, 20], "m2": 8.0}], "left_out": [{"id": "R9", "outline_mm": box(0, 0, 1.2, 2)}]}),
        (0, 0, 7, -7, 7, 4, 0, 3)),
    "8 m2 asked about on the wall between two missed rooms, 0.4 m from the one of 4 and 0.6 m from the one of 3: 4 there, and 3 of the 4 left over": (
        ([true("G1", 0, 0, 2, 2), true("G2", 3, 0, 1.5, 2)], [], {"points": [{"kind": "space", "at_mm": [48, 20], "m2": 8.0}]}), (0, 0, 7, -7, 7, 7, 0, 0)),
    "3 m2 asked about 0.4 m beside a missed room of 4": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [48, 20], "m2": 3.0}]}), (0, 0, 4, -4, 4, 3, 0, 1)),
    "3 m2 asked about inside a room that we hold, 0.3 m from a missed one of 4": (
        ([true("G1", 0, 0, 2, 2), true("G2", 2.1, 0, 2, 2)], [ours("R1", 0, 0, 2, 2)], {"points": [{"kind": "space", "at_mm": [36, 20], "m2": 3.0}]}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "a space of 3 m2 that only the second reading doubts, on two lines of the list: that kind warns of no missed room, so its copies never add up": (
        ([true("G1", 0, 0, 5, 2)], [], {"points": [{"kind": "second", "at_mm": [20, 20], "m2": 3.0}] * 2}), (0, 0, 10, -10, 10, 0, 0, 10)),
    "the same 0.6 m beside it": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [52, 20], "m2": 3.0}]}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "a question with no amount and one of 4 m2, both in one missed room of 4, and another of 4 missed": (
        ([true("G1", 0, 0, 2, 2), true("G2", 3, 0, 2, 2)], [], {"points": [{"kind": "room_lost", "at_mm": [20, 20], "m2": None}, {"kind": "space", "at_mm": [20, 20], "m2": 4.0}]}),
        (0, 0, 8, -8, 8, 4, 0, 4)),
    "a lost room of 4 and a space of 4 at one place speak of the same floor": (
        ([true("G1", 0, 0, 2, 2), true("G2", 3, 0, 2, 2)], [], {"points": [{"kind": "room_lost", "at_mm": [20, 20], "m2": 4.0}, {"kind": "space", "at_mm": [20, 20], "m2": 4.0}]}),
        (0, 0, 8, -8, 8, 4, 0, 4)),
    "two spaces of ours, 1 and 2, in one missed room of 4 add up": (
        ([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [10, 20], "m2": 1.0}, {"kind": "space", "at_mm": [30, 20], "m2": 2.0}]}), (0, 0, 4, -4, 4, 3, 0, 1)),
    "a room of 4 missed, and only 3 m2 asked about in it": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [20, 20], "m2": 3.0}]}), (0, 0, 4, -4, 4, 3, 0, 1)),
    "two such questions, 2 and 3, add up, and the 4 not filled there are not added on top": (
        ([true("G1", 0, 0, 2, 2), true("G2", 2, 0, 2, 2)], [],
         {"points": [{"kind": "space", "at_mm": [20, 20], "m2": 2.0}, {"kind": "space", "at_mm": [60, 20], "m2": 3.0}], "amounts": [{"kind": "unfilled", "m2": 4.0}]}),
        (0, 0, 8, -8, 8, 5, 0, 3)),
    "a question at a point beside it": (([true("G1", 0, 0, 2, 2)], [], {"points": [{"kind": "space", "at_mm": [60, 20]}]}), (0, 0, 4, -4, 4, 0, 0, 4)),
    "two missed rooms, 4 and 6, and a question with an amount of 7": (
        ([true("G1", 0, 0, 2, 2), true("G2", 2, 0, 3, 2)], [], {"amounts": [{"kind": "unfilled", "m2": 7.0}]}), (0, 0, 10, -10, 10, 7, 0, 3)),
    "an amount of 30 warns of no more than is missed": (([true("G1", 0, 0, 2, 2)], [], {"amounts": [{"kind": "unfilled", "m2": 30.0}]}), (0, 0, 4, -4, 4, 4, 0, 0)),
    "two missed rooms of 3, one read as 3 and not held, and the floor not filled by the same 3": (
        ([true("G1", 0, 0, 3, 1), true("G2", 3, 0, 3, 1)], [], {"amounts": [{"kind": "room_lost", "m2": 3.0}, {"kind": "unfilled", "m2": 3.0}]}), (0, 0, 6, -6, 6, 3, 0, 3)),
    "a room of 4 that we hold and do not count, one of 6 missed, and 6 not filled": (
        ([true("G1", 0, 0, 2, 2), true("G2", 2, 0, 3, 2)], [], {"left_out": [{"id": "R9", "outline_mm": box(0, 0, 2, 2)}], "amounts": [{"kind": "unfilled", "m2": 6.0}]}),
        (0, 0, 10, -10, 10, 10, 0, 0)),
    "the same with a place for the first": (
        ([true("G1", 0, 0, 3, 1), true("G2", 3, 0, 3, 1)], [], {"points": [{"kind": "room_lost", "at_mm": [30, 10]}], "amounts": [{"kind": "unfilled", "m2": 4.0}]}),
        (0, 0, 6, -6, 6, 4, 0, 2)),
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


def test_what_rests_on_the_catch_all_question_alone_is_told_by_house():
    """Three rooms of 20, each 5 too large: one asked about by `reader` alone, one by it and by `side`, one by `side`. The row of two lines has `reader` on one of them
    and a question that warns of nothing on the other: 3 of 20 too large."""
    rooms = [true(f"G{n}", 5 * n, 0, 5, 4) for n in range(4)]
    x = score(rooms, [ours("R0", 0, 0, 5, 4, "reader", m2=25.0), ours("R1", 5, 0, 5, 4, "reader", "side", m2=25.0), ours("R2", 10, 0, 5, 4, "side", m2=25.0),
                      ours("R3", 15, 0, 3, 4, "reader", m2=15.0), ours("R4", 18, 0, 2, 4, "finish")])
    assert (x.warned, x.vague) == (18, 8)
    got = ng.table("Ours", ng.by_house([x]))
    assert "by `reader` alone" in got[1] and "| 18.0 | 8.0 |" in got[3]


def test_a_floor_and_a_house_that_were_not_read_are_missed_whole():
    got = ng.score(measure(true("G1", 0, 0, 2, 2)), {"form": ng.OURS, "houses": {}})
    assert [parts(x) for x in got] == [(0, 0, 4, -4, 4, 0, 0, 4)]
    with pytest.raises(ng.Stopped, match="First floor"):                     # a floor that the measure does not have
        ng.score(measure(true("G1", 0, 0, 2, 2)), reading(ours("R1", 0, 0, 2, 2), floor="First floor"))


def test_a_kind_of_space_nobody_knows_stops_it():
    with pytest.raises(ng.Stopped, match="room"):
        score([true("G1", 0, 0, 2, 2, "room")], [ours("R1", 0, 0, 2, 2)])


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


# ---- a list that does not hold the amounts ---------------------------------------------------------------------------------------------------

def test_a_list_made_before_the_amounts_has_net_and_gross_and_no_silent_part(tmp_path, capsys):
    """The room of 4 m2 is missed on both sides. The older list does not say how many m2 its question is about: its silent part is not known, so nothing is said of it."""
    for name, m2 in (("old", None), ("new", 3.0)):
        floors = ng.plain(listed(doubt("space", at=[8.0, -1.0], m2=m2)), {F: 50})
        (tmp_path / name).write_text(json.dumps({"form": ng.OURS, "houses": {"P-999": {"floors": floors}}}))
    (tmp_path / "m").write_text(json.dumps(measure(true("G1", 0, 0, 4, 3, m2=11.0), true("G2", 7.5, 0, 2, 2))))
    m, old, new = (str(tmp_path / x) for x in ("m", "old", "new"))
    assert ng.main([m, "--new", new]) == 0
    assert "| 3.0 | 0.0 | 0.0 | 1.0 (7%) |" in (got := capsys.readouterr().out) and "not comparable" not in got
    assert ng.main([m, "--new", old]) == 0
    got = capsys.readouterr().out
    assert got.count("| -4.0 (-27%) | 4.0 (27%) |") == 2 and got.count("| ? | ? | 0.0 | ? |") == 2 and "silent part is not comparable: the list does not hold the amounts (P-999)" in got
    assert ng.main([m, "--old", old, "--new", new, "--saved"]) == 0
    assert "Not proven. Nothing moved; 0 houses better and 0 worse; the silent part of P-999 is not compared" in capsys.readouterr().out.replace("rooms: not", "rooms: Not")


# ---- a blind set: did it run, and how right is it where it ran ------------------------------------------------------------------------------

def two_houses(**ground):
    """P-998: 20 and 10 m2, its first floor not measured. P-999: 20 m2. `ground`: what else our file says of the ground floor of P-998."""
    room, up = true("G1", 0, 0, 5, 4), true("G2", 0, 0, 5, 2)
    measured = {"form": ng.TRUTH, "houses": {"P-998": {"floors": [{"floor": F, "spaces": [room]}, {"floor": "First floor", "spaces": [up]}]}, "P-999": {"floors": [{"floor": F, "spaces": [room]}]}}}
    none = {"lines": [], "ran": False, "told": "step 05 rooms"}
    mine = {"form": ng.OURS, "houses": {"P-998": {"floors": [{"floor": F, "lines": [ours("R1", 0, 0, 5, 4, m2=22.0)], "ran": True, **ground}, {"floor": "First floor", **none}]},
                                        "P-999": {"floors": [{"floor": F, "lines": [ours("R1", 0, 0, 5, 4)], "ran": True}]}}}
    return measured, mine


def test_a_floor_that_did_not_run_is_told_apart_and_is_in_no_sum_of_what_ran():
    """3 floors, 50 m2; 2 ran, 40 m2, and there 2 too large: 5%. With the 10 m2 that did not run in one sum it would be 12 of 50."""
    got = "\n".join(ng.blind("Ours", ng.score(*two_houses())))
    assert "2 of 3 floors, and 1 of 2 houses whole" in got and "P-998, floor 2: 10.0 m2" in got
    assert "| all | 40.0 | 42.0 | +2.0 (+5%) | 2.0 (5%) |" in got and "First floor" not in got and "step 05" not in got


@pytest.mark.parametrize("old", ["form", "ran"])
def test_a_file_that_does_not_say_whether_a_floor_ran_stops_it(old):
    """As the first form of the file did not: a floor that was not measured would count as one that ran, and its m2 as an error."""
    measured, mine = two_houses()
    if old == "form":
        mine["form"] = "w1551-ours-1"
    else:
        del mine["houses"]["P-999"]["floors"][0]["ran"]
    with pytest.raises(ng.Stopped, match="w1551-ours-1|whether the floor ran"):
        ng.score(measured, mine)


def test_a_floor_that_was_read_badly_has_run():
    """No room is held there, and the draft was made: its 20 m2 are missed, not "did not run". """
    got = "\n".join(ng.blind("Ours", ng.score(*two_houses(lines=[], told="no room is held there"))))
    assert "2 of 3 floors" in got and "| P-998 | 20.0 | 0.0 | -20.0 (-100%) | 20.0 (100%) |" in got


def test_a_house_that_is_not_in_our_file_did_not_run():
    measured, mine = two_houses()
    del mine["houses"]["P-998"]
    got = "\n".join(ng.blind("Ours", ng.score(measured, mine)))
    assert "1 of 3 floors, and 1 of 2 houses whole" in got and "P-998, floor 1: 20.0 m2, why: not written down; P-998, floor 2: 10.0 m2, why: not written down" in got and "| P-998 |" not in got


def test_beside_an_older_version_a_floor_that_did_not_run_is_missed_still(tmp_path, capsys):
    """Else a change that makes hard floors stop would look better (ADR 0262)."""
    measured, mine = two_houses()
    for name, x in (("m", measured), ("o", mine)):
        (tmp_path / name).write_text(json.dumps(x))
    assert ng.main([str(tmp_path / "m"), "--old", str(tmp_path / "o"), "--new", str(tmp_path / "o"), "--saved"]) == 0
    assert "| all | 50.0 | 42.0 | -8.0 (-16%) | 12.0 (24%) |" in capsys.readouterr().out


# ---- better, worse, not proven ---------------------------------------------------------------------------------------------------------------

def houses(**gross_silent):
    """Houses of 100 m2 true with this much gross, and this much of it silent."""
    return {h.replace("_", "-"): ng.Sums(true=100.0, over=g, warned=g - s, silent=s) for h, (g, s) in gross_silent.items()}


# by the overall gain (ADR 0270). Told anew: "some down and others up" was "not proven", as one house up stopped it, and is better now; "the silent part of one house up"
# stood for that house alone, and is worse now only because it is up over all
V = {
    "two houses down, none up": ((houses(P_1=(10, 5), P_2=(8, 4), P_3=(3, 1)), houses(P_1=(7, 3), P_2=(6, 4), P_3=(3, 1))), "better", "all together down by 5.0 m2; 2 houses better and 0 worse"),
    "one house only": ((houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(8, 4))), "not proven", "one house only; all together down by 3.0 m2; 1 house better and 0 worse"),
    "nothing moved": ((houses(P_1=(10, 5)), houses(P_1=(10.05, 5))), "not proven", "nothing moved; 0 houses better and 0 worse"),
    "some down and others up": ((houses(P_1=(10, 5), P_2=(8, 4), P_3=(3, 1)), houses(P_1=(7, 3), P_2=(6, 3), P_3=(4, 1))), "better",
                                "all together down by 4.0 m2; 2 houses better and 1 worse; P-3 got worse by 1.0 m2"),
    "one down by much and three up by little": ((houses(P_1=(40, 5), P_2=(5, 4), P_3=(3, 1), P_4=(3, 1)), houses(P_1=(20, 5), P_2=(6, 4), P_3=(4, 1), P_4=(4, 1))), "not proven",
                                                "one house only; all together down by 17.0 m2; 1 house better and 3 worse; the two ways do not agree, so the architect decides; P-2 got worse by 1.0 m2"),
    "two down by much and three up by little": ((houses(P_1=(40, 5), P_2=(40, 4), P_3=(3, 1), P_4=(3, 1), P_5=(3, 1)), houses(P_1=(20, 5), P_2=(30, 4), P_3=(4, 1), P_4=(4, 1), P_5=(4, 1))),
                                                "better", "2 houses better and 3 worse; the two ways do not agree, so the architect decides"),
    "down and up by the same": ((houses(P_1=(10, 5), P_2=(5, 4)), houses(P_1=(8, 5), P_2=(7, 4))), "not proven", "all together it did not go down by more than the noise; 1 house better and 1 worse"),
    "all together up": ((houses(P_1=(10, 5), P_2=(18, 4)), houses(P_1=(9, 5), P_2=(22, 4))), "worse", "all together up by 3.0 m2; 1 house better and 1 worse; P-2 got worse by 4.0 m2"),
    "all together up, and more houses down": ((houses(P_1=(10, 5), P_2=(8, 4), P_3=(18, 1)), houses(P_1=(9, 5), P_2=(7, 4), P_3=(25, 1))), "worse", "2 houses better and 1 worse; the two ways do not agree"),
    "the silent part up over all, though the gross went down": ((houses(P_1=(10, 2), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(6, 4))), "worse",
                                                                "what is wrong with no word went up by 1.0 m2 over all; all together down by 5.0 m2"),
    "the silent part up on one house, and down over all": ((houses(P_1=(10, 2), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(6, 2))), "better",
                                                           "2 houses better and 0 worse; on P-1 more is wrong with no word, by 1.0 m2"),
    "a house goes over 10%": ((houses(P_1=(30, 5), P_2=(28, 4), P_3=(9, 1)), houses(P_1=(20, 5), P_2=(18, 4), P_3=(11, 1))), "worse",
                              "P-3 was under 10% gross and is over it; all together down by 18.0 m2; 2 houses better and 1 worse; P-3 got worse by 2.0 m2"),
    "a house that truly has none, and where some is made up now": (
        ({**houses(P_1=(30, 5), P_2=(28, 4)), "P-3": ng.Sums()}, {**houses(P_1=(20, 5), P_2=(18, 4)), "P-3": ng.Sums(ours=12.0, over=12.0, warned=12.0)}), "worse", "P-3 was under 10% gross and is over it"),
    "a house that truly has none, and had some made up": (
        ({**houses(P_1=(30, 5), P_2=(28, 4)), "P-3": ng.Sums(ours=5.0, over=5.0, warned=5.0)}, {**houses(P_1=(20, 5), P_2=(18, 4)), "P-3": ng.Sums(ours=6.0, over=6.0, warned=6.0)}), "better",
        "P-3 got worse by 1.0 m2"),
    "a house goes to 10% and not over it": ((houses(P_1=(30, 5), P_2=(28, 4), P_3=(9, 1)), houses(P_1=(20, 5), P_2=(18, 4), P_3=(10, 1))), "better", "P-3 got worse by 1.0 m2"),
    "over 10% by less than the noise": ((houses(P_1=(30, 5), P_2=(28, 4), P_3=(9.98, 1)), houses(P_1=(20, 5), P_2=(18, 4), P_3=(10.04, 1))), "better", "2 houses better and 0 worse"),
}


@pytest.mark.parametrize("case", V)
def test_the_verdict_on_saved_answers(case):
    (old, new), verdict, why = V[case]
    got = ng.verdict([old], [new], saved=True)
    assert got.word == verdict and why in got.why


def test_a_floor_that_ran_and_does_not_any_more_makes_it_worse_whatever_was_gained(tmp_path, capsys):
    old, new = houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(6, 4))
    got = ng.verdict([old], [new], saved=True, stopped=["P-2, floor 1,"])
    assert got.word == "worse" and got.why.startswith("P-2, floor 1, ran and does not run any more; all together down by 5.0 m2")
    for more in ({"saved": False}, {"saved": True, "unproved": "numbers alone"}):           # nor does it wait for a second reading, or for amounts that prove something
        got = ng.verdict([old], [new], stopped=["P-2, floor 1,"], **more)
        assert got.word == "worse" and got.why.startswith("P-2, floor 1, ran and does not run any more; ") and ng.verdict([old], [new], **more).word == "not proven"
    measured, mine = two_houses()                             # by the command: floor 1 of P-998 stops, and floor 2 never ran; the other way round it is no loss
    gone = json.loads(json.dumps(mine))
    gone["houses"]["P-998"]["floors"][0] |= {"ran": False, "lines": [], "told": "it stopped"}
    for name, x in (("m", measured), ("a", mine), ("b", gone)):
        (tmp_path / name).write_text(json.dumps(x))
    assert ng.main([str(tmp_path / "m"), "--old", str(tmp_path / "a"), "--new", str(tmp_path / "b"), "--saved"]) == 0
    said = capsys.readouterr().out
    assert "P-998, floor 1, ran and does not run any more" in said and "P-998, floor 2, ran" not in said and ": worse." in said and "One meant to move nothing may differ nowhere" in said
    assert ng.main([str(tmp_path / "m"), "--old", str(tmp_path / "b"), "--new", str(tmp_path / "a"), "--saved"]) == 0
    assert "does not run any more" not in capsys.readouterr().out


def test_of_two_readings_a_floor_is_lost_where_one_new_one_has_it_not():
    def side(*ran):
        return [[ng.Floor(house="P-1", number=1, ran=x)] for x in ran]
    assert ng.no_longer(side(True, True), side(True, False)) == ["P-1, floor 1,"]
    assert ng.no_longer(side(True, False), side(False, False)) == [] == ng.no_longer(side(True, True), side(True, True))


def test_it_is_never_better_where_the_silent_part_of_a_house_is_not_known():
    """Two houses down by 3 and 2; of P-1 an older list cannot say what was silent. It may have gone up, which would be worse."""
    old, new = houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(7, 3), P_2=(6, 4))
    assert ng.verdict([old], [new], saved=True).word == "better"
    old["P-1"].unknown = 1
    got = ng.verdict([old], [new], saved=True)
    assert got.word == "not proven" and got.why.startswith("what is wrong with no word may have gone up") and "the silent part of P-1 is not compared" in got.why
    assert ng.verdict([new], [old], saved=True).word == "worse"                   # that the gross alone shows


def test_fresh_readings_need_two_a_side_and_their_own_difference_is_the_noise():
    """P-1 goes from 10 and 14 to 9 and 9: 3 less on the mean, and two readings of the old side differ by 4."""
    one, two, new = houses(P_1=(10, 5), P_2=(8, 4)), houses(P_1=(14, 5), P_2=(8, 4)), houses(P_1=(9, 5), P_2=(5, 4))
    assert ng.verdict([one], [new], saved=False).word == "not proven" and "two readings a side" in ng.verdict([one], [new], saved=False).why
    got = ng.verdict([one, two], [new, new], saved=False)
    assert got.word == "not proven" and got.noise["P-1"] == 4


# ---- out of our own list ---------------------------------------------------------------------------------------------------------------------

def doubt(kind, *names, floor=F, at=None, m2=None, settled=False):
    return {"kind": kind, "storey": floor, "names": list(names), "whole_storey": False, "at": at, "m2": m2, "settled": settled}


def listed(*doubts):
    """What `list.json` holds of one floor: 4 x 3 m with a hole of 1 x 1 m, a garage listed apart, a stair not listed."""
    square = [[0.0, 0.0], [4.0, 0.0], [4.0, -3.0], [0.0, -3.0]]
    return {"lines": [
        {"storey": F, "item": "Floor area", "what": "Hall", "quantity": 11.0, "elements": ["R1", "H1"], "apart": False},
        {"storey": F, "item": "Floor area", "what": "Garage", "quantity": 4.0, "elements": ["R2"], "apart": True},
        {"storey": F, "item": "Floor area", "what": "All rooms listed", "quantity": 11.0, "elements": ["R1", "H1"], "apart": False},
        {"storey": F, "item": "Ceiling area", "what": "Hall", "quantity": 12.0, "elements": ["R1"], "apart": False}],
        "rooms": {"R1": {"storey": F, "loops": [square]}, "R2": {"storey": F, "loops": [[[4.0, 0.0], [6.0, 0.0], [6.0, -2.0], [4.0, -2.0]]]},
                  "R3": {"storey": F, "loops": [[[6.0, 0.0], [7.0, 0.0], [7.0, -2.0], [6.0, -2.0]]]}},
        "holes": {"H1": {"storey": F, "outline": [[1.0, -1.0], [2.0, -1.0], [2.0, -2.0], [1.0, -2.0]]}}, "doubts": list(doubts)}


def test_our_own_list_becomes_the_plain_file():
    floor, = ng.plain(listed(doubt("stair_beside", "R1"), doubt("finish", "R1"), doubt("side", "R2"), doubt("space", at=[8.0, -1.0], m2=5.0)), {F: 50})
    line, = floor["lines"]
    assert line == {"id": "R1", "m2": 11.0, "outline_mm": [[0, 0], [80, 0], [80, 60], [0, 60]], "holes_mm": [[[20, 20], [40, 20], [40, 40], [20, 40]]], "asks": ["stair_beside", "finish"]}
    assert [x["id"] for x in floor["left_out"]] == ["R2", "R3"] and floor["points"] == [{"kind": "space", "at_mm": [160, 20], "m2": 5.0}] and not floor["amounts"] and floor["scale"] == 50 and "told" not in floor


def test_a_settled_question_is_none_and_each_floor_has_only_its_own():
    up = "First floor"
    got = listed(doubt("stair_beside", "R1", settled=True), doubt("space", at=[8.0, -1.0], settled=True), doubt("unfilled", m2=11.5, floor=up), doubt("room_lost", m2=3.2), doubt("room_lost"))
    ground, first = ng.plain(got, {F: 50, up: 50})
    assert ground["lines"][0]["asks"] == ground["points"] == [] and ground["amounts"] == [{"kind": "room_lost", "m2": 3.2}]
    assert first["amounts"] == [{"kind": "unfilled", "m2": 11.5}]


def test_a_list_made_before_its_questions_were_data_stops_it():
    got = listed()
    del got["doubts"]
    with pytest.raises(ng.Stopped, match="play it again"):
        ng.plain(got, {F: 50})


def test_a_floor_of_the_list_with_no_scale_stops_it():
    got = listed()
    got["lines"].append({**got["lines"][0], "storey": "First floor"})
    with pytest.raises(ng.Stopped, match="First floor"):
        ng.plain(got, {F: 50})


def test_the_names_it_looks_for_are_those_of_the_list():
    from bim.joblist import lines as li
    from bim.joblist.doubts import KINDS
    assert (ng.FLOOR, ng.TOTAL, ow.INSIDE_WALL, ow.ROUND, ow.SHARED_ROUND) == (li.FLOOR, li.TOTAL, li.INSIDE_WALL, li.ROUND, li.SHARED_ROUND) and {*ow.LOST_WALLS, *ow.AT_ENDS} <= set(KINDS)
    assert set(ng.SAYS_NOTHING) <= set(KINDS)


def test_the_lines_must_add_up_to_the_lists_own_total():
    got = listed()
    got["lines"][2]["quantity"] = 15.0
    with pytest.raises(ng.Stopped, match="total"):
        ng.plain(got, {F: 50})


def test_a_floor_with_no_line_says_why_it_is_missed():
    floor = ng.plain(listed(), {F: 50, "First floor": 50}, told={"First floor": "step 05 rooms"})[1]
    assert floor == {"floor": "First floor", "lines": [], "left_out": [], "points": [], "amounts": [], "walls": [], "lost_walls": [], "doors": [], "lost_doors": [], "ran": False, "scale": 50, "told": "step 05 rooms"}


def test_a_list_that_the_product_wrote_becomes_the_plain_file_and_is_scored(tmp_path):
    """The drawn house of the list's own tests: 25.59 and 4.0 m2 on the ground floor, the garage listed apart; 30.0 and 17.4 m2 above. The measure is that, but for
    the Utility, 5.0 there, which has a question, and the garage, missed and named."""
    from pathlib import Path

    from tests.test_joblist import drawn_house
    house, setting, saved = drawn_house(tmp_path)
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    floors = ng.plain(got, {F: 50, "First floor": 50})
    size = {("R2", F): 5.0}
    rooms = {F: [], "First floor": []}
    for i, r in got["rooms"].items():
        outline = [[x * 20, -y * 20] for x, y in r["loops"][0]]
        m2 = next(x["quantity"] for x in got["lines"] if x["item"] == "Floor area" and x["elements"][0] == i and x["what"] != ng.TOTAL)
        rooms[r["storey"]].append({"id": i, "kind": "floor", "m2": size.get((i, r["storey"]), m2), "outline_mm": outline, "holes_mm": []})
    measured = {"form": ng.TRUTH, "houses": {"P-999": {"floors": [{"floor": st, "scale": 50, "spaces": of} for st, of in rooms.items()]}}}
    ground, first = ng.score(measured, {"form": ng.OURS, "houses": {"P-999": {"floors": floors}}})
    assert parts(ground) == (0, 1, 17.4, -18.4, 18.4, 18.4, 0, 0) and parts(first) == (0,) * 8


def test_a_question_that_only_two_readings_raise_is_in_the_list_as_data_too(tmp_path):
    """The second reading has the wall P 0.2 m further east, so the Garage is 1.2 m2 smaller there: that question stands on its line, and not among the doubts held."""
    from pathlib import Path

    from tests import joblist_house as d
    from tests.test_joblist import drawn_house
    house, setting, saved = drawn_house(tmp_path)
    other = d.copy(d.ground())
    for f in ("face_a", "face_b"):
        other["walls"]["P"][f] = [[x + 0.2, y] for x, y in other["walls"]["P"][f]]
    for r in other["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop):
            for k in ("from", "to"):
                if e[k][0] in (5.0, 5.1):
                    e[k] = [e[k][0] + 0.2, e[k][1]]
    one = setting["storeys"][0]["readings"][0]
    setting["storeys"][0]["readings"], setting["asks"] = [one, [saved("other.json", other), *one[1:]]], []
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    garage = next(x["elements"][0] for x in got["lines"] if x["what"] == "Garage" and x["item"] == "Floor area")
    line, = (x for x in ng.plain(got, {F: 50, "First floor": 50})[0]["lines"] if x["id"] == garage)
    assert "differ" in line["asks"] and ng.warns("differ", False)


# ---- the command -----------------------------------------------------------------------------------------------------------------------------

def a_run(at, typed=(F, "First floor", "Second floor"), draft=True, status=()):
    """The folder of a run over three floors, of which the second was not measured. `status`: the facts of its status file: step, state, floor and why."""
    run = at / "run"

    def file(name, x):
        (run / name).parent.mkdir(parents=True, exist_ok=True)
        (run / name).write_text(json.dumps(x))
    file("gate1/answer.json", {"floors": [{"name": n} for n in typed]})
    for n, st in ((1, F), (2, "Second floor")):
        file(f"list/{n}/list.json", json.loads(json.dumps(listed()).replace(F, st)))
        file(f"list/{n}/house.json", {"storeys": [{"name": st, "scale": 50}]})
    if draft:
        file("draft/drawn draft take-off.xlsx", "")
    if status:
        (run / "status.jsonl").write_text("\n".join(json.dumps(dict(zip(("step", "state", "floor", "why"), x, strict=False))) for x in status) + '\n{"step": "ru')
    return run


def told_blind(tmp_path, capsys, run):
    """What is printed of that run alone, beside three floors of 4 m2."""
    assert ng.main(["plain", str(tmp_path / "ours.json"), f"P-999={run}"]) == 0
    (tmp_path / "m.json").write_text(json.dumps({"form": ng.TRUTH, "houses": {"P-999": {"floors": [
        {"floor": n, "scale": 50, "spaces": [true("G1", 0, 0, 2, 2)]} for n in (F, "First floor", "Second floor")]}}}))
    capsys.readouterr()
    assert ng.main([str(tmp_path / "m.json"), "--new", str(tmp_path / "ours.json")]) == 0
    return capsys.readouterr().out


RUN = ("run", "started", "")


@pytest.mark.parametrize(("status", "why"), [
    ((RUN, ("reading", "failed", "First floor", "Nobody knows its scale: none is printed on a sheet of Smith House.pdf")), "no scale was found, and nobody gave one"),
    ((RUN, ("reading", "failed", "First floor", "A person said at the second stop that its outline is wrong, and nothing mends an outline yet.")), "a person said that its outline is wrong"),
    ((RUN, ("reading", "failed", "First floor", "It could not be read: no such file: '/home/them/Smith House.pdf'")), "it could not be read"),
    ((RUN, ("reading", "failed", "First floor", "Not supported: about 17.4 m2 of it is in no room, and the rooms we found have 29.59 m2 of floor.")), "our tool does not support it"),
    ((), "not written down"),
    ((RUN, ("reading", "failed", "First floor", "Nobody knows its scale: x"), RUN), "not written down"),                            # of an earlier start
    ((RUN, ("reading", "failed", "First floor", "the line was down"), ("reading", "failed", "First floor", "A person left this floor out at the second stop.")), "a person left it out"),
    ((RUN, ("run", "failed", "", "other"), ("reading", "done", "First floor")), "not written down"),                                # there is a draft
])
def test_a_floor_that_did_not_run_says_why_and_no_word_of_the_run_is_printed(tmp_path, capsys, status, why):
    """The run's own words may hold a file's name, and so a client's: of them only which kind of reason it is. A line that was cut short is passed over."""
    got = told_blind(tmp_path, capsys, a_run(tmp_path, status=status))
    assert f"Not: P-999, floor 2: 4.0 m2, why: {why}." in got and "First floor" not in got and not [x for x in ("Smith", "/home") if x in got + (tmp_path / "ours.json").read_text()]


def test_the_reasons_it_knows_are_those_that_the_run_writes():
    from pathlib import Path
    words = "".join(Path("bim/run", x).read_text(encoding="utf-8") for x in ("run.py", "refusals.py"))
    assert all(x in words for x in ng.REASONS)


def test_a_house_whose_run_broke_off_did_not_run_and_says_why(tmp_path, capsys):
    """It has no draft, and its list is not over: nothing of it counts. The draft warned of none of it, as there is none."""
    got = told_blind(tmp_path, capsys, a_run(tmp_path, draft=False, status=(RUN, ("run", "failed", "", "/home/them/Smith House: no space left"))))
    assert "0 of 3 floors, and 0 of 1 houses whole" in got and got.count("4.0 m2, why: the run broke off") == 3 and "Smith" not in got
    assert ng.main([str(tmp_path / "m.json"), "--old", str(tmp_path / "ours.json"), "--new", str(tmp_path / "ours.json"), "--saved"]) == 0
    assert "| all | 12.0 | 0.0 | -12.0 (-100%) | 12.0 (100%) | 0.0 | 0.0 | 12.0 | 0.0 | 0.0 | 0.0 | 12.0 (100%) |" in capsys.readouterr().out


@pytest.mark.parametrize(("more", "why"), [({"draft": False}, "no draft"), ({"draft": False, "status": (("run", "started", ""), ("run", "failed", "", "x"), ("run", "started", ""))}, "no draft"), ({"typed": (F, "First floor")}, "Second floor")])
def test_a_run_that_is_not_over_or_has_a_list_of_a_floor_nobody_named_stops_it(tmp_path, more, why):
    """It waits at a stop, or broke off between its two lists: then no draft says of a floor that it was not measured."""
    with pytest.raises(SystemExit, match=why):
        ng.main(["plain", str(tmp_path / "ours.json"), f"P-999={a_run(tmp_path, **more)}"])


def test_a_runs_folder_becomes_our_file_and_a_floor_that_is_on_no_list_is_told(tmp_path, capsys):
    """Three floors at the first stop: the first and the third have a list each, as the one between them was not measured. The draft says so, so it is told.
    A person typed a space after one name, and the run takes none."""
    run, names = a_run(tmp_path, typed=(F, "First floor", "Second floor ")), (F, "First floor", "Second floor")
    assert ng.main(["plain", str(tmp_path / "ours.json"), f"P-999={run}"]) == 0
    got = json.loads((tmp_path / "ours.json").read_text())
    floors = got["houses"]["P-999"]["floors"]
    assert got["form"] == ng.OURS and [(x["floor"], len(x["lines"]), "told" in x) for x in floors] == [(names[0], 1, False), (names[1], 0, True), (names[2], 1, False)]
    (tmp_path / "m.json").write_text(json.dumps({"form": ng.TRUTH, "houses": {"P-999": {"floors": [
        {"floor": n, "scale": 50, "spaces": [true("G1", 0, 0, 2, 2)]} for n in names]}}}))
    assert ng.main([str(tmp_path / "m.json"), "--new", str(tmp_path / "ours.json")]) == 0
    assert "P-999" in capsys.readouterr().out


@pytest.mark.parametrize(("argv", "why"), [(["plain", "{}/o.json", "the Smiths=run"], "no id"), (["plain", "{}/o.json", "P-999={}/none"], "no run")])
def test_a_run_it_cannot_use_stops_it(tmp_path, argv, why):
    with pytest.raises(SystemExit, match=why):
        ng.main([x.format(tmp_path) for x in argv])


def test_our_file_is_never_written_into_a_checkout(tmp_path):
    (tmp_path / ".git").mkdir()
    run = a_run(tmp_path)
    with pytest.raises(SystemExit, match="outside every checkout"):
        ng.main(["plain", str(tmp_path / "ours.json"), f"P-999={run}"])
    assert not (tmp_path / "ours.json").exists()


def test_the_command_prints_the_table_and_the_verdict(tmp_path, capsys):
    def file(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return str(tmp_path / name)
    room = true("G1", 0, 0, 5, 4)
    old, new = (reading(ours("R1", 0, 0, 5, 4, m2=m2)) for m2 in (25.0, 21.0))
    assert ng.main([file("m.json", measure(room)), "--old", file("o.json", old), "--new", file("n.json", new), "--saved"]) == 0
    got = capsys.readouterr().out
    assert "P-999" in got and "+5.0 (+25%)" in got and "not proven" in got and "One house only" in got


# ---- a change that is meant to refuse (W1.579) -------------------------------------------------------------------------------------------------------

def one(house, number, true_, over=0.0, missed=0.0, why=""):
    return ng.Floor(house=house, number=number, true=true_, ours=0.0 if why else true_ + over, over=0.0 if why else over, missed=true_ if why else missed, ran=not why, why=why)


NO = ng.REASONS["Not supported"]


def test_what_a_change_refuses_is_told_the_bad_and_the_good_by_name_and_how_right_the_rest_is():
    old = [one("P-1", 1, 100, over=40), one("P-1", 2, 50, over=1), one("P-2", 1, 100, missed=10), one("P-3", 1, 250, over=5), one("P-4", 1, 80, why="a person left it out")]
    new = [one("P-1", 1, 100, why=NO), one("P-1", 2, 50, why=NO), one("P-2", 1, 100, why=NO), one("P-3", 1, 250, over=5), one("P-4", 1, 80, why=NO)]
    assert ng.refused([old], [new]) == [
        "Refused as not supported, of the floors that ran: 2 that had 10% gross or more: P-1 floor 1 (40%), P-2 floor 1 (10%).",
        "Lost with them: 1 under 10% gross: P-1 floor 2 (2%).",
        "What still runs: 1 floors, 250.0 m2, 50% of what ran before; net +5.0 (+2%), gross 5.0 (2%)."]
    assert ng.refused([old], [old]) == [] == ng.refused([new], [new])                          # nothing new is refused
    stopped = [*new[:0], one("P-1", 1, 100, why=ng.NOT_READ), *old[1:]]
    assert ng.refused([old], [stopped]) == []                                                  # it stopped for another reason: that is no refusal


def test_a_floor_that_truly_has_none_is_bad_only_where_we_made_some_up():
    """As the outside doors of an upper floor."""
    got = ng.refused([[one("P-1", 1, 0), one("P-1", 2, 0, over=2)]], [[one("P-1", 1, 0, why=NO), one("P-1", 2, 0, why=NO)]], "doors")
    assert got[0].endswith("1 that had 10% gross or more: P-1 floor 2 (nothing true).") and got[1] == "Lost with them: 1 under 10% gross: P-1 floor 1 (0%)."


def test_of_two_readings_the_mean_counts_and_one_that_refuses_is_told():
    old = [[one("P-1", 1, 100, over=x), one("P-2", 1, 100)] for x in (4, 20)]
    new = [[one("P-1", 1, 100, why=NO), one("P-2", 1, 100)], old[0]]
    got = ng.refused(old, new)
    assert "P-1 floor 1 (12%, in 1 of 2 readings)" in got[0] and got[1] == "Lost with them: 0 under 10% gross." and got[2].startswith("What still runs: 1 floors, 100.0 m2, 50%")


def test_the_command_says_it_under_the_verdict(tmp_path, capsys):
    """Old: all three floors ran. New: the middle one is refused. The verdict stays "worse"."""
    status = (RUN, ("reading", "failed", "First floor", "Not supported: about 17.4 m2 of it is in no room, and the rooms we found have 29.59 m2 of floor."))
    told_blind(tmp_path, capsys, a_run(tmp_path, status=status))
    new = json.loads((tmp_path / "ours.json").read_text())
    old = json.loads(json.dumps(new))
    house = old["houses"]["P-999"]
    house["floors"][1], house["why"] = {**json.loads(json.dumps(house["floors"][0])), "floor": "First floor"}, {}
    (tmp_path / "old.json").write_text(json.dumps(old))
    assert ng.main([str(tmp_path / "m.json"), "--old", str(tmp_path / "old.json"), "--new", str(tmp_path / "ours.json"), "--saved"]) == 0
    got = capsys.readouterr().out
    assert "ran and does not run any more" in got and ": worse." in got
    assert got.index(": worse.") < got.index("One meant to refuse is judged by this") < got.index("Refused as not supported") and "P-999 floor 2" in got and "First floor" not in got


def test_a_silent_rise_on_a_house_that_is_known_stops_also_beside_one_that_is_not():
    """P-3's silent part is not known: it is named, and the two others are compared. What P-3 shows may not hide P-1, nor make the change worse."""
    def side(silent, dark=5.0):
        return {"P-1": ng.Sums(true=100, over=20, silent=silent), "P-2": ng.Sums(true=100, over=20, silent=5), "P-3": ng.Sums(true=100, over=20, silent=dark, unknown=1)}
    got = ng.verdict([side(2)], [side(9)], saved=True)
    assert got.word == "worse" and "what is wrong with no word went up by 7.0 m2 over all but P-3" in got.why and "the silent part of P-3 is not compared" in got.why
    assert ng.verdict([side(2)], [side(2, dark=50)], saved=True).word == "not proven"
    better = {h: ng.Sums(true=100, over=10, silent=1) for h in ("P-1", "P-2")} | {"P-3": ng.Sums(true=100, over=20, silent=5, unknown=1)}
    assert ng.verdict([side(2)], [better], saved=True).word == "not proven"                    # never better while one is not known
