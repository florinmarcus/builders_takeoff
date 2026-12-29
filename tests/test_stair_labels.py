"""A stair measured off the lines the AI names (W1.326). Every case is a small plan drawn here in metres with made-up sizes; no firm's sheet, no AI: the test says
what the AI would. Design: architecture/design/bim-reader-job.md, "Stairs and their openings"."""
from __future__ import annotations

import math

import pytest

pytest.importorskip("numpy")  # needs the bim dependency group: uv sync --group bim
from bim.bimmodel import geometry as g  # noqa: E402
from bim.reader.job.stair_labels import (  # noqa: E402
    CORNER,
    CROSS,
    CUT,
    END,
    FEW,
    HIDDEN,
    LEFT,
    LOOKS,
    MISSING,
    NEXT,
    NOT,
    OFF,
    RAIL,
    ROW,
    SIDE,
    SIGN,
    TREAD,
    UNSURE,
    TWO,
    WIDTH,
    once,
    read,
    settle,
)
from bim.reader.job.stair_lines import Offered, Place, curves, offered, places, rows  # noqa: E402
from tests.test_stairs import arrow, curved, dashes, flight, side_flight, turned, winders  # noqa: E402


def at(treads, others=()):
    """A place with these lines in it, and what the AI says: the first are treads, the others what is given with them."""
    lines = [*((t, TREAD) for t in treads), *others]
    pts = [p for t in treads for p in t]
    box = min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)
    return Place(box, tuple(Offered(f"L{i + 1}", tuple(s)) for i, (s, _) in enumerate(lines))), {f"L{i + 1}": w for i, (_, w) in enumerate(lines)}


def looked(treads, others=(), more=()):
    got, = every(treads, others, more)
    return got


def every(treads, others=(), more=()):
    place, said = at(treads, others)
    return read(place, said, [*treads, *(s for s, _ in others), *more])


# ---- the outline off the lines named --------------------------------------------------------------------------------

@pytest.mark.parametrize("by", [0, 17, 90, 225])
def test_a_straight_flight_is_measured_from_its_first_tread_to_its_last(by):
    r = looked(turned(flight(rails=False), by))
    assert r.doubts == () and r.stair.area == pytest.approx(9 * 0.25 * 0.9, abs=1e-6)


def test_the_order_the_lines_come_in_does_not_matter():
    lines = flight(7, rails=False)
    assert looked(lines[3:] + lines[:3][::-1]).stair.area == pytest.approx(6 * 0.25 * 0.9)


def test_a_tread_with_its_nosing_is_one_tread_and_the_one_that_keeps_the_going_counts():
    r = looked(flight(6, rails=False) + [((0, i * 0.25 + 0.04), (0.9, i * 0.25 + 0.04)) for i in range(5)])
    assert r.doubts == () and len(r.stair.treads) == 6 and r.stair.area == pytest.approx(5 * 0.25 * 0.9, rel=0.04)


def test_the_two_pieces_of_a_tread_broken_by_a_rail_are_one():
    whole = [t for t in flight(6, rails=False) if t[0][1] != 0.5]
    assert looked(whole + [((0, 0.5), (0.4, 0.5)), ((0.45, 0.5), (0.9, 0.5))]).stair.area == pytest.approx(5 * 0.25 * 0.9)


def test_two_flights_side_by_side_are_not_one_wide_one_when_a_side_runs_between_them():
    up, down = flight(5, rails=False), flight(5, at=(0.95, 0.0), rails=False)
    wall = ((0, 1.9), (1.85, 1.9))
    r = looked(up + down, [(((0.925, 0.0), (0.925, 1.0)), SIDE), (wall, SIDE)])
    assert r.doubts == () and len(r.stair.flights) == 2
    assert g.shoelace_area(r.stair.outline) == pytest.approx(1.9 * 1.85, rel=0.02)


def test_a_tread_cut_short_goes_on_at_full_width():
    r = looked([*flight(6, 0.25, 1.0, rails=False), ((0.0, 1.5), (0.7, 1.5)), ((0.0, 1.75), (0.3, 1.75))], [(((-0.05, 1.95), (1.05, 1.27)), CUT)])
    assert r.doubts == () and r.stair.area == pytest.approx(7 * 0.25 * 1.0, abs=1e-6)


def test_a_line_that_runs_on_past_the_side_counts_at_the_flights_width():
    lines = flight(6, rails=False)
    assert looked([*lines[:-1], ((0.0, 1.25), (2.4, 1.25))]).stair.area == pytest.approx(5 * 0.25 * 0.9)


def test_winders_between_two_flights_take_the_square_corner():
    r = looked(flight(5, 0.25, 0.95, rails=False) + winders(2, (0, 1.0)) + side_flight(5, 0.25, 0.95, (0, 1.0)))
    assert r.doubts == () and r.stair.area == pytest.approx(0.95 * 2.0 + 0.95 * 0.95, rel=0.02)


def test_a_curved_flight_is_one_stair():
    r = looked(curved())
    assert r.doubts == () and r.stair.area == pytest.approx(math.pi * (2.3 ** 2 - 1.2 ** 2) * 64 / 360, rel=0.01)


# ---- the names against the rhythm: a doubt --------------------------------------------------------------------------

def test_fewer_than_four_treads_are_no_stair():
    r = looked(flight(3, rails=False))
    assert r.stair is None and r.doubts == (FEW,)


def test_a_tread_not_named_leaves_a_gap():
    r = looked([t for t in flight(8, rails=False) if t[0][1] != 1.0])
    assert r.doubts == (MISSING,)


def test_a_wall_named_a_tread_fits_no_step():
    assert LEFT in looked([*flight(8, rails=False), ((-0.2, 0.0), (-0.2, 1.75))]).doubts
    assert looked([*flight(8, rails=False), ((-0.9, 0.0), (-0.9, 1.75))]).doubts == ()       # not beside it: W1.345


def test_goings_that_are_not_alike():
    assert OFF in looked([((0, y), (0.9, y)) for y in (0, 0.25, 0.5, 0.75, 1.0, 1.4)]).doubts


@pytest.mark.parametrize("word, doubt", [(NOT, True), (UNSURE, True), (CUT, True), (RAIL, False)])
def test_a_line_where_the_next_tread_should_be_that_is_called_something_else(word, doubt):
    assert (NEXT in looked(flight(6, rails=False), [(((0, 1.5), (0.9, 1.5)), word)]).doubts) == doubt


def test_the_edge_of_the_floor_a_little_further_on_is_no_next_tread():
    assert looked(flight(6, rails=False), [(((0, 1.65), (0.9, 1.65)), NOT)]).doubts == ()


def test_a_long_line_of_the_building_there_is_no_next_tread():
    assert looked(flight(6, rails=False), [(((-3, 1.5), (4, 1.5)), NOT)]).doubts == ()


def test_one_line_through_two_flights_is_a_tread_of_each_and_what_runs_on_past_them_is_none():
    up, down = flight(5, rails=False), flight(5, at=(1.0, 0.0), rails=False)
    rail = [((x, 0.0), (x, 0.9)) for x in (0.93, 0.97)]       # it stops at a post, 0.1 m short of the last tread
    r = looked([*up[:-1], *down[:-1], ((0.0, 1.0), (4.0, 1.0))], [*((s, RAIL) for s in rail), (((1.92, 0), (1.92, 1.9)), SIDE), (((0, 1.9), (1.9, 1.9)), SIDE)])
    assert r.doubts == () and [len(f) for f in r.stair.flights] == [5, 5]


def test_a_line_drawn_twice_is_not_joined_to_what_runs_on_past_the_side():
    lines = flight(6, rails=False)
    r = looked([*lines, ((0.0, 1.25), (4.0, 1.25))], [(((0.9, 0.0), (0.9, 1.25)), SIDE)])
    assert r.doubts == () and r.stair.area == pytest.approx(5 * 0.25 * 0.9)


def test_treads_cut_from_both_sides_of_a_zigzag_are_one_flight():
    whole = flight(9, rails=False)
    zigzag = [((-0.05, 0.6), (0.45, 0.85)), ((0.45, 0.85), (0.4, 1.2)), ((0.4, 1.2), (0.95, 1.4))]
    parts = [((0.0, 0.75), (0.24, 0.75)), ((0.44, 1.0), (0.9, 1.0)), ((0.5, 1.25), (0.9, 1.25))]
    r = looked([*whole[:3], *parts, *whole[6:]], [(s, CUT) for s in zigzag])
    assert r.doubts == () and r.stair.area == pytest.approx(8 * 0.25 * 0.9)


def test_the_rounded_end_of_the_first_step_is_no_tread_left_over():
    place, said = at(flight(6, rails=False))
    curl = Offered("L99", tuple((0.9 + 0.1 * math.sin(math.radians(a)), 0.1 - 0.1 * math.cos(math.radians(a))) for a in range(0, 200, 20)))
    r, = read(Place(place.box, (*place.lines, curl)), {**said, "L99": TREAD}, flight(6, rails=False))
    assert r.doubts == ()


def test_a_wider_first_step_does_not_make_the_next_ones_narrower():
    lines = flight(9, 0.25, 1.15, rails=False)
    r = looked([((0, 0), (1.22, 0)), *lines[1:7], ((0, 1.75), (0.5, 1.75)), ((0, 2.0), (0.12, 2.0))])
    assert r.stair.area == pytest.approx(2.0 * 1.15, rel=0.02)


def test_treads_of_two_lengths_with_no_side_between_do_not_say_the_width():
    lines = flight(8, rails=False)
    assert WIDTH in looked([((0, 0), (1.05, 0)), *lines[1:]]).doubts


def test_no_two_treads_alike_in_width():
    assert WIDTH in looked([((0, i * 0.25), (1.5 - 0.2 * i, i * 0.25)) for i in range(5)]).doubts


def test_an_outline_that_crosses_itself_is_no_stair():
    fan = [turned([((-1.3, i * 0.23), (1.3, i * 0.23))], i * 12, (0, i * 0.23))[0] for i in range(5)]      # each runs over the end of the one before
    r = looked(fan)
    assert r.stair is None and r.doubts == (CROSS,)


# ---- two looks ------------------------------------------------------------------------------------------------------

def both(treads, others=(), change=None, more=()):
    found, = all_of(treads, others, change, more)
    return found


def all_of(treads, others=(), change=None, more=()):
    place, said = at(treads, others)
    return settle(place, [said, {**said, **(change or {})}], [*treads, *(s for s, _ in others), *more])


def test_two_looks_that_agree_and_a_sign_make_both_sure():
    f = both(flight(rails=False), more=arrow())
    assert f.is_stair and f.outline_sure and f.doubts == ()


def test_two_looks_that_differ_are_a_question_about_the_outline_not_about_the_stair():
    f = both(flight(rails=False), change={"L10": UNSURE}, more=arrow())
    assert f.is_stair and not f.outline_sure and LOOKS in f.doubts


def test_a_look_that_sees_no_stair_makes_the_stair_itself_a_question():
    f = both(flight(rails=False), change={f"L{i}": NOT for i in range(1, 11)}, more=arrow())
    assert not f.is_stair and not f.outline_sure and LOOKS in f.doubts


def test_lines_named_treads_with_no_sign_on_the_sheet_are_a_question():
    f = both(flight(rails=False))
    assert not f.is_stair and not f.outline_sure and f.doubts == (SIGN,)


def test_no_treads_in_either_look_and_no_sign_is_no_stair():
    boards = flight(rails=False)
    place, said = at(boards)
    assert settle(place, [dict.fromkeys(said, NOT)] * 2, boards) == []


def test_no_treads_in_either_look_where_code_is_sure_is_a_question():
    treads = flight()
    place, said = at(treads)
    f, = settle(place, [dict.fromkeys(said, NOT)] * 2, treads + arrow())
    assert f.stair is not None and not f.is_stair and not f.outline_sure and f.doubts == (FEW,)


def test_one_look_is_not_enough():
    treads = flight(rails=False)
    place, said = at(treads)
    assert not settle(place, [said], treads + arrow())[0].outline_sure


# ---- the lines offered ----------------------------------------------------------------------------------------------

def test_a_place_holds_the_stairs_lines_with_an_id_each_and_no_hatch():
    hatch = [((-0.4, y / 20), (-0.1, y / 20 + 0.3)) for y in range(40)]
    p, = places(flight() + arrow() + hatch)
    assert [o.id for o in p.lines] == [f"L{i + 1}" for i in range(len(p.lines))]
    got = {tuple(sorted(o.points)) for o in p.lines}
    assert {tuple(sorted(s)) for s in flight()} <= got and not {tuple(sorted(s)) for s in hatch} & got


def test_a_flight_cut_short_from_its_second_tread_is_a_place():
    short = [((0, 0), (0.9, 0)), ((0, 0.25), (0.9, 0.25)), ((0, 0.5), (0.55, 0.5)), ((0, 0.75), (0.25, 0.75))]
    assert len(places([*short, ((-0.05, 0.98), (1.0, 0.18))])) == 1


def test_a_dashed_line_is_offered_as_one():
    assert len(rows(dashes(((0, 0), (0.99, 0.3))))) == 1


def test_a_line_broken_at_a_string_between_two_flights_is_two():
    string = ((0.95, -1), (0.95, 1))
    assert len(rows([((0, 0), (0.9, 0)), ((1.0, 0), (1.9, 0)), string])) == 3
    assert len(rows([((0, 0), (0.9, 0)), ((1.0, 0), (1.9, 0))])) == 1


def test_a_curve_drawn_in_pieces_is_one_line_and_a_square_corner_is_not():
    arc = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 91, 10)]
    bent, rest = curves([*zip(arc, arc[1:], strict=False), ((3, 0), (4, 0)), ((4, 0), (4, 1))])
    assert len(bent) == 1 and len(bent[0]) == 10 and len(rest) == 2


def test_a_walls_filling_is_not_offered():
    crossed = [(((i % 2) * 0.2 + 2.0, i * 0.2), ((i % 2) * -0.2 + 2.2, i * 0.2 + 0.2)) for i in range(12)]
    got = offered(flight() + crossed, (0, 0, 0.9, 2.25))
    assert len(got) == len(flight())


# ---- words and steps that do not agree at all: asked about, never dropped (the review of W1.326) ------------------

def test_lines_called_tread_that_make_no_row_are_a_question():
    treads = [((0, y), (0.9, y)) for y in (0.0, 0.25, 3.0, 3.25, 6.0, 6.25)]
    place, said = at(treads)
    f, = settle(place, [said, said], treads)
    assert (f.stair, f.is_stair, f.outline_sure) == (None, False, False) and ROW in f.doubts


def test_one_look_that_names_them_is_enough_for_the_question():
    treads = [((0, y), (0.9, y)) for y in (0.0, 0.25, 3.0, 3.25, 6.0, 6.25)]
    place, said = at(treads)
    assert ROW in settle(place, [dict.fromkeys(said, NOT), said], treads)[0].doubts


def test_an_outline_that_crosses_itself_in_both_looks_is_a_question(monkeypatch):
    treads = flight(6, rails=False)
    place, said = at(treads)
    monkeypatch.setattr("bim.reader.job.stairs._crosses", lambda ring: True)
    f, = settle(place, [said, said], treads)
    assert f.stair is None and not f.is_stair and CROSS in f.doubts


def test_three_lines_called_tread_name_no_flight():
    treads = flight(6, rails=False)
    place, said = at(treads)
    said = {i: TREAD if n < 3 else NOT for n, i in enumerate(said)}
    assert settle(place, [said, said], treads) == []


# ---- W1.345: as many stairs as the treads make rows ------------------------------------------------------------------

WALL = [(((1.2, -0.5), (1.2, 2.6)), NOT)]


def two(x=1.5, n=6):
    return flight(9, rails=False) + flight(n, at=(x, 0.0), rails=False)


def test_two_stairs_in_one_place_are_two_each_with_its_own_outline():
    a, b = every(two(), WALL)
    assert a.doubts == b.doubts == ()
    assert [r.stair.area for r in (a, b)] == pytest.approx([8 * 0.25 * 0.9, 5 * 0.25 * 0.9])


def test_a_doubt_on_one_stair_is_not_a_doubt_on_the_other():
    a, b = every([t for t in two(n=8) if t != ((1.5, 1.0), (2.4, 1.0))], WALL)
    assert a.doubts == () and b.doubts == (MISSING,)


def test_a_line_left_over_is_a_doubt_on_the_stair_it_stands_beside_alone():
    a, b = every([*two(), ((2.5, 0.0), (2.5, 1.2))], WALL)
    assert a.doubts == () and b.doubts == (LEFT,)


def test_two_rows_with_nothing_drawn_between_their_ends_may_be_one_stair():
    up, on = flight(8, rails=False), flight(6, at=(0.0, 3.15), rails=False)
    assert [TWO in r.doubts for r in every(up + on)] == [True, True]
    assert [r.doubts for r in every(up + on, [(((-0.2, 2.4), (1.1, 2.4)), NOT)])] == [(), ()]


def test_each_stair_has_its_own_sign_and_its_own_answer():
    a, b = all_of(two(), WALL, more=arrow())
    assert (a.is_stair, a.outline_sure, b.is_stair, b.doubts) == (True, True, False, (SIGN,))


def test_a_stair_one_look_alone_sees_is_a_question_and_the_other_stays_sure():
    a, b = all_of(two(), WALL, change={f"L{i}": NOT for i in range(10, 16)}, more=arrow() + arrow(6, x=1.95))
    assert a.outline_sure and not b.is_stair and LOOKS in b.doubts and b.stair.area == pytest.approx(5 * 0.25 * 0.9)


def test_a_second_row_one_look_sees_on_a_stair_of_both_is_that_stairs_doubt(monkeypatch):
    treads = flight(rails=False)
    place, said = at(treads)
    whole, = read(place, said, treads + arrow())
    part, = read(*at(treads[:6]), treads)
    looks = iter([[whole], [whole, part]])
    monkeypatch.setattr("bim.reader.job.stair_labels.read", lambda *a: next(looks))
    f, = settle(place, [said, said], treads + arrow())
    assert f.is_stair and f.doubts == (LOOKS,) and not f.outline_sure


def test_four_lines_left_that_make_no_row_are_a_question_of_their_own():
    far = [((3.0, y), (3.9, y)) for y in (0.0, 1.5, 3.0, 4.5)]
    a, b = all_of(flight(rails=False) + far, more=arrow())
    assert a.outline_sure and b.stair is None and b.doubts == (ROW,) and b.box == (3.0, 0.0, 3.9, 4.5)


AROUND = [((x, y), (x + 0.9, y)) for x, y in ((-1.4, 0.2), (1.4, 0.7), (-1.4, 1.7), (1.4, 2.2))]      # on both sides of the flight, none within 0.3 m of it


def test_treads_that_make_no_row_round_a_sure_stair_are_a_question_too():
    a, b = all_of(flight(rails=False) + AROUND, more=arrow())
    assert a.outline_sure and b.stair is None and b.doubts == (ROW,)


def test_the_same_from_the_place_beside_it():
    treads, drawn = flight(rails=False), flight(rails=False) + AROUND + arrow()
    (home, said), (away, others) = at(treads), at(AROUND)
    mine, theirs = settle(home, [said, said], drawn), settle(away, [others, others], drawn)
    lost, = (f for f in theirs if f.stair is None)
    assert once([(home, mine), (away, theirs)]) == [*mine, lost]


def test_treads_of_a_stair_held_that_make_no_row_from_the_place_beside_it_are_no_second_question():
    treads = flight(rails=False)
    (home, said), (away, some) = at(treads), at([treads[k] for k in (0, 5, 9)] + [((0.0, 0.62), (0.9, 0.62))])
    mine, theirs = settle(home, [said, said], treads + arrow()), settle(away, [some, some], treads)
    assert once([(home, mine), (away, theirs)]) == mine


def test_a_stair_seen_from_the_place_beside_it_is_held_once():
    treads = flight(rails=False)
    home, said = at(treads)
    away = Place((2.0, 0.0, 3.0, 2.0), home.lines)
    mine, theirs = (settle(p, [said, said], treads + arrow()) for p in (home, away))
    assert once([(away, theirs), (home, mine)]) == mine and len(mine) == 1
    assert once([(away, theirs)]) == theirs


# ---- the row that breaks off -----------------------------------------------------------------------------------------

def back_and_up(far):
    """Two flights beside each other with a half landing past them, closed by `far`."""
    return every(flight(5, rails=False) + flight(5, at=(1.0, 0.0), rails=False), [(((0.95, 0.0), (0.95, 1.05)), SIDE), *far])


def test_a_landing_closed_by_a_wall_drawn_in_pieces_round_a_window():
    r, = back_and_up([(((-0.1, 1.9), (0.5, 1.9)), NOT), (((0.5, 1.94), (1.4, 1.94)), NOT), (((1.4, 1.9), (2.0, 1.9)), NOT)])
    assert len(r.stair.flights) == 2 and r.stair.area == pytest.approx(1.9 * 1.9, rel=0.03)


def test_a_whole_line_closes_a_landing_before_the_pieces_nearer_to_it_and_the_stairs_side_before_both():
    pieces = [(((-0.1, 1.6), (0.7, 1.6)), NOT), (((1.2, 1.6), (2.0, 1.6)), NOT)]
    shelf, wall = ((0.0, 1.8), (1.9, 1.8)), ((-0.1, 1.9), (2.0, 1.9))
    assert [back_and_up([*pieces, *more])[0].stair.area for more in ([(wall, NOT)], [(shelf, NOT), (wall, SIDE)])] == pytest.approx([1.9 * 1.9] * 2, rel=0.03)


def test_a_landing_closed_by_nothing_but_a_cupboard_is_in_doubt():
    r, = back_and_up([(((0.1, 1.8), (1.8, 1.8)), NOT)])
    assert len(r.stair.flights) == 2 and CORNER in r.doubts


def test_a_tread_as_long_as_the_others_but_shifted_does_not_make_the_flight_lean():
    lines = flight(6, rails=False)
    r = looked([*lines[:2], ((-0.08, 0.5), (0.82, 0.5)), *lines[3:]])
    assert r.stair.area == pytest.approx(5 * 0.25 * 0.9) and {round(p[0], 3) for p in r.stair.outline} == {0.0, 0.9}


def test_a_landing_closed_on_a_part_of_it_only_is_not_closed():
    assert len(back_and_up([(((-0.1, 1.9), (0.5, 1.9)), NOT)])) == 2


def test_a_tread_in_two_pieces_with_the_cut_line_in_the_wide_gap_between_them_is_one():
    whole = [t for t in flight(8, rails=False) if t[0][1] != 0.75]
    r = looked([*whole, ((0.0, 0.75), (0.25, 0.75)), ((0.6, 0.75), (0.9, 0.75))], [(((0.3, 0.6), (0.55, 0.9)), CUT)])
    assert r.doubts == () and r.stair.area == pytest.approx(7 * 0.25 * 0.9)


def test_the_treads_of_two_flights_beside_each_other_stay_two_with_the_cut_line_between_them():
    up, down = flight(8, rails=False), flight(8, at=(1.0, 0.0), rails=False)
    cut = (((0.7, 0.6), (1.2, 1.15)), CUT)
    short = [((0.0, 0.75), (0.8, 0.75)), ((1.0, 0.75), (1.9, 0.75)), ((0.0, 1.0), (0.9, 1.0)), ((1.1, 1.0), (1.9, 1.0))]
    whole = [t for t in up + down if t[0][1] not in (0.75, 1.0)]
    for between in ([], [(((0.95, 0.0), (0.95, 1.75)), SIDE)]):
        r = every([*whole, *short], [cut, *between])
        assert len(r) == 2 and [x.stair.area for x in r] == pytest.approx([7 * 0.25 * 0.9] * 2, rel=0.02)


def test_a_tread_drawn_in_one_line_with_the_side_of_the_flight_beside_it():
    down = [((x, 0.0), (x, 0.9)) for x in (0.0, -0.25, -0.5, -0.75, -1.0)]               # it goes to the left, its upper side runs on as a tread of the next
    up = [((0.05, y), (0.95, y)) for y in (1.15, 1.4, 1.65, 1.9)]
    long = ((-1.0, 0.9), (0.95, 0.9))
    r, *more = every([*down, *up, long])
    assert LEFT not in r.doubts and any(math.dist(*t) == pytest.approx(0.95, abs=0.06) and t[0][1] == pytest.approx(0.9) for x in (r, *more) for t in x.stair.treads)


def test_a_line_that_is_the_side_all_along_and_is_called_a_tread_is_no_doubt():
    r = looked([*flight(8, rails=False), ((0.9, 0.0), (0.9, 1.75))])
    assert r.doubts == () and r.stair.area == pytest.approx(7 * 0.25 * 0.9)


def test_treads_drawn_up_to_a_handrail_go_on_to_the_side_past_it():
    rail, side = ((0.9, 0.0), (0.9, 1.75)), ((0.98, -0.2), (0.98, 1.75))
    assert looked(flight(8, rails=False), [(rail, RAIL), (side, SIDE)]).stair.area == pytest.approx(7 * 0.25 * 0.98)
    assert looked(flight(8, rails=False), [(rail, SIDE), (side, SIDE)]).stair.area == pytest.approx(7 * 0.25 * 0.9)
    assert looked(flight(8, rails=False), [(rail, RAIL), (side, NOT)]).stair.area == pytest.approx(7 * 0.25 * 0.9)


def test_past_the_cut_line_a_flight_goes_on_to_its_last_step():
    lines, both_sides = [*flight(5, rails=False), ((0.0, 2.5), (0.9, 2.5))], [(((x, 0.0), (x, 2.5)), SIDE) for x in (0.0, 0.9)]
    cut = [(((-0.1, 1.1), (1.0, 1.4)), CUT)]
    r = looked(lines, both_sides + cut)
    assert r.doubts == () and r.stair.area == pytest.approx(2.5 * 0.9)
    assert [looked(lines, o).doubts for o in (both_sides, both_sides[:1] + cut)] == [(LEFT,), (LEFT,)]


def test_a_flight_stopped_by_the_cut_line_whose_two_sides_run_on_is_in_doubt_unless_another_fills_the_way():
    cut, lines = (((-0.1, 1.1), (1.0, 1.4)), CUT), flight(5, rails=False)
    sides = [[(((x, 0.0), (x, 1.0 + by)), SIDE) for x in (0.0, 0.9)] for by in (0.2, 1.5)]
    assert [looked(lines, [*s, cut]).doubts for s in sides] == [(), (HIDDEN,)]
    assert looked(lines, [sides[1][0], cut]).doubts == ()                                # one side alone may be a wall
    a, b = every([*lines, *side_flight(6, 0.25, 0.9, (1.0, 1.55))], [*sides[1], cut])
    assert HIDDEN not in a.doubts + b.doubts


# ---- winders and their corner --------------------------------------------------------------------------------------

def foot(k=2, last=()):
    """A flight up the page with `k` winders past its top, and what else is drawn there."""
    return every(flight(6, 0.25, 0.95, rails=False) + winders(k, (0, 1.25)), last)


CLOSED = [(((0.95, 0.0), (0.95, 2.2)), SIDE), (((0.95, 2.2), (0.0, 2.2)), SIDE)]


def test_winders_at_an_end_stop_at_the_line_square_to_the_flight_whatever_it_is_called():
    r, = foot(last=[*CLOSED, (((0.0, 1.25), (0.0, 2.2)), SIDE)])
    assert r.doubts == () and r.stair.area == pytest.approx(0.95 * 2.2, rel=0.02)


def test_winders_that_stop_on_a_slanted_line_are_in_doubt():
    r, = foot(last=CLOSED)
    assert END in r.doubts


@pytest.mark.parametrize("lean", [12, 20, 30, 45])
def test_a_slanted_first_step_beside_a_wall_that_runs_on_is_a_question_and_not_a_corner(lean):
    a = math.radians(lean)
    slanted = ((0.0, 1.5), (0.95 * math.cos(a), 1.5 + 0.95 * math.sin(a)))
    walls = [(((x, 0.0), (x, 3.0)), SIDE) for x in (0.0, 0.95)]
    r, = every([*flight(6, 0.25, 0.95, rails=False), slanted], walls)
    assert r.doubts and r.stair.area <= 0.95 * 1.5 + 0.95 * 0.95


def test_the_outer_side_takes_the_square_corner_the_walls_draw_when_the_winders_stop_short_of_it():
    short = [(t[0], (t[1][0] - 0.12, t[1][1] - 0.12)) if i == 0 else t for i, t in enumerate(winders(1, (0, 1.0)))]
    lines = flight(5, 0.25, 0.95, rails=False) + short + side_flight(5, 0.25, 0.95, (0, 1.0))
    walls = [(((0.95, -0.1), (0.95, 1.95)), NOT), (((0.95, 1.95), (-1.1, 1.95)), NOT)]
    r, = every(lines, walls)
    assert r.doubts == () and r.stair.area == pytest.approx(0.95 * 2.0 + 0.95 * 0.95, rel=0.02)
    r, = every(lines)
    assert CORNER in r.doubts


def test_winders_that_end_on_an_arc_need_a_curve_drawn_there():
    def on(deg, r):
        return r * math.cos(math.radians(deg)), 1.0 + r * math.sin(math.radians(deg))
    fan = [(on(k, 0.05), on(k, 0.9)) for k in (22.5, 45, 67.5)]
    lines = flight(5, rails=False) + fan + side_flight(5, 0.25, 0.9, (0.0, 1.0))
    curve = [((on(k, 0.9), on(k + 7.5, 0.9)), NOT) for k in range(0, 90, 15)] + [((on(k + 7.5, 0.9), on(k + 15, 0.9)), NOT) for k in range(0, 90, 15)]
    assert [CORNER in every(lines, c)[0].doubts for c in ([], curve)] == [True, False]


def test_a_landing_whose_corner_is_not_drawn_is_in_doubt():
    lines = flight(5, rails=False) + side_flight(5, 0.25, 0.9, (-0.05, 1.05))
    walls = [(((0.9, 0.0), (0.9, 1.95)), NOT), (((0.9, 1.95), (-1.1, 1.95)), NOT)]
    assert [CORNER in every(lines, w)[0].doubts for w in ((), walls)] == [True, False]
