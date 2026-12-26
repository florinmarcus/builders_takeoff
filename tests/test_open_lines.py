"""How far an "open between rooms" line goes, and edges that lie along a wall (W1.244, P280). Made-up plans in metres."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis, BimModel, RoomIn, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import ClosingLine, Pier, empty_regions, free_ends, region_at
from bim.reader.job.open_lines import Printed, along_walls, open_lines

SRC = Source("made up", 1, "drawn by code")


def held(*boxes):
    """A BIM model with these walls held: x0, x1, y0, y1, each running along its longer side."""
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    none = Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", none, none, SRC))
    for x0, x1, y0, y1 in boxes:
        a, b = (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))) if x1 - x0 > y1 - y0 else (
            ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))
        r = model.add_wall(WallIn(storey="00", face_a=a, face_b=b, external=False, status="existing", height=none,
                                  basis=Basis.SCALED, source=SRC))
        assert r.accepted, r.message
    return model, q


def ring(x, y):
    """Four walls, 0.1 thick, round a space x by y with its corner at (0, 0)."""
    return [(-0.1, x + 0.1, -0.1, 0), (-0.1, x + 0.1, y, y + 0.1), (-0.1, 0, 0, y), (x, x + 0.1, 0, y)]


def opened(model):
    return [ClosingLine(e.start, e.end, "open") for e in free_ends(model.walls.values()) if e.end]


def print_at(*names):
    """What the sheet prints, as (x, y, area or None)."""
    def at(region):
        mine = [n for n in names if g.point_in(n[:2], region.points)]
        areas = [n[2] for n in mine]
        return Printed(len(mine), sum(areas) if mine and None not in areas else None)
    return at


def areas(done):
    return [round(r.area, 2) for r in done.regions]


def offer(model, q, loops, basis=Basis.CALCULATED):
    none = Value(None, Basis.MISSING, q)
    return model.add_room(RoomIn(storey="00", loops=loops, names=("A",), label_at=((0.5, 0.5),), ceiling="not said",
                                 height=none, source=SRC, outline_basis=basis))


NIB = (0, 1.0, 1.5, 1.6)      # a nib from the left wall, 1 m into a room 3 m wide and 3 m deep


def test_a_nib_in_an_en_suite_cuts_nothing_when_the_print_says_one_room():
    model, _ = held(*ring(3, 3), NIB)
    walls, lines = list(model.walls.values()), opened(model)
    assert [round(r.area, 2) for r in empty_regions(walls, lines)] == [4.6, 4.3]            # what P280 is about
    done = open_lines(walls, lines, (), print_at((2, 0.5, 8.9)))
    assert areas(done) == [8.9] and done.doubted == () and len(done.gone) == 1


def test_two_named_rooms_keep_the_line_between_them():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 4.6), (2, 2.5, 4.2)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 6.0), (2, 2.5, 2.9)))
    assert areas(done) == [4.6, 4.3] and done.gone == () and done.doubted == ()


def test_a_room_that_fits_its_print_alone_keeps_its_line():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 4.6)))
    assert areas(done) == [4.6, 4.3] and done.gone == () and done.doubted == ()


def test_nothing_printed_proves_nothing():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, None)))
    assert areas(done) == [4.6, 4.3] and done.gone == () and done.doubted == ()


def test_a_nameless_space_beside_a_room_that_fits_neither_way_is_in_doubt():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 6.5)))
    assert areas(done) == [4.6, 4.3] and done.gone == () and done.doubted == (1,)


def test_a_space_that_would_make_two_rooms_whole_goes_to_neither():
    model, _ = held(*ring(3, 6), (0, 1.0, 2, 2.1), (0, 1.0, 3.9, 4))
    lines = opened(model)
    walls = list(model.walls.values())
    assert [round(r.area, 2) for r in empty_regions(walls, lines)] == [6.1, 5.6, 6.1]
    both = open_lines(walls, lines, (), print_at((2, 0.5, 11.6), (2, 5.5, 11.6)))
    assert areas(both) == [6.1, 5.6, 6.1] and both.doubted == (1,)
    one = open_lines(walls, lines, (), print_at((2, 0.5, 11.6), (2, 5.5, 6.2)))
    assert areas(one) == [11.7, 6.1] and one.doubted == ()


def test_a_room_that_two_spaces_would_make_whole_gets_neither():
    model, _ = held(*ring(3, 6), (0, 1.0, 2, 2.1), (0, 1.0, 3.9, 4))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 3, 11.6)))
    assert areas(done) == [6.1, 5.6, 6.1] and done.gone == () and done.doubted == (0, 2)


def test_a_bay_with_a_line_at_each_end_of_it_loses_both():
    model, _ = held(*ring(3, 3), (0, 1.0, 1.5, 1.6), (2.0, 3.0, 1.5, 1.6))
    lines = opened(model)
    assert len(lines) == 2                                              # each nib's end looks at the other's
    done = open_lines(list(model.walls.values()), lines, (), print_at((1.5, 0.5, 8.8)))
    assert areas(done) == [8.8]


def test_only_the_stretch_beside_that_room_goes():
    """The line crosses the room and a corridor behind a wall that stops short of it: past the crossing line it stays."""
    model, _ = held(*ring(6, 3), (0, 1.0, 1.5, 1.6))
    walls = list(model.walls.values())
    lines = [*opened(model), ClosingLine((3, 0), (3, 3), "open")]
    names = print_at((2, 0.5, 8.9), (5, 0.5, 4.65), (5, 2.5, 4.35))
    assert [round(r.area, 2) for r in empty_regions(walls, lines)] == [4.6, 4.65, 4.3, 4.35]
    done = open_lines(walls, lines, (), names)
    assert sorted(areas(done)) == [4.35, 4.65, 8.9]


@pytest.mark.parametrize("lean", [n / 700 for n in range(1, 60)])
def test_a_stretch_that_stays_still_parts_its_rooms_where_the_lines_lean(lean):
    model, _ = held(*ring(6, 3), (0, 1.0, 1.5, 1.6))
    walls = list(model.walls.values())
    lines = [ClosingLine((1.0, 1.55), (6, 1.55 + lean), "open"), ClosingLine((3 + lean, 0), (3 - lean / 3, 3), "open")]
    before = empty_regions(walls, lines)
    whole = sum(region_at(before, p).area for p in ((2, 0.5), (2, 2.7)))
    done = open_lines(walls, lines, (), print_at((2, 0.5, whole), (5, 0.5, 1.0), (5, 2.7, 1.0)))
    assert len(done.gone) == 1 and len(done.regions) == 3


@pytest.mark.parametrize("off", [0.0, 0.004, 0.009])
def test_a_pier_along_a_held_wall_is_offered_as_that_wall(off):
    """The pier stands in the corner; one of its sides runs on in the line of a wall that starts behind it."""
    model, q = held(*ring(3, 3), (0.5, 1.5, 1.0, 1.1))
    walls = list(model.walls.values())
    pier = Pier("P1", ((1.2, 0.8), (1.5 + off, 0.8), (1.5 + off, 1.5), (1.2, 1.5)))
    region = max(empty_regions(walls, (), (pier,)), key=lambda r: r.area)
    told = along_walls(region.loops, walls)
    if off:
        assert offer(model, q, region.loops).rule == "room-edge"
    answer = offer(model, q, told)
    assert answer.accepted, answer.message
    assert [lp[0].start for lp in told] == [lp[0].start for lp in region.loops]


def test_an_open_line_along_a_wall_names_the_wall_and_stays_open_past_it():
    """A wall 0.6 long stands 5 mm behind the line, over its middle."""
    model, q = held((-0.1, 3.1, -0.1, 0), (-0.1, 0, 0, 3), (3, 3.1, 0, 3), (1.0, 1.6, 3.005, 3.105))
    walls = list(model.walls.values())
    region, = empty_regions(walls, [ClosingLine((0, 3), (3, 3), "open")])
    assert offer(model, q, region.loops).rule == "room-edge"
    told = along_walls(region.loops, walls)
    top = [e for e in told[0] if e.kind != "wall" or e.id == walls[3].id]
    assert [(e.kind, round(g.length((e.start, e.end)), 3)) for e in top] == [("open", 1.4), ("wall", 0.6), ("open", 1.0)]
    assert offer(model, q, told).accepted


def test_edges_that_lie_along_no_wall_are_left_as_they_are():
    model, _ = held(*ring(3, 3), NIB)
    walls = list(model.walls.values())
    for r in empty_regions(walls, opened(model)):
        assert along_walls(r.loops, walls) == r.loops
