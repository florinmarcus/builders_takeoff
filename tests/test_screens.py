"""Lines that could be a thin glass screen, found by code in a space with two names (W1.249). Each space is a small drawn plan in metres."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel.regions import ClosingLine, empty_regions
from bim.reader.job.screens import candidates, one_side_unnamed

ROOM = [[(0, 0), (6, 0), (6, 4), (0, 4)]]                      # 6 x 4 m between its walls
PAIR = [((3, 0), (3, 4)), ((3.1, 0), (3.1, 4))]                # the two faces of a framed screen from wall to wall


def lines(found):
    return [(tuple(round(v, 3) for v in (*s.start, *s.end)), round(s.thick, 3)) for s in found]


def test_a_framed_screen_from_wall_to_wall_is_one_line_down_its_middle():
    assert lines(candidates(ROOM, PAIR)) == [((3.05, 0, 3.05, 4), 0.1)]


def test_a_single_line_and_a_sloped_one_are_found():
    assert lines(candidates(ROOM, [((3, 4), (3, 0))])) == [((3, 4, 3, 0), 0)]
    assert lines(candidates(ROOM, [((1, 0), (5, 4))])) == [((1, 0, 5, 4), 0)]


def test_a_pair_of_doors_in_the_screen_does_not_hide_it():
    faces = [((x, a), (x, b)) for x in (3, 3.1) for a, b in ((0, 1.2), (2.8, 4))]           # doors 1.6 m wide in the middle
    assert lines(candidates(ROOM, faces)) == [((3.05, 0, 3.05, 4), 0.1)]


@pytest.mark.parametrize("tilt", [-1e-5, 0, 1e-5])
def test_a_level_screen_with_a_door_is_one_line_when_a_piece_tilts_by_a_hair(tilt):
    # P291: the sign of a nearly level piece put it on the far side of the space's corner, and the screen fell in two
    assert lines(candidates(ROOM, [((0, 2), (2.4, 2)), ((3.6, 2), (6, 2 + tilt))])) == [((0, 2, 6, 2), 0)]


def test_another_line_at_the_same_offset_does_not_part_the_screens_pieces():
    # P291: under a degree off, as far from the space's first corner, and drawn first: it took the place, and the screen's pieces lost each other
    other = ((5, 2.0437), (5.9, 2.0515))
    assert lines(candidates(ROOM, [other, ((0, 2), (2.4, 2)), ((3.6, 2), (6, 2))])) == [((0, 2, 6, 2), 0)]


@pytest.mark.parametrize("drawn, why", [
    ([((3, 0), (3, 0.9)), ((3, 3), (3, 4))], "a way through 2.1 m wide: no pair of doors"),
    ([((3, 0), (3, 3.9))], "it stops 0.1 m short of the wall"),
    ([((0, 0.2), (6, 0.2))], "0.2 m from the wall all along: a lining, a skirting, a shelf"),
    ([((3 + i * 0.1, 0), (3 + i * 0.1, 4)) for i in range(10)], "a floor pattern"),
    ([((3, 0), (6, 0)), ((7, 0), (7, 4))], "along a wall, and outside the space"),
])
def test_what_is_not_offered(drawn, why):
    assert candidates(ROOM, drawn) == [], why


def test_a_short_piece_beside_the_screen_line_does_not_turn_it():
    assert lines(candidates(ROOM, [((3, 0), (3, 0.02)), ((3.004, 0.02), (3.004, 4)), ((2.9, 1), (3.2, 1))])) == [((3.004, 0, 3.004, 4), 0)]


def test_a_line_that_ends_at_a_thing_standing_free_is_cut_there():
    space = [*ROOM, [(2.8, 1.8), (2.8, 2.2), (3.2, 2.2), (3.2, 1.8)]]                       # a column in the middle
    assert lines(candidates(space, [((3, 0), (3, 1.8)), ((3, 2.2), (3, 4))])) == [((3, 0, 3, 1.8), 0), ((3, 2.2, 3, 4), 0)]


def spaces(*screens):
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    source, missing = Source("made up", 1, "drawn by code"), Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", missing, missing, source))
    for x0, x1, y0, y1 in ((-0.2, 6.2, -0.2, 0), (-0.2, 6.2, 4, 4.2)):
        assert model.add_wall(WallIn(storey="00", face_a=((x0, y0), (x1, y0)), face_b=((x0, y1), (x1, y1)), external=True, status="existing",
                                     height=missing, basis=Basis.SCALED, source=source)).accepted
    for x0, x1 in ((-0.2, 0), (6, 6.2)):
        assert model.add_wall(WallIn(storey="00", face_a=((x0, 0), (x0, 4)), face_b=((x1, 0), (x1, 4)), external=True, status="existing",
                                     height=missing, basis=Basis.SCALED, source=source)).accepted
    return empty_regions(model.walls.values(), [ClosingLine(s.start, s.end, "other", f"S{i}") for i, s in enumerate(screens, 1)])


def test_a_screen_held_as_an_edge_parts_the_two_rooms_and_adds_no_wall():
    (screen,) = candidates(ROOM, PAIR)
    left, right = spaces(screen)
    assert [round(r.area, 2) for r in (left, right)] == [12.2, 11.8]
    assert [(e.kind, e.id) for r in (left, right) for loop in r.loops for e in loop if e.kind == "other"] == [("other", "S1")] * 2


def test_a_room_is_not_sure_beside_a_screen_with_no_name_behind_it():
    # glass that cuts a piece with no name off a named room may be a shower's: the room may be the two together
    regions = spaces(*candidates(ROOM, PAIR))
    assert one_side_unnamed(regions, [True, True], {"S1"}) == {}
    assert one_side_unnamed(regions, [True, False], {"S1"}) == {0: "S1", 1: "S1"}
    assert one_side_unnamed(regions, [True, False], set()) == {}
