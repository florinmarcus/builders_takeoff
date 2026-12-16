"""The BIM comparer (ADR 0094, stage 1 step 2): each object of the BIM model, found or not, and its band.

Invented shapes, sheet mm at 1:100 (10 mm per metre). Plain code; runs in the default suite.
"""
from bim.compare import (Obj, Found, band, compare, summary, wall_axis, covered_share)

SQ = [(0, 0), (40, 0), (40, 30), (0, 30)]          # a 4 x 3 m room


def test_band_edges():
    assert band(1.0) == "within 10%"
    assert band(1.10) == "within 10%"
    assert band(0.80) == "within 25%"
    assert band(1.5) == "within 50%"
    assert band(2.0) == "over 50%"
    assert band(None) == "not found"


def test_wall_axis_is_the_long_midline_of_its_outline():
    (a, b), length_m = wall_axis([(0, 0), (50, 0), (50, 2), (0, 2)])
    assert length_m == 5.0
    assert {a, b} == {(0.0, 1.0), (50.0, 1.0)}


def test_covered_share_counts_only_parallel_runs_near_the_axis():
    axis = ((0.0, 1.0), (50.0, 1.0))
    assert covered_share(axis, [((0, 1.5), (25, 1.5))]) == 0.5           # half its length, 50 mm off
    assert covered_share(axis, [((0, 10), (50, 10))]) == 0.0             # 900 mm off: over the 300 mm limit
    assert covered_share(axis, [((10, -20), (10, 20))]) == 0.0           # crosses it: not parallel


def test_room_found_by_its_centre_and_banded_by_area():
    key = {"L1": [Obj("r1", "IfcSpace", "A101", SQ, 12.0)]}
    rows = compare(key, {"L1": Found(rooms=[("A101", SQ, 13.0)])})
    assert rows[0]["band"] == "within 10%" and rows[0]["ratio"] == 13.0 / 12.0


def test_room_not_found_when_no_shape_holds_its_centre():
    key = {"L1": [Obj("r1", "IfcSpace", "A101", SQ, 12.0)]}
    far = [(100, 100), (140, 100), (140, 130), (100, 130)]
    assert compare(key, {"L1": Found(rooms=[(None, far, 12.0)])})[0]["band"] == "not found"


def test_wall_banded_by_the_share_of_its_length_found():
    key = {"L1": [Obj("w1", "IfcWall", "W", [(0, 0), (50, 0), (50, 2), (0, 2)], None)]}
    rows = compare(key, {"L1": Found(walls=[((0, 1), (40, 1))])})
    assert rows[0]["band"] == "within 25%" and abs(rows[0]["ratio"] - 0.8) < 0.02


def test_door_found_by_an_arc_within_a_metre():
    door = [(20, 0), (29, 0), (29, 2), (20, 2)]
    key = {"L1": [Obj("d1", "IfcDoor", "D", door, None), Obj("d2", "IfcWindow", "W", door, None)]}
    rows = compare(key, {"L1": Found(doors=[(30, 5)])})
    assert [r["band"] for r in rows] == ["found", "found"]
    assert compare(key, {"L1": Found(doors=[(60, 5)])})[0]["band"] == "not found"


def test_every_key_object_gets_a_row_even_when_a_storey_has_nothing_found():
    key = {"L1": [Obj("r1", "IfcSpace", "A101", SQ, 12.0)], "L2": [Obj("w1", "IfcWall", "W", SQ, None)]}
    rows = compare(key, {})
    assert [(r["storey"], r["guid"], r["band"]) for r in rows] == [("L1", "r1", "not found"), ("L2", "w1", "not found")]


def test_summary_counts_bands_cumulatively_by_kind():
    rows = [{"kind": "IfcSpace", "band": "within 10%"}, {"kind": "IfcSpace", "band": "within 50%"},
            {"kind": "IfcSpace", "band": "not found"}]
    s = summary(rows)["IfcSpace"]
    assert s == {"objects": 3, "within 10%": 1, "within 25%": 1, "within 50%": 2, "over 50%": 0, "not found": 1}


def test_room_uses_its_label_point_when_given():
    ell = [(0, 0), (40, 0), (40, 10), (10, 10), (10, 30), (0, 30)]   # an L: its centre (16.7, 13.3) is outside it
    key = {"L1": [Obj("r1", "IfcSpace", "A101", ell, 6.0, at=(5, 20))]}
    rows = compare(key, {"L1": Found(rooms=[("A101", ell, 6.0)])})
    assert rows[0]["band"] == "within 10%"
