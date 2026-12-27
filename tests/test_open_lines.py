"""How far an "open between rooms" line goes, and edges that lie along a wall (W1.244, P280). Made-up plans in metres."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis, BimModel, RoomIn, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel.quantities import floor_area
from bim.bimmodel.regions import ClosingLine, Pier, empty_regions, free_ends, region_at
from bim.reader.job.open_lines import (
    Printed,
    Split,
    along_walls,
    one_room,
    open_lines,
    splits,
    stretches,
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


def test_nothing_printed_proves_nothing():
    model, _ = held(*ring(3, 3), NIB)
    done = open_lines(list(model.walls.values()), opened(model), (), print_at((2, 0.5, None)))
    assert areas(done) == [4.6, 4.3] and done.gone == ()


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


def split_up(model, lines, says):
    walls = list(model.walls.values())
    regions = open_lines(walls, lines, (), says).regions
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


# ---- W1.251: one room on both sides of an open line, said by the AI by id, and shown by the sheet -------------------------------

def sheet(*names, unplaced=()):
    """What the sheet prints, as (x, y, area or None), with every area told apart; `unplaced`: where texts stand that code cannot place."""
    def at(region):
        mine = [n for n in names if g.point_in(n[:2], region.points)]
        given = tuple(n[2] for n in mine if n[2] is not None)
        return Printed(len(mine), sum(given) if mine and len(given) == len(mine) else None, given,
                       sum(g.point_in(p, region.points) for p in unplaced))
    return at


def after(names, *words, boxes=(NIB,), size=(3, 3), unplaced=()):
    """The spaces' areas once each stretch, in the order code lists them, has its word."""
    model, _ = held(*ring(*size), *boxes)
    walls, first = list(model.walls.values()), open_lines(list(model.walls.values()), opened(model), (), sheet(*names, unplaced=unplaced))
    asked = stretches(first.regions)
    assert len(asked) == len(words)
    done = one_room(walls, first, (), sheet(*names, unplaced=unplaced), [(s.start, s.end) for s, w in zip(asked, words, strict=True) if w == "one room"])
    return areas(done), len(done.gone) - len(first.gone)


def test_a_nib_in_a_room_with_no_printed_area_cuts_nothing_when_the_ai_says_one_room():
    assert after([(2, 0.5, None)], "one room") == ([8.9], 1)


@pytest.mark.parametrize("names, word, why", [
    ([(2, 0.5, None)], "two rooms", "the AI says two rooms"),
    ([(2, 0.5, None)], "not sure", "the AI does not know"),
    ([(2, 0.5, None), (2, 2.5, None)], "one room", "two names printed: the sheet shows two rooms"),
    ([], "one room", "no name printed: the sheet shows nothing"),
    ([(2, 0.5, 4.5)], "one room", "the two together do not fit the area printed"),
    ([(2, 0.5, 4.6), (2, 2.5, 4.2)], "one room", "two names, each with its area"),
])
def test_the_line_stays_without_the_word_or_without_the_sheet(names, word, why):
    assert after(names, word) == ([4.6, 4.3], 0), why


def test_two_names_and_one_printed_area_that_the_whole_fits():
    assert after([(2, 0.5, 8.9), (2, 2.5, None)], "one room") == ([8.9], 1)


@pytest.mark.parametrize("names, unplaced, why", [
    ([(2, 0.5, None)], [(2, 2.5)], "it may be the name of the other side"),
    ([(2, 0.5, None)], [(1, 0.5)], "it may be a second name on the room's own side"),
    ([], [(2, 0.5)], "it is no name: the sheet shows none"),
    ([(2, 0.5, 8.9), (2, 2.5, None)], [(1, 2.5)], "the area fits, and it may still be another room's name"),
])
def test_a_text_code_cannot_place_keeps_the_line(names, unplaced, why):
    assert after(names, "one room", unplaced=unplaced) == ([4.6, 4.3], 0), why


TWO_NIBS = ((0, 1.0, 1.5, 1.6), (0, 1.0, 3.1, 3.2))           # 3 x 4.7 m in three pieces: 1.55 x 3, 1.6 x 3 and 1.55 x 3, less the nibs


def test_a_room_cut_twice_is_whole_when_its_name_is_on_one_side_of_every_stretch():
    names = [(2, 2.3, None)]                                   # printed in the middle piece
    assert after(names, "one room", "one room", boxes=TWO_NIBS, size=(3, 4.7)) == ([13.9], 2)
    assert after(names, "one room", "two rooms", boxes=TWO_NIBS, size=(3, 4.7)) == ([9.3, 4.6], 1)


def test_a_name_does_not_reach_through_a_piece_with_no_name():
    # F-005: a hall, a sliver and, past the sliver, a space of other rooms with no name read. Joined, they were one hall, held as sure
    assert after([(2, 0.5, None)], "one room", "one room", boxes=TWO_NIBS, size=(3, 4.7)) == ([9.3, 4.6], 1)


def test_a_text_code_cannot_place_keeps_its_own_piece_apart_and_what_stands_beside_it():
    three = dict(boxes=TWO_NIBS, size=(3, 4.7), unplaced=[(2, 4)])                             # the text stands in the last piece
    assert after([(2, 2.3, None)], "one room", "one room", **three) == ([9.3, 4.6], 1)         # the name in the middle: the first joins it
    assert after([(2, 0.5, None)], "one room", "one room", **three) == ([4.6, 4.7, 4.6], 0)    # the name in the first: the middle may be either's


def test_an_area_printed_for_the_whole_takes_every_piece_beside_it_or_none():
    assert after([(2, 2.3, 13.9)], "one room", "one room", boxes=TWO_NIBS, size=(3, 4.7)) == ([13.9], 2)
    assert after([(2, 2.3, 12.0)], "one room", "one room", boxes=TWO_NIBS, size=(3, 4.7)) == ([4.6, 4.7, 4.6], 0)


def test_a_piece_between_two_named_rooms_joins_neither():
    # said to be one room with both: then all three are one space with two names, and the sheet does not show that
    assert after([(2, 0.5, None), (2, 4, None)], "one room", "one room", boxes=TWO_NIBS, size=(3, 4.7)) == ([4.6, 4.7, 4.6], 0)


def test_a_stretch_with_no_word_at_its_place_stays():
    model, _ = held(*ring(3, 3), NIB)
    walls, names = list(model.walls.values()), sheet((2, 0.5, None))
    first = open_lines(walls, opened(model), (), names)
    (s,) = stretches(first.regions)
    moved = ((s.start[0], s.start[1] + 0.05), (s.end[0], s.end[1] + 0.05))
    assert areas(one_room(walls, first, (), names, [moved])) == [4.6, 4.3]


# ---- W1.252: the guards of W1.251, each with a plan that needs it ---------------------------------------------------------------

ISLAND = (1, 2, 1.5, 1.6)     # a piece of wall in the middle of the room, touching no other: a line runs from each of its ends


def test_two_lines_between_the_same_two_spaces_go_together_or_not_at_all():
    names = [(2, 0.5, None)]
    assert after(names, "one room", "one room", boxes=(ISLAND,)) == ([8.9], 2)
    assert after(names, "one room", "two rooms", boxes=(ISLAND,)) == ([4.6, 4.3], 0)
    assert after(names, "not sure", "one room", boxes=(ISLAND,)) == ([4.6, 4.3], 0)


def test_two_pieces_beside_the_named_one_join_it_only_if_the_line_between_them_is_one_room_too():
    three = dict(boxes=(ISLAND, (1.45, 1.55, 1.6, 2.3)))      # and a wall up from the island: every space touches both others
    names = [(2, 0.5, None)]
    assert after(names, "one room", "one room", "one room", **three) == ([8.83], 3)
    assert after(names, "one room", "one room", "not sure", **three) == ([4.6, 2.12, 2.12], 0)


def test_a_long_edge_that_faces_two_spaces_is_asked_about_as_two_stretches():
    model, _ = held(*ring(3, 3))
    lines = [ClosingLine((0, 1.5), (3, 1.5), "open", "G1"), ClosingLine((1, 1.5), (1, 3), "open", "G2")]
    regions = open_lines(list(model.walls.values()), lines, (), sheet()).regions
    assert [round(r.area, 2) for r in regions] == [4.5, 1.5, 3.0]                              # below, and the two above
    assert [(s.line, s.start, s.end, s.sides) for s in stretches(regions)] == [
        ("G1", (0, 1.5), (1, 1.5), (0, 1)), ("G1", (1, 1.5), (3, 1.5), (0, 2)), ("G2", (1, 1.5), (1, 3), (1, 2))]


@pytest.mark.parametrize("names, why", [
    ([(2, 0.5, None), (1, 0.5, None)], "two names in one piece: which of them reaches over the line?"),
    ([(2, 0.5, 8.9), (1, 0.5, 3.0)], "two areas in one piece: neither is known to be the whole"),
    ([(2, 0.5, 8.9), (2, 2.5, 4.3)], "the piece beside it prints its own area, though the first fits both together"),
])
def test_two_prints_are_never_one_room(names, why):
    assert after(names, "one room") == ([4.6, 4.3], 0), why


THREE_NIBS = (*TWO_NIBS, (0, 1.0, 4.7, 4.8))                   # 3 x 6.3 m in four pieces


def test_an_area_that_fits_does_not_take_a_piece_which_another_printed_area_may_claim():
    four, says = dict(boxes=THREE_NIBS, size=(3, 6.3)), ["one room"] * 3
    assert after([(2, 2.3, 14.0)], *says, **four) == ([14.0, 4.6], 2)                          # the second piece's area fits the first three
    assert after([(2, 2.3, 14.0), (2, 5.5, 4.6)], *says, **four) == ([4.6, 4.7, 4.7, 4.6], 0)  # the last prints its own, beside the third


@pytest.mark.parametrize("move, cut", [
    (lambda p, q: (q, p), 1),                                  # the same stretch, its ends the other way round
    (lambda p, q: (p, (q[0] - 0.5, q[1])), 0),                 # one end the same, the other not: another stretch
    (lambda p, q: ((p[0] - 0.5, p[1]), q), 0),
])
def test_a_word_is_for_the_stretch_with_both_its_ends(move, cut):
    model, _ = held(*ring(3, 3), NIB)
    walls, names = list(model.walls.values()), sheet((2, 0.5, None))
    first = open_lines(walls, opened(model), (), names)
    (s,) = stretches(first.regions)
    assert len(one_room(walls, first, (), names, [move(s.start, s.end)]).gone) == cut


def test_what_went_before_stays_listed_and_what_is_left_is_told():
    model, _ = held(*ring(3, 6.3), *THREE_NIBS)                # the area takes the first line, the word the third
    walls, names = list(model.walls.values()), sheet((2, 0.5, 9.3), (2, 4, None))
    first = open_lines(walls, opened(model), (), names)
    done = one_room(walls, first, (), names, [(s.start, s.end) for s in stretches(first.regions)][1:])
    assert (len(first.gone), len(done.gone)) == (1, 2) and done.gone[0] == first.gone[0]
    (left,) = done.lines
    assert (left.start, left.end) == (pytest.approx((1, 3.15)), pytest.approx((3, 3.15)))
