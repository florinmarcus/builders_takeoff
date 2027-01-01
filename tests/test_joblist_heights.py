"""Wall areas from a height read on a sheet (W1.293, W1.295; architecture/design/quantities.md, "Wall areas"). The house is drawn in `joblist_house.py`; every sum by hand."""
from __future__ import annotations

import json
import random
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist import questions as qs
from bim.joblist.doubts import text
from tests import joblist_house as d
from tests.test_joblist import drawn_house, get
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import ALL, OPEN, F, G, ask, house, one, random_storey

SECTION = Source("S-1", 3, 'read by eye: "2400 floor to ceiling"')
BAND = "60 to 120 mm thick"
DOOR = d.doors(d.door(1, "P", (5.05, 3.0)))                   # a hole 0.9 x 2.1 m = 1.89 m2 between the kitchen and the garage
AREAS = (li.ROOM_WALLS, li.WALL_GROSS, li.WALL_NET)


def high(m, *rooms, walls=False):
    return eye.Height(m, SECTION, rooms, walls)


def flat(*rooms):
    return eye.Ceiling(rooms, "flat", SECTION)


def areas(held, st=G):
    return {(x.item, x.what): round(x.quantity, 2) for x in li.lines(held) if x.item in AREAS and x.storey == st}


def row():
    """Four rooms side by side, A to D, each 6.0 m deep, parted by three walls 100 mm thick and 6.0 m long: AB, BC and CD."""
    ends, walls, rooms = ((0.0, 1.9), (2.0, 3.9), (4.0, 5.9), (6.0, d.IN_X)), d.ring(), {}
    for n, i in enumerate(("AB", "BC", "CD")):
        x = ends[n][1]
        walls[i] = d.wall(((x, 0), (x, d.IN_Y)), ((x + 0.1, 0), (x + 0.1, d.IN_Y)))
    for n, (name, (x0, x1)) in enumerate(zip("ABCD", ends, strict=True)):
        west, east = (("AB", "BC", "CD")[n - 1], "b") if n else ("W", "b"), (("AB", "BC", "CD")[n], "a") if n < 3 else ("E", "b")
        rooms[f"R{n + 1}"] = d.room(f"RG{n + 1}", [name], d.loop(((x0, 0), "wall", "S", "b"), ((x1, 0), "wall", *east), ((x1, d.IN_Y), "wall", "N", "b"), ((x0, d.IN_Y), "wall", *west)), (x1 - x0) * d.IN_Y)
    return d.storey(walls, rooms, [(name, ((x0 + x1) / 2, 3.0)) for name, (x0, x1) in zip("ABCD", ends, strict=True)])


def whole(w, kind):
    return [x for x in w.doubts if x.kind == kind]


# ---- the areas, by hand -------------------------------------------------------------------------------------

def test_each_area_is_the_sum_done_by_hand():
    # inside walls 6.00 + 2.05 + 2.05 = 10.10 m, x 2.4 = 24.24, less 1.89 = 22.35. Round the rooms: 22.0 x 2.4 - 1.89 = 50.91; 8.0 x 2.4 = 19.20; 17.8 x 2.4 - 1.89 = 40.83
    got = areas(one(doors=DOOR, seen=[high(2.4)]))
    want = {(li.ROOM_WALLS, OPEN): 50.91, (li.ROOM_WALLS, "Utility"): 19.2, (li.ROOM_WALLS, "Garage"): 40.83, (li.ROOM_WALLS, ALL): 110.94, (li.WALL_GROSS, BAND): 24.24, (li.WALL_NET, BAND): 22.35}
    assert got == pytest.approx(want, rel=0.01)


@pytest.mark.parametrize("seed", range(10))
def test_on_floors_drawn_at_random_each_room_is_its_own_walls_times_its_height(seed):
    by = random.Random(seed)
    a, rooms, _ = random_storey(by)
    m = round(by.uniform(2.2, 3.2), 2)
    got = areas(one(a, seen=[high(m)]))
    for _, name, x0, x1, y0, y1, _ in rooms:
        assert got[li.ROOM_WALLS, name] == pytest.approx(2 * (x1 - x0 + y1 - y0) * m, rel=0.01)


def test_each_line_says_which_way_it_is_measured_and_the_sheet_its_height_is_on():
    got = li.lines(one(doors=DOOR, seen=[high(2.4), flat("Garage")]))
    gross, net, room = get(got, G, li.WALL_GROSS), get(got, G, li.WALL_NET), get(got, G, li.ROOM_WALLS, "Garage")
    assert "openings not taken off" in gross.how and "less 1.89 m2 for 1 opening(s)" in net.how and "less 1.89 m2 for 1 opening(s)" in room.how and "windows are not read" in room.how
    assert all(SECTION in x.sources and x.unit == "m2" for x in (gross, net, room))
    assert room.basis is Basis.BY_EYE and room.questions == ()
    assert [nrm.section(x) for x in (gross, net, room)] == ["2.7.1", None, "3.1.1"]


def test_with_no_height_there_is_no_area_and_one_question_a_storey():
    held = house(doors=DOOR)
    assert not {x.item for x in li.lines(held)} & set(AREAS)
    assert [x.storey for x in whole(held, "level")] == [G, F] and not whole(held, "wall_head")
    missing = {(x.name, x.storey) for x in needs.not_measured(li.lines(held), (G, F))}
    assert {("Inside walls, area", None), ("Walls of the rooms, area (plaster, tiling, paint)", None)} <= missing


def test_a_height_for_one_storey_moves_no_line_of_another_and_none_of_another_kind():
    before, now = (li.lines(house(doors=DOOR, seen_g=seen)) for seen in ((), [high(2.4)]))
    assert [x for x in now if x.item not in AREAS] == before
    assert {x.storey for x in now if x.item in AREAS} == {G, li.HOUSE}
    total = get(now, li.HOUSE, li.ROOM_WALLS)
    assert total.quantity == pytest.approx(110.94) and total.basis is Basis.ASSUMED and text("level") in total.questions      # the first floor has none yet


# ---- whose height -------------------------------------------------------------------------------------------

def test_a_room_s_own_height_wins_and_the_wall_beside_it_goes_up_to_it():
    # the garage is higher: the 6.00 m wall beside it x 2.7 = 16.20; the utility's two, 2.05 + 2.05 = 4.10 m x 2.4 = 9.84; the door 1.89
    held = one(doors=DOOR, seen=[high(2.7, "Garage"), high(2.4)])
    assert areas(held) == pytest.approx({(li.ROOM_WALLS, OPEN): 50.91, (li.ROOM_WALLS, "Utility"): 19.2, (li.ROOM_WALLS, "Garage"): 17.8 * 2.7 - 1.89, (li.ROOM_WALLS, ALL): 116.28,
                                         (li.WALL_GROSS, BAND): 26.04, (li.WALL_NET, BAND): 24.15}, rel=0.01)
    assert whole(held, "wall_two") and whole(held, "wall_head") and not whole(held, "wall_wait") and not whole(held, "level")


def test_walls_of_one_group_each_go_by_the_rooms_on_their_own_two_sides():
    # A 2.385 m, D 2.7 m, B and C none: 6.0 x 2.385 + 6.0 x 2.7 = 30.51 m2; the wall between B and C waits
    other = Source("S-2", 1, 'read by eye: "2700"')
    held = one(row(), seen=[high(2.385, "A"), eye.Height(2.7, other, ("D",))])
    gross, length = get(li.lines(held), G, li.WALL_GROSS), get(li.lines(held), G, li.INSIDE_WALL)
    assert gross.quantity == pytest.approx(30.51, rel=0.01) and len(gross.elements) == 2 and {SECTION, other} <= set(gross.sources)
    assert "2.385 or 2.700 m high" in gross.how and "6.000 m of this group waits for a height, not in it" in gross.how
    assert length.quantity == pytest.approx(18.0, abs=0.001) and sum(held.model.walls[i].length for i in gross.elements) + 6.0 == pytest.approx(length.quantity, abs=0.003)
    assert "2.385 m from floor to ceiling" in get(li.lines(held), G, li.ROOM_WALLS, "A").how


@pytest.mark.parametrize("seed", range(10))
def test_on_floors_drawn_at_random_what_has_an_area_and_what_waits_add_up_to_the_length(seed):
    by = random.Random(seed)
    a, rooms, _ = random_storey(by)
    of = {name: by.choice((2.385, 2.385, 2.7, None)) for _, name, *_ in rooms}
    held = one(a, seen=[high(m, name) for name, m in of.items() if m])
    got, m = li.lines(held), held.model
    beside = {i: {(e.face, of[r.names[0]]) for r in m.rooms.values() for loop in r.loops for e in loop if (e.kind, e.id) == ("wall", i)} for i, w in m.walls.items() if not w.external}
    tall = {i: {x for _, x in on if x} for i, on in beside.items() if any((face, None) not in on for face, _ in on)}       # a side where every room has a height
    for x in (x for x in got if x.item == li.INSIDE_WALL):
        sure = {i: max(tops) for i in x.elements if (tops := {t for _, t in beside[i] if t}) and (len(tops) > 1 or i in tall)}       # two heights: the highest
        area = next((y for y in got if (y.item, y.what) == (li.WALL_GROSS, x.what)), None)
        assert (area is None) == (not sure or not any(of.values()))
        if area:
            waits = float(area.how.partition(" m of this group waits")[0].rpartition(" ")[2]) if "waits" in area.how else 0.0
            assert set(area.elements) == set(sure) and area.quantity == pytest.approx(sum(m.walls[i].length * high for i, high in sure.items()), rel=0.01)
            assert sum(m.walls[i].length for i in sure) + waits == pytest.approx(x.quantity, abs=0.001 * len(x.elements))


def test_the_wall_that_waits_is_named_by_its_rooms_and_length_also_after_an_answer():
    seen = [high(2.4, "A", "D")]
    for said in ({}, {f"wall_wait|{G}|": "yes"}, {f"wall_wait|{G}|": "no"}):
        w = run([replace(x, answers=row()) if x.storey == G else x for x in read(seen=seen)], said=said)
        named, = (x for x in needs.left_out(w.both[0]) if x.name == "Inside walls that wait for a height, area")
        assert (named.storey, "between B and C, 6.000 m" in named.why, "between A and B" in named.why) == (G, True, False)
        assert get(w.lines, G, li.WALL_GROSS).basis is Basis.ASSUMED      # never settled while one waits
        assert ("wall_wait" in {q.id for q in w.open}) == (not said)


@pytest.mark.parametrize("ceiling", ["none", "flat"])
def test_a_side_with_no_listed_room_says_nothing(ceiling):
    # D is a stair, or a scrap: the wall beside it goes by C alone
    a = row()
    a["rooms"]["R4"] |= {"ceiling": ceiling, "outline_m2": 12.0 if ceiling == "none" else 0.2}
    assert areas(one(a, seen=[high(2.4), high(2.7, "D")]))[li.WALL_GROSS, BAND] == pytest.approx(18 * 2.4)


def test_a_wall_with_no_listed_room_on_either_side_goes_by_all_the_rooms_of_its_storey():
    a = row()
    for i in ("R3", "R4"):
        a["rooms"][i]["ceiling"] = "none"
    assert areas(one(a, seen=[high(2.4)]))[li.WALL_GROSS, BAND] == pytest.approx(18 * 2.4)       # one height: as before
    assert areas(one(a, seen=[high(2.4), high(2.7, "B")]))[li.WALL_GROSS, BAND] == pytest.approx(12 * 2.7)      # AB goes up to B, BC goes by B; CD waits

def test_a_storey_with_a_height_for_one_room_only_says_the_others_are_missing():
    held = one(seen=[high(2.4, "Garage")])
    assert areas(held) == pytest.approx({(li.ROOM_WALLS, "Garage"): 42.72, (li.ROOM_WALLS, ALL): 42.72, (li.WALL_GROSS, BAND): 14.4, (li.WALL_NET, BAND): 14.4})      # its own wall, 6.0 x 2.4
    left, = whole(held, "level")
    assert len(left.about) == 2 and "more may be there" in get(li.lines(held), G, li.ROOM_WALLS, ALL).how


def test_the_walls_own_height_is_used_and_nothing_is_asked():
    held = one(doors=DOOR, seen=[high(2.4), high(3.0, walls=True)])
    got = areas(held)
    assert got[li.WALL_GROSS, BAND] == pytest.approx(30.3) and got[li.WALL_NET, BAND] == pytest.approx(28.41) and got[li.ROOM_WALLS, "Garage"] == pytest.approx(40.83)
    assert not whole(held, "wall_head") and get(li.lines(held), G, li.WALL_GROSS).basis is Basis.BY_EYE


def test_a_wall_lower_than_the_ceiling_has_a_finish_up_to_its_own_top():
    # the garage: 6.0 m along the low wall x 2.2, 11.8 m x 2.4
    assert areas(one(seen=[high(2.4), high(2.2, walls=True)]))[li.ROOM_WALLS, "Garage"] == pytest.approx(6.0 * 2.2 + 11.8 * 2.4)


def test_walls_taken_to_the_ceiling_are_a_question_until_answered():
    seen = [high(2.4)]
    first = run(read(doors=DOOR, seen=seen))
    asked, = (q for q in first.open if q.id == "wall_head")
    assert len(asked.spots) == 1 and {first.lines[n - 1].item for n in asked.lines} == {li.WALL_GROSS, li.WALL_NET}
    assert get(first.lines, G, li.WALL_GROSS).basis is Basis.ASSUMED and "taken from the ceiling" in get(first.lines, G, li.WALL_GROSS).how
    for said, basis in (("yes", Basis.BY_EYE), ("no", Basis.ASSUMED)):
        x = get(run(read(doors=DOOR, seen=seen), said={asked.spots[0].place: said}).lines, G, li.WALL_GROSS)
        assert (x.quantity, x.basis) == (pytest.approx(24.24), basis)


@pytest.mark.parametrize(("seen", "m2"), [([high(2.4, "Utility")], 9.84), ([high(2.4), eye.Ceiling(("Garage", "Kitchen"), "sloping or stepped", SECTION)], 9.84)])
def test_walls_that_wait_are_asked_about_once_and_an_answer_leaves_them_a_question(seen, m2):
    before, w = run(read(doors=DOOR)), run(read(doors=DOOR, seen=seen))
    asked, = (q for q in w.open if q.id in ("wall_wait", "wall_head"))
    x, on = get(w.lines, G, li.INSIDE_WALL), {w.lines[n - 1].item for n in asked.lines}
    assert asked.id == "wall_wait" and len(asked.spots) == 1 and on == {li.INSIDE_WALL, *((li.WALL_GROSS, li.WALL_NET) if m2 else ())} and text("wall_wait") in x.questions
    assert (x.quantity, x.basis, x.clear) == (get(before.lines, G, li.INSIDE_WALL).quantity, Basis.CALCULATED, True)
    for said in ("yes", "no"):
        now = run(read(doors=DOOR, seen=seen), said={asked.spots[0].place: said})
        got = [y for y in now.lines if y.item in (li.WALL_GROSS, li.WALL_NET)]
        assert "wall_wait" not in {q.id for q in now.open} and [(round(y.quantity, 2), y.basis) for y in got] == [(m2, Basis.ASSUMED)] * (2 if m2 else 0)
        assert any(y.name == "Inside walls that wait for a height, area" and "6.000 m" in y.why for y in needs.left_out(now.both[0]))


# ---- one side known (W1.364) --------------------------------------------------------------------------------

def tee():
    """A wall 6.0 m long, P, with two rooms on its west side, South and North, and one on its east, East. V, 5.0 m, parts the two."""
    walls = {**d.ring(), "P": d.parting(), "V": d.wall(((0, 2.9), (d.P, 2.9)), ((0, 3.0), (d.P, 3.0)))}
    south = d.room("RG1", ["South"], d.loop(((0, 0), "wall", "S", "b"), ((d.P, 0), "wall", "P", "a"), ((d.P, 2.9), "wall", "V", "a"), ((0, 2.9), "wall", "W", "b")), d.P * 2.9)
    north = d.room("RG2", ["North"], d.loop(((0, 3.0), "wall", "V", "b"), ((d.P, 3.0), "wall", "P", "a"), ((d.P, d.IN_Y), "wall", "N", "b"), ((0, d.IN_Y), "wall", "W", "b")), d.P * 3.0)
    return d.storey(walls, {"R1": south, "R2": north, "R3": d.east("RG3", "East")}, [("South", (2.0, 1.0)), ("North", (2.0, 4.5)), ("East", (6.5, 3.0))])


def by_side(unread, known):
    return text("wall_side", f"{BAND}, between {unread} with no height, and {known}, 2.400 m")


def sided(held):
    """The walls held that go by one side, by the reading's id, and what is asked of them."""
    name = {now: i for (_, i), now in held.ids.items()}
    return {(tuple(name[i] for i in x.about), x.text) for x in whole(held, "wall_side")}


def test_a_wall_with_no_height_on_one_side_takes_the_other_sides_and_asks():
    # A 2.4 m, B none: the wall between them, 6.0 x 2.4 = 14.40. C and D none: the walls beside them wait
    held = one(row(), seen=[high(2.4, "A")])
    gross, = (x for x in li.lines(held) if x.item == li.WALL_GROSS)
    assert (gross.quantity, gross.basis, gross.clear) == (pytest.approx(14.4), Basis.ASSUMED, False)
    assert "taken from the ceiling" in gross.how and "12.000 m of this group waits for a height" in gross.how and SECTION in gross.sources
    assert sided(held) == {(("AB",), by_side("B", "A"))} and all(x.text in gross.questions for x in whole(held, "wall_side"))
    wall = held.model.walls[held.ids[G, "AB"]]
    assert wall.height.basis is Basis.ASSUMED and held.model.questions[wall.height.question].cause == by_side("B", "A")
    # the room with no height keeps no lining, and its question
    assert (li.ROOM_WALLS, "B") not in areas(held) and held.ids[G, "R2"] in whole(held, "level")[0].about


def test_a_hall_open_to_the_floor_above_does_not_keep_its_wall_waiting():
    # the hall is open above and has no height; its wall, 6.0 m, stops at the kitchen's 2.4 m as the plan has it. 24.24 in all, less the door's 1.89
    void = [eye.Hole("Bathroom", (2.9, 6.0), SECTION, (5.1, 0.0))]
    held = house(doors=DOOR, seen_g=[high(2.4, "Kitchen", "Utility")], seen_f=void)
    got = areas(held)
    assert (got[li.WALL_GROSS, BAND], got[li.WALL_NET, BAND]) == (pytest.approx(24.24), pytest.approx(22.35))
    assert {i for i, _ in sided(held)} == {("P",)} and (li.ROOM_WALLS, "Garage") not in got
    assert whole(held, "wall_head") and not whole(held, "wall_wait")


def test_a_garage_with_no_height_is_named_with_each_room_on_the_other_side():
    # the garage's wall runs past two rooms of 2.4 m; the one between those two has both its sides
    held = one(tee(), seen=[high(2.4, "South", "North")])
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx((6.0 + 5.0) * 2.4) and sided(held) == {(("P",), by_side("East", "South and North"))}


def test_the_low_wall_of_a_cupboard_under_a_stair_is_taken_to_the_ceiling_too_and_asked():
    # known limit (P344): the utility stands for the cupboard. Its two walls, 2.05 + 2.05 m, are really lower; 4.10 x 2.4 = 9.84 is on the list, assumed
    held = one(seen=[high(2.4, "Kitchen", "Garage")])
    asked, = whole(held, "wall_side")
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(24.24) and asked.text == by_side("Utility", "Kitchen + Dining Room")
    assert set(asked.about) == {held.ids[G, "U"], held.ids[G, "V"]} and (li.ROOM_WALLS, "Utility") not in areas(held)


# ---- a wall between two heights, or beside a slope (W1.399) ----------------------------------------------------

def by_two(*walls):
    return text("wall_two", "; ".join(f"{BAND}, beside {beside}, up to {up:.3f} m" for beside, up in walls))


SLOPES = "sloping or stepped"


@pytest.mark.parametrize(("seen", "wall", "beside", "up"), [
    ([high(2.4, "A"), high(2.7, "B")], "AB", "2.400 and 2.700 m", 2.7),                              # two flat heights
    ([high(2.7, "A"), high(2.4, "B")], "AB", "2.400 and 2.700 m", 2.7),                              # whichever side
    ([high(2.4, "A"), eye.Ceiling(("B",), SLOPES, SECTION)], "AB", "2.400 m and a slope", 2.4),      # flat beside a slope
    ([high(2.4, "A", "B"), eye.Ceiling(("B",), SLOPES, SECTION)], "AB", "2.400 m and a slope", 2.4),
    ([high(2.4, "A"), high(3.1, "B"), eye.Ceiling(("B",), SLOPES, SECTION)], "AB", "2.400 m and a slope", 2.4)])       # a slope's own number is no flat ceiling
def test_a_wall_between_two_heights_goes_up_to_the_highest_flat_ceiling_beside_it(seen, wall, beside, up):
    held = one(row(), seen=seen)
    w, gross, (asked,) = held.model.walls[held.ids[G, wall]], get(li.lines(held), G, li.WALL_GROSS), whole(held, "wall_two")
    assert (w.height.number, w.height.basis, held.model.questions[w.height.question].cause) == (up, Basis.ASSUMED, by_two((beside, up)))
    assert (asked.about, asked.text) == ((w.id,), by_two((beside, up))) and w.id in gross.elements and asked.text in gross.questions
    assert (gross.basis, gross.clear) == (Basis.ASSUMED, False) and "at least this high" in gross.how


def test_the_linings_beside_such_a_wall_stay_at_their_own_ceilings():
    # A is 1.9 x 6.0 m, B the same: 15.8 m round each. A 2.4 m, B 2.7 m; the other walls stand between equal heights
    got = areas(one(row(), seen=[high(2.4, "A"), high(2.7, "B", "C", "D")]))
    assert (got[li.ROOM_WALLS, "A"], got[li.ROOM_WALLS, "B"]) == (pytest.approx(15.8 * 2.4), pytest.approx(15.8 * 2.7))
    assert got[li.WALL_GROSS, BAND] == pytest.approx(18 * 2.7)


def test_a_long_wall_past_rooms_of_two_heights_on_one_side_takes_the_highest_also_with_a_room_unknown():
    # P runs past South and North; East has none. V, between the two, 5.0 m
    held = one(tee(), seen=[high(2.4, "South"), high(2.7, "North")])
    asked, = whole(held, "wall_two")                          # one question a storey, the same words once
    assert set(asked.about) == {held.ids[G, "P"], held.ids[G, "V"]} and asked.text == by_two(("2.400 and 2.700 m", 2.7)) and not sided(held)
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(11 * 2.7) and not whole(held, "wall_wait")


@pytest.mark.parametrize("seen", [
    [high(2.4, "A"), eye.Ceiling(("B", "C"), SLOPES, SECTION)],                                      # BC: a slope on both sides
    [high(2.4, "A"), eye.Ceiling(("C",), SLOPES, SECTION)]])                                         # BC: a slope, and nothing read
def test_a_wall_with_no_flat_ceiling_read_beside_it_still_waits(seen):
    held = one(row(), seen=seen)
    assert held.model.walls[held.ids[G, "BC"]].height.number is None and held.ids[G, "BC"] in whole(held, "wall_wait")[0].about


def test_a_wall_beside_no_listed_room_does_not_take_the_highest_of_its_storey():
    a = row()
    for i in ("R3", "R4"):
        a["rooms"][i]["ceiling"] = "none"                     # CD stands between two stairs
    held = one(a, seen=[high(2.4, "A"), high(2.7, "B")])
    assert held.model.walls[held.ids[G, "CD"]].height.number is None and held.ids[G, "CD"] not in whole(held, "wall_two")[0].about


def test_a_door_taller_than_the_highest_ceiling_lifts_such_a_wall_too_with_one_question_on_it():
    held = one(doors=DOOR, seen=[high(2.04, "Garage"), high(2.08, "Kitchen")])
    assert held.model.walls[held.ids[G, "P"]].height.number == 2.1 and held.ids[G, "P"] not in {i for x in whole(held, "wall_two") for i in x.about}
    assert [x.text for x in whole(held, "wall_door")] == [by_door(("D1", 2.1, 2.08), more=", the highest beside it")]


@pytest.mark.parametrize(("said", "basis", "least"), [("highest", Basis.BY_EYE, False), ("above", Basis.ASSUMED, True), ("lower", Basis.ASSUMED, True)])
def test_what_an_answer_does_to_a_wall_between_two_heights(said, basis, least):
    # the storey's other walls stand between equal heights: their own question is answered yes
    seen = [high(2.4), high(2.7, "Garage")]
    first = run(read(seen=seen))
    head, two = (next(q for q in first.open if q.id == i).spots[0].place for i in ("wall_head", "wall_two"))
    gross = get(run(read(seen=seen), said={head: "yes", two: said}).lines, G, li.WALL_GROSS)
    assert (gross.quantity, gross.basis, "at least this high" in gross.how) == (pytest.approx(6 * 2.7 + 4.1 * 2.4), basis, least)


# ---- a printed door taller than an assumed wall (W1.380) ------------------------------------------------------

def by_door(*doors, more="", then=": the wall goes up to the door for now"):
    return text("wall_door", "; ".join(f"door {mark}, {tall:.3f} m, under a ceiling of {ceiling:.3f} m{more}{then}" for mark, tall, ceiling in doors))


def leaf_only(n, wall, place):
    """Only the leaf is printed, 2.040 m: the hole is taken 50 mm higher, assumed."""
    return d.door(n, wall, place, hole_h=[2.09, "assumed"])


def doubted(n, wall, place):
    """Both heights are printed, 2.100 and 2.040 m, and the schedule leaves the door in doubt: the reader holds each as assumed."""
    return d.door(n, wall, place, hole_h=[2.1, "assumed"], leaf_h=[2.04, "assumed"], doubts=["the schedule is not sure of it"])


@pytest.mark.parametrize(("doors", "ceiling", "named"), [
    (DOOR, 2.08, ("D1", 2.1, 2.08)), (DOOR, 2.09, ("D1", 2.1, 2.09)), (DOOR, 2.1, None), (DOOR, 2.4, None),      # no limit in it: the greater of the two
    (d.doors(leaf_only(1, "P", (5.05, 3.0))), 2.02, ("D1", 2.09, 2.02)),                             # the printed leaf alone is taller: up to the door's head, its frame with it
    (d.doors(doubted(1, "P", (5.05, 3.0))), 2.0, ("D1", 2.1, 2.0)),                                  # printed, with a question on it: printed still
    (d.doors(d.door(1, "P", (5.05, 3.0), mark=None)), 2.08, ("with no tag", 2.1, 2.08))])
def test_a_wall_is_at_least_as_high_as_the_tallest_door_printed_in_it(doors, ceiling, named):
    # P, 6.0 m, holds the door; U and V, 2.05 + 2.05 m, hold none and keep the ceiling's height
    held = one(doors=doors, seen=[high(ceiling)])
    got, m, p = li.lines(held), held.model, held.ids[G, "P"]
    tall = named[1] if named else ceiling
    assert [o.height.number for o in m.openings.values()] == [doors["doors"][0]["hole_h"][0]]        # as read, not lost
    assert (m.walls[p].height.number, m.walls[p].height.basis) == (tall, Basis.ASSUMED)
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(6 * tall + 4.1 * ceiling, abs=0.01)
    assert areas(held)[li.ROOM_WALLS, "Garage"] == pytest.approx((17.8 - 0.9) * ceiling if named else 17.8 * ceiling - 1.89, abs=0.03)      # the room's own ceiling still
    assert not any("taller than the height" in x for y in got for x in y.questions) and not whole(held, "wall_wait")
    assert [(x.about, x.text) for x in whole(held, "wall_door")] == ([((p,), by_door(named))] if named else [])
    gross = get(got, G, li.WALL_GROSS)
    assert not gross.clear and ("or up to the head of a taller door" in gross.how) == bool(named)
    if named:
        assert m.questions[m.walls[p].height.question].cause == by_door(named) and by_door(named) in gross.questions


def test_a_door_that_only_our_frame_makes_taller_moves_nothing():
    # leaf 2.040 m printed, 2.090 m with the 50 mm we add; the ceiling is 2.070 m: nothing printed speaks against the wall. As before: the door is asked about
    for seen in ([high(2.07)], [high(2.07, "Garage")]):       # both sides known, or one
        held = one(doors=d.doors(leaf_only(1, "P", (5.05, 3.0))), seen=seen)
        assert held.model.walls[held.ids[G, "P"]].height.number == 2.07 and not whole(held, "wall_door")
        assert any("taller than the height" in x for x in get(li.lines(held), G, li.INSIDE_DOOR).questions)


def test_two_such_doors_are_one_question_that_names_both_and_a_door_taken_out_lifts_nothing():
    doors = d.doors(d.door(1, "AB", (1.95, 3.0)), d.door(2, "CD", (5.95, 3.0)), d.door(3, "CD", (5.95, 1.0), hole_h=[2.07, "schedule"], leaf_h=[2.02, "schedule"]))
    held = one(row(), doors=doors, seen=[high(2.05)])
    asked, = whole(held, "wall_door")                         # of two in one wall, the tallest says how high
    assert asked.text == by_door(("D1", 2.1, 2.05), ("D2", 2.1, 2.05)) and set(asked.about) == {held.ids[G, "AB"], held.ids[G, "CD"]}
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(12 * 2.1 + 6 * 2.05) and {o.height.number for o in held.model.openings.values()} == {2.1, 2.07}
    without = h.hold([h.Reading(G, row(), doors, 50, "P-1", seen=(high(2.05),))], without=[(G, "D1")])
    assert areas(without)[li.WALL_GROSS, BAND] == pytest.approx(6 * 2.1 + 12 * 2.05) and whole(without, "wall_door")[0].text == by_door(("D2", 2.1, 2.05))


def test_a_wall_known_on_one_side_goes_up_to_its_door_too_and_says_the_other_side_is_not_known():
    held = one(doors=DOOR, seen=[high(2.08, "Garage")])
    assert [x.text for x in whole(held, "wall_door")] == [by_door(("D1", 2.1, 2.08), more=" read on one side only")] and not whole(held, "wall_side")
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(6 * 2.1, abs=0.01) and [o.height.number for o in held.model.openings.values()] == [2.1]
    assert areas(held)[li.ROOM_WALLS, "Garage"] == pytest.approx((17.8 - 0.9) * 2.08, abs=0.01)                                       # the door comes off up to the ceiling
    two = one(doors=DOOR, seen=[high(2.08, "Garage"), high(2.7, "Kitchen")])                         # two heights: up to the highest, and the door is lower
    assert two.model.walls[two.ids[G, "P"]].height.number == 2.7 and not whole(two, "wall_door")


def test_a_wall_waits_only_where_its_door_is_higher_than_the_storey():
    # the floors are 2.700 m apart, and a door of 2.900 m is printed: one of the two is misread. With no level of the floor above: a door over 6.0 m, more than any storey
    tall = lambda m: d.doors(d.door(1, "P", (5.05, 3.0), hole_h=[m, "schedule"], leaf_h=[m - 0.05, "schedule"]))
    level = lambda m: eye.Level(m, SECTION)
    for door, levels, storey in ((2.9, (0.0, 2.7), 2.7), (2.9, (0.0, None), None), (6.4, (0.0, None), 6.0), (2.9, (0.0, 0.3), None)):   # two levels that give no storey say nothing
        up = [level(levels[1])] if levels[1] is not None else []
        held = house(doors=tall(door), seen_g=[high(2.4), level(levels[0])], seen_f=up)
        wall, got = held.model.walls[held.ids[G, "P"]], li.lines(held)
        asked, = (x for x in whole(held, "wall_door") if x.storey == G)
        if storey is None:
            assert wall.height.number == door
            continue
        assert wall.height.number is None and asked.text == by_door(("D1", door, 2.4), more=f", and higher than the storey, {storey:.3f} m", then=": the wall has no area yet") and "goes up to" not in asked.text
        assert "6.000 m of this group waits for a height" in get(got, G, li.WALL_GROSS).how and asked.text in get(got, G, li.INSIDE_WALL).questions
        assert held.ids[G, "P"] in whole(held, "wall_wait")[0].about and any("higher than the storey" in x.why for x in needs.left_out(held))


@pytest.mark.parametrize("said", [{}, {"wall_door": "wall"}, {"wall_door": "door"}, {"wall_door": "ceiling"}, {"wall_head": "yes"}])
def test_no_answer_on_the_door_makes_the_wall_sure(said):
    seen = [high(2.08)]
    first = run(read(doors=DOOR, seen=seen))
    place = {q.id: q.spots[0].place for q in first.open}
    now = run(read(doors=DOOR, seen=seen), said={place[k]: v for k, v in said.items()})
    x = get(now.lines, G, li.WALL_GROSS)
    assert (x.quantity, x.basis) == (pytest.approx(6 * 2.1 + 4.1 * 2.08, abs=0.01), Basis.ASSUMED) and by_door(("D1", 2.1, 2.08)) in x.questions


def test_a_wall_beside_a_shaft_goes_by_its_one_room_and_with_no_height_there_it_waits():
    a = row()
    a["rooms"]["R2"]["ceiling"] = "none"                  # B is a shaft: it says nothing, so A alone speaks for AB and C for BC
    held = one(a, seen=[high(2.4, "A")])
    # AB: its one listed side is known, as before. BC: neither side is; CD: neither
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(14.4) and sided(held) == set() and whole(held, "wall_wait")


@pytest.mark.parametrize(("seen", "m2"), [
    ([high(2.4, "South")], 5 * 2.4),                                       # P: its west side is known in part, its east not at all: it waits. V: South is one whole side
    ([high(2.4, "South", "East")], 11 * 2.4),                              # P: the east side is known whole, and nothing on the west differs
    ([high(2.4, "South"), high(2.7, "East")], 5 * 2.4 + 6 * 2.7),          # P: two heights, the highest
    ([high(2.4, "South"), high(2.7, "North")], 11 * 2.7),                  # P: one side has two heights; V stands between them
    ([high(2.4, "East"), eye.Ceiling(("North",), "sloping or stepped", SECTION)], 6 * 2.4),          # P: one of the two rooms on the other side slopes. V: a slope, and nothing read
])
def test_a_side_is_known_when_every_room_along_it_has_the_one_height(seen, m2):
    assert areas(one(tee(), seen=seen)).get((li.WALL_GROSS, BAND)) == (m2 and pytest.approx(m2))


def test_a_wall_that_waits_with_a_height_beside_a_part_of_it_is_told_so():
    # P runs past South, 2.4 m, and North, nothing read; East has none either
    held = one(tee(), seen=[high(2.4, "South")])
    why, = (x.why for x in needs.left_out(held) if x.name == "Inside walls that wait for a height, area")
    for said in (why, whole(held, "wall_wait")[0].text):
        assert "no " in said and "or only for a part of what stands there" in said
    assert "6.000 m" in why


def test_the_question_on_one_side_is_settled_by_yes_only_when_no_other_is_open():
    seen = [high(2.4, "Kitchen", "Utility")]
    first = run(read(doors=DOOR, seen=seen))
    head, side = (next(q for q in first.open if q.id == i).spots[0].place for i in ("wall_head", "wall_side"))
    for said, basis in (({side: "yes"}, Basis.ASSUMED), ({head: "yes"}, Basis.ASSUMED), ({head: "yes", side: "no"}, Basis.ASSUMED), ({head: "yes", side: "yes"}, Basis.BY_EYE)):
        x = get(run(read(doors=DOOR, seen=seen), said=said).lines, G, li.WALL_GROSS)
        assert (x.quantity, x.basis) == (pytest.approx(24.24), basis)


# ---- a printed height and a drop or slope seen (W1.366) -------------------------------------------------------

def dropped(*rooms):
    """The ground floor as read, and the look at the rooms calls these ceilings sloping or stepped."""
    a = d.ground()
    for x in a["rooms"].values():
        if set(x["names"]) & set(rooms):
            x["ceiling"] = "sloping or stepped"
    return a


def looked(m, *rooms):
    """A height as the heights step hands it on: one printed number, which both its looks picked for these rooms."""
    return replace(high(m, *rooms), printed=rooms)


def test_a_printed_height_stands_against_a_bulkhead_seen_and_one_question_says_both():
    # the garage: 17.8 x 2.4 less the door's 1.89 = 40.83, as with a flat ceiling; its wall P, 6.0 m, has its height again. The ceiling is the floor's area
    held = one(dropped("Garage"), DOOR, [looked(2.4, "Garage"), high(2.4, "Kitchen", "Utility")])
    assert areas(held) == areas(one(doors=DOOR, seen=[high(2.4)]))
    room, asked = held.ids[G, "R3"], whole(held, "drop")
    assert [x.text for x in asked] == [text("drop", "2.400")] and "2.400 m" in asked[0].text and set(asked[0].about) == {room, held.ids[G, "P"]}
    assert not whole(held, "slopes") and room not in [i for x in whole(held, "ceiling") for i in x.about]
    r = held.model.rooms[room]
    assert (r.height.number, r.height.basis, r.ceiling, r.ceiling_told.basis) == (2.4, Basis.ASSUMED, "flat", Basis.ASSUMED) and held.model.questions[r.height.question].cause == asked[0].text
    got = li.lines(held)
    for x in (get(got, G, li.ROOM_WALLS, "Garage"), get(got, G, li.CEILING, "Garage"), get(got, G, li.WALL_GROSS), get(got, G, li.WALL_NET)):
        assert x.basis is Basis.ASSUMED and asked[0].text in x.questions and not x.clear
    assert "a drop or a slope is seen" in get(got, G, li.ROOM_WALLS, "Garage").how and SECTION in get(got, G, li.ROOM_WALLS, "Garage").sources
    assert get(got, G, li.ROOM_WALLS, "Utility").known is Basis.BY_EYE
    storey = one(dropped("Garage"), DOOR, [replace(high(2.4), printed=("Garage",))])                 # the storey has one height, and both looks picked it for this room too
    assert areas(storey) == areas(held) and [x.text for x in whole(storey, "drop")] == [asked[0].text]


@pytest.mark.parametrize(("seen", "asks"), [
    ([high(2.4)], ()),                                                                               # one height for the storey, by eye: nobody said it of this room
    ([high(2.4, "Garage")], ()),                                                                     # not one printed number of two looks: a sum, or a person's
    ([], ()),                                                                                        # the heights step says sloping, or has no sure height
    ([replace(high(2.4), printed=("Kitchen",))], ()),                                                # one for the storey, said of another room
    ([looked(2.4, "Kitchen", "Utility")], ()),                                                       # a height, and of other rooms
    ([looked(2.1, "Garage"), eye.Ceiling(("Garage",), "sloping or stepped", SECTION)], ()),          # a real slope with its low end printed, and a section says so
    ([looked(2.1, "Garage")], (ask(1, ak.CEILING, "sloping", rooms=((G, "Garage"),)),)),             # or the estimator does
    ([looked(24.0, "Garage")], ()),                                                                  # no height at all
])
def test_a_slope_stays_a_slope_where_no_printed_height_of_that_room_speaks_against_it(seen, asks):
    held = one(dropped("Garage"), DOOR, seen, asks)
    assert not whole(held, "drop") and held.model.rooms[held.ids[G, "R3"]].ceiling == "sloping or stepped"
    assert (li.ROOM_WALLS, "Garage") not in areas(held) and whole(held, "slopes")[0].about == (held.ids[G, "R3"],)


def test_a_printed_height_changes_nothing_in_a_room_nobody_called_sloping():
    for a in (d.ground(), dropped("Utility")):                # flat or not said there; and a hall partly open above is a hole, not a drop
        void = [eye.Hole("Bathroom", (2.9, 2.0), SECTION, (5.1, 0.0))]
        before, now = (li.lines(house(a, doors=DOOR, seen_g=[f(2.4, "Garage", "Kitchen")], seen_f=void)) for f in (high, looked))
        assert before == now


def test_what_a_person_says_of_the_drop():
    seen = [looked(2.4, "Garage"), high(2.4, "Kitchen", "Utility")]
    first = run(read(dropped("Garage"), doors=DOOR, seen=seen))
    asked, = (q for q in first.open if q.id == "drop")
    assert len(asked.spots) == 1
    yes, no = (run(read(dropped("Garage"), doors=DOOR, seen=seen), said={asked.spots[0].place: x}) for x in ("yes", "no"))
    x = get(yes.lines, G, li.ROOM_WALLS, "Garage")
    assert (x.quantity, x.basis) == (pytest.approx(40.83, rel=0.01), Basis.SAID)
    assert not any(x.what == "Garage" and x.item == li.ROOM_WALLS for x in no.lines) and "drop" not in {q.id for q in no.open}
    assert li.ALL_MORE in get(no.lines, G, li.CEILING, "Garage").how                                 # W1.522: at least the plan under it
    assert ("Walls up to a ceiling that slopes, and what the slope adds to that ceiling", text("slopes")) in {(x.name, x.why) for x in needs.left_out(no.both[0])}


def test_two_rooms_with_a_drop_are_one_question_with_two_places():
    w = run(read(dropped("Garage", "Utility"), seen=[looked(2.4, "Garage", "Utility", "Kitchen")]))
    asked, = (q for q in w.open if q.id == "drop")
    assert len(asked.spots) == 2


@pytest.mark.parametrize("by", ["section", "answer"])
def test_a_room_that_slopes_has_no_lining_and_its_wall_goes_up_to_the_flat_ceiling_beside_it(by):       # (6.0 + 4.10) x 2.4 = 24.24
    seen, asks = ([high(2.4), eye.Ceiling(("Garage",), "sloping or stepped", SECTION)], ()) if by == "section" else ([high(2.4)], (ask(1, ak.CEILING, "sloping", rooms=((G, "Garage"),)),))
    held = one(seen=seen, asks=asks)
    assert set(areas(held)) == {(li.ROOM_WALLS, OPEN), (li.ROOM_WALLS, "Utility"), (li.ROOM_WALLS, ALL), (li.WALL_GROSS, BAND), (li.WALL_NET, BAND)}
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(24.24)
    assert text("slopes") in get(li.lines(held), G, li.ROOM_WALLS, ALL).questions and whole(held, "wall_two") and not whole(held, "wall_wait")
    assert any(x.name == "Walls up to a ceiling that slopes, and what the slope adds to that ceiling" for x in needs.left_out(held))


def test_a_stair_and_a_room_open_to_the_floor_above_have_no_wall_area_and_the_total_says_more_may_be_there():
    a = d.ground()
    a["rooms"]["R2"]["ceiling"] = "none"
    held = one(a, seen=[high(2.4)])
    assert (li.ROOM_WALLS, "Utility") not in areas(held) and "more may be there" in get(li.lines(held), G, li.ROOM_WALLS, ALL).how
    assert areas(held)[li.WALL_GROSS, BAND] == pytest.approx(24.24)      # the stair's walls stand under the same ceiling
    void = [eye.Hole("Bathroom", (2.9, 6.0), SECTION, (5.1, 0.0))]
    held = house(seen_g=[high(2.4)], seen_f=void)
    assert (li.ROOM_WALLS, "Garage") not in areas(held) and text("all_open") in get(li.lines(held), G, li.ROOM_WALLS, ALL).questions


# ---- the openings -------------------------------------------------------------------------------------------

def test_an_opening_with_no_height_is_left_in_and_said():
    more = d.doors(DOOR["doors"][0], d.door(2, "P", (5.05, 5.0), hole_h=[None, "missing"]))
    got = li.lines(one(doors=more, seen=[high(2.4)]))
    for item, what, m2 in ((li.WALL_NET, BAND, 22.35), (li.ROOM_WALLS, "Garage", 40.83)):
        x = get(got, G, item, what)
        assert x.quantity == pytest.approx(m2) and "less 1.89 m2 for 1 opening(s); the " in x.how and "is not known, so it is still in it: too large" in x.how


def test_a_door_in_doubt_doubts_the_areas_on_both_its_sides_and_no_other_wall():
    doubted = d.doors(d.door(1, "P", (5.05, 3.0), doubts=["no swing is drawn"]))
    asked = text("door", "no swing is drawn")
    got = {(x.item, x.what) for x in li.lines(one(doors=doubted, seen=[high(2.4)])) if x.item in AREAS and asked in x.questions}
    assert got == {(li.ROOM_WALLS, OPEN), (li.ROOM_WALLS, "Garage"), (li.ROOM_WALLS, ALL), (li.WALL_NET, BAND)}


def test_an_outside_door_in_doubt_touches_no_inside_wall():
    loose = d.doors(loose=[{"mark": "D9", "at": [6.5, -0.5], "hole": [1.0, 2.1]}])
    got = li.lines(one(doors=loose, seen=[high(2.4), high(2.4, walls=True)]))
    assert get(got, G, li.WALL_NET).basis is Basis.BY_EYE and get(got, G, li.ROOM_WALLS, "Garage").quantity == pytest.approx(42.72 - 2.1)


def test_a_door_taller_than_the_height_a_sheet_prints_for_the_walls_stays_in_the_count_as_a_question():
    held = one(doors=DOOR, seen=[high(2.0, walls=True)])      # both are read on a sheet: neither gives way by itself
    got = li.lines(held)
    assert held.refused == [] and get(got, G, li.INSIDE_DOOR).quantity == 1 and any("taller than the height" in q for q in get(got, G, li.INSIDE_DOOR).questions)
    assert get(got, G, li.WALL_NET).quantity == pytest.approx(20.2) and "the height of 1 door is not known" in get(got, G, li.WALL_NET).how


# ---- what is given wrong, and what an answer moves -----------------------------------------------------------

@pytest.mark.parametrize("number", [24.0, 0.24])
def test_a_height_that_can_be_none_is_not_used_and_no_room_or_wall_is_lost(number):
    held = one(seen=[high(number), high(number, walls=True)])
    assert held.refused == [] and not areas(held) and len(held.model.rooms) == 3
    assert any(f"{number:.3f} m" in x.text and "is not used" in x.text for x in whole(held, "no_effect"))


def test_a_height_for_a_room_that_is_not_there_is_said():
    assert any("no room for it was found: Study" in x.text for x in whole(one(seen=[high(2.4, "Study")]), "no_effect"))


@pytest.mark.parametrize("seen", [[high(2.4), high(2.5)], [high(2.4, "Garage"), high(2.5, (6.5, 3.0))], [high(2.4, walls=True), high(2.5, walls=True)], [high(2.4, "Garage", walls=True)]])
def test_two_heights_for_one_thing_stop_the_run(seen):
    with pytest.raises(ValueError, match="more than one height"):
        one(seen=seen)


def test_a_space_an_answer_parts_keeps_the_height_given_for_the_whole():
    # parted at x = 2.1: walls of 8.1 m round the kitchen; both parts 2.7 m high, not the storey's 2.4
    held = one(seen=[high(2.4), high(2.7, "Kitchen")], asks=(ask(4, ak.SPLIT, "two", rooms=((G, "Kitchen"),), corner=(2.1, 3.9)),))
    got = li.lines(held)
    assert areas(held)[li.ROOM_WALLS, "Kitchen"] == pytest.approx(8.1 * 2.7)
    assert areas(held)[li.ROOM_WALLS, "Dining Room"] == pytest.approx(get(got, G, li.PERIMETER, "Dining Room").quantity * 2.7, abs=0.01)


def test_a_wall_an_answer_takes_off_the_length_comes_off_the_areas_too():
    look = an.Seen(G, "Which wall counts?", (li.INSIDE_WALL,), ("P",), (qs.Choice("off", "None", qs.LESS, less=("P",)), qs.Choice("on", "This")))
    w = run(read(doors=DOOR, seen=[high(2.4)]), seen=[look], said={look.place: "off"})
    assert [get(w.lines, G, x).quantity for x in (li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET)] == [pytest.approx(4.1), pytest.approx(9.84), pytest.approx(9.84)]


def test_two_readings_with_one_height_are_compared_by_their_areas():
    shorter = [replace(x, answers=d.upper()) for x in read(doors=DOOR, seen=[high(2.4)])]
    same, other = (run(read(doors=DOOR, seen=[high(2.4)]), x) for x in (None, shorter))
    assert not any(text("differ") in x.questions for x in same.lines) and text("differ") in get(other.lines, G, li.WALL_GROSS).questions


# ---- the command ---------------------------------------------------------------------------------------------

def test_the_command_reads_the_heights_from_the_house_file_and_its_checks_hold(tmp_path: Path):
    house_, setting, saved = drawn_house(tmp_path)
    setting["storeys"][0]["by_eye"] = [{"kind": "height", "of": "ceiling", "number": 2.4, "sheet": "S-1", "page": 3, "how": '"2400 floor to ceiling"'},
                                       {"kind": "height", "of": "ceiling", "rooms": ["Garage"], "number": 2.7, "sheet": "S-1", "page": 3, "how": '"2700"'},
                                       {"kind": "height", "of": "walls", "number": 3.0, "sheet": "S-2", "page": 1, "how": '"studs 3000 high"'}]
    house_.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    assert got["missed_marks"] == []
    line = {(x["storey"], x["item"], x["what"]): x for x in got["lines"]}
    assert line[G, li.WALL_GROSS, BAND]["quantity"] == pytest.approx(30.3) and line[G, li.WALL_GROSS, BAND]["nrm1"] == "2.7.1"
    assert line[G, li.ROOM_WALLS, "Garage"]["quantity"] == pytest.approx(17.8 * 2.7) and 'S-1, page 3 (read by eye: "2700")' in line[G, li.ROOM_WALLS, "Garage"]["sources"]
    assert not any(x["storey"] == F and x["item"] in AREAS for x in got["lines"])
