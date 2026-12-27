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
from bim.joblist.doubts import ESTIMATOR, KINDS, PLAN, US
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


@pytest.mark.parametrize(("kind", "need"), [("level", "Storey heights and wall heights"), ("stair", "Stairs, balustrades, lift")])
def test_what_is_ours_to_build_is_never_asked_and_stands_on_the_not_measured_page(kind, need):
    a = d.upper()
    a["rooms"]["R1"]["ceiling"] = "none"
    w = run(read(a))
    assert any(q.id == kind for q in w.questions) and not any(q.id == kind for q in w.open)
    assert any(x.name == need for x in needs.not_measured(w.lines, [G]))


def test_what_an_answer_leaves_to_us_stands_on_the_not_measured_page_too():
    w = run(asks=[ask(1, ak.SCALING, "yes")], said={"ask 1": "no"})
    assert any(x.name == "Sizes checked against the printed ones" for x in needs.left_out(w.both[0])) and "not_scaled" not in {q.id for q in w.open}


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


# ---- the order --------------------------------------------------------------------------------------------------

def test_the_question_that_can_change_most_lines_comes_first_and_one_that_changes_none_last():
    a = printed(d.ground(), ("Lift", 6.5, 3.0))
    a["rooms"]["R2"]["names"], a["names_read"] = [], a["names_read"][:2] + a["names_read"][3:]
    w = run(read(a, d.doors(CHECK)), asks=[ask(1, ak.SCALING, "yes")])
    assert [q.id for q in w.open] == ["ask 1", "lift_in", "door", "ceiling", "no_name", "open_plan", "type", "finish", "status"]
    assert w.open[0].id == "ask 1" and {q.id for q in w.open[-2:]} == {"finish", "status"} and all(not q.lines for q in w.open[-2:])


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
    """The second reading's garage is 0.5 m short: 2.9 x 5.5 m."""
    b = d.ground()
    b["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((5.1, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 5.5), "assumed", "", None), ((5.1, 5.5), "wall", "P", "b")), 15.95)
    b["rooms"]["R3"]["loops"][0][2]["kind"] = "open"
    return b


def test_between_two_readings_the_one_chosen_gives_the_number_of_every_line_of_the_room():
    pair = read(), read(smaller_garage())
    was = run(*pair)
    q = next(q for q in was.open if q.id == "differ")
    assert [s.place for s in q.spots] == [f"differ|{G}|R3"] and q.spots[0].about == (("R3",), ("R3",))
    first, second, neither = (run(*pair, {q.spots[0].place: c}) for c in ("first", "second", "neither"))
    assert [get(w.lines, G, FLOORS, "Garage").quantity for w in (was, first, second, neither)] == [pytest.approx(x) for x in (17.4, 17.4, 15.95, 17.4)]
    assert [get(w.lines, G, FLOORS, ALL).quantity for w in (first, second)] == [pytest.approx(x) for x in (46.99, 45.54)]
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
    seen = [an.Seen(G, "Which wall counts?", (li.OUTSIDE_WALL,), walls.elements, (qs.Choice("a", "The first", qs.LESS, less=walls.elements[:1]), qs.Choice("b", "The others", qs.LESS, less=walls.elements[1:])))]
    was, now = run(read(a), seen=seen), run(read(a), seen=seen, said={seen[0].place: "a"})
    gone = first.both[0].model.walls[walls.elements[0]].length
    assert get(was.lines, G, li.OUTSIDE_WALL, "all").quantity == pytest.approx(walls.quantity) and get(now.lines, G, li.OUTSIDE_WALL, "all").quantity == pytest.approx(walls.quantity - gone)
    assert get(now.lines, G, li.OUTSIDE_WALL, "all").elements == walls.elements[1:]
    ring = run(seen=[replace(seen[0], elements=("W1",), choices=(replace(seen[0].choices[0], less=("W1",)), seen[0].choices[1]))], said={seen[0].place: "a"})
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
    assert "slopes" not in {q.id for q in w.open} and not get(w.lines, G, li.CEILING, "Garage").clear
    w = run(said={"ask 5": "sloping"}, asks=[ask(5, ak.CEILING, "flat", rooms=((G, "Utility"),))])
    assert "slopes" not in {q.id for q in w.open} and any(x.name == "Ceiling area where it slopes" for x in needs.left_out(w.both[0]))


def test_an_answer_that_is_no_choice_is_an_error():
    with pytest.raises(ValueError, match="maybe"):
        run(read(doors=d.doors(CHECK)), said={f"door|{G}|D1": "maybe"})


# ---- what each answer changed, and stopping sooner -------------------------------------------------------------

def test_each_answer_says_which_lines_it_changed_from_what_to_what():
    pair = (read(doors=TWO_CHECKS),) * 2
    _, steps = an.play(pair, [ask(1, ak.SCALING, "yes")], (), [an.Answer("ask 1", {"ask 1": "yes"}, 4.0), an.Answer("door", {f"door|{G}|D1": "no", f"door|{G}|D2": "size"}, 9.0), an.Answer("status", {"status||": "new"})])
    assert [(s.asked, s.chosen) for s in steps] == [(steps[0].work.asks[0].text, (steps[0].work.asks[0].says["yes"],)), ("Is this door right?", ("No door there", "A door, but of another size")), ("Is all of this new work?", ("Yes, all new",))]
    assert [s.answer.seconds for s in steps] == [4.0, 9.0, None] and steps[2].changes == []
    assert all(x.quantity == y.quantity and not x.clear for x, y in steps[0].changes) and any(y.clear for _, y in steps[0].changes)
    assert {(y.item, y.what): round(y.quantity - x.quantity, 6) for x, y in steps[1].changes if x.quantity != y.quantity} == {(li.INSIDE_DOOR, LEAF): -1, (SKIRT, OPEN): 0.9, (SKIRT, "Garage"): 0.9, (SKIRT, ALL): 1.8}


def test_stopping_sooner_is_measured_against_the_list_with_every_answer():
    pair = (read(doors=TWO_CHECKS),) * 2
    first, steps = an.play(pair, (), (), [an.Answer("door", {f"door|{G}|D1": "no", f"door|{G}|D2": "yes"}), an.Answer("status", {"status||": "new"})])
    none, full = an.replay(first, steps)
    assert (none.after, full.after) == (0, 2) and full.same == full.lines and full.worst is None and full.bands == (0, 0, 0, 0) and full.clear > none.clear
    x, then, all_ = none.worst                                # one door of two: 2 where all answers give 1
    assert (x.item, then, all_) == (li.INSIDE_DOOR, 2, 1) and none.bands == (3, 0, 0, 1) and none.missing == 0 and none.same == none.lines - 4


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
    asks = [x for x in (ask(1, ak.SCALING, "yes"), ask(2, ak.SKIRTING, "all", rooms=(by.choice(names),)), ask(3, ak.APART, "apart", rooms=(by.choice(names),))) if by.random() < 0.6]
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


@pytest.mark.parametrize("seed", range(10))
def test_when_every_answer_settles_no_line_is_left_in_question(seed):
    by = random.Random(seed)
    pair, asks = random_house(by)
    said, now = {}, an.work(pair, asks)
    while now.open:
        said |= {s.place: next((c.key for c in s.choices if c.does not in (qs.KEPT, qs.DROPS)), s.choices[0].key) for s in now.open[0].spots}
        now = an.work(pair, asks, (), said)
    left = {q.id for q in now.questions if q.who == US}
    assert all(x.clear for x in now.lines) or left & {"units", "not_scaled", "slopes"}, [(x.key, x.questions) for x in now.lines if not x.clear]
