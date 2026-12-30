"""The open space beside the steps comes off the floor once, assumed and asked, and an answer puts it back or takes it off (W1.420; architecture/design/stair-holes.md, the table).
The house is drawn in `joblist_house.py`. Upstairs: Landing 5.0 x 6.0 m = 30.0 m2, Bathroom 2.9 x 6.0 m from x = 5.1. Every size is invented."""
from __future__ import annotations

from dataclasses import replace

import joblist_house as d
import pytest

from bim.bimmodel import Basis, Source
from bim.draft import causes
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist.stair_holes import Piece, pieces
from bim.joblist.stairs import Seen

G, F = "Ground floor", "First floor"


def box(x, y, a, b):
    return (x, y), (x + a, y), (x + a, y + b), (x, y + b)


STAIR = Seen(box(0, 0, 0.9, 3.0), True, True)                      # 2.70 m2
HOLE = Piece("H1", box(0.9, 0, 1.5, 3.0), True, beside=True)       # 4.50 m2, beside it
ASKED = replace(HOLE, off=False, against="two looks at the plan do not agree on it")


def pair(holes, second=None, stairs=(STAIR,), upper=None, seen=()):
    def read(of):
        return (h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=()), h.Reading(F, upper or d.upper(), d.doors(), 50, "P-2", stairs=stairs, holes=of, seen=seen))
    return read(holes), read(holes if second is None else second)


def work(holes, said=None, **more):
    return an.work(pair(holes, **more), (), (), said)


def floor(w, what="Landing"):
    return next(x for x in w.lines if (x.storey, x.item, x.what) == (F, li.FLOOR, what))


def asked(w, kind="hole_beside"):
    return [s for q in w.open for s in q.spots if q.id == kind and s.storey == F]


def test_no_holes_handed_over_changes_nothing():
    a, b = pair(()), [tuple(replace(r, holes=()) for r in x) for x in pair((HOLE,))]
    assert an.work(a).lines == an.work(b).lines


def test_the_steps_and_the_hole_each_come_off_once_with_a_question_each():
    w = work((HOLE,))
    x = floor(w)
    assert x.quantity == pytest.approx(30.0 - 2.7 - 4.5)
    assert "less 2.70 m2 for the stair drawn in it" in x.how and "less 4.50 m2 for the open space drawn in it" in x.how
    (s,), (t,) = asked(w), asked(w, "stair_off")
    assert "4.50 m2 beside the steps" in s.text and "say lift" in s.text and "2.70 m2" in t.text and "is not in it" not in t.text and "question of its own" in t.text
    assert all(y.basis is Basis.ASSUMED and y.question in w.both[0].model.questions and y.under is None for y in w.both[0].model.holes.values()) and len(w.both[0].model.holes) == 2
    assert any(q.kind == "open_above" for q in w.both[0].doubts if q.storey == G)


@pytest.mark.parametrize(("hole", "key", "m2", "clear"), [
    (HOLE, "open", 22.8, True), (HOLE, "lift", 22.8, True), (HOLE, "floor", 27.3, True), (HOLE, "unknown", 22.8, False),
    (ASKED, "open", 22.8, True), (ASKED, "lift", 22.8, True), (ASKED, "floor", 27.3, True), (ASKED, "unknown", 27.3, False)])
def test_an_answer_puts_the_piece_back_or_takes_it_off_and_settles_it(hole, key, m2, clear):
    first = work((hole,))
    assert floor(first).quantity == pytest.approx(22.8 if hole.off else 27.3) and any(q.kind == "hole_beside" for q in floor(first).doubts)
    now = work((hole,), {asked(first)[0].place: key})
    x = floor(now)
    assert x.quantity == pytest.approx(m2) and not asked(now)
    assert all(q.settled for q in x.doubts if q.kind == "hole_beside") is clear and not any(q.kind == "stair_off" and q.settled for q in x.doubts)
    if key == "lift":
        assert "a lift stands here" in x.how


def test_two_holes_in_one_room_are_two_questions_and_an_answer_is_for_one():
    other = Piece("H2", box(3.5, 4.0, 1.0, 1.5), True)
    first = work((HOLE, other))
    assert floor(first).quantity == pytest.approx(30 - 2.7 - 4.5 - 1.5) and len(asked(first)) == 2
    place = next(s.place for s in asked(first) if "1.50 m2 here" in s.text)
    now = work((HOLE, other), {place: "floor"})
    assert floor(now).quantity == pytest.approx(22.8) and len(asked(now)) == 1 and "4.50" in asked(now)[0].text


def test_two_readings_that_number_the_pieces_otherwise_and_do_not_agree_ask_once_and_take_one_answer():
    a, b = (HOLE, Piece("H2", box(3.5, 4.0, 1.0, 1.5), True)), (Piece("H1", box(3.5, 4.0, 1.0, 1.52), True), replace(ASKED, id="H2"))
    first = work(a, second=b)
    spots = {s.place: s for s in asked(first)}
    assert len(spots) == 2
    no = work(a, {next(p for p, s in spots.items() if "4.50" in s.text): "floor", next(p for p, s in spots.items() if "1.50" in s.text): "open"}, second=b)
    assert floor(no).quantity == pytest.approx(30 - 2.7 - 1.5) and not any(q.kind == "differ" for q in floor(no).doubts)
    now = work(a, {p: "open" for p in spots}, second=b)
    assert [sum(x.outline and x.source.how.startswith("the open") for x in held.model.holes.values()) for held in now.both] == [2, 2]
    assert floor(now).quantity == pytest.approx(30 - 2.7 - 4.5 - 1.5) and not asked(now) and not any(q.kind == "differ" for q in floor(now).doubts)


@pytest.mark.parametrize(("hole", "more", "why"), [
    (Piece("H1", box(0.5, 0, 1.5, 3.0), True, beside=True), {}, "a part of it is off already"),
    (Piece("H1", box(-1.0, 4.0, 1.9, 1.5), True), {}, "could not be held")])
def test_a_piece_that_cannot_be_held_is_asked_about_and_only_floor_settles_it(hole, more, why):
    first = work((hole,), **more)
    (s,) = asked(first, "hole_stuck")
    assert why in s.text and floor(first).quantity == pytest.approx(27.3)
    for key, settled in (("floor", True), ("open", False), ("lift", False)):
        now = work((hole,), {s.place: key}, **more)
        assert floor(now).quantity == pytest.approx(27.3) and all(q.settled for q in floor(now).doubts if q.kind == "hole_stuck") is settled


def test_a_hole_read_by_eye_there_already_leaves_no_second_question(monkeypatch):
    monkeypatch.setattr(h.eye, "outline", lambda x, loop: HOLE.outline)
    seen = (eye.Hole("Landing", (1.5, 3.0), Source("S-1", 1, "read by eye: drawn by the test"), (0.9, 0.0)),)
    w = work((HOLE,), seen=seen)
    assert floor(w).quantity == pytest.approx(22.8) and not asked(w) and not asked(w, "hole_stuck")
    assert "question of its own" not in asked(w, "stair_off")[0].text and "is not in it" in asked(w, "stair_off")[0].text


@pytest.mark.parametrize(("said", "off"), [({}, 4.5), ({"hole_beside|First floor|piece H1": "floor"}, 0.0)])
def test_a_piece_first_asked_about_after_an_answer_has_its_name_and_takes_its_own_answer(monkeypatch, said, off):
    """A hole read by eye covers it, until an answer to another piece has the house held again and that hole is found elsewhere."""
    calls = []

    def outline(x, loop):
        calls.append(x)
        return HOLE.outline if len(calls) <= 2 else box(3.0, 4.0, 1.5, 1.0)
    monkeypatch.setattr(h.eye, "outline", outline)
    seen = (eye.Hole("Landing", (1.5, 3.0), Source("S-1", 1, "read by eye: drawn by the test"), (0.9, 0.0)),)
    w = work((HOLE, Piece("H2", box(3.5, 2.0, 1.0, 1.5), True)), {"hole_beside|First floor|piece H2": "floor", **said}, seen=seen)
    assert len(calls) == 4 and len(asked(w)) == (not said) and floor(w).quantity == pytest.approx(30 - 2.7 - 1.5 - off)


@pytest.mark.parametrize("hole", [HOLE, ASKED])
def test_the_voids_own_question_about_that_piece_goes(hole):
    def upper(x, y):
        u = d.upper()
        u["unsure_texts"] = [{"text": "Void", "box": [*d.at(x - 0.05, y + 0.1), *d.at(x + 0.05, y)]}]
        u["voids"] = [{"space": "RG1", "what": "the word void is printed in it", "at": d.at(x, y)}]
        return u
    assert not any(q.kind == "void_in" for q in work((hole,), upper=upper(1.5, 1.5)).both[0].doubts)
    assert any(q.kind == "void_in" for q in work((hole,), upper=upper(4.0, 5.0)).both[0].doubts) and any(q.kind == "void_in" for q in work((), upper=upper(1.5, 1.5)).both[0].doubts)


def test_a_void_does_not_hide_that_no_stair_was_found():
    def kinds(holes):
        return [q.kind for q in work(holes, stairs=()).both[0].doubts if q.storey == F and "stair" in q.kind]
    assert kinds((HOLE,)) == kinds(()) != []


def test_where_the_stair_is_not_sure_the_hole_comes_off_alone():
    w = work((HOLE,), stairs=(replace(STAIR, sure=False),))
    assert floor(w).quantity == pytest.approx(25.5) and len(asked(w)) == len(asked(w, "stair_in")) == 1


@pytest.mark.parametrize(("stair", "off"), [
    (box(1.0, 1.0, 0.9, 3.0), 2.7 + 0.6), (box(1.0, 1.0, 0.3, 1.0), 0.0)])       # in the middle of the room, 0.6 m2 beside the steps: with 2.7 m2 of steps it is one opening; with 0.3 m2 all stays
def test_the_steps_and_the_hole_are_one_opening_for_the_rule_on_small_holes(stair, off):
    x1 = stair[1][0]
    w = work((Piece("H1", box(x1, 1.0, 0.6, 1.0), True, beside=True),), stairs=(Seen(stair, True, True),))
    assert floor(w).quantity == pytest.approx(30.0 - off)


def test_two_small_stairs_that_touch_are_judged_as_before():
    two = (Seen(box(1.0, 1.0, 0.9, 1.0), True, True), Seen(box(1.9, 1.0, 0.9, 1.0), True, True))
    assert floor(work((), stairs=two)).quantity == pytest.approx(30.0)


def test_a_piece_that_is_all_the_landing_has_leaves_the_question_and_no_silent_line():
    w = work((Piece("H1", box(0, 0, 5.0, 6.0), True),), stairs=())
    assert not any((x.storey, x.item, x.what) == (F, li.FLOOR, "Landing") for x in w.lines) and any(q.kind == "all_hole" for q in w.both[0].doubts) and asked(w)


def test_a_saved_file_becomes_what_the_list_reads():
    assert pieces([{"id": "H1", "outline": [list(p) for p in HOLE.outline], "off": True, "against": "", "beside": True, "room": "R1", "m2": 4.5, "why": [], "said": {}}]) == (HOLE,)


def test_the_draft_says_the_piece_on_its_line():
    q = next(q for q in work((HOLE,)).both[0].doubts if q.kind == "hole_beside")
    assert "4.50 m2" in causes.short(q)


def test_the_standards_rule_is_the_one_that_knows_one_square_metre():
    held = work((HOLE,)).both[0]
    r = next(x for x in held.model.rooms.values() if x.names == ("Landing",))
    assert nrm.HOLES.stays(r, [box(1, 1, 1.0, 0.9)]) and not nrm.HOLES.stays(r, [box(1, 1, 1.0, 0.9), box(2, 1, 0.5, 0.9)])
