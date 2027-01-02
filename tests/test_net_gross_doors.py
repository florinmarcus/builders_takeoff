"""The number of doors by house (W1.551; design: architecture/design/evals-by-house.md, "Doors, one by one"). Every place is invented, in metres with y up, and each count is made
by hand beside it."""
from __future__ import annotations

import json

import pytest

from evals import net_gross as ng
from evals import net_gross_doors as nd

F = "Ground floor"


def door(i, x, y=0.0, kind="inside", *asks):
    return {"id": i, "kind": kind, "at": [x, y], **({"asks": list(asks)} if asks else {})}


def files(true, ours, **more):
    return ({"form": nd.TRUTH, "houses": {"P-999": {"floors": [{"floor": F, "doors": true, "looked_for": ["inside", "outside"]}]}}},
            {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": F, "ran": True, "doors": [{"asks": [], **d} for d in ours], "lost_doors": [], **more}]}}})


def parts(x):
    return x.over, x.missed, x.warned, x.silent


def lost(kind, *at):
    return {"kind": kind, "at": list(at) or None, "rooms": [], "openings": []}


def box(x, y):
    """The outline of a room of 2 x 2 m."""
    return [[[x, y], [x + 2, y], [x + 2, y + 2], [x, y + 2]]]


A, B, OUT = door("T1", 0), door("T2", 5), door("T3", 9, 0, "outside")
CASES = {
    # what: (true, ours, more), inside (over, missed, warned, silent), outside (the same)
    "all three, each as it is": (([A, B, OUT], [door("D1", 0.1), door("D2", 5), door("D3", 9, 0, "outside")], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "one missed and one made up: net 0, gross 2": (([A, B], [door("D1", 0), door("D2", 7)], {}), (1, 1, 0, 2), (0, 0, 0, 0)),
    "0.5 m apart is held": (([A], [door("D1", 0.5)], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "0.6 m apart is not": (([A], [door("D1", 0.6)], {}), (1, 1, 0, 2), (0, 0, 0, 0)),
    "two of ours at one true door: the second is over": (([A], [door("D1", 0.1), door("D2", 0.3)], {}), (1, 0, 0, 1), (0, 0, 0, 0)),
    "an outside door that we call inside": (([OUT], [door("D1", 9)], {}), (1, 0, 0, 1), (0, 1, 0, 1)),
    "one over, with a question that names it": (([], [door("D1", 0, 0, "inside", "two_doors")], {}), (1, 0, 1, 0), (0, 0, 0, 0)),
    "one over, with a question that is about no door": (([], [door("D1", 0, 0, "inside", "status")], {}), (1, 0, 0, 1), (0, 0, 0, 0)),
    "one over, with questions on its size alone": (([], [door("D1", 0, 0, "inside", "no_width", "schedule")], {}), (1, 0, 0, 1), (0, 0, 0, 0)),
    "one missed 1 m from one of ours that is asked about": (([A, door("T2", 1)], [door("D1", 0, 0, "inside", "door")], {}), (0, 1, 1, 0), (0, 0, 0, 0)),
    "the same 1.1 m from it": (([A, door("T2", 1.1)], [door("D1", 0, 0, "inside", "door")], {}), (0, 1, 0, 1), (0, 0, 0, 0)),
    "a second door may stand in front of one of ours: that says nothing of one missed 8 m away": (
        ([A, door("T2", 8)], [door("D1", 0, 0, "inside", "door_in_front")], {"lost_doors": [lost("door_in_front") | {"openings": [[0, 0]]}]}), (0, 1, 0, 1), (0, 0, 0, 0)),
    "the same of one missed 0.9 m away": (
        ([A, door("T2", 0.9)], [door("D1", 0, 0, "inside", "door_in_front")], {"lost_doors": [lost("door_in_front") | {"openings": [[0, 0]]}]}), (0, 1, 1, 0), (0, 0, 0, 0)),
    "and of ours itself, where it is over": (([], [door("D1", 0, 0, "inside", "door_in_front")], {"lost_doors": [lost("door_in_front") | {"openings": [[0, 0]]}]}), (1, 0, 1, 0), (0, 0, 0, 0)),
    "a door may stand before an open way that we hold at 5 m: of the door missed there, and not of the other": (
        ([A, B], [], {"lost_doors": [lost("door_before_way") | {"openings": [[5.3, 0]]}]}), (0, 2, 1, 1), (0, 0, 0, 0)),
    "a lost door with no place, by the room it names, 0.4 m from it": (([A, B], [], {"lost_doors": [lost("inside_door_lost") | {"rooms": [box(5.4, 0)]}]}), (0, 2, 1, 1), (0, 0, 0, 0)),
    "by two rooms, of which one is far from either door": (
        ([A, B], [], {"lost_doors": [lost("inside_door_lost") | {"rooms": [box(5.4, 0), box(50, 0)]}]}), (0, 2, 0, 2), (0, 0, 0, 0)),
    "one that may be either of two and one that may be the first alone: both warn": (
        ([A, B], [], {"lost_doors": [lost("inside_door_lost"), lost("inside_door_lost") | {"rooms": [box(0, 0)]}]}), (0, 2, 2, 0), (0, 0, 0, 0)),
    "a lost door at the place of one of two missed": (([A, B], [], {"lost_doors": [lost("inside_door_lost", 5.2, 0)]}), (0, 2, 1, 1), (0, 0, 0, 0)),
    "one at a place where none is missed": (([A, B], [], {"lost_doors": [lost("inside_door_lost", 3, 0)]}), (0, 2, 0, 2), (0, 0, 0, 0)),
    "one with no place": (([A, B], [], {"lost_doors": [lost("inside_door_lost")]}), (0, 2, 1, 1), (0, 0, 0, 0)),
    "two with one place warn of one door, as each place has one": (([A, B], [], {"lost_doors": [lost("inside_door_lost", 0, 0)] * 2}), (0, 2, 1, 1), (0, 0, 0, 0)),
    "a lost door of no kind warns once over both tables": (([A, OUT], [], {"lost_doors": [lost("door_lost", 9, 0.1)]}), (0, 1, 0, 1), (0, 1, 1, 0)),
    "a lost outside door says nothing of an inside one": (([A], [], {"lost_doors": [lost("outside_door_lost")]}), (0, 1, 0, 1), (0, 0, 0, 0)),
    "a question on all openings of the floor warns of nothing": (([OUT], [], {"lost_doors": [lost("openings_asked")]}), (0, 0, 0, 0), (0, 1, 0, 1)),
    "a door whose kind nobody can tell, held and missed": (
        ([door("T1", 0, 0, "either way"), door("T2", 5, 0, "either way")], [door("D1", 0)], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "a true door nearer by takes ours before such a one": (([A, door("T2", 0.4, 0, "either way")], [door("D1", 0.1)], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "a floor that did not run is missed, and told": (([A, OUT], [], {"ran": False, "told": "x"}), (0, 1, 1, 0), (0, 1, 1, 0)),
}


@pytest.mark.parametrize("case", CASES)
def test_each_drawn_case_gives_the_count_by_hand(case):
    (true, ours, more), *want = CASES[case]
    assert [parts(nd.score(*files(true, ours, **more), kind)[0]) for kind in nd.TABLES] == want


def test_beside_the_table_stands_what_the_count_does_not_say():
    """D1 is held 0.3 m off. D2 is an outside door that we call inside. T4 and T5 are of a kind nobody can tell, and D4 holds one of them."""
    true = [A, OUT, door("T4", 20, 0, "either way"), door("T5", 30, 0, "either way")]
    x, y = (nd.score(*files(true, [door("D1", 0.3), door("D2", 9), door("D4", 20)]), k)[0] for k in nd.TABLES)
    assert (x.far, x.over_as, x.missed_as, x.either, x.aside) == (1, {"outside": 1}, {}, 2, 1) and (y.missed_as, y.far) == ({"inside": 1}, 0)
    got = "\n".join(nd.table("Ours", {"P-999": x}, "inside"))
    assert "1 held further off than 0.25 m" in got and "1 of the over are truly outside" in got and "2 true doors of a kind that nobody can tell" in got


NUMBERS = {
    # what: (true inside, true outside, ours, more), inside (over, missed, warned, silent), outside (the same)
    "3 of 5 inside doors, two lost of which one may be outside": (
        (5, 1, [door(f"D{n}", n) for n in range(3)], {"lost_doors": [lost("inside_door_lost"), lost("door_lost")]}), (0, 2, 2, 0), (0, 1, 0, 1)),
    "one too many, and one of ours asked about: nobody knows which is the one too many, so it is silent": (
        (1, 0, [door("D1", 0, 0, "inside", "door"), door("D2", 1)], {}), (1, 0, 0, 1), (0, 0, 0, 0)),
    "one missed, and a second door may stand in front of one of ours: that is none named as lost": (
        (2, 0, [door("D1", 0, 0, "inside", "door_in_front")], {"lost_doors": [lost("door_in_front") | {"openings": [[0, 0]]}]}), (0, 1, 0, 1), (0, 0, 0, 0)),
    "one missed and one made up cancel unseen": ((1, 0, [door("D1", 50)], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "a floor that did not run": ((2, 1, [], {"ran": False, "told": "x"}), (0, 2, 2, 0), (0, 1, 1, 0)),
}


@pytest.mark.parametrize("case", NUMBERS)
def test_where_we_have_numbers_alone_the_difference_is_told(case):
    (inside, outside, ours, more), *want = NUMBERS[case]
    measured, mine = files({"inside": inside, "outside": outside}, ours, **more)
    assert [parts(nd.score(measured, mine, kind, by_number=True)[0]) for kind in nd.TABLES] == want
    assert nd.score(measured, mine) == [] and nd.not_measured(measured) == []


def test_floors_with_numbers_alone_are_a_sum_of_their_own_at_least_and_prove_nothing(tmp_path, capsys):
    """Two floors by place and one by number. Of the last both inside doors are missed in the old version, and none in the new one."""
    def put(name, last):
        measured, mine = files([A, B, OUT], [door("D1", 0), door("D2", 5), door("D3", 9, 0, "outside")])
        measured["houses"]["P-999"]["floors"].append({"floor": "First floor", "doors": {"inside": 2, "outside": 0}})
        mine["houses"]["P-999"]["floors"].append({"floor": "First floor", "ran": True, "doors": [{"asks": [], **d} for d in last], "lost_doors": []})
        (tmp_path / "m").write_text(json.dumps(measured))
        (tmp_path / name).write_text(json.dumps(mine))
    put("o", [])
    put("n", [door("D8", 1), door("D9", 3)])
    assert nd.main([str(tmp_path / "m"), "--old", str(tmp_path / "o"), "--new", str(tmp_path / "n"), "--saved"]) == 0
    got = capsys.readouterr().out
    assert got.count("New: inside doors, number\n") == 1 and got.count("New: inside doors, where we have numbers alone") == 1
    assert "| all | 2 | 2 | +0 (+0%) | 0 (0%) |" in got and "GROSS, at least" in got and "| all | 2 | 0 | -2 (-100%) | 2 (100%) |" in got
    assert "Verdict on the number of inside doors, where we have numbers alone: not proven" in got and ": better" not in got and ": worse" not in got


def test_a_floor_with_numbers_alone_that_stops_running_is_worse_though_its_numbers_prove_nothing(tmp_path, capsys):
    def put(name, ran):
        measured, mine = files([A], [door("D1", 0)])
        measured["houses"]["P-999"]["floors"].append({"floor": "First floor", "doors": {"inside": 2, "outside": 0}})
        mine["houses"]["P-999"]["floors"].append({"floor": "First floor", "ran": ran, "doors": [{"asks": [], **door("D8", 1)}] if ran else [], "lost_doors": [], **({} if ran else {"told": "x"})})
        (tmp_path / "m").write_text(json.dumps(measured))
        (tmp_path / name).write_text(json.dumps(mine))
    put("o", True)
    put("n", False)
    assert nd.main([str(tmp_path / "m"), "--old", str(tmp_path / "o"), "--new", str(tmp_path / "n"), "--saved"]) == 0
    got = capsys.readouterr().out
    assert "where we have numbers alone: worse. P-999, floor 2, ran and does not run any more; " in got
    # and of the doors by place, though that floor has none of them: whoever reads this table alone is told too
    assert "Verdict on the number of inside doors: worse. P-999, floor 2, ran and does not run any more" in got
    assert nd.main([str(tmp_path / "m"), "--old", str(tmp_path / "n"), "--new", str(tmp_path / "o"), "--saved"]) == 0
    assert "where we have numbers alone: not proven" in capsys.readouterr().out


@pytest.mark.parametrize("wrong", [{"inside": 5, "outside": 1, "either way": 1}, {"inside": 5}, {"inside": 5, "outside": "1"}, {"inside": 5, "outside": -1}])
def test_numbers_that_are_not_one_for_each_kind_stop_the_count(wrong):
    with pytest.raises(ng.Stopped, match="a number for inside and for outside"):
        nd.score(*files(wrong, []), by_number=True)


def test_a_floor_where_only_some_doors_were_counted_has_no_score_and_is_named(tmp_path, capsys):
    """A number of them would pass for all there are, and ours for too many."""
    measured, mine = files(nd.IN_PART, [door("D1", 0), door("D2", 5)])
    assert nd.score(measured, mine) == nd.score(measured, mine, by_number=True) == [] and nd.not_measured(measured) == ["P-999, floor 1 (counted in part)"]
    with pytest.raises(ng.Stopped, match="in part"):
        nd.score(*files("some", []))


@pytest.mark.parametrize("ran", [True, False])
def test_a_house_with_a_floor_counted_in_part_is_never_called_whole(tmp_path, capsys, ran):
    measured, mine = files([A], [door("D1", 0)])
    measured["houses"]["P-999"]["floors"].append({"floor": "First floor", "doors": nd.IN_PART})
    mine["houses"]["P-999"]["floors"].append({"floor": "First floor", "ran": ran, "doors": [], "lost_doors": []})
    for name, x in (("m", measured), ("n", mine)):
        (tmp_path / name).write_text(json.dumps(x))
    assert nd.main([str(tmp_path / "m"), "--new", str(tmp_path / "n")]) == 0
    got = capsys.readouterr().out
    assert "whole" not in got and "P-999, floor 2 (counted in part)" in got and "1 of 1 floors whose doors were counted" in got


def test_a_file_whose_lost_doors_say_nothing_of_rooms_has_no_score():
    """Made before they did: each such door would pass for one that may be anywhere on its floor."""
    for true in ([A], {"inside": 1, "outside": 0}):
        measured, mine = files(true, [], lost_doors=[{"kind": "inside_door_lost", "at": None}])
        with pytest.raises(ng.NoScore, match="make it again"):
            nd.score(measured, mine, by_number=isinstance(true, dict))


def test_whether_it_ran_is_told_of_all_floors_in_both_tables(tmp_path, capsys):
    """The ground floor is measured by place, and ran; the first floor by number, and did not: the house is not whole."""
    measured, mine = files([A], [door("D1", 0)])
    measured["houses"]["P-999"]["floors"].append({"floor": "First floor", "doors": {"inside": 2, "outside": 0}})
    for name, x in (("m", measured), ("n", mine)):
        (tmp_path / name).write_text(json.dumps(x))
    assert nd.main([str(tmp_path / "m"), "--new", str(tmp_path / "n")]) == 0
    got = capsys.readouterr().out
    assert got.count("1 of 2 floors whose doors were counted. Not: P-999, floor 2: 2.0 doors") == 2 and "1 of 1" not in got


def test_what_rests_on_the_kind_door_alone_is_told():
    """D1 is over and asked about by `door` alone; D2 by it and another. T9 is missed beside D1."""
    x, = nd.score(*files([door("T9", 0.8)], [door("D1", 0, 0, "inside", "door"), door("D2", 20, 0, "inside", "door", "two_doors")]))
    assert (x.warned, x.by_door) == (3, 2) and "2 warned of by `door` alone" in "\n".join(nd.table("Ours", {"P-999": x}, "inside"))


def test_a_floor_where_nobody_counted_doors_has_no_score_and_one_with_no_doors_in_our_file_stops_it():
    measured, mine = files(None, [])
    assert nd.score(measured, mine) == [] and nd.not_measured(measured) == ["P-999, floor 1"]
    measured, mine = files([A], [])
    del mine["houses"]["P-999"]["floors"][0]["doors"]
    with pytest.raises(ng.Stopped, match="make it again"):
        nd.score(measured, mine)


@pytest.mark.parametrize("wrong", [[door("T1", 0, 0, "window")], [A, A]])
def test_a_kind_nobody_knows_and_one_id_twice_stop_the_count(wrong):
    with pytest.raises(ng.Stopped):
        nd.score(*files(wrong, []))


def listed(quantity=3, asked=()):
    """A list with D1 and D2 on one line, and at D2 two doors side by side on a line of their own; D3 outside; D4 an open way on no line."""
    from tests.test_net_gross import listed as of_rooms
    got = of_rooms(*asked)
    got["doors"] = {i: {"storey": F, "kind": kind, "mark": None, "at": [x, 0.0], "clear": True} for i, x, kind in (("D1", 0.0, "door"), ("D2", 5.0, "door"), ("D3", 9.0, "door"), ("D4", 12.0, "opening"))}
    for item, n, ids in (("Inside door", 1, ["D1"]), ("Inside door", quantity - 1, ["D2"]), ("Outside door", 1, ["D3"])):
        got["lines"].append({"storey": F, "item": item, "what": "single", "quantity": n, "elements": ids, "apart": False})
    return got


def test_ours_is_what_stands_on_the_lines_of_the_list():
    from tests.test_net_gross import doubt
    got = listed(asked=[doubt("no_width", "D1"), doubt("inside_door_lost", "R1", "W1", at=[3.0, 0.0]), doubt("door_lost", settled=True), doubt("door_before_way", "D4")])
    floor, = ng.plain(got, {F: 50})
    assert [(d["id"], d["kind"], d["at"], d["asks"]) for d in floor["doors"]] == [
        ("D1", "inside", [0.0, 0.0], ["no_width"]), ("D2", "inside", [5.0, 0.0], []), ("D2/2", "inside", [5.0, 0.0], []), ("D3", "outside", [9.0, 0.0], [])]
    assert floor["lost_doors"] == [{"kind": "inside_door_lost", "at": [3.0, 0.0], "rooms": [got["rooms"]["R1"]["loops"]], "openings": []},
                                   {"kind": "door_before_way", "at": None, "rooms": [], "openings": [[12.0, 0.0]]}]


def test_a_line_whose_doors_do_not_add_up_stops_it():
    got = listed()
    got["lines"][-1]["elements"] = ["D1", "D3"]
    with pytest.raises(ng.Stopped, match="doors"):
        ng.plain(got, {F: 50})


def test_a_list_that_the_product_wrote_is_scored(tmp_path):
    """The drawn house of the list's own tests has one inside door on each floor."""
    from tests.test_net_gross_walls import drawn_list
    for floor in ng.plain(drawn_list(tmp_path), {F: 50, "First floor": 50}):
        assert [d["kind"] for d in floor["doors"]] == ["inside"]
        measured, _ = files([{"id": "T1", "kind": "inside", "at": floor["doors"][0]["at"]}], [])
        x, = nd.score(measured, {"form": ng.OURS, "houses": {"P-999": {"floors": [{**floor, "floor": F}]}}})
        assert (x.true, x.ours, x.gross) == (1, 1, 0)


def test_the_command_prints_a_table_and_a_verdict_for_each_kind(tmp_path, capsys):
    """Two doors, of which the old version missed one."""
    for name, x in zip(("m", "o", "n"), (*files([A, B, OUT], [door("D1", 0)]), files([], [door("D1", 0), door("D2", 5)])[1]), strict=True):
        (tmp_path / name).write_text(json.dumps(x))
    assert nd.main([str(tmp_path / "m"), "--old", str(tmp_path / "o"), "--new", str(tmp_path / "n"), "--saved"]) == 0
    got = capsys.readouterr().out
    assert "| P-999 | 2 | 1 | -1 (-50%) | 1 (50%) | 0 | 1 | 0 | 1 (50%) |" in got and got.count("Verdict on the number of") == 2
    assert "Verdict on the number of inside doors: not proven. One house only" in got


def test_the_names_it_looks_for_are_those_of_the_list():
    from bim.joblist import lines as li
    from bim.joblist.doubts import KINDS
    assert tuple(nd.TABLES.values()) == (li.INSIDE_DOOR, li.OUTSIDE_DOOR) and set(nd.SAYS_NO_DOOR) <= set(KINDS)


# ---- a kind that nobody counted (the scorer's trial of W1.577) ----------------------------------------------------------------------------------------

def house(*floors, ours=()):
    """Floors of the measure, each beside the same doors of ours."""
    names = [f"Floor {n}" for n in range(len(floors))]
    return ({"form": nd.TRUTH, "houses": {"P-999": {"floors": [{"floor": n, **f} for n, f in zip(names, floors, strict=True)]}}},
            {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": n, "ran": True, "doors": [{"asks": [], **d} for d in ours], "lost_doors": []} for n in names]}}})


MINE = [door("D1", 0), door("D2", 20, 0, "outside")]


def test_a_kind_of_door_that_nobody_counted_in_a_house_is_in_no_sum_and_is_named():
    """Ours of that kind are neither too many nor silent. An "either way" does not show that somebody looked."""
    measured, mine = house({"doors": [A, door("T9", 40, 0, nd.EITHER)]}, {"doors": [A]}, ours=MINE)
    assert nd.score(measured, mine, "outside") == [] and nd.not_measured(measured, "outside") == ["P-999, floor 1", "P-999, floor 2"]
    assert [parts(x) for x in nd.score(measured, mine)] == [(0, 0, 0, 0)] * 2 and nd.not_measured(measured) == []


def test_a_floor_says_which_kind_is_not_whole_or_that_somebody_looked():
    measured, mine = house({"doors": [A, OUT], "not_measured": ["inside"]}, {"doors": [A, OUT]}, {"doors": [OUT], "looked_for": ["inside"]}, {"doors": {"inside": None, "outside": 1}}, ours=MINE)
    assert [(x.number, x.true, x.ours) for x in nd.score(measured, mine)] == [(2, 1, 1), (3, 0, 1)] and nd.not_measured(measured) == ["P-999, floor 1", "P-999, floor 4"]
    assert len(nd.score(measured, mine, "outside")) == 3 and nd.score(measured, mine, by_number=True) == [] and nd.not_measured(measured, "outside") == []
    got, = nd.score(measured, mine, "outside", by_number=True)
    assert (got.number, got.true, got.ours) == (4, 1, 1)


@pytest.mark.parametrize("word", ["not_measured", "looked_for"])
def test_a_word_that_is_no_kind_stops_the_count(word):
    with pytest.raises(ng.Stopped, match="'insde' is no kind of doors"):
        nd.score(*house({"doors": [A], word: ["insde"]}))


def test_the_measure_of_another_tool_is_refused_in_a_sentence():
    import evals.net_gross_walls as nw
    doors, mine = files([A], [])
    for tool, measured in ((nw, doors), (nd, {"form": nw.TRUTH, "houses": {"P-999": {"floors": [{"floor": F, "walls": []}]}}})):
        with pytest.raises(ng.Stopped, match="a file is in the form"):
            tool.score(measured, mine)


def test_what_is_refused_is_named_and_not_judged_where_we_have_numbers_alone(tmp_path, capsys):
    """One floor by number, which ran and is refused now: one missed and one made up cancel there, so no gross of it is told."""
    def put(name, **more):
        measured, mine = files({"inside": 2, "outside": 0}, [door("D1", 0)] if not more else [], **more)
        mine["houses"]["P-999"]["why"] = {F: ng.REASONS["Not supported"]} if more else {}
        (tmp_path / "m").write_text(json.dumps(measured))
        (tmp_path / name).write_text(json.dumps(mine))
    put("o")
    put("n", ran=False, told="x")
    assert nd.main([str(tmp_path / "m"), "--old", str(tmp_path / "o"), "--new", str(tmp_path / "n"), "--saved"]) == 0
    got = capsys.readouterr().out
    assert "Refused as not supported, of the floors that ran: P-999 floor 1. Nobody knows their gross" in got and "gross or more" not in got and "What still runs" not in got
