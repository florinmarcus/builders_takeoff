"""A roof light: a hole in its own room's ceiling (W1.419; architecture/design/bim-model-inside.md, "A hole in a ceiling"). The two storeys of `test_bim_holes.py`, by hand:
west rooms 3.0 x 4.0 = 12.0 m2 (R1 below, R3 above), east ones 2.9 x 4.0 = 11.6 m2 from x = 3.1 (R2, R4), a wall of 0.1 m between. Storey 01 is drawn 20 m east."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, CeilingHoleIn, HoleIn, LoneDoorIn, Source, Under, Value
from bim.bimmodel import quantities as qty
from bim.bimmodel.elements import Edge
from tests.test_bim_holes import DX, EYE, STAIR, box, house
from tests.test_bim_model import dims, inside, opening, refuse
from tests.test_bim_rooms import EAST, PARTITION, WEST, closed, new, room, shell

PLAN = Source("P-2", 1, "the dashed box as drawn, 1:50")
LIGHT = CeilingHoleIn("R3", box(20.5, 1.0, 22.0, 2.0), PLAN, Basis.SCALED)          # 1.5 x 1.0 m


def add(x):
    return lambda m: m.add_ceiling_hole(x)


def test_a_roof_light_comes_off_its_own_ceiling_and_off_no_floor():
    m = house()
    assert m.add_ceiling_hole(LIGHT).id == "L1"
    assert qty.ceiling_area(m, "R3") == Value(pytest.approx(10.5), Basis.CALCULATED)
    assert [qty.floor_area(m, r).number for r in ("R1", "R3")] == [pytest.approx(12.0)] * 2
    assert [qty.ceiling_area(m, r).number for r in ("R1", "R2", "R4")] == [pytest.approx(12.0), pytest.approx(11.6), pytest.approx(11.6)]
    assert qty.rooms_by_storey(m)[1].ceiling.total.number == pytest.approx(22.1)
    assert m.ceiling_holes["L1"].room == "R3" and m.ceiling_holes["L1"].kind == "roof light"


@pytest.mark.parametrize(("room", "outline"), [
    ("R3", box(22.5, 1.0, 23.6, 2.0)),            # over the wall, into the next room
    ("R4", box(22.5, 1.0, 23.6, 2.0)),
    ("R3", box(23.5, 1.0, 24.5, 2.0)),            # in the next room only
    ("R3", box(22.5, 1.0, 23.05, 2.0)),           # half over the wall
    ("R3", box(19.5, 1.0, 21.0, 2.0)),            # through the front wall
])
def test_one_that_crosses_a_wall_is_refused_and_nothing_is_split(room, outline):
    m = house()
    assert refuse(m, add(replace(LIGHT, room=room, outline=outline)), "ceiling-hole-in-room").numbers["outside"] > 0.01
    assert qty.rooms_by_storey(m)[1].ceiling.total.number == pytest.approx(23.6)


def test_ten_millimetres_over_still_fits_and_takes_off_no_more_than_the_room():
    m = house()
    assert m.add_ceiling_hole(replace(LIGHT, outline=box(19.991, 1.0, 21.0, 2.0))).accepted
    assert qty.ceiling_area(m, "R3").number == pytest.approx(11.0)
    refuse(house(), add(replace(LIGHT, outline=box(19.96, 1.0, 21.0, 2.0))), "ceiling-hole-in-room")


def test_one_part_over_a_void_takes_off_only_what_is_ceiling():
    """The void in the floor above opens x 0 to 1, y 0 to 2.5 of the room below; the box drawn there is 0.5 to 1.5 by 1 to 2: half of its 1.0 m2 is open already."""
    m = house()
    assert m.add_ceiling_hole(CeilingHoleIn("R1", box(0.5, 1.0, 1.5, 2.0), PLAN, Basis.SCALED)).accepted
    assert qty.ceiling_area(m, "R1").number == pytest.approx(11.0)
    assert m.add_hole(STAIR).accepted
    assert qty.ceiling_area(m, "R1").number == pytest.approx(12.0 - 2.5 - 0.5)
    assert qty.lights_in_ceiling(m, "R1") == {"L1": pytest.approx(0.5)}


def test_one_all_over_a_void_takes_off_nothing_and_is_still_held():
    m = house()
    assert m.add_hole(STAIR).accepted and m.add_ceiling_hole(CeilingHoleIn("R1", box(0.2, 0.5, 0.8, 2.0), PLAN, Basis.SCALED)).accepted
    assert qty.ceiling_area(m, "R1").number == pytest.approx(9.5) and qty.lights_in_ceiling(m, "R1") == {} and len(m.ceiling_holes) == 1


def split(east="none"):
    """The floor in two spaces with no wall between: R1 and, past an open line at x = 3, R2."""
    m = new(*shell())
    west = (Edge((0, 0), (3, 0), "wall", "W1", "b"), Edge((3, 0), (3, 4), "open"), Edge((3, 4), (0, 4), "wall", "W3", "a"), Edge((0, 4), (0, 0), "wall", "W4", "b"))
    far = (Edge((3, 0), (6, 0), "wall", "W1", "b"), Edge((6, 0), (6, 4), "wall", "W2", "a"), Edge((6, 4), (3, 4), "wall", "W3", "a"), Edge((3, 4), (3, 0), "open"))
    for r in (room(west), room(far, names=("Stair",), label=((5, 1),), ceiling=east)):
        got = m.add_room(r)
        assert got.accepted, got
    return m


def test_one_part_over_a_stair_takes_off_only_the_room_s_share():
    m = split()
    assert m.add_ceiling_hole(CeilingHoleIn("R1", box(2.0, 1.0, 4.0, 2.0), PLAN, Basis.SCALED)).accepted
    assert qty.ceiling_area(m, "R1").number == pytest.approx(11.0)


def test_one_over_two_spaces_that_both_have_a_ceiling_is_refused():
    refuse(split("not said"), add(CeilingHoleIn("R1", box(2.0, 1.0, 4.0, 2.0), PLAN, Basis.SCALED)), "ceiling-hole-in-room")


def test_one_over_a_space_whose_ceiling_is_in_no_line_is_held_and_moves_no_total():
    m = split()
    before = qty.rooms_by_storey(m)
    assert m.add_ceiling_hole(CeilingHoleIn("R2", box(4.0, 1.0, 5.0, 2.0), PLAN, Basis.SCALED)).accepted
    assert qty.rooms_by_storey(m) == before and len(m.ceiling_holes) == 1


def test_in_a_slope_the_size_on_plan_is_assumed_and_asked():
    m = new(*shell(), PARTITION)
    assert m.add_room(room(ceiling="sloping or stepped")).accepted
    flat = CeilingHoleIn("R1", box(1.0, 1.0, 2.0, 2.0), PLAN, Basis.SCALED)
    refuse(m, add(flat), "ceiling-hole-slope")
    refuse(m, add(replace(flat, basis=Basis.ASSUMED)), "basis-unanswered")
    q = m.ask("How steep is the ceiling round the roof light?", "00", ("R1",)).id
    assert m.add_ceiling_hole(replace(flat, basis=Basis.ASSUMED, question=q)).accepted
    assert qty.ceiling_area(m, "R1") == Value(pytest.approx(11.0), Basis.ASSUMED, q)


def test_two_do_not_overlap_in_one_ceiling():
    m = house()
    assert m.add_ceiling_hole(LIGHT).accepted
    assert refuse(m, add(replace(LIGHT, outline=box(21.5, 1.5, 22.5, 2.5))), "ceiling-holes-overlap").nearby == ("L1",)
    assert m.add_ceiling_hole(replace(LIGHT, outline=box(22.0, 1.0, 22.5, 2.0))).accepted              # side by side
    assert qty.ceiling_area(m, "R3").number == pytest.approx(10.0)


def test_what_is_refused():
    m = house()
    refuse(m, add(replace(LIGHT, source=Source("", 1, "x"))), "source-missing")
    refuse(m, add(replace(LIGHT, room="R9")), "room-unknown")
    refuse(m, add(replace(LIGHT, kind="chandelier")), "bad-geometry")
    refuse(m, add(replace(LIGHT, basis=Basis.MISSING)), "bad-geometry")
    refuse(m, add(replace(LIGHT, basis=Basis.ASSUMED)), "basis-unanswered")
    for outline in (((20, 0), (21, 0)), ((20, 0), (21, 0), (math.nan, 1)), ((20, 0), (21, 2), (21, 0), (20, 2)), box(20.0, 0.0, 20.05, 0.05)):
        refuse(m, add(replace(LIGHT, outline=outline)), "bad-geometry")


def test_a_room_with_no_outline_takes_none():
    m = new(*shell(), PARTITION)
    q = m.ask("Which walls bound this room?", "00", ("00",)).id
    assert m.add_room(room(loops=(), basis=Basis.MISSING, outline_question=q, printed=12.0)).accepted
    refuse(m, add(CeilingHoleIn("R1", box(1.0, 1.0, 2.0, 2.0), PLAN, Basis.SCALED)), "ceiling-hole-in-room")


def test_it_is_in_the_snapshot_and_may_come_after_the_storey_is_closed():
    m = closed(PARTITION)
    assert m.add_room(room(tuple(replace(e, face="b") if e.id == "W3" else e for e in WEST))).accepted
    light, before = CeilingHoleIn("R1", box(1.0, 1.0, 2.0, 2.0), PLAN, Basis.SCALED), m.snapshot()
    assert m.add_ceiling_hole(light).accepted and m.snapshot() != before
    one, other = house(), house()
    assert one.add_ceiling_hole(LIGHT).accepted and other.add_ceiling_hole(replace(LIGHT, outline=box(20.5, 1.0, 21.9, 2.0))).accepted
    assert one.snapshot() != other.snapshot()
    assert m.close_storey("00").accepted
    assert m.add_ceiling_hole(replace(light, outline=box(1.0, 2.5, 2.0, 3.5))).accepted and m.is_closed("00")


def test_every_other_add_is_still_refused_after_the_close():
    m = closed(PARTITION)
    assert m.add_room(room(tuple(replace(e, face="b") if e.id == "W3" else e for e in WEST))).accepted and m.close_storey("00").accepted
    for x in (inside((4, 1), (5, 1)), opening("W1"), room(EAST, names=("Store",), label=((4, 1),)), HoleIn("00", box(1, 1, 2, 2), EYE, Basis.BY_EYE), dims(10.0, (5.0, 5.0)),
              LoneDoorIn("00", ((4, 1), (4.8, 1)), Value(0.8, Basis.SCALED), PLAN)):
        name = {"WallIn": "wall", "OpeningIn": "opening", "RoomIn": "room", "HoleIn": "hole", "DimensionString": "dimensions", "LoneDoorIn": "lone_door"}[type(x).__name__]
        refuse(m, lambda mm, x=x, name=name: getattr(mm, f"add_{name}")(x), "storey-closed")


def test_a_hole_in_the_floor_above_and_a_light_beside_it_both_come_off():
    m = house()
    assert m.add_hole(HoleIn("01", box(20.0, 0.0, 21.0, 2.5), EYE, Basis.BY_EYE, under=Under("00", (-DX, 0.0), Basis.CALCULATED))).accepted
    assert m.add_ceiling_hole(CeilingHoleIn("R1", box(2.0, 1.0, 2.5, 2.0), PLAN, Basis.SCALED)).accepted
    assert qty.ceiling_area(m, "R1") == Value(pytest.approx(9.0), Basis.BY_EYE)
