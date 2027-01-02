"""The one cut of the list: what is theirs, and the rest (W1.543; design: architecture/design/part-of-a-job.md). Houses are `joblist_house`, 8.0 x 6.0 m
inside walls of 0.3 m, every size invented; metres by hand."""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import replace

import pytest

from bim.joblist import doubts as db
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import scope
from bim.joblist.held import Reading
from bim.joblist.wall_types import TypesSaid
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_joblist_doubts import NO_SWING, NOT_PRINTED, drawn
from tests.test_run_parts import G


def three_on_the_right():
    """The wall P, 6.0 m long, with one room west of it and, east of it, two that the wall Q parts at y = 2.0 to 2.1."""
    a = d.ground()
    a["walls"]["Q"] = d.wall(((d.P + 0.1, 2.0), (d.IN_X, 2.0)), ((d.P + 0.1, 2.1), (d.IN_X, 2.1)))
    a["names_read"] = [{"name": n, "at": d.at(*p)} for n, p in (("Kitchen", (1.0, 2.0)), ("Dining Room", (4.0, 2.0)), ("Utility", (1.0, 5.0)), ("Store", (6.5, 1.0)), ("Garage", (6.5, 4.0)))]
    x = d.P + 0.1
    a["rooms"]["R3"] = d.room("RG3", ["Store"], d.loop(((x, 0), "wall", "S", "b"), ((d.IN_X, 0), "wall", "E", "b"), ((d.IN_X, 2.0), "wall", "Q", "a"), ((x, 2.0), "wall", "P", "b")), 5.8)
    a["rooms"]["R4"] = d.room("RG4", ["Garage"], d.loop(((x, 2.1), "wall", "Q", "b"), ((d.IN_X, 2.1), "wall", "E", "b"), ((d.IN_X, d.IN_Y), "wall", "N", "b"), ((x, d.IN_Y), "wall", "P", "b")), 11.31)
    return a


def held(a, st=G):
    return hh.hold([Reading(st, a, d.doors(), 50, "P-1")])


def rooms(h, *names):
    got = {r.id for r in h.model.rooms.values() if set(r.names) & set(names)}
    assert len(got) == len(names)
    return got


def wall(h, name, st=G):
    return h.model.walls[h.ids[st, name]]


@pytest.mark.parametrize(("theirs", "beside"), [
    (("Kitchen",), (6.0, 0.0, 0.0)),                          # all along its west side, whoever is on the east
    (("Store",), (2.0, 4.0, 0.0)), (("Garage",), (3.9, 2.1, 0.0)), (("Store", "Garage"), (5.9, 0.1, 0.0)), ((), (0.0, 6.0, 0.0))])
def test_a_wall_is_beside_their_rooms_for_the_stretch_where_one_stands_on_either_side(theirs, beside):
    h = held(three_on_the_right())
    got = scope.beside(h.model, wall(h, "P"), set(h.model.rooms) - rooms(h, *theirs))
    assert tuple(round(x, 3) for x in got) == beside and sum(got) == pytest.approx(wall(h, "P").length)


def test_a_stretch_with_no_room_held_on_either_side_is_told_apart():
    a = three_on_the_right()
    del a["rooms"]["R1"], a["rooms"]["R3"]
    h = held(a)
    assert tuple(round(x, 3) for x in scope.beside(h.model, wall(h, "P"), set())) == (3.9, 0.0, 2.1)


# ---- the cut --------------------------------------------------------------------------------------------------------------------------------------

def said(h, st, out):
    """What a person says who leaves these rooms of a floor out."""
    here = [x for x in h.model.rooms.values() if x.storey == st and hh.is_listed(x)]
    return scope.PartSaid(tuple(scope.place(x) for x in here if x.id in out), tuple(scope.place(x) for x in here if x.id not in out))


def cut(h, *names, doubts=()):
    """The list of the whole floor, and the cut of it without the rooms named. `doubts`: laid on first."""
    h.doubts.extend(doubts)
    whole = li.lines(h)
    return whole, scope.parted(whole, {G: h}, {G: {scope.NOT_YOURS: said(h, G, rooms(h, *names) if names else ())}})


def three(a, *names, doors=(), **more):
    return cut(hh.hold([Reading(G, a, d.doors(*doors), 50, "P-1", **more)]), *names)


def same(x):
    """What is the same of a line in the whole and in a list cut from it."""
    return x.storey, x.item, x.what, x.room, x.doubt


def adds_up(whole, got):
    """Line by line: each line of the whole is the sum of its one or two, and neither list has a line of its own. And so are the totals, item by item."""
    lists = [{same(x): x for x in of if x.what != li.TOTAL} for of in (got.theirs, got.rest)]
    lines = {same(x): x for x in whole if x.what != li.TOTAL}
    assert lists[0].keys() | lists[1].keys() == lines.keys()
    for k, x in lines.items():
        on = [of[k] for of in lists if k in of]
        assert sum(y.quantity for y in on) == pytest.approx(x.quantity, abs=1e-6), k
        assert all(y.quantity > 0 or not x.quantity for y in on) and {e for y in on for e in y.elements} == set(x.elements), k
        assert {d_ for y in on for d_ in y.doubts} == set(x.doubts) and (not x.room or len(on) == 1 and on[0] == x), k
    sums = [Counter({(x.storey, x.item): x.quantity for x in of if x.what == li.TOTAL}) for of in (whole, got.theirs, got.rest)]
    assert {k: sums[1][k] + sums[2][k] for k in sums[0] if k[0] != li.HOUSE} == pytest.approx({k: v for k, v in sums[0].items() if k[0] != li.HOUSE}, abs=1e-6)


OF_THE_FLOOR = (li.OUTSIDE_WALL, li.ROUND)
DOORS = (d.door(1, "P", (5.05, 1.5)), d.door(2, "Q", (6.5, 2.05)), d.door(3, "V", (1.0, 3.95)))


@pytest.mark.parametrize("names", [("Store",), ("Garage",), ("Kitchen",), ("Store", "Garage"), ("Utility", "Garage"), ("Kitchen", "Utility", "Store", "Garage")])
def test_theirs_and_the_rest_add_up_to_the_whole_line_by_line(names):
    whole, got = three(three_on_the_right(), *names, doors=DOORS, seen=(HIGH,))
    assert {x.item for x in whole} >= {li.FLOOR, li.CEILING, li.ROOM_WALLS, li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET, li.INSIDE_DOOR, li.DOORWAY}
    adds_up(whole, got)
    assert got.rest and got.floors[G].others == rooms(got.floors[G].h, *names)


@pytest.mark.parametrize("seed", range(40))
def test_so_they_do_for_random_parts_of_random_houses(seed):
    by = random.Random(seed)
    (readings, _), asks = random_house(by)
    h, share = hh.hold(readings, asks), by.choice((0.2, 0.5, 0.8))
    whole = li.lines(h)
    of = {st: {scope.NOT_YOURS: said(h, st, {i for i, x in h.model.rooms.items() if x.storey == st and by.random() < share})} for st in h.model.storeys}
    got = scope.parted(whole, dict.fromkeys(h.model.storeys, h), of)
    adds_up(whole, got) if got.floors else None

    def own(lines):
        return {d_ for x in lines for d_ in x.own}
    assert own(whole) <= own(got.theirs) | own(got.rest) | (own(whole) if len({x.storey for x in got.theirs if x.what != li.TOTAL}) < 2 else set())


def test_with_nothing_said_or_all_of_it_theirs_every_line_is_as_it_was():
    h = held(three_on_the_right())
    whole = li.lines(h)
    for of in ({}, {G: {scope.NOT_YOURS: said(h, G, ())}}):
        got = scope.parted(whole, {G: h}, of)
        assert (got.theirs, got.rest, got.floors) == (whole, [], {})


def of(lines, item):
    return [x for x in lines if x.item == item and x.what != li.TOTAL]


def metres(lines):
    return round(sum(x.quantity for x in of(lines, li.INSIDE_WALL)), 2)


def test_a_wall_between_a_room_of_theirs_and_one_that_is_not_is_in_their_part_whole():
    """Theirs is all but the Garage. Q stands between it and the Store: theirs. P has the Kitchen all along its west side: theirs."""
    _, got = three(three_on_the_right(), "Garage")
    assert metres(got.theirs) == round(6.0 + 2.9 + 2.05 + 2.05, 2) and not of(got.rest, li.INSIDE_WALL)


def test_a_line_that_is_cut_says_how_much_of_it_is_here():
    """Theirs is the Utility: 2.0 m each of U and V, whose last 0.05 m at their corner are not. P and Q, as thick, stand among the others: 6.0 + 2.9 m."""
    whole, got = three(three_on_the_right(), "Kitchen", "Store", "Garage", doors=DOORS, seen=(HIGH,))
    x, y = (of(z, li.INSIDE_WALL)[0] for z in (got.theirs, got.rest))
    assert x.how.endswith("; of your part: 4.00 m of these 13.00 m of wall") and "; not yours: 9.00 m of these 13.00 m of wall; a wall with a room of yours" in y.how
    assert x.how.startswith(of(whole, li.INSIDE_WALL)[0].how)
    net, = of(got.theirs, li.WALL_NET)
    assert "; of your part: 4.00 m of these 13.00 m of wall, less 1.89 m2 for 1 opening(s)" in net.how and [z.id for z in net.doors] == [got.floors[G].h.ids[G, "D3"]]
    assert net.quantity == pytest.approx(4.0 * 2.4 - 1.89) and of(got.theirs, li.INSIDE_DOOR)[0].how.endswith("; of your part: 1 of these 3 (D3)")


@pytest.mark.parametrize("other", ["Kitchen", "Garage"])
def test_a_door_through_two_walls_back_to_back_comes_off_the_wall_it_is_held_in(other):
    """The wall P and, 0.05 m east of it, P2: each has a room on one side only, and the door in P looks through both."""
    a, x = d.ground(), d.P + 0.25
    a["walls"]["P2"] = {**d.wall(((d.P + 0.15, 0), (d.P + 0.15, d.IN_Y)), ((x, 0), (x, d.IN_Y))), "id": "P2", "own_wall": True}
    a["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((x, 0), "wall", "S", "b"), ((d.IN_X, 0), "wall", "E", "b"), ((d.IN_X, d.IN_Y), "wall", "N", "b"), ((x, d.IN_Y), "wall", "P2", "b")), 16.5)
    whole, got = three(a, other, doors=(d.door(1, "P", (5.05, 1.5)),), seen=(HIGH,))
    h = got.floors[G].h
    assert "P2" in {k[1] for k in h.ids} and len(h.model.openings) == 1, h.refused
    adds_up(whole, got)


def test_a_door_comes_off_the_stretch_it_stands_in_though_one_of_their_rooms_is_behind_the_wall_at_its_back():
    """P and, at its back, P2. West of P the Hall, theirs, y 0 to 3.0, and the Kitchen, not theirs, from 3.1. East of P2 the Garage, theirs. The door stands in P at y = 4.5."""
    a, x = d.ground(), d.P + 0.25
    for i in ("U", "V"):
        del a["walls"][i]
    a["walls"]["P2"] = {**d.wall(((d.P + 0.15, 0), (d.P + 0.15, d.IN_Y)), ((x, 0), (x, d.IN_Y))), "id": "P2", "own_wall": True}
    a["walls"]["Q"] = {**d.wall(((0, 3.0), (d.P, 3.0)), ((0, 3.1), (d.P, 3.1))), "id": "Q"}
    a["names_read"] = [{"name": n, "at": d.at(*p)} for n, p in (("Hall", (1.0, 1.0)), ("Kitchen", (1.0, 5.0)), ("Garage", (6.5, 3.0)))]
    a["rooms"] = {"R1": d.room("RG1", ["Hall"], d.loop(((0, 0), "wall", "S", "b"), ((d.P, 0), "wall", "P", "a"), ((d.P, 3.0), "wall", "Q", "a"), ((0, 3.0), "wall", "W", "b")), 15.0),
                  "R2": d.room("RG2", ["Kitchen"], d.loop(((0, 3.1), "wall", "Q", "b"), ((d.P, 3.1), "wall", "P", "a"), ((d.P, d.IN_Y), "wall", "N", "b"), ((0, d.IN_Y), "wall", "W", "b")), 14.5),
                  "R3": d.room("RG3", ["Garage"], d.loop(((x, 0), "wall", "S", "b"), ((d.IN_X, 0), "wall", "E", "b"), ((d.IN_X, d.IN_Y), "wall", "N", "b"), ((x, d.IN_Y), "wall", "P2", "b")), 16.5)}
    whole, got = three(a, "Kitchen", doors=(d.door(1, "P", (5.05, 4.5)),), seen=(HIGH,))
    off = [sum(x.quantity * (1 if x.item == li.WALL_GROSS else -1) for x in z if x.item in (li.WALL_GROSS, li.WALL_NET)) for z in (whole, got.theirs, got.rest)]
    assert len(got.floors[G].h.model.rooms) == 3 and [round(v, 2) for v in off] == [1.89, 0.0, 1.89]
    assert [sum(x.quantity for x in of(z, li.INSIDE_DOOR)) for z in (got.theirs, got.rest)] == [1, 0]          # theirs, as the Garage is on its other side


def test_a_stretch_with_no_room_held_beside_it_stays_in_their_part_alone_and_is_told():
    """The Kitchen and the Store were not held: of P 2.0 m has no room on either side."""
    a = three_on_the_right()
    del a["rooms"]["R1"], a["rooms"]["R3"]
    whole, got = three(a, "Utility")
    adds_up(whole, got)
    assert any("2.10 m with no room held beside it" in x.how for x in of(got.theirs, li.INSIDE_WALL))


def test_the_lengths_of_the_outside_walls_are_of_the_whole_floor_and_say_so():
    whole, got = three(three_on_the_right(), "Store")
    its = [x for x in got.theirs if x.item in OF_THE_FLOOR]
    assert len(its) == 2 and all(x.how.endswith("of the whole floor, rooms that are not in this draft too") for x in its) and not any(x.item in OF_THE_FLOOR for x in got.rest)
    assert [x.quantity for x in its] == [x.quantity for x in whole if x.item in OF_THE_FLOOR]


# ---- the doubts ----------------------------------------------------------------------------------------------------------------------------------

def on(names, kind, *about, a=None, doors=(), **more):
    """The items whose lines hold a doubt drawn for the test, in the whole, in theirs and in the rest; of the totals those that have it as their own."""
    h = hh.hold([Reading(G, a or three_on_the_right(), d.doors(*doors), 50, "P-1", seen=(HIGH,), **more)])
    x = db.Doubt(kind, G, "drawn for the test", tuple(i for n in about for i in (rooms(h, n) if n[1:] else [h.ids[G, n]] if (G, n) in h.ids else list(h.model.openings))))
    whole, got = cut(h, *names, doubts=(x,))
    return [{y.item for y in lines if x in (y.own if y.what == li.TOTAL else y.doubts)} for lines in (whole, got.theirs, got.rest)]


def test_a_doubt_on_a_room_that_is_not_theirs_stays_on_the_wall_between_and_on_nothing_else_of_theirs():
    """Q stands between the Garage, theirs, and the Store. P stands between the Store and the Kitchen, theirs too."""
    everywhere, mine, rest = on(["Store"], "size_walls", "Store")
    assert everywhere >= {li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET} and mine == everywhere - set(li.ROOM) and rest == everywhere & set(li.ROOM)


def test_a_doubt_on_a_wall_of_the_rest_alone_is_on_no_inside_wall_of_theirs():
    """Theirs is the Utility, with U and V round it. Q, as thick, stands between the Store and the Garage: one line of the whole, cut in two."""
    everywhere, mine, rest = on(["Kitchen", "Store", "Garage"], "wall_wait", "Q")
    assert li.INSIDE_WALL in everywhere or li.WALL_GROSS in everywhere
    assert not mine and rest == everywhere


def test_a_doubt_on_the_wall_between_is_on_the_rooms_of_either_side():
    everywhere, mine, rest = on(["Store"], "not_new", "Q")
    assert mine == everywhere and rest == everywhere & set(li.ROOM)


def test_a_doubt_that_names_nothing_of_its_line_is_on_both_lists():
    everywhere, mine, rest = on(["Store", "Garage"], "reader")
    assert everywhere and mine | rest == everywhere and set(li.ROOM) & everywhere <= mine & rest


def test_where_they_have_nothing_on_a_floor_the_house_total_takes_the_floors_own_doubts():
    """Three floors, of which nothing on the lowest is theirs: a room that was not held there had no number on the picture, so nobody could say whose it is."""
    h = hh.hold([Reading(st, d.ground() if st == G else d.upper(), d.doors(), 50, f"P-{n}") for n, st in enumerate((G, "First floor", "Second floor"))])
    h.doubts.append(x := db.Doubt("room_lost", G, "drawn for the test"))
    whole = li.lines(h)
    got = scope.parted(whole, dict.fromkeys(h.model.storeys, h), {G: {scope.NOT_YOURS: said(h, G, set(h.model.rooms))}})
    assert not any(y.storey == G and y.room for y in got.theirs)
    assert {y.item for y in got.theirs if x in y.own} >= {li.FLOOR, li.CEILING} and {y.storey for y in got.theirs if x in y.own} == {li.HOUSE}


def test_a_clear_door_cut_from_a_line_in_doubt_leaves_the_doubt_behind():
    """The whole has both on one line, in doubt (W1.532); in their part the clear one stands alone."""
    whole, got = three(three_on_the_right(), "Store", "Garage", doors=(drawn(1, 1.0, NOT_PRINTED), drawn(2, 2.05, NO_SWING, NOT_PRINTED, wall="Q", x=6.5)))
    one, mine, rest = (of(z, li.INSIDE_DOOR) for z in (whole, got.theirs, got.rest))
    assert [x.quantity for x in (*one, *mine, *rest)] == [2, 1, 1] and any(x.kind == "door" for x in rest[0].doubts) and not any(x.kind == "door" for x in mine[0].doubts)


def test_a_type_that_was_given_is_cut_as_its_wall_is():
    """P is S1, 6.0 m: the store stands beside 2.0 m of it, and beside all of it the kitchen does on the other side; the others have no type."""
    types = TypesSaid("2027-01-01T09:00:00+00:00", (("S1", "framed", ("P",)),))
    for names, mine in ((("Store",), 6.0), (("Kitchen", "Utility", "Garage"), 2.0)):
        whole, got = three(three_on_the_right(), *names, doors=DOORS, seen=(HIGH,), types=types)
        adds_up(whole, got)
        x, = (x for x in of(got.theirs, li.INSIDE_WALL) if "type S1" in x.what)
        assert x.quantity == pytest.approx(mine) and x.made == "framed" and "its type by your answer" in x.how
