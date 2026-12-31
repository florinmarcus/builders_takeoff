"""A space read as a stair, a void or a lift that a person walks into is a room (W1.462, from W1.404; architecture/design/quantities.md, "A room read as a stair or a void").
The house is drawn in `joblist_house.py`, every size invented: upstairs a Landing of 30.00 m2 west of the wall P and a space of 17.40 m2 east of it, 2.90 x 6.00 m."""
from __future__ import annotations

import pytest

from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import not_counted as nc
from bim.joblist.floor_said import FloorAnswer
from bim.joblist.stairs import Seen
from bim.reader.job.second_space import CROSS
from tests import joblist_house as d

G, F = "Ground floor", "First floor"
EAST = 17.4


def box(x, y, wide, long):
    return (x, y), (x + wide, y), (x + wide, y + long), (x, y + long)


FLIGHT = Seen(box(5.1, 0, 0.9, 3.0), True, True)              # 2.70 m2, in the east space along the wall P
WHOLE = Seen(box(5.1, 0, 2.9, 5.7), True, True)               # 16.53 m2: 0.87 m2 of the space is left beside it


def upper(label, *names, word=None):
    """Upstairs, the east space with this label, these names read in it, and a word printed there that is no name."""
    u = d.upper()
    u["rooms"]["R2"] |= {"is": label, "ceiling": "none", "names": list(names)}
    u["names_read"] = u["names_read"][:1] + [{"name": n, "at": d.at(6.5, 3.0)} for n in names]
    if word:
        u["unsure_texts"].append({"text": word, "box": [*d.at(7.4, 1.1), *d.at(7.6, 0.9)]})
    return u


def house(u, *doors, stairs=(), without=()):
    held = h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=()), h.Reading(F, u, d.doors(*doors), 50, "P-2", stairs=stairs)], without=without)
    assert held.refused == []
    return held


def swing(at=(5.05, 3.0), wall="P", **more):
    """A door in the wall between the two rooms. The rooms it says it is between are from another numbering."""
    return d.door(1, wall, at, **{"sides": ["R7", "R8"], "how": "swing", **more})


def east(held):
    """The m2 of each line of floor and ceiling of the east space, and the kinds of question on it."""
    room = next(r for r in held.model.rooms.values() if r.storey == F and r.points[0][0][0] > 5)
    lines = [x for x in li.lines(held) if room.id in x.elements and x.storey == F and x.what != li.TOTAL and x.item in (li.FLOOR, li.CEILING)]
    assert not any(x.clear for x in lines)
    return {x.item: round(x.quantity, 2) for x in lines}, [x.kind for x in held.doubts if room.id in x.about]


COUNTED = {li.FLOOR: EAST, li.CEILING: EAST}


@pytest.mark.parametrize("label", ["stair", "void", "lift"])
def test_a_space_with_a_rooms_name_is_counted_once_and_asked_whatever_its_label(label):
    held = house(upper(label, "Study"))
    got, asked = east(held)
    assert got == COUNTED and asked.count("walked") == 1 and "stair" not in asked and "stair_in" not in asked
    total = next(x for x in li.lines(held) if (x.storey, x.item, x.what) == (F, li.FLOOR, li.TOTAL))
    assert total.quantity == pytest.approx(30.0 + EAST) and not total.clear
    said = next(x.text for x in held.doubts if x.kind == "walked")
    assert f"for a {label}" in said and '"Study" is printed in it' in said


def test_a_landing_labelled_a_stair_is_counted_once_and_asked():
    held = house(upper("stair", "Landing"))
    got, asked = east(held)
    assert got == COUNTED and asked.count("walked") == 1 and "stair_in" not in asked and len(held.model.rooms) == 5
    assert not [x for x in held.doubts if x.kind == "no_stair" and x.storey == F]          # the stair is in there, so no other room is asked


def test_a_space_that_is_counted_is_no_longer_named_as_left_out():
    assert nc.not_counted(house(upper("stair", "Landing"))) == []
    assert [x.m2 for x in nc.not_counted(house(upper("stair", "Stairs")))] == [pytest.approx(EAST)]


def test_a_hall_with_a_stair_in_it_and_no_name_is_a_room_when_a_door_swings_on_it():
    held = house(upper("stair"), swing(), stairs=(FLIGHT,))
    got, asked = east(held)
    assert got == {li.FLOOR: EAST - 2.7, li.CEILING: EAST} and nc.not_counted(held) == []
    assert asked.count("walked") == asked.count("stair_off") == 1 and "stair_in" not in asked
    assert "14.70 m2 of it is beside the stair drawn there" in next(x.text for x in held.doubts if x.kind == "walked")


@pytest.mark.parametrize("word", [None, "Stairs"])
def test_the_flight_in_a_landing_with_its_name_comes_off_once(word):
    held = house(upper("stair", "Landing", word=word), stairs=(FLIGHT, FLIGHT))
    got, asked = east(held)
    assert got == {li.FLOOR: EAST - 2.7, li.CEILING: EAST} and len(held.model.holes) == 1
    assert asked.count("walked") == asked.count("stair_off") == 1 and "stair_in" not in asked


@pytest.mark.parametrize(("names", "doors", "stair"), [((), (swing(),), Seen(FLIGHT.outline, True, False, ("the width is not certain",))), (("Landing",), (), WHOLE)])
def test_a_flight_we_are_not_sure_of_or_that_fills_a_landing_stays_in_and_is_asked(names, doors, stair):
    got, asked = east(house(upper("stair", *names), *doors, stairs=(stair,)))
    assert got == COUNTED and "walked" in asked and asked.count("stair_in") == 1


@pytest.mark.parametrize(("doors", "stairs"), [
    ((), (FLIGHT,)),                                          # nobody walks in
    ((swing(),), (WHOLE,)),                                   # next to nothing beside the flight
    ((swing(),), ()),                                         # no flight found: what is beside it is not known
    ((swing(),), (Seen(FLIGHT.outline, False, False),)),      # treads that the AI says are no stair
    ((swing(),), None),                                       # the stairs step did not run
    ((swing((-0.15, 3.0), "W"),), (FLIGHT,))])                # a door of the other room
def test_a_true_stairwell_stays_off(doors, stairs):
    held = house(upper("stair"), *doors, stairs=stairs)
    got, asked = east(held)
    assert got == {} and "walked" not in asked and [x.m2 for x in nc.not_counted(held)] == [pytest.approx(EAST)]


def test_an_open_way_or_a_door_that_was_answered_away_is_no_door_into_it():
    way = swing(kind="opening", how="opening", leaf="not said", leaf_w=None, leaf_h=None)
    assert east(house(upper("stair"), way, stairs=(FLIGHT,)))[0] == {}
    assert east(house(upper("stair"), swing(), stairs=(FLIGHT,), without=[(F, "D1")]))[0] == {}


def test_a_void_with_a_door_and_no_flight_is_clear_all_over_but_only_where_someone_looked_for_stairs():
    assert east(house(upper("void"), swing()))[0] == COUNTED
    assert east(house(upper("void"), swing(), stairs=None))[0] == {} == east(house(upper("void")))[0]


@pytest.mark.parametrize("word", ["Void", "OPEN TO BELOW", "Open over hall", "Light-well", "Lift", "Open below", "Double height", "Upper part of living room", "Dining below", "Lift 1 & 2",
                                  "LIFTSHAFT", "Liftwell", "Void above", "Loft hatch", "Stairs", "UP", "13 risers", "Oak boards", "Zephyr"])
@pytest.mark.parametrize("label", ["void", "stair"])
def test_a_door_does_not_overrule_a_word_on_the_sheet_that_is_no_known_rooms_name(label, word):
    held = house(upper(label, word=word), swing(), stairs=(FLIGHT,))
    assert east(held)[0] == {} and [x.m2 for x in nc.not_counted(held)] == [pytest.approx(EAST)]
    if (label, word) == ("void", "Void"):                     # and the ceiling under it is still open
        assert not [x for x in li.lines(held) if (x.storey, x.item, x.what) == (G, li.CEILING, "Garage")]


@pytest.mark.parametrize("label", ["void", "stair"])
def test_a_door_does_not_overrule_a_crossed_box_drawn_in_it_and_a_name_does(label):
    def crossed(*names, at=(7.4, 5.0)):
        return upper(label, *names) | {"voids": [{"space": "RG2", "what": CROSS, "at": list(at)}]}
    held = house(crossed(), swing(), stairs=(FLIGHT,))
    assert east(held)[0] == {} and [x.m2 for x in nc.not_counted(held)] == [pytest.approx(EAST)]
    assert east(house(crossed("Study"), swing(), stairs=(FLIGHT,)))[0] != {} != east(house(crossed(at=(2.0, 3.0)), swing(), stairs=(FLIGHT,)))[0]


@pytest.mark.parametrize("word", ["Landing", "HALL", "2400", "13R"])
def test_a_known_rooms_name_not_sure_of_its_place_or_a_number_leaves_it_to_the_door_and_the_flight(word):
    assert east(house(upper("stair", word=word), swing(), stairs=(FLIGHT,)))[0] == {li.FLOOR: EAST - 2.7, li.CEILING: EAST}


@pytest.mark.parametrize("label", ["stair", "void", "lift"])
@pytest.mark.parametrize("name", ["Void over hall", "VOID", "Hall void", "Stairwell", "Stairs up", "UP", "Dn", "Up to loft", "13 risers up", "Acme lift", "LIFT SHAFT", "Plant riser", "Stair core", "Light well", "Lightwell 2",
                                  "OPEN TO BELOW", "Open to hall below", "Double height", "Double height living room", "Double-height hall", "Upper part of living room", "Flat roof", "Loft hatch",
                                  "Dining below", "KITCHEN (BELOW)", "Bedroom above", "Void area", "Stair area",
                                  "Stairway", "Lifts", "Shafts", "Light-well", "LIFT-SHAFT", "Risers", "Goods hoist",
                                  "Lift 1 & 2", "Risers 1, 2", "M&E riser", "E/M void", "Stair A / B", "2", "13R", "Void 2.4 x 1.2",
                                  "LIFTSHAFT", "Liftwell", "Stairshaft", "Zephyr", "Open plan",
                                  "Void over Kitchen/Dining", "Kitchen / Dining below", "Double height living/dining", "Dining below (void)",
                                  "Open to kitchen / dining", "Kitchen/dining void", "Living, dining (void)", "Landing / void", "Lightwell and store", "Landing with void below", "Store under stairs"])
def test_a_word_for_an_opening_a_shaft_or_the_stair_itself_or_one_not_known_is_no_rooms_name(name, label):
    held = house(upper(label, name))
    assert east(held)[0] == {} and len(nc.not_counted(held)) == 1


@pytest.mark.parametrize("name", ["LIFT LOBBY", "Stairs and landing", "Hall / stairs", "Kitchen/dining", "Stair hall", "Riser cupboard", "W/C", "Dining area", "Lift-lobby", "En-suite", "Stores", "Landing 1 & 2", "Stair 2 / Store", "WC"])
def test_a_word_for_what_a_space_is_used_for_is_a_rooms_name(name):
    got, asked = east(house(upper("lift", name)))
    assert got == COUNTED and "walked" in asked


@pytest.mark.parametrize(("u", "counted"), [(upper("stair", "Landing"), True), (upper("stair"), True), (upper("stair", word="Void"), False), (upper("void", "Void over hall"), False)])
def test_a_space_that_is_counted_is_not_asked_about_at_gate_2_and_one_that_is_not_is(u, counted):
    held = house(u, swing(), stairs=(FLIGHT,))
    asked = nc.asked(held, (FLIGHT,))
    assert [x["most_m2"] for x in asked] == ([] if counted else [EAST]) and ("walked" in east(held)[1]) is counted


def test_what_a_person_said_of_a_space_that_is_counted_since_is_not_added_to_it_and_the_draft_says_so():
    def floor(u, *answers):
        held = h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=()), h.Reading(F, u, d.doors(), 50, "P-2", stairs=(), floor_said=answers)])
        return held, next(x.quantity for x in li.lines(held) if (x.storey, x.item, x.what) == (F, li.FLOOR, li.TOTAL))
    left_out, less = floor(upper("stair"))
    said = FloorAnswer(nc.asked(left_out)[0]["space"], 9.0, None, "2026-03-02T09:02:00+00:00")
    assert floor(upper("stair"), said)[1] == pytest.approx(less + 9.0)
    held, m2 = floor(upper("stair", "Landing"), said)
    assert m2 == pytest.approx(30.0 + EAST) and not held.model.floor_said and any(x.kind == "no_effect" and "is not used" in x.text for x in held.doubts)


def test_a_lift_with_a_door_and_no_rooms_name_stays_off_and_so_does_a_shaft():
    assert east(house(upper("lift"), swing()))[0] == {} == east(house(upper("shaft", "Store"), swing()))[0]


@pytest.mark.parametrize(("label", "word", "more"), [("void", "Void", []), ("stair", "Stair", []), ("stair", "Void", ["void_in"]), ("void", "Stair", ["stair_in"])])
def test_the_word_of_its_own_label_asks_nothing_more_and_another_does(label, word, more):
    _, asked = east(house(upper(label, "Study", word=word)))
    assert "walked" in asked and [k for k in asked if k.endswith("_in")] == more


def test_the_ceiling_under_it_stays_and_is_asked_about():
    held = house(upper("void", "Landing", word="Void"))
    garage = next(x for x in li.lines(held) if (x.storey, x.item, x.what) == (G, li.CEILING, "Garage"))
    assert not held.model.holes and garage.quantity == pytest.approx(EAST) and [x.kind for x in garage.doubts].count("open_above") == 1


def test_the_question_stays_when_the_wall_beside_it_is_answered_away():
    held = house(upper("void", "Study"), without=[(F, "P")])
    room, = (r for r in held.model.rooms.values() if r.storey == F)
    assert [x.about for x in held.doubts if x.kind == "walked"] == [(room.id,)]


def test_a_named_scrap_stays_a_scrap():
    u = upper("stair", "Landing")
    u["rooms"]["R2"] = d.room("RG2", ["Store"], d.loop(*(((x, y), "assumed", "line", "a") for x, y in box(6.0, 1.0, 0.4, 0.5))), 0.2, "stair") | {"ceiling": "none"}
    u["names_read"] = u["names_read"][:1] + [{"name": "Store", "at": d.at(6.2, 1.2)}]
    held = house(u)
    assert "walked" not in [x.kind for x in held.doubts] and [x.is_scrap for x in nc.not_counted(held)] == [True]
