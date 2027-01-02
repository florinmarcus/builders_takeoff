"""A room beside a wall that is not held, and a room that is not (W1.417; architecture/design/quantities.md, "A room on a wall that is not held").
The house of `joblist_house.py`; every number by hand."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from bim.joblist.doubts import LESS, text
from bim.run import money, work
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


THIN = 0.075                              # a roof's edge, a door's threshold; or a plain old wall


def test_a_room_with_a_name_beside_an_outside_wall_too_thin_to_be_new_is_held_and_asked_about():
    held = h.hold(readings(ground=numbered(d.thick_east(THIN))))                       # W1.578: the wall is held too, as the floor held it
    assert floors(held)["Garage"] == 17.4 and not lost(held) and not held.refused
    one, = about(held, "not_new", "R3")
    assert one.text == text("not_new", "0.075", LESS) and held.ids[G, "W2"] in one.about and not about(held, "not_new", "R2")
    of = {(x.item, x.what): x for x in li.lines(held) if x.storey == G}
    assert not any(of[k].clear for k in ((li.FLOOR, "Garage"), (li.FLOOR, li.TOTAL), (li.OUTSIDE_WALL, "all"), (li.PERIMETER, "Garage")))


def test_an_outside_strip_too_thin_to_be_new_closes_no_space_without_a_name():
    a = numbered(d.thick_east(THIN))                          # two edges of a garage roof once closed a room of 19.5 m2 that was none (ADR 0135)
    a["rooms"]["R3"]["names"] = []
    held = h.hold(readings(ground=a))
    assert floors(held) == {OPEN: 25.59, "Utility": 4.0, li.TOTAL: 29.59}
    one, = lost(held)
    assert "a space with no name read, 17.40 m2 as read." in one.text and "may be outside the house" in one.text and one.at
    assert named(held) == ["Not counted: a space with no name read, 17.40 m2 as read"]


def test_a_wall_at_the_limit_by_its_sheets_grid_is_no_thin_one_and_the_space_beside_it_stays():
    """W1.578: 97 mm on a grid of 5 mm was held before, assumed, with the nameless space beside it. With no grid measured it was refused, and is thin now."""
    def given(step):
        a = numbered(d.thick_east(0.097))
        a["rooms"]["R3"]["names"] = []
        a["walls"]["W2"]["grid_step_m"] = step
        return h.hold(readings(ground=a))
    at, thin = given(0.005), given(None)
    assert 17.4 in floors(at).values() and not lost(at) and not [x for x in at.doubts if x.kind == "not_new"]
    assert at.model.walls[at.ids[G, "W2"]].basis is Basis.ASSUMED
    assert 17.4 not in floors(thin).values() and len(lost(thin)) == 1 and [x.kind for x in thin.doubts].count("not_new") == 1


def numbers(work):
    return {(x.storey, x.item, x.what): round(x.quantity, 6) for x in work.lines}


def test_no_takes_a_thin_wall_out_and_all_new_says_nothing_of_it():
    thin = (readings(ground=d.thick_east(THIN)),) * 2
    before = an.work(thin)
    place, = (s.place for q in before.questions if q.id == "not_new" for s in q.spots)
    (a := d.thick_east(THIN))["walls"]["E"] = d.thick_east(0.04)["walls"]["E"]          # refused, as every thin one was
    without = an.work((readings(ground=a),) * 2)
    assert numbers(an.work(thin, said={place: "no"}))[G, li.OUTSIDE_WALL, "all"] == numbers(without)[G, li.OUTSIDE_WALL, "all"] != numbers(before)[G, li.OUTSIDE_WALL, "all"]
    new = an.work(thin, said={"status||": "new"})
    assert "not_new" in {q.id for q in new.open} and numbers(new) == numbers(before)
    yes = an.work(thin, said={place: "yes"})
    assert "not_new" not in {q.id for q in yes.open} and numbers(yes) == numbers(before)


def test_two_thin_walls_of_a_floor_are_one_question_at_the_third_stop_and_a_thick_one_is_its_own():
    def asked(**walls):
        a = d.ground()
        a["walls"].update({i: {**w, "id": i} for i, w in d.ring(**walls).items()})
        return [x for x in money.doubts([an.work((readings(ground=a),) * 2)], work.kept(())) if x.question == "not_new"]
    one, = asked(east=THIN, west=0.061)
    assert len(one.places) == 2 and one.text.endswith(money.EACH_PLACE) and sorted(one.says) == [text("not_new", f"{t:.3f}", LESS) for t in (0.061, 0.075)]
    assert len(asked(east=THIN, west=0.7)) == 2 == len(asked(east=0.8, west=0.7))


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
