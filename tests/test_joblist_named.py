"""A space the AI says has no floor, with a room's name printed for it (W1.358; architecture/design/quantities.md, "A space the AI says has no floor").
The house is drawn in `joblist_house.py`: Landing 5.0 x 6.0 = 30.00 m2, Bathroom 2.9 x 6.0 = 17.40 m2; every number by hand."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist.doubts import text
from tests import joblist_house as d
from tests.test_joblist_doubts import ALL, SEEN, F, G, get, house
from tests.test_joblist_holes import box, holed
from tests.test_joblist_no_wall import NO, by_stair, floors, read, run

BOTH = (li.FLOOR, li.CEILING)


def landing(is_="stair", names=("Landing",), ceiling="none", room="R1"):
    a = d.upper()
    a["rooms"][room] |= {"is": is_, "names": list(names), "ceiling": ceiling}
    a["names_read"] = [*({"name": n, "at": d.at(1.0 + k, 3.0)} for k, n in enumerate(names)), a["names_read"][1]]
    return a


def on_list(a, item=li.FLOOR):
    return {x.what: round(x.quantity, 2) for x in li.lines(house(u=a)) if (x.storey, x.item) == (F, item)}


@pytest.mark.parametrize(("is_", "said"), [("stair", text("stair_in")), ("void", text("void_in")), ("lift", text("lift_in")), ("shaft", h.NAMED), ("room", h.NAMED)])
def test_a_named_landing_stays_on_both_lists_and_is_asked_about(is_, said):
    got = li.lines(house(u=landing(is_)))
    for item in BOTH:
        x, whole = get(got, F, item, "Landing"), get(got, F, item, ALL)
        assert x.quantity == pytest.approx(30.0) and x.basis is Basis.ASSUMED and said in x.questions
        assert whole.quantity == pytest.approx(47.4) and whole.basis is Basis.ASSUMED and "not in it" not in whole.how


@pytest.mark.parametrize("item", BOTH)
def test_the_line_is_the_same_whatever_the_ai_calls_the_landing(item):
    def line(a):
        x = get(li.lines(house(u=a)), F, item, "Landing")
        return x.quantity, x.basis, x.how, set(x.questions)
    assert line(landing("stair")) == line(landing("corridor", ceiling="not said"))


@pytest.mark.parametrize("names", [("Hall",), ("Stair hall",), ("Lift lobby",), ("Store",), ("Store under stairs",), ("Landing", "Stairwell void")])
def test_a_name_that_is_a_rooms_keeps_the_space(names):
    assert 30.0 in on_list(landing(names=names)).values() and on_list(landing(names=names))[ALL] == 47.4


@pytest.mark.parametrize(("is_", "names"), [("stair", ()), ("void", ()), ("shaft", ()), ("lift", ("Platform lift",)), ("stair", ("Stairs",)), ("void", ("Void over hall",)), ("shaft", ("Riser",)), ("shaft", ("Hall shaft",))])
def test_with_no_name_or_only_such_a_name_it_stays_off_and_the_totals_say_so(is_, names):
    a = landing(is_, names)
    for item in BOTH:
        assert on_list(a, item) == {"Bathroom": 17.4, ALL: 17.4}
        got = li.lines(house(u=a))
        assert "not in it: 1 space called a stair, a lift, a void or a shaft, 30.00 m2 by its outline" in get(got, F, item, ALL).how
        assert "not in it" not in get(got, G, item, ALL).how and "1 space called" in get(got, li.HOUSE, item, ALL).how


def test_the_house_adds_up_what_its_storeys_set_aside():
    a = d.ground()
    a["rooms"]["R2"] |= {"is": "void", "names": [], "ceiling": "none"}                    # the utility, 4.00 m2
    x = get(li.lines(house(a, landing("stair", ()))), li.HOUSE, li.FLOOR, ALL)
    assert "not in it: 2 spaces called a stair, a lift, a void or a shaft, 34.00 m2 by their outlines" in x.how and li.with_totals([x]) == []


def test_a_storey_with_nothing_but_a_stair_still_counts_in_the_house():
    a = landing("stair", ())
    a["rooms"]["R2"] |= {"is": "void", "names": [], "ceiling": "none"}
    assert "2 spaces called a stair, a lift, a void or a shaft, 47.40 m2" in get(li.lines(house(u=a)), li.HOUSE, li.FLOOR, ALL).how


def test_a_hole_held_in_it_comes_off_and_the_rest_is_still_asked_about(monkeypatch):
    got = li.lines(holed(monkeypatch, box(1, 1, 2.0, 2.5), upper=landing("stair")))
    x = get(got, F, li.FLOOR, "Landing")
    assert x.quantity == pytest.approx(25.0) and x.basis is Basis.ASSUMED and h.NAMED in x.questions and text("stair_in") not in x.questions


def test_the_ceiling_under_a_kept_landing_may_be_open():
    below = {x.what for x in li.lines(house(u=landing("stair"))) if (x.storey, x.item) == (G, li.CEILING) and text("open_above") in x.questions}
    assert ALL in below and len(below) > 1


def test_a_section_says_the_ceiling_of_a_kept_landing():
    x = get(li.lines(house(u=landing("stair"), seen_f=[eye.Ceiling(("Landing",), "flat", SEEN)])), F, li.CEILING, "Landing")
    assert "flat: read by eye from a section" in x.how


def test_a_room_open_to_a_kept_landing_may_hold_some_of_its_stair():
    a = landing("stair")
    a["questions"] = [{"id": "Q1", "cause": "G1, an open line: where does it stand?", "elements": ["RG1", "RG2"]}]
    got = li.lines(house(u=a))
    assert text("stair_beside") in get(got, F, li.FLOOR, "Bathroom").questions and text("stair_beside") not in get(got, F, li.FLOOR, "Landing").questions


def test_a_kept_landing_found_again_without_a_false_wall_is_still_kept_and_asked_about():
    a = by_stair(True)                                        # 1.0 x 6.0 m, a false wall 0.7 m thick, then a real one
    a["rooms"]["R1"]["names"] = ["Hall"]
    a["names_read"].append({"name": "Hall", "at": d.at(0.5, 3.0)})
    was, now = run(read(a)), run(read(a), said=NO)
    assert (floors(was)["Hall"], floors(now)["Hall"]) == (6.0, 10.2)
    x = get(now.lines, G, li.FLOOR, "Hall")
    assert x.basis is Basis.ASSUMED and text("stair_in") in x.questions


def test_a_rooms_edge_never_goes_by_the_old_number_of_a_wall_that_was_refused():
    """The reading's W4 is refused; what the BIM model calls W4 is another wall, on the garage's east side."""
    a = d.thick_east(0.075)
    to = {i: f"W{n}" for n, i in enumerate(["S", "N", "W", "E", "P", "U", "V"], 1)}
    a["walls"] = {to[i]: {**a["walls"][i], "id": to[i]} for i in to}
    for e in (e for r in a["rooms"].values() for loop in r["loops"] for e in loop):
        e["id"] = to[e["id"]]
    held = h.hold([h.Reading(G, a, d.doors(), 50, "P-1")])
    assert "W4" in held.model.walls and (G, "W4") not in held.ids
    said, = (x.split(": ", 2)[2] for x in held.refused if "room-edge" in x)
    assert "wall that could not be held" in said and "W4" not in said
