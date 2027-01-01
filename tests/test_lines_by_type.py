"""W1.546: the inside walls of a floor by the type a person gave them, in the list and in the draft. Houses drawn by code, every name invented."""
from __future__ import annotations

import pytest

from bim.bimmodel import Source, TypeSaidIn
from bim.draft import takeoff as dr
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from tests import joblist_house as d
from tests.test_joblist_doubts import F, G

INSIDE = (li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET)
SEEN = Source("S-1", 1, "a section")
THIN, THICK = "60 to 120 mm thick", "120 to 200 mm thick"


def house(high=2.4):
    """Two floors. The ground floor has P and P3 and the two walls of the utility, 100 mm, and P2, 150 mm; a door with a size in P, and one with none in P3."""
    a = d.ground()
    a["walls"] |= {i: {**d.wall(((x, 0), (x, d.IN_Y)), ((x + t, 0), (x + t, d.IN_Y))), "id": i} for i, x, t in (("P2", 6.0, 0.15), ("P3", 7.0, 0.1))}
    doors = d.doors(d.door(1, "P", (d.P + 0.05, 3.0), hole_w=[0.9, "schedule"], hole_h=[2.1, "schedule"]), d.door(2, "P3", (7.05, 3.0), mark=None, leaf_w=None, leaf_h=None, hole_w=[None, "missing"], hole_h=[None, "missing"]))
    seen = (eye.Height(high, SEEN),) if high else ()
    return h.hold([h.Reading(G, a, doors, 50, "P-1", seen=seen), h.Reading(F, d.upper(), d.doors(), 50, "P-2", seen=seen)])


def say(held, *types):
    for name, made, *walls in types:
        for w in walls:
            got = held.model.say_type(TypeSaidIn(held_as(held, w), name, made, Source("P-1", 1, "the type: by your answer")))
            assert got.accepted, got
    return held


def held_as(held, wall):
    """A wall of the ground floor by the reading's name, of the first floor as "up"."""
    x = {"P": d.P, "P2": 6.0, "P3": 7.0}.get(wall)
    return next(w.id for w in held.model.walls.values() if not w.external and (w.storey == F if x is None else w.storey == G and abs(min(p[0] for p in (*w.face_a, *w.face_b)) - x) < 0.01))


def inside(held, st=G):
    return [x for x in li.lines(held) if x.storey == st and x.item in INSIDE]


def added(lines):
    return {i: sum(x.quantity for x in lines if x.item == i) for i in INSIDE}


S1, S2 = ("S1", "framed", "P"), ("S2", "", "P2")


def test_with_no_type_every_line_is_as_it_was():
    assert {x.what for x in inside(house())} == {THIN, THICK} and {x.made for x in li.lines(house())} == {""}


@pytest.mark.parametrize("types", [(S1,), (S1, S2), (("S1", "", "P", "P2", "P3"),), (("S1", "brick or block", "P2"), ("A long name, with a comma", "framed", "P3"))])
@pytest.mark.parametrize("high", [2.4, None])
def test_the_lines_by_type_add_up_to_those_of_today_and_keep_every_wall_source_door_and_doubt(types, high):
    was, now = inside(house(high)), inside(say(house(high), *types))
    assert added(now) == pytest.approx(added(was), abs=1e-9)
    for item in INSIDE:
        before, after = ([x for x in of if x.item == item] for of in (was, now))
        for what in (lambda x: x.elements, lambda x: x.sources, lambda x: x.doors, lambda x: x.doubts):
            assert {y for x in before for y in what(x)} == {y for x in after for y in what(x)}
        walls = [e for x in after for e in x.elements if e.startswith("W")]
        assert len(walls) == len(set(walls))                                         # each wall in one line
    assert [x for x in li.lines(house(high)) if x.item not in INSIDE] == [x for x in li.lines(say(house(high), *types)) if x.item not in INSIDE]


def test_a_line_is_a_type_and_a_thickness_and_what_has_none_says_so():
    now = [x for x in inside(say(house(), ("S1", "framed", "P", "P2"))) if x.item == li.INSIDE_WALL]
    assert [(x.what, x.made) for x in now] == [(f"type S1, {THIN}", "framed"), (f"type S1, {THICK}", "framed"), (f"type not given, {THIN}", "")]
    assert all("its type by your answer" in x.how for x in now[:2]) and "by your answer" not in now[2].how


def test_a_type_belongs_to_its_floor_and_a_floor_with_none_is_as_it_was():
    """One known refurbishment has one tag for two build-ups, each on its own floor."""
    both = say(house(), S1, ("S1", "brick or block", "up"))
    assert {(x.storey, x.made) for st in (G, F) for x in inside(both, st) if "S1" in x.what} == {(G, "framed"), (F, "brick or block")}
    assert not [x for x in li.lines(both) if x.storey == li.HOUSE and x.item in INSIDE]
    assert inside(say(house(), S1), F) == inside(house(), F)


def test_what_a_wall_is_made_of_settles_its_section_and_what_nobody_said_stays_open():
    lines = li.lines(say(house(), S1, ("B", "brick or block", "P2")))
    got = dr.draft(lines, [])
    of = {g.section: [x for x in g.lines if x.line.item in INSIDE] for g in got.groups}
    assert [n for n in of if of[n]] == [14, 20, None]
    assert {x.line.what for x in of[20]} == {f"type S1, {THIN}"} and {x.line.what for x in of[14]} == {f"type B, {THICK}"}
    assert {x.line.what for x in of[None]} == {f"type not given, {THIN}", *(x.what for x in inside(house(), F))}
    notes = {g.section: [p.note for p, its in g.items if its[0].line.item in INSIDE] for g in got.groups}
    assert all("was not read" in x for x in notes[None]) and not any("was not read" in x for n in (14, 20) for x in notes[n])
    assert all("use one of the two" in x for x in notes[20][:2]) and of[20][0].description.endswith(f"type S1, {THIN}")
