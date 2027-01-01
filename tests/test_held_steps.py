"""W1.550: the steps that hold a storey, each by itself (design: architecture/design/quantities.md). What they make together is held by `tests/test_joblist*.py`.
Every size is invented."""


import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import by_eye as eye
from bim.joblist.held import Reading
from bim.joblist.held import doors as do
from bim.joblist.held import heights as hi
from bim.joblist.held import rooms as ro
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


# ---- the doors -----------------------------------------------------------------------------------------------------------------------------------------

def walled(doors):
    """The drawn floor with its walls and rooms held, before its doors."""
    h = Held()
    r, highs, own, *_ = so.as_answered(h, Reading(G, d.ground(), doors, 50, "P-1"))
    none, status = so.add_storey(h, r), h.note(G, "status")
    wa.hold_walls(h, r, highs, own, none, status, 6.0)
    return h, r, none, status


def said(h, kind):
    return [x.text for x in h.doubts if x.kind == kind]


def test_a_door_is_held_in_its_wall_and_one_whose_wall_is_gone_is_told():
    h, r, none, status = walled(d.doors(d.door(1, "P", (5.05, 3.0))))
    first = r.doors["doors"][0]
    do.hold_door(h, r, first, none, status, {})
    held, = h.model.openings.values()
    assert held.wall == do.wall_of(h, r, first) and do.door_in(r, first, h.model.walls[held.wall], None, none, status).mark == first["mark"]
    do.hold_door(h, r, {**first, "id": "D9", "wall": "W99"}, none, status, {})
    assert len(h.model.openings) == 1 and any("a wall that could not be held" in x for x in said(h, "inside_door_lost"))


def test_a_loose_tag_by_an_outside_wall_is_held_there_as_a_question_and_one_far_off_is_told():
    h, r, *_ = walled({**d.doors(), "outside": []})
    w = next(w for w in h.model.walls.values() if w.external)
    by, far = tuple(w.start), (w.start[0] + 100.0, w.start[1] + 100.0)
    its = {"hole": [0.9, 2.1]}
    r.doors["loose_tags"] = [{"mark": "X1", "at": by, **its}, {"mark": "X2", "at": far, **its}]
    (got,) = do.by_their_tags(h, r)
    assert got["mark"] == "X1" and got["doubts"] == [do.LOOSE] and got["hole_w"] == [0.9, "schedule"]
    assert any("a tag for door X2" in x for x in said(h, "door_lost"))


def test_what_may_be_a_door_is_told_by_what_was_seen_of_it():
    h, r, *_ = walled({**d.doors(), "outside": [{"id": "O1"}, {"id": "O2"}], "places": {"O1": {"leaves": 1, "at": [1, 1]}, "P1": {"at": [1, 1]}, "P2": {"at": [1, 1]}},
                       "said": {"P1": "lift door", "P2": "outside door or window", "P3": "inside door"}, "tags_with_no_door": ["Z7"], "loose_swings": [{"at": [50, 50]}]})
    do.tell_doors_lost(h, r)
    assert [len(said(h, k)) for k in ("outside_door_lost", "lift_door", "door_lost", "inside_door_lost")] == [1, 1, 2, 1]


# ---- the rooms -----------------------------------------------------------------------------------------------------------------------------------------

def space(**more):
    return {"names": ["Kitchen"], "outline_m2": 12.0, "ceiling": "flat", "loops": [[{"kind": "wall", "id": "W1"}]], "outline_basis": "scaled", "region": "S1", "is": "room", "printed_m2": None, **more}


@pytest.mark.parametrize(("x", "is_split", "kind"), [
    (space(), False, None), (space(names=[]), False, "no_name"), (space(names=["A", "B"]), False, "open_plan"), (space(names=["A", "B"]), True, None),
    (space(ceiling="none"), False, "stair"), (space(ceiling="none", outline_m2=0.1), False, "scrap")])
def test_what_is_asked_of_a_space_by_what_it_is(x, is_split, kind):
    got = ro.what_is_it(x, ["Pantry"], is_split)
    assert (got and got[0]) == kind and (kind != "no_name" or '"Pantry"' in got[1])


def of(**more):
    return ro.AsRead(**{"asks": {}, "rooms_of": {}, "region": {"R1": "S1"}, "voids": set(), "labels": [], "asked": [], **more})


def test_an_outline_is_as_sure_as_its_sides_and_an_assumed_one_always_has_its_question():
    drawn = [[{"kind": "assumed", "id": "L1"}]]
    assert ro.outline_of(G, of(), "R1", space(), None, None)[1:] == (None, [])
    known, unsure, about = ro.outline_of(G, of(), "R1", space(loops=drawn), None, None)
    assert known is Basis.ASSUMED and about == [("side", unsure)]
    assert ro.outline_of(G, of(), "R1", space(outline_basis="assumed"), None, None)[2][0][0] == "side"
    assert ro.outline_of(G, of(voids={"S1"}), "R1", space(outline_basis="assumed"), None, None)[1:] == (ro.NOT_SURE, [("reader", ro.NOT_SURE)])
    asked = ro.Asked("reader", "Is it so?", ["S1"], None, None)
    assert ro.outline_of(G, of(asked=[asked]), "R1", space(outline_basis="assumed"), None, None)[1:] == ("Is it so?", [])


def test_a_printed_size_far_off_the_two_parts_is_asked_about():
    near, far = (ro.outline_of(G, of(), "R1", space(printed_whole=(20.0, x)), None, None)[2] for x in (20.1, 30.0))
    assert near == [] and far[0][0] == "two_parts" and "30.00" in far[0][1]


def test_a_drop_seen_in_a_flat_ceiling_of_known_height_is_asked_and_nothing_else_is():
    h, r, *_ = begun()
    high = eye.Height(2.4, SHEET)
    i, x = next((i, x) for i, x in r.answers["rooms"].items() if x["ceiling"] != "none")
    assert ro.ceiling_of(h, r, i, x, high)[1:] == (None, None)
    word, told, drop = ro.ceiling_of(h, r, i, {**x, "drop": True}, high)
    assert word == "flat" and told.basis is Basis.ASSUMED and "2.400" in drop and ro.ceiling_of(h, r, i, {**x, "drop": True}, None)[2] is None


def test_every_room_is_held_and_a_space_by_an_outside_wall_not_held_is_told():
    h, r, none, _ = walled(d.doors())
    ro.hold_rooms(h, r, {}, none)
    assert len(h.model.rooms) == len(r.answers["rooms"])
    x = next(x for x in r.answers["rooms"].values() if any(r.answers["walls"][w]["external"] for w in ro.sides_of(x)))
    assert not ro.may_be_outside(h, r, {**x, "names": []})
    for w in [w for w in r.answers["walls"] if r.answers["walls"][w]["external"]]:
        del h.ids[G, w]
    assert ro.may_be_outside(h, r, {**x, "names": []}) and not ro.may_be_outside(h, r, x)
