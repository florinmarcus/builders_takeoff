"""The list of a whole house from its BIM model (W1.272; architecture/design/quantities.md). The house is drawn in `joblist_house.py`; numbers by hand."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist.compare import DIFFER, changed, compare, pair_rooms
from tests import joblist_house as d

SEEN = Source("S-1", 1, "read by eye: a section")
G, F = "Ground floor", "First floor"


def readings(ground=None, upper=None, g_doors=None, f_doors=None, seen_g=(), seen_f=(), **more):
    return [h.Reading(G, ground or d.ground(), g_doors or d.doors(), 50, "P-1", seen=tuple(seen_g), **more),
            h.Reading(F, upper or d.upper(), f_doors or d.doors(), 50, "P-1", seen=tuple(seen_f), **more)]


def lines(rs, asks=()):
    held = h.hold(rs, asks)
    assert held.refused == ()
    return held.model, li.lines(held.model, asks)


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
    assert (x.quantity, x.basis, x.questions) == (pytest.approx(17.4), Basis.ASSUMED, (h.CEILING,))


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
    assert x.quantity == pytest.approx(8.3 + 8.3 + 6.3) and not x.clear and h.NO_RING in x.questions
    assert [(n.name, n.storey) for n in needs.not_measured(got, (G, F)) if "round the outside" in n.name] == [("Outside walls, length round the outside face", G)]


def test_a_stair_a_scrap_and_a_refused_wall_are_questions_never_lines():
    a = d.ground()
    a["rooms"]["R2"]["ceiling"] = "none"
    a["walls"]["X"] = {**d.wall(((3.0, 1.0), (3.0, 2.0)), ((3.02, 1.0), (3.02, 2.0))), "id": "X"}       # 20 mm thick: refused
    held = h.hold(readings(ground=a))
    got = li.lines(held.model)
    assert len(held.refused) == 1 and "thickness" in held.refused[0]
    assert "Utility" not in {x.what for x in got}
    causes = [q.cause for q in held.model.questions.values()]
    assert h.STAIR in causes and any("could not be held" in c for c in causes)


def test_a_lift_printed_in_a_room_and_a_room_with_no_name():
    a = d.ground()
    a["unsure_texts"] = [{"text": "Lift", "box": [*d.at(6.4, 3.1), *d.at(6.6, 2.9)]}]
    a["rooms"]["R3"]["names"] = []
    _, got = lines(readings(ground=a))
    x = get(got, G, li.FLOOR, 'Room with no name read (sheet prints "Lift")')
    assert not x.clear and h.LIFT_IN in x.questions


def test_what_is_not_in_the_list_is_said():
    _, got = lines(readings())
    said = {n.name: n.storey for n in needs.not_measured(got, (G, F))}
    assert said["Inside doors"] is None and said["Storey heights and wall heights"] is None and "Floor area" not in said


def test_a_door_with_no_width_is_counted_and_the_skirting_beside_it_is_named():
    m, got = lines(readings(g_doors=d.doors(d.door(1, "P", (5.05, 3.0), hole_w=[None, "missing"], leaf_w=[None, "missing"]))))
    x = get(got, G, li.INSIDE_DOOR)
    assert (x.quantity, x.what, x.basis) == (1, "single leaf width not read, 2040 mm high", Basis.ASSUMED) and h.NO_WIDTH in x.questions
    assert [y.what for y in got if y.item == li.PERIMETER and y.storey == G] == ["Utility", li.TOTAL]
    assert [(n.name, n.storey) for n in needs.left_out(m, ())] == [("Skirting: Kitchen + Dining Room (one open space)", G), ("Skirting: Garage", G)]


def test_a_ceiling_only_the_plan_calls_flat_is_a_question_too():
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "flat"
    x = get(lines(readings(ground=a))[1], G, li.CEILING, "Garage")
    assert x.basis is Basis.ASSUMED and h.CEILING in x.questions


def test_a_storey_with_its_stair_drawn_does_not_look_for_it_in_the_corridor():
    a = d.upper()
    assert h.STAIR_IN in get(lines(readings())[1], F, li.FLOOR, "Landing").questions
    a["rooms"]["R2"]["ceiling"] = "none"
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


def test_a_bay_with_no_such_room_is_said():
    m, _ = lines(readings(seen_g=[eye.Bay("Lounge", (2.5, -0.3), 2.0, 1.4, 0.6, SEEN)]))
    assert any("bay was seen by eye" in q.cause for q in m.questions.values())


def test_a_ceiling_and_a_level_read_by_eye_name_their_sheet():
    m, got = lines(readings(seen_g=[eye.Level(0.0, SEEN), eye.Ceiling(("Garage",), "flat", SEEN), eye.Ceiling(("Utility",), "sloping or stepped", SEEN)], seen_f=[eye.Level(2.7, SEEN)]))
    x = get(got, G, li.CEILING, "Garage")
    assert x.basis is Basis.BY_EYE and SEEN in x.sources and h.CEILING not in x.questions
    assert li.SLOPES in get(got, G, li.CEILING, "Utility").questions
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
    assert [(n.name, n.storey) for n in needs.left_out(m, ())] == [("Ceiling: Utility", G)]
    assert next(q.elements for q in m.questions.values() if q.cause == h.OPEN_ABOVE) == ("R2",)
    assert all("R2" not in q.elements for q in m.questions.values() if q.cause == h.CEILING)


@pytest.mark.parametrize(("sides", "corner"), [((3.0, 2.0), None), ((9.0, 2.0), (0.0, 0.0))])
def test_a_hole_that_cannot_be_held_is_a_question_on_both_storeys(sides, corner):
    held = h.hold(readings(seen_f=[eye.Hole("Landing", sides, SEEN, corner, ("Kitchen",))]))
    got = li.lines(held.model)
    assert held.model.holes == {} and len(held.refused) == (corner is not None)
    x, below = get(got, F, li.FLOOR, "Landing"), get(got, G, li.CEILING, "Kitchen + Dining Room (one open space)")
    assert x.quantity == pytest.approx(30.0) and not x.clear and any(q.startswith(h.FLOOR_HOLE) for q in x.questions)
    assert any(q.startswith(h.CEILING_HOLE) for q in below.questions)
    assert not any(q.startswith(h.CEILING_HOLE) for q in get(got, G, li.FLOOR, "Kitchen + Dining Room (one open space)").questions)


# ---- questions to the estimator, and their answers -----------------------------------------------------------

def ask(n, kind, meanwhile, **more):
    return ak.Ask(n, kind, f"Question {n}?", {c: f"answer: {c}" for c in ak.CHOICES[kind]}, meanwhile, **more)


ASKS = (ask(1, ak.SCALING, "yes"), ask(2, ak.SKIRTING, "all", rooms=((F, "Bathroom"),), units=((G, "Kitchen"),)), ask(3, ak.APART, "apart", rooms=((G, "Garage"),)),
        ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9)), ask(5, ak.CEILING, "flat", rooms=((F, "Landing"),)))
OPEN = "Kitchen + Dining Room (one open space)"


def answers(**said):
    asks = ak.answered(ASKS, {k[1:]: v for k, v in said.items()})
    return lines(readings(), asks)


def test_until_answered_each_line_stands_and_says_what_it_waits_for():
    _, got = answers()
    assert get(got, G, li.FLOOR, OPEN).waits == (1, 4) and get(got, G, li.PERIMETER, OPEN).waits == (1, 2, 4)
    assert get(got, F, li.CEILING, "Landing").waits == (1, 5) and not get(got, F, li.CEILING, "Landing").clear
    garage, total = get(got, G, li.FLOOR, "Garage"), get(got, G, li.FLOOR, li.TOTAL)
    assert garage.apart and total.quantity == pytest.approx(29.59) and garage.what in total.how
    assert "question 1: all of it waits" in total.how and "question 4: 25.59 m2 of it waits" in total.how
    assert not any(x.clear for x in got if x.unit != "nr")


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
    m, got = answers(q2="not wet")
    assert not [x for x in got if x.item == li.PERIMETER and x.what == "Bathroom"]
    assert get(got, F, li.PERIMETER, li.TOTAL).quantity == pytest.approx(22.0)
    asks = ak.answered(ASKS, {"2": "not wet"})
    assert [(n.name, n.storey) for n in needs.left_out(m, asks)] == [("Skirting: Bathroom", F)]
    behind = get(answers(q2="not wet, not behind units")[1], G, li.PERIMETER, OPEN)
    assert li.UNITS in behind.questions and behind.basis is Basis.ASSUMED


def test_one_space_parted_where_the_estimator_said():
    # The line runs north to south at x = 2.1: kitchen 2.1 x 3.9 = 8.19, dining room 2.9 x 6.0 = 17.40. The cut side has no wall: 2.1 + 2.1 + 3.9 = 8.1 round the kitchen.
    m, got = answers(q4="two")
    kitchen, dining = get(got, G, li.FLOOR, "Kitchen"), get(got, G, li.FLOOR, "Dining Room")
    assert (kitchen.quantity, dining.quantity) == (pytest.approx(8.19), pytest.approx(17.4))
    assert kitchen.basis is Basis.SAID and kitchen.waits == (1,)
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
        assert get(got, G, li.FLOOR, name).quantity == pytest.approx(m2) and h.UNSURE_SIDE not in get(got, G, li.FLOOR, name).questions


@pytest.mark.parametrize("wrong", [{"along": "z"}, {"corner": None}, {"rooms": ()}])
def test_a_split_that_does_not_say_where_is_an_error(wrong):
    with pytest.raises(ValueError, match="question 4"):
        ask(4, ak.SPLIT, "two", **{"rooms": ((G, "Kitchen"),), "corner": (2.1, 3.9), **wrong})


def test_skirting_left_out_by_a_guess_is_listed_apart_and_the_total_waits():
    asks = (ask(2, ak.SKIRTING, "not wet", rooms=((F, "Bathroom"),)),)
    m, got = lines(readings(), asks)
    x, total = get(got, F, li.PERIMETER, "Bathroom"), get(got, F, li.PERIMETER, li.TOTAL)
    assert x.apart and x.waits == (2,) and x.quantity == pytest.approx(17.8)
    assert total.quantity == pytest.approx(22.0) and total.waits == (2,) and "Bathroom, 17.80 m" in total.how
    assert needs.left_out(m, asks) == []


def test_a_guess_not_to_scale_is_a_question_until_answered():
    _, got = lines(readings(), (ask(1, ak.SCALING, "no"),))
    x = get(got, F, li.FLOOR, "Bathroom")
    assert x.waits == (1,) and x.basis is Basis.ASSUMED


def test_a_ceiling_the_estimator_called_flat_is_said_not_drawn():
    well = [eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))]      # the stairwell is known, so the ceiling is all that was asked
    x = get(lines(readings(seen_f=well), ak.answered(ASKS, {"1": "yes", "5": "flat"}))[1], F, li.CEILING, "Landing")
    assert x.basis is Basis.SAID and x.clear and x.quantity == pytest.approx(30.0)
    assert li.SLOPES in get(answers(q5="sloping")[1], F, li.CEILING, "Landing").questions


def test_no_scaling_makes_every_length_and_area_a_question():
    got = answers(q1="no")[1]
    assert all(li.SCALED_NO in x.questions and x.basis is Basis.ASSUMED for x in got if x.unit != "nr" and x.what != li.TOTAL)
    assert get(answers(q1="yes")[1], F, li.FLOOR, "Landing").questions == (h.STAIR_IN,)


def test_an_answer_that_is_no_choice_is_an_error():
    with pytest.raises(ValueError):
        ak.answered(ASKS, {"3": "maybe"})
    with pytest.raises(ValueError):
        ak.answered(ASKS, {"9": "in"})


def test_what_changed_names_only_the_lines_that_moved():
    (a, was), (b, now) = answers(), answers(q3="in")
    got = changed(was, now, pair_rooms(a, b))
    assert {(y.storey, y.item, y.what) for _, y in got} == {(s, i, w) for i in (li.FLOOR, li.CEILING, li.PERIMETER) for s, w in ((G, "Garage"), (G, li.TOTAL), (li.HOUSE, li.TOTAL))}


def test_one_command_makes_the_list_again_from_the_answers(tmp_path: Path):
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
        {"name": n, "plan": str(tmp_path / "plan.pdf"), "box_mm": [0, 0, 200, 200], "scale": 50, "readings": [[saved(f"{k}.json", a), saved("doors.json", d.doors())]] * 2}
        for n, k, a in ((G, "g", d.ground()), (F, "f", d.upper()))],
        "asks": [{"number": 1, "kind": "scaling", "text": "May we?", "says": {"yes": "Yes", "no": "No"}, "meanwhile": "yes"},
                 {"number": 3, "kind": "apart", "text": "Does the garage count?", "says": {"in": "Yes", "apart": "Apart", "in, no skirting": "Floor only"}, "meanwhile": "apart", "rooms": [[G, "Garage"]]}]}
    path, said = saved("house.json", setting), saved("answers.json", {"3": {"answer": "in", "date": "2026-01-05"}})

    def run(out, *more):
        house.main(Path(path), tmp_path / out, *more)
        got = json.loads((tmp_path / out / "list.json").read_text())
        assert got["missed_marks"] == []
        return got, next(x["quantity"] for x in got["lines"] if x["storey"] == li.HOUSE and x["item"] == li.FLOOR)
    (before, small), (after, whole) = run("one"), run("two", Path(said))
    assert (small, whole) == (pytest.approx(76.99), pytest.approx(94.39))
    assert [(x["number"], x["said"], x["date"]) for x in after["asks"]] == [(1, None, None), (3, "Yes", "2026-01-05")]
    assert any(x["what"] == "Garage" and x["before"].endswith("listed apart") for x in after["changes"]) and before["changes"] == []
