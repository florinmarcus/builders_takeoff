"""A hole in a storey's floor (W1.272; architecture/design/bim-model-inside.md, "A hole in a floor"). The 6.0 x 4.0 m floor of `test_bim_rooms.py`, twice, by hand:
the west room is 3.0 x 4.0 = 12.0 m2, the east one 2.9 x 4.0 = 11.6 m2. Storey 01 is drawn 20 m east of storey 00."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, HoleIn, Source, StoreyIn, Told, Under, Value
from bim.bimmodel import quantities as qty
from bim.bimmodel.elements import Edge
from tests.test_bim_model import refuse
from tests.test_bim_rooms import EAST, PARTITION, SRC, WEST, closed, new, room, shell

EYE = Source("S-1", 1, "read by eye: the joist plan")
DX = 20.0


def across(w):
    a, b = (tuple((x + DX, y) for x, y in face) for face in (w.face_a, w.face_b))
    return replace(w, storey="01", face_a=a, face_b=b)


def up(loop):
    ids = {"W1": "W6", "W2": "W7", "W3": "W8", "W4": "W9", "W5": "W10"}
    return tuple(Edge((e.start[0] + DX, e.start[1]), (e.end[0] + DX, e.end[1]), e.kind, ids[e.id], e.face) for e in loop)


def house(**upper):
    m = new(*shell(), PARTITION, *(across(w) for w in (*shell(), PARTITION)))
    for r in (room(), room(EAST, names=("Store",), label=((5, 1),)), room(up(WEST), storey="01", label=((21, 1),), **upper), room(up(EAST), names=("Store",), label=((25, 1),), storey="01")):
        got = m.add_room(r)
        assert got.accepted, got
    return m


def box(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


STAIR = HoleIn("01", box(20.0, 0.0, 21.0, 2.5), EYE, Basis.BY_EYE, under=Under("00", (-DX, 0.0), Basis.CALCULATED))


def add(h):
    return lambda m: m.add_hole(h)


def test_a_hole_comes_off_its_floor_and_the_ceiling_below():
    m = house()
    assert m.add_hole(STAIR).id == "H1"
    assert qty.floor_area(m, "R3") == Value(pytest.approx(9.5), Basis.BY_EYE)
    assert qty.ceiling_area(m, "R3") == Value(pytest.approx(12.0), Basis.CALCULATED)
    assert qty.ceiling_area(m, "R1") == Value(pytest.approx(9.5), Basis.BY_EYE)
    assert qty.floor_area(m, "R1") == Value(pytest.approx(12.0), Basis.CALCULATED)
    assert qty.floor_area(m, "R4").number == pytest.approx(11.6)
    ground, first = qty.rooms_by_storey(m)
    assert (ground.floor.total.number, ground.ceiling.total.number) == (pytest.approx(23.6), pytest.approx(21.1))
    assert (first.floor.total.number, first.ceiling.total.number) == (pytest.approx(21.1), pytest.approx(23.6))


def test_a_hole_across_a_wall_comes_off_both_rooms():
    m = house()
    assert m.add_hole(replace(STAIR, outline=box(22.0, 1.0, 24.1, 2.0))).accepted           # 1.0 m of the west room, the 0.1 m wall, 1.0 m of the east
    assert [qty.floor_area(m, r).number for r in ("R3", "R4")] == [pytest.approx(11.0), pytest.approx(10.6)]


def test_a_hole_that_is_not_square():
    m = house()
    ell = ((20, 0), (22, 0), (22, 1), (21, 1), (21, 2), (20, 2))
    assert m.add_hole(replace(STAIR, outline=ell, under=None)).accepted
    assert qty.floor_area(m, "R3").number == pytest.approx(9.0) and qty.ceiling_area(m, "R1").number == pytest.approx(12.0)


@pytest.mark.parametrize("outline", [box(20.0, 0.0, 21.0, 4.2), box(19.0, 0.0, 21.0, 2.0), box(30, 0, 31, 1)])
def test_a_hole_outside_its_storey_is_refused(outline):
    assert refuse(house(), add(replace(STAIR, outline=outline)), "hole-in-storey").numbers["outside"] > 0.1


def test_a_hole_ten_millimetres_over_still_fits_and_takes_off_no_more_than_the_room():
    m = house()
    assert m.add_hole(replace(STAIR, outline=box(19.991, 0.0, 21.0, 2.5))).accepted
    assert qty.floor_area(m, "R3").number == pytest.approx(9.5)
    refuse(house(), add(replace(STAIR, outline=box(19.96, 0.0, 21.0, 2.5))), "hole-in-storey")


def test_two_holes_do_not_overlap():
    m = house()
    assert m.add_hole(STAIR).accepted
    assert refuse(m, add(replace(STAIR, outline=box(20.5, 1.0, 22.0, 2.0))), "holes-overlap").nearby == ("H1",)
    assert m.add_hole(replace(STAIR, outline=box(21.0, 0.0, 22.0, 2.5))).accepted                       # side by side
    assert qty.floor_area(m, "R3").number == pytest.approx(7.0)


def test_a_hole_says_what_it_is_cut_from_and_where_it_was_read():
    m = house()
    refuse(m, add(replace(STAIR, source=Source("", 1, "x"))), "source-missing")
    refuse(m, add(replace(STAIR, storey="07")), "storey-unknown")
    refuse(m, add(replace(STAIR, outline=((20, 0), (21, 0)))), "bad-geometry")
    refuse(m, add(replace(STAIR, outline=((20, 0), (21, 0), (math.nan, 1)))), "bad-geometry")
    refuse(m, add(replace(STAIR, outline=((20, 0), (21, 2), (21, 0), (20, 2)))), "bad-geometry")         # a figure of eight
    refuse(m, add(replace(STAIR, basis=Basis.MISSING)), "bad-geometry")
    refuse(m, add(replace(STAIR, basis=Basis.ASSUMED)), "basis-unanswered")
    refuse(m, add(replace(STAIR, under=Under("00", (-DX, 0.0), Basis.ASSUMED))), "basis-unanswered")


def test_the_storey_below_is_held_and_lower():
    m = house()
    refuse(m, add(replace(STAIR, under=Under("07", (0.0, 0.0), Basis.CALCULATED))), "storey-unknown")
    refuse(m, add(replace(STAIR, under=Under("01", (0.0, 0.0), Basis.CALCULATED))), "hole-under")
    refuse(m, add(replace(STAIR, storey="00", outline=box(0, 0, 1, 1), under=Under("01", (DX, 0.0), Basis.CALCULATED))), "hole-under")
    refuse(m, add(replace(STAIR, under=Under("00", (math.inf, 0.0), Basis.CALCULATED))), "bad-geometry")
    assert m.add_storey(StoreyIn("wing", Value(0.0, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), SRC, "wing")).accepted
    refuse(m, add(replace(STAIR, under=Under("wing", (0.0, 0.0), Basis.CALCULATED))), "hole-under")


def test_an_assumed_hole_makes_its_areas_assumed():
    m = house()
    q = m.ask("How large is the hole?", "01", ("R3",)).id
    assert m.add_hole(replace(STAIR, basis=Basis.ASSUMED, question=q)).accepted
    assert (qty.floor_area(m, "R3").basis, qty.ceiling_area(m, "R1").question) == (Basis.ASSUMED, q)


def test_an_area_printed_in_a_room_with_a_hole_is_not_used_for_its_floor():
    # The print does not say whether the hole is in it.
    m = new(*shell(), PARTITION)
    q = m.ask("Which wall?", "00", ("00",)).id
    assert m.add_room(room(basis=Basis.ASSUMED, outline_question=q, printed=12.4)).accepted
    assert qty.floor_area(m, "R1").number == 12.4
    assert m.add_hole(HoleIn("00", box(0, 0, 1, 1), EYE, Basis.BY_EYE)).accepted
    assert qty.floor_area(m, "R1") == Value(pytest.approx(11.0), Basis.ASSUMED, q)


def test_a_ceiling_is_known_no_better_than_what_told_us_it_is_flat():
    m = new(*shell(), PARTITION)
    q = m.ask("Is this ceiling flat?", "00", ("00",)).id
    assert m.add_room(room(ceiling="flat", ceiling_told=Told(Basis.ASSUMED, SRC, q))).accepted
    assert m.add_room(room(EAST, names=("Store",), label=((5, 1),), ceiling="flat", ceiling_told=Told(Basis.BY_EYE, EYE))).accepted
    assert qty.ceiling_area(m, "R1") == Value(pytest.approx(12.0), Basis.ASSUMED, q) and qty.floor_area(m, "R1").basis is Basis.CALCULATED
    assert qty.ceiling_area(m, "R2") == Value(pytest.approx(11.6), Basis.BY_EYE)
    assert qty.rooms_by_storey(m)[0].ceiling.total.basis is Basis.ASSUMED


def test_a_ceiling_is_known_no_better_than_where_the_hole_stands_over_it():
    m = house()
    q = m.ask("How do the two storeys stand over each other?", "01", ("R3",)).id
    assert m.add_hole(replace(STAIR, under=Under("00", (-DX, 0.0), Basis.ASSUMED, q))).accepted
    assert qty.ceiling_area(m, "R1") == Value(pytest.approx(9.5), Basis.ASSUMED, q)
    assert qty.floor_area(m, "R3") == Value(pytest.approx(9.5), Basis.BY_EYE)


def test_a_hole_comes_after_its_rooms_and_before_the_storey_is_closed():
    m = new(*shell(), PARTITION)
    alone = HoleIn("00", box(0, 0, 1, 1), EYE, Basis.BY_EYE)
    refuse(m, add(alone), "hole-in-storey")
    assert m.add_room(room()).accepted and m.add_hole(alone).accepted
    m = closed(PARTITION)
    assert m.close_storey("00").accepted
    refuse(m, add(alone), "storey-closed")


def test_holes_at_one_place_on_two_storeys_are_two_holes():
    m = new(*shell(), PARTITION, *shell("01"), replace(PARTITION, storey="01"))
    ids = {"W1": "W6", "W2": "W7", "W3": "W8", "W4": "W9", "W5": "W10"}
    assert m.add_room(room()).accepted and m.add_room(room(tuple(replace(e, id=ids[e.id]) for e in WEST), storey="01")).accepted
    assert all(m.add_hole(HoleIn(st, box(0, 0, 1, 1), EYE, Basis.BY_EYE)).accepted for st in ("00", "01"))
    assert [qty.floor_area(m, r).number for r in ("R1", "R2")] == [pytest.approx(11.0)] * 2


def test_a_level_not_read_waits():
    m = new(*shell(), PARTITION)
    q = m.ask("Floor levels?", "00", ("00",)).id
    none = Value(None, Basis.MISSING, q)
    assert m.add_storey(StoreyIn("up", none, none, SRC)).accepted and m.add_room(room()).accepted
    assert m.add_hole(HoleIn("00", box(0, 0, 1, 1), EYE, Basis.BY_EYE, under=Under("up", (0.0, 0.0), Basis.CALCULATED))).accepted


def test_a_storey_with_no_level_is_not_below_itself():
    m = BimModel()
    q = m.ask("Floor levels?", "00", ("00",)).id
    none = Value(None, Basis.MISSING, q)
    assert m.add_storey(StoreyIn("00", none, none, SRC)).accepted
    assert all(m.add_wall(w).accepted for w in (*shell(), PARTITION)) and m.add_room(room()).accepted
    refuse(m, add(HoleIn("00", box(1, 1, 2, 2), EYE, Basis.BY_EYE, under=Under("00", (0.0, 0.0), Basis.CALCULATED))), "hole-under")


def test_a_hole_of_next_to_no_area_is_refused_and_a_held_one_is_in_the_snapshot():
    m = house()
    refuse(m, add(replace(STAIR, outline=box(20.0, 0.0, 20.05, 0.05))), "bad-geometry")
    before = m.snapshot()
    assert m.add_hole(STAIR).accepted
    assert m.holes["H1"] in [x for part in m.snapshot() if isinstance(part, tuple) for pair in part if isinstance(pair, tuple) for x in pair] and m.snapshot() != before


def test_what_the_estimator_said_is_carried_and_read_by_eye_is_weaker():
    n = new(*shell(), PARTITION)
    q = n.ask("Is it flat?", "00", ("00",)).id
    assert n.answer(q, "Flat").accepted
    assert n.add_room(room(ceiling="flat", ceiling_told=Told(Basis.SAID, SRC, q))).accepted
    assert qty.ceiling_area(n, "R1") == Value(pytest.approx(12.0), Basis.SAID, q)
    assert n.add_hole(HoleIn("00", box(0, 0, 1, 1), EYE, Basis.BY_EYE)).accepted and qty.ceiling_area(n, "R1").basis is Basis.SAID
    eye = new(*shell(), replace(PARTITION, basis=Basis.BY_EYE, source=EYE))
    q = eye.ask("Is it flat?", "00", ("00",)).id
    assert eye.answer(q, "Flat").accepted and eye.add_room(room(ceiling="flat", ceiling_told=Told(Basis.SAID, SRC, q))).accepted
    assert qty.ceiling_area(eye, "R1").basis is Basis.BY_EYE
