"""On which lines a doubt stands (W1.540; architecture/design/questions.md, "On which lines a doubt stands"). Houses drawn by code, invented values."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist.doubts import KINDS, Doubt, told
from tests import joblist_house as d
from tests.test_joblist_answers import G, asked, get, read, run
from tests.test_joblist_doubts import OPEN, SEEN, F, one, stair_upstairs

DOOR, SECOND = d.door(1, "P", (5.05, 3.0)), d.door(2, "U", (2.05, 5.0), 0.7)
GARAGE, UTILITY = "Garage", "Utility"


def held(*more):
    """The ground floor with two inside doors and a height for its walls, and the doubts a case adds."""
    got = one(doors=d.doors(DOOR, SECOND))
    got.doubts += more
    return got


def doubt(kind, about, settled=False, said=None):
    x = Doubt(kind, G, f"{kind}?", tuple(about), place=f"{kind}|{G}|x")
    return told(x, said or "No", settled, "We do so.") if settled or said else x


def on(got, x):
    """The lines and totals of the floor that the doubt stands on by itself: a total is not named for a line under it."""
    return {(y.item, y.what) for y in li.lines(got) if y.storey == G and x in (y.own if y.what == li.TOTAL else y.doubts)}


def room(got, name):
    return next(i for i, r in got.model.rooms.items() if name in r.names)


def items(found):
    return {i for i, _ in found}


@pytest.mark.parametrize("kind", ["inside_door_lost", "outside_door_lost", "opening_lost", "window_lost", "door_lost", "space", "door_out"])
def test_a_settled_answer_about_one_place_stands_on_no_line_of_another(kind):
    """The first of P-015: a yes about one opening stood beside all the doors of the floor."""
    got = held()
    got.doubts.append(x := doubt(kind, [room(got, GARAGE)], settled=True))
    assert on(got, x) == ({(i, GARAGE) for i in (li.FLOOR, li.CEILING, li.PERIMETER)} if kind == "space" else set() if kind == "window_lost" else {(li.PERIMETER, GARAGE)})     # no wall area is there for a window
    assert all(y.basis is not Basis.SAID for y in li.lines(got) if y.item in (*li.DOORS, *li.WALLS))


def test_a_settled_answer_that_no_line_holds_is_on_none():
    got = held()
    got.doubts.append(x := doubt("door_in_front", [room(got, GARAGE)], settled=True))
    assert on(got, x) == set()


def test_an_open_doubt_that_no_line_holds_stands_where_it_did():
    got = held()
    got.doubts.append(x := doubt("lone_wide", [room(got, GARAGE)]))
    assert items(on(got, x)) == {li.INSIDE_DOOR}


@pytest.mark.parametrize(("kind", "on_net"), [("inside_door_lost", True), ("door_lost", True), ("lift_door", True), ("outside_door_lost", False)])
def test_a_lost_door_keeps_the_net_area_in_doubt_and_never_the_gross_one(kind, on_net):
    """The inside walls 2.4 m high. The door may still be in their net area, and the gross one has its openings in. An outside door is in no inside wall; a lift's is in one, and is not counted."""
    got = one(doors=d.doors(DOOR, SECOND), seen=(eye.Height(2.4, SEEN),))
    got.doubts.append(x := doubt(kind, [room(got, GARAGE)]))
    areas = {(y.item, y.what) for y in li.lines(got) if y.item in li.AREAS}
    assert {i for i, _ in areas} == {li.WALL_GROSS, li.WALL_NET}
    assert on(got, x) & areas == ({y for y in areas if y[0] == li.WALL_NET} if on_net else set())
    assert {w for i, w in on(got, x) if i == li.PERIMETER} == {GARAGE} and (li.INSIDE_DOOR in items(on(got, x))) is (on_net and kind != "lift_door")


@pytest.mark.parametrize("kind", ["size_inside", "open_end", "roof_behind"])
def test_an_open_doubt_about_one_thing_leaves_the_lines_of_the_others(kind):
    got = held()
    wall = next(i for i, w in got.model.walls.items() if w.external == (kind == "roof_behind"))
    got.doubts.append(x := doubt(kind, [wall]))
    for y in (y for y in li.lines(got) if y.storey == G and y.what != li.TOTAL):
        assert (x in y.doubts) == (wall in y.elements and y.item in (*KINDS[kind].changes, *KINDS[kind].named_on)), (y.item, y.what)


def test_a_line_between_two_spaces_that_names_a_wall_alone_keeps_the_totals_in_doubt():
    """No floor line holds the wall, and where one floor stops is a guess."""
    got = held()
    wall = next(i for i, w in got.model.walls.items() if not w.external)
    got.doubts.append(x := doubt("joined", [wall]))
    assert {(li.FLOOR, li.TOTAL), (li.CEILING, li.TOTAL)} <= on(got, x)


def test_a_doubt_that_names_nothing_stands_on_all_of_its_floor():
    got = held()
    got.doubts.append(x := doubt("door_lost", []))
    assert {li.INSIDE_DOOR, li.DOORWAY, li.PERIMETER} <= items(on(got, x)) and len([y for y in on(got, x) if y[0] == li.INSIDE_DOOR]) == 2


def test_a_wall_that_may_be_none_keeps_the_totals_of_the_rooms_in_doubt():
    got = held()
    wall = next(i for i, w in got.model.walls.items() if not w.external)
    got.doubts.append(x := doubt("not_new", [wall]))
    assert {(li.FLOOR, li.TOTAL), (li.CEILING, li.TOTAL)} <= on(got, x)


def test_a_question_we_have_no_words_for_stands_as_before():
    got = held()
    got.doubts.append(x := doubt("reader", [room(got, GARAGE)]))
    assert {li.FLOOR, li.INSIDE_WALL, li.DOORWAY} <= items(on(got, x))


END = "the wall's end that stands open: where does it go"


def test_an_open_end_whose_wall_is_not_found_again_keeps_every_wall_in_doubt_and_is_asked_as_before():
    """Only the room beside it is named. Any wall may be the one."""
    for about, kind in (("P", "open_end"), ("RG3", "end_lost")):
        a = d.ground()
        a["questions"] = asked(END, about)
        w = run(read(a))
        q, = (q for q in w.open if q.id == "open_end")
        x, = (x for x in w.both[0].doubts if x.asks == "open_end")
        assert x.kind == kind and "just stops" in q.text
        reached = [y for y in w.lines if x in y.doubts and y.item == li.INSIDE_WALL]
        assert len(reached) == (1 if kind == "open_end" else len([y for y in w.lines if y.item == li.INSIDE_WALL]))


def test_with_no_answer_and_no_doubt_the_lines_are_as_they_were():
    """By hand, off the drawn house. Nobody drew its ceilings flat, so those alone are a question."""
    clear, guess = Basis.CALCULATED, Basis.ASSUMED
    rooms = {OPEN: (25.59, 22.0), UTILITY: (4.0, 8.0), GARAGE: (17.4, 17.8), li.TOTAL: (46.99, 47.8)}
    want = {(li.INSIDE_WALL, "60 to 120 mm thick"): (10.1, clear), (li.OUTSIDE_WALL, "all"): (29.2, clear), (li.ROUND, "all"): (30.4, clear)}
    for name, (m2, m) in rooms.items():
        want |= {(li.FLOOR, name): (m2, clear), (li.CEILING, name): (m2, guess), (li.PERIMETER, name): (m, clear)}
    assert {(x.item, x.what): (round(x.quantity, 2), x.basis) for x in li.lines(one())} == want


def test_an_open_ceiling_keeps_the_total_in_doubt_and_no_other_ceiling_and_says_which_room_it_is_of():
    """The second of P-015: 65 m2 of good ceiling stood beside one open one. The stair hall above is open over the kitchen and the utility."""
    flat = (eye.Ceiling((GARAGE,), "flat", SEEN),)
    pair = [[h.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=flat), h.Reading(F, stair_upstairs(True), d.doors(), 50, "P-1")] for _ in range(2)]
    was = an.work(pair)
    spots = [s for q in was.open if q.id == "all_open" for s in q.spots]
    now = an.work(pair, (), (), {s.place: "yes" for s in spots})
    good, total = (get(now.lines, G, li.CEILING, what) for what in (GARAGE, li.TOTAL))
    assert len(spots) == 2 and good.basis is Basis.BY_EYE and not any(x.kind == "all_open" for x in good.doubts) and not total.clear
    assert all(f"of the ceiling of {name} you said: yes, there is some" in total.how for name in (UTILITY, OPEN))


def test_an_answer_that_stands_on_no_line_is_on_the_sheet_of_your_answers():
    from tests.test_answers_change_the_draft import draft_of
    one_, two = d.door(1, "P", (5.05, 1.0)), d.door(2, "P", (5.05, 4.5))
    a, b = read(doors=d.doors(one_)), read(doors=d.doors(one_, two))
    lost, = (s for q in run(a, b).open for s in q.spots if q.id == "inside_door_lost")
    got = draft_of(run(a, b, {lost.place: "no"}))
    reply, = got.replies
    doors = [x for x in got.lines if x.line.item == li.INSIDE_DOOR]
    assert reply.said and doors and all(x.state != "By your answer" and reply.name not in " ".join(x.words) for x in doors)
