"""Inside doors in the BIM model (W1.254; bim-model-inside.md, "The objects and their fields" and "The checks").

Tiny walls written in code: a 10 x 8 m box with one inside wall, 100 mm thick and 2.7 m high, on a 3.0 m storey.
Every refusing test also asserts the BIM model is unchanged after the refusal.
"""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import (
    Accepted,
    Basis,
    BimModel,
    LeafSize,
    OpeningIn,
    Refused,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.bimmodel import quantities as qty
from bim.bimmodel.leaf import hole_height_from_leaf

SRC = Source("A-100", 1, "place from the plan, size from the door schedule")
PRINTED, SCALED, SCHEDULE = Basis.DIMENSIONED, Basis.SCALED, Basis.SCHEDULE


def wall(p, q, t, **kw):
    """A wall along x or y with square ends."""
    (x0, y0), (x1, y1) = p, q
    n = (0.0, t / 2) if y0 == y1 else (t / 2, 0.0)
    a = ((x0 + n[0], y0 + n[1]), (x1 + n[0], y1 + n[1]))
    b = ((x0 - n[0], y0 - n[1]), (x1 - n[0], y1 - n[1]))
    return WallIn(storey="00", face_a=a, face_b=b, source=SRC, basis=SCALED, **kw)


def house():
    """W1: an outside wall, 10 m. W2: an inside wall, 6 m."""
    m = BimModel()
    assert m.add_storey(StoreyIn("00", Value(0.0, PRINTED), Value(3.0, PRINTED), SRC)) == Accepted("00")
    assert m.add_wall(wall((0, 0), (10, 0), 0.3, external=True)) == Accepted("W1")
    assert m.add_wall(wall((2, 4), (8, 4), 0.1, external=False, status="new", type_question=m.ask("type", "00", ()).id,
                           height=Value(2.7, PRINTED))) == Accepted("W2")
    return m


def leaf(w, h=2.060, basis=SCHEDULE, q=None):
    return LeafSize(Value(w, basis, q), Value(h, basis, q))


def door(offset=1.0, width=0.890, height=2.110, *, wall="W2", kind="door", status="new", hole=SCHEDULE, **kw):
    return OpeningIn(wall=wall, kind=kind, offset=Value(offset, SCALED), sill=Value(0.0, SCALED),
                     width=Value(width, hole), height=Value(height, hole), source=SRC, status=status, **kw)


def refuse(m, o, rule):
    before = m.snapshot()
    r = m.add_opening(o)
    assert isinstance(r, Refused), r
    assert r.rule == rule, r
    assert m.snapshot() == before
    return r


# ---- status-unanswered: an opening in an inside wall ----------------------------------------------------------

@pytest.mark.parametrize("kind", ["door", "window", "opening"])
def test_door_refuses_an_opening_in_an_inside_wall_with_no_status_and_no_question(kind):
    m = house()
    r = refuse(m, door(kind=kind, status=None), "status-unanswered")
    assert r.nearby == ("W2",)
    refuse(m, door(kind=kind, status=None, status_question="Q9"), "status-unanswered")      # not asked


def test_door_with_its_status_asked_is_accepted_and_holds_the_question():
    m = house()
    q = m.ask("status not told by the drawing", "00", ("K1",)).id
    assert m.add_opening(door(status=None, status_question=q)) == Accepted("O1")
    assert (m.openings["O1"].status, m.openings["O1"].status_question) == (None, q)


def test_door_and_window_in_an_outside_wall_need_no_status():
    m = house()
    assert m.add_opening(door(wall="W1", status=None)) == Accepted("O1")
    assert m.add_opening(door(3.0, 1.2, 1.2, wall="W1", kind="window", status=None)) == Accepted("O2")


# ---- leaf-size ------------------------------------------------------------------------------------------------

def test_leaf_refuses_a_926_mm_leaf_in_an_826_mm_hole():
    r = refuse(house(), door(width=0.810, leaf="single", leaf_size=leaf(0.910)), "leaf-size")
    assert r.numbers == {"leaf_width": 0.910, "width": 0.810} and r.nearby == ("W2",)


def test_leaf_refuses_one_taller_than_the_hole():
    r = refuse(house(), door(height=2.0, leaf="single", leaf_size=leaf(0.810, 2.060)), "leaf-size")
    assert r.numbers == {"leaf_height": 2.060, "height": 2.0}


@pytest.mark.parametrize("hole, over, fits", [
    (SCHEDULE, 0.008, True), (SCHEDULE, 0.012, False), (PRINTED, 0.012, False), (Basis.CALCULATED, 0.012, False),
    (SCALED, 0.023, True), (SCALED, 0.027, False),
])
@pytest.mark.parametrize("side", ["width", "height"])
def test_leaf_may_be_10_mm_over_a_printed_hole_and_25_mm_over_a_scaled_one(hole, over, fits, side):
    size = leaf(0.9 + over, 2.0) if side == "width" else leaf(0.8, 2.1 + over)
    o = door(width=0.9, height=2.1, hole=hole, leaf="single", leaf_size=size)
    if fits:
        assert isinstance(house().add_opening(o), Accepted)
    else:
        refuse(house(), o, "leaf-size")


def test_leaf_each_side_has_its_own_tolerance():
    """The hole's width is printed and its height scaled: the 25 mm is the height's only."""
    m = house()
    o = {**door(width=0.9, leaf="single", leaf_size=leaf(0.920, 2.0)).__dict__, "height": Value(2.1, SCALED)}
    refuse(m, OpeningIn(**o), "leaf-size")
    o["leaf_size"] = leaf(0.9, 2.12)
    assert isinstance(m.add_opening(OpeningIn(**o)), Accepted)


def test_leaf_a_sliding_one_may_be_wider_than_its_hole():
    assert house().add_opening(door(width=0.810, leaf="sliding", leaf_size=leaf(0.910))) == Accepted("O1")


@pytest.mark.parametrize("kind_of_leaf", ["single", "pair", "sliding", "not said"])
@pytest.mark.parametrize("size", [leaf(0.0), leaf(-0.8), leaf(0.8, 0.0)])
def test_leaf_refuses_a_side_not_above_zero(kind_of_leaf, size):
    refuse(house(), door(leaf=kind_of_leaf, leaf_size=size), "leaf-size")


def test_leaf_a_pair_and_one_not_said_are_checked_too():
    refuse(house(), door(width=1.370, leaf="pair", leaf_size=leaf(1.480)), "leaf-size")
    refuse(house(), door(width=0.810, leaf_size=leaf(0.910)), "leaf-size")                  # leaf "not said"


def test_leaf_a_number_missing_waits_and_the_other_is_still_checked():
    m = house()
    q = m.ask("door size not printed", "00", ("K1",)).id
    gone = Value(None, Basis.MISSING, q)
    half = LeafSize(Value(0.810, SCHEDULE), gone)
    refuse(m, door(width=0.7, leaf="single", leaf_size=half), "leaf-size")
    assert isinstance(m.add_opening(door(leaf="single", leaf_size=half)), Accepted)
    refuse(m, door(3.0, height=2.0, leaf_size=LeafSize(gone, Value(2.06, SCHEDULE))), "leaf-size")   # the height alone
    no_width = {**door(3.0, leaf="single", leaf_size=leaf(0.810)).__dict__, "width": gone}
    assert isinstance(m.add_opening(OpeningIn(**no_width)), Accepted)


# ---- the contract: words and numbers ----------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    {"kind": "hatch"}, {"leaf": "bifold"}, {"status": "to be removed"}, {"mark": " "}, {"fire": ""},
    {"leaf_size": LeafSize(Value(math.nan, SCHEDULE), Value(2.0, SCHEDULE))},
    {"leaf_size": LeafSize(Value(0.8, SCHEDULE), Value(None, SCHEDULE))},
    {"leaf_size": LeafSize(Value(0.8, Basis.MISSING), Value(2.0, SCHEDULE))},
])
def test_door_refuses_a_word_off_its_list_and_a_bad_leaf_number(bad):
    refuse(house(), door(**bad), "bad-geometry")


@pytest.mark.parametrize("kind", ["window", "opening"])
@pytest.mark.parametrize("more", [{"leaf": "single"}, {"leaf_size": leaf(0.810)}])
def test_door_only_a_door_has_a_leaf(kind, more):
    r = refuse(house(), door(kind=kind, **more), "bad-geometry")
    assert kind in r.message


def test_door_refuses_an_assumed_or_missing_leaf_number_with_no_question():
    m = house()
    for basis, n in (Basis.ASSUMED, 0.810), (Basis.MISSING, None):
        for q in (None, "Q9"):
            v = Value(n, basis, q)
            refuse(m, door(leaf_size=LeafSize(v, Value(2.0, SCHEDULE))), "basis-unanswered")
            refuse(m, door(leaf_size=LeafSize(Value(0.8, SCHEDULE), v)), "basis-unanswered")


def test_door_holds_every_field_it_was_offered_with():
    m = house()
    size = leaf(0.810)
    assert m.add_opening(door(mark="D01", leaf="single", leaf_size=size, fire="FD30S")) == Accepted("O1")
    o = m.openings["O1"]
    assert (o.mark, o.leaf, o.leaf_size, o.fire, o.status) == ("D01", "single", size, "FD30S", "new")


def test_door_one_offered_as_before_says_nothing_of_its_leaf():
    m = house()
    assert m.add_opening(door()) == Accepted("O1")
    o = m.openings["O1"]
    assert (o.mark, o.leaf, o.leaf_size, o.fire, o.status_question) == (None, "not said", None, "not said", None)


# ---- the hole from the leaf -------------------------------------------------------------------------------------

def test_hole_height_is_the_leafs_plus_50_mm_assumed_with_its_question():
    assert hole_height_from_leaf(Value(2.060, SCHEDULE), "Q1") == Value(pytest.approx(2.110), Basis.ASSUMED, "Q1")
    assert hole_height_from_leaf(Value(None, Basis.MISSING, "Q2"), "Q1") == Value(None, Basis.MISSING, "Q2")


# ---- the count --------------------------------------------------------------------------------------------------

def put(m, *openings):
    for o in openings:
        assert isinstance(m.add_opening(o), Accepted), m.add_opening(o)


def test_door_count_by_leaf_size_leaf_fire_and_status():
    m = house()
    put(m, door(0.1, leaf="single", leaf_size=leaf(0.810), fire="FD30"),
        door(1.2, leaf="single", leaf_size=leaf(0.810), fire="FD30"),
        door(2.3, leaf="single", leaf_size=leaf(0.810), fire="none"),
        door(3.4, leaf="single", leaf_size=leaf(0.810), fire="FD30", status="existing"),
        door(4.5, 1.370, leaf="pair", leaf_size=leaf(1.240), fire="FD30"))
    assert [(t.size_of, t.width, t.height, t.leaf, t.fire, t.status, t.doors) for t in qty.inside_doors_by_size(m)] == [
        ("leaf", 0.810, 2.06, "single", "FD30", "new", ("O1", "O2")),
        ("leaf", 0.810, 2.06, "single", "none", "new", ("O3",)),
        ("leaf", 0.810, 2.06, "single", "FD30", "existing", ("O4",)),
        ("leaf", 1.240, 2.06, "pair", "FD30", "new", ("O5",))]


def test_door_count_falls_back_to_the_printed_hole_then_to_not_printed():
    m = house()
    q = m.ask("door size not printed", "00", ("K1",)).id
    put(m, door(0.1, 0.890, 2.1, hole=PRINTED),
        door(1.2, 0.853, 2.1, hole=SCALED),
        door(2.3, 0.771, 2.1, hole=SCALED, leaf_size=leaf(0.72, basis=SCALED)),             # a leaf read off the plan
        door(3.4, 0.890, 2.1, hole=SCALED, leaf_size=LeafSize(Value(None, Basis.MISSING, q), Value(2.06, SCHEDULE))))
    got = qty.inside_doors_by_size(m)
    assert [(t.size_of, t.width, t.height, t.doors) for t in got] == [
        ("hole", 0.89, 2.1, ("O1",)), ("not printed", None, None, ("O2", "O3", "O4"))]
    assert [v.number for v in got[1].measured_widths] == [0.853, 0.771, 0.890]
    assert got[0].measured_widths == ()


def test_door_count_a_printed_width_with_no_printed_height_keeps_its_width():
    m = house()
    size = LeafSize(Value(0.810, SCHEDULE), hole_height_from_leaf(Value(2.0, SCHEDULE), m.ask("h", "00", ()).id))
    put(m, door(leaf_size=size))
    assert [(t.size_of, t.width, t.height) for t in qty.inside_doors_by_size(m)] == [("leaf", 0.810, None)]


def test_door_count_holds_inside_doors_only():
    m = house()
    put(m, door(wall="W1", status=None), door(3.0, kind="opening"), door(1.0, 0.6, 0.6, kind="window"))
    assert qty.inside_doors_by_size(m) == ()


def test_opening_totals_count_an_opening_with_no_door_when_one_is_held():
    m = house()
    put(m, door())
    assert qty.opening_totals(m).count == {"window": 0, "door": 1}
    put(m, door(3.0, kind="opening"))
    t = qty.opening_totals(m)
    assert t.count == {"window": 0, "door": 1, "opening": 1} and t.area["opening"].number == pytest.approx(0.89 * 2.11)
