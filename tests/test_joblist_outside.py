"""The area of the outside walls (W1.440; architecture/design/quantities.md, "The area of the outside walls"): each goes outside to where it really stops, and the rooms keep their
own ceilings. The house is drawn in `joblist_house.py`: 8.0 x 6.0 m inside walls 300 mm thick, so 8.6 x 6.6 m outside, 30.4 m round. Every sum by hand."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import by_eye as eye
from bim.joblist import held as hd
from bim.joblist import lines as li
from bim.joblist import needs
from tests import joblist_house as d
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import F, G, house, one, outside_wall_refused, random_storey
from tests.test_joblist_windows import SOUTH, found, opening
from tests.test_joblist_windows import hold as with_windows

SECTION, OTHER = Source("S-1", 3, "a section"), Source("S-2", 1, "a section")
ROUND = 30.4
UP, FREE = 17.7, 12.7                                         # metres round with the smaller first floor of `small_upper` over them, and without
E_DOOR = {"id": "K1", "wall": "E", "at": [8.15, 3.0], "hole": [1.0, 2.1], "mark": "X1"}


def level(m, source=SECTION, basis=Basis.DIMENSIONED):
    return eye.Level(m, source, basis)


def rise(m, basis=Basis.DIMENSIONED):
    return eye.Rise(m, SECTION, basis)


def top(m, basis=Basis.DIMENSIONED):
    return eye.Top(m, SECTION, basis)


def ceiling(m, *rooms):
    return eye.Height(m, SECTION, rooms)


def area(held, st=G):
    got = [x for x in li.lines(held) if (x.storey, x.item) == (st, li.OUTSIDE_AREA)]
    assert len(got) <= 1
    return got[0] if got else None


def m2(held, st=G):
    x = area(held, st)
    return x and round(x.quantity, 2)


def of(held, kind, st=G):
    return [x for x in held.doubts if (x.kind, x.storey) == (kind, st)]


def rest(held):
    """Every other line, whole: what is new here may move none of them."""
    return [(x.storey, x.item, x.room, x.what, round(x.quantity, 6), x.basis, x.elements, x.how, x.sources) for x in li.lines(held) if x.item != li.OUTSIDE_AREA]


def garage(held):
    return next(x for x in li.lines(held) if (x.storey, x.item) == (G, li.ROOM_WALLS) and "arage" in x.what)


def open_ring():
    """The ground floor with no east wall read: the outside walls do not all meet."""
    a = d.ground()
    del a["walls"]["E"], a["rooms"]["R3"]
    a["names_read"].pop()
    return a


def small_upper(east=0.25):
    """A first floor over the west part alone: 5.0 x 6.0 m inside, its east wall thinner. The ground floor runs on 3.0 m further east."""
    walls = {**d.ring(), "S": d.wall(((-0.3, -0.3), (5 + east, -0.3)), ((0, 0), (5, 0)), True), "E": d.wall(((5 + east, -0.3), (5 + east, 6.3)), ((5, 0), (5, 6)), True), "N": d.wall(((5 + east, 6.3), (-0.3, 6.3)), ((5, 6), (0, 6)), True)}
    room = d.room("RG1", ["Landing"], d.loop(((0, 0), "wall", "S", "b"), ((5, 0), "wall", "E", "b"), ((5, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b")), 30.0, "corridor")
    return d.storey(walls, {"R1": room}, [("Landing", (2.0, 3.0))])


# ---- two heights, two things ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("high", [3.2, 5.0])
def test_a_room_higher_than_its_storey_keeps_its_own_walls_and_the_outside_goes_by_the_floor_line(high):
    """The fault that stopped W1.435: the garage, 17.8 m round, with no storey over it."""
    held = house(u=small_upper(), seen_g=[rise(2.8), ceiling(2.4), ceiling(high, "Garage")], seen_f=[])
    assert garage(held).quantity == pytest.approx(17.8 * high, abs=0.002) and m2(held) == pytest.approx(UP * 2.8 + FREE * high, abs=0.006)
    assert rest(held) == rest(house(u=small_upper(), seen_g=[ceiling(2.4), ceiling(high, "Garage")], seen_f=[]))


@pytest.mark.parametrize("place", [{}, {"wall": "S", "at": [7.0, -0.15]}])
def test_a_tall_door_in_the_higher_stretch_keeps_its_size(place):
    """The south wall has both heights: 2.8 m under the storey above, 3.2 m beside the garage."""
    tall = d.doors(outside=[{**E_DOOR, "hole": [1.0, 3.0], **place}])
    held = house(doors=tall, u=small_upper(), seen_g=[rise(2.8), ceiling(2.4), ceiling(3.2, "Garage")], seen_f=[])
    door, = held.model.openings.values()
    assert door.height.number == 3.0 and not of(held, "outside_tall") and garage(held).quantity == pytest.approx(17.8 * 3.2 - 3.0, abs=0.002)


def test_the_same_door_under_the_storey_above_makes_that_wall_wait():
    tall = d.doors(outside=[{**E_DOOR, "hole": [1.0, 3.0], "wall": "S", "at": [2.5, -0.15]}])
    held = house(doors=tall, u=small_upper(), seen_g=[rise(2.8), ceiling(3.2)], seen_f=[])
    assert "3.000 m, in a wall 2.800 m high" in of(held, "outside_tall")[0].text and "not in it: 1 wall, 8.60 m" in area(held).how


@pytest.mark.parametrize("seed", range(12))
def test_no_other_line_moves_on_floors_drawn_at_random(seed):
    rnd = random.Random(seed)
    a, rooms, _ = random_storey(rnd)
    own = [ceiling(round(rnd.uniform(2.2, 4.5), 2), name) for _, name, *_ in rooms]
    def go(*more, up=()):
        return house(a, a, seen_g=[*own, *more], seen_f=[*own, *up])
    was = rest(go())
    for now in (go(rise(2.6)), go(level(0.0), up=[level(3.0)]), go(rise(2.6), up=[top(2.3)])):
        assert rest(now) == was and area(now)


# ---- how high: one test a row of the table --------------------------------------------------------------------------

def test_a_printed_height_from_floor_line_to_floor_line():
    held = house(seen_g=[rise(2.9), ceiling(2.4)], seen_f=[])
    x = area(held)
    assert m2(held) == pytest.approx(ROUND * 2.9, abs=0.006) and x.basis is Basis.BY_EYE and not x.clear and not of(held, "outside_top") and SECTION in x.sources
    assert "30.40 m x 2.900 m high, to the floor line above" in x.how and "at least" not in x.how


def test_two_levels_of_one_sheet_and_never_of_two():
    assert m2(house(seen_g=[level(0.15), ceiling(2.4)], seen_f=[level(3.0)])) == pytest.approx(ROUND * 2.85, abs=0.006)
    held = house(seen_g=[level(0.15), ceiling(2.4)], seen_f=[level(3.0, OTHER)])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and "The floor line above them was not read" in of(held, "outside_top")[0].text


@pytest.mark.parametrize("high", [1.9, 6.1])
def test_a_height_that_no_storey_has_is_not_used_and_said(high):
    held = house(seen_g=[rise(high), ceiling(2.4)], seen_f=[])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and any("is not used: a storey is" in x.text for x in held.doubts)


@pytest.mark.parametrize("seen", [[rise(2.9, Basis.BY_EYE)], [level(0.0, basis=Basis.BY_EYE)], [top(2.9, Basis.BY_EYE)]])
def test_a_height_read_by_eye_is_not_used_yet_and_the_question_says_so(seen):
    held = house(seen_g=[*seen, ceiling(2.4)], seen_f=[level(2.9, basis=Basis.BY_EYE)])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and "one read by eye is not used yet" in of(held, "outside_top")[0].text


def test_an_eaves_height_read_by_eye_is_not_used_either():
    held = one(seen=[top(3.1, Basis.BY_EYE), ceiling(2.4)])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and "one read by eye is not used yet" in of(held, "outside_top")[0].text


def test_the_top_storey_goes_to_its_eaves_or_coping():
    held = house(seen_g=[rise(2.9)], seen_f=[top(3.1), ceiling(2.4)])
    assert m2(held, F) == pytest.approx(ROUND * 3.1, abs=0.006) and "3.100 m high, to where it stops at the top, as printed" in area(held, F).how and not of(held, "outside_top", F)


def test_with_nothing_known_the_ceiling_is_at_least_and_asked_once():
    held = one(seen=[ceiling(2.4)])
    x, (asked,) = area(held), of(held, "outside_top")
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and x.basis is Basis.ASSUMED and asked in x.doubts and not x.clear
    assert "30.40 m x at least 2.400 m high, to the ceiling beside it, as at least that high" in x.how and "About 29.2 m" in asked.text and "no eaves or coping was read" in asked.text


def test_a_floor_to_floor_height_on_the_top_storey_is_used_for_nothing():
    held = one(seen=[rise(2.9), ceiling(2.4)])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and of(held, "outside_top")


@pytest.mark.parametrize(("own", "goes"), [([], 2.4), ([top(3.3)], 3.3)])
def test_a_stretch_with_no_storey_over_it_goes_by_itself(own, goes):
    held = house(u=small_upper(), seen_g=[rise(2.8), ceiling(2.4), *own], seen_f=[])
    how = area(held).how
    assert m2(held) == pytest.approx(UP * 2.8 + FREE * goes, abs=0.006)
    assert "17.70 m x 2.800 m high, to the floor line above" in how and f"12.70 m x {'' if own else 'at least '}{goes:.3f} m high" in how
    assert bool(of(held, "outside_top")) == (not own) and (own or "About 12.1 m" in of(held, "outside_top")[0].text)


def test_an_eaves_height_says_nothing_of_the_walls_a_storey_stands_over():
    held = house(u=small_upper(), seen_g=[top(3.3), ceiling(2.4)], seen_f=[])
    assert m2(held) == pytest.approx(UP * 2.4 + FREE * 3.3, abs=0.006) and "About 17.1 m" in of(held, "outside_top")[0].text


def test_a_storey_above_that_fits_in_two_places_leaves_every_wall_at_least():
    held = house(u=small_upper(0.3), seen_g=[rise(2.8), top(3.3), ceiling(2.4)], seen_f=[])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and "We could not lay the storey above over this one" in of(held, "outside_top")[0].text


def test_a_storey_above_drawn_elsewhere_on_the_sheet_is_the_same():
    here, far = (house(u=u, seen_g=[rise(2.8), ceiling(2.4)], seen_f=[]) for u in (small_upper(), d.moved(small_upper(), 20.0)))
    assert m2(here) == m2(far)


def test_a_wall_with_no_height_waits_and_is_said_in_metres():
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "sloping or stepped"
    held = one(a, seen=[ceiling(2.4, "Kitchen", "Dining Room", "Hall")])
    x = area(held)
    assert of(held, "outside_wait") and "not in it: 1 wall, 6.60 m, no height is known" in x.how and of(held, "outside_wait")[0] in x.doubts


@pytest.mark.parametrize("no_room", [{"ceiling": "none"}, {"outline_m2": 0.04}])
def test_a_wall_beside_no_listed_room_goes_by_the_highest_ceiling_of_the_storey(no_room):
    a = d.ground()
    a["rooms"]["R3"] |= no_room
    held = one(a, seen=[ceiling(2.4, "Kitchen", "Utility")])
    assert m2(held) == pytest.approx(ROUND * 2.4, abs=0.006) and not of(held, "outside_wait")


def test_with_no_height_at_all_there_is_no_line_and_no_new_question():
    held = one()
    assert area(held) is None and not {x.kind for x in held.doubts} & {"outside_top", "outside_wait", "outside_tall"}
    assert "Outside walls, area (brick, block, cladding)" in {x.name for x in needs.not_measured(li.lines(held), [G])}


@pytest.mark.parametrize("look", ["door", "window"])
def test_an_opening_taller_than_the_height_makes_its_wall_alone_wait(look):
    seen = [ceiling(2.4)]
    held = (one(doors=d.doors(outside=[{**E_DOOR, "hole": [1.0, 2.7]}]), seen=seen) if look == "door" else with_windows(found(opening(1, SOUTH, 6.5, (1.0, 2.7), mark="X1")), seen=seen))
    x, (asked,), waits = area(held), of(held, "outside_tall"), 6.6 if look == "door" else 8.6
    assert m2(held) == pytest.approx((ROUND - waits) * 2.4, abs=0.006) and f"not in it: 1 wall, {waits:.2f} m, a door or a window in it is taller" in x.how
    assert f"{look} X1, 2.700 m, in a wall 2.400 m high" in asked.text and asked in x.doubts


def test_a_ring_that_does_not_close_goes_along_the_middle_with_its_two_heights():
    held = house(open_ring(), small_upper(), seen_g=[rise(2.8), ceiling(2.4)], seen_f=[])
    x = area(held)
    assert "as they do not all meet" in x.how and of(held, "no_ring")[0] in x.doubts and "at least 2.400 m high" in x.how and " x 2.800 m high" in x.how


def test_a_drop_seen_in_the_ceiling_a_wall_is_taken_to_is_in_doubt_here_too():
    looked = replace(ceiling(2.4, "Garage"), printed=("Garage",))
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "sloping or stepped"
    least, line = (one(a, seen=[looked, ceiling(2.4, "Kitchen", "Utility"), *more]) for more in ([], [top(3.0)]))
    drop, = of(least, "drop")
    assert drop in area(least).doubts and "drop" not in {x.kind for x in area(line).doubts}


def test_a_wall_that_is_not_held_is_in_doubt_on_this_line_too():
    held = one(outside_wall_refused(), seen=[ceiling(2.4)])
    assert of(held, "outside_wall_lost")[0] in area(held).doubts


# ---- answers -------------------------------------------------------------------------------------------------------

def test_as_high_as_we_took_them_settles_it_and_the_height_is_still_read_by_eye():
    w = run(read(seen=[ceiling(2.4)]))
    asked, = [q for q in w.open if q.id == "outside_top"]
    x = next(x for x in run(read(seen=[ceiling(2.4)]), said={asked.spots[0].place: "so"}).lines if x.item == li.OUTSIDE_AREA)
    assert x.basis is Basis.BY_EYE and all(y.settled for y in x.doubts if y.kind == asked.id) and x.quantity == pytest.approx(ROUND * 2.4, abs=0.002)


def test_a_door_an_answer_takes_out_no_longer_makes_its_wall_wait():
    r = [hd.Reading(G, d.ground(), d.doors(outside=[{**E_DOOR, "hole": [1.0, 2.7]}]), 50, "P-1", seen=(ceiling(2.4),))]
    held, out = hd.hold(r), hd.hold(r, without=[(G, "tag X1")])
    assert m2(held) == pytest.approx(ROUND * 2.4 - 6.6 * 2.4, abs=0.006) and m2(out) == pytest.approx(ROUND * 2.4, abs=0.006) and not of(out, "outside_tall")


def test_the_house_file_says_which_levels_code_read():
    pytest.importorskip("pymupdf")
    from proto.w1272 import house as command
    item = {"kind": "floor to floor", "number": 2.9, "sheet": "S-1", "page": 3, "how": "FFL to FFL"}
    code, person, other = (command._eye({**item, **more}) for more in ({"basis": "dimensioned"}, {}, {"basis": "assumed"}))
    assert [eye.printed(x) for x in (code, person, other)] == [True, False, False] and code.basis is Basis.DIMENSIONED
    assert [str(x.source).count("read by eye") for x in (code, person, other)] == [0, 1, 1]
