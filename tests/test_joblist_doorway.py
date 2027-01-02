"""The floor in the doorways (design: architecture/design/measuring.md, "The floor in a doorway"). Every house is drawn in code; each sum is by hand: the
width of the hole by the thickness of its wall. In `joblist_house.py` the inside walls are 0.1 m thick."""
from __future__ import annotations

import random

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist.doubts import KINDS
from tests import joblist_house as d
from tests.test_joblist_answers import random_house, read, run
from tests.test_joblist_doubts import NO_WIDTH, G, one

STRIP = li.DOORWAY
OUT = {"wall": "S", "at": [6.5, -0.15], "hole": [1.0, 2.1], "mark": "D9"}
WAY = d.door(4, "P", (5.05, 5.0), 1.0, kind="opening", leaf="not said", leaf_w=None, leaf_h=None, mark=None)


def strips(lines, st=G):
    return [x for x in lines if (x.storey, x.item) == (st, STRIP)]


def spots(w, kind=None):
    return [s.place for q in w.open for s in q.spots if kind in (None, q.id)]


def test_each_inside_door_adds_its_hole_by_its_wall_on_one_line_a_storey():
    held = one(doors=d.doors(d.door(1, "P", (5.05, 1.0)), d.door(3, "U", (2.05, 5.0), 0.8), WAY, outside=[OUT]))
    x, = strips(li.lines(held))
    assert (x.what, x.unit, x.quantity) == ("all", "m2", pytest.approx(0.9 * 0.1 + 0.8 * 0.1)) and x.clear               # 0.17; not the open way, not the outside door
    assert x.how.startswith("2 inside doors") and "in no room's floor and in no total" in x.how and nrm.section(x) is None
    assert {held.model.openings[i].mark for i in x.elements if i in held.model.openings} == {"D1", "D3"} and len([i for i in x.elements if i in held.model.walls]) == 2


def test_it_is_in_no_floor_and_no_total():
    doors = d.doors(d.door(1, "P", (5.05, 1.0)))
    with_, without = (li.lines(one(doors=x)) for x in (doors, d.doors()))
    assert strips(without) == [] and [x.quantity for x in with_ if x.item == li.FLOOR] == [x.quantity for x in without if x.item == li.FLOOR]
    assert not any(x.storey == li.HOUSE and x.item == STRIP for x in with_)


def test_a_thick_wall_gives_a_deep_doorway_and_its_question_reaches_it():
    a = d.ground()
    a["walls"]["P"] = {**d.wall(((4.3, 0), (4.3, 6)), ((5.1, 0), (5.1, 6))), "id": "P"}
    a["rooms"]["R1"]["loops"][0][1]["from"], a["rooms"]["R1"]["loops"][0][0]["to"] = [4.3, 0], [4.3, 0]
    a["rooms"]["R1"]["loops"][0][2]["from"], a["rooms"]["R1"]["loops"][0][1]["to"] = [4.3, 6.0], [4.3, 6.0]
    a["rooms"]["R1"]["outline_m2"] = 25.59 - 0.7 * 6.0
    x, = strips(li.lines(one(a, d.doors(d.door(1, "P", (4.7, 3.0)), d.door(3, "U", (2.05, 5.0), 0.8)))))
    assert x.quantity == pytest.approx(0.9 * 0.8 + 0.8 * 0.1) and not x.clear and any("Is it a wall?" in q for q in x.questions)


def test_a_door_with_no_width_is_left_out_said_and_asked_about_once_at_the_door():
    r = read(d.ground(), d.doors(NO_WIDTH, d.door(3, "U", (2.05, 5.0), 0.8)))
    w = run(r)
    x, = strips(w.lines)
    assert x.quantity == pytest.approx(0.08) and "1 more with no known width is not in it" in x.how and not x.clear
    assert len(spots(w, "no_width")) == 1 and not any("doorway" in s.lower() for s in spots(w))


def test_with_no_width_at_all_there_is_no_line_and_the_list_says_so():
    held = one(doors=d.doors(NO_WIDTH))
    assert strips(li.lines(held)) == [] and [(x.storey, x.why) for x in needs.left_out(held) if x.name == STRIP] == [(G, "The width of no door on this storey was read.")]
    assert not any(x.name == STRIP for x in needs.left_out(one()))                     # no door, no doorway


def test_a_doubt_on_a_door_reaches_it_and_one_on_an_outside_door_does_not():
    ok = d.door(1, "P", (5.05, 1.0))
    assert not strips(li.lines(one(doors=d.doors(ok, d.door(3, "U", (2.05, 5.0), 0.8, doubts=["two tags stand by it"])))))[0].clear
    x, = strips(li.lines(one(doors=d.doors(ok, outside=[{**OUT, "doubts": ["two tags stand by it"]}]))))
    assert x.clear and x.basis is Basis.CALCULATED
    x, = strips(li.lines(one(doors=d.doors(ok, loose=[{"mark": "D8", "at": [2.05, 5.0], "hole": [0.8, 2.1]}]))))
    assert not x.clear and x.quantity == pytest.approx(0.09)                           # more may be there


def test_a_door_the_answer_drops_takes_its_floor_with_it():
    a = d.doors(d.door(1, "P", (5.05, 1.0)), d.door(3, "U", (2.05, 5.0), 0.8, doubts=["two tags stand by it"]))
    w = run(read(d.ground(), a))
    place, = spots(w, "door")
    assert strips(w.lines)[0].quantity == pytest.approx(0.17)
    assert strips(run(read(d.ground(), a), said={place: "no"}).lines)[0].quantity == pytest.approx(0.09)
    x, = strips(run(read(d.ground(), a), said={place: "yes"}).lines)
    assert x.quantity == pytest.approx(0.17) and x.basis is Basis.SAID


# ---- two readings -------------------------------------------------------------------------------------------

def two(a, b, ga=None, gb=None, said=None):
    return run(read(ga or d.ground(), a), read(gb or d.ground(), b), said)


def test_a_door_one_reading_lacks_or_has_wider_is_asked_about_as_a_door_and_not_again():
    p, u = d.door(1, "P", (5.05, 1.0)), d.door(3, "U", (2.05, 5.0), 0.8)
    for a, b in ((d.doors(p, u), d.doors(p)), (d.doors(p), d.doors(p, u)), (d.doors(p, u), d.doors(p, d.door(3, "U", (2.05, 5.0), 1.0))), (d.doors(), d.doors(p))):
        w = two(a, b)
        assert not any(STRIP in s for s in spots(w))
        assert all(not x.clear for x in strips(w.lines)) and len([s for s in spots(w) if s.startswith(("door|", "inside_door_lost"))]) == 1


def test_a_door_question_answered_is_not_asked_again_as_a_difference_of_its_floor():
    a, b = d.doors(d.door(1, "P", (5.05, 1.0)), d.door(3, "U", (2.05, 5.0), 0.8)), d.doors(d.door(1, "P", (5.05, 1.0)))
    place, = [s for s in spots(two(a, b)) if s.startswith("door|")]
    w = two(a, b, said={place: "yes"})
    assert not any(STRIP in s for s in spots(w)) and strips(w.lines)[0].basis is Basis.SAID


THREE = tuple(d.door(n, "P", (5.05, y)) for n, y in ((1, 1.0), (2, 3.0), (3, 5.0)))
ITS_OWN = f"differ|{G}|{STRIP}, all"


def thicker():
    """The parting wall read 0.12 m thick, 10 mm more on each side."""
    a = d.ground()
    a["walls"]["P"] = {**d.wall(((4.99, 0), (4.99, 6)), ((5.11, 0), (5.11, 6))), "id": "P"}
    for loops, x in ((a["rooms"]["R1"]["loops"], 4.99), (a["rooms"]["R3"]["loops"], 5.11)):
        for e in (e for of in loops for e in of):
            for k in ("from", "to"):
                e[k][0] = x if e[k][0] in (5.0, 5.1) else e[k][0]
    return a


def test_the_same_doors_in_a_wall_read_thicker_are_a_difference_of_their_own():
    w = two(d.doors(*THREE), d.doors(*THREE), gb=thicker())                             # 3 x 0.9 x 0.02 = 0.054 m2 more
    x, = strips(w.lines)
    assert next(q for q in w.open if q.id == "differ").ranks[0] > 0
    assert [s for s in spots(w) if STRIP in s] == [ITS_OWN] and not x.clear and x.how.endswith("the second reading gave 0.32 m2")
    assert strips(two(d.doors(*THREE), d.doors(*THREE), gb=thicker(), said={ITS_OWN: "second"}).lines)[0].quantity == pytest.approx(3 * 0.9 * 0.12)


def test_a_doubt_on_one_door_answered_does_not_hide_that_the_wall_is_read_thicker():
    a = d.doors({**THREE[0], "doubts": ["two tags stand by it"]}, *THREE[1:])
    place, = spots(two(a, a, gb=thicker()), "door")
    w = two(a, a, gb=thicker(), said={place: "yes"})
    assert ITS_OWN in spots(w) and not strips(w.lines)[0].clear
    w = two(a, a, gb=thicker(), said={place: "yes", ITS_OWN: "first"})
    assert ITS_OWN not in spots(w) and strips(w.lines)[0].clear


def test_a_door_one_reading_lacks_does_not_hide_that_the_wall_of_the_others_is_read_thicker():
    """Four doors against three: the fourth is asked about as a door. The second number is the first's doors in the second's walls, so no door goes unsaid."""
    lone = d.door(4, "U", (2.05, 5.0), 0.8)
    a, b = d.doors(*THREE, lone), d.doors(*THREE)
    place, = spots(two(a, b, gb=thicker()), "door")
    w = two(a, b, gb=thicker(), said={place: "yes"})
    x, = strips(w.lines)
    assert ITS_OWN in spots(w) and not x.clear and "the second reading gave 0.40 m2, with the doors that differ as the first has them" in x.how      # 3 x 0.9 x 0.12 + 0.8 x 0.1
    x, = strips(two(a, b, gb=thicker(), said={place: "yes", ITS_OWN: "second"}).lines)
    assert x.quantity == pytest.approx(3 * 0.9 * 0.12 + 0.8 * 0.1) and x.clear


@pytest.mark.parametrize("other", [{"mark": "X"}, {"leaf_w": [1.026, "schedule"], "hole_w": [1.1, "schedule"]}])
def test_a_question_on_every_door_explains_its_own_cause_and_not_the_walls_thickness(other):
    """Another tag, or another width, on each door: with the walls alike the doors explain it all; with one read thicker, they do not."""
    b = d.doors(*({**x, **other} for x in THREE))
    was = two(d.doors(*THREE), b, gb=thicker())
    w = two(d.doors(*THREE), b, gb=thicker(), said=dict.fromkeys(spots(was, "door"), "yes"))
    assert len(spots(was, "door")) == 3 and ITS_OWN in spots(w) and not strips(w.lines)[0].clear
    alike = two(d.doors(*THREE), b)
    assert ITS_OWN not in spots(alike) and not strips(alike.lines)[0].clear


def test_a_hole_read_wider_that_no_door_is_asked_about_for_is_asked_about_here():
    b = d.doors(*({**x, "hole_w": [1.2, "schedule"]} for x in THREE))                    # the leaf is the same, so each door is
    w = two(d.doors(*THREE), b)
    assert spots(w, "door") == [] and ITS_OWN in spots(w)


def test_a_line_the_second_reading_has_no_width_for_is_never_clear():
    b = {**d.door(1, "P", (5.05, 1.0)), "hole_w": None}                                  # its leaf is read, so the doors themselves are alike
    w = two(d.doors(THREE[0]), d.doors(b))
    assert spots(w, "door") == [] and ITS_OWN in spots(w) and not strips(w.lines)[0].clear
    w = two(d.doors(*THREE), d.doors(b, *THREE[1:]))                                    # with a line there, it carries the door's own question
    assert ITS_OWN not in spots(w) and not strips(w.lines)[0].clear


def test_a_door_the_second_reading_has_in_an_inside_wall_and_the_first_in_an_outside_one():
    inside = d.ground()
    inside["walls"]["S"]["external"] = False
    a, b = d.doors(THREE[0], d.door(5, "S", (6.5, -0.15))), d.doors(THREE[0], d.door(5, "S", (6.5, -0.15)))
    w = two(a, b, gb=inside)
    assert len(w.both[1].model.openings) == 2 and ITS_OWN in spots(w) and not strips(w.lines)[0].clear


def test_the_strip_moves_no_question_up_the_order_and_is_counted_where_it_is_all_there_is():
    a = d.doors(d.door(1, "P", (5.05, 1.0)), d.door(3, "U", (2.05, 5.0), 0.8, doubts=["two tags stand by it"]))
    q, = (q for q in run(read(d.ground(), a)).open if q.id == "door")
    assert len(q.spots[0].moves) == q.ranks[0] + 1 == 5                                # its count, the skirting of two rooms and of all; and the strip


def test_what_a_look_at_the_plan_says_of_a_door_reaches_its_floor():
    seen = [an.Seen(G, "Is this door the right one?", (li.INSIDE_DOOR,), ("D1",))]
    r = read(d.ground(), d.doors(d.door(1, "P", (5.05, 1.0))))
    assert not strips(an.work((r, r), (), seen).lines)[0].clear


@pytest.mark.parametrize("seed", range(12))
def test_on_a_random_house_it_is_every_door_held_and_says_why_it_is_in_doubt(seed):
    w = an.work(*random_house(random.Random(seed)))
    m = w.both[0].model
    for st in m.storeys:
        doors = [o for o in m.openings.values() if o.storey == st and o.kind == "door" and not m.walls[o.wall].external and o.width.number]
        want = sum(o.width.number * m.walls[o.wall].thickness for o in doors)
        assert [x.quantity for x in strips(w.lines, st)] == ([pytest.approx(want)] if doors else [])
    assert all(x.clear or x.questions or x.waits or x.basis is Basis.BY_EYE for x in w.lines if x.item == STRIP)


def test_no_kind_that_only_a_room_or_an_outside_wall_has_doubts_it():
    assert {k for k, v in KINDS.items() if STRIP in (*v.changes, *v.adds)} == {
        "door", "schedule", "no_width", "not_new", "nearly", "reader", "differ", "second", "only_second", "looked", "inside_door_lost", "door_lost", "size_walls", "size_inside", "some_there",
        "two_doors", "two_wide"}
