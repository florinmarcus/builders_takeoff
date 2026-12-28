"""Wall areas from a height read on a sheet (W1.293; architecture/design/quantities.md, "Wall areas"). The house is drawn in `joblist_house.py`; every sum by hand."""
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

def test_a_room_s_own_height_wins_and_then_the_walls_wait_with_one_question():
    held = one(doors=DOOR, seen=[high(2.7, "Garage"), high(2.4)])
    assert areas(held) == pytest.approx({(li.ROOM_WALLS, OPEN): 50.91, (li.ROOM_WALLS, "Utility"): 19.2, (li.ROOM_WALLS, "Garage"): 17.8 * 2.7 - 1.89, (li.ROOM_WALLS, ALL): 116.28}, rel=0.01)
    assert whole(held, "wall_wait") and not whole(held, "level")
    assert ("Inside walls, area", None) in {(x.name, x.storey) for x in needs.not_measured(li.lines(held), (G,))}


def test_a_storey_with_a_height_for_one_room_only_says_the_others_are_missing():
    held = one(seen=[high(2.4, "Garage")])
    assert areas(held) == pytest.approx({(li.ROOM_WALLS, "Garage"): 42.72, (li.ROOM_WALLS, ALL): 42.72})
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


@pytest.mark.parametrize("seen", [[high(2.4), high(2.7, "Garage")], [high(2.4, "Garage")], [high(2.4), eye.Ceiling(("Garage",), "sloping or stepped", SECTION)]])
def test_walls_that_wait_are_asked_about_once_on_the_page_and_their_length_stands(seen):
    before, w = run(read(doors=DOOR)), run(read(doors=DOOR, seen=seen))
    asked, = (q for q in w.open if q.id == "wall_wait")
    x = get(w.lines, G, li.INSIDE_WALL)
    assert len(asked.spots) == 1 and asked.lines == (w.lines.index(x) + 1,) and text("wall_wait") in x.questions
    assert (x.quantity, x.basis, x.clear) == (get(before.lines, G, li.INSIDE_WALL).quantity, Basis.CALCULATED, True)
    now = run(read(doors=DOOR, seen=seen), said={asked.spots[0].place: "yes"})
    assert "wall_wait" not in {q.id for q in now.open} and not any(y.item in (li.WALL_GROSS, li.WALL_NET) for y in now.lines)


@pytest.mark.parametrize("by", ["section", "answer"])
def test_no_wall_is_measured_beside_a_sloping_ceiling(by):
    seen, asks = ([high(2.4), eye.Ceiling(("Garage",), "sloping or stepped", SECTION)], ()) if by == "section" else ([high(2.4)], (ask(1, ak.CEILING, "sloping", rooms=((G, "Garage"),)),))
    held = one(seen=seen, asks=asks)
    assert set(areas(held)) == {(li.ROOM_WALLS, OPEN), (li.ROOM_WALLS, "Utility"), (li.ROOM_WALLS, ALL)}
    assert text("slopes") in get(li.lines(held), G, li.ROOM_WALLS, ALL).questions and whole(held, "wall_wait")
    assert any(x.name == "Ceiling and wall areas where the ceiling slopes" for x in needs.left_out(held))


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
        assert x.quantity == pytest.approx(m2) and "less 1.89 m2 for 1 opening(s), and less 1 opening(s) of unknown size" in x.how


def test_a_door_in_doubt_doubts_the_areas_on_both_its_sides_and_no_other_wall():
    doubted = d.doors(d.door(1, "P", (5.05, 3.0), doubts=["no swing is drawn"]))
    asked = text("door", "no swing is drawn")
    got = {(x.item, x.what) for x in li.lines(one(doors=doubted, seen=[high(2.4)])) if x.item in AREAS and asked in x.questions}
    assert got == {(li.ROOM_WALLS, OPEN), (li.ROOM_WALLS, "Garage"), (li.ROOM_WALLS, ALL), (li.WALL_NET, BAND)}


def test_an_outside_door_in_doubt_touches_no_inside_wall():
    loose = d.doors(loose=[{"mark": "D9", "at": [6.5, -0.5], "hole": [1.0, 2.1]}])
    got = li.lines(one(doors=loose, seen=[high(2.4), high(2.4, walls=True)]))
    assert get(got, G, li.WALL_NET).basis is Basis.BY_EYE and get(got, G, li.ROOM_WALLS, "Garage").quantity == pytest.approx(42.72 - 2.1)


def test_a_door_taller_than_the_height_given_stays_in_the_count_as_a_question():
    held = one(doors=DOOR, seen=[high(2.0)])
    got = li.lines(held)
    assert held.refused == [] and get(got, G, li.INSIDE_DOOR).quantity == 1 and any("taller than the height" in q for q in get(got, G, li.INSIDE_DOOR).questions)
    assert get(got, G, li.WALL_NET).quantity == pytest.approx(20.2) and "unknown size" in get(got, G, li.WALL_NET).how


# ---- what is given wrong, and what an answer moves -----------------------------------------------------------

@pytest.mark.parametrize("number", [24.0, 0.24])
def test_a_height_that_can_be_none_is_not_used_and_no_room_or_wall_is_lost(number):
    held = one(seen=[high(number), high(number, walls=True)])
    assert held.refused == [] and not areas(held) and len(held.model.rooms) == 3
    assert any(f"{number:.2f} m" in x.text and "is not used" in x.text for x in whole(held, "no_effect"))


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
