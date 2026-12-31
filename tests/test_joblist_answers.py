"""The questions of the list, one at a time, and what an answer does (design: architecture/design/questions.md). Every value is invented."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from bim.joblist.doubts import ESTIMATOR, KINDS, PLAN, US, Doubt, text
from tests import joblist_house as d
from tests.test_joblist_doubts import (
    ALL,
    FLOORS,
    OPEN,
    SEEN,
    SKIRT,
    F,
    G,
    ask,
    asked,
    get,
    printed,
    random_storey,
)

LEAF = "single leaf 826 x 2040 mm"
CHECK = d.door(1, "P", (5.05, 3.0), doubts=["no swing is drawn"])
TWO_CHECKS = d.doors(CHECK, d.door(2, "P", (5.05, 5.0), doubts=["two tags stand by it"]))
END = "G1, a wall's end that stands open: what stands there?"


def read(a=None, doors=None, seen=()):
    return [h.Reading(G, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen))]


def run(first=None, second=None, said=None, asks=(), seen=()):
    first = first or read()
    return an.work((first, second or first), asks, seen, said)


def place_of(work, kind, n=0):
    return next(q for q in work.questions if q.id == kind).spots[n].place


def state(work):
    return {x.key: (round(x.quantity, 6), x.basis, x.clear, x.questions, x.apart) for x in work.lines}


# ---- the table ----------------------------------------------------------------------------------------------

def test_every_kind_says_who_can_answer_it_and_every_kind_that_is_asked_has_its_choices():
    kinds = {k for k in KINDS if not k.startswith("ask ")}
    assert {k.who for k in KINDS.values()} == {PLAN, ESTIMATOR, US}
    assert set(qs.ASKED) == {k for k in kinds if KINDS[k].who != US}
    for words, choices in qs.ASKED.values():
        assert words.endswith("?") and 2 <= len({c.key for c in choices}) == len(choices) <= 4 and qs.UNKNOWN not in {c.key for c in choices}
        assert {c.does for c in choices} <= set(qs.THEN)


@pytest.mark.parametrize(("kind", "need"), [("level", "Storey heights, and the area of the outside walls (brick, block, cladding)"), ("stair", "Stairs, balustrades, lift")])
def test_what_is_ours_to_build_is_never_asked_and_stands_on_the_not_measured_page(kind, need):
    a = d.upper()
    a["rooms"]["R1"]["ceiling"] = "none"
    w = run(read(a))
    assert any(q.id == kind for q in w.questions) and not any(q.id == kind for q in w.open)
    assert any(x.name == need for x in needs.not_measured(w.lines, [G]))


# ---- an answer settles only what its question said ------------------------------------------------------------

TWO_DOUBTS = d.door(1, "P", (5.05, 1.0), doubts=["the wall is drawn right through", "tags D1 and D2 both stand at it"])


def door_spots(w):
    return {s.place: s.text for q in w.open if q.id == "door" for s in q.spots}


def test_a_yes_to_one_doubt_on_a_door_leaves_the_other_open_and_asked():
    r = read(doors=d.doors(TWO_DOUBTS))
    was = door_spots(run(r))
    first, second = was
    assert first == f"door|{G}|D1" and "wall running on" in was[first] and "tags D1 and D2" in was[second]
    w = run(r, said={first: "yes"})
    assert set(door_spots(w)) == {second} and not get(w.lines, G, li.INSIDE_DOOR, LEAF).clear
    assert get(run(r, said={first: "yes", second: "yes"}).lines, G, li.INSIDE_DOOR, LEAF).basis is Basis.SAID
    for place in was:                                         # no door there: nothing is left to ask of it
        w = run(r, said={place: "no"})
        assert door_spots(w) == {} and not any(x.item == li.INSIDE_DOOR for x in w.lines)


def with_void(*more):
    """The garage held as assumed, for a void printed in it and for each of `more`, the reading's other questions on it."""
    a = d.ground()
    room = a["rooms"]["R3"]
    room["outline_basis"] = "assumed"
    a["voids"] = [{"space": room["region"], "what": "the word void is printed in it", "at": [6.5, 3.0]}]
    a["questions"] += [{"id": f"Q{90 + n}", "cause": x, "elements": [room["region"]]} for n, x in enumerate(("RG3 (Garage): the word void is printed in it. Part of this space looks like a void: is there floor there?", *more))]
    return read(a)


@pytest.mark.parametrize(("why", "left"), [
    ("G1, a wall's end that stands open, said to be closed: what stands there?", h.NOT_SURE),
    ("a side of the outline is a line code drew: what stands there?", text("side")),
    ("G1, an open line: where does it stand?", text("joined")),
    ("A flight of stairs is drawn across it: is it one room?", "A flight of stairs is drawn across it: is it one room?")])
def test_a_no_to_the_void_leaves_the_rooms_other_doubt_open_and_asked(why, left):
    """W1.349: a gap said closed that is open, a line of ours, a flight of stairs: each is a doubt of its own beside the void's."""
    r = with_void(why)
    w = run(r, said={place_of(run(r), "void_in"): "nothing"})
    x = get(w.lines, G, li.FLOOR, "Garage")
    assert "void_in" not in {q.id for q in w.open} and any(left in s.text for q in w.open for s in q.spots)
    assert not x.clear and x.basis is not Basis.SAID and left in x.questions


def test_a_yes_to_every_doubt_of_a_room_with_a_void_settles_its_floor():
    r = with_void()
    w = run(r, said={place_of(run(r), "void_in"): "nothing", place_of(run(r), "reader"): "yes"})
    assert get(w.lines, G, li.FLOOR, "Garage").basis is Basis.SAID


def test_one_doubt_in_both_readings_is_one_place_and_another_of_the_second_alone_is_its_own():
    a, b = read(doors=d.doors({**TWO_DOUBTS, "doubts": TWO_DOUBTS["doubts"][:1]})), read(doors=d.doors({**TWO_DOUBTS, "doubts": TWO_DOUBTS["doubts"][::-1]}))
    was = door_spots(run(a, b))
    assert len(was) == 2 and f"door|{G}|D1" in was
    w = run(a, b, {f"door|{G}|D1": "yes"})
    assert ["tags D1 and D2" in x for x in door_spots(w).values()] == [True] and not get(w.lines, G, li.INSIDE_DOOR, LEAF).clear


def test_a_number_read_a_little_otherwise_is_no_other_doubt():
    a, b = (read(doors=d.doors({**TWO_DOUBTS, "doubts": [f"the printed width is 0.826 m, the door drawn is {x} m"]})) for x in ("0.70", "0.71"))
    assert len(door_spots(run(a, b))) == 1


def test_a_difference_between_the_readings_never_takes_the_place_of_a_doubt_asked_there_before():
    """The second reading alone doubts the door, and has it in another size: a page made before doors were compared asked about the doubt only."""
    r = d.door(1, "P", (5.05, 1.0), 0.8, doubts=["tags D1 and D2 both stand at it"])
    a, b = read(doors=d.doors(d.door(1, "P", (5.05, 1.0)))), read(doors=d.doors(r))
    was = door_spots(run(a, b))
    assert len(was) == 2 and "tags D1 and D2" in was[f"door|{G}|D1"]
    left, = door_spots(run(a, b, {f"door|{G}|D1": "yes"})).values()
    assert "our second reading has it as" in left


def test_an_answer_holds_when_the_ids_in_the_words_of_its_question_move():
    """D3 lies on D2, held as O2, and is not held. With D1 taken out D2 is O1, and so are the words about D3."""
    three = [d.door(1, "P", (5.05, 1.0), doubts=["two tags"]), d.door(2, "P", (5.05, 3.0)), d.door(3, "P", (5.05, 3.3))]
    r = read(doors=d.doors(*three))
    lost, = (s for q in run(r).open for s in q.spots if q.id == "inside_door_lost")
    assert "O2" in lost.text
    now = run(r, said={lost.place: "yes", f"door|{G}|D1": "no"})
    there, = (s for q in now.questions for s in q.spots if q.id == "inside_door_lost")
    assert "O1" in there.text and (there.place, bool(there.answer)) == (lost.place, True)
    assert qs.bare(Doubt("reader", G, "D3 lies on O2, 0.40 m (Number 2 like this.)")) == qs.bare(Doubt("reader", G, "D3 lies on O1, 0.41 m"))


def test_a_door_one_reading_alone_has_is_asked_about_there_and_an_answer_does_no_more_than_it_says():
    one, two = d.door(1, "P", (5.05, 1.0)), d.door(2, "P", (5.05, 4.5))
    a, b = read(doors=d.doors(one)), read(doors=d.doors(one, two))
    lost, = ((q.id, s) for q in run(a, b).open for s in q.spots if q.id == "inside_door_lost")
    assert "Our second reading found door D2 here" in lost[1].text and lost[1].at[0] == pytest.approx((5.05, 4.5))
    yes, no = (get(run(a, b, {lost[1].place: x}).lines, G, li.INSIDE_DOOR, LEAF) for x in ("yes", "no"))
    assert (yes.quantity, yes.clear, no.quantity, no.basis) == (1, False, 1, Basis.SAID)
    place = f"door|{G}|D2"
    assert "did not find it" in door_spots(run(b, a))[place]
    kept, gone = (run(b, a, {place: x}) for x in ("yes", "no"))
    assert [sum(x.quantity for x in w.lines if x.item == li.INSIDE_DOOR) for w in (kept, gone)] == [2, 1]
    assert state(gone) == state(run(a, a)) | {k: v for k, v in state(gone).items() if v[1] is Basis.SAID}


# ---- one cause, one question ----------------------------------------------------------------------------------

def test_one_cause_in_two_places_and_two_readings_is_one_question():
    a, b = d.ground(), d.ground()
    a["questions"], b["questions"] = asked(END, "P"), asked(END, "P") + [{**asked(END, "U")[0], "id": "Q2"}]
    w = run(read(a), read(b))
    q, = (q for q in w.open if q.id == "open_end")
    assert [s.place for s in q.spots] == [f"open_end|{G}|P", f"open_end|{G}|U"] and [bool(s.about[0]) for s in q.spots] == [True, False]
    assert len({q.id for q in w.questions}) == len(w.questions)


def test_a_wall_goes_by_one_name_in_both_readings_whatever_each_calls_it():
    a, b = d.ground(), d.ground()
    a["questions"] = asked(END, "P")
    b["walls"] = {f"X{i}": {**w, "id": f"X{i}"} for i, w in b["walls"].items()}
    for r in b["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop):
            e["id"] = f"X{e['id']}"
    b["questions"] = asked(END, "XP")
    w = run(read(a), read(b))
    assert [len(q.spots) for q in w.open if q.id == "open_end"] == [1]
    assert not any(q.id == "open_end" for q in run(read(a), read(b), {f"open_end|{G}|P": "nothing"}).open)


def test_an_open_end_says_where_it_is():
    a = d.ground()
    a["gaps"] = [{"id": "G1", "from": "P", "to": None, "start": [5.05, 2.0], "end": None}]
    a["questions"] = asked(END, "G1")
    assert [s.at for q in run(read(a)).open if q.id == "open_end" for s in q.spots] == [((5.05, 2.0),)]


def test_an_open_end_is_of_the_wall_that_ends_there():
    a = d.ground()
    for name in ("P", "U", "gone"):                           # a gap numbers the walls as they were before the last numbering: any name may stand there
        end = [sum(a["walls"]["P"][face][1][k] for face in ("face_a", "face_b")) / 2 for k in (0, 1)]
        a["gaps"] = [{"id": "G1", "from": name, "to": None, "start": list(end), "end": None}]
        a["questions"] = asked(END, "G1")
        w = run(read(a))
        assert [s.place for q in w.open if q.id == "open_end" for s in q.spots] == [f"open_end|{G}|P"], name


def test_an_open_end_where_two_walls_held_meet_is_not_asked():
    a = d.ground()
    a["gaps"] = [{"id": "G1", "from": "P", "to": None, "start": list(a["walls"]["S"]["face_b"][0]), "end": None}]
    a["questions"] = asked(END, "G1")
    w, clean = run(read(a)), run()
    assert not any(q.id == "open_end" for q in w.questions) and state(w) == state(clean)


def test_an_end_that_is_truly_open_is_asked_about_where_it_is():
    a = d.ground()
    a["walls"]["Q"] = {**d.wall(((6.0, 0.0), (6.0, 2.0)), ((6.1, 0.0), (6.1, 2.0))), "id": "Q"}         # a stub that stops in the middle of the garage
    a["gaps"] = [{"id": "G1", "from": "V", "to": None, "start": [6.05, 2.0], "end": None}]
    a["questions"] = asked(END, "G1")
    assert [(s.place, s.at) for q in run(read(a)).open if q.id == "open_end" for s in q.spots] == [(f"open_end|{G}|Q", ((6.05, 2.0),))]


# ---- the order --------------------------------------------------------------------------------------------------

def test_inside_a_question_the_place_with_most_in_doubt_comes_first():
    w = run()
    q = next(q for q in w.open if q.id == "ceiling")
    size = {f"ceiling|{G}|{r}": get(w.lines, G, li.CEILING, what).quantity for r, what in (("R1", OPEN), ("R2", "Utility"), ("R3", "Garage"))}
    assert [s.place for s in q.spots] == sorted(size, key=size.get, reverse=True) and len(set(size.values())) == 3


def test_the_question_that_can_change_most_lines_comes_first_and_one_that_changes_none_last():
    a = printed(d.ground(), ("Lift", 6.5, 3.0))
    a["rooms"]["R2"]["names"], a["names_read"] = [], a["names_read"][:2] + a["names_read"][3:]
    w = run(read(a, d.doors(CHECK)), asks=[ask(1, ak.APART, "in", rooms=((G, "Garage"),))])
    assert [q.id for q in w.open] == ["ask 1", "lift_in", "door", "ceiling", "no_name", "open_plan", "type", "finish", "status"]
    assert {q.id for q in w.open[-2:]} == {"finish", "status"} and all(not q.lines for q in w.open[-2:])


# ---- what an answer does ---------------------------------------------------------------------------------------

def test_a_door_that_is_not_there_comes_off_the_count_and_the_skirting_in_both_readings():
    was, now = run(read(doors=TWO_CHECKS)), run(read(doors=TWO_CHECKS), said={f"door|{G}|D1": "no"})
    assert (get(was.lines, G, li.INSIDE_DOOR, LEAF).quantity, get(now.lines, G, li.INSIDE_DOOR, LEAF).quantity) == (2, 1)
    for room in (OPEN, "Garage"):
        assert get(now.lines, G, SKIRT, room).quantity == pytest.approx(get(was.lines, G, SKIRT, room).quantity + 0.9)
        assert "no door there" in get(now.lines, G, SKIRT, room).how
    assert [s.place for q in now.open if q.id == "door" for s in q.spots] == [f"door|{G}|D2"]
    assert any(x.name == "A door left out by your answer" and "door D1" in x.why for x in needs.left_out(now.both[0]))


@pytest.mark.parametrize("who", [0, 1])
def test_a_door_only_one_reading_doubts_comes_out_of_both(who):
    doubted, sure = d.doors(CHECK), d.doors({**CHECK, "doubts": []})
    pair = [read(doors=doubted), read(doors=sure)][::-1 if who else 1]
    was, now = run(*pair), run(*pair, {f"door|{G}|D1": "no"})
    assert not any(x.item == li.INSIDE_DOOR for x in now.lines) and all(not h.model.openings for h in now.both)
    assert get(now.lines, G, SKIRT, "Garage").quantity == pytest.approx(get(was.lines, G, SKIRT, "Garage").quantity + 0.9)
    assert not {"differ", "only_second", "second"} & {q.id for q in now.questions} and all(r.agrees for r in now.rows) and not now.extra


def two_storeys(*first_doors, also=()):
    """Each storey numbers its doors from D1."""
    return [h.Reading(G, d.ground(), d.doors(*first_doors), 50, "P-1"), h.Reading(F, d.upper(), d.doors(*(also or first_doors)), 50, "P-1")]


def test_a_door_out_on_one_storey_leaves_the_door_of_the_same_number_on_the_other():
    was, now = run(two_storeys(*TWO_CHECKS["doors"])), run(two_storeys(*TWO_CHECKS["doors"]), said={f"door|{G}|D1": "no"})
    left = [sorted((o.storey, o.mark) for o in w.both[1].model.openings.values()) for w in (was, now)]
    assert left == [[(F, "D1"), (F, "D2"), (G, "D1"), (G, "D2")], [(F, "D1"), (F, "D2"), (G, "D2")]]


@pytest.mark.parametrize("said", [{f"door|{G}|D1": "no"}, {"ask 4": "two"}, {f"door|{G}|D1": "no", "ask 4": "two"}])
def test_no_answer_moves_a_doubt_or_an_answer_to_another_element(said):
    """The ids held are handed out in order: a door left out, or a space parted, moves them all."""
    r = two_storeys(*TWO_CHECKS["doors"])
    asks = [ask(4, ak.SPLIT, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9))]
    seen = [an.Seen(G, "Is this door the right one?", (li.INSIDE_DOOR, SKIRT), ("D2",)), an.Seen(F, "Is this one room?", (FLOORS,), ("R2",)),
            an.Seen(F, "Which wall counts?", (li.INSIDE_WALL,), ("P",), (qs.Choice("off", "None", qs.LESS, less=("P",)), qs.Choice("on", "This")))]
    base, now = run(r, asks=asks, seen=seen), run(r, asks=asks, seen=seen, said=said)
    assert {i for h_ in base.both for i in h_.ids.values()} != {i for h_ in now.both for i in h_.ids.values()}

    def on(w, x):
        m = w.both[0].model
        return {(getattr(y, "mark", None) or getattr(y, "names", None) or y.start, y.storey) for i in w.held(x.storey, x.elements) for y in (of[i] for of in (m.openings, m.rooms, m.walls) if i in of)}
    assert all(on(base, x) == on(now, x) and on(now, x) for x in seen)
    hit = {(x.storey, x.what) for x in now.lines if "Is this one room?" in x.questions}
    assert hit == {(F, "Bathroom"), (F, ALL), (li.HOUSE, ALL)}
    assert get(now.lines, G, li.INSIDE_DOOR, LEAF).questions and "Is this door the right one?" in get(now.lines, G, li.INSIDE_DOOR, LEAF).questions
    off = run(r, asks=asks, seen=seen, said=said | {seen[2].place: "off"})
    gone = {x.key: x.quantity for x in now.lines if x.item == li.INSIDE_WALL}, {x.key: x.quantity for x in off.lines if x.item == li.INSIDE_WALL}
    assert sum(gone[0].values()) - sum(gone[1].values()) == pytest.approx(base.both[0].model.walls[base.held(F, ["P"])[0]].length)


@pytest.mark.parametrize("who", [0, 1])
def test_a_word_only_one_reading_has_in_a_room_is_one_answer_for_both(who):
    a = d.ground()
    a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    pair = [read(printed(d.copy(a), ("Store", 1.0, 5.0))), read(a)][::-1 if who else 1]
    place, = (s for q in run(*pair).open if q.id == "no_name" for s in q.spots)
    for c in place.choices:
        w = run(*pair, {place.place: c.key})
        assert "no_name" not in {q.id for q in w.open} and (c.does != qs.NAMES or c.name in {x.what for x in w.lines})
    with pytest.raises(ValueError, match="cupboard" if who == 0 else "printed"):
        run(*pair, {place.place: "cupboard" if who == 0 else "printed"})


def test_a_door_said_to_be_right_leaves_its_number_and_no_doubt():
    w = run(read(doors=d.doors(CHECK)), said={f"door|{G}|D1": "yes"})
    for item, what in ((li.INSIDE_DOOR, LEAF), (SKIRT, OPEN), (SKIRT, "Garage"), (SKIRT, ALL)):
        x = get(w.lines, G, item, what)
        assert x.basis is Basis.SAID and x.clear and not any("door" in q for q in x.questions)


@pytest.mark.parametrize("choice", ["size", qs.UNKNOWN])
def test_an_answer_we_cannot_use_yet_is_kept_and_its_line_stays_a_question(choice):
    was, now = run(read(doors=d.doors(CHECK))), run(read(doors=d.doors(CHECK)), said={f"door|{G}|D1": choice})
    assert state(was) == state(now) and "you said: " in get(now.lines, G, li.INSIDE_DOOR, LEAF).how
    assert not any(q.id == "door" for q in now.open) and any(s.answer for q in now.questions for s in q.spots)


def test_one_settled_doubt_hides_no_other_on_the_line():
    a = printed(d.ground(), ("Lift", 6.5, 3.0))
    w = run(read(a, d.doors(CHECK)), said={f"door|{G}|D1": "yes"})
    assert get(w.lines, G, SKIRT, OPEN).clear and get(w.lines, G, SKIRT, "Garage").basis is Basis.ASSUMED
    assert not get(w.lines, G, SKIRT, ALL).clear


def test_a_settled_doubt_of_the_first_reading_does_not_hide_the_same_words_elsewhere_in_the_second():
    a, b = d.ground(), d.ground()
    a["questions"], b["questions"] = asked(END, "P"), [asked(END, "P")[0], {**asked(END, "V")[0], "id": "Q2"}]
    w = run(read(a), read(b), {f"open_end|{G}|P": "nothing"})
    assert not get(w.lines, G, SKIRT, OPEN).clear and [s.place for q in w.open if q.id == "open_end" for s in q.spots] == [f"open_end|{G}|V"]
    w = run(read(a), read(b), {f"open_end|{G}|P": "nothing", f"open_end|{G}|V": "nothing"})
    assert get(w.lines, G, SKIRT, OPEN).basis is Basis.SAID


def test_read_by_eye_stays_so_whatever_is_said_beside_it():
    a = printed(d.ground(), ("Lift", 6.5, 3.0))
    r = [replace(read(a)[0], seen=(eye.Ceiling(("Garage",), "flat", SEEN),))]
    w = run(r, said={f"lift_in|{G}|R3": "on"})
    assert get(w.lines, G, li.CEILING, "Garage").basis is Basis.BY_EYE and get(w.lines, G, FLOORS, "Garage").basis is Basis.SAID


def test_a_room_with_no_name_gets_the_one_printed_in_it_and_no_number_changes():
    a = printed(d.ground(), ("Store", 1.0, 5.0))
    a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    was, now = run(read(a)), run(read(a), said={f"no_name|{G}|R2": "printed"})
    q = next(q for q in was.open if q.id == "no_name")
    assert q.spots[0].choices[0].words == '"Store", as printed there'
    assert [x.quantity for x in was.lines] == [x.quantity for x in now.lines] and "Store" in {x.what for x in now.lines}
    assert "no_name" not in {q.id for q in now.open}


def test_no_skirting_beside_the_hole_takes_that_length_off():
    a = d.upper()
    r = [h.Reading(G, a, d.doors(), 50, "P-1", seen=(eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0)),))]
    was, yes, no = (run(r, said=s) for s in ({}, {f"at_hole|{G}|R1": "yes"}, {f"at_hole|{G}|R1": "no"}))
    assert get(was.lines, G, SKIRT, "Landing").quantity == get(yes.lines, G, SKIRT, "Landing").quantity == pytest.approx(22.0)
    assert get(no.lines, G, SKIRT, "Landing").quantity == pytest.approx(22.0 - 5.0) and get(no.lines, G, SKIRT, "Landing").clear


def smaller_garage():
    """The second reading's garage is 0.3 m short: 2.9 x 5.7 m, still within the floor check's 2%."""
    b = d.ground()
    b["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((5.1, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 5.7), "assumed", "", None), ((5.1, 5.7), "wall", "P", "b")), 16.53)
    b["rooms"]["R3"]["loops"][0][2]["kind"] = "open"
    return b


def test_between_two_readings_the_one_chosen_gives_the_number_of_every_line_of_the_room():
    pair = read(), read(smaller_garage())
    was = run(*pair)
    q = next(q for q in was.open if q.id == "differ")
    assert [s.place for s in q.spots] == [f"differ|{G}|R3"] and q.spots[0].about == (("R3",), ("R3",))
    first, second, neither = (run(*pair, {q.spots[0].place: c}) for c in ("first", "second", "neither"))
    assert [get(w.lines, G, FLOORS, "Garage").quantity for w in (was, first, second, neither)] == [pytest.approx(x) for x in (17.4, 17.4, 16.53, 17.4)]
    assert [get(w.lines, G, FLOORS, ALL).quantity for w in (first, second)] == [pytest.approx(x) for x in (46.99, 46.12)]
    assert [get(w.lines, G, FLOORS, "Garage").basis for w in (first, second, neither)] == [Basis.SAID, Basis.SAID, Basis.ASSUMED]
    assert get(second.lines, G, FLOORS, ALL).clear and get(first.lines, G, FLOORS, ALL).clear      # the totals differ by that room alone


def test_a_wall_read_twice_comes_off_the_length_by_the_answer():
    a = d.ground()
    del a["walls"]["N"]                                       # the ring does not close, so the outside walls are added up
    for r in a["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop if e["id"] == "N"):
            e["kind"], e["id"] = "open", "G9"
    first = run(read(a))
    walls = get(first.lines, G, li.OUTSIDE_WALL, "all")
    own = tuple(first.names[0][i][1] for i in walls.elements)
    seen = [an.Seen(G, "Which wall counts?", (li.OUTSIDE_WALL,), own, (qs.Choice("a", "The first", qs.LESS, less=own[:1]), qs.Choice("b", "The others", qs.LESS, less=own[1:])))]
    was, now = run(read(a), seen=seen), run(read(a), seen=seen, said={seen[0].place: "a"})
    gone = first.both[0].model.walls[walls.elements[0]].length
    assert get(was.lines, G, li.OUTSIDE_WALL, "all").quantity == pytest.approx(walls.quantity) and get(now.lines, G, li.OUTSIDE_WALL, "all").quantity == pytest.approx(walls.quantity - gone)
    assert get(now.lines, G, li.OUTSIDE_WALL, "all").elements == walls.elements[1:]
    ring = run(seen=[replace(seen[0], elements=("S",), choices=(replace(seen[0].choices[0], less=("S",)), seen[0].choices[1]))], said={seen[0].place: "a"})
    x = get(ring.lines, G, li.OUTSIDE_WALL, "all")            # measured round the ring: no wall can come off alone, so nothing is pretended
    assert x.quantity == pytest.approx(29.2) and x.basis is Basis.ASSUMED and "you said" in x.how


def test_spaces_said_to_be_one_need_no_name_of_their_own():
    a = d.ground()
    a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    a["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG2")
    assert {"no_name", "joined"} <= {q.id for q in run(read(a)).open}
    assert not {"no_name", "joined"} & {q.id for q in run(read(a), said={f"joined|{G}|R1,R2": "one"}).open}
    assert "no_name" in {q.id for q in run(read(a), said={f"joined|{G}|R1,R2": "yes"}).open}


@pytest.mark.parametrize("who", [0, 1])
def test_no_skirting_beside_a_hole_holds_for_both_readings(who):
    r = [h.Reading(G, d.upper(), d.doors(), 50, "P-1", seen=(eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0)),))]
    pair = (r, r)
    names = an.work(pair).names[who]
    both = an.work(pair).both
    both[1 - who].doubts = [x for x in both[1 - who].doubts if x.kind != "at_hole"]
    an._settle(both, (names, names), {f"at_hole|{G}|R1": next(c for c in qs.ASKED["at_hole"][1] if c.does == qs.SHORTER)})
    assert [h.bare for h in both] == [{"R1"}] * 2


def test_a_question_about_a_line_an_answer_left_out_is_not_asked():
    r = [h.Reading(G, d.upper(), d.doors(), 50, "P-1", seen=(eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0)),))]
    asks = [ask(2, ak.SKIRTING, "all", rooms=((G, "Landing"),))]
    assert "at_hole" in {q.id for q in run(r, asks=asks).open}
    assert "at_hole" not in {q.id for q in run(r, asks=asks, said={"ask 2": "not wet"}).open}


def test_a_doubt_settled_in_both_readings_raises_no_new_one():
    a = d.ground()
    a["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG2")
    a["rooms"]["R1"]["outline_basis"] = "assumed"
    w = run(read(a), said={f"joined|{G}|R1,R2": "yes"})
    assert get(w.lines, G, FLOORS, OPEN).basis is Basis.SAID and "second" not in {q.id for q in w.questions}


def test_a_ceiling_said_to_slope_is_not_asked_about_again():
    said = {f"ceiling|{G}|{r}": "slopes" for r in ("R1", "R2", "R3")}
    w = run(said=said, asks=[ask(5, ak.CEILING, "flat", rooms=((G, "Utility"),))])
    assert not {"slopes", "ceiling"} & {q.id for q in w.open} and not any(x.item == li.CEILING for x in w.lines)
    w = run(said={"ask 5": "sloping"}, asks=[ask(5, ak.CEILING, "flat", rooms=((G, "Utility"),))])
    assert "slopes" not in {q.id for q in w.open} and any(x.name == "Ceiling and wall areas where the ceiling slopes" for x in needs.left_out(w.both[0]))


def test_an_answer_that_is_no_choice_is_an_error():
    with pytest.raises(ValueError, match="maybe"):
        run(read(doors=d.doors(CHECK)), said={f"door|{G}|D1": "maybe"})


@pytest.mark.parametrize(("answer", "says"), [
    (an.Answer("dor", {f"door|{G}|D1": "no"}), "answer 2: there is no question 'dor'"), (an.Answer("door", {f"door|{G}|D9": "no"}), "answer 2: question 'door' has no place 'door|Ground floor|D9'"),
    (an.Answer("ceiling", {f"door|{G}|D1": "no"}), "answer 2: question 'ceiling' has no place 'door|Ground floor|D1'"), (an.Answer("door", {f"door|{G}|D1": "nope"}), "'nope' is no answer"),
    (an.Answer("door", {}), "answer 2, to 'door', names no place"), (an.Answer("ask 7", {"ask 7": "yes"}), "answer 2: there is no question 'ask 7'")])
def test_an_answer_that_names_nothing_we_asked_stops_the_run_and_says_which(answer, says):
    pair = (read(doors=TWO_CHECKS),) * 2
    with pytest.raises(ValueError) as e:
        an.play(pair, [ask(1, ak.APART, "in", rooms=((G, "Garage"),))], (), [an.Answer("ask 1", {"ask 1": "in"}), answer])
    assert says in str(e.value)


def test_an_answer_that_another_one_has_made_needless_is_read():
    a = d.ground()
    a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    a["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG2")
    _, steps = an.play((read(a),) * 2, (), (), [an.Answer("joined", {f"joined|{G}|R1,R2": "one"}), an.Answer("no_name", {f"no_name|{G}|R2": "hall"})])
    assert [x.chosen for x in steps] == [("They are one space: add them together",), ("A hall or landing",)]


# ---- an answer that takes something off takes off one thing (W1.388) ---------------------------------------------

BOTH_SIZES = "the schedule prints two sizes for it"


def out_door(x, *why, tag="D9"):
    return {"id": "K1", "wall": "S", "at": [x, -0.15], "hole": [1.0, 2.1], "mark": tag, "by_schedule": list(why)}


def middles(w, n=0):
    m = w.both[n].model
    return sorted(round(o.offset.number + o.width.number / 2 - 0.15, 2) for o in m.openings.values())


@pytest.mark.parametrize("why", [((BOTH_SIZES,), ()), ((), (BOTH_SIZES,)), ((BOTH_SIZES,), ("no swing is drawn",))])
def test_a_no_to_one_of_two_doors_with_one_tag_leaves_the_other(why):
    r = read(doors=d.doors(outside=[out_door(2.0, *why[0]), out_door(6.5, *why[1])]))
    was = door_spots(run(r))
    assert len(was) == sum(map(bool, why)) and middles(run(r)) == [2.0, 6.5]
    for place in was:
        w = run(r, said={place: "no"})
        at = 2.0 if "2.00" in place else 6.5
        assert middles(w) == middles(w, 1) == [8.5 - at] and set(door_spots(w)) == set(was) - {place}


def test_a_tag_that_stands_at_a_door_and_loose_beside_the_wall_is_two_doors():
    r = read(doors=d.doors(outside=[out_door(2.0, BOTH_SIZES)], loose=[{**out_door(6.5), "at": [6.5, -0.6]}]))
    was = door_spots(run(r))
    assert len(was) == 2
    assert all(len(middles(run(r, said={p: "no"}))) == 1 for p in was)


def test_an_answer_saved_before_to_a_tag_at_one_door_still_fits_it():
    r = read(doors=d.doors(outside=[out_door(2.0, BOTH_SIZES), out_door(6.5, tag="D8")]))
    _, (step,) = an.play((r, r), (), (), [an.Answer("door", {f"door|{G}|tag D9": "no"})])
    assert middles(step.work) == [6.5] and step.chosen == ("No door there",)


@pytest.mark.parametrize("old", ["tag D9", "O1"])             # O1: what the first of the two was called, its own name lost to the second
def test_an_answer_saved_before_to_a_tag_at_two_doors_is_set_aside_and_both_are_asked(old):
    r = read(doors=d.doors(d.door(1, "P", (5.05, 1.0), doubts=["two tags"]), outside=[out_door(2.0, BOTH_SIZES), out_door(6.5, BOTH_SIZES + " there")]))
    first, (step,) = an.play((r, r), (), (), [an.Answer("door", {f"door|{G}|{old}": "no", f"door|{G}|D1": "no"})])
    assert sum("not used" in x for x in step.chosen) == 1 and "No door there" in step.chosen
    assert set(door_spots(step.work)) == set(door_spots(first)) - {f"door|{G}|D1"} and len(door_spots(step.work)) == 2
    assert len(step.work.both[0].model.openings) == 2


def test_an_old_answer_that_was_never_a_choice_still_stops_the_run():
    r = read(doors=d.doors(outside=[out_door(2.0, BOTH_SIZES), out_door(6.5)]))
    for place, key in ((f"door|{G}|tag D9", "nope"), (f"door|{G}|tag D7", "no")):
        with pytest.raises(ValueError, match="is no answer|has no place"):
            an.play((r, r), (), (), [an.Answer("door", {place: key})])


@pytest.mark.parametrize("ways", [False, True])
def test_one_cause_noted_over_two_doors_or_two_open_ways_is_a_place_each(ways):
    """No tag on either, and one reason for both."""
    kind = {"kind": "opening", "leaf": "not said", "leaf_w": None} if ways else {}
    held = h.hold(read(doors=d.doors(*({**d.door(n, "P", (5.05, y)), "mark": None, **kind} for n, y in ((1, 1.0), (2, 4.0))))))
    before = len(held.doubts)
    held.note(G, "way" if ways else "door", about=[*held.model.openings, *held.model.rooms], said="Both stand in a doubtful wall.")
    new = held.doubts[before:]
    assert [[i for i in x.about if i in held.model.openings] for x in new] == [[i] for i in held.model.openings]
    assert all(set(x.about) & set(held.model.rooms) and len({x.text for x in new}) == 1 for x in new)


def test_every_choice_that_takes_off_or_changes_a_thing_is_split_and_one_that_settles_is_not():
    held = h.hold(read())
    of = {"openings": held.model.openings, "walls": held.model.walls, "rooms": held.model.rooms}
    for kind, (_, choices) in qs.ASKED.items():
        touched = {qs.TOUCHES[c.does] for c in choices if c.does in qs.TOUCHES}
        assert len(touched) <= 1
        about = [*of["walls"], *of["rooms"]]
        n = len(held.doubts)
        held.note(G, kind, about=about, said="x")
        assert len(held.doubts) - n == (len(of[next(iter(touched))]) if touched - {"openings"} else 1)


# ---- two readings apart by too little to matter ----------------------------------------------------------------

def garage(wide, area):
    b = d.ground()
    b["names_read"] = [{**n, "at": [(5.1 + wide / 2) * 20, -10.0]} if n["name"] == "Garage" else n for n in b["names_read"]]
    b["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((5.1, 0), "wall", "S", "b"), ((5.1 + wide, 0), "open", None, None), ((5.1 + wide, 1.0), "open", None, None), ((5.1, 1.0), "wall", "P", "b")), area)
    return b


@pytest.mark.parametrize(("other", "asked_"), [(0.54, False), (0.56, True)])
def test_a_small_space_is_asked_about_only_when_the_readings_are_apart_by_enough_to_matter(other, asked_):
    pair = read(garage(0.5, 0.5)), read(garage(other, other))        # 0.5 m2, and 8% or 12% more
    w, place = run(*pair), f"differ|{G}|R3"
    assert (place in {s.place for q in w.open for s in q.spots}) == asked_ and any(r.line.what == "Garage" and r.slight for r in w.rows) != asked_
    _, (step,) = an.play(pair, (), (), [an.Answer("differ", {place: "second"})])         # an answer given to it before the rule still holds
    assert get(step.work.lines, G, FLOORS, "Garage").quantity == pytest.approx(other) and step.chosen == ("The second, in red",)
    assert state(an.play(pair, (), (), [an.Answer("differ", {place: qs.UNKNOWN})])[1][0].work) == state(w)


# ---- what each answer changed, and stopping sooner -------------------------------------------------------------

def test_each_answer_says_which_lines_it_changed_from_what_to_what():
    pair = (read(doors=TWO_CHECKS),) * 2
    _, steps = an.play(pair, [ask(1, ak.APART, "in", rooms=((G, "Garage"),))], (), [an.Answer("ask 1", {"ask 1": "in"}, 4.0), an.Answer("door", {f"door|{G}|D1": "no", f"door|{G}|D2": "size"}, 9.0), an.Answer("status", {"status||": "new"})])
    assert [(s.asked, s.chosen) for s in steps] == [(steps[0].work.asks[0].text, (steps[0].work.asks[0].says["in"],)), ("Is this door right?", ("No door there", "A door, but of another size")), ("Is all of this new work?", ("Yes, all new",))]
    assert [s.answer.seconds for s in steps] == [4.0, 9.0, None] and steps[2].changes == []
    assert all(x.quantity == y.quantity and not x.clear for x, y in steps[0].changes) and any(y.clear for _, y in steps[0].changes)
    assert {(y.item, y.what): round(y.quantity - x.quantity, 6) for x, y in steps[1].changes if x.quantity != y.quantity} == {(li.INSIDE_DOOR, LEAF): -1, (SKIRT, OPEN): 0.9, (SKIRT, "Garage"): 0.9, (SKIRT, ALL): 1.8, (li.DOORWAY, "all"): -0.09}


def test_stopping_sooner_is_measured_against_the_list_with_every_answer():
    pair = (read(doors=TWO_CHECKS),) * 2
    first, steps = an.play(pair, (), (), [an.Answer("door", {f"door|{G}|D1": "no", f"door|{G}|D2": "yes"}), an.Answer("status", {"status||": "new"})])
    none, full = an.replay(first, steps)
    assert (none.after, full.after) == (0, 2) and full.same == full.lines and full.worst is None and full.bands == (0, 0, 0, 0) and full.clear > none.clear
    x, then, all_ = none.worst                                # one door of two: 2 where all answers give 1, and so twice the floor in the doorways
    assert (x.item, then, all_) == (li.INSIDE_DOOR, 2, 1) and none.bands == (3, 0, 0, 2) and none.missing == 0 and none.same == none.lines - 5


def in_doubt_by(work, kind):
    return {(x.item, x.what) for x in work.lines if any(y.asks == kind and y.moves(x.item) for y in (*x.doubts, *x.own))}


def test_a_wall_too_thick_to_be_new_is_asked_about_at_its_place_and_yes_settles_it():
    thick = read(d.thick_east(0.7))
    before = run(thick)
    place = place_of(before, "not_new")
    assert place == f"not_new|{G}|E" and {(li.OUTSIDE_WALL, "all"), (SKIRT, "Garage"), (SKIRT, ALL)} <= in_doubt_by(before, "not_new")
    yes = run(thick, said={place: "yes"})
    assert in_doubt_by(yes, "not_new") == set() and "not_new" not in {q.id for q in yes.open}
    assert {k: v[0] for k, v in state(yes).items()} == {k: v[0] for k, v in state(before).items()}


def test_i_dont_know_leaves_the_walls_lines_a_question():
    """"No" takes the wall out: `test_joblist_no_wall.py`."""
    thick = read(d.thick_east(0.7))
    before = run(thick)
    after = run(thick, said={place_of(before, "not_new"): "unknown"})
    assert in_doubt_by(after, "not_new") == in_doubt_by(before, "not_new") != set() and "not_new" not in {q.id for q in after.open}
    assert any(w.thickness == pytest.approx(0.7) for w in after.both[0].model.walls.values())


def test_a_wall_read_a_millimetre_apart_is_one_place_and_one_yes_settles_both():
    apart = read(d.thick_east(0.7)), read(d.thick_east(0.701))
    before = run(*apart)
    asked = [q for q in before.open if q.id == "not_new"]
    assert len(asked) == 1 and len(asked[0].spots) == 1
    yes = run(*apart, said={place_of(before, "not_new"): "yes"})
    assert in_doubt_by(yes, "not_new") == set() and "not_new" not in {q.id for q in yes.open}


def test_all_new_does_not_answer_for_a_wall_too_thick_to_be_new():
    thick = read(d.thick_east(0.7))
    before, after = run(thick), run(thick, said={"status||": "new"})
    assert "status" not in {q.id for q in after.open} and "not_new" in {q.id for q in after.open}
    assert state(after) == state(before) and after.both[0].refused == []


# ---- what always holds, on houses drawn at random ---------------------------------------------------------------

def random_house(by):
    pair = ([], [])
    for st in (G, F)[:by.randint(1, 2)]:
        a, info, _ = random_storey(by)
        walls = [n for n in a["walls"] if n[0] in "VH"]
        for n in range(by.randint(0, 3)):
            a["questions"].append({"id": f"Q{n}", "cause": by.choice([END, "an empty space of 3.20 m2 at (3.00, 2.00) is no room", "G1, an open line: where does it stand?", "What nobody foresaw?"]),
                                   "elements": by.sample([x["region"] for x in a["rooms"].values()], min(2, len(info))) if by.random() < 0.4 else [by.choice(walls)]})
        doors = []
        for (_, _, _, x1, y0, y1, _), (_, _, x2, _, y2, y3, _) in ((p, q) for p in info for q in info if abs(p[3] + 0.1 - q[2]) < 1e-6):
            low, high = max(y0, y2), min(y1, y3)
            if high - low > 1.2 and by.random() < 0.6:
                doors.append(d.door(len(doors) + 1, next(n for n, w in a["walls"].items() if n[0] == "V" and w["face_a"][0][0] == x1), ((x1 + x2) / 2, (low + high) / 2), doubts=by.choice([[], ["two tags"], ["no swing"]])))
        for x in by.sample(info, min(2, len(info))):
            printed(a, (by.choice(["Lift", "Void", "Store"]), (x[2] + x[3]) / 2, (x[4] + x[5]) / 2))
        if by.random() < 0.4:
            rid = by.choice(list(a["rooms"]))
            a["names_read"] = [n for n in a["names_read"] if n["name"] not in a["rooms"][rid]["names"]]
            a["rooms"][rid]["names"] = []
        b = d.copy(a)
        b["questions"] = b["questions"][by.randint(0, 1):]
        b["not_held"] = [{"id": "X", "what": "room", "rule": "x", "message": "It lies over another."}] * (by.random() < 0.3)
        theirs = [{**y, "doubts": by.choice([y["doubts"], [], ["one tag"]])} for y in doors if by.random() < 0.8]
        for to, x, some in zip(pair, (a, b), (doors, theirs), strict=True):
            to.append(h.Reading(st, x, d.doors(*some), 50, "P-1"))
    names = [(st.storey, n) for st in pair[0] for x in st.answers["rooms"].values() for n in x["names"]]
    asks = [x for x in (ask(2, ak.SKIRTING, "all", rooms=(by.choice(names),)), ask(3, ak.APART, "apart", rooms=(by.choice(names),))) if by.random() < 0.6]
    return pair, asks


@pytest.mark.parametrize("seed", range(16))
def test_what_always_holds_when_a_house_drawn_at_random_is_asked_about(seed):
    by = random.Random(seed)
    pair, asks = random_house(by)
    now, given, seen = an.work(pair, asks), [], set()
    while now.open:
        q = now.open[0]
        assert q.order == min(x.order for x in now.open) and all(q.lines or not qs.reached(q.id) for q in now.open if not q.id.startswith(an.ASK))
        places = {s.place: by.choice([*(c.key for c in s.choices), qs.UNKNOWN]) for s in q.spots}
        assert not seen & set(places), "asked twice"
        seen |= set(places)
        given.append(an.Answer(q.id, places))
        was, now = now, an.work(pair, asks, (), {k: v for a in given for k, v in a.spots.items()})
        if set(places.values()) == {qs.UNKNOWN}:
            assert state(was) == state(now)
        assert li.with_totals(now.lines) == now.lines
        assert not any(x.clear and any(z.moves(x.item) for z in (*x.doubts, *x.own)) for x in now.lines)
        assert all(x.clear or x.questions or x.waits for x in now.lines)
    first, steps = an.play(pair, asks, (), given)
    assert state(first) == state(an.work(pair, asks)) and state(steps[-1].work) == state(now)
    stops = an.replay(first, steps)
    assert stops[-1].same == stops[-1].lines == len(now.lines) and stops[-1].missing == 0 and stops[0].after == 0


@pytest.mark.parametrize("seed", range(12))
def test_an_answer_at_a_time_loses_none_and_moves_nothing_else(seed):
    by = random.Random(1000 + seed)
    pair, asks = random_house(by)
    base = an.work(pair, asks)
    m, own = base.both[0].model, base.names[0]
    seen = [an.Seen(own[i][0], f"Is {own[i][1]} right?", items, (own[i][1],)) for group, items in ((m.openings, (li.INSIDE_DOOR, SKIRT)), (m.rooms, (FLOORS,)), (m.walls, (li.INSIDE_WALL,)))
            for i in by.sample(list(group), min(len(group), 2))]
    works, said, given = [an.work(pair, asks, seen)], {}, []

    def doors(w):
        return [{w.names[k][i] for i in w.both[k].model.openings} for k in (0, 1)]
    while works[-1].open:
        was, q = works[-1], by.choice(works[-1].open)
        s = by.choice(q.spots)
        c = by.choice([*s.choices, qs.DONT_KNOW])
        said, given = said | {s.place: c.key}, [*given, an.Answer(q.id, {s.place: c.key})]
        now = an.work(pair, asks, seen, said)
        works.append(now)
        out = {was.names[k][i] for k in (0, 1) for i in s.about[k] if i in was.both[k].model.openings} if c.does == qs.DROPS and c is not qs.DONT_KNOW else set()
        assert doors(now) == [x - out for x in doors(was)]                       # the door said, on its own storey, and no other
        assert c is not qs.DONT_KNOW or state(now) == state(was)
        spots = {z.place: z.answer for y in now.questions for z in y.spots}
        assert out or q.id.startswith(an.ASK) or spots[s.place] == c.words
        assert not [p for p in said if spots.get(p) == "" and not p.startswith(an.ASK)], "an answer lost"
        assert all({now.names[0][i][1] for i in now.held(x.storey, x.elements)} <= set(x.elements) for x in seen)
    assert state(an.play(pair, asks, seen, given)[1][-1].work) == state(works[-1])


@pytest.mark.parametrize("seed", range(10))
def test_when_every_answer_settles_no_line_is_left_in_question(seed):
    by = random.Random(seed)
    pair, asks = random_house(by)
    said, now = {}, an.work(pair, asks)
    while now.open:
        said |= {s.place: next((c.key for c in s.choices if c.does not in (qs.KEPT, qs.DROPS)), s.choices[0].key) for s in now.open[0].spots}
        now = an.work(pair, asks, (), said)
    left = {q.id for q in now.questions if q.who == US}
    assert all(x.clear for x in now.lines) or left & {"units", "slopes"}, [(x.key, x.questions) for x in now.lines if not x.clear]
