"""A space read as a stair, a void or a lift that a person walks into is a room (W1.404; architecture/design/quantities.md, "A room read as a stair or a void").
The house is drawn in `joblist_house.py`; its values are invented."""
from __future__ import annotations

import pytest

from bim.joblist import held as h
from bim.joblist import lines as li
from bim.reader.job.stairs import clear_of
from tests import joblist_house as d

G, F = "Ground floor", "First floor"
EAST = 17.4                                                   # m2: the first floor's room beside the landing


def upper(label, names=(), clear=None):
    u = d.upper()
    u["rooms"]["R2"] |= {"is": label, "ceiling": "none", "names": list(names)}
    if clear is not None:
        u["rooms"]["R2"]["clear_m2"] = clear
    u["names_read"] = u["names_read"][:1] + [{"name": n, "at": d.at(6.5, 3.0)} for n in names]
    return u


def house(u, *doors, without=()):
    held = h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, u, d.doors(*doors), 50, "P-1")], without=without)
    assert held.refused == []
    return held


def swing(**more):
    """In the wall between the two rooms. The rooms it says it is between are from another numbering."""
    return d.door(1, "P", (5.05, 3.0), sides=["R7", "R8"], how="swing", **more)


def east(held):
    """The lines of floor and ceiling of the space, and the kinds of question on it."""
    room = next(r for r in held.model.rooms.values() if r.storey == F and r.points[0][0][0] > 5)
    return {x.item: x for x in li.lines(held) if room.id in x.elements and x.storey == F and x.what != li.TOTAL and x.item in (li.FLOOR, li.CEILING)}, {x.kind for x in held.doubts if room.id in x.about}


@pytest.mark.parametrize(("label", "kind"), [("stair", "stair_in"), ("void", "part_open"), ("lift", "part_open")])
def test_a_space_with_a_room_s_name_is_a_room_whatever_its_label(label, kind):
    got, asked = east(house(upper(label, ["Study"])))
    assert {i: (pytest.approx(x.quantity), x.clear) for i, x in got.items()} == {li.FLOOR: (EAST, False), li.CEILING: (EAST, False)}
    assert kind in asked and "stair" not in asked


def test_a_landing_with_the_void_s_own_word_beside_its_name_is_a_room_and_the_void_is_asked_about():
    got, asked = east(house(upper("void", ["Landing", "Stairwell void"])))
    assert got[li.FLOOR].quantity == pytest.approx(EAST) and "void_in" in asked


@pytest.mark.parametrize("name", ["Stairwell", "Void", "Acme lift", "Stairs up", "Void over kitchen"])
def test_a_name_that_is_the_stair_s_or_the_void_s_own_makes_no_room(name):
    assert li.FLOOR not in east(house(upper("stair", [name])))[0]


@pytest.mark.parametrize("label", ["void", "lift", "stair"])
@pytest.mark.parametrize("name", ["LIGHTWELL", "LIGHT WELL", "Lightwell 2", "VOID", "VOID OVER HALL", "OPEN TO BELOW", "Open to hall below", "PLANT RISER", "LIFT SHAFT", "Hall void"])
def test_a_word_for_an_opening_or_a_shaft_is_no_room_s_name(name, label):
    got, _ = east(house(upper(label, [name])))
    assert li.FLOOR not in got and (label == "stair" or "void" in name.lower() or not got)          # over a stair or a printed void its ceiling is counted, where it ends


@pytest.mark.parametrize("name", ["LIFT LOBBY", "STAIR HALL", "Riser cupboard", "Plant room", "Lightwell and store", "Zephyr", "Open plan"])
def test_a_word_for_what_a_space_is_used_for_or_one_not_known_is_listed_and_asked(name):
    got, asked = east(house(upper("void", [name])))
    assert got[li.FLOOR].quantity == pytest.approx(EAST) and got[li.CEILING].quantity == pytest.approx(EAST) and "part_open" in asked


@pytest.mark.parametrize("name", ["Stair hall", "Store under stairs", "Landing / void"])
def test_a_room_s_name_with_the_word_in_it_is_a_room_s_name(name):
    assert east(house(upper("stair", [name])))[0][li.FLOOR].quantity == pytest.approx(EAST)


@pytest.mark.parametrize(("clear", "listed"), [(4.0, True), (0.9, False), (None, False)])       # None: no flight was found, so what is left is not known
def test_a_door_into_a_space_with_no_name_makes_a_room_of_it_when_more_than_the_flight_is_there(clear, listed):
    got, asked = east(house(upper("stair", clear=clear), swing()))
    assert bool(got) is listed and ("stair" in asked) is not listed


def test_with_no_door_and_no_name_a_stair_stays_a_stair():
    assert east(house(upper("stair", clear=4.0)))[0] == {}


def test_a_door_in_another_wall_of_the_storey_is_no_door_into_it():
    assert east(house(upper("stair", clear=4.0), d.door(1, "W", (-0.15, 3.0), how="swing")))[0] == {}


def test_a_lift_with_a_door_and_no_room_s_name_stays_a_lift():
    assert east(house(upper("lift", clear=4.0), swing()))[0] == {}


def test_an_open_way_or_a_door_that_was_answered_away_is_no_door_into_it():
    way = {**swing(), "kind": "opening", "how": "opening", "leaf": "not said", "leaf_w": None, "leaf_h": None}
    assert east(house(upper("stair", clear=4.0), way))[0] == {}
    assert east(house(upper("stair", clear=4.0), swing(), without=[(F, "D1")]))[0] == {}


def test_a_dead_space_and_a_shaft_stay_out():
    assert east(house(upper("void")))[0] == {} and east(house(upper("shaft", ["Riser"])))[0] == {}


def test_the_question_stays_when_the_wall_beside_it_is_answered_away():
    held = house(upper("void", ["Study"]), without=[(F, "P")])
    assert "part_open" in {x.kind for x in held.doubts if x.storey == F}


def test_nothing_is_taken_off_the_ceiling_below_for_a_room_and_it_is_asked_about():
    held = house(upper("void", ["Study"]))
    assert not held.model.holes and any(x.kind == "open_above" and x.storey == G for x in held.doubts)


def test_what_a_space_has_beside_its_drawn_flight():
    walls = [((0, 0), (3, 0)), ((3, 0), (3, 4)), ((3, 4), (0, 4)), ((0, 4), (0, 0))]
    space = [[a for a, _ in walls]]                           # 12.00 m2
    treads = [((0, 0.5 + 0.25 * n), (0.9, 0.5 + 0.25 * n)) for n in range(11)]                   # ten goings of 0.25 m, 0.90 m wide: 2.25 m2
    string = [((0.9, 0.5), (0.9, 3.0))]
    assert clear_of(space, walls) is None                     # no flight: not known, never the whole
    assert clear_of(space, [*walls, *treads, *string]) == pytest.approx(12.0 - 2.25, abs=0.01)
    away = [((5 + a[0], a[1]), (5 + b[0], b[1])) for a, b in treads]
    assert clear_of(space, [*walls, *away]) is None
