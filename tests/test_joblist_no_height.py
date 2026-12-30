"""A storey where no height was read (design: architecture/design/quantities.md, "One question for what has no height"): one question names every room and wall that waits, and takes a number."""
from __future__ import annotations

import random

import pytest

from bim.bimmodel import Basis
from bim.joblist import by_eye as eye
from bim.joblist import held as hd
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from bim.reader.job.heights.settle import NOT_PRINTED, NOT_SURE, Asked
from tests import joblist_house as d
from tests.test_joblist import F, G, get
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import house, one, random_storey
from tests.test_joblist_heights import DOOR, high
from tests.test_joblist_printed import HAND, PLACES, asks, ground, h, reading, said

ALL_G = tuple(n for n, _ in PLACES[G])
LEVEL = f"level|{G}|"
TALL = (li.ROOM_WALLS, li.WALL_GROSS, li.WALL_NET, li.OUTSIDE_GROSS, li.OUTSIDE_NET)


def waits(held, st=G):
    m = held.model
    return {i for i, r in m.rooms.items() if r.storey == st and li.is_listed(r) and r.height.number is None} | {i for i, w in m.walls.items() if w.storey == st and w.height.number is None}


def named(held, st=G):
    """What a question that a person is asked names, by the kinds about a height."""
    return {i for x in held.doubts if x.storey == st and x.kind in (*hd.OF_HEIGHT, "wall_wait") and qs.is_asked(x) for i in x.about}


def test_a_storey_with_no_height_asks_once_and_names_every_room_and_wall():
    held = house(doors=DOOR)
    for st in (G, F):
        x, = (x for x in held.doubts if x.storey == st and x.kind == "level")
        assert set(x.about) == waits(held, st) and len(x.about) > len({i for i in x.about if i in held.model.rooms}) > 0
    w = run(read(doors=DOOR))
    q = asks(w, "level")
    assert [s.place for s in q.spots] == [LEVEL] and [c.takes for c in q.spots[0].choices] == [qs.ROOM, None]
    assert {w.lines[n - 1].item for n in q.lines} == {li.INSIDE_WALL, li.OUTSIDE_WALL}      # the lines of the walls that wait


def test_its_answer_gives_every_area_of_the_storey_as_a_height_by_hand_does():
    w, by_hand = run(read(doors=DOOR), said={LEVEL: "one=2.4"}), run(read(doors=DOOR, seen=[high(2.4)]))
    now, want = ({x.key: x.quantity for x in y.lines if x.item in TALL} for y in (w, by_hand))
    assert now == want and {k[1] for k in now} == set(TALL)
    assert get(w.lines, G, li.ROOM_WALLS, "Garage").quantity == pytest.approx(40.83, rel=0.001)
    assert "level" not in {q.id for q in w.open} and not waits(w.both[0])


def test_the_answer_settles_no_other_question_so_no_area_of_a_wall_is_clear_by_it():
    before, w = run(read(doors=DOOR)), run(read(doors=DOOR), said={LEVEL: "one=2.4"})
    assert {"wall_head", "outside_top", "ceiling"} <= {q.id for q in w.open}
    assert not any(x.clear for x in w.lines if x.item in TALL)
    was, now = ({x.key: x for x in y.lines if x.item not in TALL} for y in (before, w))
    assert was.keys() == now.keys() and all((now[k].quantity, now[k].basis) == (x.quantity, x.basis) for k, x in was.items())


@pytest.mark.parametrize("key", ["one", "more", qs.UNKNOWN])
def test_without_a_number_no_line_moves(key):
    before, w = run(read(doors=DOOR)), run(read(doors=DOOR), said={LEVEL: key})
    assert [(x.key, x.quantity, x.basis) for x in w.lines] == [(x.key, x.quantity, x.basis) for x in before.lines]


def test_a_storey_with_some_heights_asks_of_the_rooms_that_have_none_and_the_wall_question_names_the_walls():
    held = one(seen=[high(2.4, "Garage")])
    x, = (x for x in held.doubts if x.kind == "level")
    assert set(x.about) == {i for i in waits(held) if i in held.model.rooms} and len(x.about) == 2
    assert {i for i in waits(held) if i in held.model.rooms or not held.model.walls[i].external} <= named(held)
    w = run(read(seen=[high(2.4, "Garage")]), said={LEVEL: "one=2.7"})
    assert {r.names: r.height.number for r in w.both[0].model.rooms.values()}["Garage",] == 2.4 and not {i for i in waits(w.both[0]) if i in w.both[0].model.rooms}


def test_the_answer_is_not_said_of_the_storeys_own_level_in_the_bim_model():
    m = run(read(doors=DOOR), said={LEVEL: "one=2.4"}).both[0].model
    assert [q.answer for q in m.questions.values() if q.cause == hd.NO_LEVEL] == [None]


def test_a_storey_with_every_height_is_not_asked():
    held = one(seen=[high(2.4)])
    assert not [x for x in held.doubts if x.kind == "level"] and not waits(held)


def test_on_a_storey_with_no_height_what_the_step_calls_not_printed_is_in_the_one_question():
    got = ground(asked=[Asked(NOT_PRINTED, ("Garage",), "")])
    held = hd.hold(reading(got))
    assert [k for k, _ in said(held, "height_none", "level")] == ["level"] and named(held) == waits(held)


def test_a_question_with_numbers_to_pick_from_stays_and_the_walls_go_with_the_others():
    held = hd.hold(reading(ground(asked=[Asked(NOT_SURE, ("Garage",), "2.4 or 2.5")])))
    assert sorted(k for k, _ in said(held, "height_unsure", "level")) == ["height_unsure", "level"] and named(held) == waits(held)
    alone = hd.hold(reading(ground(asked=[Asked(NOT_SURE, ALL_G, "2.4 or 2.5")])))
    assert {k for k, _ in said(alone, "height_unsure", "level")} == {"height_unsure"} and named(alone) == waits(alone)      # every room is in it: so are the walls
    m = alone.model                                           # each wall in the places of the rooms beside it, and in no other
    for x in (x for x in alone.doubts if x.kind == "height_unsure"):
        room, = (i for i in x.about if i in m.rooms)
        assert {i for i in x.about if i in m.walls} == {e.id for loop in m.rooms[room].loops for e in loop if e.kind == "wall"}
    assert [q.id for q in run(reading(ground(asked=[Asked(NOT_SURE, ALL_G, "2.4 or 2.5")]))).open].count("height_unsure") == 1


def test_under_sloping_ceilings_the_outside_walls_are_asked_about_and_no_room_is_doubted():
    held = house(seen_g=[high(2.4), eye.Ceiling(("Kitchen", "Dining Room", "Utility", "Garage"), "sloping or stepped", HAND)], seen_f=[high(2.4)])
    x, = (x for x in held.doubts if x.kind == "level")
    assert x.about and all(held.model.walls[i].external for i in x.about)
    got = li.lines(held)
    assert get(got, li.HOUSE, li.ROOM_WALLS)
    assert x in get(got, G, li.OUTSIDE_WALL).doubts and not any(x in (*y.doubts, *y.own) for y in got if y.item in (*li.AREAS, li.ROOM_WALLS))


def test_a_storey_with_no_room_held_names_its_walls_and_takes_no_number():
    a = d.ground()
    a["rooms"] = {}
    w = run(read(a))
    q = asks(w, "level")
    assert named(w.both[0]) == waits(w.both[0]) and [c.takes for c in q.spots[0].choices] == [None, None]
    with pytest.raises(ValueError, match="takes no height here"):
        run(read(a), said={LEVEL: "one=2.4"})


def test_not_measured_names_the_walls_that_wait_by_the_rooms_beside_them_in_metres():
    held = one(doors=DOOR)
    x, = (x for x in needs.left_out(held) if x.name == "Inside walls that wait for a height, area")
    long = sum(w.length for w in held.model.walls.values() if not w.external)
    assert "Garage" in x.why and "no height was read" in x.why and x.storey == G
    assert sum(float(p.rpartition(", ")[2].removesuffix(" m")) for p in x.why.partition(": no height")[0].split("; ")) == pytest.approx(long, abs=0.002)


def test_no_height_by_hand_for_the_walls_alone_leaves_the_rooms_asked_about():
    held = one(seen=[eye.Height(3.0, HAND, of_walls=True)])
    x, = (x for x in held.doubts if x.kind == "level")
    assert {i for i in x.about if i in held.model.rooms} == {i for i in waits(held) if i in held.model.rooms} and named(held) == waits(held)


@pytest.mark.parametrize("seed", range(20))
def test_on_floors_drawn_at_random_nothing_waits_that_no_question_names(seed):
    by = random.Random(seed)
    a, rooms, _ = random_storey(by)
    some = by.sample([x[1] for x in rooms], by.randrange(len(rooms) + 1)) if seed % 2 else []
    held = one(a, seen=[high(2.4, *some)] if some else [])
    late = waits(held)
    assert {i for i in late if i in held.model.rooms or not some or not held.model.walls[i].external} <= named(held)
    assert sum(x.kind == "level" for x in held.doubts) == bool({i for i in late if i in held.model.rooms})


def test_an_assumed_height_of_the_step_is_still_its_own_question():
    held = hd.hold(reading(ground(assumed=[h(2.4, *ALL_G, basis=Basis.ASSUMED)], asked=[Asked(NOT_PRINTED, ALL_G, "taken")])))
    assert {k for k, _ in said(held, "height_none", "level")} == {"height_none"} and not waits(held)
