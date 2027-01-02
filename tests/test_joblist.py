"""The list of a whole house from its BIM model (W1.272; architecture/design/quantities.md). The house is drawn in `joblist_house.py`; numbers by hand."""
from __future__ import annotations

import json
import math
import random
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn, rules
from bim.bimmodel import geometry as g
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist import places as pl
from bim.joblist.compare import changed, compare, pair_rooms
from bim.joblist.doubts import Doubt, text
from bim.reader.job.second_space import CROSS, WORD
from tests import joblist_house as d

SEEN = Source("S-1", 1, "read by eye: a section")
G, F = "Ground floor", "First floor"
DIFFER = text("differ")
HELD: list[h.Held] = []                                       # the last run's, for what is asked of more than its lines


def readings(ground=None, upper=None, g_doors=None, f_doors=None, seen_g=(), seen_f=(), **more):
    return [h.Reading(G, ground or d.ground(), g_doors or d.doors(), 50, "P-1", seen=tuple(seen_g), **more),
            h.Reading(F, upper or d.upper(), f_doors or d.doors(), 50, "P-1", seen=tuple(seen_f), **more)]


def lines(rs, asks=()):
    held = h.hold(rs, asks)
    assert held.refused == []
    HELD[:] = [held]
    return held.model, li.lines(held)


def get(lines_, storey, item, what=None):
    found = [x for x in lines_ if x.storey == storey and x.item == item and what in (None, x.what)]
    assert len(found) == 1, [(x.storey, x.item, x.what) for x in lines_]
    return found[0]


# ---- what each line is --------------------------------------------------------------------------------------

def test_floor_by_room_and_in_total():
    m, got = lines(readings())
    assert get(got, G, li.FLOOR, "Kitchen + Dining Room (one open space)").quantity == pytest.approx(25.59)
    assert get(got, G, li.FLOOR, "Garage").quantity == pytest.approx(17.4)
    assert get(got, G, li.FLOOR, li.TOTAL).quantity == pytest.approx(46.99)
    assert get(got, F, li.FLOOR, li.TOTAL).quantity == pytest.approx(47.4)
    assert get(got, li.HOUSE, li.FLOOR, li.TOTAL).quantity == pytest.approx(94.39)
    assert all(x.elements and set(x.elements) <= {*m.rooms, *m.walls, *m.openings} and x.sources for x in got)


def test_a_ceiling_nobody_drew_is_a_question_and_the_floor_is_sure():
    _, got = lines(readings())
    assert get(got, G, li.FLOOR, "Garage").clear
    x = get(got, G, li.CEILING, "Garage")
    assert (x.quantity, x.basis, x.questions) == (pytest.approx(17.4), Basis.ASSUMED, (text("ceiling"),))


@pytest.mark.parametrize(("printed", "why"), [
    (11.0, "to a head height, or the space runs on into the next room"), (17.0, "it fits"), (24.0, "a false wall cuts the room"), (30.0, "one print for two rooms")])
def test_a_floor_in_doubt_is_our_outline_with_its_question_and_the_print_is_only_said(printed, why):
    def of(m2):
        a = d.ground()
        a["rooms"]["R3"] |= {"outline_basis": "assumed", "printed_m2": m2}
        _, got = lines(readings(ground=a))
        return {x.item: x for x in got if x.storey == G and x.what == "Garage"}, get(got, G, li.FLOOR, li.TOTAL).quantity
    (bare, total), (got, with_print) = of(None), of(printed)
    floor = got[li.FLOOR]
    assert (floor.quantity, floor.basis, with_print) == (pytest.approx(17.4), Basis.ASSUMED, total), why
    assert floor.questions == bare[li.FLOOR].questions != ()
    assert f"prints {printed:.2f} m2, and inside the walls it is 17.40 m2" in floor.how
    assert {i: (x.quantity, x.basis) for i, x in got.items()} == {i: (x.quantity, x.basis) for i, x in bare.items()}       # ceiling and skirting too


def test_perimeter_is_less_each_door_on_both_its_sides():
    # round the garage 2 x (2.9 + 6.0) = 17.8; round the L 2 x (5.0 + 6.0) = 22.0; one 0.9 m door between them
    _, got = lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 3.0)))))
    assert get(got, G, li.PERIMETER, "Garage").quantity == pytest.approx(16.9)
    assert get(got, G, li.PERIMETER, "Kitchen + Dining Room (one open space)").quantity == pytest.approx(21.1)
    assert get(got, G, li.PERIMETER, "Utility").quantity == pytest.approx(8.0)


def test_doors_are_grouped_by_size_and_inside_or_outside():
    out = {"wall": "S", "at": [6.5, -0.15], "hole": [1.0, 2.1], "mark": "D9"}
    _, got = lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 1.0)), d.door(2, "P", (5.05, 3.0)), d.door(3, "U", (2.05, 5.0), 0.8), outside=[out])))
    assert [(x.item, x.what, x.quantity, nrm.section(x)) for x in got if x.unit == "nr"] == [
        (li.INSIDE_DOOR, "single leaf 726 x 2040 mm", 1, "2.8.1"), (li.INSIDE_DOOR, "single leaf 826 x 2040 mm", 2, "2.8.1"),
        (li.OUTSIDE_DOOR, "opening 1000 x 2100 mm, as the schedule prints it", 1, "2.6.2")]


def test_a_door_in_doubt_and_a_loose_tag_are_questions():
    loose = {"mark": "D9", "at": [6.5, -0.5], "hole": [1.0, 2.1]}
    _, got = lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 1.0), doubts=["two tags stand by it"]), loose=[loose])))
    assert [(x.item, x.clear) for x in got if x.unit == "nr"] == [(li.INSIDE_DOOR, False), (li.OUTSIDE_DOOR, False)]
    assert not get(got, G, li.PERIMETER, "Garage").clear


def test_wall_lengths_by_thickness_and_round_the_house():
    # inside, along the middle: 6.0 + (2.05 + 2.05); outside ring 8.3 x 6.3 along the middle, 8.6 x 6.6 outside
    _, got = lines(readings())
    assert get(got, G, li.INSIDE_WALL).what == "60 to 120 mm thick"
    assert get(got, G, li.INSIDE_WALL).quantity == pytest.approx(6.0 + 2.05 + 2.05, abs=0.01)
    assert get(got, G, li.OUTSIDE_WALL).quantity == pytest.approx(29.2)
    assert get(got, G, li.ROUND).quantity == pytest.approx(30.4)


def test_a_ring_that_does_not_close_is_a_rough_length_and_the_outside_face_is_not_measured():
    broken = d.ground()
    del broken["walls"]["E"]
    broken["rooms"].pop("R3")
    broken["names_read"].pop()
    _, got = lines(readings(ground=broken))
    x = get(got, G, li.OUTSIDE_WALL)
    assert x.quantity == pytest.approx(8.3 + 8.3 + 6.3) and not x.clear and any(q.startswith(text("no_ring")) for q in x.questions)
    assert [(n.name, n.storey) for n in needs.not_measured(got, (G, F)) if "round the outside" in n.name] == [("Outside walls, length round the outside face", G)]


def test_a_stair_a_scrap_and_a_refused_wall_are_questions_never_lines():
    a = d.ground()
    a["rooms"]["R2"]["ceiling"] = "none"
    a["walls"]["X"] = {**d.wall(((3.0, 1.0), (3.0, 2.0)), ((3.02, 1.0), (3.02, 2.0))), "id": "X"}       # 20 mm thick: refused
    held = h.hold(readings(ground=a))
    got = li.lines(held)
    assert len(held.refused) == 1 and "thickness" in held.refused[0]
    assert "Utility" not in {x.what for x in got}
    causes = [q.cause for q in held.model.questions.values()]
    assert text("stair") in causes and any("could not be held" in c for c in causes)


@pytest.mark.parametrize("thick, than", [(0.7, "more"), (1.34, "more"), (0.061, "less")])
def test_a_wall_too_thick_or_too_thin_to_be_new_is_held_and_asked_about_with_the_room_beside_it(thick, than):
    a = d.thick_east(thick)                                   # the plan does not say new or existing: it may be either (W1.299, W1.578)
    held = h.hold(readings(ground=a))
    assert held.refused == [] and any(w.thickness == pytest.approx(thick) and w.status is None for w in held.model.walls.values())
    assert get(li.lines(held), G, li.FLOOR, "Garage").quantity == pytest.approx(17.4)
    said = [x.text for x in held.doubts if x.kind == "not_new"]
    assert said == [text("not_new", f"{thick:.3f}", than)] and said[0] in [q.cause for q in held.model.questions.values()]


def uneven_east(by=0.008):
    """The ground floor, its outside wall by the garage `by` metres thicker at one end, and what the reading saved of it."""
    a = d.ground()
    (x, y), far = a["walls"]["E"]["face_a"]
    a["walls"]["E"]["face_a"] = [[x + by, y], far]
    if by:
        a["questions"].append({"id": "Q9", "cause": rules.UNEVEN, "elements": ["E"]})
    return a


def test_a_slightly_uneven_wall_is_one_question_on_the_wall_and_the_room_beside_it():
    was, now = [li.lines(h.hold(readings(ground=uneven_east(by)))) for by in (0, 0.008)]
    held = h.hold(readings(ground=uneven_east()))
    assert [q.cause for q in held.model.questions.values()].count(rules.UNEVEN) == 1 == sum(x.text == rules.UNEVEN for x in held.doubts)
    here = {(x.item, x.what) for x in now if x.storey == G and rules.UNEVEN in x.questions}
    assert {(li.FLOOR, "Garage"), (li.PERIMETER, "Garage"), (li.OUTSIDE_WALL, "all"), (li.ROUND, "all"), (li.FLOOR, li.TOTAL)} <= here
    assert not any(what in ("Utility", "Kitchen + Dining Room (one open space)") for _, what in here)                 # the rooms the wall is no side of
    assert get(was, G, li.FLOOR, "Garage").clear and not get(now, G, li.FLOOR, "Garage").clear
    assert all(x.clear or x.questions or x.waits or x.basis is Basis.BY_EYE for x in now)                             # no line in doubt is silent


def test_an_uneven_wall_is_asked_about_though_the_reading_saved_no_question():
    a = uneven_east()
    a["questions"] = []
    held = h.hold(readings(ground=a))
    assert rules.UNEVEN in get(li.lines(held), G, li.FLOOR, "Garage").questions


def test_a_wall_thinner_than_the_least_by_its_sheets_grid_is_held_and_asked_about():
    a = d.ground()                                            # W1.354: the saved reading carries the grid's step with the wall
    i, w = next((i, w) for i, w in a["walls"].items() if not w["external"])
    (x0, y0), (x1, y1) = w["face_a"]
    n, t = math.dist((x0, y0), (x1, y1)), 0.0497
    nx, ny = -(y1 - y0) / n * t, (x1 - x0) / n * t
    if math.dist((x0 + nx, y0 + ny), w["face_b"][0]) > math.dist((x0 - nx, y0 - ny), w["face_b"][0]):
        nx, ny = -nx, -ny
    w["face_b"], w["grid_step_m"] = [[x0 + nx, y0 + ny], [x1 + nx, y1 + ny]], 0.0005
    a["rooms"] = {}
    held = h.hold(readings(ground=a))
    now = held.model.walls[held.ids[G, i]]
    assert now.thickness == pytest.approx(t) and held.model.questions[now.question].cause == rules.UNEVEN
    assert sum(x.text == rules.UNEVEN for x in held.doubts) == 1


def test_a_wall_as_thick_as_a_new_one_may_be_is_not_asked_about():
    for thick in (0.1, 0.6):
        assert not any(x.kind == "not_new" for x in h.hold(readings(ground=d.thick_east(thick))).doubts)


def test_the_stair_is_looked_for_in_each_corridor_with_no_hole_seen_in_it():
    a = d.upper()
    a["rooms"]["R2"]["is"] = "corridor"
    _, got = lines(readings(upper=a, seen_f=[eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))]))
    assert text("stair_in") not in get(got, F, li.FLOOR, "Landing").questions and text("stair_in") in get(got, F, li.FLOOR, "Bathroom").questions


def test_a_lift_printed_in_a_room_and_a_room_with_no_name():
    a = d.ground()
    a["unsure_texts"] = [{"text": "Lift", "box": [*d.at(6.4, 3.1), *d.at(6.6, 2.9)]}]
    a["rooms"]["R3"]["names"] = []
    _, got = lines(readings(ground=a))
    x = get(got, G, li.FLOOR, 'Room with no name read (sheet prints "Lift")')
    assert not x.clear and text("lift_in") in x.questions


def test_a_scrap_between_drawn_lines_is_a_question_and_no_room():
    a = d.upper()                                             # 0.4 x 0.5 = 0.20 m2 in the bathroom's corner, behind two walls 100 mm thick
    a["walls"]["A"] = {**d.wall(((7.5, 0.0), (7.5, 0.6)), ((7.6, 0.0), (7.6, 0.5))), "id": "A"}
    a["walls"]["B"] = {**d.wall(((7.5, 0.6), (8.0, 0.6)), ((7.6, 0.5), (8.0, 0.5))), "id": "B"}
    a["rooms"]["R2"]["loops"] = [d.loop(((5.1, 0), "wall", "S", "b"), ((7.5, 0), "wall", "A", "a"), ((7.5, 0.6), "wall", "B", "a"), ((8.0, 0.6), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b"))]
    a["rooms"]["R2"]["outline_m2"] = 17.1
    a["rooms"]["R9"] = d.room("RG9", [], d.loop(((7.6, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 0.5), "wall", "B", "b"), ((7.6, 0.5), "wall", "A", "b")), 0.2)
    m, got = lines(readings(upper=a))
    scrap = [e for q in m.questions.values() if q.cause == text("scrap") for e in q.elements if e in m.rooms]
    assert len(scrap) == 1 and m.rooms[scrap[0]].outline_area == pytest.approx(0.2)
    assert not [x for x in got if x.room == scrap[0]] and get(got, F, li.FLOOR, li.TOTAL).quantity == pytest.approx(47.1)


def test_a_void_printed_in_a_room_is_asked_about():
    a = d.upper()
    a["unsure_texts"] = [{"text": "Void", "box": [*d.at(6.4, 3.1), *d.at(6.6, 2.9)]}]
    x = get(lines(readings(upper=a))[1], F, li.FLOOR, "Bathroom")
    assert not x.clear and text("void_in") in x.questions


@pytest.mark.parametrize(("what", "unsure", "name"), [(WORD, True, "Bathroom"), (WORD, False, "Bathroom"), (WORD, False, "Bathroom Void"), (CROSS, False, "Bathroom")])
def test_a_void_the_reading_asks_about_is_asked_about_on_the_list_and_the_room_stays_assumed(what, unsure, name):
    """W1.336, W1.349: the list has its own question for a void, once, and it stands in for no other doubt: the room is as unsure as the reading holds it.
    `unsure`: whether its word is among the texts with no room; it may be part of a name, or in a style of its own."""
    a = d.upper()
    a["rooms"]["R2"]["names"] = [name]
    if unsure:
        a["unsure_texts"] = [{"text": "Void", "box": [*d.at(6.4, 3.1), *d.at(6.6, 2.9)]}]
    a["rooms"]["R2"]["outline_basis"] = "assumed"
    a["voids"] = [{"space": a["rooms"]["R2"]["region"], "what": what, "at": [6.5, 3.0]}]
    a["questions"].append({"id": "Q99", "cause": "RG2 (Bathroom), 17.40 m2: a void. Part of this space looks like a void: is there floor there?", "elements": [a["rooms"]["R2"]["region"]]})
    m, got = lines(readings(upper=a))
    x = get(got, F, li.FLOOR, name)
    assert not x.clear and [q for q in x.questions if "void" in q] == [text("void_in")] and h.NOT_SURE in x.questions and text("side") not in x.questions      # no line of ours is there
    assert next(r for r in m.rooms.values() if r.names == (name,)).outline_basis is Basis.ASSUMED


@pytest.mark.parametrize(("word", "asks"), [("Duct", ["void_in"]), ("Void over stair", ["stair_in", "void_in"]), ("Lift", ["lift_in"]), ("Void", ["void_in"])])
def test_a_word_in_the_middle_of_a_crossed_box_hides_no_void(word, asks):
    """W1.452: only a word that is itself asked about as a void or a lift stands in for the box it is printed in."""
    a = d.upper()
    a["unsure_texts"] = [{"text": word, "box": [*d.at(6.4, 3.1), *d.at(6.6, 2.9)]}]
    a["voids"] = [{"space": a["rooms"]["R2"]["region"], "what": CROSS, "at": [6.5, 3.0]}]
    x = get(lines(readings(upper=a))[1], F, li.FLOOR, "Bathroom")
    assert not x.clear and [k for k in ("lift_in", "stair_in", "void_in") if text(k) in x.questions] == asks


def _void_in(a, i):
    room = a["rooms"][i]
    room["outline_basis"] = "assumed"
    a["voids"] = [{"space": room["region"], "what": WORD, "at": list(g.midpoint(*[tuple(room["loops"][0][n]["from"]) for n in (0, 2)]))}]
    return a


def test_a_room_with_a_void_and_another_area_printed_is_still_held():
    """The sheet prints the floor without the void: the room stays assumed, as the reading holds it, and is not refused for its area."""
    a = _void_in(d.upper(), "R2")
    a["rooms"]["R2"]["printed_m2"] = 12.0
    m, got = lines(readings(upper=a))
    x = get(got, F, li.FLOOR, "Bathroom")
    assert not x.clear and text("void_in") in x.questions and text("room_lost") not in x.questions
    assert next(r for r in m.rooms.values() if r.names == ("Bathroom",)).outline_basis is Basis.ASSUMED


@pytest.mark.parametrize("said", ["two", None])
def test_a_space_with_a_void_parted_by_an_answer_stays_assumed(said):
    """The answer says where the line runs, and nothing of the void."""
    m, _ = lines(readings(ground=_void_in(d.ground(), "R1")), (ask(4, ak.SPLIT, "two", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer=said),))
    halves = [r for r in m.rooms.values() if "question 4" in r.source.how]
    assert len(halves) == 2 and {r.outline_basis for r in halves} == {Basis.ASSUMED}


def test_the_stair_is_not_looked_for_in_a_house_of_one_storey():
    got = li.lines(h.hold([h.Reading(F, d.upper(), d.doors(), 50, "P-1")]))
    assert get(got, F, li.FLOOR, "Landing").clear


def test_a_space_open_to_the_stair_may_hold_some_of_it():
    a = d.ground()
    a["rooms"]["R2"]["ceiling"] = "none"
    a["questions"] = [{"id": "Q1", "cause": "G1, an open line: where does it stand?", "elements": ["RG1", "RG2"]}]
    x = get(lines(readings(ground=a))[1], G, li.FLOOR, "Kitchen + Dining Room (one open space)")
    assert not x.clear and {text("joined"), text("stair_beside")} <= set(x.questions)


def test_a_side_our_code_drew_is_asked_about():
    a = d.upper()
    x = a["rooms"]["R2"]                                      # the room stops 1.0 m short of the east wall
    x["loops"][0] = d.loop(((5.1, 0), "wall", "S", "b"), ((7.0, 0), "assumed", "a line our code drew", None), ((7.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b"))
    x["outline_m2"] = 11.4
    x = get(lines(readings(upper=a))[1], F, li.FLOOR, "Bathroom")
    assert not x.clear and text("side") in x.questions


def test_a_stair_or_lift_printed_where_a_hole_is_seen_is_not_asked_about_again():
    a = d.upper()
    a["unsure_texts"] = [{"text": t, "box": [*d.at(1.0, y + 0.1), *d.at(1.2, y)]} for t, y in (("Stair", 1.0), ("Lift", 1.5))]
    asked = [get(lines(readings(upper=a, seen_f=seen))[1], F, li.FLOOR, "Landing").questions for seen in ((), [eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))])]
    assert {text("stair_in"), text("lift_in")} <= set(asked[0]) and not {text("stair_in"), text("lift_in")} & set(asked[1])


def test_the_wall_type_is_asked_of_each_inside_wall():
    m, _ = lines(readings())
    asked = {e for q in m.questions.values() if q.cause == text("type") for e in q.elements}
    assert asked >= {i for i, w in m.walls.items() if not w.external} and not asked & {i for i, w in m.walls.items() if w.external}


def test_a_tag_too_far_from_any_wall_is_no_door():
    m, got = lines(readings(g_doors=d.doors(loose=[{"mark": "D9", "at": [6.5, -2.0], "hole": [1.0, 2.1]}])))
    assert not [x for x in got if x.unit == "nr"] and any("tag for door D9" in q.cause for q in m.questions.values())


def test_a_door_is_moved_a_little_to_stay_in_its_wall_and_never_far():
    # the parting wall is 6.0 m long, so a 0.9 m door stands at 5.55 at most
    assert get(lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 5.65)))))[1], G, li.INSIDE_DOOR).quantity == 1
    held = h.hold(readings(g_doors=d.doors(d.door(1, "P", (5.05, 5.9)))))
    assert len(held.refused) == 1 and not held.model.openings


def test_a_door_whose_leaf_is_printed_and_its_hole_not_read_is_in_doubt():
    _, got = lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 3.0), hole_w=[None, "missing"]))))
    x = get(got, G, li.INSIDE_DOOR)
    assert x.what == "single leaf 826 x 2040 mm" and not x.clear and text("no_width") in x.questions


def test_what_is_not_in_the_list_is_said():
    _, got = lines(readings())
    said = {n.name: n.storey for n in needs.not_measured(got, (G, F))}
    assert said["Inside doors"] is None and said["Inside walls, area"] is None and "Floor area" not in said


def test_a_door_with_no_width_is_counted_and_the_skirting_beside_it_is_named():
    _, got = lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 3.0), hole_w=[None, "missing"], leaf_w=[None, "missing"]))))
    x = get(got, G, li.INSIDE_DOOR)
    assert (x.quantity, x.what, x.basis) == (1, "single leaf width not read, 2040 mm high", Basis.ASSUMED) and text("no_width") in x.questions
    assert [y.what for y in got if y.item == li.PERIMETER and y.storey == G] == ["Utility", li.TOTAL]
    assert [(n.name, n.storey) for n in needs.left_out(HELD[-1])] == [("Skirting: Kitchen + Dining Room (one open space)", G), ("Skirting: Garage", G), (li.DOORWAY, G)]


def test_a_ceiling_only_the_plan_calls_flat_is_a_question_too():
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "flat"
    x = get(lines(readings(ground=a))[1], G, li.CEILING, "Garage")
    assert x.basis is Basis.ASSUMED and text("ceiling") in x.questions


def test_a_storey_with_its_stair_drawn_does_not_look_for_it_in_the_corridor():
    a = d.upper()
    assert text("stair_in") in get(lines(readings())[1], F, li.FLOOR, "Landing").questions
    a["rooms"]["R2"] |= {"ceiling": "none", "is": "stair"}
    assert get(lines(readings(upper=a))[1], F, li.FLOOR, "Landing").clear


# ---- two readings --------------------------------------------------------------------------------------------

def test_two_readings_over_two_percent_apart_are_a_question_and_the_total_says_so():
    other = d.ground()
    for p in ("face_a", "face_b"):                            # the second reading puts the parting wall 100 mm further west: garage 3.0 x 6.0 = 18.0
        other["walls"]["P"][p] = [[x - 0.1, y] for x, y in other["walls"]["P"][p]]
    for r in ("R1", "R3"):
        for e in other["rooms"][r]["loops"][0]:
            for k in ("from", "to"):
                e[k] = [e[k][0] - 0.1 if 4.9 < e[k][0] < 5.2 else e[k][0], e[k][1]]
    (a, one), (b, two) = lines(readings()), lines(readings(ground=other))
    got, rows, extra = compare(one, two, pair_rooms(a, b))
    assert extra == [] and len(rows) == len(one)
    garage = get(got, G, li.FLOOR, "Garage")
    assert garage.quantity == pytest.approx(17.4) and DIFFER in garage.questions and "18.00" in garage.how
    assert get(got, F, li.FLOOR, "Bathroom").clear
    assert "is a question" in get(got, G, li.FLOOR, li.TOTAL).how


ONE_SIZE = d.doors(d.door(1, "P", (5.05, 1.0)), d.door(2, "P", (5.05, 3.0)), d.door(3, "P", (5.05, 4.5), doubts=["two tags stand by it"]))


def test_a_clear_and_a_doubted_door_of_one_size_are_two_lines_never_mixed():
    (a, one), (b, two) = lines(readings(g_doors=ONE_SIZE)), lines(readings(g_doors=ONE_SIZE))
    pairs = [(x.quantity, x.clear) for x in one if x.item == li.INSIDE_DOOR]
    assert pairs == [(2, True), (1, False)] and len({x.key for x in one}) == len(one)
    got, rows, extra = compare(one, two, pair_rooms(a, b))
    assert got == one and extra == [] and all(r.agrees for r in rows)
    assert changed(one, two, pair_rooms(a, b)) == []


def test_a_door_the_second_reading_did_not_find_is_in_doubt_and_a_doubt_that_goes_is_one_change():
    fewer = d.doors(*ONE_SIZE["doors"][:2])
    sure = d.doors(*({**x, "doubts": []} for x in ONE_SIZE["doors"]))
    (a, one), (b, two), (c, three) = (lines(readings(g_doors=x)) for x in (ONE_SIZE, fewer, sure))
    got, rows, _ = compare(one, two, pair_rooms(a, b))
    assert not any(DIFFER in x.questions for x in got if x.unit == "nr") and [r.agrees for r in rows if r.line.unit == "nr"] == [False, False]        # each door says it itself: `doors_apart`
    doors = [(x and x.quantity, y and y.quantity) for x, y in changed(one, three, pair_rooms(a, c)) if (x or y).item == li.INSIDE_DOOR]
    assert doors == [(2, 3), (1, None)]


def test_two_lines_with_one_key_are_an_error():
    x = get(lines(readings())[1], F, li.FLOOR, "Bathroom")
    for made in (lambda: li.keyed([x, x]), lambda: compare([x, x], [x], {}), lambda: compare([x], [x, x], {}), lambda: changed([x], [x, x], {})):
        with pytest.raises(ValueError, match="one key"):
            made()


def test_a_doubted_door_that_stays_is_no_change_when_a_clear_one_comes():
    doubted = d.doors(ONE_SIZE["doors"][2])
    more = d.doors(ONE_SIZE["doors"][0], ONE_SIZE["doors"][2])
    (a, one), (b, two) = (lines(readings(g_doors=x)) for x in (doubted, more))
    assert [(x, y.clear) for x, y in changed(one, two, pair_rooms(a, b)) if y.item == li.INSIDE_DOOR] == [(None, True)]


def test_what_only_the_second_reading_found_is_told_and_a_total_says_how_far_it_is_off():
    less = d.upper()
    del less["rooms"]["R2"], less["names_read"][1]
    (a, one), (b, two) = lines(readings(upper=less)), lines(readings(g_doors=ONE_SIZE))
    assert {(x.item, x.what) for x in compare(one, two, pair_rooms(a, b))[2]} >= {(li.FLOOR, "Bathroom"), (li.INSIDE_DOOR, "single leaf 826 x 2040 mm")}
    total = get(compare(one, two, pair_rooms(a, b))[0], F, li.FLOOR, li.TOTAL)
    assert total.quantity == pytest.approx(30.0) and "the second reading gave 47.40 m2" in total.how and DIFFER in total.questions


def test_a_storey_named_as_the_house_total_stops_the_run():
    with pytest.raises(ValueError, match="one key"):
        li.lines(h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(li.HOUSE, d.upper(), d.doors(), 50, "P-1")]))


# ---- nothing found is dropped in silence --------------------------------------------------------------------

THIN = {**d.wall(((3.0, 1.0), (3.0, 2.0)), ((3.02, 1.0), (3.02, 2.0))), "id": "X"}
OUT = {"id": "K1", "wall": "S", "at": [6.5, -0.15], "hole": [1.0, 2.1], "mark": "D9"}
FAR = {"mark": "D9", "at": [4.0, 3.0], "hole": [1.0, 2.1]}
FOUND = {                                 # what a reading can hold, and what it is: (where it is kept, the thing)
    "a wall held": ("walls", {**d.wall(((3.0, 0.0), (3.0, 1.0)), ((3.1, 0.0), (3.1, 1.0))), "id": "X"}),
    "a wall the validator refuses": ("walls", THIN),
    "a wall the reading could not hold": ("not_held", {"id": "X", "what": "wall", "rule": "thickness", "message": "It is 20 mm thick."}),
    "a room the validator refuses": ("rooms", d.east("RG9", "Store")),
    "a room the reading could not hold": ("not_held", {"id": "RG9", "what": "room", "names": ["Store"], "rule": "rooms-overlap", "message": "It lies over another."}),
    "a glass screen": ("glass", {"id": "S1", "start": [1.0, 1.0], "end": [2.0, 1.0], "what": "glass screen", "space": "RG1"}),
    "an open line in no room": ("questions", {"id": "Q1", "cause": "G1, an open line: where does it stand? Nothing printed says", "elements": ["G1"]}),
    "a question of the reading": ("questions", {"id": "Q1", "cause": "is it a glass screen between two rooms?", "elements": ["S1"]}),
    "an inside door": ("doors", d.door(1, "P", (5.05, 1.0))),
    "an inside door the validator refuses": ("doors", d.door(1, "P", (5.05, 1.0), 9.0)),
    "an inside door in a wall not held": ("doors", d.door(1, "X", (3.0, 1.5))),
    "an inside door the doors run could not hold": ("doors not held", {**d.door(1, "P", (5.05, 1.0)), "rule": "opening-in-wall", "message": "It runs past the wall's end."}),
    "an open way": ("doors", d.door(1, "P", (5.05, 1.0), kind="opening", leaf="not said", leaf_w=None, leaf_h=None, mark=None)),
    "an outside door": ("outside", OUT),
    "an outside door with no size": ("outside", {**OUT, "hole": [None, None]}),
    "an outside door in a wall not held": ("outside", {**OUT, "wall": "X"}),
    "a door's swing at an outside wall with no tag": ("outside", {**OUT, "mark": None, "hole": None}),
    "a tag by an outside wall": ("loose_tags", {**FAR, "at": [6.5, -0.5]}),
    "a tag by no wall": ("loose_tags", FAR),
    "a swing the AI says is in another wall": ("loose_swings", {"id": "K1", "at": [5.05, 3.0]}),
    "a tag on a sheet that does not fit": ("tags_with_no_door", "D9"),
    "a lift's door in an inside wall": ("said", "lift door"),
    "an outside door or a window with rooms on both sides": ("said", "outside door or window"),
    "a hole": ("seen", eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))),
    "a hole in no room": ("seen", eye.Hole("Attic", (3.0, 2.0), SEEN, (0.0, 0.0))),
    "a bay": ("seen", eye.Bay("Landing", (2.5, -0.3), 2.0, 1.4, 0.6, SEEN)),
    "a bay in no room": ("seen", eye.Bay("Attic", (2.5, -0.3), 2.0, 1.4, 0.6, SEEN)),
    "a ceiling": ("seen", eye.Ceiling(("Landing",), "flat", SEEN)),
    "a ceiling in no room": ("seen", eye.Ceiling(("Attic",), "flat", SEEN)),
}


def read(place, *things):
    """All a person can read of the list when the upper storey's reading holds these things: its lines, questions and "not measured"."""
    a, doors, seen = d.upper(), {**d.doors(), "not_held": [], "tags_with_no_door": [], "loose_swings": [], "places": {"K1": {"leaves": 1}}, "said": {}}, []
    a["glass"] = []
    for n, x in enumerate(things):
        if place in ("walls", "rooms"):
            a[place][f"X{n}" if n else "X"] = x
        elif place in ("not_held", "glass", "questions"):
            a[place].append(x)
        elif place == "seen":
            seen.append(x)
        elif place == "said":
            doors["said"][f"K{n}"] = x
        else:
            doors[{"doors not held": "not_held"}.get(place, place)].append(x)
    held = h.hold(readings(upper=a, f_doors=doors, seen_f=seen))
    got = li.lines(held)
    return ({(x.storey, x.item, x.what, round(x.quantity, 3), x.basis, x.questions) for x in got} | {(q.storey, q.cause) for q in held.model.questions.values()}
            | {(x.name, x.storey, x.why) for x in (*needs.not_measured(got, (G, F)), *needs.left_out(held))})


@pytest.mark.parametrize("name", FOUND)
def test_everything_the_reader_found_is_a_line_a_question_or_not_measured(name):
    place, thing = FOUND[name]
    assert read(place, thing) - read(place), f"{name}: nothing in the list tells of it"


@pytest.mark.parametrize("name", [n for n in FOUND if "not hold" in n or "not held" in n or "refuses" in n or "no tag" in n or "lift" in n])
def test_two_things_lost_the_same_way_are_said_to_be_two(name):
    place, thing = FOUND[name]
    assert read(place, thing, thing) - read(place, thing)


def test_what_we_find_and_never_measure_stands_on_the_not_measured_page():
    said = " ".join(n.name for n in needs.not_measured(lines(readings())[1], (G, F)))
    assert "Windows" in said and "boxings" in said                # a break in an outside wall with no tag and no swing; a pier


# ---- read by eye from another sheet -------------------------------------------------------------------------

BAY = eye.Bay("Kitchen", (2.5, -0.3), 2.0, 1.4, 0.6, SEEN)


def test_a_bay_read_by_eye_adds_its_floor_and_is_never_sure():
    # The short sides' inside faces run at 45 degrees. The opening's sides are 0.3 - 0.1243 = 0.1757 deep: 2.0 x 0.1757 = 0.3515.
    # From there to the front, 0.4243 deep, 2.0 wide at the wall and 1.1515 at the front: 0.6685. Together 1.0200 m2.
    out = d.doors(outside=[{"wall": "S", "at": [6.5, -0.15], "hole": [1.0, 2.1], "mark": "D9"}])       # a door further along the same wall stays in it
    was, now = lines(readings(g_doors=out))[1], lines(readings(g_doors=out, seen_g=[BAY]))[1]
    assert get(now, G, li.OUTSIDE_DOOR).quantity == 1
    old, new = (get(x, G, li.FLOOR, "Kitchen + Dining Room (one open space)") for x in (was, now))
    assert new.quantity - old.quantity == pytest.approx(1.02, abs=1e-3)
    assert new.basis is Basis.BY_EYE and not new.clear and SEEN in new.sources
    p = [get(x, G, li.PERIMETER, "Kitchen + Dining Room (one open space)") for x in (was, now)]
    assert p[1].quantity - p[0].quantity == pytest.approx(2 * 0.1757 + 2 * 0.6 + 1.1515 - 2.0, abs=1e-3) and not p[1].clear
    r = [get(x, G, li.ROUND).quantity for x in (was, now)]
    assert r[1] - r[0] == pytest.approx(1.4 + 2 * 0.6 * math.sqrt(2) - 2.6, abs=1e-6)       # the ring still closes


def in_doubt(cause, basis="assumed"):
    a = d.ground()
    a["rooms"]["R1"]["outline_basis"] = basis
    a["questions"] = [{"id": "Q1", "cause": cause, "elements": ["RG1"]}]
    return a


@pytest.mark.parametrize(("cause", "said"), [("is a side of this space open?", "Is a side of this space open?"), ("G1, an open line: where does it stand?", text("joined"))])
def test_a_bay_or_an_answer_does_not_settle_another_doubt_on_the_outline(cause, said):
    a = in_doubt(cause)
    x = get(lines(readings(ground=a, seen_g=[BAY]))[1], G, li.FLOOR, "Kitchen + Dining Room (one open space)")
    assert x.basis is Basis.ASSUMED and said in x.questions
    two = (ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer="two"),)
    _, got = lines(readings(ground=a), two)
    for name in ("Kitchen", "Dining Room"):
        x = get(got, G, li.FLOOR, name)
        assert x.basis is Basis.ASSUMED and said in x.questions and not x.waits


def test_an_answer_does_not_hide_that_a_bay_was_read_by_eye():
    two = (ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer="two"),)
    _, got = lines(readings(seen_g=[eye.Bay("Kitchen", (3.6, -0.3), 1.0, 0.6, 0.4, SEEN)]), two)
    for item in (li.FLOOR, li.PERIMETER):
        assert all(get(got, G, item, x).basis is Basis.BY_EYE and not get(got, G, item, x).clear for x in ("Kitchen", "Dining Room"))


def test_a_bay_with_no_such_room_is_said():
    m, _ = lines(readings(seen_g=[eye.Bay("Lounge", (2.5, -0.3), 2.0, 1.4, 0.6, SEEN)]))
    assert any("a bay seen by eye" in q.cause for q in m.questions.values())


def test_a_ceiling_and_a_level_read_by_eye_name_their_sheet():
    m, got = lines(readings(seen_g=[eye.Level(0.0, SEEN), eye.Ceiling(("Garage",), "flat", SEEN), eye.Ceiling(("Utility",), "sloping or stepped", SEEN)], seen_f=[eye.Level(2.7, SEEN)]))
    x = get(got, G, li.CEILING, "Garage")
    assert x.basis is Basis.BY_EYE and SEEN in x.sources and text("ceiling") not in x.questions
    assert text("slopes") in get(got, G, li.CEILING, "Utility").questions
    assert m.storeys[F].floor_level.number == 2.7 and m.storeys[F].floor_level.basis is Basis.BY_EYE and m.storeys[F].height.number is None


def test_a_hole_read_by_eye_comes_off_the_floor_and_the_ceiling_below():
    # 3.0 x 2.0 m in the landing's south-west corner, over the kitchen. The upper storey is drawn 20 m further east.
    away = d.moved(d.upper(), 20.0)
    m, got = lines(readings(upper=away, seen_f=[eye.Hole("Landing", (3.0, 2.0), SEEN, (20.1, 0.1))]))
    x, below = get(got, F, li.FLOOR, "Landing"), "Kitchen + Dining Room (one open space)"
    assert x.quantity == pytest.approx(24.0) and x.basis is Basis.BY_EYE and "H1" in x.elements and SEEN in x.sources and "less 6.00 m2" in x.how
    assert get(got, F, li.CEILING, "Landing").quantity == pytest.approx(30.0)
    assert get(got, G, li.CEILING, below).quantity == pytest.approx(19.59) and get(got, G, li.FLOOR, below).quantity == pytest.approx(25.59)
    assert get(got, li.HOUSE, li.FLOOR, li.TOTAL).quantity == pytest.approx(88.39)
    assert m.holes["H1"].under.shift == pytest.approx((-20.0, 0.0))
    side = get(got, F, li.PERIMETER, "Landing")                # its walls are 3.0 + 2.0 m of the hole's sides
    assert side.quantity == pytest.approx(22.0) and not side.clear and any("About 5.0 m" in q for q in side.questions)


def test_a_room_all_open_above_has_no_ceiling_line_and_is_named():
    m, got = lines(readings(seen_f=[eye.Hole("Landing", (2.0, 2.0), SEEN, (0.0, 6.0))]))
    assert not [x for x in got if x.item == li.CEILING and x.what == "Utility"] and get(got, G, li.FLOOR, "Utility").quantity == pytest.approx(4.0)
    assert [(n.name, n.storey) for n in needs.left_out(HELD[-1])] == [("Ceiling: Utility", G)]
    assert next(q.elements for q in m.questions.values() if q.cause == text("all_open")) == ("R2",)
    assert all("R2" not in q.elements for q in m.questions.values() if q.cause == text("ceiling"))


def test_a_floor_that_is_all_hole_has_no_line_and_is_named():
    m, got = lines(readings(seen_f=[eye.Hole("Landing", (5.0, 6.0), SEEN, (0.0, 0.0))]))
    assert not [x for x in got if x.item == li.FLOOR and x.what == "Landing"] and get(got, F, li.CEILING, "Landing").quantity == pytest.approx(30.0)
    assert next(q.elements for q in m.questions.values() if q.cause == text("all_hole")) == ("R4",)
    assert ("Floor: Landing", F) in [(n.name, n.storey) for n in needs.left_out(HELD[-1])]


@pytest.mark.parametrize(("sides", "corner"), [((3.0, 2.0), None), ((9.0, 2.0), (0.0, 0.0))])
def test_a_hole_that_cannot_be_held_is_a_question_on_both_storeys(sides, corner):
    held = h.hold(readings(seen_f=[eye.Hole("Landing", sides, SEEN, corner, ("Kitchen",))]))
    got = li.lines(held)
    assert held.model.holes == {} and held.refused == []
    x, below = get(got, F, li.FLOOR, "Landing"), get(got, G, li.CEILING, "Kitchen + Dining Room (one open space)")
    assert x.quantity == pytest.approx(30.0) and not x.clear and any(q.startswith("Not taken off the floor: ") for q in x.questions)
    assert any(q.startswith("Not taken off the ceiling: ") for q in below.questions)
    assert not any(q.startswith("Not taken off the ceiling: ") for q in get(got, G, li.FLOOR, "Kitchen + Dining Room (one open space)").questions)


def test_a_hole_with_no_known_place_below_is_asked_about_there(monkeypatch):
    monkeypatch.setattr(pl, "shift_down", lambda *_: None)
    m, got = lines(readings(seen_f=[eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0), ("Kitchen",))]))
    assert get(got, F, li.FLOOR, "Landing").quantity == pytest.approx(24.0) and m.holes["H1"].under is None
    below = get(got, G, li.CEILING, "Kitchen + Dining Room (one open space)")
    assert below.quantity == pytest.approx(25.59) and any(q.startswith("Not taken off the ceiling: ") for q in below.questions)


def ring_of(x, y, w, l):                                      # outside walls 0.3 thick round w x l m, its inside corner at (x, y)
    o, i = [(x - 0.3, y - 0.3), (x + w + 0.3, y - 0.3), (x + w + 0.3, y + l + 0.3), (x - 0.3, y + l + 0.3)], [(x, y), (x + w, y), (x + w, y + l), (x, y + l)]
    return [((o[k], o[(k + 1) % 4]), (i[k], i[(k + 1) % 4])) for k in range(4)]


@pytest.mark.parametrize(("below", "move"), [([(20, 0, 8, 6)], (20.0, 0.0)), ([(0, 0, 5, 4)], None), ([(0, 0, 8, 6), (30, 0, 8, 6)], None)])
def test_two_storeys_are_laid_over_each_other_only_when_one_move_is_best(below, move):
    m = BimModel()                                            # above 8 x 6; below: the same, drawn 20 m east; another size; the same twice
    q = m.ask("Levels?", F, (F,)).id
    for st, rings in ((G, below), (F, [(0, 0, 8, 6)])):
        assert m.add_storey(StoreyIn(st, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), SEEN)).accepted
        assert all(m.add_wall(WallIn(st, a, b, True, SEEN, Basis.SCALED)).accepted for r in rings for a, b in ring_of(*r))
    got = pl.shift_down(m, F, G)
    assert got is None if move is None else got == pytest.approx(move)


def test_a_corner_that_is_not_square_holds_no_hole():
    assert eye.outline(eye.Hole("X", (1.0, 1.0), SEEN, (0.0, 0.0)), [(0.0, 0.0), (4.0, 0.0), (6.0, 3.0)]) is None


def test_a_bay_wider_than_the_side_of_the_room_is_said():
    m, _ = lines(readings(seen_g=[eye.Bay("Utility", (0.0, 5.0), 2.5, 2.0, 0.6, SEEN)]))
    assert any("a bay seen by eye" in q.cause for q in m.questions.values())


# ---- questions to the estimator, and their answers -----------------------------------------------------------

def ask(n, kind, meanwhile, **more):
    return ak.Ask(n, kind, f"Question {n}?", {c: f"answer: {c}" for c in ak.CHOICES[kind]}, meanwhile, **more)


ASKS = (ask(2, ak.SKIRTING, "all", rooms=((F, "Bathroom"),), units=((G, "Kitchen"),)), ask(3, ak.APART, "apart", rooms=((G, "Garage"),)),
        ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9)), ask(5, ak.CEILING, "flat", rooms=((F, "Landing"),)))
OPEN = "Kitchen + Dining Room (one open space)"


def answers(**said):
    asks = ak.answered(ASKS, {k[1:]: v for k, v in said.items()})
    return lines(readings(), asks)


def test_until_answered_each_line_stands_and_says_what_it_waits_for():
    _, got = answers()
    assert get(got, G, li.FLOOR, OPEN).waits == (4,) and get(got, G, li.PERIMETER, OPEN).waits == (2, 4)
    assert get(got, F, li.CEILING, "Landing").waits == (5,) and not get(got, F, li.CEILING, "Landing").clear
    garage, total = get(got, G, li.FLOOR, "Garage"), get(got, G, li.FLOOR, li.TOTAL)
    assert garage.apart and total.quantity == pytest.approx(29.59) and garage.what in total.how
    assert "question 4: 25.59 m2 of it waits" in total.how and not any(x.clear for x in got if x.waits)


def nameless(*texts):
    a = d.ground()
    a["rooms"]["R3"]["names"] = []
    a["names_read"].pop()
    a["unsure_texts"] = [{"text": t, "box": [*d.at(6.0, y + 0.1), *d.at(6.2, y)]} for y, t in enumerate(texts, 1)]
    return a


@pytest.mark.parametrize("texts", [("Store",), ("Store", "2.9 x 6.0"), ("Shelf, by others", "Store")])
def test_an_answer_finds_a_room_with_no_name_by_any_text_printed_in_it(texts):
    asks = (ask(2, ak.SKIRTING, "all", rooms=((F, "Bathroom"),), units=((G, "Store"),), answer="not wet, not behind units"), ask(3, ak.APART, "in", rooms=((G, "Store"),), answer="apart"))
    _, got = lines(readings(ground=nameless(*texts)), asks)
    x = next(x for x in got if x.item == li.FLOOR and x.quantity == pytest.approx(17.4) and x.storey == G)
    assert x.apart and get(got, G, li.FLOOR, li.TOTAL).quantity == pytest.approx(29.59)
    assert text("units") in get(got, G, li.PERIMETER, x.what).questions


@pytest.mark.parametrize("kind", [ak.SKIRTING, ak.APART, ak.CEILING, ak.SPLIT])
def test_a_question_on_a_room_that_is_not_there_says_so(kind):
    first = ak.CHOICES[kind][0]
    more = {"corner": (0.0, 0.0)} if kind == ak.SPLIT else {}
    m, _ = lines(readings(), (ask(7, kind, first, rooms=((G, "Attic"),), answer=first, **more),))
    assert [q.storey for q in m.questions.values() if "Question 7 is about Attic, and no such room" in q.cause] == [G]
    m, _ = lines(readings(), (ask(7, ak.SKIRTING, "all", rooms=((F, "Bathroom"),), units=((G, (50.0, 50.0)),)),))
    assert [q.storey for q in m.questions.values() if "Question 7 is about the place (50.0, 50.0), and no such room" in q.cause] == [G]


def test_a_question_on_a_storey_that_is_not_there_is_an_error():
    with pytest.raises(ValueError, match="question 7: no storey Loft"):
        h.hold(readings(), (ask(7, ak.APART, "in", rooms=(("Loft", "Garage"),)),))


def test_i_dont_know_leaves_the_question_open():
    m, got = answers(q3="unknown")
    assert [x for x in got] == answers()[1]
    assert all(q.answer is None for q in m.questions.values())


@pytest.mark.parametrize(("said", "floor", "skirting"), [("in", 46.99, 47.8), ("apart", 29.59, 30.0), ("in, no skirting", 46.99, 30.0)])
def test_the_garage_in_or_apart(said, floor, skirting):
    m, got = answers(q3=said)
    assert get(got, G, li.FLOOR, li.TOTAL).quantity == pytest.approx(floor)
    assert get(got, G, li.PERIMETER, li.TOTAL).quantity == pytest.approx(skirting)
    assert next(q for q in m.questions.values() if q.cause == "Question 3?").answer == f"answer: {said}"


def test_no_skirting_in_a_wet_room_is_left_out_by_name():
    _, got = answers(q2="not wet")
    assert not [x for x in got if x.item == li.PERIMETER and x.what == "Bathroom"]
    assert get(got, F, li.PERIMETER, li.TOTAL).quantity == pytest.approx(22.0)
    assert [(n.name, n.storey) for n in needs.left_out(HELD[-1])] == [("Skirting: Bathroom", F)]
    behind = get(answers(q2="not wet, not behind units")[1], G, li.PERIMETER, OPEN)
    assert text("units") in behind.questions and behind.basis is Basis.ASSUMED


def test_one_space_parted_where_the_estimator_said():
    # The line runs north to south at x = 2.1: kitchen 2.1 x 3.9 = 8.19, dining room 2.9 x 6.0 = 17.40. The cut side has no wall: 2.1 + 2.1 + 3.9 = 8.1 round the kitchen.
    m, got = answers(q4="two")
    kitchen, dining = get(got, G, li.FLOOR, "Kitchen"), get(got, G, li.FLOOR, "Dining Room")
    assert (kitchen.quantity, dining.quantity) == (pytest.approx(8.19), pytest.approx(17.4))
    assert kitchen.basis is Basis.SAID and kitchen.waits == ()
    assert get(got, G, li.PERIMETER, "Kitchen").quantity == pytest.approx(8.1)
    assert get(got, G, li.FLOOR, li.TOTAL).quantity == pytest.approx(29.59)
    room = m.rooms[kitchen.room]
    assert m.questions[room.outline_question].answer == "answer: two"


@pytest.mark.parametrize("said", [None, "unknown"])
def test_a_space_parted_for_now_is_held_and_both_parts_wait(said):
    asks = (ask(4, ak.SPLIT, "two", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer=said),)
    _, got = lines(readings(), asks)
    for name, m2 in (("Kitchen", 8.19), ("Dining Room", 17.4)):
        for item in (li.FLOOR, li.CEILING, li.PERIMETER):
            x = get(got, G, item, name)
            assert x.waits == (4,) and x.basis is Basis.ASSUMED
        assert get(got, G, li.FLOOR, name).quantity == pytest.approx(m2) and text("side") not in get(got, G, li.FLOOR, name).questions


@pytest.mark.parametrize(("said", "printed"), [(None, 25.59), ("two", 25.59), (None, 20.0), ("two", 20.0)])
def test_two_halves_never_keep_the_printed_area_of_the_whole(said, printed):
    a = d.ground()
    a["rooms"]["R1"] |= {"printed_m2": printed, "outline_basis": "assumed" if printed == 20.0 else "calculated"}
    m, got = lines(readings(ground=a), (ask(4, ak.SPLIT, "two", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer=said),))
    both = [get(got, G, li.FLOOR, x) for x in ("Kitchen", "Dining Room")]
    assert [x.quantity for x in both] == [pytest.approx(8.19), pytest.approx(17.4)] and sum(x.quantity for x in both) == pytest.approx(25.59)
    assert all(m.rooms[x.room].printed_area is None for x in both)
    assert all(any("prints 20.00 m2" in q for q in x.questions) == (printed == 20.0) for x in both)        # the print is checked against their sum
    assert all(x.waits == (() if said else (4,)) for x in both)


def test_a_space_with_something_standing_free_in_it_is_not_parted():
    a = d.ground()
    a["rooms"]["R1"]["loops"].append(d.loop(((3, 1), "other", "a pier", None), ((3, 2), "other", "a pier", None), ((4, 2), "other", "a pier", None), ((4, 1), "other", "a pier", None)))
    a["rooms"]["R1"]["outline_m2"] = 24.59
    m, got = lines(readings(ground=a), (ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer="two"),))
    assert get(got, G, li.FLOOR, "Kitchen + Dining Room (one open space)").quantity == pytest.approx(24.59)
    assert any("could not part this space" in q.cause for q in m.questions.values())


@pytest.mark.parametrize("wrong", [{"along": "z"}, {"corner": None}, {"rooms": ()}])
def test_a_split_that_does_not_say_where_is_an_error(wrong):
    with pytest.raises(ValueError, match="question 4"):
        ask(4, ak.SPLIT, "two", **{"rooms": ((G, "Kitchen"),), "corner": (2.1, 3.9), **wrong})


def test_skirting_left_out_by_a_guess_is_listed_apart_and_the_total_waits():
    asks = (ask(2, ak.SKIRTING, "not wet", rooms=((F, "Bathroom"),)),)
    _, got = lines(readings(), asks)
    x, total = get(got, F, li.PERIMETER, "Bathroom"), get(got, F, li.PERIMETER, li.TOTAL)
    assert x.apart and x.waits == (2,) and x.quantity == pytest.approx(17.8)
    assert total.quantity == pytest.approx(22.0) and total.waits == (2,) and "Bathroom, 17.80 m" in total.how
    assert needs.left_out(HELD[-1]) == []


def test_a_ceiling_the_estimator_called_flat_is_said_not_drawn():
    well = [eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))]      # the stairwell is known, so the ceiling is all that was asked
    x = get(lines(readings(seen_f=well), ak.answered(ASKS, {"5": "flat"}))[1], F, li.CEILING, "Landing")
    assert x.basis is Basis.SAID and x.clear and x.quantity == pytest.approx(30.0)
    got = answers(q5="sloping")[1]                            # W1.522: at least the plan under it
    assert text("slopes") in get(got, F, li.CEILING, li.TOTAL).questions and li.ALL_MORE in get(got, F, li.CEILING, "Landing").how


def test_an_answer_that_is_no_choice_is_an_error():
    with pytest.raises(ValueError):
        ak.answered(ASKS, {"3": "maybe"})
    with pytest.raises(ValueError):
        ak.answered(ASKS, {"9": "in"})


def test_what_changed_names_only_the_lines_that_moved():
    (a, was), (b, now) = answers(), answers(q3="in")
    got = changed(was, now, pair_rooms(a, b))
    assert {(y.storey, y.item, y.what) for _, y in got} == {(s, i, w) for i in (li.FLOOR, li.CEILING, li.PERIMETER) for s, w in ((G, "Garage"), (G, li.TOTAL), (li.HOUSE, li.TOTAL))}


def drawn_house(tmp_path: Path):
    """The run, its settings, and what saves a file for it. Each storey has one door with no tag and no width read."""
    pymupdf = pytest.importorskip("pymupdf")
    pytest.importorskip("numpy")
    from proto.w1272 import house
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "Do not scale from this drawing.")
    doc.save(tmp_path / "plan.pdf")

    def saved(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return str(tmp_path / name)
    setting = {"job": "drawn", "sheet": "P-1", "page": 1, "storeys": [
        {"name": n, "plan": str(tmp_path / "plan.pdf"), "box_mm": [0, 0, 200, 200], "scale": 50, "readings": [[saved(f"{k}.json", a), saved("doors.json", d.doors(d.door(1, "P", (5.05, 3.0), mark=None, hole_w=[None, "missing"], leaf_w=[None, "missing"])))]] * 2}
        for n, k, a in ((G, "g", d.ground()), (F, "f", d.upper()))],
        "asks": [{"number": 3, "kind": "apart", "text": "Does the garage count?", "says": {"in": "Yes", "apart": "Apart", "in, no skirting": "Floor only"}, "meanwhile": "apart", "rooms": [[G, "Garage"]]}]}
    return house, setting, saved


def test_one_command_makes_the_list_again_from_the_answers(tmp_path: Path):
    house, setting, saved = drawn_house(tmp_path)
    path, said = saved("house.json", setting), saved("answers.json", {"3": {"answer": "in", "date": "2026-01-05"}})

    def run(out, *more):
        house.main(Path(path), tmp_path / out, *more)
        got = json.loads((tmp_path / out / "list.json").read_text())
        assert got["missed_marks"] == []
        return got, next(x["quantity"] for x in got["lines"] if x["storey"] == li.HOUSE and x["item"] == li.FLOOR)
    (before, small), (after, whole) = run("one"), run("two", Path(said))
    assert (small, whole) == (pytest.approx(76.99), pytest.approx(94.39))
    assert [(x["number"], x["said"], x["date"]) for x in after["asks"]] == [(3, "Yes", "2026-01-05")]
    assert any(x["what"] == "Garage" and x["before"].endswith("listed apart") for x in after["changes"]) and before["changes"] == []


def test_the_houses_scale_must_be_the_one_the_reading_was_measured_at(tmp_path: Path):
    """W1.310. The reader keeps its scale in found.json beside the reading; words after "; " are what a person must know of it."""
    house, setting, saved = drawn_house(tmp_path)
    path = saved("house.json", setting)

    def notes(scale=None, how=None):
        if scale:
            saved("found.json", {"scale": scale, "scale_how": how})
        house.main(Path(path), tmp_path / "out")
        return json.loads((tmp_path / "out" / "list.json").read_text())["notes"]
    assert notes() == [f"P-1, page 1 ({G}, {F}), scale from HOUSE.json; the reading keeps none to check it by"]      # no found.json: said, never silent, and once a sheet
    assert notes(50, "printed 1:50") == []
    assert notes(50, "printed 1:50; paper size not checked: none printed") == [f"P-1, page 1 ({G}, {F}), scale printed 1:50; paper size not checked: none printed"]
    for how in ("printed 1:50; not checked by any dimension or scale bar", "printed 1:50, 1:50 by the scale bar; by the scale bar only: it stands away from the drawing"):
        assert notes(50, how) == [f"P-1, page 1 ({G}, {F}), scale {how}"]                                # W1.335: a scale nobody proved
    with pytest.raises(SystemExit, match="1:50.*1:100"):
        notes(100, "printed 1:100")


@pytest.mark.parametrize("where", ["reading", "house"])
def test_a_sketch_whose_scale_nobody_knows_gives_no_list(tmp_path: Path, where):
    house, setting, saved = drawn_house(tmp_path)
    if where == "reading":
        saved("found.json", {"scale": None, "scale_how": "no scale printed"})
    else:
        setting["storeys"][1]["scale"] = None
    with pytest.raises(SystemExit, match="no list made.*nobody knows the scale"):
        house.main(Path(saved("house.json", setting)), tmp_path / "out")
    assert not (tmp_path / "out").exists()


OLD_ASK = {"number": 1, "kind": "scaling", "text": "May we scale?", "says": {"yes": "Yes", "no": "No"}, "meanwhile": "yes"}


def test_a_do_not_scale_note_makes_no_question_and_no_doubt_and_an_old_answer_about_it_changes_nothing(tmp_path: Path, capsys):
    """ADR 0134. The same house from a sheet with the note and from one with none, and from settings and answers that still hold the old question."""
    house, setting, saved = drawn_house(tmp_path)
    import pymupdf
    assert "Do not scale" in pymupdf.open(tmp_path / "plan.pdf")[0].get_text()
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "Ground and first floor.")
    doc.save(tmp_path / "bare.pdf")
    bare = setting | {"storeys": [s | {"plan": str(tmp_path / "bare.pdf")} for s in setting["storeys"]]}
    old = {"answers": [{"question": "scale", "spots": {"scale||": "no"}}, {"question": "ask 1", "spots": {"ask 1": "no"}}, {"question": "ask 3", "spots": {"ask 3": "in"}}]}

    def run(name, setting, said):
        draft = house.main(Path(saved(f"{name}.json", setting)), tmp_path / name, Path(saved(f"{name}-said.json", said)))
        return json.loads((tmp_path / name / "list.json").read_text()), draft
    (one, draft), (two, _) = run("note", setting | {"asks": [OLD_ASK, *setting["asks"]]}, old), run("bare", bare, {"answers": old["answers"][2:]})
    assert one == two and "not needed any more: the answer to 'ask 1'" in capsys.readouterr().out
    said = " ".join((*(q["cause"] for q in one["questions"]), *(t for x in one["lines"] for t in x["questions"]), *(x.text for x in draft.causes), *(t for x in draft.lines for t in x.words)))
    assert "scale" not in said.lower()


def test_each_storey_may_have_its_own_sheet_and_page(tmp_path: Path):
    """Two storeys on two pages. Ground on its own sheet; first floor on the house's, which stays the rule."""
    house, setting, saved = drawn_house(tmp_path)
    import pymupdf

    from proto.w1272 import marked, page
    doc = pymupdf.open()
    for words, colour in (("The ground floor", (1, 0, 0)), ("Do not scale from this drawing.", (0, 0, 1))):
        new = doc.new_page()
        new.insert_text((50, 50), words)
        new.draw_rect(pymupdf.Rect(300, 300, 400, 400), color=colour, fill=colour)
    doc.save(tmp_path / "two.pdf")
    setting |= {"sheet": "P-2", "page": 2}
    for s in setting["storeys"]:
        s["plan"] = str(tmp_path / "two.pdf")
    setting["storeys"][0] |= {"sheet": "P-1", "page": 1}
    first, second = house.reading(setting, 0)
    assert [(x.sheet, x.page) for x in (first, second)] == [("P-1", 1), ("P-2", 2)]
    path = Path(saved("house.json", setting))
    house.main(path, tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    assert got["sheet"] == "P-1, P-2"
    assert {(x["storey"], s) for x in got["lines"] if x["storey"] != li.HOUSE for s in x["sources"]} == {(G, "P-1, page 1"), (F, "P-2, page 2")}
    marked.main(path, tmp_path / "out")
    spot = 350 * marked.ZOOM, 350 * marked.ZOOM + marked.TOP
    for storey, colour in ((G, (255, 0, 0)), (F, (0, 0, 255))):
        pix = pymupdf.open(tmp_path / "out" / f"drawn marked plan {storey.lower()}.pdf")[0].get_pixmap()
        assert pix.pixel(int(spot[0]), int(spot[1])) == colour
    assert [page.Plans(setting).pages[n].number for n in (G, F)] == [0, 1]


def test_the_workbook_says_an_answer_that_took_its_own_question_away(tmp_path: Path):
    pytest.importorskip("openpyxl")
    house, setting, saved = drawn_house(tmp_path)
    from proto.w1272 import workbook
    spots = {f"no_width|{st}|D1": "no" for st in (G, F)}
    house.main(Path(saved("house.json", setting)), tmp_path / "out", Path(saved("a.json", {"answers": [{"question": "no_width", "spots": spots, "seconds": 3}]})))
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    assert "no_width" not in {q["id"] for q in got["questions"]} and got["steps"][0]["chosen"] == ["No door there"] and got["steps"][0]["asked"].endswith("Is there a door here?")
    workbook.main(tmp_path / "out")


def test_the_first_sheet_warns_only_of_what_the_answers_left_open_and_the_questions_keep_their_order(tmp_path: Path):
    openpyxl = pytest.importorskip("openpyxl")
    house, setting, saved = drawn_house(tmp_path)
    from proto.w1272 import workbook
    setting["storeys"][0]["by_eye"] = [{"kind": "hole", "room": "Garage", "sides": [9.0, 9.0], "corner": [5.1, 0.0], "below": [], "sheet": "S-1", "page": 1, "how": "a stair"}]

    def sheets(out, spots):
        given = {"answers": [{"question": "floor_hole", "spots": spots}] if spots else []}
        house.main(Path(saved("house.json", setting)), tmp_path / out, Path(saved("a.json", given)))
        workbook.main(tmp_path / out)
        book = openpyxl.load_workbook(next((tmp_path / out).glob("*.xlsx")))
        return " ".join(str(c.value) for row in book["Read me first"] for c in row), json.loads((tmp_path / out / "list.json").read_text()), book["Questions"]
    first, got, sheet = sheets("one", None)
    place, = next(q["spots"] for q in got["questions"] if q["id"] == "floor_hole")
    assert "the totals are too high" in first and "too high" not in sheets("two", {place: "no"})[0]
    assert all("too high" in sheets(n, {place: n})[0] for n in ("yes", "unknown"))
    ids = [q["id"] for q in got["questions"]]
    assert ids.index("finish") > ids.index("ceiling") and [r[2].value.split("\n")[0] for r in sheet.iter_rows(min_row=4) if r[1].value and r[1].value not in ("Answered",)][len(got["asks"]):] == [
        q["cause"] for q in got["questions"]]


def test_a_failed_floor_check_stands_on_the_first_sheet_and_on_the_totals(tmp_path: Path):
    house, setting, saved = drawn_house(tmp_path)
    a = d.ground()
    del a["rooms"]["R3"]
    a["names_read"].pop()
    setting["storeys"][0]["readings"] = [[saved("short.json", a), r[1]] for r in setting["storeys"][0]["readings"]]
    setting["asks"] = []
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    assert got["missed_marks"] == [f"{G}: rooms and walls fill the inside area"]
    unfilled = {(x["storey"], x["item"]) for x in got["lines"] if x["what"] == li.TOTAL and x["status"] == "question" and any("do not fill it" in q for q in x["questions"])}
    assert unfilled == {(at, x) for at in (G, li.HOUSE) for x in (li.FLOOR, li.CEILING)}
    said = [w for q in got["questions"] for w in q["warnings"]]
    assert any(w.startswith("The floor and ceiling totals of a storey are in doubt.") and "Ground floor" in w for w in said)


def test_a_door_the_second_reading_alone_has_is_one_question_on_the_page(tmp_path: Path):
    house, setting, saved = drawn_house(tmp_path)
    here, there = d.door(1, "P", (5.05, 1.0)), d.door(2, "P", (5.05, 4.5), 0.8)
    first, _ = setting["storeys"][0]["readings"]
    setting["storeys"][0]["readings"] = [[first[0], saved(f"{n}.json", d.doors(*x))] for n, x in (("one", [here]), ("two", [here, there]))]
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    assert [q["id"] for q in got["questions"] if any("door D2" in x for x in (q["id"], *q["spots"]))] == ["inside_door_lost"]
    assert got["missed_marks"] == [] and not any("inside door, single leaf 726" in q["id"] for q in got["questions"])


def test_a_look_that_names_nothing_on_the_plan_is_an_error(tmp_path: Path):
    house, setting, _ = drawn_house(tmp_path)
    with pytest.raises(ValueError, match="has no R77"):
        house.looks({**setting, "seen": [{"cause": "Is this one room?", "storey": G, "items": [li.FLOOR], "elements": ["R77"]}]})


def test_a_doubt_from_the_marked_plans_reaches_every_total_its_room_is_in(tmp_path: Path):
    house, setting, saved = drawn_house(tmp_path)
    for x, room, size, at in zip(setting["storeys"], ("Utility", "Landing"), ([1.0, 1.0], [3.0, 2.0]), ([0.0, 4.0], [0.0, 0.0]), strict=True):      # a hole seen on each storey: no other floor is in doubt
        x["by_eye"] = [{"kind": "hole", "room": room, "sides": size, "corner": at, "below": [], "sheet": "S-1", "page": 1, "how": "a stair"}]
    setting["asks"] = []

    def run(out, seen):
        house.main(Path(saved("house.json", {**setting, "seen": seen})), tmp_path / out)
        got = json.loads((tmp_path / out / "list.json").read_text())
        assert got["missed_marks"] == []
        return {(x["storey"], x["what"]): x for x in got["lines"] if x["item"] == li.FLOOR}, got["changes"]
    (was, _), (now, changes) = run("one", []), run("two", [{"cause": "Is this one room?", "storey": G, "items": [li.FLOOR], "elements": ["R3"]}])
    hit = {k for k in now if "Is this one room?" in now[k]["questions"]}
    assert hit == {(G, "Garage"), (G, li.TOTAL), (li.HOUSE, li.TOTAL)} and all(now[k]["status"] == "question" for k in hit)
    assert was[li.HOUSE, li.TOTAL]["status"] != "question" and all(now[k] == {**was[k], "questions": now[k]["questions"], "asked": now[k]["asked"]} for k in now if k not in hit)
    assert not any(x["what"] == "Garage" for x in changes)    # the doubt is on the line before and after: nothing changed it


# ---- a total is never better than its worst line --------------------------------------------------------------

def no_total_is_better(got) -> None:
    """Said apart from the code: what a total holds, and the worst state among it."""
    worst = {Basis.MISSING: 3, Basis.ASSUMED: 3, Basis.BY_EYE: 2, Basis.SAID: 1}
    for t in (x for x in got if x.what == li.TOTAL):
        within = [x for x in got if x.item == t.item and x is not t and not x.apart and (x.storey == t.storey or t.storey == li.HOUSE)]
        assert within and worst.get(t.basis, 0) >= max(worst.get(x.basis, 0) for x in within), (t.storey, t.item)
        assert {q for x in within for q in x.questions} <= set(t.questions) and {n for x in within for n in x.waits} <= set(t.waits)
        assert t.quantity == pytest.approx(sum(x.quantity for x in within if x.what != li.TOTAL))


@pytest.mark.parametrize("seed", range(60))
def test_no_total_of_any_list_is_better_than_a_line_in_it(seed):
    by = random.Random(seed)
    m, base = lines(readings(g_doors=ONE_SIZE))
    pair = {i: i for i in m.rooms}

    def any_list():
        return li.with_totals([replace(x, known=by.choice([Basis.CALCULATED] * 5 + [Basis.SAID, Basis.BY_EYE, Basis.ASSUMED, Basis.MISSING]), doubts=by.choice([(), (), (Doubt("ask apart", x.storey, "May we?", waits=2),)]),
                                       apart=x.room is not None and by.random() < 0.15, quantity=x.quantity * by.choice([1.0, 1.0, 1.0, 1.01, 1.3])) for x in base if x.what != li.TOTAL and by.random() < 0.9])
    one, two = any_list(), any_list()
    no_total_is_better(one)
    got, rows, _ = compare(one, two, pair)
    no_total_is_better(got)
    differ = {r.line.key for r in rows if not r.agrees and r.line.unit != "nr"}
    assert all(x.basis is Basis.ASSUMED and DIFFER in x.questions for x in got if x.key in differ)
    for n in range(by.randint(1, 4)):                         # doubts that come later, on any line or total, in any order
        hit = {x.key for x in by.sample(got, min(2, len(got)))}
        got = li.doubted(got, lambda x, n=n, hit=hit: [Doubt("looked", x.storey, f"Later {n}?", found="a later look")] if x.key in hit else ())
        no_total_is_better(got)
        assert all(x.basis is Basis.ASSUMED and f"Later {n}?" in x.questions for x in got if x.key in hit)
        assert all(DIFFER in x.questions for x in got if x.key in differ)
    assert li.with_totals(got) == got


@pytest.mark.parametrize(("total", "room", "want"), [
    ("question", "readings agree", "Of it 0.0 m2 is a question and 0.0 m2 rests on something read by eye. The total itself is a question: see line 3 of the Quantities sheet, question 6."),
    ("question", "question", "Of it 12.0 m2 is a question and 0.0 m2 rests on something read by eye. The total itself is a question: see line 3 of the Quantities sheet, question 6."),
    ("read by eye", "read by eye", "Of it 0.0 m2 is a question and 12.0 m2 rests on something read by eye."),
    ("readings agree", "readings agree", "Of it 0.0 m2 is a question and 0.0 m2 rests on something read by eye.")])
def test_the_first_sheet_says_when_a_house_total_is_itself_a_question(total, room, want):
    pytest.importorskip("pymupdf")
    pytest.importorskip("numpy")
    from proto.w1272.house import total_in_words

    def line(n, storey, what, m2, status, apart=False):
        return {"n": n, "storey": storey, "item": li.FLOOR, "what": what, "quantity": m2, "unit": "m2", "status": status, "apart": apart, "asked": ["differ"] if status == "question" else []}
    got = [line(1, G, "Hall", 12.0, room), line(2, G, "Shed", 5.0, "question", True), line(3, li.HOUSE, li.TOTAL, 12.0, total)]
    assert total_in_words(got, li.FLOOR, {"differ": 6}) == f"Floor area, whole house: 12.0 m2. {want} Not in it: shed, 5.0 m2."
    assert total_in_words(got[:2], li.FLOOR, {}) is None


def test_a_house_is_no_better_than_the_total_of_one_storey():
    got = [replace(x, known=Basis.CALCULATED, doubts=()) for x in lines(readings())[1] if x.what != li.TOTAL and x.item == li.FLOOR]
    got = li.doubted(li.with_totals(got), lambda x: [Doubt("differ", F, DIFFER, found="the second reading gave 50.00 m2")] if (x.storey, x.what) == (F, li.TOTAL) else ())
    house = get(got, li.HOUSE, li.FLOOR)
    assert house.basis is Basis.ASSUMED and house.questions == (DIFFER,) and "the First floor total is a question of its own" in house.how
    assert get(got, G, li.FLOOR, li.TOTAL).clear and all(x.clear for x in got if x.what != li.TOTAL)
