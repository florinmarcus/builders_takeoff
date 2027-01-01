"""Only a part of the job is theirs (W1.543; design: architecture/design/run.md, "Only a part is theirs"). Houses are `joblist_house`, 8.0 x 6.0 m inside walls of 0.3 m,
every size invented; metres by hand."""
from __future__ import annotations

import pytest

from bim.joblist import held as hh
from bim.joblist import scope
from bim.joblist.held import Reading
from tests import joblist_house as d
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
    got = scope.beside(h.model, wall(h, "P"), rooms(h, *theirs))
    assert tuple(round(x, 3) for x in got) == beside and sum(got) == pytest.approx(wall(h, "P").length)


def test_a_stretch_with_no_room_held_on_either_side_is_told_apart():
    a = three_on_the_right()
    del a["rooms"]["R1"], a["rooms"]["R3"]
    h = held(a)
    assert tuple(round(x, 3) for x in scope.beside(h.model, wall(h, "P"), rooms(h, "Garage"))) == (3.9, 0.0, 2.1)
