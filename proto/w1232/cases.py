"""Scratch (W1.232): small made-up cases for each slip met on the real plan. Run: python proto/w1232/cases.py"""
from __future__ import annotations

import math

from look_again import checked, second, still_open

from bim.reader.floor.lines import Lines, boxed, square_cut, traced
from bim.reader.floor.pictures import around


def drawn(*segs):
    lines = Lines.__new__(Lines)
    lines.all = [((a, b), (c, d)) for a, b, c, d in segs]
    return lines


def test_a_face_drawn_in_pieces_is_one_line_through_them_all():
    """One short piece leans a little; run on over the whole wall it made the wall's thickness run by 8 mm."""
    page = drawn((10, 0, 10, 60), (10, 80, 10, 160), (12.8, 0, 12.8, 20), (12.82, 60, 12.86, 100),
                 (12.8, 120, 12.8, 160), (10, 0, 12.8, 0), (10, 160, 12.8, 160))
    [faces], _, _ = traced({"face_a": [100, 0, 100, 1600], "face_b": [128, 0, 128, 1600]}, page, [], 50)
    a, b = faces
    assert abs(math.dist(a[0], b[0]) - math.dist(a[1], b[1])) * 50 < 5


def test_a_wall_that_is_nearly_all_door_is_measured_on_its_stubs():
    page = drawn((0, 10, 2.5, 10), (0, 12, 1.6, 12), (0, 0, 0, 30), (20, 0, 20, 30))
    [faces], note, _ = traced({"face_a": [0, 100, 200, 100], "face_b": [0, 120, 200, 120]}, page, [], 50)
    assert note == ""
    assert math.dist(*faces[0]) == 20.0


def test_a_strip_that_runs_into_another_is_cut_square():
    a, b = square_cut(((11.7, 0), (11.7, 60)), ((0, 0), (0, 60)), [[(-2, 57), (8, 57), (8, 200), (-2, 200)]])
    assert a == ((11.7, 0), (11.7, 57)) and b == ((0, 0), (0, 57))


def test_a_pier_beside_a_wall_that_leans_leaves_no_slit():
    page = drawn((10, 0, 10.1, 100), (14, 40, 14, 60), (10, 40, 14, 40), (10, 60, 14, 60))
    wall = [(8, 0), (10.001, 0), (10.101, 100), (8.1, 100)]
    pier = boxed((10, 40, 14, 60), page, [wall])
    assert min(p[0] for p in pier) <= 10.03


def test_an_end_stops_at_a_line_square_across_not_at_a_hatch_line():
    page = drawn((0, 10, 50, 10), (0, 14, 50, 14), (0.4, 0, 0.4, 30), (50, 0, 50, 30), (-8, 20, 8, 4))
    [faces], _, _ = traced({"face_a": [0, 100, 500, 100], "face_b": [0, 140, 500, 140]}, page, [], 50)
    assert faces[0][0] == (0.4, 10) and faces[1][0] == (0.4, 14)


def test_a_stub_shorter_than_the_reach_is_not_cut_to_nothing_at_its_other_end():
    """Both of its ends look at the one line drawn across there (W1.336)."""
    page = drawn((10, 20, 10, 22), (12.8, 20, 12.8, 22), (0, 20, 40, 20))
    [faces], note, _ = traced({"face_a": [100, 200, 100, 214], "face_b": [128, 200, 128, 208]}, page, [], 50)
    assert min(math.dist(*f) for f in faces) > 0.7
    assert note.startswith("1 end")


def answers(asks, gaps=()):
    return {"rooms": {"R1": {"region": "RG4"}}, "walls": {"W1": {"id": "T3.2"}}, "gaps": list(gaps),
            "floor_check": {"asks": [{"kind": k, "ids": i, "at": at, "names": n} for k, i, at, n in asks]}}


def test_one_room_with_two_reasons_is_one_place():
    got = still_open(answers([("two names", ["R1", "W1"], [1, 2], []), ("larger than printed", ["R1", "W1"], None, [])]),
                     [{"id": "RG4", "at": [5, 6]}], {})
    assert [(x["id"], x["at"], len(x["says"])) for x in got] == [("A1", [1, 2], 2)]


def test_a_room_with_no_printed_name_is_shown_in_its_middle():
    got = still_open(answers([("smaller than printed", ["R1"], None, [])]), [{"id": "RG4", "at": [5, 6]}], {})
    assert got[0]["at"] == [5, 6]


def test_no_count_and_no_area_is_shown():
    got = still_open(answers([("open space", ["W1"], [1, 2], ["HALL"])]), [], {})
    assert set(got[0]) == {"id", "room", "at", "says", "names"} and not any(c.isdigit() for t in got[0]["says"] for c in t)


def test_only_a_wall_end_nobody_closed_is_open():
    gaps = [{"id": "G1", "from": "W1", "start": [0, 0], "end": None, "closed_as": None},
            {"id": "G2", "from": "W1", "start": [1, 0], "end": None, "closed_as": None},
            {"id": "G3", "from": "W1", "start": [2, 0], "end": [3, 0], "closed_as": "glazed screen"},
            {"id": "G4", "from": "W1", "start": [4, 0], "end": [5, 0], "closed_as": None}]
    words = {"G1": {"what": "not sure"}, "G2": {"what": "already closed"}, "G4": {"what": "not sure"}}
    got = still_open(answers([], gaps), [], words)
    assert [(x["id"], x["at"]) for x in got] == [("E1", [0, 0]), ("E2", [4, 0])] and got[0]["says"][0].startswith("T3 ")


FIRST = {"H": {"H1": "inside wall", "H2": "outside wall"}, "walls": [{"id": "T1"}, {"id": "T2"}, {"id": "T3"}], "piers": [{"id": "K1"}]}
LOOK = {"open": {"A1": {"what": "wall missed"}}, "H": {"H1": "not a wall"}, "drop": ["T2"],
        "walls": [{"id": "L1", "replaces": "T3"}, {"id": "L2", "replaces": ""}], "piers": [{"id": "M1"}]}


def test_the_second_look_changes_labels_drops_replaces_and_adds():
    got = second(FIRST, LOOK)
    assert [w["id"] for w in got["walls"]] == ["T1", "L1", "L2"] and [p["id"] for p in got["piers"]] == ["K1", "M1"]
    assert got["H"] == {"H1": "not a wall", "H2": "outside wall"} and [w["id"] for w in FIRST["walls"]] == ["T1", "T2", "T3"]


def test_an_answer_that_leaves_an_id_out_or_names_one_it_was_not_given_is_refused():
    known = ({"A1"}, {"H1", "H2"}, {"T1", "T2", "T3"})
    assert checked(LOOK, *known) is None
    for wrong in ({"open": {}}, {"open": {"A1": {"what": "a door"}}}, {"H": {"H9": "inside wall"}}, {"H": {"H1": "wall"}},
                  {"drop": ["T9"]}, {"walls": [{"id": "T1"}]}, {"walls": [{"id": "L1", "replaces": "T9"}]}, {"piers": [{"id": "K1"}]}):
        assert checked(LOOK | wrong, *known), wrong


def test_the_corners_round_two_faces_do_not_cross_whichever_way_each_runs():
    a = ((0, 0), (10, 0))
    assert around(a, ((0, 2), (10, 2))) == around(a, ((10, 2), (0, 2))) == [(0, 0), (10, 0), (10, 2), (0, 2)]


if __name__ == "__main__":
    for name, case in list(globals().items()):
        if name.startswith("test_"):
            try:
                case()
                print("pass", name)
            except (AssertionError, TypeError) as e:
                print("FAIL", name, repr(e))
