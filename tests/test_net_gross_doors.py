"""The number of doors by house (W1.551; design: architecture/design/evals.md, "Doors, one by one"). Every place is invented, in metres with y up, and each count is made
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
    return ({"form": nd.TRUTH, "houses": {"P-999": {"floors": [{"floor": F, "doors": true}]}}},
            {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": F, "ran": True, "doors": [{"asks": [], **d} for d in ours], "lost_doors": [], **more}]}}})


def parts(x):
    return x.over, x.missed, x.warned, x.silent


def lost(kind, *at):
    return {"kind": kind, "at": list(at) or None}


A, B, OUT = door("T1", 0), door("T2", 5), door("T3", 9, 0, "outside")
CASES = {
    # what: (true, ours, more), inside (over, missed, warned, silent), outside (the same)
    "all three, each as it is": (([A, B, OUT], [door("D1", 0.1), door("D2", 5), door("D3", 9, 0, "outside")], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "one missed and one made up: net 0, gross 2": (([A, B], [door("D1", 0), door("D2", 7)], {}), (1, 1, 0, 2), (0, 0, 0, 0)),
    "0.5 m apart is held": (([A], [door("D1", 0.5)], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "0.6 m apart is not": (([A], [door("D1", 0.6)], {}), (1, 1, 0, 2), (0, 0, 0, 0)),
    "two of ours at one true door: the second is over": (([A], [door("D1", 0.1), door("D2", 0.3)], {}), (1, 0, 0, 1), (0, 0, 0, 0)),
    "an outside door that we call inside": (([OUT], [door("D1", 9)], {}), (1, 0, 0, 1), (0, 1, 0, 1)),
    "one over, with a question that names it": (([], [door("D1", 0, 0, "inside", "no_width")], {}), (1, 0, 1, 0), (0, 0, 0, 0)),
    "one over, with a question that is about no door": (([], [door("D1", 0, 0, "inside", "status")], {}), (1, 0, 0, 1), (0, 0, 0, 0)),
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
    floor, = ng.plain(listed(asked=[doubt("no_width", "D1"), doubt("inside_door_lost", at=[3.0, 0.0]), doubt("door_lost", settled=True)]), {F: 50})
    assert [(d["id"], d["kind"], d["at"], d["asks"]) for d in floor["doors"]] == [
        ("D1", "inside", [0.0, 0.0], ["no_width"]), ("D2", "inside", [5.0, 0.0], []), ("D2/2", "inside", [5.0, 0.0], []), ("D3", "outside", [9.0, 0.0], [])]
    assert floor["lost_doors"] == [{"kind": "inside_door_lost", "at": [3.0, 0.0]}]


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
