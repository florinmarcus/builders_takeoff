"""The windows and outside doors of the openings' step on the list (W1.368; architecture/design/quantities.md, "Windows and outside doors on the list").
The house of `joblist_house.py`; every number by hand."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, Source, Value
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from tests import joblist_house as d

G, F = "Ground floor", "First floor"
OPEN = "Kitchen + Dining Room (one open space)"
HIGH = eye.Height(2.4, Source("S-1", 1, "read by eye: a section"))
SOUTH, NORTH = ("S", -0.15), ("N", 6.15)
D9 = {"id": "K1", "wall": "S", "at": [6.5, -0.15], "hole": [1.0, 2.1], "mark": "D9"}


def opening(n, side, x, size=(1.2, 1.2), what="window", mark=None, why=(), basis="schedule", **more):
    """One the step holds, `x` metres along the plan. A size with no height is as drawn."""
    kind = {"window": "window", "open way": "opening"}.get(what, "door")
    wide, high = [size[0], basis if size[1] else "scaled"], [size[1], basis if size[1] else "missing"]
    return {"id": f"O{n}", "what": what, "wall": side[0], "places": [f"K{n}"], "at": [x, side[1]], "drawn_m": size[0], "mark": mark, "why": list(why), "opening": f"O{n}", "kind": kind, "width": wide, "height": high, **more}


def found(*held, not_held=(), loose=(), asked=(), **more):
    return {"storey": G, "openings": list(held), "not_held": list(not_held), "loose_tags": list(loose), "tags_beside_the_plan": [], "roof_lights": [], "storey_questions": list(asked), **more}


def hold(openings, doors=None, a=None, seen=(HIGH,)):
    return h.hold([h.Reading(G, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen), openings=openings)])


def get(held, item, what=None):
    out = [x for x in li.lines(held) if x.item == item and what in (None, x.what)]
    assert len(out) == 1, [(x.item, x.what) for x in li.lines(held)]
    return out[0]


def told(held):
    return {(x.storey, x.item, x.what, round(x.quantity, 3), x.basis, x.questions, x.how) for x in li.lines(held)}


# ---- what each line is ---------------------------------------------------------------------------------------

def test_windows_are_counted_by_size_with_their_tags():
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1"), opening(2, SOUTH, 6.5, mark="W2"), opening(3, NORTH, 6.5, (0.6, 1.0), mark="W3")))
    assert {(x.what, x.quantity, x.unit) for x in li.lines(held) if x.item == li.WINDOW} == {
        ("opening 1200 x 1200 mm, as the schedule prints it", 2, "nr"), ("opening 600 x 1000 mm, as the schedule prints it", 1, "nr")}
    assert get(held, li.WINDOW, "opening 1200 x 1200 mm, as the schedule prints it").how.startswith("counted: W1, W2")
    assert held.refused == [] and all(x.sources and set(x.elements) <= {*held.model.openings} for x in li.lines(held) if x.item == li.WINDOW)


def test_a_window_comes_off_the_walls_of_its_room_and_off_no_skirting():
    held = hold(found(opening(1, SOUTH, 6.5, mark="W1"), opening(2, NORTH, 6.5, (0.6, 1.0), mark="W2")))
    room = get(held, li.ROOM_WALLS, "Garage")                 # 2 x (2.9 + 6.0) x 2.4 = 42.72, less 1.44 and 0.60
    assert room.quantity == pytest.approx(40.68) and "less 2.04 m2 for 2 opening(s)" in room.how and "windows are not read" not in room.how
    assert get(held, li.PERIMETER, "Garage").quantity == pytest.approx(17.8)
    assert get(held, li.ROOM_WALLS, OPEN).quantity == pytest.approx(52.8)            # 22.0 x 2.4


def test_an_outside_door_newly_found_comes_off_walls_and_skirting():
    held = hold(found(opening(1, SOUTH, 6.5, (1.0, 2.1), "outside door", "D9"), opening(2, NORTH, 6.5, (0.8, 2.0), "open way")))
    assert get(held, li.PERIMETER, "Garage").quantity == pytest.approx(16.0) and get(held, li.ROOM_WALLS, "Garage").quantity == pytest.approx(42.72 - 2.1 - 1.6)
    assert get(held, li.OUTSIDE_DOOR).quantity == 1 and get(held, li.OUTSIDE_WAY).quantity == 1


def test_an_opening_with_no_height_stands_by_its_tag_and_is_named_as_not_taken_off():
    held = hold(found(opening(1, SOUTH, 6.5, (1.2, None), mark="W1"), opening(2, NORTH, 6.5, (0.6, None))))
    assert {x.what for x in li.lines(held) if x.item == li.WINDOW} == {"W1: opening 1200 mm wide, height not read, as drawn: no printed size read",
                                                                     "no tag, at (6.5, 6.2): opening 600 mm wide, height not read, as drawn: no printed size read"}
    room = get(held, li.ROOM_WALLS, "Garage")
    assert room.quantity == pytest.approx(42.72) and "W1, no tag, at (6.5, 6.2)" in room.how and room.basis is Basis.ASSUMED
    assert all(x.basis is Basis.ASSUMED and any("No height was read" in q for q in x.questions) for x in li.lines(held) if x.item == li.WINDOW)
    assert sum(q.cause.startswith("No height was read") for q in held.model.questions.values()) == 1


def test_an_opening_taller_than_its_room_takes_no_more_than_the_wall():
    held = hold(found(opening(1, SOUTH, 6.5, (1.0, 3.0), mark="W1")))
    assert get(held, li.ROOM_WALLS, "Garage").quantity == pytest.approx(42.72 - 2.4)


# ---- found by both steps -------------------------------------------------------------------------------------

@pytest.mark.parametrize("theirs", [(6.5, "D9"), (6.6, None)])
def test_an_outside_door_both_steps_found_is_one_and_its_line_as_before(theirs):
    doors = d.doors(outside=[D9])
    before, after = hold(None, doors), hold(found(opening(1, SOUTH, theirs[0], (1.0, 2.1), "outside door", theirs[1])), doors)
    x, y = get(before, li.OUTSIDE_DOOR), get(after, li.OUTSIDE_DOOR)
    assert (x.quantity, x.what, x.how, x.basis) == (y.quantity, y.what, y.how, y.basis) == (1, "opening 1000 x 2100 mm, as the schedule prints it", "counted: D9", Basis.CALCULATED)
    assert get(before, li.PERIMETER, "Garage").quantity == get(after, li.PERIMETER, "Garage").quantity == pytest.approx(16.8)


def test_a_tag_at_no_place_and_its_door_are_one():
    doors = d.doors(loose=[{"mark": "D9", "at": [6.9, -0.6], "hole": [1.0, 2.1]}])
    held = hold(found(opening(1, SOUTH, 6.5, (1.0, 2.1), "outside door", "D-9")), doors)
    assert get(held, li.OUTSIDE_DOOR).quantity == 1 and get(held, li.OUTSIDE_DOOR).basis is Basis.CALCULATED


def test_the_size_one_step_did_not_read_comes_from_the_other_and_two_printed_sizes_are_asked_about():
    one = hold(found(opening(1, SOUTH, 6.5, (1.0, None), "outside door")), d.doors(outside=[D9]))
    assert get(one, li.OUTSIDE_DOOR).what == "opening 1000 x 2100 mm, as the schedule prints it"
    two = hold(found(opening(1, SOUTH, 6.5, (1.2, 2.1), "outside door", "D9")), d.doors(outside=[D9]))
    assert any("1200 and 1000 mm wide" in q for q in get(two, li.OUTSIDE_DOOR).questions)


def test_a_door_in_one_step_and_a_window_in_the_other_is_one_opening_and_asked():
    held = hold(found(opening(1, SOUTH, 6.5, (1.0, 2.1), mark="D9")), d.doors(outside=[D9]))
    assert len(held.model.openings) == 1 and any("calls it a window and the other a door" in q for q in get(held, li.WINDOW).questions)


def test_an_outside_door_the_new_step_did_not_find_is_kept_and_asked():
    held = hold(found(), d.doors(outside=[D9]))
    x = get(held, li.OUTSIDE_DOOR)
    assert x.quantity == 1 and any("found none here" in q for q in x.questions)


def test_two_doors_side_by_side_are_two():
    held = hold(found(opening(1, SOUTH, 5.8, (1.0, 2.1), "outside door", "D8")), d.doors(outside=[{**D9, "at": [6.9, -0.15]}]))
    assert sum(x.quantity for x in li.lines(held) if x.item == li.OUTSIDE_DOOR) == 2


# ---- nothing is dropped, nothing is surer than the file ------------------------------------------------------

def test_an_opening_with_no_wall_held_is_a_question_and_in_no_count():
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1"), opening(2, ("X9", -2.0), 2.5, mark="W2")))
    assert get(held, li.WINDOW).quantity == 1 and any("Window, W2, was found and could not be held" in q for q in get(held, li.WINDOW).questions)


@pytest.mark.parametrize(("what", "skirting"), [("window", False), ("curtain wall", True), ("cannot tell", True), ("outside door", True)])
def test_what_is_lost_doubts_the_walls_beside_it_and_the_skirting_unless_it_is_a_window(what, skirting):
    lost = {"id": "O7", "what": what, "wall": "S", "at": [6.5, -0.15], "drawn_m": 1.0, "mark": "X7", "why": ["its ends were not found"], "message": "no width"}
    held = hold(found(not_held=[lost]))
    says = {i: any("could not be held, so it is not counted" in q for q in get(held, i, "Garage").questions) for i in (li.ROOM_WALLS, li.PERIMETER)}
    assert says == {li.ROOM_WALLS: True, li.PERIMETER: skirting}
    assert not any("X7" in q for q in get(held, li.ROOM_WALLS, OPEN).questions)


@pytest.mark.parametrize(("more", "words"), [
    ({"not_held": [{"id": "O7", "what": "curtain wall", "wall": "S", "at": [6.5, -0.15], "drawn_m": 2.0, "mark": "W7", "why": ["a curtain wall: is it glazing in this wall?"], "message": "asked first"}]}, "Curtain wall, W7"),
    ({"loose": [{"mark": "W8", "at": [6.5, 3.0], "prints": [[6.5, 3.0], [2.0, 2.0]], "again": True, "why": ["tag W8: no opening stands by it"], "width": [0.9, "schedule"], "height": [1.0, "schedule"]}]}, "the tag W8 at 2 places"),
    ({"asked": ["the plan prints no tag for any window or outside door"]}, "the plan prints no tag"),
    ({"job_questions": ["the schedule prints W4, and no plan read shows it: where does it stand?"]}, "The schedule prints W4")])
@pytest.mark.parametrize("held_", [(), (opening(1, SOUTH, 2.5, mark="W1"),)])
def test_what_is_not_held_and_what_the_step_asks_stand_on_a_line(more, words, held_):
    held = hold(found(*held_, **more))
    on = [q for x in li.lines(held) for q in x.questions]
    assert any(words in q for q in on)
    assert not held_ or any(words in q for q in get(held, li.WINDOW).questions)


def test_a_doubt_that_openings_share_is_one_question_and_no_line_is_surer_than_the_file():
    why = ["no tag stands at it"]
    held = hold(found(opening(1, SOUTH, 2.5, why=why), opening(2, SOUTH, 6.5, why=why), opening(3, NORTH, 6.5, (0.6, 1.0), mark="W3", why=["the column says frame"], basis="assumed")))
    assert sum("no tag stands at it" in q.cause for q in held.model.questions.values()) == 1
    assert {x.basis for x in li.lines(held) if x.item == li.WINDOW} == {Basis.ASSUMED} and get(held, li.ROOM_WALLS, "Garage").basis is Basis.ASSUMED


def test_a_window_too_tall_for_its_wall_keeps_its_size_in_the_line_and_comes_off_nothing(monkeypatch):
    add = BimModel.add_wall
    monkeypatch.setattr(BimModel, "add_wall", lambda self, w: add(self, replace(w, height=Value(2.6, Basis.SCHEDULE)) if w.external else w))
    held = hold(found(opening(1, SOUTH, 6.5, (1.2, 2.9), mark="W1")))
    x, room = get(held, li.WINDOW), get(held, li.ROOM_WALLS, "Garage")
    assert x.what == "opening 1200 x 2900 mm, as the schedule prints it" and any("taller than the height given for its wall" in q for q in x.questions)
    assert room.quantity == pytest.approx(42.72) and "not taken off, with no height we could use: W1" in room.how
    assert [o.height.number for o in held.model.openings.values()] == [None]


def test_an_opening_an_answer_took_out_of_the_other_step_is_out_of_this_one():
    doors, look = d.doors(outside=[D9]), found(opening(1, SOUTH, 6.5, (1.0, 2.1), "outside door", "D9"))
    r = h.Reading(G, d.ground(), doors, 50, "P-1", seen=(HIGH,), openings=look)
    assert len(h.hold([r]).model.openings) == 1 and not h.hold([r], without=frozenset({(G, "tag D9")})).model.openings


def test_roof_lights_and_sills_are_named_as_not_measured():
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1"), roof_lights=["RL1", "RL2"]))
    said = {(x.name, x.storey) for x in needs.left_out(held)}
    assert ("Roof lights, by their tags: 2", G) in said and ("Window sills and lintels", None) in said


@pytest.mark.parametrize("both", [False, True])
def test_an_opening_whose_printed_width_runs_past_the_walls_end_is_moved_into_it_as_a_door_is(both):
    """A wall 3 m long with a square end, and a hole drawn to run 120 mm past it."""
    a = d.ground()
    a["walls"]["X"] = d.wall(((0, -5.0), (3, -5.0)), ((0, -4.7), (3, -4.7)), True)
    at = [2.62, -4.85]
    held = hold(found(opening(1, ("X", at[1]), at[0], (1.0, 2.1), "outside door", "D9")), d.doors(outside=[{**D9, "wall": "X", "at": at}]) if both else None, a)
    assert get(held, li.OUTSIDE_DOOR).quantity == 1 and held.refused == []


def test_the_doubt_on_a_loose_tags_size_stays_when_its_door_is_found():
    row = "the schedule prints two sizes for it"
    doors = d.doors(loose=[{"mark": "D9", "at": [6.9, -0.6], "hole": [1.0, 2.1], "by_schedule": [row]}])
    held = hold(found(opening(1, SOUTH, 6.5, (1.0, None), "outside door", "D9")), doors)
    said = get(held, li.OUTSIDE_DOOR).questions
    assert any(row in q for q in said) and not any("could not tell its exact place" in q for q in said)


# ---- who is this opening: a case a row of the table on the design page

def both(look, doors=None, said=None):
    r = h.Reading(G, d.ground(), doors or d.doors(), 50, "P-1", seen=(HIGH,), openings=look)
    return an.work([[r], [r]], said=said)


def spots(w, words):
    """Each place asked about, by the words of its question."""
    return {s.place: s for q in w.questions for s in q.spots if words in s.text}


def out(tag, x, **more):
    return {**D9, "mark": tag, "at": [x, -0.15], **more}


def seen_door(n, x, tag):
    return opening(n, SOUTH, x, (1.0, 2.1), "outside door", tag)


@pytest.mark.parametrize(("ours", "theirs"), [("D9", "D9"), ("D9", "D-9"), (None, "D9"), ("D9", None), (None, None)])
def test_rows_1_to_3_both_steps_one_tag_or_none_is_one_door_and_no_question_on_its_tag(ours, theirs):
    inner = {"id": "D1", "kind": "door", "wall": "S", "at": [6.5, -0.15], "outside": True, "hole_w": [1.0, "schedule"], "hole_h": [2.1, "schedule"], "leaf": "single", "leaf_w": None, "mark": theirs, "doubts": []}
    w = both(found(seen_door(1, 6.5, ours)), d.doors(inner))
    line, = (x for x in w.lines if x.item == li.OUTSIDE_DOOR)
    assert line.quantity == 1 and not spots(w, "two tags")
    o, = w.both[0].model.openings.values()
    assert o.mark == (ours or theirs)


def test_row_4_two_different_tags_on_one_door_are_asked_about():
    w = both(found(seen_door(1, 6.5, "D8")), d.doors(outside=[out("D9", 6.5)]))
    line, = (x for x in w.lines if x.item == li.OUTSIDE_DOOR)
    assert line.quantity == 1 and not line.clear
    asked, = spots(w, "two tags").values()
    assert "D8" in asked.text and "D9" in asked.text


@pytest.mark.parametrize("look", [None, found(seen_door(1, 2.0, "D9"), seen_door(2, 6.5, "D9"))])
def test_row_5_one_tag_on_two_doors_an_answer_reaches_the_one_asked_about(look):
    why = "the schedule prints two sizes for it"
    doors = d.doors(outside=[out("D9", 2.0, by_schedule=[why]), out("D9", 6.5)])
    w = both(look, doors)
    assert sum(x.quantity for x in w.lines if x.item == li.OUTSIDE_DOOR) == 2
    asked, = spots(w, why)
    assert asked != f"door|{G}|tag D9"
    now = both(look, doors, {asked: "no"})
    assert [round(o.offset.number + o.width.number / 2 - 0.15, 2) for o in now.both[0].model.openings.values()] == [6.5]
    old = both(look, doors, {f"door|{G}|tag D9": "no"})       # from before: it fits both, so it settles neither
    assert len(old.both[0].model.openings) == 2 and spots(old, why)[asked].answer == ""


def test_row_5_an_answer_from_before_stays_with_the_one_door_its_tag_fits():
    doors = d.doors(outside=[out("D9", 2.0, by_schedule=["the schedule prints two sizes for it"])])
    assert not both(None, doors, {f"door|{G}|tag D9": "no"}).both[0].model.openings


def not_held(n, tag, x):
    return {**opening(n, SOUTH, x, (1.0, 1.0), mark=tag), "message": "no room for it"}


def loose(tag, x):
    return {"mark": tag, "at": [x, -1.0], "prints": [[x, -1.0]], "why": ["no opening stands by it"], "width": [1.0, "schedule"], "height": [1.0, "schedule"]}


@pytest.mark.parametrize("look", [
    found(not_held=[not_held(1, "W1", 6.0), not_held(2, "W2", 6.3)]), found(not_held=[not_held(1, None, 6.0), not_held(2, None, 6.3)]),
    found(not_held=[not_held(1, "W1", 6.0), not_held(2, "W1", 6.3)]), found(loose=[loose("W8", 6.0), loose("W9", 6.3)]), found(loose=[loose("W8", 6.0), loose("W8", 6.3)])],
    ids=["row 6: two tags", "row 7: no tag", "row 6: one tag twice", "row 8: two loose tags", "row 8: one loose tag twice"])
def test_rows_6_to_8_two_that_are_not_held_are_two_places_and_an_answer_settles_one(look):
    asked = spots(w := both(look), "not counted")
    assert len(asked) == 2 and len({s.text for s in asked.values()}) == 2
    first, other = asked
    after = spots(both(look, said={first: "no"}), "not counted")
    assert after[first].settled and not after[other].settled
    assert w.both[0].model.openings == {}


def test_a_door_with_a_tag_like_one_of_our_own_ids_is_no_other_door():
    """Lost by the inside doors' step: O1 and O2 are what the sheet prints."""
    lost = [{**out(t, x), "wall": "gone"} for t, x in (("O1", 6.0), ("O2", 6.3))]
    assert len(spots(both(None, d.doors(outside=lost)), "could not be held")) == 2


# ---- one look, two readings ----------------------------------------------------------------------------------

def reading(st, a, openings=None):
    return h.Reading(st, a, d.doors(), 50, "P-1", seen=(HIGH,), openings=openings)


def test_one_look_stands_on_both_readings_walls_and_is_never_two_readings_that_agree():
    two = d.ground()
    two["walls"] = {f"Z{i}" if w["external"] else i: {**w, "id": f"Z{i}" if w["external"] else i} for i, w in two["walls"].items()}
    for r in two["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop if e["id"] in "SENW"):
            e["id"] = f"Z{e['id']}"
    look = found(opening(1, SOUTH, 2.5, mark="W1"), opening(2, SOUTH, 6.5, (1.0, 2.1), "outside door", "D9"))
    w = an.work([[reading(G, d.ground(), look)], [reading(G, two, look)]])
    assert not any("reading" in q for x in w.lines if x.item in (li.WINDOW, li.OUTSIDE_DOOR) for q in x.questions)
    for x in w.lines:
        if x.item in (li.WINDOW, li.OUTSIDE_DOOR) or (x.item == li.PERIMETER and x.what == "Garage"):
            assert x.basis is Basis.BY_EYE and not x.clear and "looked for once" in x.how


def test_a_window_with_no_tag_has_one_name_in_both_readings():
    """The second reading's front is 60 mm thicker outside: the look, and so the window's place, is the same."""
    two = d.ground()
    for f in ("face_a", "face_b"):
        two["walls"]["S"][f] = [[x, y - (0.06 if y < -0.1 else 0.0)] for x, y in two["walls"]["S"][f]]
    look = found(opening(1, SOUTH, 2.5, (1.2, None)))
    w = an.work([[reading(G, d.ground(), look)], [reading(G, two, look)]])
    x, = (x for x in w.lines if x.item == li.WINDOW)
    assert "(2.5, -0.1)" in x.what or "(2.5, -0.2)" in x.what
    assert not any("reading" in q for q in x.questions)


def test_with_no_file_the_list_is_word_for_word_as_before():
    doors = d.doors(d.door(1, "P", (5.05, 3.0)), outside=[D9])
    held = hold(None, doors)
    assert not {li.WINDOW, li.OUTSIDE_WAY} & {x.item for x in li.lines(held)} and "windows are not read, so none is taken off" in get(held, li.ROOM_WALLS, "Garage").how
    assert ("Windows: count, size, sills, lintels", None, "Windows are not read yet.") in {(x.name, x.storey, x.why) for x in needs.not_measured(li.lines(held), (G, F))}


def test_a_storey_looked_at_with_no_window_is_told_from_one_nobody_looked_at():
    held = h.hold([reading(G, d.ground(), found()), reading(F, d.upper())])
    said = {x.storey: x.why for x in needs.not_measured(li.lines(held), (G, F), looked=held.looked) if x.name.startswith("Windows")}
    assert said == {G: needs.NOT_FOUND, F: "Windows are not read yet."}
