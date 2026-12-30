"""The area of the outside walls on the list (W1.363; architecture/design/quantities.md, "The area of the outside walls"). The house is drawn in
`joblist_house.py`: 8.0 x 6.0 m inside walls 300 mm thick, so 8.6 x 6.6 m outside, 30.4 m round. Every sum by hand."""
from __future__ import annotations

import random
from collections import Counter

import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as hd
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from proto.w1435 import meets
from tests import joblist_house as d
from tests import test_joblist_roof_space as roof
from tests import test_outer_face as face
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import F, G, house, one, outside_wall_refused, random_storey
from tests.test_joblist_windows import NORTH, SOUTH, found, opening
from tests.test_joblist_windows import hold as with_windows

SECTION, OTHER = Source("S-1", 3, "read by eye: levels"), Source("S-2", 1, "read by eye: levels")
OUTSIDE = (li.OUTSIDE_GROSS, li.OUTSIDE_NET)
E_DOOR = {"id": "K1", "wall": "E", "at": [8.15, 3.0], "hole": [1.0, 2.1], "mark": "X1"}
ROUND = 30.4


def level(m, source=SECTION):
    return eye.Level(m, source)


def ceiling(m, *rooms):
    return eye.Height(m, SECTION, rooms)


def area(held, st=G):
    return {x.item: x for x in li.lines(held) if x.item in OUTSIDE and x.storey == st}


def m2(held, st=G):
    return {i: round(x.quantity, 3) for i, x in area(held, st).items()}


def both(x, less=0.0):
    return {li.OUTSIDE_GROSS: pytest.approx(x, abs=0.002), li.OUTSIDE_NET: pytest.approx(x - less, abs=0.002)}


def of(held, kind, st=G):
    return [x for x in held.doubts if (x.kind, x.storey) == (kind, st)]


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


# ---- which height -------------------------------------------------------------------------------------------

def test_two_storeys_the_lower_goes_to_the_floor_above_and_the_top_one_to_its_ceiling():
    held = house(seen_g=[level(0.0), ceiling(2.4)], seen_f=[level(2.8), ceiling(2.5)])
    assert m2(held) == both(ROUND * 2.8) and m2(held, F) == both(ROUND * 2.5)
    assert not of(held, "outside_top") and len(of(held, "outside_top", F)) == 1
    low, top = area(held)[li.OUTSIDE_GROSS], area(held, F)[li.OUTSIDE_GROSS]
    assert low.basis is Basis.BY_EYE and low.questions == () and "30.40 m x 2.800 m high, from floor to floor" in low.how and SECTION in low.sources
    assert top.basis is Basis.ASSUMED and "the plate" not in top.how and "30.40 m x 2.500 m high, from floor to ceiling" in top.how and any("parapet" in q for q in top.questions)


def test_a_printed_height_from_floor_to_floor_does_with_no_levels():
    assert m2(house(seen_g=[eye.Rise(2.9, SECTION), level(0.0)], seen_f=[level(2.8)])) == both(ROUND * 2.9)


def test_levels_of_two_sheets_are_never_subtracted():
    held = house(seen_g=[level(0.0), ceiling(2.4)], seen_f=[level(2.8, OTHER)])
    assert m2(held) == both(ROUND * 2.4) and of(held, "outside_top")


@pytest.mark.parametrize("up", [1.9, 6.1])
def test_a_height_from_floor_to_floor_that_cannot_be_one_is_not_used_and_said(up):
    held = house(seen_g=[level(0.0)], seen_f=[level(up)])
    assert m2(held) == {} and any("is not used" in x.text for x in of(held, "no_effect"))


def test_the_walls_own_top_wins_and_nothing_is_asked():
    held = one(seen=[eye.Top(3.1, SECTION), ceiling(2.4)])
    assert m2(held) == both(ROUND * 3.1) and not of(held, "outside_top") and area(held)[li.OUTSIDE_GROSS].basis is Basis.BY_EYE


def test_beside_rooms_of_two_heights_a_wall_goes_to_the_higher():
    held = one(seen=[ceiling(2.7, "Garage"), ceiling(2.4)])                       # the west wall alone has no garage behind it
    assert m2(held) == both((8.6 + 6.6 + 8.6) * 2.7 + 6.6 * 2.4)


def test_a_ceiling_that_slopes_gives_no_height():
    held = one(seen=[ceiling(2.4), eye.Ceiling(("Garage",), "sloping or stepped", SECTION)])
    assert m2(held)[li.OUTSIDE_GROSS] == pytest.approx((8.6 + 6.6 + 8.6) * 2.4, abs=0.002)      # the east wall has the garage alone
    assert of(held, "outside_wait") and "not in it: 1 wall, 6.60 m" in area(held)[li.OUTSIDE_GROSS].how


def test_with_no_height_there_is_no_line_and_no_new_question():
    held = house()
    assert m2(held) == {} and not {x.kind for x in held.doubts} & {"outside_top", "outside_wait", "outside_windows"}
    assert any(x.name.startswith("Outside walls, area") and x.storey is None for x in needs.not_measured(li.lines(held), (G, F)))


# The first floor stands over x = -0.3 to 5.25. On the outer face 3.05 m of the south wall, 3.05 m of the north one and all 6.6 m of the east one have nothing over them: 12.7 m of 30.4.

def test_a_stretch_with_no_storey_over_it_goes_to_the_ceiling_and_the_rest_to_the_floor_above():
    held = house(doors=d.doors(outside=[E_DOOR]), u=small_upper(), seen_g=[level(0.0), ceiling(2.4)], seen_f=[level(2.8)])
    assert m2(held) == both(17.7 * 2.8 + 12.7 * 2.4, 2.1) and area(held)[li.OUTSIDE_GROSS].basis is Basis.ASSUMED
    assert "17.70 m x 2.800 m high, from floor to floor, read by eye and 12.70 m x 2.400 m high, from floor to ceiling" in area(held)[li.OUTSIDE_GROSS].how
    asked, = of(held, "outside_top")
    assert "No storey stands over them" in asked.text and {held.ids[G, i] for i in "SEN"} == set(asked.about)


def test_that_stretch_waits_where_no_ceiling_is_read():
    held = house(u=small_upper(), seen_g=[level(0.0)], seen_f=[level(2.8)])
    x = area(held)[li.OUTSIDE_GROSS]
    assert x.quantity == pytest.approx(6.6 * 2.8, abs=0.002) and "not in it: 3 walls, 23.80 m" in x.how and of(held, "outside_wait") and x.basis is Basis.ASSUMED


def test_on_an_open_ring_a_stretch_with_no_storey_over_it_goes_to_the_ceiling_too():
    # along the middle, 5.4 and 2.9 m of the south wall, the same of the north one; the west one 6.3 m
    held = house(open_ring(), small_upper(), seen_g=[level(0.0), ceiling(2.4)], seen_f=[level(2.8)])
    assert not held.model.is_closed(G) and m2(held) == both(17.1 * 2.8 + 5.8 * 2.4)
    assert "17.10 m x 2.800 m" in area(held)[li.OUTSIDE_GROSS].how and "5.80 m x 2.400 m" in area(held)[li.OUTSIDE_GROSS].how


def test_a_storey_above_that_fits_in_two_places_leaves_every_wall_at_its_ceiling():
    held = house(u=small_upper(0.3), seen_g=[level(0.0), ceiling(2.4)], seen_f=[level(2.8)])
    asked, = of(held, "outside_top")
    assert m2(held) == both(ROUND * 2.4) and "could not lay the storey above" in asked.text and len(asked.about) == 4


def test_a_storey_above_drawn_elsewhere_on_the_sheet_is_the_same():
    here, far = (house(u=u, seen_g=[level(0.0), ceiling(2.4)], seen_f=[level(2.8)]) for u in (small_upper(), d.moved(small_upper(), 20.0)))
    assert m2(here) == m2(far)


# ---- openings -----------------------------------------------------------------------------------------------

def test_an_outside_door_comes_off_the_net_and_not_the_gross():
    held = house(doors=d.doors(outside=[E_DOOR]), seen_g=[level(0.0)], seen_f=[level(2.8)])
    assert m2(held) == both(ROUND * 2.8, 2.1) and "less 2.10 m2 for 1 opening" in area(held)[li.OUTSIDE_NET].how


def test_an_opening_with_no_height_holds_the_net_back_and_is_named():
    door = d.door(7, "E", (8.15, 3.0), hole_h=[None, "missing"], leaf_h=None, leaf_w=None)
    held = house(doors=d.doors(door), seen_g=[level(0.0)], seen_f=[level(2.8)])
    assert m2(held) == {li.OUTSIDE_GROSS: pytest.approx(ROUND * 2.8, abs=0.002)}
    assert "waits for the size of 1 opening: D7" in area(held)[li.OUTSIDE_GROSS].how
    assert any(x.storey == G and "D7" in x.why for x in needs.left_out(held))


def test_a_door_taller_than_the_height_we_have_keeps_its_size_and_its_wall_waits():
    held = one(doors=d.doors(outside=[E_DOOR]), seen=[ceiling(2.0)])
    got = area(held)
    assert got[li.OUTSIDE_GROSS].quantity == pytest.approx((8.6 + 6.6 + 8.6) * 2.0, abs=0.002) and got[li.OUTSIDE_GROSS].basis is Basis.ASSUMED
    assert [x.what for x in li.lines(held) if x.item == li.OUTSIDE_DOOR] == [x.what for x in li.lines(one(doors=d.doors(outside=[E_DOOR]))) if x.item == li.OUTSIDE_DOOR]


TALL = "window W1, 3.000 m, in a wall 2.400 m high"


def test_a_window_taller_than_the_height_we_have_keeps_its_size_and_its_wall_alone_waits():
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1"), opening(2, NORTH, 6.5, mark="W2")), seen=[ceiling(2.4)])
    assert m2(held) == both((8.6 + 6.6 + 6.6) * 2.4, less=1.44)                               # north, west, east; W2 off the net
    assert "not in it: 1 wall, 8.60 m" in area(held)[li.OUTSIDE_GROSS].how
    asked, = of(held, "outside_tall")
    assert TALL in asked.text and "W2" not in asked.text and qs.is_asked(asked)
    on = {(x.item, x.what) for x in li.lines(held) if asked in (*x.doubts, *x.own)}
    assert {(i, "all") for i in OUTSIDE} < on and {what for i, what in on if i == li.ROOM_WALLS} == {"Garage", li.TOTAL} and li.WINDOW not in {i for i, _ in on}
    walls = next(x for x in li.lines(held) if (x.item, x.what) == (li.ROOM_WALLS, "Garage"))
    assert walls.quantity == pytest.approx(42.72 - 2.4 - 1.44)                                # up to the ceiling only
    assert not any(x.kind in ("window", "no_height") for x in held.doubts)


def test_doors_and_windows_that_are_too_tall_are_one_question_a_storey():
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1")), d.doors(outside=[{**E_DOOR, "hole": [1.0, 2.6]}]), seen=[ceiling(2.4)])
    asked, = of(held, "outside_tall")
    assert TALL in asked.text and "door X1, 2.600 m, in a wall 2.400 m high" in asked.text and m2(held) == both((8.6 + 6.6) * 2.4)


def test_a_tag_at_no_one_place_makes_the_wall_it_is_held_in_wait_and_no_other():
    loose = {"mark": "X9", "hole": [1.0, 2.6], "at": [8.4, 3.0], "print": [8.4, 3.0]}
    held = one(doors=d.doors(loose=[loose]), seen=[ceiling(2.4)])
    assert m2(held)[li.OUTSIDE_GROSS] == pytest.approx((ROUND - 6.6) * 2.4, abs=0.002) and "door X9" in of(held, "outside_tall")[0].text
    far = one(doors=d.doors(loose=[{**loose, "at": [15.0, 3.0]}]), seen=[ceiling(2.4)])
    assert m2(far)[li.OUTSIDE_GROSS] == pytest.approx(ROUND * 2.4) and not of(far, "outside_tall")


def test_a_window_goes_by_the_wall_that_stands_at_its_place_whatever_the_look_called_it():
    called = {**opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1"), "wall": "N"}
    held = with_windows(found(called), seen=[ceiling(2.4)])
    assert "not in it: 1 wall, 8.60 m" in area(held)[li.OUTSIDE_GROSS].how and held.model.walls[held.ids[G, "S"]].height.number is None


def test_a_storey_whose_every_outside_wall_waits_for_an_opening_says_why_and_still_asks():
    held = with_windows(found(*(opening(n, (w, at[1]), at[0], (1.0, 3.0), mark=f"W{n}") for n, (w, at) in enumerate({"S": (6.5, -0.15), "N": (6.5, 6.15), "E": (8.15, 3.0), "W": (-0.15, 3.0)}.items(), 1))), seen=[ceiling(2.4)])
    assert m2(held) == {} and len(of(held, "outside_tall")) == 1
    assert any("a door or a window in them is taller" in x.why for x in needs.not_measured(li.lines(held), [G]))


def test_only_a_storey_nobody_looked_at_says_that_windows_were_not_looked_for():
    looked = with_windows(found(opening(1, SOUTH, 6.5, mark="W1")), seen=[ceiling(2.4)])
    assert of(one(seen=[ceiling(2.4)]), "outside_windows") and not of(looked, "outside_windows")
    assert m2(looked) == both(ROUND * 2.4, less=1.44) and not area(looked)[li.OUTSIDE_NET].clear


@pytest.mark.parametrize(("look", "kind"), [
    (found(opening(1, SOUTH, 6.5, mark="W1", why=["two sizes are printed for it"])), "window"),
    (found(not_held=[{"id": "O7", "what": "window", "wall": "S", "at": [6.5, -0.15], "drawn_m": 1.0, "mark": "W7", "why": ["its ends were not found"], "message": "no width"}]), "window_lost"),
    (found(not_held=[{"id": "O7", "what": "curtain wall", "wall": "S", "at": [6.5, -0.15], "drawn_m": 1.0, "mark": "W7", "why": ["is it glazing?"], "message": "no width"}]), "opening_lost"),
    (found(asked=["the plan prints no tag for any window or outside door"]), "windows_asked"), (found(asked=["a code nobody can name"]), "openings_asked")])
def test_what_is_asked_about_a_window_is_said_on_the_net_area_and_not_on_the_gross(look, kind):
    held = with_windows(look, seen=[ceiling(2.4)])
    doubt, = of(held, kind)
    assert doubt in area(held)[li.OUTSIDE_NET].doubts and doubt not in area(held)[li.OUTSIDE_GROSS].doubts


def test_a_window_with_no_height_holds_the_net_line_back_by_its_tag():
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.2, None), mark="W1")), seen=[ceiling(2.4)])
    assert set(m2(held)) == {li.OUTSIDE_GROSS} and "waits for the size of 1 opening: W1" in area(held)[li.OUTSIDE_GROSS].how


def test_two_windows_one_above_the_other_with_no_sill_come_off_once_and_the_second_is_asked_about():
    """The BIM model cannot tell them apart with no sill: one is held, the other is a question by its tag, on the net area too."""
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.2, 0.6), mark="W1"), opening(2, SOUTH, 6.5, (1.2, 0.6), mark="W2")), seen=[ceiling(2.4)])
    assert m2(held) == both(ROUND * 2.4, less=0.72) and [o.mark for o in held.model.openings.values()] == ["W1"]
    lost, = of(held, "window_lost")
    assert "W2" in f"{lost.who} {lost.text}" and qs.is_asked(lost) and lost in area(held)[li.OUTSIDE_NET].doubts
    assert not area(held)[li.OUTSIDE_NET].clear


def test_a_window_with_no_sill_and_a_height_above_its_wall_is_never_cut_down_to_the_wall():
    """The rule of the tall opening wins over the sill nobody needs: the wall waits, and nothing is taken off up to its head."""
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1")), seen=[ceiling(2.4)])
    window, = held.model.openings.values()
    assert window.sill.number is None and window.sill.question and window.height.number == 3.0 and held.model.walls[window.wall].height.number is None
    assert m2(held) == both((8.6 + 6.6 + 6.6) * 2.4) and len(of(held, "outside_tall")) == 1


def test_the_net_is_never_clear_while_nobody_says_all_windows_were_read():
    for held in (one(seen=[eye.Top(3.0, SECTION)]), house(seen_g=[level(0.0)], seen_f=[level(2.8)])):
        assert not any(x.clear for x in area(held).values()) and area(held)[li.OUTSIDE_NET].basis is Basis.ASSUMED
        assert of(held, "outside_windows") and of(held, "outside_windows")[0] not in area(held)[li.OUTSIDE_GROSS].doubts


# ---- an open ring, a gable ----------------------------------------------------------------------------------

def test_a_door_an_answer_takes_out_no_longer_makes_its_wall_wait():
    doors = d.doors(outside=[{**E_DOOR, "hole": [1.0, 2.6], "by_schedule": ["the schedule prints two sizes for it"]}])
    r = read(doors=doors, seen=[ceiling(2.4)])
    w = run(r)
    asked = next(s.place for q in w.questions for s in q.spots if q.id == "door")
    assert of(w.both[0], "outside_wait") and m2(w.both[0])[li.OUTSIDE_GROSS] == pytest.approx((ROUND - 6.6) * 2.4, abs=0.002)
    now = run(r, said={asked: "no"}).both[0]
    assert not of(now, "outside_wait") and m2(now) == both(ROUND * 2.4)


@pytest.mark.parametrize(("garage", "reached"), [(2.4, True), (2.3, False)])
def test_a_printed_height_against_a_drop_seen_reaches_the_outside_walls_that_go_by_it(garage, reached):
    """W1.366: the garage's ceiling is not flat, and one height is printed for it. North and south go by the higher of the rooms beside them, east by the garage alone."""
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "sloping or stepped"
    held = one(a, None, [eye.Height(garage, SECTION, ("Garage",), printed=("Garage",)), ceiling(2.4, "Kitchen")])
    drop, = of(held, "drop")
    ids = {w: held.ids[G, w] for w in "SEN"}
    assert {w for w, i in ids.items() if i in drop.about} == ({"S", "E", "N"} if reached else {"E"})
    assert all(drop.text in x.questions for x in area(held).values())


def test_a_ring_that_does_not_close_adds_the_lengths_as_read():
    held = one(open_ring(), seen=[ceiling(2.4)])
    x, length = area(held)[li.OUTSIDE_GROSS], next(y for y in li.lines(held) if y.item == li.OUTSIDE_WALL)
    assert not held.model.is_closed(G) and x.quantity == pytest.approx(length.quantity * 2.4) == pytest.approx((8.3 + 8.3 + 6.3) * 2.4)
    assert x.basis is Basis.ASSUMED and {y.kind for y in x.doubts} >= {"no_ring", "outside_top"} and "do not all meet: 22.90 m x 2.400 m high" in x.how


def test_a_gable_is_left_out_by_name():
    walls = face.ring(face.BOX, height=face.dim(2.7))
    walls[1] = face.wall(face.BOX[1], face.BOX[2], height=face.dim(5.0), spans="gable")
    held = hd.Held(model=face.model_of(*walls))
    got = {x.item: x for x in li.lines(held) if x.item in OUTSIDE}
    assert got[li.OUTSIDE_GROSS].quantity == pytest.approx((10 + 10 + 8) * 2.7) == got[li.OUTSIDE_NET].quantity
    assert all("not in it: 1 wall, 8.00 m, a gable" in x.how for x in got.values())


def test_each_line_says_that_no_gable_is_in_it():
    assert all("no gable above that height is in it" in x.how for x in area(one(seen=[ceiling(2.4)])).values())


# ---- nothing else moves ------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(10))
def test_on_floors_drawn_at_random_levels_add_the_two_lines_and_move_no_other(seed):
    a, *_ = random_storey(random.Random(seed))
    was, held = li.lines(house(a, a)), house(a, a, seen_g=[level(0.0)], seen_f=[level(3.0)])
    now = li.lines(held)
    assert [x for x in now if x.item not in OUTSIDE] == was
    assert area(held)[li.OUTSIDE_GROSS].quantity == pytest.approx(next(x.quantity for x in was if (x.storey, x.item) == (G, li.ROUND)) * 3.0)


def test_an_inside_door_or_a_lost_one_says_nothing_of_the_outside_walls():
    a = one(doors=d.doors(d.door(1, "P", (5.05, 3.0), kind="opening", leaf="not said", leaf_w=None, leaf_h=None, doubts=["the wall is drawn right through"]), d.door(2, "Z", (5.05, 1.0))), seen=[eye.Top(3.0, SECTION)])
    assert {x.kind for y in area(a).values() for x in y.doubts} == {"outside_windows"}


def test_as_high_as_we_took_it_settles_the_question_and_the_height_is_still_read_by_eye():
    w = run(read(seen=[ceiling(2.4)]))
    asked, = [q for q in w.open if q.id == "outside_top"]
    now = run(read(seen=[ceiling(2.4)]), said={asked.spots[0].place: "so"})
    x = next(x for x in now.lines if x.item == li.OUTSIDE_GROSS and x.storey == G)
    assert x.basis is Basis.BY_EYE and x.questions == () and x.quantity == pytest.approx(ROUND * 2.4, abs=0.002)


def test_a_wall_an_answer_takes_off_an_open_ring_takes_its_area_along():
    r = read(open_ring(), seen=[ceiling(2.4)])
    first = run(r)
    walls = next(x for x in first.lines if x.item == li.OUTSIDE_WALL).elements
    own = tuple(first.names[0][i][1] for i in walls)
    seen = [an.Seen(G, "Which wall counts?", (li.OUTSIDE_WALL,), own, (qs.Choice("a", "The first", qs.LESS, less=own[:1]), qs.Choice("b", "The others", qs.LESS, less=own[1:])))]
    was = run(r, seen=seen)
    now = run(r, seen=seen, said={seen[0].place: "a"})
    lost = was.both[0].model.walls[walls[0]].length * 2.4
    for item in OUTSIDE:
        a, b = (next(x for x in w.lines if x.item == item) for w in (was, now))
        assert b.quantity == pytest.approx(a.quantity - lost) and walls[0] in a.elements and walls[0] not in b.elements


def test_a_wall_or_a_door_held_as_assumed_keeps_its_area_assumed_whatever_is_said_of_the_height():
    """The question on it stands on the line; and with every doubt answered, the number itself is still no better than that wall or that door."""
    def bases(held):
        held.doubts.clear()
        return [area(held)[i].basis for i in OUTSIDE]
    cause, walls = "a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", d.ground()["walls"]
    walls["E"] |= {"basis": "assumed", "question": "Q1"}
    through = {**d.ground(), "walls": walls, "questions": [{"id": "Q1", "cause": cause, "elements": ["E"]}]}
    held = one(through, seen=[ceiling(2.4)])
    assert all(any(cause in q.lower() for q in x.questions) for x in area(held).values())
    assert bases(held) == [Basis.ASSUMED] * 2
    assert bases(one(seen=[ceiling(2.4)])) == [Basis.BY_EYE] * 2
    assert bases(one(doors=d.doors(d.door(7, "E", (8.15, 3.0))), seen=[ceiling(2.4)])) == [Basis.BY_EYE] * 2
    assert bases(one(doors=d.doors(d.door(7, "E", (8.15, 3.0), hole_w=[1.0, "assumed"])), seen=[ceiling(2.4)])) == [Basis.BY_EYE, Basis.ASSUMED]


def test_an_outside_wall_with_no_room_beside_it_goes_to_the_highest_ceiling_of_the_storey():
    a = d.ground()
    del a["rooms"]["R3"]                                      # the garage: along the east wall
    a["names_read"].pop()
    held = one(a, seen=[ceiling(2.4)])
    beside = {e.id for x in held.model.rooms.values() for loop in x.loops for e in loop}
    alone = [w for w in held.model.walls.values() if w.external and w.id not in beside]
    assert all(w.height.number == 2.4 and w.height.basis is Basis.ASSUMED for w in held.model.walls.values() if w.external) and alone


def test_the_command_reads_the_three_shapes():
    pytest.importorskip("pymupdf")
    from proto.w1272 import house as command
    on = {"number": 2.9, "sheet": "S-1", "page": 3, "how": "levels"}
    assert [command._eye({**on, **x}) for x in ({"kind": "level"}, {"kind": "floor to floor"}, {"kind": "height", "of": "outside walls"})] == [
        level(2.9), eye.Rise(2.9, SECTION), eye.Top(2.9, SECTION)]


def test_a_height_from_floor_to_floor_on_the_top_storey_changes_nothing_and_does_not_stop_the_run():
    def top(*seen):
        return hd.hold([hd.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=(eye.Height(2.4, SECTION), *seen))])
    bare, up = top(), top(eye.Rise(2.7, SECTION))
    assert [(x.key, x.quantity) for x in li.lines(up)] == [(x.key, x.quantity) for x in li.lines(bare)]
    assert "No storey stands over them" in next(x.text for x in up.doubts if x.kind == "outside_top")


def test_a_floor_that_may_stand_in_the_roof_has_its_outside_areas_in_doubt_and_no_number_moves():
    """W1.400 asks about the walls of such a floor; an area that may be no outside wall is in doubt with the length."""
    seen = [ceiling(2.4)]
    held = roof.h.hold(roof.readings(roof.floor(1.5, 1.5, 6.5, 4.5), seen=seen))
    doubt, = of(held, roof.KIND, F)
    lines = [x for x in li.lines(held) if x.storey == F and x.item in OUTSIDE]
    assert {x.item for x in lines} == set(OUTSIDE) and all(doubt in x.doubts and not x.clear for x in lines)
    assert [x.quantity for x in lines if x.item == li.OUTSIDE_GROSS] == [pytest.approx(2 * (5.6 + 3.6) * 2.4)]
    assert not any(doubt in x.doubts for x in li.lines(held) if x.storey == G)


# ---- every way an opening meets its outside wall: the table in quantities.md (W1.435) ------------------------------

LEFT = "outside_left_in"
SEEN = [ceiling(2.4)]
GARAGE = {"what": "garage door", "mark": "GD1"}


def two_heights(*openings, doors=None):
    """The first floor stands over the west part only: the south wall is 2.8 m high there, and 2.4 m where nothing stands over it."""
    return hd.hold([hd.Reading(G, d.ground(), doors or d.doors(), 50, "P-1", seen=(ceiling(2.4), eye.Rise(2.8, SECTION)), openings=found(*openings)),
                    hd.Reading(F, small_upper(), d.doors(), 50, "P-1", seen=(ceiling(2.4),))])


@pytest.mark.parametrize(("x", "height", "less"), [
    (2.0, 2.6, 2.6), (2.0, 2.0, 2.0), (6.5, 2.0, 2.0),        # it fits the stretch it stands in
    (6.5, 2.6, None), (4.9, 2.6, None), (2.0, 3.0, None)])    # under the lower part; over the edge; higher than both
def test_row_6_an_opening_goes_by_the_height_of_the_stretch_it_stands_in(x, height, less):
    whole = m2(two_heights())[li.OUTSIDE_GROSS]
    held = two_heights(opening(1, SOUTH, x, (1.0, height), mark="W1"))
    door = two_heights(doors=d.doors(outside=[{**E_DOOR, "wall": "S", "at": [x, -0.15], "hole": [1.0, height]}]))
    for got in (held, door):
        if less:
            assert m2(got) == {li.OUTSIDE_GROSS: pytest.approx(whole), li.OUTSIDE_NET: pytest.approx(whole - less, abs=0.002)} and not of(got, "outside_tall")
        else:
            wall = f"{2.8 if height == 3.0 else 2.4:.3f} m high"
            assert "not in it: 1 wall, 8.60 m" in area(got)[li.OUTSIDE_GROSS].how and wall in of(got, "outside_tall")[0].text


def test_row_5_the_line_of_a_wall_that_waits_for_an_opening_says_so():
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1")), seen=SEEN)
    how = area(held)[li.OUTSIDE_GROSS].how
    assert "8.60 m, a door or a window in it is taller than the height read" in how and "is not read" not in how


def test_row_3_a_door_or_a_window_with_no_width_holds_the_net_back_and_is_named():
    door = with_windows(found(), doors=d.doors(outside=[{**E_DOOR, "hole": [None, 2.1]}]), seen=SEEN)
    window = with_windows(found({**opening(1, SOUTH, 6.5, mark="X1"), "width": [None, "missing"]}), seen=SEEN)
    for held in (door, window):
        assert m2(held) == {li.OUTSIDE_GROSS: pytest.approx(ROUND * 2.4, abs=0.002)} and "waits for the size of 1 opening: X1" in area(held)[li.OUTSIDE_GROSS].how
        assert any(x.storey == G and "X1" in x.why for x in needs.left_out(held))
    assert of(door, "no_width")


def test_row_8_an_opening_whose_wall_is_not_held_is_asked_about_beside_the_wall():
    """A wall 20 mm thick, east of the house, is refused: it is in neither area, and so is what stood in it."""
    x = ("X", 0.0)
    held = with_windows(found({**opening(1, x, 9.01, (0.4, 1.0), mark="W1"), "at": [9.01, 0.2]}, {**opening(2, x, 9.01, (0.4, 2.1), what="outside door", mark="D9"), "at": [9.01, 0.7]}), a=outside_wall_refused(), seen=SEEN)
    net = area(held)[li.OUTSIDE_NET]
    assert {"outside_wall_lost", "window_lost", LEFT} <= {x.kind for x in net.doubts} and "W1" in of(held, "window_lost")[0].text and "D9" in of(held, LEFT)[0].text
    assert net.quantity == pytest.approx(area(held)[li.OUTSIDE_GROSS].quantity) == pytest.approx(ROUND * 2.4)


def test_row_7_a_tall_window_refused_beside_a_door_is_named_in_the_question_its_wall_waits_for():
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1")), doors=d.doors(outside=[d9 := {**E_DOOR, "wall": "S", "at": [6.5, -0.15], "mark": "D9"}]), seen=SEEN)
    asked, = of(held, "outside_tall")
    assert TALL in asked.text and of(held, "window_lost") and d9["mark"] in [o.mark for o in held.model.openings.values()]
    assert {x.item for x in li.lines(held) if asked in (*x.doubts, *x.own)} >= set(OUTSIDE)


def test_row_7_a_window_refused_beside_a_door_stays_in_and_is_asked_about():
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 1.2), mark="W1")), doors=d.doors(outside=[{**E_DOOR, "wall": "S", "at": [6.5, -0.15]}]), seen=SEEN)
    lost, = of(held, "window_lost")
    assert "W1" in lost.text and lost in area(held)[li.OUTSIDE_NET].doubts and m2(held)[li.OUTSIDE_GROSS] == pytest.approx(ROUND * 2.4)


@pytest.mark.parametrize("look", [
    found(opening(1, SOUTH, 6.5, (2.4, 2.1), why=["is it a door?"], **GARAGE)),
    found(opening(1, SOUTH, 6.5, (1.0, 2.1), what="outside door", mark="GD1")), found(opening(1, SOUTH, 6.5, (1.0, 2.1), what="open way", mark="GD1")),
    found(not_held=[{"id": "O7", "wall": "S", "at": [6.5, -0.15], "drawn_m": 2.4, "why": ["its ends were not found"], "message": "no width", **GARAGE}])])
@pytest.mark.parametrize("seen", [SEEN, [eye.Top(3.0, SECTION)]])
def test_row_9_a_door_that_only_the_look_found_is_told_on_the_net_line_and_moves_no_number(look, seen):
    held, without = with_windows(look, seen=seen), with_windows(found(), seen=seen)
    asked, = of(held, LEFT)
    lines = area(held)
    assert "GD1" in asked.text and qs.is_asked(asked) and asked in lines[li.OUTSIDE_NET].doubts and asked not in lines[li.OUTSIDE_GROSS].doubts and not lines[li.OUTSIDE_NET].clear
    assert m2(held) == m2(without) and not of(without, LEFT)


@pytest.mark.parametrize(("door", "loose", "told"), [
    ({"at": [6.5, -0.15], "mark": "D9"}, None, False),        # one place, two tags read: one door
    ({"at": [6.8, -0.15], "mark": "GD1"}, None, False),       # 0.3 m apart, in one hole
    ({"at": [2.0, -0.15], "mark": "GD1"}, None, True),        # its tag stands elsewhere, surely: the type of two doors
    (None, {"at": [5.6, -0.8], "mark": "GD1"}, False),        # its tag, at a guessed place
])
def test_row_9_a_door_of_the_look_that_the_list_holds_is_not_told(door, loose, told):
    doors = d.doors(outside=[{**E_DOOR, "wall": "S", **door}] if door else [], loose=[{"hole": [1.0, 2.1], **loose}] if loose else [])
    held = with_windows(found(opening(1, SOUTH, 6.5, (1.0, 2.1), what="outside door", mark="GD1")), doors=doors, seen=SEEN)
    assert bool(of(held, LEFT)) == told


def test_row_9_two_doors_of_one_tag_and_one_held_tells_the_other():
    look = found(opening(1, SOUTH, 2.0, (1.0, 2.1), what="outside door", mark="D9"), opening(2, SOUTH, 6.5, (1.0, 2.1), what="outside door", mark="D9"))
    held = with_windows(look, doors=d.doors(outside=[{**E_DOOR, "wall": "S", "at": [2.0, -0.15], "mark": "D9"}]), seen=SEEN)
    asked, = of(held, LEFT)
    assert "(6.5, -0.1)" in asked.text and "(2.0" not in asked.text


GAP = {"id": "K3", "wall": "S", "at": [6.5, -0.15], "mark": None}


@pytest.mark.parametrize(("look", "told"), [(found(), True), (found(opening(1, SOUTH, 6.6, mark="W1")), False), (found(opening(1, NORTH, 6.5, mark="W1")), True), (None, False)])
def test_row_10_a_gap_nobody_named_is_told_where_the_look_found_nothing(look, told):
    held = with_windows(look, doors=d.doors(outside=[GAP]), seen=SEEN)
    assert bool(of(held, LEFT)) == told and bool(of(held, "outside_windows")) == (look is None)


def test_row_9_the_two_readings_ask_once_and_the_answer_none_settles_it():
    look = found(opening(1, SOUTH, 6.5, (2.4, 2.1), **GARAGE))
    pair = [[hd.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=tuple(SEEN), openings=look)] for _ in range(2)]
    w = run(*pair)
    asked, = [q for q in w.open if q.id == LEFT]
    said = run(*pair, {asked.spots[0].place: "no"})
    assert not [q for q in said.open if q.id == LEFT] and len(asked.spots) == 1


NO_HEIGHT = opening(9, NORTH, 6.5, (0.6, None), mark="W9")


@pytest.mark.parametrize(("look", "says"), [
    (found(opening(1, SOUTH, 6.5, mark="W1")), "in 3 walls, 21.80 m, no opening is held, by one look"),
    (found(opening(1, SOUTH, 6.5, mark="W1"), opening(2, NORTH, 6.5, (1.0, 2.1), what="open way")), "in 3 walls, 21.80 m, no opening is held, and one may stand there"),
    (found(opening(1, SOUTH, 6.5, mark="W1"), loose=[{"mark": "W7", "prints": [[2.0, -1.0]], "at": [2.0, -1.0], "width": [None, "missing"], "height": [None, "missing"], "why": ["no opening near it"]}]), "and one may stand there"),
    (None, "in 4 walls, 30.40 m, no opening is held, and one may stand there")])
@pytest.mark.parametrize("sized", [True, False])
def test_row_14_a_wall_with_no_opening_held_is_told_where_the_area_less_openings_is_or_would_be(look, says, sized):
    if look and not sized:                                    # then there is no net line, and the gross one says it
        look, says = {**look, "openings": [*look["openings"], NO_HEIGHT]}, says.replace("3 walls, 21.80", "2 walls, 13.20")
    held = with_windows(look, seen=SEEN)
    lines = area(held)
    assert (li.OUTSIDE_NET in lines) == (sized or look is None) and says in lines[li.OUTSIDE_NET if li.OUTSIDE_NET in lines else li.OUTSIDE_GROSS].how
    if li.OUTSIDE_NET in lines:
        assert "no opening is held, " not in lines[li.OUTSIDE_GROSS].how


def test_no_opening_is_silent_whatever_was_found():
    """200 drawn houses at random; each opening is looked up again by its place alone, with the script the known houses are counted by."""
    ways = Counter()
    for seed in range(200):
        rnd = random.Random(seed)
        def spot(rnd=rnd):
            side, y = rnd.choice([SOUTH, NORTH])
            return side, y, round(rnd.uniform(0.8, 7.2), 2)
        look, tags = [], ["D1", "D2", "D2", None]
        for n in range(rnd.randint(0, 5)):
            side, y, x = spot()
            size = rnd.choice([(1.0, 2.1), (1.2, 1.2), (0.6, None), (2.4, 2.1), (1.0, 2.6), (None, None)])
            look.append(opening(n, (side, y), x, (size[0] or 1.0, size[1]), rnd.choice(["window", "window", "outside door", "garage door", "open way"]), rnd.choice(tags)))
        lost = [{**look.pop(), "why": ["its ends were not found"], "message": "asked first"} for _ in range(min(len(look), rnd.randint(0, 2)))]
        outside = []
        for n in range(rnd.randint(0, 3)):
            side, y, x = spot()
            outside.append({"id": f"K{n}", "wall": side, "at": [x, y], "hole": rnd.choice([[1.0, 2.1], [0.9, None], [1.0, 2.7], [None, None]]), "mark": rnd.choice(tags)})
        loose = [{"mark": "D3", "at": [spot()[2], -0.8], "hole": [1.0, 2.1]}] if rnd.random() < 0.3 else []
        seen = rnd.choice([SEEN, [eye.Top(2.65, SECTION)], []])
        reading = hd.Reading(G, d.ground(), d.doors(outside=outside, loose=loose), 50, "P-1", seen=tuple(seen), openings=found(*look, not_held=lost))
        held = hd.hold([reading])
        got = li.outside_areas(held, G)
        for who, at, wide in meets.found(reading):
            ways[now := meets.way(held, G, at, wide, got.unsized)] += 1
            assert now != "SILENT", (seed, who, at)
    assert all(ways[x] > 20 for x in ("off", "no size", "wall waits", "asked")), ways
