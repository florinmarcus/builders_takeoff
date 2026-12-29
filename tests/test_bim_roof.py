"""Roofs in the BIM model (W1.330; architecture/design/bim-model-roof.md). Every roof is drawn by code, its sizes invented; every number is worked out by hand:
the gable roof is 10 x 8 m on plan, ridge along the middle, 30 degrees: 80 / cos 30 = 92.376 m2; a verge is 4 / cos 30 = 4.619 m."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, RoofIn, RoofPartIn, RoofSide, Source, Value
from bim.bimmodel import roof_quantities as qty
from bim.bimmodel.roof_rules import pitch_beside
from tests.test_bim_model import refuse

SRC = Source("A-104", 1, "sides picked on the roof plan")
COS30, TAN30 = math.cos(math.radians(30)), math.tan(math.radians(30))


def deg(n, basis=Basis.DIMENSIONED, question=None):
    return Value(n, basis, question)


def part(kind, corners, kinds=None, pitch=None, **more):
    """`corners` in order; `kinds[i]` is the side from corner i to the next."""
    n = len(corners)
    kinds = kinds or ["other"] * n
    sides = tuple(RoofSide(corners[i], corners[(i + 1) % n], kinds[i]) for i in range(n))
    return RoofPartIn("house", kind, sides, SRC, Basis.SCALED, pitch=None if pitch is None else pitch if isinstance(pitch, Value) else deg(pitch), **more)


def roof(outline, *parts, close=True):
    m = BimModel()
    assert m.add_roof(RoofIn("house", (tuple(outline),), SRC, Basis.SCALED)).accepted
    ids = []
    for p in parts:
        got = m.add_roof_part(p)
        assert got.accepted, got
        ids.append(got.id)
    if close:
        got = m.close_roof("house")
        assert got.accepted, got
    return m, ids


BOX = [(0, 0), (10, 0), (10, 8), (0, 8)]
SOUTH = part("slope", [(0, 0), (10, 0), (10, 4), (0, 4)], ["eaves", "verge", "ridge", "verge"], 30)
NORTH = part("slope", [(0, 4), (10, 4), (10, 8), (0, 8)], ["ridge", "verge", "eaves", "verge"], 30)
# hipped, one pitch: hips at 45 degrees on plan, ridge from (4, 4) to (6, 4)
HIP = [part("slope", [(0, 0), (10, 0), (6, 4), (4, 4)], ["eaves", "hip", "ridge", "hip"], 30),
       part("slope", [(10, 0), (10, 8), (6, 4)], ["eaves", "hip", "hip"], 30),
       part("slope", [(10, 8), (0, 8), (4, 4), (6, 4)], ["eaves", "hip", "ridge", "hip"], 30),
       part("slope", [(0, 8), (0, 0), (4, 4)], ["eaves", "hip", "hip"], 30)]



def test_a_gable_roof_by_hand():
    m, ids = roof(BOX, SOUTH, NORTH)
    t = qty.roof_totals(m, "house")
    assert t.slope_area.number == pytest.approx(80 / COS30)
    assert t.slope_area.basis is Basis.CALCULATED
    assert t.plan_area.number == pytest.approx(80)
    assert t.sides["ridge"].number == pytest.approx(10)            # shared by both slopes, counted once
    assert t.sides["eaves"].number == pytest.approx(20)
    assert t.sides["verge"].number == pytest.approx(4 * 4 / COS30)
    assert qty.slope_area(m, ids[0]).number == pytest.approx(40 / COS30)


def test_a_hipped_roof_the_hips_rise():
    m, _ = roof(BOX, *HIP)
    t = qty.roof_totals(m, "house")
    assert t.slope_area.number == pytest.approx(80 / COS30)
    assert t.sides["hip"].number == pytest.approx(4 * math.hypot(4 * math.sqrt(2), 4 * TAN30))
    assert t.sides["ridge"].number == pytest.approx(2)


def test_two_pitches_meet_only_where_the_hip_says_so():
    """End slopes 45, sides 30: the hip runs in 4 tan 30 = 2.309 m for 4 m up the side, and one pitch gives the other."""
    x = 4 * TAN30
    south = part("slope", [(0, 0), (10, 0), (10 - x, 4), (x, 4)], ["eaves", "hip", "ridge", "hip"], 30)
    north = part("slope", [(10, 8), (0, 8), (x, 4), (10 - x, 4)], ["eaves", "hip", "ridge", "hip"], 30)
    east = part("slope", [(10, 0), (10, 8), (10 - x, 4)], ["eaves", "hip", "hip"], 45)
    west = part("slope", [(0, 8), (0, 0), (x, 4)], ["eaves", "hip", "hip"], 45)
    roof(BOX, south, north, east, west)
    assert pitch_beside(30, RoofSide((10, 0), (10 - x, 4)), (1, 0), (0, -1)) == pytest.approx(45)
    m, _ = roof(BOX, south, north, east, replace(west, pitch=deg(30)), close=False)
    got = refuse(m, lambda m: m.close_roof("house"), "slopes-meet")
    assert got.numbers["off_deg"] == pytest.approx(15, abs=5)


def test_an_assumed_pitch_is_not_judged_by_its_neighbour_and_every_total_says_so():
    m = BimModel()
    m.add_roof(RoofIn("house", (tuple(BOX),), SRC, Basis.SCALED))
    q = m.ask("two sheets give two pitches", "roof", ("west",)).id
    for p in (*HIP[:3], replace(HIP[3], pitch=Value(50, Basis.ASSUMED, q))):
        assert m.add_roof_part(p).accepted
    assert m.close_roof("house").accepted
    t = qty.roof_totals(m, "house")
    assert (t.slope_area.basis, t.slope_area.question) == (Basis.ASSUMED, q)
    assert t.plan_area.basis is Basis.CALCULATED


def test_a_missing_pitch_leaves_the_area_missing_and_the_plan_area_known():
    m = BimModel()
    m.add_roof(RoofIn("house", (tuple(BOX),), SRC, Basis.SCALED))
    q = m.ask("no sheet gives the pitch", "roof", ("south",)).id
    for p in (replace(SOUTH, pitch=Value(None, Basis.MISSING, q)), NORTH):
        assert m.add_roof_part(p).accepted
    assert m.close_roof("house").accepted
    t = qty.roof_totals(m, "house")
    assert (t.slope_area.number, t.slope_area.question) == (None, q)
    assert t.plan_area.number == pytest.approx(80)
    assert t.sides["eaves"].number == pytest.approx(20)            # level: needs no pitch
    assert t.sides["verge"].number is None


def test_an_l_roof_has_a_valley_and_a_flat_top_has_a_top():
    """A 10 x 8 roof all falling to a 2 x 4 m flat: tops, no ridge. And a valley: two slopes fall to the line between them."""
    flat = part("flat", [(4, 3), (6, 3), (6, 5), (4, 5)])
    around = [part("slope", [(0, -1), (10, -1), (6, 3), (4, 3)], ["eaves", "hip", "top", "hip"], 30),
              part("slope", [(10, -1), (10, 9), (6, 5), (6, 3)], ["eaves", "hip", "top", "hip"], 30),
              part("slope", [(10, 9), (0, 9), (4, 5), (6, 5)], ["eaves", "hip", "top", "hip"], 30),
              part("slope", [(0, 9), (0, -1), (4, 3), (4, 5)], ["eaves", "hip", "top", "hip"], 30)]
    m, _ = roof([(0, -1), (10, -1), (10, 9), (0, 9)], flat, *around)
    t = qty.roof_totals(m, "house")
    assert t.flat_area.number == pytest.approx(4)
    assert t.sides["top"].number == pytest.approx(8)
    a = part("slope", [(0, 0), (4, 4), (0, 4)], ["valley", "ridge", "verge"], 30)
    b = part("slope", [(0, 0), (4, 0), (4, 4)], ["verge", "ridge", "valley"], 30)
    m, _ = roof([(0, 0), (4, 0), (4, 4), (0, 4)], a, b, close=False)
    q = m.ask("a ridge with one slope", "roof", ("a",)).id
    assert m.close_roof("house", q).accepted
    t = qty.roof_totals(m, "house")
    assert t.sides["valley"].number == pytest.approx(math.hypot(4 * math.sqrt(2), 4 * TAN30))
    assert (t.slope_area.basis, t.slope_area.question) == (Basis.ASSUMED, q)


def test_a_chimney_comes_off_and_a_dormer_with_its_slopes_goes_on():
    m, ids = roof(BOX, SOUTH, NORTH, close=False)
    assert m.add_roof_part(part("chimney", [(0, 5), (1, 5), (1, 6), (0, 6)])).accepted
    assert qty.slope_area(m, ids[1]).number == pytest.approx(39 / COS30)
    d = m.add_roof_part(part("dormer", [(4, 1), (6, 1), (6, 3), (5, 3.5), (4, 3)])).id
    left = part("slope", [(4, 1), (5, 1), (5, 3.5), (4, 3)], ["verge", "ridge", "valley", "eaves"], 30, on=d)
    one = m.add_roof_part(left)
    two = m.add_roof_part(part("slope", [(5, 1), (6, 1), (6, 3), (5, 3.5)], ["verge", "eaves", "valley", "ridge"], 30, on=d))
    assert one.accepted and two.accepted, (one, two)
    assert qty.slope_plan_area(m, ids[0]).number == pytest.approx(40 - 4.5)
    assert m.close_roof("house").accepted
    assert qty.roof_totals(m, "house").plan_area.number == pytest.approx(79)


def test_a_doubted_chimney_makes_the_slope_and_the_totals_doubted():
    m, ids = roof(BOX, SOUTH, NORTH, close=False)
    q = m.ask("is this a chimney?", "roof", ("c",)).id
    assert m.add_roof_part(replace(part("chimney", [(0, 5), (1, 5), (1, 6), (0, 6)]), basis=Basis.ASSUMED, question=q)).accepted
    assert m.close_roof("house").accepted
    t = qty.roof_totals(m, "house")
    for v in (qty.slope_plan_area(m, ids[1]), qty.slope_area(m, ids[1]), t.slope_area, t.plan_area):
        assert (v.basis, v.question) == (Basis.ASSUMED, q)
    assert qty.slope_area(m, ids[0]).basis is Basis.CALCULATED     # it stands on the other slope


def test_a_roof_in_doubt_that_holds_only_a_chimney_has_no_area_not_nought():
    m, _ = roof(BOX, part("chimney", [(0, 5), (1, 5), (1, 6), (0, 6)]), close=False)
    q = m.ask("the slopes are not read", "roof", ("house",)).id
    assert m.close_roof("house", q).accepted
    t = qty.roof_totals(m, "house")
    for v in (t.flat_area, t.slope_area, t.plan_area):
        assert (v.number, v.basis, v.question) == (None, Basis.MISSING, q)


def test_a_flat_roof_has_no_slope_and_that_is_nought_not_missing():
    m, _ = roof(BOX, part("flat", BOX))
    t = qty.roof_totals(m, "house")
    assert (t.slope_area.number, t.slope_area.basis) == (0, Basis.CALCULATED)
    assert t.flat_area.number == pytest.approx(80)


@pytest.mark.parametrize("rule, broken", [
    ("bad-geometry", {"name": ""}),
    ("bad-geometry", {"outline": ()}),
    ("bad-geometry", {"outline": (((0, 0), (10, 0)),)}),
    ("bad-geometry", {"outline": (((0, 0), (10, 8), (10, 0), (0, 8)),)}),
    ("source-missing", {"source": Source("", 1, "x")}),
    ("basis-unanswered", {"basis": Basis.ASSUMED, "question": "Q9"}),
])
def test_a_roof_that_breaks_a_rule_is_refused_and_nothing_changes(rule, broken):
    refuse(BimModel(), lambda m: m.add_roof(replace(RoofIn("house", (tuple(BOX),), SRC, Basis.SCALED), **broken)), rule)


def test_only_a_slope_or_a_flat_inside_it_is_on_a_dormer():
    m, _ = roof(BOX, SOUTH, NORTH, close=False)
    d = m.add_roof_part(part("dormer", [(4, 1), (6, 1), (6, 3), (4, 3)])).id
    past = part("slope", [(4, 1), (7, 1), (7, 3), (4, 3)], ["eaves", "verge", "top", "verge"], 30, on=d)
    assert refuse(m, lambda m: m.add_roof_part(past), "roof-part-on").numbers["outside"] == pytest.approx(2)
    refuse(m, lambda m: m.add_roof_part(part("chimney", [(4, 1), (5, 1), (5, 2)], on=d)), "roof-part-on")


@pytest.mark.parametrize("rule, broken", [
    ("bad-geometry", replace(SOUTH, pitch=None)),
    ("bad-geometry", part("flat", [(0, 0), (1, 0), (1, 1)], pitch=30)),
    ("bad-geometry", part("slope", [(0, 0), (10, 4), (10, 0), (0, 4)], ["eaves", "verge", "ridge", "verge"], 30)),
    ("bad-geometry", part("tower", [(0, 0), (1, 0), (1, 1)])),
    ("bad-geometry", part("slope", [(0, 0), (10, 0), (10, 4)], ["eaves", "gutter", "hip"], 30)),
    ("source-missing", replace(SOUTH, source=Source("", 1, "x"))),
    ("basis-unanswered", replace(SOUTH, pitch=Value(None, Basis.MISSING, "Q9"))),
    ("roof-unknown", replace(SOUTH, roof="barn")),
    ("roof-part-on", replace(SOUTH, on="S9")),
    ("slope-pitch", replace(SOUTH, pitch=deg(4.9))),
    ("slope-pitch", replace(SOUTH, pitch=deg(75.1))),
    ("slope-level", part("slope", [(0, 0), (10, 0), (10, 4), (0, 4)], ["other", "verge", "other", "verge"], 30)),
    ("slope-level", part("slope", [(0, 0), (10, 0), (10, 4), (0, 3)], ["eaves", "verge", "ridge", "verge"], 30)),
    ("side-kind", part("slope", [(0, 0), (10, 0), (10, 4), (0, 4)], ["eaves", "hip", "ridge", "verge"], 30)),
    ("side-kind", part("slope", [(0, 0), (10, 0), (10, 4), (0, 4)], ["eaves", "verge", "eaves", "verge"], 30)),
    ("parts-overlap", part("flat", [(0, 6), (10, 6), (10, 8), (0, 8)])),
])
def test_a_part_that_breaks_a_rule_is_refused_and_nothing_changes(rule, broken):
    m, _ = roof(BOX, NORTH, close=False)
    refuse(m, lambda m: m.add_roof_part(broken), rule)


def test_pitch_limits_are_in():
    for p in (5, 75):
        roof(BOX, replace(SOUTH, pitch=deg(p)), close=False)


def test_a_gap_is_refused_and_a_question_lets_it_close():
    m, _ = roof(BOX, NORTH, close=False)
    got = refuse(m, lambda m: m.close_roof("house"), "roof-cover")
    assert got.numbers["area"] == pytest.approx(40)
    refuse(m, lambda m: m.close_roof("house", "Q7"), "basis-unanswered")
    q = m.ask("part of the roof is not read", "roof", ("house",)).id
    assert m.close_roof("house", q).accepted
    assert qty.roof_totals(m, "house").plan_area.basis is Basis.ASSUMED


def test_a_part_past_the_outline_is_refused_at_the_close():
    m, _ = roof(BOX[:2] + [(10, 7), (0, 7)], SOUTH, NORTH, close=False)
    refuse(m, lambda m: m.close_roof("house"), "roof-cover")


def test_a_ridge_said_by_one_slope_only_is_refused():
    lone = part("slope", [(0, 4), (10, 4), (10, 8), (0, 8)], ["top", "verge", "eaves", "verge"], 30)
    m, _ = roof(BOX, SOUTH, lone, close=False)
    refuse(m, lambda m: m.close_roof("house"), "sides-shared")


def test_a_closed_roof_takes_no_more_and_an_open_one_has_no_totals():
    m, _ = roof(BOX, SOUTH, NORTH, close=False)
    with pytest.raises(ValueError, match="not closed"):
        qty.roof_totals(m, "house")
    m.close_roof("house")
    refuse(m, lambda m: m.add_roof_part(SOUTH), "roof-closed")
    refuse(m, lambda m: m.close_roof("house"), "roof-closed")
    refuse(m, lambda m: m.add_roof(RoofIn("house", (tuple(BOX),), SRC, Basis.SCALED)), "roof-twice")
