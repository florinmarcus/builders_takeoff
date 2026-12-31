"""To "is there a door?" a person says yes, and the door is counted (W1.507; design: architecture/design/questions.md, "A door is there").
The house is drawn in `joblist_house.py`, every value invented: a door is drawn 0.65 m in front of an opening held in the wall P."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

import pytest

from bim.bimmodel import Basis
from bim.draft import takeoff as dr
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from tests import joblist_house as d
from tests.test_joblist_answers import place_of, run
from tests.test_joblist_windows import found, loose
from tests.test_lone_doors import IN_WALL, alone, with_alone

WAY = {**IN_WALL, "kind": "opening", "leaf": "not said", "leaf_w": None}
OTHERS = (d.door(2, "P", (5.05, 4.0)), d.door(3, "P", (5.05, 5.4)))                 # two more doors of the floor, each a line of its own words
CASES = {"door_before_way": (WAY, "yes", "no"), "door_in_front": (IN_WALL, "second", "same")}
AT = (4.4, 1.0)


def front(x=4.4, i="S1", y=1.0, **more):
    """A door drawn in front of the opening D1, its shut leaf along the wall P."""
    return alone(held=None, i=i, at=(x, y), shut=[[x, y - 0.4], [x, y + 0.4]], **{"faces": {"id": "D1", "far_m": round(5.05 - x, 2)}, **more})


def house(kind, *doors):
    return with_alone(*(doors or (front(),)), inside=(CASES[kind][0], *OTHERS))


def draft_of(w):
    return dr.draft(w.lines, needs.not_measured(w.lines, w.both[0].model.storeys) + needs.left_out(w.both[0]), w.both[0].doubts)


def doors(w):
    return sum(x.quantity for x in w.lines if x.item == li.INSIDE_DOOR)


def sums(w):
    """Each number of the list; a door in question has a line of its own beside those like it."""
    out = Counter()
    for x in w.lines:
        out[x.key[:3]] += round(x.quantity, 6)
    return out


def cells(w):
    x = draft_of(w)
    return [(y.ref, y.line.item, y.line.what, round(y.line.quantity, 6), y.state, y.how, y.words) for y in x.lines], [vars(y) for y in x.not_measured], x.causes, x.replies


@pytest.mark.parametrize("kind", CASES)
def test_yes_adds_one_door_by_your_answer_and_no_other_number_moves(kind):
    was = run(house(kind))
    now = run(house(kind), said={place_of(was, kind): CASES[kind][1]})
    one, = now.both[0].model.lone_doors.values()
    assert one.middle == AT and one.width.number == 0.8 and one.width.basis is Basis.ASSUMED
    assert doors(now) == doors(was) + 1
    new, = (y for y in draft_of(now).lines if one.id in y.line.elements and y.line.item == li.INSIDE_DOOR)
    assert new.line.quantity == 1 and new.state == "By your answer"
    a, b = (sums(w) for w in (was, now))
    assert {k: v for k, v in b.items() if k != new.line.key[:3]} == a


@pytest.mark.parametrize("kind", CASES)
def test_the_question_is_settled_leaves_the_other_doors_and_is_not_asked_again(kind):
    was = run(house(kind))
    place = place_of(was, kind)
    now = run(house(kind), said={place: CASES[kind][1]})
    one, = now.both[0].model.lone_doors
    on = [x for x in now.lines if x.item == li.INSIDE_DOOR and one not in x.elements]
    assert all(any(y.kind == kind for y in x.doubts) for x in was.lines if x.item == li.INSIDE_DOOR) and on            # before: on every door of the floor
    assert not [y for x in on for y in x.doubts if y.asks == kind]
    assert not [s for q in now.open for s in q.spots if s.place == place or q.id in ("lone_door", "inside_door_lost")]
    spot, = (s for q in now.questions for s in q.spots if s.place == place)
    assert spot.settled


@pytest.mark.parametrize("kind", CASES)
def test_the_draft_says_what_we_did_and_that_the_width_is_off_the_drawing(kind):
    was = run(house(kind))
    now = run(house(kind), said={place_of(was, kind): CASES[kind][1]})
    reply, = (r for r in draft_of(now).replies if r.did == qs.THEN[qs.ADDS])
    assert len(reply.refs) == 1
    one, = now.both[0].model.lone_doors
    line, = (x for x in now.lines if one in x.elements)
    assert "lone_wide" in {y.kind for y in line.doubts} and "no wall held" in line.what


@pytest.mark.parametrize("kind", CASES)
@pytest.mark.parametrize("has_it", [(True, True), (True, False), (False, True)])
def test_it_is_counted_once_whichever_reading_asks(kind, has_it):
    both = [house(kind) if x else with_alone(inside=(CASES[kind][0], *OTHERS)) for x in has_it]
    was = run(*both)
    place, = {x.place for y in was.both for x in y.doubts if x.kind == kind}
    now = run(*both, said={place: CASES[kind][1]})
    assert [len(y.model.lone_doors) for y in now.both] == [1, 1] and doors(now) == doors(was) + 1
    assert not [x for q in now.open for x in q.spots if "second reading" in x.text and "door" in x.text]


@pytest.mark.parametrize("kind", CASES)
def test_the_other_answers_do_as_before(kind):
    was = run(house(kind))
    place = place_of(was, kind)
    for key in (CASES[kind][2], qs.UNKNOWN):
        now = run(house(kind), said={place: key})
        assert not now.both[0].model.lone_doors and doors(now) == doors(was)
    assert cells(run(house(kind), said={})) == cells(was)


@pytest.mark.parametrize("kind", CASES)
@pytest.mark.parametrize(("x", "why"), [(4.9, "A wall we hold runs along it"), (4.79, "within 0.3 m")])
def test_one_that_the_bim_model_refuses_is_said_and_stays_in_doubt(kind, x, why):
    """0.10 m clear of the wall's face it is the wall's own door; 0.26 m from the middle of the opening it may be the opening's."""
    r = house(kind, front(x))
    was = run(r)
    place = place_of(was, kind)
    now = run(r, said={place: CASES[kind][1]})
    assert not now.both[0].model.lone_doors and doors(now) == doors(was)
    reply, = (y for y in draft_of(now).replies if why in y.did)
    assert "not counted" in reply.did and not [s for q in now.open for s in q.spots if s.place == place]
    assert {y.state for y in draft_of(now).lines if y.line.item == li.INSIDE_DOOR} == {"In doubt"}


@pytest.mark.parametrize("kind", CASES)
def test_two_doors_in_front_of_one_opening_are_two_questions(kind):
    """One on each side of the wall: a yes is for one of them."""
    r = house(kind, front(), front(5.7, "S2"))
    was = run(r)
    places = [s.place for q in was.open if q.id == kind for s in q.spots]
    assert len(places) == 2
    for n in (1, 2):
        now = run(r, said=dict.fromkeys(places[:n], CASES[kind][1]))
        assert doors(now) == doors(was) + n and len([s for q in now.open if q.id == kind for s in q.spots]) == 2 - n


@pytest.mark.parametrize("kind", CASES)
def test_its_printed_tag_is_not_asked_about_beside_it(kind):
    """The openings' step found no opening by the tag D9: it is this door's. Once the door is counted, nothing says that D9 is not."""
    r = [replace(x, openings=found(loose=[loose("D9", 4.4)])) for x in house(kind, front(mark="D9"))]
    was = run(r)
    now = run(r, said={place_of(was, kind): CASES[kind][1]})
    assert doors(now) == doors(was) + 1
    assert [x for x in was.both[0].doubts if x.kind == "opening_lost"] and not [x for x in now.both[0].doubts if x.kind == "opening_lost"]
    alone_ = h.hold(r, rooms_said=now.both[0].rooms_said)      # and one reading by itself, before the two are compared
    assert alone_.model.lone_doors and not [x for x in alone_.doubts if x.kind == "opening_lost"]
