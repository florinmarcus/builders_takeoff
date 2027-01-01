"""W1.550: the steps that hold a storey, each by itself (design: architecture/design/quantities.md). What they make together is held by `tests/test_joblist*.py`.
Every size is invented."""


import pytest

from bim.bimmodel import Source
from bim.joblist import by_eye as eye
from bim.joblist.held import Reading
from bim.joblist.held import heights as hi
from bim.joblist.held import storey as so
from bim.joblist.held import walls as wa
from bim.joblist.held.state import Held
from tests import joblist_house as d

SHEET = Source("A-1", 1, "read by eye")


def room(name, face="a", high=None, flat=True):
    """A room at the wall W1, as `Beside`: on that face of it, with this ceiling height."""
    its = {"names": [name], "loops": [[{"kind": "wall", "id": "W1", "face": face}]]}
    return its, flat, eye.Height(high, SHEET) if high else None


READING = Reading("Ground floor", {"walls": {"W1": {"face_a": [[0, 0], [4, 0]], "face_b": [[0, 0.1], [4, 0.1]]}}}, {"doors": []}, 50, "A-1", 1)


def top(*rooms, doors=(), tallest=3.0):
    return hi.wall_top(READING, (), {}, rooms, "W1", doors, tallest)


def door(high, mark="D1"):
    return {"mark": mark, "hole_h": [high, "schedule"], "leaf_h": None}


def test_a_wall_goes_to_the_height_its_rooms_share():
    assert top(room("A", "a", 2.4), room("B", "b", 2.4)) == hi.WallTop(2.4, (SHEET,))


def test_a_side_with_no_height_is_asked_about_and_one_side_half_known_gives_none():
    got = top(room("A", "a", 2.4), room("B", "b"))
    assert (got.number, got.kind) == (2.4, "wall_side") and "between B with no height, and A, 2.400 m" in got.words
    assert top(room("A", "a", 2.4), room("B", "a")) == hi.WallTop()


@pytest.mark.parametrize(("second", "words"), [(room("B", "b", 2.7), "beside 2.400 and 2.700 m, up to 2.700 m"), (room("B", "b", 2.9, flat=False), "beside 2.400 m and a slope, up to 2.400 m")])
def test_two_heights_or_a_slope_take_it_to_the_highest_flat_one(second, words):
    got = top(room("A", "a", 2.4), second)
    assert got.kind == "wall_two" and words in got.words


def test_a_taller_door_lifts_the_wall_and_one_taller_than_the_storey_leaves_it_with_none():
    both = room("A", "a", 2.4), room("B", "b", 2.4)
    up, over, low = top(*both, doors=[door(2.6)]), top(*both, doors=[door(3.2)]), top(*both, doors=[door(2.1)])
    assert (up.number, up.kind) == (2.6, "wall_door") and "goes up to the door" in up.words
    assert (over.number, over.sources, over.kind) == (None, (), "wall_door") and "has no area yet" in over.words and low == top(*both)


def test_with_no_room_at_it_a_wall_takes_the_storeys_one_height_or_none():
    away = [({**x[0], "loops": []}, *x[1:]) for x in (room("A", high=2.4), room("B", high=2.4))]
    assert top(*away).number == 2.4
    assert top(away[0], ({**away[1][0]}, True, eye.Height(2.7, SHEET))) == hi.WallTop()


def test_doors_and_two_heights_are_one_question_a_storey_and_each_other_wall_has_its_own():
    w = hi.WallTop
    got = hi.asked_alone({"W1": w(2.4, (), "wall_two", "x"), "W2": w(2.6, (), "wall_door", "d"), "W3": w(2.4, (), "wall_side", "s"), "W4": w(2.4), "W5": w(2.4, (), "wall_two", "x"), "W6": w(None, (), "wall_door", "d")})
    assert list(got.items()) == [(("wall_side", "s"), ["W3"]), (("wall_door", "d; d"), ["W2", "W6"]), (("wall_two", "x"), ["W1", "W5"])]


# ---- the walls, and the storey ------------------------------------------------------------------------------------------------------------------------

G = "Ground floor"


def begun(**changed):
    """A drawn floor with its storey added, and no more: (held, reading, what no height is)."""
    h = Held()
    r, highs, own, lost, into = so.as_answered(h, Reading(G, {**d.ground(), **changed}, d.doors(), 50, "P-1"))
    assert (own, lost, into) == (None, [], {})
    return h, r, so.add_storey(h, r), highs


def kinds(h):
    return {x.kind for x in h.doubts}


def test_a_storey_is_added_once_and_its_height_is_a_question():
    h, r, none, _ = begun()
    assert G in h.model.storeys and none.number is None and none.question in h.model.questions
    with pytest.raises(ValueError, match=G):
        so.add_storey(h, r)


def test_every_wall_is_held_and_one_that_cannot_be_comes_back_and_is_told():
    h, r, none, highs = begun()
    assert wa.hold_walls(h, r, highs, None, none, h.note(G, "status"), 6.0) == [] and len(h.model.walls) == len(r.answers["walls"])
    walls = d.ground()["walls"]
    first = next(i for i, w in walls.items() if w["external"])
    h, r, none, highs = begun(walls={**walls, first: {**walls[first], "face_b": walls[first]["face_a"]}})
    (i, _, why), = gone = wa.hold_walls(h, r, highs, None, none, h.note(G, "status"), 6.0)
    assert i == first and why and "outside_wall_lost" not in kinds(h)
    wa.tell_walls_lost(h, r, gone)
    assert "outside_wall_lost" in kinds(h)


def test_a_storey_with_no_room_asks_its_heights_and_says_so():
    h, r, *_ = begun()
    so.ask_of_levels(h, G)
    so.check_whole(h, r)
    assert {"level", "no_rooms"} <= kinds(h)


def test_what_the_reading_did_not_hold_is_told_and_a_glass_screen_kept():
    h, r, *_ = begun(not_held=[{"id": "S9", "what": "room", "names": ["Den"], "outline_m2": 3.0, "rule": "room-closed"}, {"id": "W9", "what": "wall", "rule": "thin"}],
                     glass=[{"id": "L1", "what": "glass screen"}])
    so.tell_not_held(h, r, [("door_lost", "a door that went")])
    assert {"room_lost", "inside_wall_lost", "door_lost", "screen"} <= kinds(h) and h.screens == {(G, "L1")}
