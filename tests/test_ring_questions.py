"""What the list asks of a ring that only the walls' bodies make, and of two readings that go round a house in different ways (W1.398). The house is `joblist_house`."""
from __future__ import annotations

import joblist_house as d
import pytest

from bim.bimmodel import Basis
from bim.joblist import lines as li
from bim.joblist.answers import work
from bim.joblist.held import Reading, hold

G = "Ground"


def butted():
    """The ground floor, its south and north walls full length, the east and west walls stopping at their sides."""
    a = d.ground()
    for i in ("E", "W"):
        for f in ("face_a", "face_b"):
            x = a["walls"][i][f][0][0]
            up = a["walls"][i][f][0][1] < a["walls"][i][f][1][1]
            a["walls"][i][f] = [[x, 0.0], [x, d.IN_Y]] if up else [[x, d.IN_Y], [x, 0.0]]
    for i in ("S", "N"):
        for f in ("face_a", "face_b"):
            y = a["walls"][i][f][0][1]
            right = a["walls"][i][f][0][0] < a["walls"][i][f][1][0]
            a["walls"][i][f] = [[-d.T, y], [d.IN_X + d.T, y]] if right else [[d.IN_X + d.T, y], [-d.T, y]]
    return a


def read(a):
    return (Reading(G, a, d.doors(), 50, "GF"),)


def kinds(h):
    return [x.kind for x in h.doubts]


def round_(lines):
    return next(x for x in lines if x.item == li.ROUND)


def test_a_ring_by_bodies_is_one_question_a_storey_and_its_length_is_assumed():
    h = hold(read(butted()))
    assert h.model.is_closed(G) and kinds(h).count("ring_bodies") == 1 and "no_ring" not in kinds(h)
    x = round_(li.lines(h))
    assert x.quantity == pytest.approx(2 * (8.6 + 6.6), abs=0.003) and not x.clear


def test_both_lengths_are_known_as_assumed_and_are_said_once_the_question_is_answered():
    r = read(butted())
    def two(w):
        return [x for x in w.lines if x.item in (li.OUTSIDE_WALL, li.ROUND)]
    before, after = two(work([r, r])), two(work([r, r], said={f"ring_bodies|{G}|": "yes"}))
    assert [(x.known, x.basis) for x in before] == [(Basis.ASSUMED, Basis.ASSUMED)] * 2
    assert [x.basis for x in after] == [Basis.SAID] * 2


def test_a_ring_that_meets_end_to_end_has_no_such_question():
    assert not {"ring_bodies", "beside", "rings_apart"} & set(kinds(hold(read(d.ground()))))


def test_a_wall_missing_is_still_the_old_question():
    a = butted()
    del a["walls"]["E"]
    a["rooms"].pop("R3")
    h = hold(read(a))
    assert not h.model.is_closed(G) and "no_ring" in kinds(h) and "ring_bodies" not in kinds(h)


def with_porch(wide):
    """A porch against the south wall, `wide` by 2.0 m inside walls 0.2 m thick."""
    a, y, x = butted(), -d.T, 1.2 + wide
    a["walls"].update({i: {**d.wall(*faces, True), "id": i} for i, faces in {
        "P1": (((1, y - 2), (1, y)), ((1.2, y - 2), (1.2, y))), "P2": (((1, y - 2.2), (x + 0.2, y - 2.2)), ((1, y - 2), (x + 0.2, y - 2))),
        "P3": (((x, y - 2), (x, y)), ((x + 0.2, y - 2), (x + 0.2, y)))}.items()})
    return hold(read(a))


def test_a_porch_is_asked_about_and_in_no_length():
    h = with_porch(1.8)
    (x,) = [x for x in h.doubts if x.kind == "beside"]
    assert "3.6 m2" in x.text and {h.ids[G, i] for i in ("P1", "P2", "P3")} == set(x.about) and x.at
    assert round_(li.lines(h)).quantity == pytest.approx(30.4, abs=0.003)


def test_a_second_space_over_a_tenth_of_the_house_stays_open():
    h = with_porch(2.6)                                       # 5.2 m2 beside 48.0
    assert not h.model.is_closed(G) and "no_ring" in kinds(h)


@pytest.mark.parametrize("east, asked", [(d.T, False), (d.T + 0.1, False), (d.T + 0.3, True)])
def test_two_readings_over_one_percent_apart_round_the_house_are_one_question_with_both_lengths_and_the_place(east, asked):
    """30.4 m round; an east wall 0.1 m thicker on its outside adds 0.2 m, 0.7%; 0.3 m thicker adds 0.6 m, 2.0%."""
    w = work((read(d.ground()), read(d.thick_east(east))))
    got = [q for q in w.questions if q.id == "rings_apart"]
    assert bool(got) == asked
    if asked:
        (spot,) = got[0].spots
        assert "30.40 m" in spot.text and "31.00 m" in spot.text and "by Garage" in spot.text and spot.at
        assert len({x.item for x in w.lines if any(y.kind == "rings_apart" for y in x.doubts)}) == 2
        assert not any(y.kind == "differ" and x.item in (li.ROUND, li.OUTSIDE_WALL) for x in w.lines for y in x.doubts)


def test_the_answer_takes_the_second_length_on_both_lines():
    pair = (read(d.ground()), read(d.thick_east(d.T + 0.3)))
    (spot,) = next(q for q in work(pair).questions if q.id == "rings_apart").spots
    w = work(pair, said={spot.place: "second"})
    assert round_(w.lines).quantity == pytest.approx(31.0) and next(x for x in w.lines if x.item == li.OUTSIDE_WALL).quantity == pytest.approx(29.5, abs=0.02)
