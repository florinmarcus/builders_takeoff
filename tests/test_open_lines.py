"""How far an "open between rooms" line goes, and edges that lie along a wall (W1.244, P280). Made-up plans in metres."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, RoomIn, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel.quantities import floor_area
from bim.bimmodel.regions import ClosingLine, Pier, empty_regions, free_ends, region_at
from bim.reader.job.doors import Swing
from bim.reader.job.open_lines import (
    Printed,
    Seen,
    Split,
    along_walls,
    no_length,
    not_held,
    open_lines,
    splits,
)

SRC = Source("made up", 1, "drawn by code")


def held(*boxes, assumed=()):
    """A BIM model with these walls held: x0, x1, y0, y1, each running along its longer side; `assumed`: places of those
    nobody drew."""
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    none = Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", none, none, SRC))
    for n, (x0, x1, y0, y1) in enumerate(boxes):
        a, b = (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))) if x1 - x0 > y1 - y0 else (
            ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))
        r = model.add_wall(WallIn(storey="00", face_a=a, face_b=b, external=False, status="existing", height=none,
                                  basis=Basis.ASSUMED if n in assumed else Basis.SCALED,
                                  question=q if n in assumed else None, source=SRC))
        assert r.accepted, r.message
    return model, q


def ring(x, y):
    """Four walls, 0.1 thick, round a space x by y with its corner at (0, 0)."""
    return [(-0.1, x + 0.1, -0.1, 0), (-0.1, x + 0.1, y, y + 0.1), (-0.1, 0, 0, y), (x, x + 0.1, 0, y)]


def opened(model):
    ends = [e for e in free_ends(model.walls.values()) if e.end]
    return [ClosingLine(e.start, e.end, "open", f"G{n}") for n, e in enumerate(ends, 1)]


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
    assert areas(done) == [8.9] and len(done.gone) == 1


def test_two_named_rooms_keep_the_line_between_them():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 4.6), (2, 2.5, 4.2)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 6.0), (2, 2.5, 2.9)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()


def test_a_room_that_fits_its_print_alone_keeps_its_line():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 4.6)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()


def test_a_nib_cuts_no_room_that_prints_one_name():
    """W1.336: nothing stands on the line, and nothing is printed on its other side."""
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, None)))
    assert areas(done) == [8.9] and len(done.gone) == 1 and done.joined == done.gone


@pytest.mark.parametrize("kind", ["open", "other", "assumed"])
def test_whatever_the_line_is_called_a_nib_cuts_no_room_that_prints_one_name(kind):
    model, _ = held(*ring(3, 3), NIB)
    lines = [ClosingLine(c.start, c.end, kind, c.id) for c in opened(model)]
    assert areas(open_lines(list(model.walls.values()), lines, (), print_at((2, 0.5, None)))) == [8.9]


def test_a_text_or_an_area_with_no_name_may_be_a_room_so_the_line_stays():
    model, _ = held(*ring(3, 3), NIB)
    names = print_at((2, 0.5, None))
    done = open_lines(list(model.walls.values()), opened(model), (), lambda r: replace(names(r), other=g.point_in((2, 2.5), r.points)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()


def test_an_opening_in_a_wall_keeps_its_line():
    model, _ = held(*ring(3, 3), (0, 1.0, 1.5, 1.6), (2.0, 3.0, 1.5, 1.6))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, None)))
    assert areas(done) == [4.55, 4.25]
    assert done.gone == ()


def test_a_hole_wider_than_two_door_leaves_is_no_opening_in_a_wall():
    model, _ = held(*ring(5, 3), (0, 1.0, 1.5, 1.6), (3.5, 5.0, 1.5, 1.6))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, None)))
    assert areas(done) == [14.75]


def test_two_named_rooms_with_nothing_between_them_are_one_space():
    model, _ = held(*ring(3, 3), (0, 0.9, 1.5, 1.6))
    walls, names = list(model.walls.values()), print_at((2, 0.5, None), (2, 2.5, None))
    assert areas(open_lines(walls, opened(model), (), names)) == [8.91]
    unsure = [ClosingLine(c.start, c.end, "assumed") for c in opened(model)]        # the AI does not say they are open to each other
    assert areas(open_lines(walls, unsure, (), names)) == [4.61, 4.3]


@pytest.mark.parametrize(("low", "high"), [(4.61, 4.3), (6.0, 2.9), (4.61, None), (None, 4.3)])
def test_a_printed_area_is_no_reason_to_part_an_open_space(low, high):
    """W1.349, Florin's rule: a space is bounded by walls. Each side may fit its own print to the last digit."""
    model, _ = held(*ring(3, 3), (0, 0.9, 1.5, 1.6))
    walls, names = list(model.walls.values()), print_at((2, 0.5, low), (2, 2.5, high))
    done = open_lines(walls, opened(model), (), names)
    assert areas(done) == [8.91] and done.joined == done.gone and len(done.gone) == 1
    for kind in ("other", "assumed"):                          # a screen, or the AI cannot tell: something may stand there
        assert areas(open_lines(walls, [replace(c, kind=kind) for c in opened(model)], (), names)) == [4.61, 4.3]


def test_a_named_space_and_a_nameless_one_open_to_each_other_are_one_whatever_is_printed():
    model, _ = held(*ring(3, 3), (0, 0.9, 1.5, 1.6))
    walls, lines = list(model.walls.values()), opened(model)
    for area in (4.61, 6.0):
        names = print_at((2, 0.5, area))
        assert areas(open_lines(walls, lines, (), names)) == [8.91]
        text = open_lines(walls, lines, (), lambda r, names=names: replace(names(r), other=g.point_in((2, 2.5), r.points)))
        assert areas(text) == [8.91]                           # a text no name was made of stands on the other side


@pytest.mark.parametrize("order", [1, -1])
def test_an_open_line_across_two_spaces_parts_each_by_the_opening_it_has_there(order):
    """A line 5 m long past the end of a wall that comes down to it: 3 m open on one side of that wall, 1.9 m on the other, where doors may stand."""
    model, _ = held(*ring(5, 3), (3.0, 3.1, 1.5, 3))
    lines = [ClosingLine((0, 1.5), (5, 1.5), "open", "G1")]
    done = open_lines(list(model.walls.values())[::order], lines, (), print_at((1, 0.5, 7.5), (1, 2.5, 4.5), (4, 2.5, 2.85)))
    assert sorted(areas(done)) == [2.85, 12.0]


def faces(x0, x1, y0, y1):
    return (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))) if x1 - x0 > y1 - y0 else (((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))


def shuts(hinge, shut, r=0.8):
    return Swing(hinge, r, (shut, (hinge[0], hinge[1] + r)), ())


@pytest.mark.parametrize("names", [((2, 0.5, 4.61), (2, 2.5, 4.3)), ((2, 0.5, None),)])
@pytest.mark.parametrize(("signs", "why"), [
    (Seen({"L1": faces(1, 2, 1.45, 1.65)}, (), 0.08), "L1"),                         # a wall along the line
    (Seen({"L1": faces(1.5, 2.9, 1.7, 1.8), "L2": faces(1.4, 1.5, 0, 3)}, (), 0.08), "L2"),     # one that crosses it from wall to wall
    (Seen({}, (shuts((1, 1.5), (1.8, 1.5)),), 0.08), "a door")])
def test_a_line_with_a_wall_seen_or_a_door_on_it_stays_and_is_named(names, signs, why):
    """W1.349: over 2 m and called open; or beside a space with no name."""
    model, _ = held(*ring(3, 3), (0, 0.9, 1.5, 1.6))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at(*names), seen=signs)
    assert areas(done) == [4.61, 4.3] and done.gone == ()
    kept, = done.kept
    assert (kept.line.id, kept.sides) == ("G1", (0, 1)) and why in kept.why


@pytest.mark.parametrize("signs", [
    Seen({"L1": faces(1, 2, 1.8, 1.9)}, (), 0.08),                                   # a wall beside the line
    Seen({"L1": faces(1.5, 1.6, 1.55, 2.6)}, (), 0.08),                              # it stands on the line and ends free: F-005's landing
    Seen({}, (shuts((1, 1.5), (1, 0.7)), shuts((1, 0.9), (1.8, 0.9))), 0.08)])       # doors that shut another way, or elsewhere
def test_a_wall_or_a_door_that_parts_nothing_there_is_no_sign(signs):
    model, _ = held(*ring(3, 3), (0, 0.9, 1.5, 1.6))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 4.61), (2, 2.5, 4.3)), seen=signs)
    assert areas(done) == [8.91] and done.kept == ()


@pytest.mark.parametrize(("hinge", "leaf", "walls", "stays"), [
    ((2, 1.5), 0.45, {}, False),                                                     # a bath's end: narrow, and hung on nothing
    ((2, 1.5), 0.8, {}, True),                                                       # a door in the middle of a wall nobody read
    ((1, 1.5), 0.45, {}, True),                                                      # a narrow leaf hung on the held wall's end
    ((2, 1.5), 0.45, {"L1": faces(1.9, 2.0, 1.5, 1.9)}, True)])                      # or on one that was seen and is not held
def test_a_curve_is_a_door_when_it_is_as_wide_as_one_or_hangs_on_a_wall(hinge, leaf, walls, stays):
    model, _ = held(*ring(3, 3), (0, 0.9, 1.5, 1.6))
    signs = Seen(walls, (shuts(hinge, (hinge[0] + leaf, 1.5), leaf),), 0.01)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 4.61), (2, 2.5, 4.3)), seen=signs)
    assert len(done.regions) == 1 + stays and [k.why for k in done.kept] == ["a door is drawn that shuts there"] * stays


@pytest.mark.parametrize("seen", [True, False])
def test_two_rooms_and_the_hall_below_them_whose_wall_was_refused_do_not_become_one(seen):
    """P-011's ground floor: the wall between the rooms and the hall was seen and refused, so the ends of the wall between the rooms and of a stub look on
    across the hall. The refused wall stands at the ends of both lines, square to them, and lies along neither."""
    model, _ = held(*ring(6, 6), (3, 3.1, 3.65, 6), (0, 1.0, 3.5, 3.65))
    walls = list(model.walls.values())
    lines = [ClosingLine((3.05, 3.65), (3.05, 0), "open", "G2")]
    names = print_at((1.5, 5, None), (4.5, 5, 17.3), (1.5, 1, None))
    done = open_lines(walls, lines, (), names, seen=Seen({
        "L1": (((1.0, 3.65), (6, 3.65)), ((1.0, 3.507), (6, 3.49)))} if seen else {}, (), 0.08))
    assert len(done.regions) == (2 if seen else 1) and len(done.kept) == seen


def test_two_spaces_with_a_sign_on_one_of_their_lines_stay_two():
    """Two ways round a wall that stands free, each over 2 m; a door on one of them."""
    model, _ = held(*ring(7, 3), (3.0, 4.0, 1.5, 1.6))
    walls, lines, names = list(model.walls.values()), opened(model), print_at((2, 0.5, None), (2, 2.5, None))
    left = open_lines(walls, lines, (), names, seen=Seen({}, (shuts((1, 1.5), (1.8, 1.5)),), 0.08))
    assert len(lines) == 2 and len(left.regions) == 2 and len(left.kept) == 1
    assert len(open_lines(walls, lines, (), names).regions) == 1


@pytest.mark.parametrize("signs", [Seen({}, (shuts((1.2, 1.5), (2, 1.5)),), 0.08), Seen({"L1": faces(1.1, 2.9, 1.5, 1.6)}, (), 0.08)])
def test_a_sign_keeps_the_line_also_where_the_print_fits_both_together(signs):
    """W1.349: a wrong pair may fit a print by chance, and a wall or a door stands there."""
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 8.9)), seen=signs)
    assert areas(done) == [4.6, 4.3] and done.gone == () and len(done.kept) == 1


def test_a_door_in_an_opening_keeps_its_line_where_the_print_fits_both_together():
    model, _ = held(*ring(3, 3), (0, 1.0, 1.5, 1.6), (1.8, 3.0, 1.5, 1.6))
    walls, names = list(model.walls.values()), print_at((2, 0.5, 8.8))
    done = open_lines(walls, opened(model), (), names, seen=Seen({}, (shuts((1, 1.55), (1.8, 1.55)),), 0.08))
    assert len(done.regions) == 2 and done.gone == () and done.kept
    assert len(open_lines(walls, opened(model), (), names).regions) == 1


def test_a_door_in_a_wall_one_can_walk_round_parts_nothing():
    """The two spaces meet at a doorway with its door, and past the wall's end over 2 m of open floor."""
    model, _ = held(*ring(7, 3), (0, 1.0, 1.5, 1.6), (1.8, 4.0, 1.5, 1.6))
    walls, names = list(model.walls.values()), print_at((2, 0.5, None), (2, 2.5, None))
    done = open_lines(walls, opened(model), (), names, seen=Seen({}, (shuts((1, 1.55), (1.8, 1.55)),), 0.08))
    assert len(done.regions) == 1 and done.kept == ()


def test_a_wall_seen_twice_is_no_wall_that_is_not_held():
    model, _ = held((0, 3, 1.5, 1.6))
    seen = {"double": faces(0.1, 3.1, 1.49, 1.61), "runs on": faces(2.5, 5, 1.5, 1.6)}
    assert list(not_held(seen, list(model.walls.values()))) == ["runs on"]


@pytest.mark.parametrize("strip", [(((1, 1), (1, 1)), ((1, 1.1), (1, 1.1))), (((1, 1), (1, 1)), ((1, 1.1), (3, 1.1))), (((1, 1), (3, 1)), ((3, 1.1), (1, 1.1)))])
def test_a_strip_of_no_length_is_no_wall_seen(strip):
    """Both faces, one face, or the line between them."""
    model, _ = held((0, 3, 1.5, 1.6))
    assert no_length(strip) and not no_length(faces(2.5, 5, 1.5, 1.6))
    assert not_held({"H10": strip}, list(model.walls.values())) == {}


def test_an_open_space_never_runs_out_through_a_missing_wall():
    """No wall on the right, and an open line stands there: outside is no space of ours, so that line stays."""
    model, _ = held((-0.1, 3.1, -0.1, 0), (-0.1, 3.1, 3, 3.1), (-0.1, 0, 0, 3), (0, 0.9, 1.5, 1.6))
    lines = [ClosingLine((0.9, 1.55), (3, 1.55), "open", "G1"), ClosingLine((3, 0), (3, 3), "open", "G2")]
    done = open_lines(list(model.walls.values()), lines, (), print_at((2, 0.5, 4.61), (2, 2.5, 4.3)))
    assert areas(done) == [8.91] and any(e.kind == "open" and round(e.start[0], 3) == round(e.end[0], 3) == 3 for e in done.regions[0].loops[0])


def test_a_named_cupboard_behind_a_gap_no_wider_than_its_doors_stays_a_room():
    """The front of the cupboard was not read: from its one nib to the wall there is room for doors."""
    model, _ = held(*ring(3, 3), (0, 1.2, 1.5, 1.6))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, None), (2, 2.5, None)))
    assert areas(done) == [4.59, 4.29] and done.gone == ()


def test_a_nameless_space_beside_a_room_short_of_its_print_goes_to_no_other():
    model, _ = held(*ring(3, 6), (0, 1.0, 2, 2.1), (0, 1.0, 3.9, 4))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 9.0), (2, 5.5, None)))
    assert areas(done) == [6.1, 5.6, 6.1] and done.gone == ()


@pytest.mark.parametrize("printed", [None, 2.0])
def test_only_the_stretch_two_spaces_share_goes_not_the_one_beside_a_third(printed):
    """An upright wall ends short of a line that runs right across. The upright's own line goes on over it, so the space below sees one
    long edge, with two spaces behind it: the nameless one joins, the named one with an area printed does not."""
    model, _ = held(*ring(4, 3), (2.4, 2.5, 1.7, 3))
    walls = list(model.walls.values())
    lines = [ClosingLine((0, 1.5), (4, 1.5), "open", "G1"), ClosingLine((2.45, 1.7), (2.45, 0), "open", "G2")]
    done = open_lines(walls, lines, (), print_at((3, 2.5, printed or 2.3)))
    assert sorted(areas(done)) == [2.26, 9.61]


@pytest.mark.parametrize("off", [0, 0.008])
@pytest.mark.parametrize("printed", [None, 8.76])
def test_two_nibs_that_face_each_other_a_hair_out_of_line_cut_no_room(off, printed):
    """Each has its own line to the other: two lines, 8 mm apart, and no space between them."""
    model, _ = held(*ring(3, 3), (0, 0.4, 1.5, 1.6), (2.6, 3, 1.5 + off, 1.6 + off))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, printed)))
    assert areas(done) == [8.92] and len(opened(model)) == 2


def test_a_glass_screen_drawn_there_is_never_taken():
    model, _ = held(*ring(3, 3))
    screen = [ClosingLine((0, 1.5), (3, 1.5), "other", "S1")]
    done = open_lines(list(model.walls.values()), [], (), print_at((2, 0.5, None)), screen)
    assert areas(done) == [4.5, 4.5] and done.gone == ()


def test_a_space_that_does_not_make_the_room_whole_stays_apart():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, 6.5)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()


def test_a_space_that_would_make_two_rooms_whole_goes_to_neither():
    model, _ = held(*ring(3, 6), (0, 1.0, 2, 2.1), (0, 1.0, 3.9, 4))
    lines = opened(model)
    walls = list(model.walls.values())
    assert [round(r.area, 2) for r in empty_regions(walls, lines)] == [6.1, 5.6, 6.1]
    both = open_lines(walls, lines, (), print_at((2, 0.5, 11.6), (2, 5.5, 11.6)))
    assert areas(both) == [6.1, 5.6, 6.1]
    one = open_lines(walls, lines, (), print_at((2, 0.5, 11.6), (2, 5.5, 6.2)))
    assert areas(one) == [11.7, 6.1]


def test_a_room_that_two_spaces_would_make_whole_gets_neither():
    model, _ = held(*ring(3, 6), (0, 1.0, 2, 2.1), (0, 1.0, 3.9, 4))
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 3, 11.6)))
    assert areas(done) == [6.1, 5.6, 6.1] and done.gone == ()


def test_a_bay_with_a_line_at_each_end_of_it_loses_both():
    model, _ = held(*ring(3, 3), (0, 1.0, 1.5, 1.6), (2.0, 3.0, 1.5, 1.6))
    lines = opened(model)
    assert len(lines) == 2                                              # each nib's end looks at the other's
    done = open_lines(list(model.walls.values()), lines, (), print_at((1.5, 0.5, 8.8)))
    assert areas(done) == [8.8]


def test_only_the_stretch_beside_that_room_goes():
    """The line crosses the room and a corridor behind a wall that stops short of it: past the crossing line it stays."""
    model, _ = held(*ring(2.8, 3), (0, 1.0, 1.5, 1.6))
    walls = list(model.walls.values())
    lines = [*opened(model), ClosingLine((1.9, 0), (1.9, 3), "assumed")]
    names = print_at((1.5, 0.5, 5.6), (2.5, 0.5, 1.4), (2.5, 2.5, 1.3))
    assert [round(r.area, 2) for r in empty_regions(walls, lines)] == [2.9, 1.4, 2.71, 1.3]
    done = open_lines(walls, lines, (), names)
    assert sorted(areas(done)) == [1.3, 1.4, 5.6]


@pytest.mark.parametrize("lean", [n / 700 for n in range(1, 60)])
def test_a_stretch_that_stays_still_parts_its_rooms_where_the_lines_lean(lean):
    model, _ = held(*ring(2.8, 3), (0, 1.0, 1.5, 1.6))
    walls = list(model.walls.values())
    lines = [ClosingLine((1.0, 1.55), (2.8, 1.55 + lean), "open"), ClosingLine((1.9 + lean, 0), (1.9 - lean / 3, 3), "assumed")]
    before = empty_regions(walls, lines)
    whole = sum(region_at(before, p).area for p in ((1.5, 0.5), (1.5, 2.7)))
    done = open_lines(walls, lines, (), print_at((1.5, 0.5, whole), (2.5, 0.5, 1.0), (2.5, 2.7, 1.0)))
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


def test_an_edge_with_no_length_goes_and_the_room_is_taken():
    """Two walls' corners rounded to the grid leave a scrap, which `room-closed` refuses with the whole room."""
    model, q = held(*ring(2, 2))
    region, = empty_regions(model.walls.values(), [])
    loop, = region.loops
    scrap = replace(loop[1], end=loop[1].start)
    broken = (loop[0], scrap, *loop[1:])
    assert offer(model, q, (broken,)).rule == "room-closed"
    mended = along_walls((broken,), list(model.walls.values()))
    assert mended == (loop,)
    assert offer(model, q, mended).accepted


def test_edges_that_lie_along_no_wall_are_left_as_they_are():
    model, _ = held(*ring(3, 3), NIB)
    walls = list(model.walls.values())
    for r in empty_regions(walls, opened(model)):
        assert along_walls(r.loops, walls) == r.loops


def split_up(model, lines, says):
    walls = list(model.walls.values())
    regions = empty_regions(walls, lines)
    return splits(regions, [along_walls(r.loops, walls) for r in regions], walls, says)


def rounded(found):
    return [Split(s.line, s.sides, s.marked, s.whole, s.area and round(s.area, 2)) for s in found]


def test_two_rooms_and_one_line_with_nothing_printed_are_both_marked_and_sure_together():
    model, _ = held(*ring(3, 3), NIB)
    assert rounded(split_up(model, opened(model), print_at((2, 0.5, None), (2, 2.5, None)))) == [
        Split("G1", (0, 1), (0, 1), (0, 1), 8.9)]


def test_three_rooms_and_two_lines_are_two_questions_and_only_the_three_are_sure():
    model, _ = held(*ring(3, 6), (0, 1.0, 2, 2.1), (0, 1.0, 3.9, 4))
    assert rounded(split_up(model, opened(model), print_at((2, 0.5, None), (2, 3, None), (2, 5.5, None)))) == [
        Split("G1", (0, 1), (0, 1), (0, 1, 2), 17.8), Split("G2", (1, 2), (1, 2), (0, 1, 2), 17.8)]


def test_a_printed_area_that_agrees_clears_its_own_side_only():
    """The line may still be 5% of the first room out, which can be much more of the second."""
    model, _ = held(*ring(3, 3), NIB)
    assert rounded(split_up(model, opened(model), print_at((2, 0.5, 4.6), (2, 2.5, None)))) == [
        Split("G1", (0, 1), (1,), (0, 1), 8.9)]


def test_printed_areas_on_both_sides_leave_nothing_to_mark():
    model, _ = held(*ring(3, 3), NIB)
    assert split_up(model, opened(model), print_at((2, 0.5, 4.6), (2, 2.5, 4.3))) == ()


def test_a_printed_area_that_disagrees_leaves_nothing_sure():
    model, _ = held(*ring(3, 3), NIB)
    assert split_up(model, opened(model), print_at((2, 0.5, 12.0))) == (Split("G1", (0, 1), (1,), (0, 1), None),)


def test_beside_a_wall_that_is_assumed_nothing_is_sure():
    model, _ = held(*ring(3, 3), NIB, assumed=(1,))
    assert split_up(model, opened(model), print_at()) == (Split("G1", (0, 1), (0, 1), (0, 1), None),)


def test_an_open_line_with_no_id_is_refused():
    model, _ = held(*ring(3, 3), NIB)
    with pytest.raises(ValueError, match="its own id"):
        split_up(model, [ClosingLine((1.0, 1.55), (3, 1.55), "open")], print_at())


def test_with_another_edge_assumed_nothing_is_sure_not_even_together():
    model, _ = held((-0.1, 3.1, -0.1, 0), (-0.1, 0, 0, 3), (3, 3.1, 0, 3), NIB)
    lines = [ClosingLine((1.0, 1.55), (3, 1.55), "open", "G1"), ClosingLine((0, 3), (3, 3), "assumed")]
    assert split_up(model, lines, print_at()) == (Split("G1", (0, 1), (0, 1), (0, 1), None),)


def test_an_open_line_with_no_closed_space_behind_it_marks_the_one_room():
    model, _ = held((-0.1, 3.1, -0.1, 0), (-0.1, 0, 0, 3), (3, 3.1, 0, 3))
    assert split_up(model, [ClosingLine((0, 3), (3, 3), "open", "G1")], print_at((1, 1, None))) == (Split("G1", (0,), (0,), (0,), None),)


def test_each_line_is_one_question_whatever_it_borders():
    """Two lines between the same two rooms; then one line with two rooms on its far side."""
    model, _ = held(*ring(3, 3), (1.0, 2.0, 1.5, 1.6))
    assert sorted(rounded(split_up(model, opened(model), print_at())), key=lambda s: s.line) == [
        Split("G1", (0, 1), (0, 1), (0, 1), 8.9), Split("G2", (0, 1), (0, 1), (0, 1), 8.9)]
    model, _ = held(*ring(3, 3), (1.4, 1.5, 1.55, 3.0))
    line = ClosingLine((0, 1.55), (3, 1.55), "open", "G1")
    assert rounded(split_up(model, [line], print_at())) == [Split("G1", (0, 1, 2), (0, 1, 2), (0, 1, 2), 8.86)]


def test_rooms_held_as_assumed_by_the_bim_model_give_an_assumed_floor():
    model, _ = held(*ring(3, 3), NIB)
    r = empty_regions(list(model.walls.values()), opened(model))[0]
    q = model.ask("where does the one end?", "00", ("RG1", "RG2")).id
    none = Value(None, Basis.MISSING, q)
    answer = model.add_room(RoomIn(storey="00", loops=r.loops, names=("A",), label_at=((0.5, 0.5),), ceiling="flat",
                                   height=none, source=SRC, outline_basis=Basis.ASSUMED, outline_question=q))
    assert answer.accepted, answer.message
    floor = floor_area(model, answer.id)
    assert (floor.basis, floor.question, round(floor.number, 2)) == (Basis.ASSUMED, q, round(r.area, 2))
