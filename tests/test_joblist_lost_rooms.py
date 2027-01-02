"""A room beside a wall that is not held, and a room that is not (W1.417; architecture/design/quantities.md, "A room on a wall that is not held").
The house of `joblist_house.py`; every number by hand."""
from __future__ import annotations

import pytest

from bim.joblist import answers as an
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from tests import joblist_house as d
from tests.test_joblist import OPEN, G, readings


def numbered(a):
    """The walls under the ids a reading has them by: W1, W2 ... as they were held there. Without one of them the BIM model counts on, and W3 is another wall."""
    ids = {i: f"W{n}" for n, i in enumerate(a["walls"], 1)}
    a["walls"] = {ids[i]: {**w, "id": ids[i]} for i, w in a["walls"].items()}
    for e in (e for x in a["rooms"].values() for loop in x["loops"] for e in loop):
        e["id"] = ids[e["id"]]
    return a


def boarded(thick):
    """The ground floor with a board on the west face of the partition, which stands `thick` further east. The reading held both: the board is W5, the partition W6."""
    a, x = d.ground(), d.P + thick
    a["walls"]["P"] = d.wall(((d.P, 0), (d.P, 6)), ((x, 0), (x, 6)))
    a["walls"]["Q"] = d.wall(((x, 0), (x, 6)), ((x + 0.1, 0), (x + 0.1, 6)))
    a["walls"] = {i: a["walls"][i] for i in ("S", "E", "N", "W", "P", "Q", "U", "V")}
    garage, = a["rooms"]["R3"]["loops"]
    for e in garage:
        e["id"] = "Q" if e["id"] == "P" else e["id"]
        for end in ("from", "to"):
            e[end][0] = x + 0.1 if e[end][0] == d.P + 0.1 else e[end][0]
    return numbered(a)


def floors(held):
    return {x.what: round(x.quantity, 2) for x in li.lines(held) if x.storey == G and x.item == li.FLOOR}


def about(held, kind, room):
    return [x for x in held.doubts if x.kind == kind and held.ids[G, room] in x.about]


def lost(held):
    return [x for x in held.doubts if x.kind == "room_lost"]


def named(held):
    return [x.name for x in needs.left_out(held) if x.name.startswith("Not counted")]


def test_a_room_with_a_name_beside_an_outside_wall_too_thin_to_be_new_is_held_and_asked_about():
    held = h.hold(readings(ground=numbered(d.thick_east(0.075))))                      # W2 is refused; the BIM model's W2 is the north wall
    assert floors(held)["Garage"] == 17.4 and not lost(held)
    assert len(about(held, "outside_wall_lost", "R3")) == 1 and not about(held, "outside_wall_lost", "R2")
    assert not next(x for x in li.lines(held) if x.storey == G and x.item == li.FLOOR and x.what == "Garage").clear


def test_an_outside_strip_too_thin_to_be_new_closes_no_space_without_a_name():
    a = numbered(d.thick_east(0.075))                         # a roof's edge, a door's threshold: it once closed a room that was none (W1.299)
    a["rooms"]["R3"]["names"] = []
    held = h.hold(readings(ground=a))
    assert floors(held) == {OPEN: 25.59, "Utility": 4.0, li.TOTAL: 29.59}
    one, = lost(held)
    assert "a space with no name read, 17.40 m2 as read." in one.text and "may be outside the house" in one.text and one.at
    assert named(held) == ["Not counted: a space with no name read, 17.40 m2 as read"]


@pytest.mark.parametrize(("thick", "side"), [(0.04, ("other", "not held: W5")), (0.008, ("wall", "W5"))], ids=["40 mm off", "8 mm off, a guard: right before too"])
def test_a_side_on_a_wall_not_held_is_never_named_by_the_number_of_another(thick, side):
    held = h.hold(readings(ground=boarded(thick)))            # the board, the reading's W5, is refused: the BIM model's W5 is the partition
    m = held.model
    assert m.walls["W5"].face_a[0][0] == pytest.approx(d.P + thick) and floors(held)[OPEN] == 25.59
    west, = [e for e in m.rooms[held.ids[G, "R1"]].loops[0] if e.start[0] == e.end[0] == d.P]
    assert (west.kind, west.id) == side                       # 40 mm from the partition it stands on nothing held; 8 mm from it, on the partition, by its place
    assert all(len(about(held, "inside_wall_lost", r)) == 1 for r in ("R1", "R3")) and not about(held, "inside_wall_lost", "R2")


def test_a_room_not_held_is_asked_about_by_its_name_its_size_and_why_and_named_as_not_measured():
    def reading(m2):
        a = d.ground()
        a["not_held"] = [{"id": f"RG{n}", "what": "room", "names": names, "outline_m2": m2 + n, "rule": "room-closed", "message": "An edge at (1.000, 1.000) has no length."}
                         for n, names in ((7, ["Larder"]), (8, []), (9, []))]
        a["not_held"][2]["at"] = [20.0, 1.0]
        a["names_read"].append({"name": "Larder", "at": d.at(12.0, 1.0)})
        return a
    one, two = (h.hold(readings(ground=reading(m2))) for m2 in (3.0, 3.01))
    why = "The line round it is broken, or crosses itself."
    called = ["Larder, 10.00 m2 as read", "a space with no name read, 11.00 m2 as read", "a space with no name read, 12.00 m2 as read"]
    assert [x.text.split(": ", 1)[1] for x in lost(one)] == [f"{called[0]}. {why}", f"{called[1]}. {why}", f"{called[2]}. {why} (Number 2 like this.)"]
    assert named(one) == [f"Not counted: {x}" for x in reversed(called)]
    assert [x.at for x in lost(one)] == [pytest.approx((12.0, 1.0)), None, (20.0, 1.0)]                     # where its name is printed, when the reading saves no place
    places = [[qs.place(x, str) for x in lost(y)] for y in (one, two)]
    assert places[0] == places[1] and len(set(places[0])) == 3                          # a hair more in the second reading: the same three questions


@pytest.mark.parametrize(("said", "still"), [("nothing", False), ("there", True), ("unknown", True), (None, True)])
def test_a_room_the_estimator_says_is_none_is_no_longer_named_as_not_measured(said, still):
    a = d.ground()
    a["not_held"] = [{"id": f"RG{n}", "what": "room", "names": names, "outline_m2": 3.0 + n, "rule": "room-closed", "message": ""} for n, names in ((7, ["Larder"]), (8, []))]
    pair = (readings(ground=a),) * 2
    places = [s.place for q in an.work(pair).questions if q.id == "room_lost" for s in q.spots]
    assert len(places) == 2
    larder, = (x for x in places if "Larder" in x)
    nameless, = (x for x in places if x != larder)
    for place, called, other in ((larder, "Larder", "no name read"), (nameless, "no name read", "Larder")):
        rooms = named(an.work(pair, said={place: said} if said else None).both[0])
        assert any(called in x for x in rooms) is still and any(other in x for x in rooms)                  # an answer on one says nothing of the other


def left_out(external, *at, line=None):
    """What step 04 says of a wall our code could not finish with (W1.558)."""
    a = numbered(d.ground())
    a["not_held"] = [*a["not_held"], {"id": "T9", "what": "wall", "rule": "left out", "message": "Our code could not finish the walls here.", "external": external, "at": list(at),
                                      "line": line or [at, at], "length_m": 3.2}]
    return h.hold(readings(ground=a))


@pytest.mark.parametrize(("external", "kind", "length"), [(True, "outside_wall_lost", li.OUTSIDE_WALL), (False, "inside_wall_lost", li.INSIDE_WALL)])
def test_a_wall_our_code_left_out_is_asked_about_at_its_place_with_the_rooms_beside_it(external, kind, length):
    held = left_out(external, d.IN_X - 0.1, 5.0)              # beside the garage's outside wall
    one, = about(held, kind, "R3")
    assert one.at == (d.IN_X - 0.1, 5.0) and not about(held, kind, "R2") and "could not finish" in one.text
    of = [x for x in li.lines(held) if x.storey == G]
    assert all(one in x.doubts for x in of if x.item == length)
    total, garage, other = (next(x for x in of if (x.item, x.what) == (li.FLOOR, what)) for what in (li.TOTAL, "Garage", "Utility"))
    assert one in total.doubts and one in garage.doubts and one not in other.doubts
    told, = (x for x in needs.left_out(held) if "could not finish" in x.name)
    assert told.name == f"An {'outside' if external else 'inside'} wall our code could not finish: 3.20 m as read, by the Garage" and told.storey == G


def test_every_room_along_a_long_wall_left_out_is_named_and_not_only_those_at_its_middle():
    """It ends beside the garage; its middle is three metres from there."""
    held = left_out(False, 2.0, 2.0, line=[[-1.0, 2.0], [5.0, 2.0]])
    assert {r for x in held.doubts if x.kind == "inside_wall_lost" for r in x.about} == {held.ids[G, r] for r in ("R1", "R3")} == set(held.not_finished[0].beside)


def test_an_outside_wall_left_out_with_no_room_near_puts_the_whole_floor_area_in_doubt():
    """A bay gone: the ring closed without it, and no room stands there."""
    held = left_out(True, d.IN_X + 3.0, 5.0)
    one, = (x for x in held.doubts if x.kind == "outside_wall_lost")
    total = next(x for x in li.lines(held) if (x.storey, x.item, x.what) == (G, li.FLOOR, li.TOTAL))
    assert one.about == () and one in (*total.doubts, *total.own)
    assert [x.name for x in needs.left_out(held) if "could not finish" in x.name] == [f"An outside wall our code could not finish: 3.20 m as read, at {d.IN_X + 3.0:.2f};5.00 m on the plan"]
