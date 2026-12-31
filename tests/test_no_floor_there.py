"""A person says how many m2 of a room have no floor, and the line follows (W1.498; design: architecture/design/questions.md, "No floor there").
The house is drawn in `joblist_house.py`, every size invented: upstairs a Landing of 5.0 x 6.0 = 30.00 m2 and a Bathroom of 17.40 m2; downstairs 46.99 m2."""
from __future__ import annotations

import json
import re
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, FloorSaidIn, Source, Value
from bim.bimmodel import quantities as qty
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import floor_said as fs
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist import no_floor as nf
from bim.joblist import not_counted as nc
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.stairs import Seen
from bim.run import listing
from tests import joblist_house as d
from tests.test_answers_change_the_draft import parted
from tests.test_joblist_not_counted import as_stair
from tests.test_joblist_walked_into import upper as east_as

G, F = "Ground floor", "First floor"
SHEET = Source("S-1", 1, "read by eye: a section")


def box(x, y, a, b):
    return (x, y), (x + a, y), (x + a, y + b), (x, y + b)


def word(t):
    a = d.upper()
    a["unsure_texts"].append({"text": t, "box": [*d.at(2.9, 2.1), *d.at(3.1, 1.9)]})
    return a


def beside():
    """The landing in two with no wall between, a line of ours at x = 2.0: 12.00 m2, and a stair of 18.00 m2."""
    a = d.upper()
    a["rooms"]["R1"] = d.room("RG1", ["Landing"], d.loop(
        ((0, 0), "wall", "S", "b"), ((2, 0), "open", "G1", None), ((2, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b")), 12.0)
    a["rooms"]["R4"] = d.room("RG4", [], d.loop(
        ((2, 0), "wall", "S", "b"), ((5, 0), "wall", "P", "a"), ((5, 6), "wall", "N", "b"), ((2, 6), "open", "G1", None)), 18.0, "stair")
    a["rooms"]["R4"]["ceiling"] = "none"
    a["names_read"][0]["at"] = d.at(1.0, 3.0)
    a["questions"] = [{"id": "Q1", "cause": "G1, an open line: where does it stand?", "elements": ["RG1", "RG4"]}]
    return a


STRAIGHT, MAYBE = Seen(box(0, 0, 0.9, 3.0), True, True), Seen(box(0, 4.0, 0.9, 1.5), True, False, ("the width is not certain",))
WHOLE = eye.Hole("Landing", (5.0, 6.0), SHEET, (0.0, 0.0))                   # an opening as large as the landing
# the storey's stair is found, in the bathroom: nothing else is asked of the landing's floor
ELSEWHERE = {"stairs": (Seen(box(5.1, 0, 0.9, 3.0), True, True),)}
# each question on a room upstairs: the reading, the room, what is free in it, and the choice "some of it"
CASES = {
    "stair_in": (lambda: (word("STAIR"), {}), "Landing", 30.0, "some"), "lift_in": (lambda: (word("LIFT"), ELSEWHERE), "Landing", 30.0, "stops"),
    "void_in": (lambda: (word("VOID"), ELSEWHERE), "Landing", 30.0, "some"), "walked": (lambda: (east_as("stair", "Bathroom"), {}), "Bathroom", 17.4, "some"),
    "stair_beside": (lambda: (beside(), {}), "Landing", 12.0, "some"),
    "stair_more": (lambda: (d.upper(), {"stairs": (STRAIGHT, MAYBE)}), "Landing", 27.3, "some"),
    "all_hole": (lambda: (d.upper(), {"seen": (WHOLE,)}), "Landing", 30.0, "no")}


def house(up, **more):
    low = h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=())
    return [low, h.Reading(F, up, d.doors(), 50, "P-2", **{"stairs": (), **more})]


def run(kind, m2=None, key=None, **said):
    """The list with this answer at the one place upstairs of its question; and that place. Where the two spaces meet is answered already."""
    up, more = CASES[kind][0]()
    r = house(up, **more)
    spot = asked(r, kind)
    if kind == "stair_beside":
        said = {asked(r, "joined").place: "yes"}
    return an.work((r, r), said={spot.place: key or CASES[kind][3], **said}, m2={} if m2 is None else {spot.place: m2}), spot


def asked(r, kind):
    one, = (s for q in an.work((r, r)).open if q.id == kind for s in q.spots if s.storey == F)
    return one


def line(w, item=li.FLOOR, what=None, st=F):
    return next((x for x in w.lines if (x.storey, x.item) == (st, item) and what in (None, x.what)), None)


def draft_of(w):
    return dr.draft(w.lines, needs.not_measured(w.lines, w.both[0].model.storeys) + needs.left_out(w.both[0]), w.both[0].doubts)


def cells(w):
    x = draft_of(w)
    return [(y.ref, y.line.storey, y.line.item, y.line.what, round(y.line.quantity, 6), y.state, y.how, y.words) for y in x.lines], [
        vars(y) for y in x.not_measured], x.causes, x.replies


@pytest.mark.parametrize("kind", CASES)
def test_the_floor_line_and_its_total_follow_the_m2_and_say_by_your_answer(kind):
    _, room, free, _ = CASES[kind]
    before = run(kind)[0]
    now, spot = run(kind, 4.2)
    x = line(now, what=room)
    assert spot.most_m2 == pytest.approx(free) and next(c for c in spot.choices if c.takes_m2).key == CASES[kind][3]
    assert x.quantity == pytest.approx(free - 4.2) and "4.20 m2" in x.how
    assert next(y.state for y in draft_of(now).lines if y.line.key == x.key) == "By your answer"
    others = sum(y.quantity for y in now.lines if y.storey == F and y.item == li.FLOOR and y.room and y.key != x.key)
    assert line(now, what=li.TOTAL).quantity == pytest.approx(others + free - 4.2)
    was, = (y for y in [line(before, what=room)] or [None])
    assert was is None or was.quantity == pytest.approx(free)
    for item in (li.CEILING, li.PERIMETER):                                          # nobody said where it lies: these do not move, and stay in doubt
        a, b = line(before, item, room), line(now, item, room)
        assert (a is None) == (b is None) and (a is None or b.quantity == pytest.approx(a.quantity) and b.basis is Basis.ASSUMED)


@pytest.mark.parametrize("kind", CASES)
def test_the_ceiling_below_is_in_doubt_and_does_not_move(kind):
    before, now = run(kind)[0], run(kind, 4.2)[0]
    a, b = (line(w, li.CEILING, li.TOTAL, G) for w in (before, now))
    assert (a is None) == (b is None) and (b is None or b.quantity == pytest.approx(a.quantity) and b.basis is Basis.ASSUMED)


@pytest.mark.parametrize("kind", CASES)
def test_it_is_asked_once_and_told_with_its_number(kind):
    now, spot = run(kind, 4.2)
    assert spot.place not in {s.place for q in now.open for s in q.spots}
    reply, = (r for r in draft_of(now).replies if "4.20 m2" in r.said)
    assert reply.did == qs.THEN[qs.NO_FLOOR] and reply.about


@pytest.mark.parametrize("kind", CASES)
def test_with_no_m2_it_is_written_down_and_stays_in_doubt(kind):
    now, _ = run(kind)
    choice = qs.pick(qs.ASKED[kind][1], CASES[kind][3])
    reply, = (r for r in draft_of(now).replies if r.said == choice.words)
    assert reply.did == qs.THEN[qs.KEPT] and not now.both[0].model.floor_said
    x = line(now, what=CASES[kind][1])
    assert x is None or x.basis is Basis.ASSUMED


@pytest.mark.parametrize("kind", CASES)
def test_more_than_there_is_is_refused_in_a_plain_sentence_and_changes_nothing(kind):
    _, room, free, _ = CASES[kind]
    (now, spot), plain = run(kind, free + 0.5), run(kind)[0]
    assert [(x.key, round(x.quantity, 6), x.basis) for x in now.lines] == [(x.key, round(x.quantity, 6), x.basis) for x in plain.lines]
    assert any(f"{free + 0.5:.2f} m2 is more than the {free:.2f} m2 of floor" in r.did for r in draft_of(now).replies)
    assert spot.place not in {s.place for q in now.open for s in q.spots} and not now.both[0].model.floor_said
    assert not any("It comes off the floor" in r.did for r in draft_of(now).replies)


@pytest.mark.parametrize("kind", CASES)
def test_nought_leaves_all_that_is_free_and_settles_it(kind):
    _, room, free, _ = CASES[kind]
    x = line(run(kind, 0)[0], what=room)
    assert x.quantity == pytest.approx(free) and x.basis is Basis.SAID


@pytest.mark.parametrize("kind", CASES)
def test_all_of_it_leaves_no_floor_line_and_the_draft_names_the_room(kind):
    _, room, free, _ = CASES[kind]
    now, _ = run(kind, free)
    got = draft_of(now)
    assert line(now, what=room) is None and "all_hole" not in {q.id for q in now.open}
    one, = (y for y in got.not_measured if y.name.startswith("No floor, by your answer"))
    assert room in one.name and one.storey == F
    total = line(now, what=li.TOTAL)
    assert total is None or f"{free:.2f} m2" in total.how
    assert not [y for y in got.not_measured if y.name.startswith("Floor: ")]


def test_what_a_drawn_stair_took_off_does_not_come_off_twice():
    """2.70 m2 are off already, of 30.00. A person says that 4.20 m2 more are stair."""
    now, spot = run("stair_more", 4.2)
    x = line(now, what="Landing")
    assert spot.most_m2 == pytest.approx(27.3) and x.quantity == pytest.approx(30.0 - 2.7 - 4.2) == pytest.approx(23.1)
    assert "less 2.70 m2 for the stair drawn in it" in x.how and x.how.count("2.70 m2") == 1


def test_the_words_that_ask_for_the_m2_name_what_is_off_already():
    """Else a person gives the whole stair, and it comes off twice."""
    words = {k: run(k)[1].ask_m2 for k in CASES}
    assert "beside the 2.70 m2 already taken off" in words["stair_more"] and "We took all 30.00 m2 of this floor off" in words["all_hole"]
    assert {words[k] for k in CASES if k not in ("stair_more", "all_hole")} == {qs.HOW_MUCH}


def test_a_small_hole_that_stays_in_the_area_still_does():
    """NRM 2 3.2.1: a hole of 1 m2 or less inside the area stays in. What a person says has no floor comes off whole."""
    r = house(word("VOID"), stairs=(Seen(box(1.0, 1.0, 0.8, 0.8), True, True),))
    place, = (s.place for q in an.work((r, r)).open if q.id == "void_in" for s in q.spots)
    x = line(an.work((r, r), said={place: "some"}, m2={place: 4.0}), what="Landing")
    assert x.quantity == pytest.approx(30.0 - 4.0) and "0.64 m2, left in" in x.how
    assert line(an.work((r, r), said={place: "some"}, m2={place: 29.36}), what="Landing") is None                 # none of it is floor: nothing to leave it in


# ---- one place, two rooms: a stair drawn over the landing and the bathroom -------------------------------------------------------------------

def over_two(m2=None, said=None, up=None, **more):
    """The list with this answer at that place; the place; and each room's lasting name by what it is called."""
    r = house(up or d.upper(), **({"stairs": (Seen(box(4.0, 0, 2.2, 3.0), True, True),)} | more))
    spot = asked(r, "stair_in")
    if callable(m2):
        m2 = m2({x.called: x.room for x in spot.rooms_m2})
    return an.work((r, r), said={spot.place: "some"} | (said(r) if said else {}), m2={} if m2 is None else {spot.place: m2}), spot


def test_a_place_of_two_rooms_asks_for_the_m2_of_each():
    _, spot = over_two()
    assert (spot.most_m2, spot.ask_m2) == (None, "")
    assert {x.called: (x.most_m2, x.ask_m2) for x in spot.rooms_m2} == {"Landing": (30.0, qs.HOW_MUCH), "Bathroom": (17.4, qs.HOW_MUCH)}
    assert run("stair_in")[1].rooms_m2 == ()                                        # one room: one number, as before


def test_each_room_of_a_place_takes_its_own_m2():
    now, spot = over_two(lambda n: {n["Landing"]: 3.0, n["Bathroom"]: 1.2})
    a, b = line(now, what="Landing"), line(now, what="Bathroom")
    assert (a.quantity, b.quantity) == (pytest.approx(27.0), pytest.approx(16.2)) and a.basis is b.basis is Basis.SAID
    assert line(now, what=li.TOTAL).quantity == pytest.approx(43.2)
    assert {r.said.rpartition(": ")[2] for r in draft_of(now).replies} == {"3.00 m2 have no floor", "1.20 m2 have no floor"}
    assert spot.place not in {s.place for q in now.open for s in q.spots}


def test_the_play_takes_m2_by_room_as_an_answers_file_holds_them():
    r = house(d.upper(), stairs=(Seen(box(4.0, 0, 2.2, 3.0), True, True),))
    spot = asked(r, "stair_in")
    m2 = json.loads(json.dumps({spot.place: {x.room: 2.0 for x in spot.rooms_m2}}))
    _, (step,) = an.play((r, r), (), (), [an.Answer("stair_in", {spot.place: "some"}, m2=m2)])
    assert [line(step.work, what=x).quantity for x in ("Landing", "Bathroom")] == [pytest.approx(28.0), pytest.approx(15.4)]


def test_a_room_left_out_keeps_its_doubt_and_is_not_asked_again():
    now, spot = over_two(lambda n: {n["Landing"]: 3.0})
    a, b = line(now, what="Landing"), line(now, what="Bathroom")
    assert a.quantity == pytest.approx(27.0) and a.basis is Basis.SAID
    assert b.quantity == pytest.approx(17.4) and b.basis is Basis.ASSUMED
    assert [r for r in draft_of(now).replies if "You gave no m2 for this room" in r.did and "stays in doubt" in r.did]
    assert not [s for q in now.open for s in q.spots if q.id == "stair_in" and s.storey == F]
    settled, = (s.settled for q in now.questions for s in q.spots if s.place == spot.place)
    assert not settled


def test_each_is_held_against_its_own_room():
    """20.00 m2 are in the landing and not in the bathroom."""
    now, _ = over_two(lambda n: {n["Landing"]: 20.0, n["Bathroom"]: 20.0})
    assert line(now, what="Landing").quantity == pytest.approx(10.0) and line(now, what="Bathroom").quantity == pytest.approx(17.4)
    assert line(now, what="Bathroom").basis is Basis.ASSUMED
    assert any("20.00 m2 is more than the 17.40 m2 of floor" in r.did for r in draft_of(now).replies)


def test_one_number_for_two_rooms_is_never_shared_out():
    now, _ = over_two(4.2)
    assert not now.both[0].model.floor_said and [line(now, what=x).quantity for x in ("Landing", "Bathroom")] == [pytest.approx(30.0), pytest.approx(17.4)]
    assert any("You said 4.20 m2 for these rooms together; we did not take it off" in x.did for x in draft_of(now).replies) and line(now, what="Landing").basis is Basis.ASSUMED


def test_what_cannot_be_taken_is_refused_at_once_with_the_reason():
    """For whoever takes the answer: the stops of the run, and the answers file."""
    one, (_, two) = run("stair_in")[1], over_two()
    a, b = (x.room for x in two.rooms_m2)
    assert nf.refused(one, "some", 4.2) == nf.refused(one, "some", 0) == nf.refused(two, "some", {a: 3.0}) == nf.refused(two, "some", {a: 3.0, b: 1.2}) == ""
    assert nf.refused(two, "some", 4.2) == "This question is about Landing and Bathroom. Give the m2 of each room: we do not know in which of them one number lies."
    assert nf.refused(one, "some", 30.5) == "30.50 m2 is more than the 30.00 m2 of floor that is there."
    assert nf.refused(two, "some", {a: 1.0, b: 20.0}) == "20.00 m2 is more than the 17.40 m2 of floor that is there in Bathroom."
    assert nf.refused(one, "some", {"R99": 1.0}) == "This question is about one room: give one number."
    assert "is no room of this question" in nf.refused(two, "some", {"R99": 1.0}) and "takes no m2" in nf.refused(one, "none", 4.2)
    assert {nf.refused(one, "some", x) for x in (-1.0, float("nan"), "4")} == {"The m2 must be a number, 0 or more."}
    r = house(d.upper(), stairs=(Seen(box(4.0, 0, 2.2, 3.0), True, True),))
    with pytest.raises(ValueError, match="Give the m2 of each room"):
        an.play((r, r), (), (), [an.Answer("stair_in", {two.place: "some"}, m2={two.place: 4.2})])


def test_none_given_for_two_rooms_is_as_no_m2():
    assert cells(over_two({})[0]) == cells(over_two()[0])


def test_a_room_that_is_not_of_the_question_stops_the_run():
    with pytest.raises(ValueError, match="no room of that question"):
        over_two({"R99": 1.0})


def one_now(m2, **more):
    """The two halves of a space, a stair over both; then a person says that they are one."""
    now, _ = over_two(lambda n: {n[k]: x for k, x in zip(("Bedroom", "Study"), m2, strict=True) if x is not None}, lambda r: {asked(r, "joined").place: "one"}, parted(), **more)
    return now, line(now, what="Bedroom + Study (one open space)")


@pytest.mark.parametrize(("m2", "left", "basis"), [((3.0, 1.0), 26.0, Basis.SAID), ((3.0, None), 27.0, Basis.ASSUMED)])
def test_two_rooms_of_one_answer_that_are_one_space_now_have_both(m2, left, basis):
    """The two halves lie apart, so what was said of each comes off; a half that nobody spoke of leaves the whole in doubt."""
    _, x = one_now(m2, stairs=(Seen(box(1.0, 1.0, 2.2, 3.0), True, False, ("the width is not certain",)),))
    assert x.quantity == pytest.approx(left) and x.basis is basis


def test_a_stair_that_stands_in_one_room_now_does_not_come_off_twice():
    """2.2 x 3.0 = 6.60 m2 over two rooms: not taken off, and 4.00 m2 said. In the one space it is taken off as drawn, and the 4.00 m2 may be the same."""
    now, x = one_now((3.0, 1.0), stairs=(Seen(box(1.0, 1.0, 2.2, 3.0), True, True),))
    assert x.quantity == pytest.approx(30.0 - 6.6) and x.basis is Basis.ASSUMED
    assert any("may be in it" in r.did for r in draft_of(now).replies)


def test_a_space_that_a_person_parted_takes_no_m2():
    """Its two parts have one name, that of the space as read: no number could say which it is of (P1289)."""
    a = d.ground()
    a["unsure_texts"].append({"text": "STAIR", "box": [*d.at(0.9, 1.1), *d.at(1.1, 0.9)]})
    r = [h.Reading(G, a, d.doors(), 50, "P-1", stairs=())]
    ask = ak.Ask(1, ak.SPLIT, "One space, or two?", {"one": "One", "two": "Two"}, "one", rooms=((G, "Kitchen"),), corner=(2.1, 3.9), answer="two")
    w = an.work((r, r), (ask,))
    assert len({i for i, n in w.names[0].items() if n == (G, "R1")}) == 2
    spots = [s for q in w.questions if q.id == "stair_in" for s in q.spots]
    assert spots and all((s.most_m2, s.ask_m2, s.rooms_m2) == (None, "", ()) for s in spots)
    assert "takes no m2 here" in nf.refused(spots[0], "some", 4.2)


def test_a_second_number_for_one_room_is_told_and_not_added():
    a = word("LIFT")
    a["unsure_texts"].append({"text": "VOID", "box": [*d.at(3.9, 4.1), *d.at(4.1, 3.9)]})
    r = house(a)
    lift, void = (next(s.place for q in an.work((r, r)).open if q.id == k for s in q.spots) for k in ("lift_in", "void_in"))
    now = an.work((r, r), said={lift: "stops", void: "some"}, m2={lift: 2.0, void: 3.0})
    x = line(now, what="Landing")
    assert x.quantity == pytest.approx(28.0) and x.basis is Basis.ASSUMED
    assert [r.did for r in draft_of(now).replies if r.did.startswith("We write it down.")] != []


def test_the_listing_of_the_run_takes_it_and_asks_nothing_again_for_a_floor_listed_alone():
    of = [listing.Storey(G, None, "not read"), listing.Storey(F, house(word("STAIR"))[1])]
    spot, = (s for w in listing.works(of, {}) for q in w.open if q.id == "stair_in" for s in q.spots)
    done = listing.works(of, {spot.place: "some"}, {spot.place: 4.2})
    x, = (y for y in listing.draft(of, done).lines if y.line.storey == F and y.line.item == li.FLOOR and y.line.what == "Landing")
    assert x.line.quantity == pytest.approx(25.8) and x.state == "By your answer"


def test_a_question_only_the_second_reading_asks_takes_it_too_and_both_hold_it():
    one, two = house(d.upper(), **ELSEWHERE), house(word("VOID"), **ELSEWHERE)
    spot, = (s for q in an.work((one, two)).open if q.id == "void_in" for s in q.spots)
    now = an.work((one, two), said={spot.place: "some"}, m2={spot.place: 4.2})
    assert spot.most_m2 == pytest.approx(30.0) and line(now, what="Landing").quantity == pytest.approx(25.8)
    assert [round(x.floor.number, 2) for w in now.both for x in w.model.floor_said.values()] == [25.8, 25.8]
    assert any("4.20 m2" in r.said for r in draft_of(now).replies) and "void_in" not in {q.id for q in now.open}


@pytest.mark.parametrize("m2", [-1.0, float("nan")])
def test_what_is_no_number_of_m2_is_refused(m2):
    now, _ = run("stair_in", m2)
    assert any("must be a number, 0 or more" in r.did for r in draft_of(now).replies) and line(now, what="Landing").quantity == pytest.approx(30.0)


def test_it_holds_when_the_room_becomes_one_with_the_next():
    """12.00 and 18.00 m2 with a line of ours between them, a stair printed in the first: 4.20 m2 of it. Then a person says that they are one space."""
    a = parted()
    a["unsure_texts"].append({"text": "STAIR", "box": [*d.at(0.9, 2.1), *d.at(1.1, 1.9)]})
    r = house(a)
    stair, joined = asked(r, "stair_in").place, asked(r, "joined").place
    now = an.work((r, r), said={stair: "some", joined: "one"}, m2={stair: 4.2})
    x = line(now, what="Bedroom + Study (one open space)")
    assert x.quantity == pytest.approx(30.0 - 4.2) and "stair_in" not in {q.id for q in now.open for s in q.spots if s.storey == F}
    assert line(now, what=li.TOTAL).quantity == pytest.approx(30.0 - 4.2 + 17.4)


@pytest.mark.parametrize("kind", ["stair_beside", "stair_more", "all_hole"])
def test_where_the_floors_do_not_line_up_every_ceiling_below_may_be_open(kind, monkeypatch):
    """As for a stair or a void (`Held.note_below`): not the ceilings under that room alone, as nobody knows which they are."""
    monkeypatch.setattr(pl, "shift_down", lambda *_: None)
    before, now = run(kind)[0], run(kind, 4.2)[0]
    asked_there = [d for d in now.both[0].doubts if d.storey == G and d.kind == "open_above" and not d.about]
    marks = [d.about for d in now.both[0].doubts if (d.kind, d.storey) == ("under_it", G)]
    assert marks == ([] if asked_there else [()])
    a, b = (line(w, li.CEILING, li.TOTAL, G) for w in (before, now))
    assert b.quantity == pytest.approx(a.quantity) and b.basis is Basis.ASSUMED


@pytest.mark.parametrize(("kind", "below", "size", "up"), [("stair_beside", "R1", "25.59 m2", beside), ("walked", "R3", "17.40 m2", lambda: east_as("stair", "Bathroom"))])
def test_a_ceiling_that_a_person_gave_below_may_be_open_too(kind, below, size, up):
    """A space downstairs is read as a stair, and a person says at gate 2 that it is all floor, with a ceiling. Of the room over it 4.20 m2 have no floor."""
    low, high = h.Reading(G, as_stair(d.ground(), below, ("Riser",)), d.doors(), 50, "P-1", stairs=()), h.Reading(F, up(), d.doors(), 50, "P-2", stairs=())
    space = next(x["space"] for x in nc.asked(h.hold([low, high])) if size in x["space"])
    r = [replace(low, floor_said=(fs.FloorAnswer(space, None, True, "2026-03-02T09:02:00+00:00"),)), high]
    place = asked(r, kind).place
    said = {asked(r, "joined").place: "yes"} if kind == "stair_beside" else {}
    held = an.work((r, r), said={place: "some", **said}, m2={place: 4.2}).both[0]
    given, = (i for i in held.model.floor_said if fs.has_ceiling(held, i))
    assert [x for x in held.doubts if x.kind == "open_above" and given in x.about]    # asked already, by the stair itself; and with no such question:
    held.doubts = [x for x in held.doubts if x.kind not in ("open_above", "under_it")]
    nf.under(held, r)
    assert given in {i for x in held.doubts if x.kind == "under_it" for i in x.about}


def test_m2_beside_a_choice_that_takes_none_change_nothing():
    """As the page of questions tries every choice at a place, with the m2 of the answers before."""
    assert cells(run("stair_in", 4.2, "none")[0]) == cells(run("stair_in", key="none")[0])


def test_an_answer_carries_its_m2_by_place_through_the_play_and_the_answers_file(tmp_path):
    pytest.importorskip("pymupdf")                             # `house.py` draws with it
    from proto.w1272.house import given
    r = house(word("STAIR"))
    place = asked(r, "stair_in").place
    row = {"question": "stair_in", "spots": {place: "some"}, "m2": {place: 4.2}}
    (file := tmp_path / "answers.json").write_text(json.dumps({"answers": [row]}), encoding="utf-8")
    a, = given(file)[0]
    first, (step,) = an.play((r, r), (), (), [a])
    assert a.spots == {place: "some"} and a.m2 == {place: 4.2} and line(step.work, what="Landing").quantity == pytest.approx(25.8)
    with pytest.raises(ValueError, match=re.escape("answer 1: m2 for a place it gives no answer at: stair_in|elsewhere")):
        an.play((r, r), (), (), [an.Answer("stair_in", {place: "some"}, m2={"stair_in|elsewhere": 4.2})])
    with pytest.raises(ValueError, match="takes no m2"):
        an.play((r, r), (), (), [an.Answer("stair_in", {place: "none"}, m2={place: 4.2})])


def test_a_saved_answer_whose_hole_is_known_by_now_is_told_not_needed_with_its_m2():
    """Saved when nothing was known; since then a look at a section gave the stair's outline."""
    seen = (eye.Hole("Landing", (4.0, 3.0), SHEET, (0.0, 0.0)),)
    place, r = asked(house(word("STAIR")), "stair_in").place, house(word("STAIR"), seen=seen)
    _, (step,) = an.play((r, r), (), (), [an.Answer("stair_in", {place: "some"}, m2={place: 4.2})])
    assert "not needed" in step.chosen[0] and line(step.work, what="Landing").quantity == pytest.approx(18.0)


# ---- the validator ---------------------------------------------------------------------------------------------------------------------------

def model(**more):
    held = h.hold(house(d.upper(), **(more or {"stairs": (STRAIGHT,)})))
    m = held.model
    m._closed.discard(F)
    room = next(r.id for r in m.rooms.values() if r.names == ("Landing",))
    q = m.ask("How much?", F, (room,)).id
    m.answer(q, "some")
    return m, FloorSaidIn(room, Value(23.1, Basis.SAID, q), Source("P-2", 1, "said by a person"))


@pytest.mark.parametrize("m2", [0.0, 23.1, 27.3])
def test_a_room_with_a_floor_of_its_own_holds_what_a_person_says_is_floor_and_its_ceiling_does_not_move(m2):
    m, x = model()
    was = qty.ceiling_area(m, x.room)
    assert m.say_floor(FloorSaidIn(x.room, Value(m2, Basis.SAID, x.floor.question), x.source)).accepted
    assert m.floor_said[x.room].floor == Value(m2, Basis.SAID, x.floor.question) and qty.floor_area(m, x.room).number == m2
    assert qty.ceiling_area(m, x.room) == was


MEASURED, EYE, GUESS, SAID = Basis.CALCULATED, Basis.BY_EYE, Basis.ASSUMED, Basis.SAID


@pytest.mark.parametrize(("outline", "hole", "said", "m2", "basis"), [
    (MEASURED, None, None, 30.0, MEASURED), (MEASURED, None, 4.2, 25.8, SAID),
    (MEASURED, "measured", None, 27.3, MEASURED), (MEASURED, "measured", 4.2, 23.1, SAID),
    (MEASURED, "by eye", None, 27.3, EYE), (MEASURED, "by eye", 4.2, 23.1, EYE),
    (MEASURED, "all", None, 0.0, EYE), (MEASURED, "all", 4.2, 25.8, SAID),               # there the m2 are about that hole: it takes nothing off
    (GUESS, None, None, 30.0, GUESS), (GUESS, None, 4.2, 25.8, GUESS),
    (GUESS, "measured", None, 27.3, GUESS), (GUESS, "measured", 4.2, 23.1, GUESS),
    (GUESS, "by eye", None, 27.3, GUESS), (GUESS, "by eye", 4.2, 23.1, GUESS),
    (GUESS, "all", None, 0.0, GUESS), (GUESS, "all", 4.2, 25.8, GUESS)])
def test_a_floor_is_no_surer_than_the_weakest_of_all_that_goes_into_it(outline, hole, said, m2, basis):
    """The outline, each hole that comes off, and the m2 said (`quantities._of`)."""
    m, x = model(**({"stairs": (STRAIGHT,)} if hole in ("measured", "by eye") else {"seen": (WHOLE,)} if hole else {"stairs": ()}))
    q = x.floor.question
    m._rooms[x.room] = replace(m._rooms[x.room], outline_basis=outline, outline_question=q if outline is GUESS else None)
    m._holes.update({i: replace(y, basis=MEASURED if hole == "measured" else EYE, question=q) for i, y in m.holes.items()})
    if said is not None:
        assert m.say_floor(FloorSaidIn(x.room, Value(m2, SAID, q), x.source)).accepted
    got = qty.floor_area(m, x.room)
    assert (got.number, got.basis) == (pytest.approx(m2, abs=1e-6), basis)


@pytest.mark.parametrize("bad", ["more than is free", "a ceiling", "twice"])
def test_the_validator_refuses_what_does_not_fit(bad):
    m, x = model()
    if bad == "twice":
        assert m.say_floor(x).accepted
    new = {"more than is free": FloorSaidIn(x.room, Value(27.4, Basis.SAID, x.floor.question), x.source),
           "a ceiling": FloorSaidIn(x.room, x.floor, x.source, True), "twice": x}[bad]
    before = m.snapshot() if hasattr(m, "snapshot") else dict(m.floor_said)
    got = m.say_floor(new)
    assert not got.accepted and got.rule == "floor-said" and (m.snapshot() if hasattr(m, "snapshot") else dict(m.floor_said)) == before


def test_nrm_holes_rule_is_the_one_the_list_goes_by():
    assert nrm.HOLES.words.startswith("NRM 2 3.2.1")
