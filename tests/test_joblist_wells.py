"""The ceiling over a stair or a void, once, on the storey where the well ends (W1.404; architecture/design/measuring.md, "The ceiling over a stair or a void").
The house is drawn in `joblist_house.py`; its values are invented, each sum by hand."""
from __future__ import annotations

import pytest

from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist.compare import compare, pair_rooms
from bim.joblist.doubts import text
from tests import joblist_house as d

G, F, S = "Ground floor", "First floor", "Second floor"
EAST, WEST, BIG, UTILITY = 17.4, 30.0, 25.59, 4.0             # m2: the space east of the wall, the landing, and the ground floor's two west rooms
X = 5.1                                                       # where the east space starts


def well(a, label="stair", word=None, room="R2"):
    """The east space with no floor: its label, and the word the sheet prints in it."""
    a["rooms"][room] |= {"is": label, "ceiling": "none", "names": []}
    a["names_read"] = [n for n in a["names_read"] if n["at"][0] < X * 20]
    if word:
        a["unsure_texts"].append({"text": word, "box": [*d.at(6.4, 1.1), *d.at(6.6, 0.9)]})
    return a


def below(label="stair", word=None):
    return well(d.ground(), label, word, "R3")


def halved(label="void", word="VOID"):
    """The east space parted by a wall 0.10 m thick at y = 2.00: a well of 5.80 m2 south of it, a room of 11.31 m2 north of it."""
    a = d.upper()
    a["walls"]["Q"] = {**d.wall(((X, 2.0), (8.0, 2.0)), ((X, 2.1), (8.0, 2.1))), "id": "Q"}
    a["rooms"]["R2"] = d.room("RG2", ["Bathroom"], d.loop(((X, 2.1), "wall", "Q", "b"), ((8.0, 2.1), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((X, 6.0), "wall", "P", "b")), 11.31)
    a["rooms"]["R3"] = d.room("RG3", [], d.loop(((X, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 2.0), "wall", "Q", "a"), ((X, 2.0), "wall", "P", "b")), 5.8)
    return well(a, label, word, "R3") | {"names_read": [{"name": "Landing", "at": d.at(2.0, 3.0)}, {"name": "Bathroom", "at": d.at(6.5, 4.0)}]}


def house(*storeys):
    held = h.hold([h.Reading(st, a, d.doors(), 50, "P-1") for st, a in zip((G, F, S), storeys, strict=False)])
    assert held.refused == []
    return held


def got(held, item=li.CEILING):
    """By storey: the lines of the item, its total, and whether the ceiling over a well is asked about."""
    all_ = li.lines(held)
    return {st: ({x.what: round(x.quantity, 2) for x in all_ if (x.storey, x.item) == (st, item) and x.what != li.TOTAL},
                 any(x.kind == "well_end" and x.storey == st for x in held.doubts)) for st in held.model.storeys}


def rooms(held, st):
    return got(held)[st][0]


def test_one_well_over_two_floors_has_its_ceiling_once_at_the_top():
    held = house(below(), well(d.upper()))
    assert got(held) == {G: ({"Kitchen + Dining Room (one open space)": BIG, "Utility": UTILITY}, False), F: ({"Landing": WEST, "Over the stair": EAST}, False)}
    total = next(x for x in li.lines(held) if (x.storey, x.item, x.what) == (li.HOUSE, li.CEILING, li.TOTAL))
    assert total.quantity == pytest.approx(BIG + UTILITY + WEST + EAST)


def test_a_well_over_three_floors_has_it_at_the_top_alone():
    held = house(below(), well(d.upper()), well(d.upper()))
    assert "Over the stair" not in rooms(held, G) | rooms(held, F) and rooms(held, S)["Over the stair"] == EAST
    assert not any(asked for _, asked in got(held).values())


def test_a_stair_that_ends_under_the_room_above_has_its_ceiling_there():
    held = house(below(), d.upper())                          # the bathroom over it, and the sheet of that floor shows no stair: the hall may hold it
    assert got(held)[G][1] and "Over the stair" not in rooms(held, G)
    held = house(below(), well(d.upper()), d.upper() | {"rooms": {**d.upper()["rooms"], "R1": {**d.upper()["rooms"]["R1"], "is": "stair", "ceiling": "none", "names": []}}, "names_read": d.upper()["names_read"][1:]})
    assert rooms(held, F)["Over the stair"] == EAST           # the second floor's stair is elsewhere, so this one ends under its bathroom


def test_a_room_open_to_the_floor_above_has_no_ceiling_under_the_opening_and_the_void_has_one():
    held = house(d.ground(), well(d.upper(), "void", "VOID"))
    assert "Garage" not in rooms(held, G) and rooms(held, F)["Over the void"] == EAST and not got(held)[F][1]


def test_a_void_with_a_room_above_part_of_it():
    held = house(d.ground(), well(d.upper(), "void", "VOID"), halved())
    assert rooms(held, F) == {"Landing": WEST, "Over the void": pytest.approx(EAST - 5.8)}      # under the room and the wall beside it
    assert rooms(held, S) == {"Landing": WEST, "Bathroom": 11.31, "Over the void": 5.8}
    assert rooms(held, F)["Over the void"] + rooms(held, S)["Over the void"] == pytest.approx(EAST)


def test_part_of_the_room_below_is_open_and_the_rest_of_its_ceiling_is_counted():
    held = house(d.ground(), halved())
    assert rooms(held, G)["Garage"] == pytest.approx(EAST - 5.8) and rooms(held, F)["Over the void"] == 5.8


def test_a_well_whose_end_is_not_known_is_asked_about_and_not_counted(monkeypatch):
    monkeypatch.setattr(h.pl, "shift_down", lambda m, st, low: None if st == S else (0.0, 0.0))        # an attic that cannot be laid over the floor below
    held = house(below(), well(d.upper()), well(d.upper()))
    assert "Over the stair" not in rooms(held, F) and got(held)[F][1] and got(held)[S][1]
    total = next(x for x in li.lines(held) if (x.storey, x.item, x.what) == (F, li.CEILING, li.TOTAL))
    assert text("well_end") in total.questions and not total.clear


def test_a_stair_at_the_top_with_nothing_open_below_it_may_go_on_up_so_it_is_asked():
    held = house(d.ground(), well(d.upper()))                 # the garage below keeps its ceiling, so counting it here too would count it twice
    assert rooms(held, G)["Garage"] == EAST and "Over the stair" not in rooms(held, F) and got(held)[F][1]


def test_a_room_above_with_a_stair_somewhere_in_it_leaves_the_end_not_known():
    u = d.upper()
    u["rooms"]["R2"] |= {"is": "stair", "ceiling": "none"}    # it has a room's name, so it is a room with the stair in it
    held = house(below(), u)
    assert "Over the stair" not in rooms(held, G) and got(held)[G][1]


def test_a_dead_space_the_label_calls_a_void_has_no_ceiling_and_is_asked_about():
    held = house(d.ground(), well(d.upper(), "void"))
    assert "Over the void" not in rooms(held, F) and got(held)[F][1]


@pytest.mark.parametrize("label", ["lift", "shaft"])
def test_a_lift_and_a_shaft_have_none_and_are_not_asked_about(label):
    held = house(below(label), well(d.upper(), label, "LIFT"))
    assert not any(x.startswith("Over") for st in (G, F) for x in rooms(held, st)) and not any(asked for _, asked in got(held).values())


def test_the_floor_is_the_same_with_and_without(monkeypatch):
    now = got(house(below(), well(d.upper())), li.FLOOR), got(house(below(), well(d.upper())), li.PERIMETER)
    monkeypatch.setattr(h, "_wells", lambda *_: None)
    assert now == (got(house(below(), well(d.upper())), li.FLOOR), got(house(below(), well(d.upper())), li.PERIMETER))


def test_two_readings_of_one_well_are_one_line():
    one, two = (house(below(), well(d.upper())) for _ in (1, 2))
    _, rows, extra = compare(li.lines(one), li.lines(two), pair_rooms(one.model, two.model))
    assert not [x for x in extra if x.item == li.CEILING]
