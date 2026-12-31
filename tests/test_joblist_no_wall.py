"""A person says "no, that is no wall": the wall is out, and the rooms beside it are found again (design: architecture/design/questions.md, "A wall that
is none"). Every house is drawn in code; each sum is worked out by hand, from the sizes in `joblist_house.py`, before the code."""
from __future__ import annotations

import json
import math
import random
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from tests import joblist_house as d
from tests.test_joblist import drawn_house
from tests.test_joblist_answers import asked, place_of, random_house, read, run, state
from tests.test_joblist_doubts import (
    ALL,
    FLOORS,
    SEEN,
    SKIRT,
    F,
    G,
    ask,
    get,
    kinds,
    printed,
)

NO = {f"not_new|{G}|Z": "no"}


def box(region, names, x0, x1, y0, y1, south, east, north, west, what="room", ceiling="not said"):
    """A square room: each side as (wall, face)."""
    corners = ((x0, y0), south), ((x1, y0), east), ((x1, y1), north), ((x0, y1), west)
    return {**d.room(region, names, d.loop(*((p, "wall", *side) for p, side in corners)), (x1 - x0) * (y1 - y0), what), "ceiling": ceiling}


def across(low=(), high=("Landing",), y=2.0, thick=0.7):
    """The upper floor, 5.0 x 6.0 m west of its parting wall, with a false wall `thick` metres thick right across that room from `y` up."""
    a = d.upper()
    a["walls"]["Z"] = {**d.wall(((0, y), (d.P, y)), ((0, y + thick), (d.P, y + thick))), "id": "Z"}
    a["rooms"] = {"R1": box("RG1", list(low), 0, 5, 0, y, ("S", "b"), ("P", "a"), ("Z", "a"), ("W", "b")),
                  "R2": box("RG2", list(high), 0, 5, y + thick, 6, ("Z", "b"), ("P", "a"), ("N", "b"), ("W", "b"), "corridor"), "R3": d.east("RG3", "Bathroom")}
    a["names_read"] = [*({"name": n, "at": d.at(1.0, 1.0)} for n in low), *({"name": n, "at": d.at(1.0, 5.0)} for n in high), {"name": "Bathroom", "at": d.at(6.5, 3.0)}]
    return a


def by_stair(real_wall=False):
    """A stair 1.0 m wide along the west wall, the false wall 0.7 m thick east of it; and, with `real_wall`, a true wall 0.1 m thick right beyond."""
    a, x = across(), 1.8 if real_wall else 1.7
    a["walls"]["Z"] = {**d.wall(((1.0, 0), (1.0, 6)), ((1.7, 0), (1.7, 6))), "id": "Z"}
    if real_wall:
        a["walls"]["Q"] = {**d.wall(((1.7, 0), (1.7, 6)), ((1.8, 0), (1.8, 6))), "id": "Q"}
    a["rooms"]["R1"] = box("RG1", [], 0, 1, 0, 6, ("S", "b"), ("Z", "a"), ("N", "b"), ("W", "b"), "stair", "none")
    a["rooms"]["R2"] = box("RG2", ["Landing"], x, 5, 0, 6, ("S", "b"), ("P", "a"), ("N", "b"), ("Q" if real_wall else "Z", "b"), "corridor")
    a["names_read"][0]["at"] = d.at(3.0, 5.0)
    return a


def floors(w, st=G):
    return {x.what: round(x.quantity, 6) for x in w.lines if (x.storey, x.item) == (st, FLOORS)}


def nothing_left_of(w, wall="Z"):
    """No wall, no question and no line of it, in either reading; only the note that it was taken out."""
    return (all((G, wall) not in x.ids for x in w.both) and not any(wall in s.place.split("|")[2].split(",") for q in w.questions if q.id != "wall_out" for s in q.spots if s.place.count("|") > 1)
            and all(set(x.elements) <= {*m.walls, *m.rooms, *m.openings, *m.holes} for m in [w.both[0].model] for x in w.lines) and all(not x.refused for x in w.both))


# ---- the marks, each sum by hand ----------------------------------------------------------------------------

def test_a_false_wall_across_a_room_gives_the_room_back_whole():
    was, now = run(read(across())), run(read(across()), said=NO)
    assert floors(was) == {"Room with no name read": 10.0, "Landing": 16.5, "Bathroom": 17.4, ALL: 43.9}              # 5.0 x 2.0; 5.0 x 3.3
    assert floors(now) == {"Landing": 30.0, "Bathroom": 17.4, ALL: 47.4} and nothing_left_of(now)                    # 5.0 x 6.0
    assert get(now.lines, G, SKIRT, "Landing").quantity == pytest.approx(22.0)                                        # 2 x (5.0 + 6.0)
    assert [(x.what, round(x.quantity, 6)) for x in now.lines if x.item == li.INSIDE_WALL] == [("60 to 120 mm thick", 6.0)]
    assert "no_name" not in {q.id for q in now.questions} and "not_new" not in {q.id for q in now.questions}
    x = get(now.lines, G, FLOORS, "Landing")
    assert x.clear and x.basis is Basis.SAID and "you said: no, that is no wall" in x.how
    assert get(now.lines, G, FLOORS, "Bathroom") == get(run(read(d.upper())).lines, G, FLOORS, "Bathroom")
    assert any(x.name == "A wall left out by your answer" for x in needs.left_out(now.both[0]))


def test_a_false_wall_between_a_stair_and_a_landing_makes_one_space_and_asks_for_the_stair():
    was, now = run(read(by_stair())), run(read(by_stair()), said=NO)
    assert floors(was)["Landing"] == 19.8 and floors(now) == {"Landing": 30.0, "Bathroom": 17.4, ALL: 47.4} and nothing_left_of(now)      # 3.3 x 6.0; 5.0 x 6.0
    assert [s.place for q in now.open if q.id == "stair_in" for s in q.spots] == [f"stair_in|{G}|R1+R2"] and not get(now.lines, G, FLOORS, "Landing").clear


def test_a_false_wall_inside_a_stair_makes_the_stair_larger_and_leaves_the_landing():
    was, now = run(read(by_stair(True))), run(read(by_stair(True)), said=NO)
    assert floors(was) == floors(now) == {"Landing": 19.2, "Bathroom": 17.4, ALL: 36.6} and nothing_left_of(now)       # 3.2 x 6.0
    stair, = (r for r in now.both[0].model.rooms.values() if r.ceiling == "none")
    assert stair.outline_area == pytest.approx(1.7 * 6.0)
    assert {k: v[0] for k, v in state(now).items() if k[1] != li.INSIDE_WALL} == {k: v[0] for k, v in state(was).items() if k[1] != li.INSIDE_WALL}


def test_a_false_wall_that_parts_two_named_rooms_makes_one_space_with_both_names():
    now = run(read(across(("Bedroom",), ("Study",))), said=NO)
    both = "Bedroom + Study (one open space)"
    assert floors(now) == {both: 30.0, "Bathroom": 17.4, ALL: 47.4} and nothing_left_of(now)
    assert [s.place for q in now.open if q.id == "open_plan" for s in q.spots] == [f"open_plan|{G}|R1+R2"]


def test_a_wall_whose_removal_opens_the_house_leaves_a_question_and_no_silent_hole():
    said = {f"not_new|{G}|E": "no"}
    was, now = run(read(d.thick_east(0.7))), run(read(d.thick_east(0.7)), said=said)
    assert floors(was)["Garage"] == 17.4 and floors(now) == {"Kitchen + Dining Room (one open space)": 25.59, "Utility": 4.0, ALL: 29.59} and nothing_left_of(now, "E")
    lost, = (s for q in now.open if q.id == "room_lost" for s in q.spots)
    assert "Garage" in lost.text and "open to the outside" in lost.text and lost.at
    assert {"no_ring", "unfilled"} <= {q.id for q in now.questions} and "open_end" not in {q.id for q in now.questions}
    assert not any(get(now.lines, G, item, ALL).clear for item in (FLOORS, li.CEILING, SKIRT))
    assert not any(x.clear for x in now.lines if x.item == li.OUTSIDE_WALL) and not any(x.item == li.ROUND for x in now.lines)


@pytest.mark.parametrize(("a", "no"), [(across(), NO), (by_stair(), NO), (by_stair(True), NO), (across(("Bedroom",), ("Study",)), NO), (d.thick_east(0.7), {f"not_new|{G}|E": "no"})])
def test_an_answer_taken_back_gives_the_first_list(a, no):
    pair = (read(a),) * 2
    first, steps = an.play(pair, (), (), [an.Answer("not_new", no), an.Answer("not_new", dict.fromkeys(no, "yes"))])
    assert repr(an.play(pair, (), (), [])[0].lines) == repr(first.lines) != repr(steps[0].work.lines)
    assert {k: v[0] for k, v in state(steps[1].work).items()} == {k: v[0] for k, v in state(first).items()}


def turned(a, by=7.0):
    """The storey drawn at an angle on the sheet."""
    c, s = math.cos(math.radians(by)), math.sin(math.radians(by))

    def on(p):
        return [p[0] * c - p[1] * s, p[0] * s + p[1] * c]
    a = d.copy(a)
    for w in a["walls"].values():
        w.update({f: [on(p) for p in w[f]] for f in ("face_a", "face_b")})
    for e in (e for x in a["rooms"].values() for loop in x["loops"] for e in loop):
        e.update({k: on(e[k]) for k in ("from", "to")})
    for n in a["names_read"]:
        n["at"] = d.at(*on((n["at"][0] / 20, -n["at"][1] / 20)))
    return a


def in_the_landing(x0):
    """A false wall 0.7 x 2.0 m in the landing, from y = 2.0 to 4.0: it stands free, or, with `x0` = 0, against the west wall."""
    a, x1 = d.upper(), x0 + 0.7
    a["walls"]["Z"] = {**d.wall(((x0, 2.0), (x0, 4.0)), ((x1, 2.0), (x1, 4.0))), "id": "Z"}
    outer = a["rooms"]["R1"]["loops"][0]
    if x0:
        a["rooms"]["R1"]["loops"].append(d.loop(((x0, 2.0), "wall", "Z", "a"), ((x0, 4.0), "end", "Z", None), ((x1, 4.0), "wall", "Z", "b"), ((x1, 2.0), "end", "Z", None)))
    else:
        west = d.loop(((0, 6), "wall", "W", "b"), ((0, 4.0), "end", "Z", None), ((x1, 4.0), "wall", "Z", "b"), ((x1, 2.0), "end", "Z", None), ((0, 2.0), "wall", "W", "b"), ((0, 0), "wall", "S", "b"))[:-1]
        a["rooms"]["R1"]["loops"][0] = [*outer[:3], *west]
    a["rooms"]["R1"]["outline_m2"] = 28.6                     # 30.0 less 0.7 x 2.0
    a["names_read"][0]["at"] = d.at(4.0, 3.0)
    return a


@pytest.mark.parametrize("x0", [0, 2.0])
def test_a_false_wall_that_stands_in_a_room_gives_its_floor_back_and_the_room_keeps_its_name(x0):
    was, now = run(read(in_the_landing(x0))), run(read(in_the_landing(x0)), said=NO)
    assert (floors(was)["Landing"], floors(now)["Landing"]) == (28.6, 30.0) and nothing_left_of(now)
    assert get(now.lines, G, SKIRT, "Landing").quantity == pytest.approx(22.0) and f"ceiling|{G}|R1" in {s.place for q in now.open for s in q.spots}


@pytest.mark.parametrize("by", [7.0, 33.0, 90.0])
@pytest.mark.parametrize(("a", "want"), [(across(), 30.0), (by_stair(True), 19.2), (in_the_landing(2.0), 30.0)])
def test_a_house_drawn_at_an_angle_gives_the_same_areas(a, want, by):
    now = run(read(turned(a, by)), said=NO)
    assert floors(now)["Landing"] == pytest.approx(want, abs=0.005) and nothing_left_of(now)


def test_a_line_code_drew_that_ended_on_the_false_wall_parts_nothing_any_more():
    """The south part is two spaces by an open line from the south wall to the false wall: with the wall out all three are one."""
    a = across(("Bedroom",))
    a["rooms"]["R1"] = d.room("RG1", ["Bedroom"], d.loop(((0, 0), "wall", "S", "b"), ((2, 0), "open", "G2", None), ((2, 2), "wall", "Z", "a"), ((0, 2), "wall", "W", "b")), 4.0)
    a["rooms"]["R4"] = d.room("RG4", ["Study"], d.loop(((2, 0), "wall", "S", "b"), ((5, 0), "wall", "P", "a"), ((5, 2), "wall", "Z", "a"), ((2, 2), "open", "G2", None)), 6.0)
    a["names_read"].append({"name": "Study", "at": d.at(3.0, 1.0)})
    for i in ("R1", "R4"):
        a["rooms"][i]["outline_basis"] = "assumed"
    a["questions"] = asked("G2, an open line: where does it stand?", "RG1", "RG4")
    now = run(read(a), said=NO)
    assert floors(now)["Bedroom + Landing + Study (one open space)"] == 30.0 and nothing_left_of(now) and "joined" not in {q.id for q in now.questions}


def test_a_space_parted_by_an_answer_is_parted_after_the_wall_is_out():
    asks = [ask(4, ak.SPLIT, "one", rooms=((G, "Landing"),), corner=(0.0, 0.0), along="y")]
    a = in_the_landing(0)
    assert floors(run(read(a), asks=asks, said=NO | {"ask 4": "one"}))["Landing"] == 30.0
    a = d.ground()                                            # the kitchen's false wall stands free; the line runs from the corner at 2.1
    a["walls"]["Z"] = {**d.wall(((3.0, 1.0), (3.0, 3.0)), ((3.7, 1.0), (3.7, 3.0))), "id": "Z"}
    a["rooms"]["R1"]["loops"].append(d.loop(((3.0, 1.0), "wall", "Z", "a"), ((3.0, 3.0), "end", "Z", None), ((3.7, 3.0), "wall", "Z", "b"), ((3.7, 1.0), "end", "Z", None)))
    a["rooms"]["R1"]["outline_m2"] = 25.59 - 1.4
    asks = [ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9))]
    now = run(read(a), asks=asks, said=NO | {"ask 4": "two"})
    assert (floors(now)["Kitchen"], floors(now)["Dining Room"]) == (8.19, 17.4) and nothing_left_of(now)                  # 2.1 x 3.9; 2.9 x 6.0


# ---- all that hung on it follows ----------------------------------------------------------------------------

def test_a_door_in_a_wall_that_is_none_is_not_counted_and_is_asked_about():
    doors = d.doors(d.door(1, "Z", (2.0, 2.35)), d.door(2, "P", (5.05, 4.0), doubts=["two tags"]))
    now = run(read(across(), doors), said=NO)
    assert [x.quantity for x in now.lines if x.item == li.INSIDE_DOOR] == [1] and get(now.lines, G, SKIRT, "Landing").quantity == pytest.approx(22.0 - 0.9)
    lost, = (s for q in now.open if q.id == "inside_door_lost" for s in q.spots)
    assert "Door D1" in lost.text and "you said is no wall" in lost.text
    out = run(read(across(), doors), said=NO | {f"door|{G}|D2": "no"})                      # a door out as well: what is said of it stands on the new room
    assert "no door there" in get(out.lines, G, SKIRT, "Landing").how and "no door there" in get(out.lines, G, SKIRT, "Bathroom").how


def test_the_questions_of_the_reading_follow_the_wall_and_the_rooms():
    a = across()
    a["gaps"] = [{"id": "G1", "from": "Z", "to": None, "start": [5.0, 2.35], "end": None}]
    a["rooms"]["R2"]["printed_m2"] = 30.0                    # the whole is held against it, and fits
    causes = [("G1, a wall's end that stands open: what stands there?", "G1", "RG1"), ("G2, an open line: where does it stand?", "RG1", "RG2"), ("Z and P, strips side by side. Are they one wall?", "Z"),
              ("R2 is 16.50 m2 between its walls and 30.00 m2 printed: an inside wall missed?", "R2"), ("an empty space of 1.00 m2 at (2.00, 2.30) is no room: a shaft?",), ("What nobody foresaw?", "RG2")]
    a["questions"] = [{"id": f"Q{n}", "cause": c, "elements": list(on)} for n, (c, *on) in enumerate(causes)]
    now = run(read(a), said=NO)
    assert not {"open_end", "joined", "space"} & {q.id for q in now.questions}
    assert [(s.text, s.place.split("|")[2]) for q in now.questions if q.id == "reader" for s in q.spots] == [("What nobody foresaw?", "R1+R2")]


def test_a_wall_that_ended_on_it_is_asked_about_where_it_now_stops():
    """A partition from the south wall ends on the false wall: with it out, that end stands open and the three spaces are one."""
    a = across(("Bedroom",), ("Landing",))
    a["walls"]["Q"] = {**d.wall(((2.0, 0), (2.0, 2.0)), ((2.1, 0), (2.1, 2.0))), "id": "Q"}
    a["rooms"]["R1"] = box("RG1", ["Bedroom"], 0, 2, 0, 2, ("S", "b"), ("Q", "a"), ("Z", "a"), ("W", "b"))
    a["rooms"]["R4"] = box("RG4", ["Study"], 2.1, 5, 0, 2, ("S", "b"), ("P", "a"), ("Z", "a"), ("Q", "b"))
    a["names_read"].append({"name": "Study", "at": d.at(3.0, 1.0)})
    now = run(read(a), said=NO)
    assert floors(now)["Bedroom + Landing + Study (one open space)"] == pytest.approx(29.8) and nothing_left_of(now)          # 30.0 less 0.1 x 2.0
    assert [(s.place, s.at) for q in now.open if q.id == "open_end" for s in q.spots] == [(f"open_end|{G}|Q", ((2.05, 2.0),))]


@pytest.mark.parametrize(("area", "basis", "asked_"), [(30.0, Basis.SAID, False), (40.0, Basis.ASSUMED, True)])
def test_the_printed_area_is_laid_beside_the_room_found_again(area, basis, asked_):
    a = across()
    a["rooms"]["R2"] |= {"printed_m2": area, "outline_basis": "assumed"}
    a["questions"] = asked(f"R2 is 16.50 m2 between its walls and {area:.2f} m2 printed: a wall that is none, or in the wrong place?", "R2")
    x = get(run(read(a), said=NO).lines, G, FLOORS, "Landing")
    assert (x.quantity, x.basis, any("30.00 m2 between its walls and 40.00" in q for q in x.questions)) == (30.0, basis, asked_) and not any("16.50" in q for q in x.questions)


def test_a_size_that_did_not_fit_stays_in_doubt_where_the_whole_is_held_against_no_print():
    """Two named rooms and one print: with the wall out nothing says that the whole is right."""
    a = across(("Bedroom",), ("Landing",))
    a["rooms"]["R2"] |= {"printed_m2": 30.0, "outline_basis": "assumed"}
    a["questions"] = asked("R2 is 16.50 m2 between its walls and 30.00 m2 printed: a wall that is none, or in the wrong place?", "R2")
    x = get(run(read(a), said=NO).lines, G, FLOORS, "Bedroom + Landing (one open space)")
    assert x.quantity == 30.0 and x.basis is Basis.ASSUMED and any("16.50" in q for q in x.questions)


def test_a_room_that_rests_on_a_line_code_drew_still_does():
    a = across()
    a["rooms"]["R2"]["loops"][0][2] |= {"kind": "assumed", "id": None, "face": None}
    a["rooms"]["R2"]["loops"][0][2]["from"][1] = a["rooms"]["R2"]["loops"][0][1]["to"][1] = a["rooms"]["R2"]["loops"][0][3]["from"][1] = 5.5
    a["rooms"]["R2"]["loops"][0][2]["to"][1] = 5.5
    a["rooms"]["R2"] |= {"outline_basis": "assumed", "outline_m2": 14.0}
    now = run(read(a), said=NO)
    assert floors(now)["Landing"] == 27.5 and get(now.lines, G, FLOORS, "Landing").basis is Basis.ASSUMED                 # 5.0 x 5.5
    assert "side" in {q.id for q in now.open}


@pytest.mark.parametrize(("low", "high", "want"), [(2.4, 2.4, 2.4 * 22.0), (2.4, 2.7, None)])
def test_a_height_holds_for_the_new_room_only_where_both_parts_had_it(low, high, want):
    seen = [eye.Height(low, SEEN, ("Bedroom",)), eye.Height(high, SEEN, ("Study",)), eye.Ceiling(("Bedroom",), "flat", SEEN)]
    now = run(read(across(("Bedroom",), ("Study",)), seen=seen), said=NO)
    got = [x.quantity for x in now.lines if x.item == li.ROOM_WALLS and x.room]
    assert got == ([] if want is None else [pytest.approx(want)])
    assert f"ceiling|{G}|R1+R2" in {s.place for q in now.open for s in q.spots}              # seen flat over one part only


@pytest.mark.parametrize(("parts", "waits"), [
    ([("Bedroom", 2.4, None), ("Study", 2.7, None)], True),                             # two heights in the one space
    ([("Bedroom", None, None), ("Study", 2.7, None)], True),                            # one part has another height than the bathroom
    ([("Bedroom", None, "sloping or stepped"), ("Study", None, "flat")], True),         # one part slopes
    ([("Bedroom", None, None), ("Study", 2.4, None)], False),                           # nothing speaks against the bathroom's 2.4
    ([("Bedroom", None, None), ("Study", None, None)], False),
])
def test_a_space_found_again_hides_no_slope_and_no_other_height_from_the_wall_beside_it(parts, waits):
    """The bathroom is 2.4 m. The wall between it and the space of the two parts goes by its side alone only where no part says otherwise (W1.364)."""
    seen = [eye.Height(2.4, SEEN, ("Bathroom",))]
    for name, high, ceiling in parts:
        seen += ([eye.Height(high, SEEN, (name,))] if high else []) + ([eye.Ceiling((name,), ceiling, SEEN)] if ceiling else [])
    now = run(read(across(("Bedroom",), ("Study",)), seen=seen), said=NO)
    assert ([x.quantity for x in now.lines if x.item == li.WALL_GROSS] == []) == waits and ("wall_side" in {q.id for q in now.open}) != waits
    assert ("wall_wait" in {q.id for q in now.open}) == waits


@pytest.mark.parametrize(("words", "bedroom", "study", "goes"), [        # a printed height against a drop or slope seen (W1.366)
    (("sloping or stepped",) * 2, (2.4, True), (2.4, True), "drop"),      # each part has it: the whole has it
    (("sloping or stepped",) * 2, (2.4, True), (2.7, True), "slopes"),    # two heights: no height for the whole, and the drop seen is not lost
    (("sloping or stepped",) * 2, (2.4, True), (2.4, False), "slopes"),   # the study's is the storey's, printed for no room: its slope stands, and so the whole's
    (("sloping or stepped",) * 2, (2.4, True), (None, False), "slopes"),
    (("sloping or stepped", "flat"), (2.4, True), (2.4, True), "drop"),
])
def test_a_drop_seen_in_one_part_is_never_lost_in_the_space_found_again(words, bedroom, study, goes):
    a = across(("Bedroom",), ("Study",))
    for i, word in zip(("R1", "R2"), words, strict=True):
        a["rooms"][i]["ceiling"] = word
    seen = [eye.Height(m, SEEN, (name,), printed=(name,) if both else ()) for name, (m, both) in (("Bedroom", bedroom), ("Study", study)) if m]
    now = run(read(a, seen=seen), said=NO)
    about = {x.kind for x in now.both[0].doubts if x.kind in ("drop", "slopes", "ceiling") and any("Bedroom" in now.both[0].model.rooms[i].names for i in x.about if i in now.both[0].model.rooms)}
    assert about == {goes} and any(x.item == li.ROOM_WALLS and "Bedroom" in x.what for x in now.lines) is (goes == "drop")


def test_what_was_said_of_one_part_is_not_said_of_the_whole():
    said = {f"ceiling|{G}|R1": "flat", f"ceiling|{G}|R3": "flat"}
    now = run(read(across()), said=NO | said)
    assert not get(now.lines, G, li.CEILING, "Landing").clear and get(now.lines, G, li.CEILING, "Bathroom").clear
    assert get(run(read(across()), said=NO | said | {f"ceiling|{G}|R1+R2": "flat"}).lines, G, li.CEILING, "Landing").clear


def test_a_question_seen_by_eye_stays_on_the_room_its_part_went_into():
    seen = [an.Seen(G, "Is this one room?", (FLOORS,), ("R2",)), an.Seen(G, "Is this wall right?", (li.INSIDE_WALL,), ("Z",))]
    now = run(read(across()), seen=seen, said=NO)
    assert {x.what for x in now.lines if "Is this one room?" in x.questions} == {"Landing", ALL} and not any("Is this wall right?" in x.questions for x in now.lines)


def test_a_place_the_false_wall_alone_filled_is_a_space_with_no_name():
    """Between two true walls: the false wall, 0.7 m, was all there was."""
    a = by_stair(True)
    a["walls"]["T"] = {**d.wall(((0.9, 0), (0.9, 6)), ((1.0, 0), (1.0, 6))), "id": "T"}
    a["rooms"]["R1"] = box("RG1", ["Store"], 0, 0.9, 0, 6, ("S", "b"), ("T", "a"), ("N", "b"), ("W", "b"))
    a["names_read"].append({"name": "Store", "at": d.at(0.5, 3.0)})
    now = run(read(a), said=NO)
    assert floors(now) == {"Store": 5.4, "Landing": 19.2, "Bathroom": 17.4, "Room with no name read": 4.2, ALL: 46.2} and nothing_left_of(now)
    assert "no_name" in {q.id for q in now.open}


# ---- two readings ---------------------------------------------------------------------------------------------

def test_the_wall_goes_from_both_readings_and_nothing_is_asked_twice():
    b = across(thick=0.71)
    b["rooms"] = {{"R1": "R2", "R2": "R1", "R3": "R3"}[i]: x for i, x in b["rooms"].items()}                # the second reading numbers its rooms otherwise
    now = run(read(across()), read(b), NO)
    assert floors(now)["Landing"] == 30.0 and nothing_left_of(now) and all(len(x.model.walls) == 5 for x in now.both)
    assert not {"differ", "only_second", "second"} & {q.id for q in now.questions} and all(r.agrees for r in now.rows) and not now.extra
    assert [len(q.spots) for q in now.open if q.id == "ceiling"] == [2]


@pytest.mark.parametrize("who", [0, 1])
def test_a_false_wall_one_reading_alone_has_comes_out_and_the_two_agree(who):
    pair = [read(across()), read(d.upper())][::-1 if who else 1]
    was = run(*pair)
    place = place_of(was, "not_new")
    now = run(*pair, {place: "no"})
    assert floors(now) == {"Landing": 30.0, "Bathroom": 17.4, ALL: 47.4} and all(r.agrees for r in now.rows) and not now.extra
    assert [len(q.spots) for q in now.open if q.id == "ceiling"] == [2] and "not_new" not in {q.id for q in now.open}


@pytest.mark.parametrize("who", [0, 1])
def test_a_thin_wall_the_other_reading_has_there_is_no_part_of_the_answer_and_is_asked_about(who):
    """One reading has a shape 0.7 m thick, the other a wall 0.1 m thick inside it: only the shape was asked about. A real wall is not lost in silence."""
    names = (("Bedroom",), ("Landing",))
    thin = across(*names, y=2.3, thick=0.1)
    pair = [read(across(*names)), read(thin)][::-1 if who else 1]
    was = run(*pair)
    now = run(*pair, {place_of(was, "not_new"): "no"})
    assert [(G, "Z") in x.ids for x in now.both] == [bool(who), not who]
    assert {"differ"} <= {q.id for q in now.open} and not get(now.lines, G, FLOORS, ALL).clear and not any(x.clear for x in now.lines if x.item == li.INSIDE_WALL)


def test_a_storey_above_keeps_its_own_walls():
    pair = [h.Reading(G, across(), d.doors(), 50, "P-1"), h.Reading(F, across(), d.doors(), 50, "P-1")]
    now = run(pair, said=NO)
    assert floors(now, G)["Landing"] == 30.0 and floors(now, F)["Landing"] == 16.5


# ---- what always holds, on houses drawn at random -------------------------------------------------------------

def with_false_wall(a, by, name="Z", least=2.0):
    """The reading with a false wall 0.7 m thick right across one of its rooms, or None when no room is long enough."""
    a = d.copy(a)
    tall = [i for i, x in a["rooms"].items() if len(x["loops"][0]) == 4 and x["loops"][0][3]["from"][1] - x["loops"][0][0]["from"][1] > least]
    if not tall:
        return None
    i = by.choice(tall)
    x = a["rooms"][i]
    south, east, north, west = x["loops"][0]
    (x0, y0), (x1, y1) = south["from"], north["from"]
    y = round(by.uniform(y0 + 0.5, y1 - 1.2), 2)
    a["walls"][name] = {**d.wall(((x0, y), (x1, y)), ((x0, y + 0.7), (x1, y + 0.7))), "id": name}
    low, high = (box(x["region"], x["names"], x0, x1, *ys, *sides, x["is"]) for ys, sides in (
        ((y0, y), ((south["id"], south["face"]), (east["id"], east["face"]), (name, "a"), (west["id"], west["face"]))), ((y + 0.7, y1), ((name, "b"), (east["id"], east["face"]), (north["id"], north["face"]), (west["id"], west["face"])))))
    label = next((n for n in a["names_read"] if n["name"] in x["names"]), None)
    keep_low = label is None or -label["at"][1] / 20 < y
    if label and y <= -label["at"][1] / 20 <= y + 0.7:
        label["at"] = d.at((x0 + x1) / 2, y0 + 0.2)
        keep_low = True
    (high if keep_low else low)["names"] = []
    new = f"R{len(a['rooms']) + 1}"
    (high if keep_low else low)["region"] = f"RG{len(a['rooms']) + 1}"
    a["rooms"][i], a["rooms"][new] = (low, high) if keep_low else (high, low)
    return a


@pytest.mark.parametrize("seed", range(24))
def test_the_list_is_that_of_the_house_drawn_without_the_false_wall(seed):
    by = random.Random(seed)
    one = None
    while one is None:                                        # until a house has a room long enough
        pair, asks = random_house(by)
        true, false = ([[replace(r, answers=r.answers | {"questions": []}) for r in x] for x in pair] for _ in (0, 1))
        seat = by.getrandbits(32)
        one, two = (with_false_wall(x[0].answers, random.Random(seat)) for x in true)
    false[0][0], false[1][0] = replace(false[0][0], answers=one), replace(false[1][0], answers=two)
    want, was, got = an.work(true, asks), an.work(false, asks), an.work(false, asks, (), NO)

    def numbers(w):
        return sorted((x.storey, x.item, x.what, round(x.quantity, 3), x.apart) for x in w.lines)
    assert numbers(got) == numbers(want) != numbers(was) and nothing_left_of(got)
    assert sorted(kinds(got.both[0])) == sorted([*kinds(want.both[0]), "wall_out"])
    assert repr(an.work(false, asks).lines) == repr(was.lines)


def test_a_space_run_together_and_then_parted_by_an_answer_keeps_the_height_both_rooms_had():
    """The L of the ground floor, the false wall across its foot from x = 1.0 to 1.7: 1.0 x 3.9 and 3.3 x 6.0 - 0.4 x 2.1. The answer parts it at x = 2.1."""
    a = d.ground()
    a["walls"]["Z"] = {**d.wall(((1.0, 0), (1.0, 3.9)), ((1.7, 0), (1.7, 3.9))), "id": "Z"}
    a["rooms"]["R1"] = box("RG1", ["Kitchen"], 0, 1, 0, 3.9, ("S", "b"), ("Z", "a"), ("V", "a"), ("W", "b"), ceiling="flat")
    a["rooms"]["R4"] = {**d.room("RG4", ["Dining Room"], d.loop(((1.7, 0), "wall", "S", "b"), ((5, 0), "wall", "P", "a"), ((5, 6), "wall", "N", "b"), ((2.1, 6), "wall", "U", "a"),
                                                               ((2.1, 3.9), "wall", "V", "a"), ((1.7, 3.9), "wall", "Z", "b")), 18.96), "ceiling": "flat"}
    a["names_read"][0]["at"] = d.at(0.5, 2.0)
    asks = [ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9))]
    now = run(read(a, seen=[eye.Height(2.4, SEEN, ("Kitchen", "Dining Room"))]), asks=asks, said=NO | {"ask 4": "two"})
    assert (floors(now)["Kitchen"], floors(now)["Dining Room"]) == (8.19, 17.4)                                                       # 2.1 x 3.9; 2.9 x 6.0
    assert {x.what for x in now.lines if x.item == FLOORS and "no wall" in x.how} == {"Kitchen", "Dining Room"}                       # said on both halves
    walls = {x.what: round(x.quantity, 6) for x in now.lines if x.item == li.ROOM_WALLS}
    assert (walls["Kitchen"], walls["Dining Room"]) == pytest.approx((19.44, 33.36), abs=0.005)         # (2.1 + 2.1 + 3.9) and (2.9 + 6.0 + 2.9 + 2.1) x 2.4; wall ends reach 0.3 mm into the next


# ---- the command --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("storey", [across(("Bedroom",)), across()])
def test_the_command_takes_the_wall_out_with_all_its_checks_held(tmp_path, storey):
    house, setting, saved = drawn_house(tmp_path)
    path = saved("false.json", storey)
    doors = saved("no_doors.json", d.doors(d.door(1, "P", (5.05, 1.0))))
    setting = {**setting, "asks": [], "storeys": [{**setting["storeys"][0], "readings": [[path, doors]] * 2}]}
    given = {"answers": [{"question": "not_new", "spots": NO}]}

    def listed(out, *answers):
        house.main(Path(saved("house.json", setting)), tmp_path / out, *answers)
        got = json.loads((tmp_path / out / "list.json").read_text())
        assert got["missed_marks"] == []
        return got
    was, now = listed("was"), listed("now", Path(saved("a.json", given)))
    assert next(x["quantity"] for x in now["lines"] if (x["item"], x["what"]) == (FLOORS, ALL)) == pytest.approx(47.4)
    assert len(now["walls"]) == len(was["walls"]) - 1 and any(x["by"] == "your answers" and x["item"] == li.INSIDE_WALL for x in now["changes"])


def test_a_void_in_a_room_joined_with_the_next_is_asked_about_once_and_the_space_stays_assumed():
    """W1.336, W1.349: the void's question stands in for no other doubt of the space."""
    a = across(low=("Store",))
    a["rooms"]["R2"]["outline_basis"] = "assumed"
    a["voids"] = [{"space": "RG2", "what": "the word void is printed in it", "at": [2.5, 4.5]}]
    a["questions"].append({"id": "Q99", "cause": "RG2 (Landing), 16.50 m2: a void. Part of this space looks like a void: is there floor there?", "elements": ["RG2"]})
    held = h.hold([h.Reading(F, a, d.doors(), 50, "P-1")], without=[(F, "Z")])
    room, = (r for r in held.model.rooms.values() if "Landing" in r.names)
    assert set(room.names) == {"Store", "Landing"}
    on = [x.kind for x in held.doubts if room.id in x.about]
    assert on.count("void_in") == 1 and "reader" in on and "side" not in on and room.outline_basis is Basis.ASSUMED
