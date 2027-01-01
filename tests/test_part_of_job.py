"""Only a part of the job is theirs (W1.543; design: architecture/design/part-of-a-job.md). Houses are `joblist_house`, 8.0 x 6.0 m inside walls of 0.3 m,
every size invented; metres by hand."""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import replace

import pytest

from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import doubts as db
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import questions as qs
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


# ---- the list, made twice -------------------------------------------------------------------------------------------------------------------

def three(a, *others, doors=(), **more):
    """The list of the whole floor, of the part without the rooms named, and of the rest."""
    r = Reading(G, a, d.doors(*doors), 50, "P-1", **more)
    at = {n: p for x in hh.hold([r]).model.rooms.values() for p in [scope.place(x)] for n in x.names}
    said = scope.PartSaid(tuple(dict.fromkeys(at[n] for n in others)), tuple(dict.fromkeys(p for n, p in at.items() if p not in {at[o] for o in others})))
    return [hh.hold([replace(r, part=x)]) for x in (None, said, replace(said, rest=True))]


def amounts(h, *, but=()):
    """By item, and by what the line is of: its amount."""
    out = {}
    for x in li.lines(h):
        if x.what != li.TOTAL and x.item not in but:
            out[x.item, x.what] = out.get((x.item, x.what), 0.0) + x.quantity
    return out


INSIDE = (li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET)
OF_THE_FLOOR = (li.OUTSIDE_WALL, li.ROUND)
DOORS = (d.door(1, "P", (5.05, 1.5)), d.door(2, "Q", (6.5, 2.05)), d.door(3, "V", (1.0, 3.95)))


@pytest.mark.parametrize("others", [("Store",), ("Garage",), ("Kitchen",), ("Store", "Garage"), ("Utility", "Garage"), ("Kitchen", "Utility", "Store", "Garage")])
def test_the_part_and_the_rest_add_up_to_the_whole_item_by_item(others):
    whole, part, rest = (amounts(h, but=OF_THE_FLOOR) for h in three(three_on_the_right(), *others, doors=DOORS, seen=(HIGH,)))
    assert {i for i, _ in whole} >= {li.FLOOR, li.CEILING, li.ROOM_WALLS, li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET, li.INSIDE_DOOR, li.DOORWAY}
    assert part.keys() | rest.keys() == whole.keys()
    assert {k: part.get(k, 0.0) + rest.get(k, 0.0) for k in whole} == pytest.approx(whole, abs=1e-6)


def parted(seed):
    """Of a random house with a random part of its rooms theirs: the lists of the whole, of the part and of the rest."""
    by = random.Random(seed)
    (readings, _), asks = random_house(by)
    whole, said = hh.hold(readings, asks), {}
    for r in readings:
        rooms = [x for x in whole.model.rooms.values() if x.storey == r.storey and hh.is_listed(x)]
        out = [x for x in rooms if by.random() < 0.4]
        said[r.storey] = scope.PartSaid(tuple(map(scope.place, out)), tuple(scope.place(x) for x in rooms if x not in out))
    return [li.lines(whole), *(li.lines(hh.hold([replace(r, part=replace(said[r.storey], rest=rest)) for r in readings], asks)) for rest in (False, True))]


@pytest.mark.parametrize("seed", range(8))
def test_so_do_random_parts_of_random_houses_floor_by_floor(seed):
    def sums(lines):
        got = Counter()
        for x in lines:
            got[x.storey, x.item] += x.quantity if x.what != li.TOTAL and x.item not in OF_THE_FLOOR else 0.0
        return got
    whole, part, rest = map(sums, parted(seed))
    assert {k: part[k] + rest[k] for k in whole} == pytest.approx(dict(whole), abs=1e-6)


def test_no_doubt_of_the_whole_list_is_lost_between_the_two():
    """Over 40 drawn houses: every doubt that stands on the whole list stands on the one list or the other, and on the same line where either has that line. The
    line of a room has the very doubts it has in the whole."""
    for seed in range(40):
        whole, part, rest = parted(seed)
        lists = [{x.key: x for x in of} for of in (part, rest)]

        def all_on(of):
            return {d for x in of for d in (*x.doubts, *x.own)}
        assert all_on(whole) == all_on(part) | all_on(rest), seed
        for x in (x for x in whole if x.what != li.TOTAL):
            on = [of[x.key] for of in lists if x.key in of]                     # the key has whether doors are in doubt: both lists part them as the whole does
            assert on and all(set(y.elements) <= set(x.elements) for y in on), (seed, x.key)
            assert {d for y in on for d in y.doubts} == set(x.doubts) and (not x.room or len(on) == 1), (seed, x.key)


def test_each_room_is_in_one_list_with_its_own_line():
    whole, part, rest = ([x for x in li.lines(h) if x.room] for h in three(three_on_the_right(), "Store", doors=DOORS, seen=(HIGH,)))
    assert {x.what for x in rest} == {"Store"} and "Store" not in {x.what for x in part}
    same = {x.key: (x.quantity, x.known, x.how) for x in whole}
    assert all(same[x.key] == (x.quantity, x.known, x.how) for x in (*part, *rest)) and len(part) + len(rest) == len(whole)


def test_a_wall_between_a_room_of_theirs_and_one_that_is_not_is_in_their_part_whole_and_in_the_rest_not_at_all():
    """Theirs is all but the Garage. Q stands between it and the Store: theirs. P has the Kitchen all along its west side: theirs."""
    _, part, rest = (amounts(h) for h in three(three_on_the_right(), "Garage"))
    assert round(sum(v for (i, _), v in part.items() if i == li.INSIDE_WALL), 2) == round(6.0 + 2.9 + 2.05 + 2.05, 2)
    assert not any(i == li.INSIDE_WALL for i, _ in rest)


@pytest.mark.parametrize("others", ["Kitchen", "Garage"])
def test_a_door_through_two_walls_back_to_back_comes_off_the_wall_it_is_held_in(others):
    """The wall P and, 0.05 m east of it, P2: each has a room on one side only, and the door in P looks through both."""
    a, x = d.ground(), d.P + 0.25
    a["walls"]["P2"] = {**d.wall(((d.P + 0.15, 0), (d.P + 0.15, d.IN_Y)), ((x, 0), (x, d.IN_Y))), "id": "P2", "own_wall": True}
    a["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((x, 0), "wall", "S", "b"), ((d.IN_X, 0), "wall", "E", "b"), ((d.IN_X, d.IN_Y), "wall", "N", "b"), ((x, d.IN_Y), "wall", "P2", "b")), 16.5)
    whole, part, rest = (three(a, others, doors=(d.door(1, "P", (5.05, 1.5)),), seen=(HIGH,)))
    assert "P2" in {k[1] for k in whole.ids} and len(whole.model.openings) == 1, whole.refused
    of = [amounts(h, but=OF_THE_FLOOR) for h in (whole, part, rest)]
    assert {k: of[1].get(k, 0.0) + of[2].get(k, 0.0) for k in of[0]} == pytest.approx(of[0], abs=1e-6)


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
    whole, part, rest = three(a, "Kitchen", doors=(d.door(1, "P", (5.05, 4.5)),), seen=(HIGH,))
    off = [sum(x.quantity * (1 if x.item == li.WALL_GROSS else -1) for x in li.lines(h) if x.item in (li.WALL_GROSS, li.WALL_NET)) for h in (whole, part, rest)]
    assert len(whole.model.rooms) == 3 and [round(v, 2) for v in off] == [1.89, 0.0, 1.89], whole.refused
    assert [sum(x.quantity for x in li.lines(h) if x.item == li.INSIDE_DOOR) for h in (part, rest)] == [1, 0]          # theirs, as the Garage is on its other side


def test_a_stretch_with_no_room_held_beside_it_stays_in_their_part_alone_and_is_told():
    """The Kitchen and the Store were not held: of P 2.0 m has no room on either side."""
    a = three_on_the_right()
    del a["rooms"]["R1"], a["rooms"]["R3"]
    whole, part, rest = three(a, "Utility")
    of = {x.what: x for x in li.lines(part) if x.item == li.INSIDE_WALL}
    assert "2.10 m with no room held beside it" in of[pl_group(whole, "P")].how
    assert sum(x.quantity for x in li.lines(part) if x.item == li.INSIDE_WALL) + sum(x.quantity for x in li.lines(rest) if x.item == li.INSIDE_WALL) == pytest.approx(
        sum(x.quantity for x in li.lines(whole) if x.item == li.INSIDE_WALL))


def pl_group(h, name):
    return next(x.what for x in li.lines(h) if x.item == li.INSIDE_WALL and h.ids[G, name] in x.elements)


def test_the_lengths_of_the_outside_walls_are_of_the_whole_floor_and_say_so():
    _, part, rest = three(three_on_the_right(), "Store")
    of = [x for x in li.lines(part) if x.item in OF_THE_FLOOR]
    assert len(of) == 2 and all("of the whole floor, rooms that are not yours too" in x.how for x in of) and not any(x.item in OF_THE_FLOOR for x in li.lines(rest))


def test_a_doubt_of_the_rest_stands_on_no_line_of_theirs():
    a = three_on_the_right()
    whole, part, rest = three(a, "Store", doors=(d.door(2, "Q", (6.5, 2.05), hole_w=[None, "missing"], leaf_w=[None, "missing"]),))
    store = rooms(whole, "Store")
    of = [x for x in whole.doubts if set(x.about) <= store and x.about]
    assert of and not any(x in y.doubts or x in y.own for x in of for y in li.lines(part)) and any(x in y.doubts for x in of for y in li.lines(rest))


def doubted(h, kind, *about):
    """The items whose lines hold such a doubt, and of the totals those that hold it as their own."""
    h.doubts.append(x := db.Doubt(kind, G, "drawn for the test", about))
    return {y.item for y in li.lines(h) if x in (y.own if y.what == li.TOTAL else y.doubts)}


def test_a_doubt_on_a_room_that_is_not_theirs_stays_on_the_wall_between_and_on_nothing_else_of_theirs():
    """Q stands between the Garage, theirs, and the Store. P stands between the Store and the Kitchen, theirs too."""
    whole, part, rest = three(three_on_the_right(), "Store", seen=(HIGH,))
    store, = rooms(whole, "Store")
    everywhere = doubted(whole, "size_walls", store)
    assert everywhere >= {li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET}
    assert doubted(part, "size_walls", store) == everywhere - set(li.ROOM) and doubted(rest, "size_walls", store) == everywhere & set(li.ROOM)


def test_a_doubt_on_a_wall_of_the_rest_alone_is_on_no_inside_wall_of_theirs():
    """Theirs is the Utility, with U and V round it. Q, as thick, stands between the Store and the Garage: the one line of the whole list, and a line on each part."""
    whole, part, rest = three(three_on_the_right(), "Kitchen", "Store", "Garage", seen=(HIGH,))
    q = wall(whole, "Q").id
    assert li.INSIDE_WALL in doubted(whole, "wall_wait", q) and not doubted(part, "wall_wait", q) and doubted(rest, "wall_wait", q) == doubted(whole, "wall_wait", q)


def test_a_doubt_on_a_wall_with_no_listed_room_beside_it_is_on_the_totals_of_both():
    """The Utility is a stair, and the Kitchen was not held: U has no listed room on either side."""
    a = three_on_the_right()
    a["rooms"]["R2"]["is"] = "stair"
    whole, part, rest = three(a, "Store")
    u = wall(whole, "U").id
    for r in (h.model.rooms for h in (whole, part, rest)):
        r.pop(next(i for i, x in r.items() if "Kitchen" in x.names))
    got = [doubted(h, "not_new", u) & {li.FLOOR, li.CEILING} for h in (whole, part, rest)]
    assert got == [{li.FLOOR, li.CEILING}] * 3


def test_a_doubt_on_the_wall_between_is_on_the_rooms_of_either_side():
    whole, part, rest = three(three_on_the_right(), "Store", seen=(HIGH,))
    q = wall(whole, "Q").id
    everywhere = doubted(whole, "not_new", q)
    assert doubted(part, "not_new", q) == everywhere and doubted(rest, "not_new", q) == everywhere & set(li.ROOM)


def test_a_door_in_doubt_between_the_two_is_in_doubt_on_either_list_where_it_comes_off():
    door = d.door(2, "Q", (6.5, 2.05))
    whole, part, rest = three(three_on_the_right(), "Store", doors=(door,), seen=(HIGH,))
    o, = whole.model.openings
    everywhere = doubted(whole, "reader", o)
    assert doubted(part, "reader", o) == everywhere and doubted(rest, "reader", o) == everywhere & set(li.ROOM)


def test_a_room_that_was_not_held_on_a_floor_where_nothing_is_theirs_is_a_doubt_of_their_totals_or_a_question_of_their_draft():
    """It had no number on the picture, so nobody could say whose it is. Three floors, of which nothing on the lowest is theirs; then two, where one floor is left
    and the house has no total."""
    for floors in ((G, "First floor", "Second floor"), (G, "First floor")):
        readings = [Reading(st, d.ground() if st == G else d.upper(), d.doors(), 50, f"P-{n}") for n, st in enumerate(floors)]
        places = {r.storey: tuple(scope.place(x) for x in hh.hold([r]).model.rooms.values()) for r in readings}
        part = hh.hold([replace(r, part=scope.PartSaid(places[G], ()) if r.storey == G else scope.PartSaid((), places[r.storey])) for r in readings])
        part.doubts.append(x := db.Doubt("room_lost", G, "drawn for the test"))
        lines = li.lines(part)
        assert not any(y.storey == G and y.room for y in lines)
        on = {y.item for y in lines if x in y.own}
        assert on >= ({li.FLOOR, li.CEILING} if len(floors) == 3 else set())
        assert "drawn for the test" in " ".join(c.text for c in dr.draft(lines, [], part.doubts).causes)


def test_the_line_says_every_metre_of_the_group_that_is_left_out():
    """Theirs is the Utility: 2.0 m each of U and V. Left out are 0.05 m of each, at their corner, and P and Q, as thick, among the others alone: 6.0 + 2.9 m."""
    _, part, _ = three(three_on_the_right(), "Kitchen", "Store", "Garage")
    x, = (x for x in li.lines(part) if x.item == li.INSIDE_WALL)
    assert round(x.quantity, 2) == 4.0 and "9.00 m more as thick stand beside rooms that are not yours alone" in x.how


def test_with_nothing_said_every_line_is_as_it_was():
    r = Reading(G, three_on_the_right(), d.doors(*DOORS), 50, "P-1", seen=(HIGH,))
    every = scope.PartSaid((), tuple(scope.place(x) for x in hh.hold([r]).model.rooms.values()))
    assert li.lines(hh.hold([r])) == li.lines(hh.hold([replace(r, part=every)]))


def test_a_clear_door_as_drawn_is_found_in_the_whole_where_it_stands_with_one_in_doubt_of_the_rest():
    """The whole has both on one line, in doubt; in their part the clear one stands alone (W1.532)."""
    whole, part, rest = three(three_on_the_right(), "Store", "Garage",
                              doors=(drawn(1, 1.0, NOT_PRINTED), drawn(2, 2.05, NO_SWING, NOT_PRINTED, wall="Q", x=6.5)))
    one, mine, other = ([x for x in li.lines(h) if x.item == li.INSIDE_DOOR and x.what != li.TOTAL] for h in (whole, part, rest))
    assert [(x.quantity, x.doubt) for x in one] == [(2, True)] and [(x.quantity, x.doubt) for x in mine] == [(1, False)] and [(x.quantity, x.doubt) for x in other] == [(1, True)]
    assert mine[0].elements == (part.ids[G, "D1"],) and not any("door" == x.kind for x in mine[0].doubts) and any("door" == x.kind for x in other[0].doubts)


def test_a_type_that_was_given_is_parted_as_its_wall_is():
    """P is S1, 6.0 m: the store stands beside 2.0 m of it, and beside all of it the kitchen does on the other side; Q, 2.85 m, and V have no type."""
    types = TypesSaid("2027-01-01T09:00:00+00:00", (("S1", "framed", ("P",)),))
    for others, mine in ((("Store",), 6.0), (("Kitchen", "Dining Room", "Utility", "Garage"), 2.0)):
        whole, part, rest = (amounts(h, but=OF_THE_FLOOR) for h in three(three_on_the_right(), *others, doors=DOORS, seen=(HIGH,), types=types))
        s1, = {w for i, w in whole if "type S1" in w}
        assert part[li.INSIDE_WALL, s1] == pytest.approx(mine) and rest.get((li.INSIDE_WALL, s1), 0.0) == pytest.approx(6.0 - mine)
        assert any("type not given" in w for _, w in part) and {k: part.get(k, 0.0) + rest.get(k, 0.0) for k in whole} == pytest.approx(whole, abs=1e-6)
    x = next(x for x in li.lines(three(three_on_the_right(), *others, types=types)[1]) if "type S1" in x.what)
    assert x.made == "framed" and "its type by your answer" in x.how and "4.00 m more as thick stand beside rooms that are not yours alone" in x.how


def test_a_wall_that_a_look_takes_out_comes_off_each_list_by_the_metres_it_had_there():
    """P, 6.0 m with a door, is taken out: 2.0 m of it, beside the store, were theirs."""
    look = an.Seen(G, "Which wall counts?", (li.INSIDE_WALL,), ("P",), (qs.Choice("off", "None", qs.LESS, less=("P",)), qs.Choice("on", "This")))
    a, doors = three_on_the_right(), d.doors(*DOORS)
    for others in (("Kitchen", "Dining Room", "Utility", "Garage"), ("Store",)):
        r = Reading(G, a, doors, 50, "P-1", seen=(HIGH,))
        part = three(a, *others, doors=DOORS)[1].others
        said = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
        of = scope.PartSaid(tuple(scope.place(x) for x in said if x.id in part), tuple(scope.place(x) for x in said if x.id not in part))
        got = []
        for p in (None, of, replace(of, rest=True)):
            now = [replace(r, part=p)]
            got.append(Counter())
            for x in (x for x in an.work((now, now), seen=(look,), said={look.place: "off"}).lines if x.item in INSIDE):
                got[-1][x.item] += x.quantity
        whole, mine, rest = got
        assert {i: mine[i] + rest[i] for i in INSIDE} == pytest.approx({i: whole[i] for i in INSIDE}, abs=1e-6)
        assert min(*mine.values(), *rest.values()) > -1e-9 and whole[li.INSIDE_WALL] == pytest.approx(7.0, abs=0.06)
