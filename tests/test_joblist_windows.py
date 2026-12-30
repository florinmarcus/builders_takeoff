"""The windows of the openings' step on the list (W1.389; architecture/design/quantities.md, "Windows on the list").
The house of `joblist_house.py`; every number by hand."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis, BimModel, Source, Value
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import openings as op
from bim.joblist import questions as qs
from bim.joblist.compare import doors_apart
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
    return {"id": f"O{n}", "what": what, "wall": side[0], "places": [f"K{n}"], "at": [x, side[1]], "drawn_m": size[0], "mark": mark, "why": list(why), "kind": kind, "width": wide, "height": high, **more}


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


def test_windows_are_counted_by_size_with_their_tags():
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1"), opening(2, SOUTH, 6.5, mark="W2"), opening(3, NORTH, 6.5, (0.6, 1.0), mark="W3")))
    assert {(x.what, x.quantity, x.unit) for x in li.lines(held) if x.item == li.WINDOW} == {
        ("opening 1200 x 1200 mm, as the schedule prints it", 2, "nr"), ("opening 600 x 1000 mm, as the schedule prints it", 1, "nr")}
    assert get(held, li.WINDOW, "opening 1200 x 1200 mm, as the schedule prints it").how.startswith("counted: W1, W2")
    assert held.refused == [] and all(x.sources and set(x.elements) <= {*held.model.openings} for x in li.lines(held) if x.item == li.WINDOW)


def test_the_line_says_which_size_it_holds_and_what_the_frame_is():
    hole, frame = "the size is the structural opening's; its frame is 1.180 x 1.180 m", "the size is the frame's"
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1", size_of=hole), opening(2, SOUTH, 6.5, mark="W2", size_of=hole), opening(3, NORTH, 6.5, (0.6, 1.0), mark="W3", size_of=frame)))
    assert f"counted: W1, W2; {hole};" in get(held, li.WINDOW, "opening 1200 x 1200 mm, as the schedule prints it").how
    assert f"counted: W3; {frame};" in get(held, li.WINDOW, "opening 600 x 1000 mm, as the schedule prints it").how
    two = hold(found(opening(1, SOUTH, 2.5, mark="W1", size_of=hole), opening(2, SOUTH, 6.5, mark="W2", size_of=frame)))
    assert f"W1: {hole}; W2: {frame};" in get(two, li.WINDOW).how
    picked = "as wide as drawn: a.pdf, page 1 prints 1.200 m wide and 1.200 m high; not used: b.pdf, page 2 prints 1.500 m wide and 1.200 m high"
    assert f"counted: W1; {frame}; {picked};" in get(hold(found(opening(1, SOUTH, 2.5, mark="W1", size_of=frame, picked=picked))), li.WINDOW).how
    assert "the size is" not in get(hold(found(opening(1, SOUTH, 2.5, mark="W1"))), li.WINDOW).how               # a file from before


def test_a_window_comes_off_the_walls_of_its_room_and_off_no_skirting():
    held = hold(found(opening(1, SOUTH, 6.5, mark="W1"), opening(2, NORTH, 6.5, (0.6, 1.0), mark="W2")))
    room = get(held, li.ROOM_WALLS, "Garage")                 # 2 x (2.9 + 6.0) x 2.4 = 42.72, less 1.44 and 0.60
    assert room.quantity == pytest.approx(40.68) and "less 2.04 m2 for 2 opening(s)" in room.how and "windows are not read" not in room.how
    assert get(held, li.PERIMETER, "Garage").quantity == pytest.approx(17.8)
    assert get(held, li.ROOM_WALLS, OPEN).quantity == pytest.approx(52.8)            # 22.0 x 2.4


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


def test_an_opening_with_no_wall_held_is_a_question_and_in_no_count():
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1"), opening(2, ("X9", -2.0), 2.5, mark="W2")))
    assert get(held, li.WINDOW).quantity == 1 and any("Window, W2, was found and could not be held" in q for q in get(held, li.WINDOW).questions)


@pytest.mark.parametrize(("what", "skirting"), [("window", False), ("curtain wall", True), ("cannot tell", True)])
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


def test_a_doubt_that_windows_share_is_one_question_a_place_a_window_and_no_line_is_surer_than_the_file():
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


def test_roof_lights_and_sills_are_named_as_not_measured():
    held = hold(found(opening(1, SOUTH, 2.5, mark="W1"), roof_lights=["RL1", "RL2"]))
    said = {(x.name, x.storey) for x in needs.left_out(held)}
    assert ("Roof lights, by their tags: 2", G) in said and ("Window sills and lintels", None) in said


def reading(st, a, openings=None, doors=None):
    return h.Reading(st, a, doors or d.doors(), 50, "P-1", seen=(HIGH,), openings=openings)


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
    held = hold(None, d.doors(d.door(1, "P", (5.05, 3.0)), outside=[D9]))
    assert li.WINDOW not in {x.item for x in li.lines(held)} and "windows are not read, so none is taken off" in get(held, li.ROOM_WALLS, "Garage").how
    assert ("Windows: count, size, sills, lintels", None, "Windows are not read yet.") in {(x.name, x.storey, x.why) for x in needs.not_measured(li.lines(held), (G, F))}


def test_a_storey_looked_at_with_no_window_is_told_from_one_nobody_looked_at():
    held = h.hold([reading(G, d.ground(), found()), reading(F, d.upper())])
    said = {x.storey: x.why for x in needs.not_measured(li.lines(held), (G, F), looked=held.looked) if x.name.startswith("Windows")}
    assert said == {G: needs.NOT_FOUND, F: "Windows are not read yet."}


def both(look, doors=None, said=None):
    return an.work([[reading(G, d.ground(), look, doors)]] * 2, said=said)


def spots(w, words):
    """Each place asked about, by the words of its question."""
    return {s.place: s for q in w.questions for s in q.spots if words in s.text}


def test_one_look_stands_on_both_readings_walls_and_is_never_two_readings_that_agree():
    two = d.ground()
    two["walls"] = {f"Z{i}" if w["external"] else i: {**w, "id": f"Z{i}" if w["external"] else i} for i, w in two["walls"].items()}
    for r in two["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop if e["id"] in "SENW"):
            e["id"] = f"Z{e['id']}"
    look = found(opening(1, SOUTH, 2.5, mark="W1"))
    w = an.work([[reading(G, d.ground(), look)], [reading(G, two, look)]])
    x, = (x for x in w.lines if x.item == li.WINDOW)
    assert not any("reading" in q for q in x.questions) and x.basis is Basis.BY_EYE and not x.clear and "looked for once" in x.how


def not_held(n, tag, x):
    return {**opening(n, SOUTH, x, (1.0, 1.0), mark=tag), "message": "no room for it"}


def loose(tag, x):
    return {"mark": tag, "at": [x, -1.0], "prints": [[x, -1.0]], "why": ["no opening stands by it"], "width": [1.0, "schedule"], "height": [1.0, "schedule"]}


@pytest.mark.parametrize("look", [
    found(not_held=[not_held(1, "W1", 6.0), not_held(2, "W2", 6.3)]), found(not_held=[not_held(1, None, 6.0), not_held(2, None, 6.3)]),
    found(not_held=[not_held(1, "W1", 6.0), not_held(2, "W1", 6.3)]), found(loose=[loose("W8", 6.0), loose("W9", 6.3)]), found(loose=[loose("W8", 6.0), loose("W8", 6.3)])],
    ids=["two tags", "no tag", "one tag twice", "two loose tags", "one loose tag twice"])
def test_two_that_are_not_held_are_two_places_and_an_answer_settles_one(look):
    asked = spots(w := both(look), "not counted")
    assert len(asked) == 2 and len({s.text for s in asked.values()}) == 2
    first, other = asked
    after = spots(both(look, said={first: "no"}), "not counted")
    assert after[first].settled and not after[other].settled and w.both[0].model.openings == {}


def test_no_answer_about_a_window_takes_one_off_or_changes_a_number():
    """Every question the windows bring, every choice of it: the same windows, the same amounts; and none is clear for it."""
    look = found(opening(1, SOUTH, 2.0, mark="W1", why=["the column says frame"]), opening(2, SOUTH, 6.5, (1.0, None), why=["no tag stands at it"]), opening(3, NORTH, 6.5, why=["no tag stands at it"]),
                 not_held=[not_held(4, "W4", 2.5)], loose=[loose("W8", 6.0)], asked=["the plan prints no tag for some window", NO_TAGS])
    w = both(look)
    kinds = ("window", "no_height", "window_lost", "opening_lost", "openings_asked", "windows_asked")
    asked = [(s.place, c) for q in w.questions if q.id in kinds for s in q.spots for c in s.choices]
    assert {x.split("|")[0] for x, _ in asked} == set(kinds) and all(c.does in (qs.SETTLES, qs.KEPT) for _, c in asked)
    for place, c in asked:
        now = both(look, said={place: c.key})
        assert {x.key: x.quantity for x in now.lines} == {x.key: x.quantity for x in w.lines}, (place, c)
        assert not any(x.clear for x in now.lines if x.item == li.WINDOW)


def test_two_doubts_on_one_window_that_name_two_printed_tags_are_two_places():
    look = found(opening(1, SOUTH, 6.5, mark="W1", why=["the schedule has W1 twice", "the schedule has W2 twice"]))
    asked = spots(both(look), "twice")
    first, other = asked
    assert not spots(both(look, said={first: "yes"}), "twice")[other].settled


def test_a_window_where_an_outside_door_is_held_is_asked_about_and_the_door_is_as_before():
    doors = d.doors(outside=[D9])
    before, after = hold(None, doors), hold(found(opening(1, SOUTH, 6.5, (1.0, 2.1), mark="W1")), doors)
    assert get(before, li.OUTSIDE_DOOR) == get(after, li.OUTSIDE_DOOR)
    assert get(before, li.PERIMETER, "Garage").quantity == get(after, li.PERIMETER, "Garage").quantity
    assert any("Window, W1, was found and could not be held" in q for q in get(after, li.ROOM_WALLS, "Garage").questions)


def test_an_outside_door_the_look_found_is_on_no_line_and_named_as_not_compared():
    look = found(opening(1, SOUTH, 6.5, (1.0, 2.1), "outside door", "D9"), opening(2, NORTH, 6.5, (0.8, 2.0), "open way"), not_held=[{**not_held(3, "D8", 2.0), "what": "outside door"}])
    held = hold(look)
    assert held.model.openings == {} and not any("D9" in q or "D8" in q for x in li.lines(held) for q in x.questions)
    assert ("Outside doors and open ways our look at the outside walls found: 3", G) in {(x.name, x.storey) for x in needs.left_out(held)}


def test_a_loose_tag_the_doors_step_has_is_asked_about_once():
    look = found(loose=[loose("D9", 6.5)])
    assert not any("prints the tag D9" in d_.text for d_ in hold(look, d.doors(outside=[D9])).doubts) and any("prints the tag D9" in d_.text for d_ in hold(look).doubts)


def by_itself(at=(6.5, 3.0)):
    """The doors' step with one door drawn where no wall is held (W1.377), tag D9."""
    shut = [[at[0], at[1] - 0.4], [at[0], at[1] + 0.4]]
    return {**d.doors(), "alone": [{"id": "S1", "at": list(at), "shut": shut, "width_m": 0.8, "leaf": "single", "mark": "D9", "what": "inside door", "held": True}]}


def asks_for_d9(w):
    return any("prints the tag D9" in s.text for q in w.questions for s in q.spots)


@pytest.mark.parametrize(("at", "asked"), [((6.5, 3.0), False), ((5.05, 4.0), True)])
def test_a_loose_tag_of_a_door_held_by_itself_is_not_asked_about_beside_it(at, asked):
    """One the BIM model refuses, as it runs along a held wall, does not have the tag."""
    held = hold(found(loose=[loose("D9", 6.5)]), by_itself(at))
    assert bool(held.model.lone_doors) is not asked and any("prints the tag D9" in x.text for x in held.doubts) is asked


@pytest.mark.parametrize("which", [(True, False), (False, True)], ids=["first only", "second only"])
def test_a_loose_tag_of_a_door_one_reading_holds_by_itself_is_not_asked_about_in_the_other(which):
    w = two(found(loose=[loose("D9", 6.5)]), *(by_itself() if x else None for x in which))
    assert [bool(h_.model.lone_doors) for h_ in w.both] == list(which) and not asks_for_d9(w)
    assert asks_for_d9(two(found(loose=[loose("D9", 6.5)])))


def test_the_tag_of_a_door_held_by_itself_does_not_come_back_when_an_answer_takes_the_door_out():
    look = found(loose=[loose("D9", 6.5)])
    place, = [s.place for q in two(look, by_itself(), by_itself()).questions if q.id == "lone_door" for s in q.spots]
    w = two(look, by_itself(), by_itself(), {place: "no"})
    assert not any(h_.model.lone_doors for h_ in w.both) and not asks_for_d9(w)


def test_a_window_whose_width_runs_past_the_walls_end_is_moved_into_it():
    """A wall 3 m long with a square end, and a window drawn to run 120 mm past it."""
    a = d.ground()
    a["walls"]["X"] = d.wall(((0, -5.0), (3, -5.0)), ((0, -4.7), (3, -4.7)), True)
    held = hold(found(opening(1, ("X", -4.85), 2.62, (1.0, 1.2), mark="W1")), None, a)
    assert get(held, li.WINDOW).quantity == 1 and held.refused == []


@pytest.mark.parametrize("in_which", [None, 0, 1])
def test_the_command_gives_the_one_look_of_a_storey_to_both_readings(tmp_path, in_which):
    pytest.importorskip("pymupdf")
    from proto.w1272 import house

    def saved(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return str(tmp_path / name)
    files = [[saved("a.json", d.ground()), saved("d.json", d.doors())] for _ in range(2)]
    if in_which is not None:
        files[in_which].append(saved("o.json", found(opening(1, SOUTH, 6.5, mark="W1"))))
    pair = house.pair({"job": "drawn", "sheet": "P-1", "page": 1, "storeys": [{"name": G, "scale": 50, "readings": files}]})
    assert [r[0].openings is not None for r in pair] == [in_which is not None] * 2 and pair[0][0].openings == pair[1][0].openings


# ---- a window is no door, wherever openings are laid side by side ------------------------------------------------

def test_a_door_of_one_reading_is_never_paired_with_a_window_of_the_other():
    """The first reading holds D9; the second has no such door, so there the one look's window at that place is held."""
    look = found(opening(1, SOUTH, 6.5, (1.0, 2.1), mark="W1"))
    pair = [[reading(G, d.ground(), look, d.doors(outside=[{**D9, "by_schedule": ["the schedule prints two sizes for it"]}]))], [reading(G, d.ground(), look)]]
    w = an.work(pair)
    assert [[o.kind for o in x.model.openings.values()] for x in w.both] == [["door"], ["window"]]
    asked = [s for q in w.questions for s in q.spots if q.id == "door"]
    assert asked and not any("open way" in s.text for s in asked)
    for s in asked:
        now = an.work(pair, said={s.place: "no"})
        assert not any(o.kind == "door" for o in now.both[0].model.openings.values())
        assert [o.kind for o in now.both[1].model.openings.values()] == ["window"] and not any("W1 is not counted" in x.text for x in now.both[1].doubts)


def test_the_list_file_the_plan_and_the_workbook_call_a_window_a_window(tmp_path):
    pymupdf, openpyxl = pytest.importorskip("pymupdf"), pytest.importorskip("openpyxl")
    from proto.w1272 import house, marked, workbook

    def saved(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return str(tmp_path / name)
    down = 8.0                                                # the house of `joblist_house` stands above the sheet's top: moved down onto it
    a = d.ground()
    for x in a["walls"].values():
        for f in ("face_a", "face_b"):
            x[f] = [[p, q - down] for p, q in x[f]]
    for e in (e for r in a["rooms"].values() for loop in r["loops"] for e in loop):
        e.update({k: [e[k][0], e[k][1] - down] for k in ("from", "to")})
    for n in a["names_read"]:
        n["at"] = [n["at"][0], n["at"][1] + down * 20]
    look = found(opening(1, ("S", -0.15 - down), 6.5, mark="W1"), opening(2, ("N", 6.15 - down), 6.5, mark="W2", why=["the column says frame"]))
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "a plan")
    doc.save(tmp_path / "plan.pdf")
    files = [saved("a.json", a), saved("d.json", d.doors(d.door(1, "P", (5.05, 3.0 - down)))), saved("o.json", look)]
    setting = {"job": "drawn", "sheet": "P-1", "page": 1, "asks": [], "storeys": [{"name": G, "plan": str(tmp_path / "plan.pdf"), "box_mm": [0, 0, 200, 200], "scale": 50, "readings": [files, files[:2]]}]}
    out = tmp_path / "out"
    path = Path(saved("house.json", setting))
    house.main(path, out)
    marked.main(path, out)
    workbook.main(out)
    got = json.loads((out / "list.json").read_text())
    assert sorted(x["kind"] for x in got["doors"].values()) == ["door", "window", "window"] and got["missed_marks"] == []
    assert {x["mark"]: x["clear"] for x in got["doors"].values()} == {"D1": True, "W1": True, "W2": False}
    plans = "".join(p.get_text() for f in out.glob("*.pdf") for p in pymupdf.open(f))
    book = openpyxl.load_workbook(out / "drawn first list.xlsx")
    cells = [c for s in book for row in s.iter_rows(values_only=True) for c in row if isinstance(c, str)]
    number = {x["mark"]: i[1:] for i, x in got["doors"].items()}
    assert f"window {number['W1']} (W1)" in plans and f"door {number['D1']} (D1)" in plans and f"door {number['W1']}" not in plans
    assert any(f"window {number['W1']}" in c for c in cells) and not any(f"door {number['W1']}" in c or "doors" in c and number["W1"] in c.split("doors ")[-1].split(";")[0].split(", ") for c in cells)


def test_a_doubt_on_one_window_is_not_on_another_of_its_size():
    w = both(found(opening(1, SOUTH, 6.5, mark="W1"), opening(2, NORTH, 6.5, mark="W2", why=["the column says frame"])))
    said = {x.how.split(";")[0]: (x.basis, len(x.questions)) for x in w.lines if x.item == li.WINDOW}
    assert said == {"counted: W1": (Basis.BY_EYE, 0), "counted: W2": (Basis.ASSUMED, 1)}


@pytest.mark.parametrize("other", [True, False])
def test_a_window_the_second_reading_could_not_hold_is_asked_about_and_no_answer_takes_it_off(other):
    """The second reading has an outside door there. `other`: a second window of that size stands in both."""
    look = found(opening(1, SOUTH, 6.5, mark="W1"), *([opening(2, NORTH, 6.5, mark="W2")] if other else []))
    pair = [[reading(G, d.ground(), look)], [reading(G, d.ground(), look, d.doors(outside=[D9]))]]
    w = an.work(pair)
    asked = [s for q in w.questions for s in q.spots if "could not hold it" in s.text]
    assert len(asked) == 1 and any("could not hold it" in q for x in w.lines if x.item == li.WINDOW for q in x.questions)
    windows = lambda now: sum(x.quantity for x in now.lines if x.item == li.WINDOW)  # noqa: E731
    assert windows(w) == 1 + other
    for q in w.questions:
        for s in q.spots:
            for c in s.choices:
                assert windows(an.work(pair, said={s.place: c.key})) == 1 + other, (s.place, c)


def test_a_window_only_the_second_reading_holds_is_asked_about_once():
    look = found(opening(1, SOUTH, 6.5, mark="W1"))
    w = an.work([[reading(G, d.ground(), look, d.doors(outside=[D9]))], [reading(G, d.ground(), look)]])
    assert len(spots(w, "W1")) == 1 and not any(q.id == "only_second" for q in w.questions)


# ---- one window has one name, whichever reading or step it comes from: a case a row of the table on the design page --------------

SIZES = "the schedule prints two sizes for it"


def door_at(x, tag="D9"):
    return d.doors(outside=[{**D9, "at": [x, -0.15], "mark": tag, "by_schedule": [SIZES]}])


def two(look, first=None, second=None, said=None):
    return an.work([[reading(G, d.ground(), look, first)], [reading(G, d.ground(), look, second)]], said=said)


def about_windows(w):
    """The places of every question that speaks of a window or of what was found with it."""
    return [s.place for q in w.questions for s in q.spots if s.place.startswith(("window", "opening", "no_height"))]


@pytest.mark.parametrize(("first", "second"), [(6.5, 6.5), (6.5, None), (None, 6.5), (None, None)], ids=["both hold the door", "first only", "second only", "both hold the window"])
@pytest.mark.parametrize("tag", ["W1", None])
def test_rows_1_and_2_a_window_has_one_name_and_one_place_a_doubt_before_and_after_the_door_goes(first, second, tag):
    look = found(opening(1, SOUTH, 6.5, (1.0, 2.1), mark=tag, why=["the column says frame"]))
    pair = [door_at(x) if x else None for x in (first, second)]
    w = two(look, *pair)
    assert len([p for p in about_windows(w) if "window O1" in p]) == (2 if (first, second) == (None, 6.5) else 1)        # held in the first alone: its own doubt, and that the second could not hold it
    if first is None:
        assert [x.quantity for x in w.lines if x.item == li.WINDOW] == [1]
        return
    door = next(s.place for q in w.questions for s in q.spots if q.id == "door" and SIZES in s.text)
    now = two(look, *pair, {door: "no"})
    asked = about_windows(now)
    assert asked == [f"window|{G}|window O1"]
    x, = (x for x in two(look, *pair, {door: "no", asked[0]: "yes"}).lines if x.item == li.WINDOW)
    assert x.questions == () and not x.clear


def test_row_3_two_windows_with_one_cause_are_two_places_also_where_a_reading_holds_one_of_them():
    why = ["no tag stands at it"]
    look = found(opening(1, SOUTH, 6.5, why=why), opening(2, NORTH, 6.5, why=why))
    for second in (None, door_at(6.5)):
        w = two(look, None, second)
        assert sorted(p for p in about_windows(w) if "could not hold" not in p) == [f"window|{G}|window O1", f"window|{G}|window O2"]
    after = two(look, None, door_at(6.5), {f"window|{G}|window O2": "yes"})
    assert spots(after, "no tag stands at it")[f"window|{G}|window O2"].settled and not spots(after, "no tag stands at it")[f"window|{G}|window O1"].settled


@pytest.mark.parametrize("second", [None, 6.5])
def test_row_4_windows_with_no_height_are_one_place_a_storey_in_both_readings(second):
    look = found(opening(1, SOUTH, 6.5, (1.0, None), mark="W1"), opening(2, NORTH, 6.5, (1.0, None), mark="W2"))
    assert [p for p in about_windows(two(look, None, second and door_at(second))) if p.startswith("no_height")] == [f"no_height|{G}|"]


def test_row_5_a_window_neither_reading_could_hold_is_one_place_whatever_stopped_each():
    """A door in the first, a wall not there in the second."""
    b = d.ground()
    b["walls"]["S"]["external"] = False
    look = found(opening(1, SOUTH, 6.5, (1.0, 2.1), mark="W1"))
    w = an.work([[reading(G, d.ground(), look, door_at(6.5))], [reading(G, b, look)]])
    assert [x.kind for x in w.both[0].doubts if x.who == "window O1"] == ["window_lost"] and w.both[1].windows == {}
    assert [p for p in about_windows(w) if "O1" in p] == [f"window_lost|{G}|window O1"]


@pytest.mark.parametrize(("first", "second"), [(6.5, None), (None, 6.5)])
def test_row_6_a_loose_tag_of_a_door_one_reading_holds_is_not_asked_about_beside_that_door(first, second):
    w = two(found(loose=[loose("D9", 6.5)]), first and door_at(first), second and door_at(second))
    assert not any("prints the tag D9" in s.text for q in w.questions for s in q.spots) and any("D9" in s.text or "door" in q.id for q in w.questions for s in q.spots)


def test_row_7_the_look_must_be_one():
    with pytest.raises(ValueError, match="two looks"):
        an.work([[reading(G, d.ground(), found(opening(1, SOUTH, 6.5)))], [reading(G, d.ground(), found(opening(1, NORTH, 6.5)))]])


def test_row_8_two_questions_of_the_job_that_name_two_tags_are_two_places():
    w = both(found(job_questions=["the schedule prints W4, and no plan shows it", "the schedule prints W5, and no plan shows it"]))
    assert len(spots(w, "no plan shows it")) == 2


# ---- a question of the storey goes to what it is about: found on a real floor, where 21 tags beside the plan put seven sure doors in doubt -----

BESIDE = "tags printed beside the plan stand at no opening of it: are they of this storey?"
NO_ROWS = "no schedule prints the sizes of the windows and outside doors"
NO_TAGS = "the plan prints no tag for any window or outside door"


def door_line(held):
    x, = (x for x in li.lines(held) if x.item == li.OUTSIDE_DOOR)
    return x


@pytest.mark.parametrize("question", [BESIDE, NO_ROWS, NO_TAGS])
def test_a_question_that_is_not_about_the_doors_held_leaves_them_as_sure_as_they_were(question):
    doors = d.doors(outside=[D9])
    look = found(opening(1, NORTH, 6.5, mark="W1"), asked=[question], tags_beside_the_plan=["W7", "W8"] if question == BESIDE else [])
    was, now = hold(None, doors), hold(look, doors)
    assert door_line(now).doubts == door_line(was).doubts and door_line(now).clear == door_line(was).clear
    window, = (x for x in li.lines(now) if x.item == li.WINDOW)
    assert any(question in q for q in window.questions) and not window.clear


def test_a_question_that_may_hide_a_door_still_reaches_the_doors():
    """A code on the plan the AI cannot name, at no opening found; and words this code does not know: never taken as harmless."""
    for question in ("the AI cannot tell what these codes name, and they stand at no opening found: X9. Is one a window or an outside door?", "some question of a later look"):
        held = hold(found(asked=[question]), d.doors(outside=[D9]))
        assert any(question in q for q in door_line(held).questions)


def test_two_questions_of_a_storey_of_both_sorts_are_each_said_once():
    w = both(found(opening(1, NORTH, 6.5, mark="W1"), asked=[NO_ROWS, "some question of a later look"]))
    assert len(spots(w, NO_ROWS)) == 1 and len(spots(w, "some question of a later look")) == 1


def test_a_floor_with_no_window_still_asks_its_question():
    assert len(spots(both(found(asked=[BESIDE], tags_beside_the_plan=["W7"])), "beside the plan")) == 1


def test_the_step_still_says_the_words_the_list_knows():
    """They are told apart by their words, as saved files hold nothing else: a word changed in the step fails here, and does not go to the doors unseen."""
    said = Path("proto/w1232/openings.py").read_text()
    assert all(f'"{x}"' in said for x in op.NOT_OF_DOORS) and set(op.NOT_OF_DOORS) == {BESIDE, NO_ROWS, NO_TAGS}


# ---- what an answer took out of one reading does not come back from the other (W1.426, architecture/design/questions.md) ----------------

ONE_OR_BOTH = pytest.mark.parametrize("which", [(True, False), (False, True), (True, True)], ids=["first only", "second only", "both"])
SAID_NO = {"an outside door": ("door", lambda: door_at(6.5)), "a door by itself": ("lone_door", by_itself), "an inside door": ("door", lambda: d.doors({**d.door(1, "P", (5.05, 1.0)), "mark": "D9"}))}


def places(w, kind):
    return [s.place for q in w.questions if q.id == kind for s in q.spots]


def texts(w):
    return [s.text for q in w.questions for s in q.spots]


@ONE_OR_BOTH
@pytest.mark.parametrize("what", SAID_NO)
def test_the_tag_of_a_door_said_not_to_be_there_does_not_come_back(what, which):
    look, (kind, doors) = found(loose=[loose("D9", 6.5)]), SAID_NO[what]
    both = [doors() if x else None for x in which]
    was = two(look, *both)
    if not places(was, kind):                                 # both are sure, or the second alone has it: "is there a door we do not list?"; no answer takes it out
        assert not which[0] and places(was, "inside_door_lost") or (what, which) == ("an inside door", (True, True))
        assert not asks_for_d9(was)
        return
    for place in places(was, kind):
        w = two(look, *both, {place: "no"})
        assert not any(o.kind == "door" for h_ in w.both for o in h_.model.openings.values()) and not any(h_.model.lone_doors for h_ in w.both)
        assert not asks_for_d9(was) and not asks_for_d9(w)


IN_E = {**D9, "wall": "E", "at": [8.35, 3.0], "by_schedule": [SIZES]}
NO_E = {f"not_new|{G}|E": "no"}


def with_thick(first, second, look=None, houses=None, said=NO_E):
    """The outside wall by the garage 700 mm thick, which a person says is none, with each reading's doors."""
    a, b = houses or (d.thick_east(0.7), d.thick_east(0.7))
    return an.work([[reading(G, a, look, first)], [reading(G, b, look, second)]], said=said)


@pytest.mark.parametrize("loose_tag", [False, True], ids=["found in the wall", "its tag stands by the wall"])
@ONE_OR_BOTH
def test_the_tag_of_a_door_that_went_with_its_wall_does_not_come_back(which, loose_tag):
    doors = d.doors(loose=[{**D9, "at": [9.0, 3.0]}]) if loose_tag else d.doors(outside=[IN_E])
    look, both = found(loose=[loose("D9", 6.5)]), [doors if x else None for x in which]
    assert not asks_for_d9(with_thick(*both, look, said=None))
    w = with_thick(*both, look)
    assert not any((G, "E") in h_.ids for h_ in w.both) and not asks_for_d9(w)
    assert any("D9" in t and ("what you said is no wall" in t or "Where is it?" in t) for t in texts(w))         # the door itself is still asked about


@pytest.mark.parametrize("wall_first", [True, False])
def test_a_door_that_went_with_its_wall_is_not_found_again_by_the_other_reading_with_no_wall(wall_first):
    there = d.doors(outside=[IN_E]), by_itself((8.35, 3.0))
    w = with_thick(*(there if wall_first else there[::-1]))
    assert any("Outside door D9 stands on the plan in what you said is no wall" in t for t in texts(w))
    assert not any("the first did not" in t or "did not find this door" in t for t in texts(w))


@pytest.mark.parametrize("wall_first", [True, False])
def test_a_door_that_went_with_a_thick_wall_and_stands_in_the_other_readings_true_one_is_not_said_not_to_be_found(wall_first):
    """The other reading's wall there is 300 mm, of another shape: it stays (W1.327), and so does its door."""
    doors, houses = d.doors(outside=[IN_E]), (d.thick_east(0.7), d.ground())
    true = d.doors(outside=[{**IN_E, "at": [8.15, 3.0]}])
    w = with_thick(*((doors, true) if wall_first else (true, doors)), houses=houses if wall_first else houses[::-1])
    assert not any("reading found door D9 here" in t or "did not find it" in t for t in texts(w))
    assert any("D9" in t and "what you said is no wall" in t for t in texts(w))
    if not wall_first:                                        # the door the list counts is still in doubt, and says why
        assert any("our second reading has it in what you said is no wall" in t for t in texts(w))


@pytest.mark.parametrize(("x", "again"), [(8.02, False), (8.68, False), (7.6, True)])
def test_a_door_anywhere_in_the_thickness_of_the_wall_that_went_is_the_door_that_went(x, again):
    """The false wall runs from x = 8.0 to 8.7: its middle is 8.35, and a door drawn at 8.02 is 330 mm from it."""
    w = with_thick(d.doors(outside=[IN_E]), by_itself((x, 3.0)))
    assert any("Our second reading found a door here" in t for t in texts(w)) is again


def test_two_doors_with_two_tags_at_one_place_are_two_also_when_one_went_with_its_wall():
    other = by_itself((8.35, 3.0))
    other["alone"][0]["mark"] = "D8"
    assert any("Our second reading found a door here" in t for t in texts(with_thick(d.doors(outside=[IN_E]), other)))


@pytest.mark.parametrize(("wall_m", "asked"), [(0.0, True), (0.7, False)])
def test_only_a_door_that_went_with_its_wall_is_known_by_its_place(wall_m, asked):
    """As where two walls stand side by side, each with a door: one said not to be there says nothing of the other."""
    a, b = (h.hold([reading(G, d.ground(), None, x)], taken=gone) for x, gone in ((None, (h.Taken(G, "D9", (6.5, 3.0), wall_m),)), (by_itself((6.75, 3.0)), ())))
    doors_apart(a, b)
    assert any("Our second reading found a door here" in x.text for x in a.doubts) is asked
