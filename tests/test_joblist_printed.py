"""The heights step's file on the list (W1.376; architecture/design/quantities.md, "From the heights step"). The house is drawn in `joblist_house.py`; every sum by hand, every value invented."""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import by_eye as eye
from bim.joblist import held as hd
from bim.joblist import lines as li
from bim.joblist import printed as pr
from bim.joblist.doubts import KINDS, US
from bim.reader.job.heights.hand_on import hand_on
from bim.joblist import questions as qs
from bim.reader.job.heights.settle import (
    CAUSES,
    DISAGREE,
    NOT_PRINTED,
    NOT_SURE,
    Asked,
    Height,
    Room,
    Settled,
)
from tests import joblist_house as d
from tests.test_joblist import drawn_house, get
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import ALL, OPEN, F, G

BAND = "60 to 120 mm thick"
HAND = Source("S-9", 2, 'read by eye: "2500"')
ROUND = 30.4                                                  # m round the outside
WALLS = (li.ROOM_WALLS, li.WALL_GROSS, li.WALL_NET)
PLACES = {G: (("Kitchen", (1.0, 2.0)), ("Dining Room", (4.0, 2.0)), ("Utility", (1.0, 5.0)), ("Garage", (6.5, 3.0))), F: (("Landing", (2.0, 3.0)), ("Bathroom", (6.5, 3.0)))}


def h(metres, *rooms, basis=Basis.DIMENSIONED, page=3):
    return Height(rooms, metres, basis, f'"{metres * 1000:.0f}"', "S-1", page)


def file(*storeys):
    """What the step writes for these storeys: (name, its rooms, what was settled). A room's id is its name, or its name and a number."""
    return json.loads(json.dumps({"job": "drawn", **hand_on([(Settled(name, **s), [Room(i, i.split("#")[0], tuple(d.at(*p))) for i, p in rooms], 50) for name, rooms, s in storeys])}))


def ground(**s):
    return file((G, PLACES[G], s))


def one(got, a=None, seen=(), doors=None, name=G):
    return hd.hold([hd.Reading(name, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen), printed=pr.storeys(got, [name])[name])])


def two(got, seen_g=(), seen_f=()):
    of = pr.storeys(got, [G, F])
    return hd.hold([hd.Reading(st, a, d.doors(), 50, "P-1", seen=tuple(seen), printed=of[st]) for st, a, seen in ((G, d.ground(), seen_g), (F, d.upper(), seen_f))])


def areas(held, items=WALLS, st=G):
    return {(x.item, x.what): round(x.quantity, 3) for x in li.lines(held) if x.item in items and x.storey == st}


def said(held, *kinds):
    return [(x.kind, x.text) for x in held.doubts if x.kind in (kinds or ("height_lost", "height_parts", "two_heights", "two_levels"))]


# ---- a: in and out, exact ------------------------------------------------------------------------------------

def test_a_house_goes_from_the_steps_file_to_its_wall_lines():
    # ground, 2.4 m: walls 10.10 x 2.4 = 24.24; rooms 22.0, 8.0 and 17.8 m round. First: 6.0 x 2.5 = 15.00; 22.0 and 17.8 m round. Outside: 2.7 m from floor to floor, and the ceiling's 2.5
    held = two(file((G, PLACES[G], {"rest": h(2.4), "heights": [h(2.4, *(n for n, _ in PLACES[G]))], "floor": h(0.0), "floor_to_floor": h(2.7, basis=Basis.CALCULATED)}),
                    (F, PLACES[F], {"heights": [h(2.5, "Landing", "Bathroom")]})))
    assert said(held) == []
    assert areas(held) == pytest.approx({(li.ROOM_WALLS, OPEN): 52.8, (li.ROOM_WALLS, "Utility"): 19.2, (li.ROOM_WALLS, "Garage"): 42.72, (li.ROOM_WALLS, ALL): 114.72, (li.WALL_GROSS, BAND): 24.24, (li.WALL_NET, BAND): 24.24})
    assert areas(held, st=F) == pytest.approx({(li.ROOM_WALLS, "Landing"): 55.0, (li.ROOM_WALLS, "Bathroom"): 44.5, (li.ROOM_WALLS, ALL): 99.5, (li.WALL_GROSS, BAND): 15.0, (li.WALL_NET, BAND): 15.0})
    assert areas(held, (li.OUTSIDE_GROSS,)) == {(li.OUTSIDE_GROSS, "all"): pytest.approx(ROUND * 2.7)} and areas(held, (li.OUTSIDE_GROSS,), F) == {(li.OUTSIDE_GROSS, "all"): pytest.approx(ROUND * 2.5)}
    x = get(li.lines(held), G, li.OUTSIDE_GROSS)
    assert x.basis is Basis.BY_EYE and not x.clear and "2.700 m high, from floor to floor, read by code" in x.how      # the levels were never scored


def test_a_ceiling_that_slopes_goes_on_its_line_and_the_wall_beside_it_up_to_the_flat_one():
    held = one(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility")], sloping=["Garage"]))
    assert held.model.rooms[next(i for i, r in held.model.rooms.items() if r.names == ("Garage",))].ceiling == "sloping or stepped"
    x = get(li.lines(held), G, li.CEILING, "Garage")
    assert x.basis is Basis.ASSUMED and any("not flat" in q for q in x.questions) and any("two looks" in s.how for s in x.sources)
    assert (li.ROOM_WALLS, "Garage") not in areas(held) and areas(held)[li.WALL_GROSS, BAND] == pytest.approx(10.1 * 2.4)      # the 6.0 m wall beside the garage goes up to the kitchen's, at least (W1.399)


def test_each_height_keeps_its_sheet_its_page_and_its_basis():
    held = one(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility"), h(2.7, "Garage", basis=Basis.CALCULATED, page=4)], floor=h(0.0)))
    garage = next(r for r in held.model.rooms.values() if r.names == ("Garage",))
    assert garage.height.basis is Basis.CALCULATED and held.model.storeys[G].floor_level.basis is Basis.DIMENSIONED
    x = get(li.lines(held), G, li.ROOM_WALLS, "Garage")
    assert Source("S-1", 4, 'read by code: calculated: "2700"; picked by id, the same in two looks') in x.sources
    assert "2.700 m from floor to ceiling, read by code" in x.how and "read by eye" not in x.how
    assert x.basis is not Basis.CALCULATED and not x.clear    # no fresh house has proved the step yet


def test_a_line_says_who_read_the_heights_it_holds():
    lower = eye.Height(2.4, HAND, ("Utility",))
    held = one(ground(rest=h(2.4)), seen=[lower])
    assert "taken from the ceiling, read by eye or by code" in get(li.lines(held), G, li.WALL_GROSS).how
    assert "taken from the ceiling, read by eye;" in get(li.lines(one(ground(), seen=[eye.Height(2.4, HAND)])), G, li.WALL_GROSS).how
    assert "taken from the ceiling, read by code;" in get(li.lines(one(ground(rest=h(2.4)))), G, li.WALL_GROSS).how


def seen_to_drop(*rooms):
    """The ground floor, and the look at the rooms calls these ceilings sloping or stepped."""
    a = d.ground()
    for x in a["rooms"].values():
        x["ceiling"] = "sloping or stepped" if set(x["names"]) & set(rooms) else x["ceiling"]
    return a


@pytest.mark.parametrize(("found", "drop"), [
    ({"heights": [h(2.4, "Garage", "Kitchen", "Dining Room", "Utility")], "printed": ["Garage"]}, True),
    ({"rest": h(2.4), "heights": [h(2.4, "Garage")], "printed": ["Garage"]}, True),                   # the storey's height, and both looks gave it to this room too
    ({"heights": [h(2.4, "Garage", "Kitchen", "Dining Room", "Utility")]}, False),                    # a sum, or one look
    ({"rest": h(2.4), "heights": [h(2.4, "Kitchen")], "printed": ["Kitchen"]}, False),                # said of another room
])
def test_one_printed_number_of_both_looks_stands_against_a_slope_seen_and_is_asked(found, drop):
    """W1.366, by the step's own file."""
    held = one(ground(**found), seen_to_drop("Garage"))
    garage = held.model.rooms[held.ids[G, "R3"]]
    assert ([x.kind for x in held.doubts].count("drop"), garage.ceiling) == ((1, "flat") if drop else (0, "sloping or stepped"))
    assert ((li.ROOM_WALLS, "Garage") in areas(held)) is drop
    if drop:
        x = get(li.lines(held), G, li.ROOM_WALLS, "Garage")
        assert garage.height.basis is Basis.ASSUMED and x.basis is Basis.ASSUMED and "read by code, though a drop or a slope is seen" in x.how
        assert get(li.lines(held), G, li.ROOM_WALLS, "Utility").known is Basis.BY_EYE


def test_a_printed_height_of_one_of_two_rooms_of_a_name_is_the_ones_at_its_place():
    a = d.ground()
    a["rooms"]["R2"]["names"] = ["Garage"]                    # two garages: R2 at (1, 5) and R3 at (6.5, 3)
    for x in a["rooms"].values():
        x["ceiling"] = "sloping or stepped" if "Garage" in x["names"] else x["ceiling"]
    of = (*PLACES[G][:2], ("Garage#1", (1.0, 5.0)), ("Garage#2", (6.5, 3.0)))
    both = [i for i, _ in of]
    for whole in ({"heights": [h(2.4, *both)]}, {"rest": h(2.4), "heights": [h(2.4, *both)]}):
        held = one(file((G, of, {**whole, "printed": ["Garage#2"]})), a)
        assert [held.model.rooms[held.ids[G, i]].ceiling for i in ("R2", "R3")] == ["sloping or stepped", "flat"]


@pytest.mark.parametrize("levels", [{"floor_to_floor": h(2.7, basis=Basis.CALCULATED)}, {"floor": h(0.0)}])
def test_a_door_higher_than_the_steps_own_storey_gives_its_wall_no_height(levels):
    """W1.380: a door of 2.9 m is printed, and the floors are 2.7 m apart by the step's file. With no storey known, the wall goes up to the door."""
    tall = d.doors(d.door(1, "P", (5.05, 3.0), hole_h=[2.9, "schedule"], leaf_h=[2.85, "schedule"]))
    def wall(got):
        of = pr.storeys(got, [G, F])
        held = hd.hold([hd.Reading(st, a, x, 50, "P-1", printed=of[st]) for st, a, x in ((G, d.ground(), tall), (F, d.upper(), d.doors()))])
        return held.model.walls[held.ids[G, "P"]].height.number
    up = (F, PLACES[F], {"floor": h(2.7)})
    assert wall(file((G, PLACES[G], {"rest": h(2.4), **levels}), up)) is None and wall(file((G, PLACES[G], {"rest": h(2.4)}), up)) == 2.9


# ---- b: no match by name is a question, and nothing is put on another --------------------------------------------

def asks(held_or_work, kind):
    q, = (q for q in held_or_work.open if q.id == kind)
    return q


def test_a_storey_of_another_name_is_asked_about_and_used_nowhere():
    got = file(("Lower level", PLACES[G], {"rest": h(2.4)}))
    held = one(got)
    assert areas(held) == {} and [k for k, _ in said(held)] == ["height_lost"] and "a storey called Lower level" in said(held)[0][1]
    w = run([hd.Reading(G, d.ground(), d.doors(), 50, "P-1", printed=pr.storeys(got, [G])[G])])
    assert len(asks(w, "height_lost").spots) == 1 and w.lines[asks(w, "height_lost").lines[0] - 1].what == ALL


def test_a_storeys_name_may_differ_in_case_and_spaces_alone():
    assert set(pr.storeys(file((f" {G.upper()} ", (), {"rest": h(2.4)})), [G, F])[G].heights) and not pr.storeys(file(("Ground", (), {"rest": h(2.4)})), ["Ground floor"])["Ground floor"].heights


def test_two_storeys_of_one_name_stop_the_run():
    with pytest.raises(ValueError, match="one name"):
        pr.storeys(file((G, (), {}), (G.lower(), (), {})), [G])
    with pytest.raises(ValueError, match="one name"):
        pr.storeys(file(), [G, G.upper()])


def test_a_storey_with_nothing_found_asks_nothing_of_its_name():
    assert pr.storeys(file(("Loft", (), {})), [G])[G] == pr.Storey()


def test_a_room_that_is_none_of_ours_by_name_is_asked_about_and_the_rest_stands():
    assert said(one(ground(heights=[h(2.4, "Garage")]))) == []
    held = one(file((G, (*PLACES[G], ("Study", (6.5, 5.0))), {"heights": [h(2.4, "Garage"), h(2.6, "Study")]})))
    # the garage's own 6.0 m wall goes by its one known side, assumed (W1.364); no wall gets the 2.6
    assert areas(held) == {(li.ROOM_WALLS, "Garage"): pytest.approx(42.72), (li.ROOM_WALLS, ALL): pytest.approx(42.72), (li.WALL_GROSS, BAND): pytest.approx(14.4), (li.WALL_NET, BAND): pytest.approx(14.4)}
    (kind, words), = said(held)
    assert kind == "height_lost" and "2.600 m" in words and "for Study" in words and "S-1, page 3" in words
    assert get(li.lines(held), G, li.ROOM_WALLS, ALL).basis is Basis.ASSUMED


def test_the_rest_of_a_storey_is_not_put_on_a_nameless_room_that_may_be_the_one_not_found():
    # the garage has no name read, and the step has a height of its own for a room "Garage": the storey's 2.4 is not for it
    a = d.ground()
    a["rooms"]["R3"]["names"] = []
    a["names_read"].pop()
    got = ground(rest=h(2.4), heights=[h(2.4, "Kitchen", "Dining Room", "Utility"), h(2.9, "Garage")])
    held = one(got, a)
    assert {w for i, w in areas(held) if i == li.ROOM_WALLS} == {OPEN, "Utility", ALL} and [k for k, _ in said(held)] == ["height_lost"]
    assert len({w for i, w in areas(one(ground(rest=h(2.4)), a)) if i == li.ROOM_WALLS}) == 4       # with none missing, the storey's goes to it


def test_one_name_on_two_of_our_rooms_is_asked_about_and_neither_gets_it():
    a = d.ground()
    a["rooms"]["R2"]["names"] = ["Garage"]
    got = ground(rest=h(2.4), heights=[h(2.4, "Kitchen", "Dining Room"), h(2.9, "Garage")])
    held = one(got, a)
    assert {w for i, w in areas(held) if i == li.ROOM_WALLS} == {OPEN, ALL}
    assert "cannot tell which" in said(held)[0][1] and len(next(x for x in held.doubts if x.kind == "height_lost").about) == 2


def test_two_rooms_of_one_name_go_by_a_place_that_must_stand_in_a_room_of_that_name():
    a = d.ground()
    for i in ("R2", "R3"):
        a["rooms"][i]["names"] = ["Store"]
    at = (("Kitchen", (1.0, 2.0)), ("Dining Room", (4.0, 2.0)), ("Store#1", (1.0, 5.0)), ("Store#2", (6.5, 3.0)))
    got = file((G, at, {"heights": [h(2.4, "Store#1"), h(2.9, "Store#2")]}))
    held = one(got, a)
    assert said(held) == [] and sorted(r.height.number for r in held.model.rooms.values() if r.names == ("Store",)) == [2.4, 2.9]
    moved = file((G, (*at[:3], ("Store#2", (4.0, 1.0))), {"heights": [h(2.4, "Store#1"), h(2.9, "Store#2")]}))      # that place is in the kitchen
    held = one(moved, a)
    assert [k for k, _ in said(held)] == ["height_lost"] and sorted(r.height.number or 0 for r in held.model.rooms.values()) == [0, 0, 2.4]


def test_an_open_space_with_two_names_takes_a_height_only_when_both_names_have_it():
    same = one(ground(heights=[h(2.4, "Kitchen", "Dining Room")]))
    assert areas(same)[li.ROOM_WALLS, OPEN] == pytest.approx(52.8) and said(same) == []
    for heights, words in (([h(2.4, "Kitchen"), h(2.6, "Dining Room")], "its parts different heights"), ([h(2.4, "Kitchen")], "a height for part of it only")):
        held = one(ground(heights=heights))
        assert (li.ROOM_WALLS, OPEN) not in areas(held) and [k for k, _ in said(held)] == ["height_parts"] and words in said(held)[0][1]
    mixed = one(ground(rest=h(2.4), heights=[h(2.4, "Kitchen", "Utility", "Garage"), h(2.6, "Dining Room")]))
    assert [k for k, _ in said(mixed)] == ["height_parts"] and "2.400 m for the rest of the storey" in said(mixed)[0][1]


def test_a_sloping_ceiling_of_a_room_not_found_is_asked_about():
    held = one(file((G, (*PLACES[G], ("Study", (6.5, 5.0))), {"sloping": ["Study"]})))
    assert "sloping or stepped for Study" in said(held)[0][1] and {r.ceiling for r in held.model.rooms.values()} == {"not said"}


# ---- c: by hand wins, and both are said ------------------------------------------------------------------------

@pytest.mark.parametrize(("hand", "high"), [(eye.Height(2.5, HAND, ("Garage",)), {"Garage": 2.5, "Utility": 2.4, OPEN: 2.4}), (eye.Height(2.5, HAND), dict.fromkeys(("Garage", "Utility", OPEN), 2.5))])
def test_a_height_by_hand_wins_and_both_are_said(hand, high):
    held = one(ground(rest=h(2.4)), seen=[hand])
    assert {li.called(held, r): r.height.number for r in held.model.rooms.values()} == high
    (kind, words), = said(held)
    assert kind == "two_heights" and "By hand: 2.500 m (S-9, page 2)" in words and "2.400 m (S-1, page 3)" in words
    x = get(li.lines(held), G, li.ROOM_WALLS, "Garage")
    assert words in x.questions and Source("S-9", 2, 'read by eye: "2500"') in x.sources


def test_a_height_by_hand_that_can_be_none_leaves_the_steps_in_place():
    held = one(ground(rest=h(2.4)), seen=[eye.Height(24.0, HAND)])
    assert {r.height.number for r in held.model.rooms.values()} == {2.4} and said(held) == [] and said(held, "no_effect")


def test_a_ceiling_by_hand_wins_and_both_are_said():
    held = one(ground(sloping=["Garage"]), seen=[eye.Ceiling(("Garage",), "flat", HAND)])
    assert "flat" in {r.ceiling for r in held.model.rooms.values()} and "sloping or stepped" not in {r.ceiling for r in held.model.rooms.values()} and [k for k, _ in said(held)] == ["two_heights"]


@pytest.mark.parametrize(("seen_g", "seen_f"), [((eye.Rise(2.9, HAND),), ()), ((eye.Level(0.0, HAND),), (eye.Level(2.9, HAND),))])
def test_a_storey_height_by_hand_wins_over_the_steps(seen_g, seen_f):
    held = two(ground(floor=h(0.0), floor_to_floor=h(2.7)), seen_g, seen_f)
    assert areas(held, (li.OUTSIDE_GROSS,)) == {(li.OUTSIDE_GROSS, "all"): pytest.approx(ROUND * 2.9)}
    words = dict(said(held))["two_levels"] if len(said(held)) == 1 else next(w for _, w in said(held) if "from floor to floor" in w)
    assert "2.900 m from floor to floor (S-9, page 2)" in words and "2.700 m (S-1, page 3)" in words
    assert any(words in x.questions for x in li.lines(held) if x.item == li.OUTSIDE_GROSS)


def test_a_storey_height_by_hand_that_can_be_none_leaves_the_steps_in_place():
    held = two(ground(floor_to_floor=h(2.7)), (eye.Rise(9.0, HAND),))
    assert areas(held, (li.OUTSIDE_GROSS,)) == {(li.OUTSIDE_GROSS, "all"): pytest.approx(ROUND * 2.7)} and said(held) == [] and said(held, "no_effect")


def test_both_said_is_never_asked():
    assert {KINDS[k].who for k in ("two_heights", "two_levels")} == {US}


# ---- d: nothing found, nothing changed; and a file the step cannot have written --------------------------------

def test_with_nothing_found_the_list_is_the_same():
    empty = pr.storeys(ground(), [G])[G]
    seen = [eye.Height(2.4, HAND)]
    for s in ((), seen):
        assert run([hd.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=tuple(s), printed=empty)]).lines == run(read(seen=s)).lines


@pytest.mark.parametrize(("change", "match"), [({"number": 24.0}, "never does"), ({"basis": "assumed"}, "only be dimensioned or calculated"), ({"basis": "by magic"}, "by magic")])
def test_a_height_the_step_never_hands_on_stops_the_run(change, match):
    got = ground(rest=h(2.4))
    got["storeys"][0]["by_eye"][0] |= change
    with pytest.raises(ValueError, match=match):
        pr.storeys(got, [G])


def test_a_file_saved_before_the_basis_had_a_key_of_its_own_still_reads():
    got = ground(rest=h(2.4, basis=Basis.CALCULATED))
    want = pr.storeys(got, [G])
    del got["storeys"][0]["by_eye"][0]["basis"]
    assert pr.storeys(got, [G]) == want and want[G].heights[0][0].basis is Basis.CALCULATED


# ---- what the step assumes and asks (W1.378) --------------------------------------------------------------------

FROM = "2.400 m is assumed, worked out from 2.7 m printed in Hall (S-1, page 3)"
STEP = ("height_unsure", "height_two", "height_none", "height_parts", "height_lost")


def guess(metres, *rooms, says=FROM):
    """The step's two halves of an assumed height, for `ground`."""
    return {"assumed": [h(metres, *rooms, basis=Basis.ASSUMED)], "asked": [Asked(NOT_PRINTED, rooms, says)]}


def reading(got, a=None, seen=(), doors=None):
    return [hd.Reading(G, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen), printed=pr.storeys(got, [G])[G])]


def test_an_assumed_height_comes_in_as_assumed_with_one_question():
    held = one(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility")], **guess(2.4, "Garage")))
    garage = next(r for r in held.model.rooms.values() if r.names == ("Garage",))
    assert garage.height.number == 2.4 and garage.height.basis is Basis.ASSUMED and FROM in held.model.questions[garage.height.question].cause
    got = li.lines(held)
    x = get(got, G, li.ROOM_WALLS, "Garage")
    assert x.quantity == pytest.approx(42.72) and x.basis is Basis.ASSUMED and sum(FROM in q for q in x.questions) == 1
    for room in ("Utility", OPEN):                            # they share a wall with it, and their own height is sure
        assert not any(FROM in q for q in get(got, G, li.ROOM_WALLS, room).questions)
    assert any(FROM in q for q in get(got, G, li.WALL_GROSS).questions) and any(FROM in q for q in get(got, G, li.OUTSIDE_GROSS).questions)
    assert [k for k, _ in said(held, *STEP, "level")] == ["height_none"]


@pytest.mark.parametrize("garage, sure, area", [(2.7, 2.4, 26.04), (2.4, 2.7, 27.27)])      # 10.1 m at the sure height; the 6.0 m by the garage up to 2.7 either way
def test_a_wall_between_an_assumed_height_and_a_sure_one_goes_up_to_the_higher_and_carries_both_questions(garage, sure, area):
    held = one(ground(heights=[h(sure, "Kitchen", "Dining Room", "Utility")], **guess(garage, "Garage")))
    x, (two,) = get(li.lines(held), G, li.WALL_GROSS), [y for y in held.doubts if y.kind == "wall_two"]
    asked, (wall,) = next(y for y in held.doubts if y.kind == "height_none"), two.about
    assert x.quantity == pytest.approx(area) and held.model.walls[wall].height.number == 2.7 and wall in asked.about
    assert x.basis is Basis.ASSUMED and any(FROM in q for q in x.questions) and two.text in x.questions


def test_a_line_on_an_assumed_height_says_a_drop_is_seen_only_where_one_is():
    held = one(ground(**guess(2.4, "Garage")))
    x = get(li.lines(held), G, li.ROOM_WALLS, "Garage")
    assert x.basis is Basis.ASSUMED and "a drop or a slope" not in x.how
    assert (li.ROOM_WALLS, "Garage") not in areas(one(ground(**guess(2.4, "Garage")), seen_to_drop("Garage")))      # an assumed height is no print: it does not stand against a slope


def test_the_assumed_height_stays_a_question_until_its_own_is_answered():
    first = run(reading(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility")], **guess(2.4, "Garage"))))
    q, top = asks(first, "height_none"), asks(first, "wall_head")
    assert len(q.spots) == 1 and [c.key for c in q.spots[0].choices] == ["so", "other"]
    got = reading(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility")], **guess(2.4, "Garage")))
    heads = {s.place: "yes" for s in top.spots}
    assert get(run(got, said=heads).lines, G, li.WALL_GROSS).basis is Basis.ASSUMED
    w = run(got, said=heads | {q.spots[0].place: "so"})
    assert get(w.lines, G, li.WALL_GROSS).basis is Basis.BY_EYE and "height_none" not in {x.id for x in w.open} and not get(w.lines, G, li.WALL_GROSS).clear
    assert get(run(got, said={q.spots[0].place: "other"}).lines, G, li.ROOM_WALLS, "Garage").basis is Basis.ASSUMED


@pytest.mark.parametrize(("cause", "kind", "says"), [(NOT_SURE, "height_unsure", "2.400 m (S-1, page 3) or 2.500 m (S-1, page 3)"), (DISAGREE, "height_two", "2.400 m (S-1, page 3) or 2.600 m (S-2, page 1)"), (NOT_PRINTED, "height_none", "")])
def test_a_question_of_the_step_is_one_of_the_lists_in_its_words(cause, kind, says):
    got = ground(heights=[h(2.4, "Kitchen", "Dining Room")], asked=[Asked(cause, ("Utility", "Garage"), says)])
    w = run(reading(got))
    q = asks(w, kind)
    assert [s.place.split("|")[2] for s in q.spots] == ["Utility", "Garage"] and len({s.text for s in q.spots}) == 1 and says in q.spots[0].text and "this room" in q.spots[0].text
    assert [len(s.about[0]) for s in q.spots] == [1, 1]
    assert [w.lines[n - 1].what for n in q.lines] == [ALL] and [k for k, _ in said(w.both[0], *STEP, "level")] == [kind, kind]      # not under "what heights has it" too
    assert not set(qs.ASKED[kind][1]) - set(q.spots[0].choices)


def test_ten_rooms_of_one_cause_are_one_question_and_each_place_answers_for_its_own_room():
    """The manager's rule (30 Dec): by cause, the rooms as its places. A line names the words once."""
    got = reading(ground(**guess(2.4, "Kitchen", "Dining Room", "Utility", "Garage")))
    first = run(got)
    q, m = asks(first, "height_none"), first.both[0].model
    assert {s.place.split("|")[2]: s.about[0] for s in q.spots}.keys() == {"Kitchen+Dining Room", "Utility", "Garage"}
    assert len([t for t in get(first.lines, G, li.ROOM_WALLS, ALL).questions if FROM in t]) == 1 and len([x for x in m.questions.values() if FROM in x.cause]) == 1
    for s in q.spots:                                         # each wall is in the places of the rooms beside it, and in no other
        room, = (i for i in s.about[0] if i in m.rooms)
        assert {i for i in s.about[0] if i in m.walls} == {e.id for loop in m.rooms[room].loops for e in loop if e.kind == "wall"}
    utility = next(s for s in q.spots if "|Utility|" in s.place)
    w = run(got, said={utility.place: "so"})
    asked = {room: any(FROM in t for t in get(w.lines, G, li.ROOM_WALLS, room).questions) for room in ("Utility", "Garage", OPEN)}
    assert asked == {"Utility": False, "Garage": True, OPEN: True}
    assert len(asks(w, "height_none").spots) == 2


def test_an_assumed_height_is_for_no_room_that_slopes_by_a_section():
    slope = eye.Ceiling(("Garage",), "sloping or stepped", HAND)
    held = one(ground(**guess(2.4, "Garage")), seen=[slope])
    assert (li.ROOM_WALLS, "Garage") not in areas(held) and held.model.rooms[held.ids[G, "R3"]].ceiling == "sloping or stepped"


def test_two_assumed_heights_for_one_space_that_differ_give_it_none():
    got = ground(assumed=[h(2.4, "Kitchen", basis=Basis.ASSUMED), h(2.6, "Dining Room", basis=Basis.ASSUMED)], asked=[Asked(NOT_PRINTED, ("Kitchen",), "a"), Asked(NOT_PRINTED, ("Dining Room",), "b")])
    held = one(got)
    assert areas(held) == {} and [k for k, _ in said(held, *STEP)] == ["height_parts"]


def test_two_rooms_of_one_name_are_two_places():
    a = d.ground()
    a["rooms"]["R2"]["names"] = ["Garage"]
    of = (*PLACES[G][:2], ("Garage#1", (1.0, 5.0)), ("Garage#2", (6.5, 3.0)))
    w = run(reading(file((G, of, {"heights": [h(2.4, "Kitchen", "Dining Room")], "asked": [Asked(NOT_PRINTED, ("Garage#1", "Garage#2"), "")]})), a))
    assert [len(s.about[0]) for s in asks(w, "height_none").spots] == [1, 1]


def test_all_the_causes_are_known_here():
    assert set(pr.WORDS) == set(CAUSES)


def test_a_house_has_one_question_a_cause_and_each_room_one():
    at = (*PLACES[G],)
    got = file((G, at, {"asked": [Asked(NOT_SURE, ("Kitchen",), "2.4 or 2.5"), Asked(NOT_PRINTED, ("Dining Room", "Garage"), ""), Asked(DISAGREE, ("Utility",), "2.4 or 2.6")]}),
               (F, PLACES[F], {"asked": [Asked(NOT_PRINTED, ("Landing", "Bathroom"), "")]}))
    of = pr.storeys(got, [G, F])
    w = run([hd.Reading(st, a, d.doors(), 50, "P-1", printed=of[st]) for st, a in ((G, d.ground()), (F, d.upper()))])
    ids = [q.id for q in w.questions if q.id in STEP]
    assert sorted(ids) == ["height_two", "height_unsure"] and len(asks(w, "level").spots) == 2      # no height on either storey: what is not printed is in its one question
    about = [i for x in w.both[0].doubts if x.kind in (*STEP, "level") for i in x.about if i in w.both[0].model.rooms]
    assert len(about) == len(set(about)) == 5                 # the open space, asked of twice by the step, once
    both = next(t for k, t in said(w.both[0], *STEP) if k == "height_unsure")
    assert "of Kitchen: 2.4 or 2.5" in both and "printed for Dining Room" in both


def test_an_open_space_with_a_height_for_one_name_and_a_question_for_the_other_is_asked_about_once():
    held = one(ground(heights=[h(2.4, "Kitchen")], asked=[Asked(NOT_SURE, ("Dining Room",), "2.500 m or 2.600 m")]))
    (kind, words), = said(held, *STEP)
    assert kind == "height_parts" and "2.400 m for Kitchen" in words and "of Dining Room: 2.500 m or 2.600 m" in words
    held = one(ground(heights=[h(2.4, "Kitchen")], **guess(2.4, "Dining Room")))        # one number for both: it is used, and no better than the assumed one
    big = next(r for r in held.model.rooms.values() if len(r.names) == 2)
    assert big.height.basis is Basis.ASSUMED and [k for k, _ in said(held, *STEP)] == ["height_none"]


@pytest.mark.parametrize("hand", [eye.Height(2.5, HAND, ("Garage",)), eye.Height(2.5, HAND)])
def test_what_a_person_gave_is_not_asked_about(hand):
    held = one(ground(**guess(2.4, "Garage")), seen=[hand])
    assert [k for k, _ in said(held, *STEP, "two_heights")] == ["two_heights"]
    assert said(one(ground(asked=[Asked(NOT_PRINTED, ("Garage",), "")]), seen=[hand]), *STEP) == []


def test_a_room_not_found_that_the_step_assumes_or_asks_about_has_one_question():
    at = (*PLACES[G], ("Study", (6.5, 5.0)), ("Den", (6.5, 1.0)))
    held = one(file((G, at, guess(2.4, "Study"))))
    assert [k for k, _ in said(held, *STEP)] == ["height_lost"] and "assumed, for Study" in said(held, *STEP)[0][1]
    held = one(file((G, at, {"asked": [Asked(NOT_PRINTED, ("Study", "Garage"), ""), Asked(NOT_SURE, ("Den",), "")]})))
    assert sorted(k for k, _ in said(held, *STEP)) == ["height_lost"] and len(said(held, "level")) == 1 and "for Study, Den" in said(held, "height_lost")[0][1]


def test_a_doubt_about_the_levels_is_one_question_with_the_one_on_where_the_walls_stop():
    unsure = {"asked": [Asked(NOT_SURE, (), "its floor level, or the height from floor to floor")]}
    held = one(ground(rest=h(2.4), **unsure))
    assert "could not tell which are this storey's" in said(held, "outside_top")[0][1] and said(held, "level_unsure") == []
    w = run(reading(ground(**unsure)))
    assert len(asks(w, "level_unsure").spots) == 1 and w.lines[asks(w, "level_unsure").lines[0] - 1].item == li.OUTSIDE_WALL
    assert said(two(ground(**unsure), (eye.Rise(2.7, HAND),)), "level_unsure") == []       # known by hand


def test_two_readings_with_one_assumed_height_ask_once_also_when_the_second_lost_a_wall():
    other = d.ground()
    other["walls"]["P"]["face_a"][1][1] -= 0.01
    got = ground(**guess(2.4, "Garage", "Utility"))
    w = run(reading(got), reading(got, other))
    spots = asks(w, "height_none").spots
    assert [s.place.split("|")[2] for s in spots] == ["Garage", "Utility"] or [s.place.split("|")[2] for s in spots] == ["Utility", "Garage"]
    assert "height_none" not in {q.id for q in run(reading(got), reading(got, other), said={s.place: "so" for s in spots}).open}


def thick_wall():
    """The ground floor with the wall beside the garage 700 mm thick: is it a wall?"""
    a = d.ground()
    a["walls"]["P"]["face_b"] = [[5.7, 0], [5.7, 6.0]]
    a["rooms"]["R3"]["loops"][0][0]["from"] = a["rooms"]["R3"]["loops"][0][3]["to"] = [5.7, 0]
    a["rooms"]["R3"]["loops"][0][3]["from"] = a["rooms"]["R3"]["loops"][0][2]["to"] = [5.7, 6.0]
    a["rooms"]["R3"]["outline_m2"] = 2.3 * 6
    return a


@pytest.mark.parametrize("unsure", ["Garage", "Kitchen"])
def test_a_space_found_again_without_a_wall_is_as_unsure_as_its_least_sure_part(unsure):
    sure = "Garage" if unsure == "Kitchen" else "Kitchen"
    s = guess(2.4, *(("Kitchen", "Dining Room") if unsure == "Kitchen" else ("Garage",)))
    got = reading(ground(heights=[h(2.4, *(("Kitchen", "Dining Room") if sure == "Kitchen" else ("Garage",)), "Utility")], **s), thick_wall())
    w = run(got, said={asks(run(got), "not_new").spots[0].place: "no"})
    m = w.both[0].model
    one_space, = (r for r in m.rooms.values() if "Garage" in r.names)
    assert len(m.rooms) == 2 and one_space.height.basis is Basis.ASSUMED and FROM in m.questions[one_space.height.question].cause and len(asks(w, "height_none").spots) == 1


def test_a_wall_said_to_be_none_leaves_the_assumed_height_and_its_question():
    a = thick_wall()
    got = reading(ground(**{"assumed": [h(2.4, *(n for n, _ in PLACES[G]), basis=Basis.ASSUMED)], "asked": [Asked(NOT_PRINTED, tuple(n for n, _ in PLACES[G]), FROM)]}), a)
    first = run(got)
    w = run(got, said={asks(first, "not_new").spots[0].place: "no"})
    assert w.both[0].refused == [] and {r.height.basis for r in w.both[0].model.rooms.values()} == {Basis.ASSUMED} and len(w.both[0].model.rooms) == 2
    assert len(asks(w, "height_none").spots) == 3 and {i for x in w.both[0].doubts if x.kind == "height_none" for i in x.about} >= set(w.both[0].model.rooms)


def test_an_assumed_height_with_no_question_and_a_file_that_does_not_say_what_it_asks_stop_the_run():
    with pytest.raises(ValueError, match="asks nothing about it"):
        one(ground(assumed=[h(2.4, "Garage", basis=Basis.ASSUMED)]))
    got = ground(rest=h(2.4))
    del got["storeys"][0]["asked"]
    with pytest.raises(ValueError, match="settle it again"):
        pr.storeys(got, [G])


@pytest.mark.parametrize("seed", range(12))
def test_whatever_the_step_says_each_assumed_height_has_one_question_and_no_line_turns_clear(seed):
    by = random.Random(seed)
    s = {"heights": [], "assumed": [], "asked": []}
    for name, _ in PLACES[G]:
        m, what = by.choice((2.4, 2.5)), by.choice(("height", "assumed", *CAUSES))
        if what in ("height", "assumed"):
            s["heights" if what == "height" else "assumed"].append(h(m, name, basis=Basis.DIMENSIONED if what == "height" else Basis.ASSUMED))
        if what != "height":
            s["asked"].append(Asked(NOT_PRINTED if what == "assumed" else what, (name,), f"{m:.3f} m is assumed, for {name}" if what == "assumed" else "2.4 or 2.6"))
    before, w = run(read()), run(reading(ground(**s)))
    held = w.both[0]
    for r in held.model.rooms.values():
        about = [x for x in held.doubts if x.kind in (*STEP, "level") and r.id in x.about]
        assert len(about) == (1 if r.height.basis in (Basis.ASSUMED, Basis.MISSING) else 0)
    was = {x.key: x.clear for x in before.lines}
    assert not [x.key for x in w.lines if x.clear and not was.get(x.key, False)]
    some = any(r.height.number for r in held.model.rooms.values())
    assert len(said(held, "level")) <= (not some)             # the storey's one question only where it has no height at all


# ---- the command ---------------------------------------------------------------------------------------------

def test_the_command_takes_the_file_and_refuses_another_houses(tmp_path: Path):
    house, setting, saved = drawn_house(tmp_path)
    (tmp_path / "run").mkdir()
    at = tmp_path / "run" / "heights.json"
    got = ground(rest=h(2.4), heights=[h(2.7, "Garage")])
    at.write_text(json.dumps(got))
    setting["heights"] = str(at)
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    out = json.loads((tmp_path / "out" / "list.json").read_text())
    line = {(x["storey"], x["item"], x["what"]): x for x in out["lines"]}
    assert out["missed_marks"] == [] and line[G, li.ROOM_WALLS, "Garage"]["quantity"] == pytest.approx(17.8 * 2.7)
    assert 'S-1, page 3 (read by code: dimensioned: "2700"; picked by id, the same in two looks)' in line[G, li.ROOM_WALLS, "Garage"]["sources"]
    assert {x["by"] for x in out["changes"]} == {"the other sheets, by eye or by the heights step"}
    for job, beside in (("another", None), (None, None), (None, "another")):
        at.write_text(json.dumps(got | {"job": job}))
        (at.with_name("config.json")).write_text(json.dumps({"job": beside}))
        with pytest.raises(SystemExit, match="its heights are of"):
            house.main(Path(saved("house.json", setting)), tmp_path / "out")
    at.write_text(json.dumps({k: v for k, v in got.items() if k != "job"}))
    at.with_name("config.json").write_text(json.dumps({"job": "drawn"}))          # a file saved before it named its house: the settings beside it do
    house.main(Path(saved("house.json", setting)), tmp_path / "out")


def test_the_counts_of_a_known_house_are_numbers_and_name_no_room(tmp_path: Path, capsys, monkeypatch):
    _, setting, saved = drawn_house(tmp_path)
    from proto.w1376 import count
    got = file((G, PLACES[G], {"heights": [h(2.4, "Kitchen", "Dining Room", "Utility")], **guess(2.4, "Garage")}), (F, PLACES[F], {"asked": [Asked(NOT_SURE, ("Landing",), "2.4 or 2.5")]}))
    setting["storeys"][0]["by_eye"] = [{"kind": "height", "of": "ceiling", "number": 2.7, "sheet": "S-9", "page": 1, "how": "a height by hand"}]
    path = saved("house.json", setting)
    monkeypatch.setattr("sys.argv", ["count.py", path, "--heights", saved("heights.json", got | {"job": "drawn"})])
    count.main()
    out = capsys.readouterr().out
    low, up = json.loads(out.removeprefix("drawn "))["storeys"]
    assert low["height"] == {"dimensioned": 2, "assumed": 1} and low["asked"] == {"height_none": 1}      # the height by hand is left out
    assert low["items"]["room walls"]["lines"] == 3 and low["items"]["room walls"]["question"] >= 1
    assert up["height"] == {"missing": 2} and up["asked"] == {"height_unsure": 1, "level": 1} and up["no height"]["walls"] and not up["no height"]["rooms in no question"] + up["no height"]["walls in no question"] and up["items"]["room walls"]["lines"] == 0
    assert not any(word in out for word in ("Kitchen", "Garage", "Landing", "S-1", G))
