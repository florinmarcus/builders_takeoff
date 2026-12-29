"""Stairs on a plan, found by their treads (W1.320). Every case is a small plan drawn here in metres with made-up sizes; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "Stairs and their openings"."""
from __future__ import annotations

import math
from itertools import pairwise

import pytest

pytest.importorskip("numpy")  # needs the bim dependency group: uv sync --group bim
from bim.bimmodel import geometry as g  # noqa: E402
from bim.reader.job.stairs import (  # noqa: E402
    ARROW,
    GRID,
    LONG,
    NUMBERS,
    RUNS_ON,
    SAYS,
    TURNS,
    Word,
    find,
)


def flight(n=10, going=0.25, wide=0.9, at=(0.0, 0.0), rails=True):
    """`n` tread lines, one going apart, up the page; its two sides."""
    x, y = at
    top = y + (n - 1) * going
    return [((x, y + i * going), (x + wide, y + i * going)) for i in range(n)] + ([((x - 0.03, y), (x - 0.03, top)), ((x + wide + 0.03, y), (x + wide + 0.03, top))] if rails else [])


def arrow(n=10, going=0.25, x=0.45, y=0.0):
    end = y + (n - 1) * going
    return [((x, y + 0.05), (x, end)), ((x, end), (x - 0.15, end - 0.2)), ((x, end), (x + 0.15, end - 0.2))]


def turned(lines, by, about=(0.0, 0.0)):
    c, s = math.cos(math.radians(by)), math.sin(math.radians(by))
    return [tuple((about[0] + c * (x - about[0]) - s * (y - about[1]), about[1] + s * (x - about[0]) + c * (y - about[1])) for x, y in line) for line in lines]


def dashes(line, on=0.09, off=0.06):
    n, out, s = g.length(line), [], 0.0
    u = g.sub(line[1], line[0])
    while s < n:
        e = min(s + on, n)
        out.append(tuple((line[0][0] + u[0] * k / n, line[0][1] + u[1] * k / n) for k in (s, e)))
        s = e + off
    return out


def one(drawn, words=()):
    got = find(drawn, words)
    assert len(got) == 1, [(len(s.treads), s.area) for s in got]
    return got[0]


# ---- one straight flight ---------------------------------------------------------------------------------------

def test_a_straight_flight_with_an_arrow_is_a_stair_and_its_outline_goes_through_the_ends_of_its_treads():
    s = one(flight() + arrow())
    assert s.sure and s.signs == (ARROW,)
    assert [len(f) for f in s.flights] == [10]
    assert s.area == pytest.approx(9 * 0.25 * 0.9, abs=1e-6)
    assert len(s.outline) == 4 and s.well == ()


@pytest.mark.parametrize("by", [17, 45, 90, 133, 180, 270])
def test_the_same_drawn_turned(by):
    s = one(turned(flight() + arrow(), by))
    assert s.sure and s.area == pytest.approx(9 * 0.25 * 0.9, abs=1e-3)


def test_a_flight_with_no_sign_is_found_and_is_not_sure():
    s = one(flight())
    assert not s.sure and not s.signs and not s.against


@pytest.mark.parametrize("n, going, found", [(4, 0.25, True), (3, 0.25, False), (8, 0.22, True), (8, 0.4, True), (8, 0.15, False), (8, 0.5, False)])
def test_three_goings_or_more_between_220_and_400_mm(n, going, found):
    assert bool(find(flight(n, going))) == found


def test_goings_that_are_not_alike_are_no_flight():
    ys = [0, 0.25, 0.55, 0.78, 1.1, 1.33]
    assert find([((0, y), (0.9, y)) for y in ys]) == []


def test_a_nosing_drawn_beside_every_riser_makes_one_stair_not_two():
    nosing = [((0, y + 0.03), (0.9, y + 0.03)) for y in (i * 0.25 for i in range(10))]
    assert one(flight() + nosing + arrow()).area == pytest.approx(2.025, rel=0.02)


@pytest.mark.parametrize("by", [0, 33])
def test_treads_drawn_in_dashes_are_treads(by):
    drawn = [d for t in flight(wide=0.99, rails=False) for d in dashes(t)]
    assert one(turned(drawn, by)).area == pytest.approx(2.25 * 0.99, rel=0.01)


def test_a_tread_broken_by_a_label_is_one_tread():
    drawn = [t for t in flight() if t != ((0.0, 0.5), (0.9, 0.5))] + [((0.0, 0.5), (0.4, 0.5)), ((0.5, 0.5), (0.9, 0.5))]
    assert [len(f) for f in one(drawn).flights] == [10]


# ---- the cut line ------------------------------------------------------------------------------------------------

def test_treads_shortened_by_the_cut_line_count_at_full_width():
    whole = flight(6, 0.25, 1.0)
    cut = [((0.0, 1.5), (0.7, 1.5)), ((0.0, 1.75), (0.3, 1.75)), ((-0.05, 1.95), (1.05, 1.27))]
    s = one(whole + cut + arrow(6))
    assert len(s.treads) == 8 and s.area == pytest.approx(7 * 0.25 * 1.0, abs=1e-3)


def test_a_bottom_step_with_rounded_ends_counts_at_the_stairs_width():
    s = one(flight(8, at=(0, 0.25)) + [((0.2, 0.0), (0.7, 0.0))])
    assert len(s.treads) == 9 and s.area == pytest.approx(8 * 0.25 * 0.9, abs=1e-3)


# ---- round a corner ----------------------------------------------------------------------------------------------

def winders(n, about, r0=0.05, square=0.95):
    """`n` winder lines between a flight up the page and one to the left, about its left end; their far ends on a square corner."""
    out = []
    for k in range(1, n + 1):
        a = math.radians(90 * k / (n + 1))
        c, s = math.cos(a), math.sin(a)
        far = square / max(c, s)
        out.append(((about[0] + r0 * c, about[1] + r0 * s), (about[0] + far * c, about[1] + far * s)))
    return out


def side_flight(n, going, wide, at):
    """`n` tread lines going to the left from `at`, the inner end of the first."""
    return [((at[0] - i * going, at[1]), (at[0] - i * going, at[1] + wide)) for i in range(n)]


def test_winders_join_two_flights_and_the_outline_takes_the_square_corner():
    # up the page to y = 1.0, three treads round the corner at (0, 1), then left
    drawn = flight(5, 0.25, 0.95, rails=False) + winders(2, (0, 1.0)) + side_flight(5, 0.25, 0.95, (0, 1.0))
    s = one(drawn)
    assert TURNS in s.signs and s.sure
    assert [len(f) for f in s.flights] == [5, 5]
    assert s.area == pytest.approx(2 * 0.95 * 1.0 + 0.95 ** 2, rel=0.01)


@pytest.mark.parametrize("post", [0.0, 0.1])
def test_a_quarter_landing_joins_two_flights(post):
    drawn = flight(5, 0.25, 0.9, rails=False) + side_flight(6, 0.25, 0.9, (-post, 1.0 + post))
    s = one(drawn)
    assert sorted(len(f) for f in s.flights) == [5, 6] and TURNS in s.signs
    assert s.area == pytest.approx(0.9 * 1.0 + 0.9 * 1.25 + (0.9 + post) ** 2, rel=0.03)


def test_a_half_landing_joins_two_flights_and_the_well_is_apart():
    up, down = flight(8, 0.25, 0.9, rails=False), flight(8, 0.25, 0.9, at=(1.0, 0.0), rails=False)
    strings = [((x, 0.0), (x, 1.75)) for x in (0.93, 0.97)]
    s = one(up + down + strings + [((0, 2.7), (1.9, 2.7))])
    assert [len(f) for f in s.flights] == [8, 8] and TURNS in s.signs
    assert s.area == pytest.approx(2 * 0.9 * 1.75 + 1.9 * 0.95, rel=0.01)
    assert g.shoelace_area(list(s.well)) == pytest.approx(0.1 * 1.75, rel=0.05)


def test_one_riser_after_a_closed_landing_belongs_to_the_stair():
    drawn = flight(8, 0.25, 0.9, rails=False) + [((-0.05, 1.8), (-0.05, 2.65)), ((0.93, 0.0), (0.93, 2.65)), ((0.93, 2.65), (-0.05, 2.65))]
    s = one(drawn + arrow(8))
    assert s.area == pytest.approx(0.9 * 1.75 + 0.95 * 0.9, rel=0.02)


def test_a_wall_that_runs_on_from_a_flights_end_is_no_riser():
    drawn = flight(8, 0.25, 0.9, rails=False) + [((-0.05, 1.8), (-0.05, 2.65)), ((-0.15, 1.8), (-0.15, 2.65)), ((0.93, 0.0), (0.93, 2.65)), ((0.93, 2.65), (-0.05, 2.65))]
    assert one(drawn + arrow(8)).area == pytest.approx(0.9 * 1.75, abs=1e-3)


# ---- a curved flight ---------------------------------------------------------------------------------------------

def curved(n=9, r=(1.2, 2.3), step=8.0, start=10.0):
    ways = [math.radians(start + k * step) for k in range(n)]
    return [((r[0] * math.cos(a), r[0] * math.sin(a)), (r[1] * math.cos(a), r[1] * math.sin(a))) for a in ways]


def test_a_curved_flight_is_one_flight():
    s = one(curved())
    assert [len(f) for f in s.flights] == [9]
    assert s.area == pytest.approx(math.radians(64) / 2 * (2.3 ** 2 - 1.2 ** 2), rel=0.01)


def test_an_arrow_drawn_as_a_curve_is_a_sign():
    ps = [(1.75 * math.cos(math.radians(a)), 1.75 * math.sin(math.radians(a))) for a in range(12, 72, 6)]
    assert one(curved() + list(pairwise(ps))).signs == (ARROW,)


def test_an_oval_stair_whose_turn_grows_is_followed():
    a, at, ts = 0.0, [2.0, 0.0], []
    for k in range(10):
        d = math.cos(a), math.sin(a)
        ts.append(((at[0], at[1]), (at[0] + 1.1 * d[0], at[1] + 1.1 * d[1])))
        a += math.radians(1 + 0.6 * k)
        mid = [at[0] + 0.55 * d[0] - 0.27 * d[1], at[1] + 0.55 * d[1] + 0.27 * d[0]]
        at = [mid[0] - 0.55 * math.cos(a), mid[1] - 0.55 * math.sin(a)]
    assert len(one(ts).treads) == 10


# ---- signs ---------------------------------------------------------------------------------------------------------

def test_step_numbers_in_order_are_a_sign_and_other_numbers_are_not():
    at = [(0.7, 0.12 + 0.25 * i) for i in range(5)]
    assert one(flight(), [Word(str(i + 1), p) for i, p in enumerate(at)]).signs == (NUMBERS,)
    assert one(flight(), [Word(t, p) for t, p in zip(("7", "3", "9", "1", "12"), at, strict=True)]).signs == ()


@pytest.mark.parametrize("text, sign", [("UP", True), ("ST.01", True), ("Stairs", True), ("DN", True), ("St.", False), ("CUPBOARD", False), ("STORE", False)])
def test_the_sheets_word_in_it_is_a_sign(text, sign):
    assert one(flight(), [Word(text, (0.4, 1.1))]).signs == ((SAYS,) if sign else ())


def test_a_grid_line_through_it_is_no_arrow():
    assert one(flight() + [((0.4, -5.0), (0.4, 9.0))]).signs == ()


# ---- what looks like a stair and is none: never sure -----------------------------------------------------------------

def sure(drawn, words=()):
    return [s for s in find(drawn, words) if s.sure]


def test_floor_boards_across_a_narrow_room_with_the_boards_arrow_are_not_sure_when_they_run_on():
    boards = [((x, y), (x + 1.2, y)) for y in (0.3 * i for i in range(8)) for x in (0.0, 1.3)]
    got = find(boards + arrow(8, 0.3))
    assert got and not any(s.sure for s in got) and any(RUNS_ON in s.against for s in got)


def test_narrow_boards_are_no_flight():
    assert find([((0, 0.125 * i), (1.2, 0.125 * i)) for i in range(20)]) == []


def test_a_hatch_is_no_flight():
    assert find([((0, 0.05 * i), (1.0, 0.05 * i)) for i in range(60)]) == []


def test_tiles_are_not_sure():
    tiles = [((0, 0.3 * i), (1.5, 0.3 * i)) for i in range(8)] + [((0.3 * i, 0), (0.3 * i, 2.1)) for i in range(6)]
    got = find(tiles)
    assert not any(s.sure for s in got) and all(GRID in s.against or RUNS_ON in s.against for s in got if s.signs)


def test_a_hipped_roof_is_no_flight():
    roof = [((0.25 * i, 0.25 * i), (6 - 0.25 * i, 0.25 * i)) for i in range(10)] + [((0, 0), (2.5, 2.5)), ((6, 0), (3.5, 2.5))]
    assert sure(roof) == []


def test_decking_cut_into_pieces_is_not_sure():
    deck = [((x, y), (x + 1.0, y)) for i, y in enumerate(0.3 * k for k in range(9)) for x in (0.0, 1.0, 2.0)]
    assert sure(deck) == []


def test_two_stairs_on_a_plan_are_two():
    got = find(flight() + arrow() + flight(6, 0.23, 1.1, at=(4, 3)))
    assert sorted(len(s.treads) for s in got) == [6, 10] and [s.sure for s in got] == [True, False]


# ---- what the first run on real floors taught, drawn again with made-up sizes -------------------------------------------

def test_a_straight_flight_that_starts_to_turn_all_at_once_is_followed():
    ts = [((0.0, 0.26 * k), (1.1, 0.26 * k)) for k in range(5)]
    c, y = -2.43, 0.26 * 4                                    # then five steps of 5 degrees round a middle on the left
    for k in range(1, 6):
        a = math.radians(5 * k)
        ts.append(((c + 2.43 * math.cos(a), y + 2.43 * math.sin(a)), (c + 3.53 * math.cos(a), y + 3.53 * math.sin(a))))
    assert len(one(ts).treads) == 10


def test_treads_past_a_cut_line_that_go_on_in_dashes_are_of_the_same_stair():
    drawn = [((0, 0.25 * k), (1.1, 0.25 * k)) for k in range(6, 12)] + [((0.12, 1.25), (1.1, 1.25)), ((0.6, 1.0), (1.1, 1.0))]
    drawn += [d for k in range(4) for d in dashes(((0, 0.25 * k), (1.1, 0.25 * k)), 0.1, 0.05)]
    s = one(drawn)
    assert len(s.treads) == 12 and s.area == pytest.approx(11 * 0.25 * 1.1, rel=0.01)


def test_the_last_scrap_of_a_tread_beside_the_cut_line_counts():
    assert len(one(flight(8, 0.25, 1.1) + [((0.0, 2.0), (0.13, 2.0))]).treads) == 9


def test_a_windows_lines_near_the_stairs_end_are_no_treads_and_do_not_widen_it():
    window = [((-0.17, y), (1.07, y)) for y in (-0.24, -0.48)]
    s = one(flight(10) + window)
    assert len(s.treads) == 10 and s.area == pytest.approx(2.025, abs=1e-3)


def test_a_line_a_going_on_that_sticks_out_behind_the_wall_is_no_tread():
    assert len(one(flight(8) + [((0.04, -0.247), (1.0, -0.247))]).treads) == 8


def test_two_lines_of_a_wall_round_the_corner_are_no_flight():
    wall = [((-0.2, y), (-0.2, y + 0.9)) for y in (1.9,)] + [((-0.43, 1.9), (-0.43, 2.8))]
    assert one(flight(8, rails=False) + wall).area == pytest.approx(0.9 * 1.75, abs=1e-3)


def test_a_leaning_line_after_a_line_across_the_corner_is_no_winder():
    more = [((-0.1, 1.85), (-0.1, 2.7)), ((-0.2, 1.9), (-0.38, 2.75))]
    assert one(flight(8, rails=False) + more).area == pytest.approx(0.9 * 1.75, abs=1e-3)


def test_a_rooflight_in_dashes_at_a_stairs_end_is_no_riser():
    box = [d for t in (((-0.05, 1.8), (-0.05, 2.65)), ((-0.05, 2.65), (0.93, 2.65))) for d in dashes(t, 0.2, 0.08)]
    assert one(flight(8, rails=False) + box + [((0.93, 0), (0.93, 2.65))]).area == pytest.approx(0.9 * 1.75, abs=1e-3)


def test_the_box_round_a_text_on_a_flight_is_no_tile_grid():
    box = [((0.33, 0.1), (0.33, 1.6)), ((0.46, 0.1), (0.46, 1.6))]
    assert one(flight(7), [Word("UP", (0.4, 0.4))]).sure and GRID not in one(flight(7) + box).against


def test_numbers_all_printed_on_one_tread_are_no_step_numbers():
    s = one(flight(), [Word(str(n), (0.2 * n, 1.1)) for n in (1, 2, 3)])
    assert NUMBERS not in s.signs and not s.sure


def test_more_risers_than_a_stair_without_a_turn_may_have_is_not_sure():
    s = one(flight(40) + arrow())
    assert s.signs and LONG in s.against and not s.sure


def test_winders_whose_ends_lie_on_a_round_wall_take_an_arc():
    # the same corner as above, closed by a quarter circle about the post and not by a square corner
    r = 0.95
    round_ends = [((r0 * math.cos(a), 1 + r0 * math.sin(a)), (r * math.cos(a), 1 + r * math.sin(a))) for r0, a in ((0.05, math.radians(x)) for x in (30, 60))]
    s = one(flight(5, 0.25, r, rails=False) + round_ends + side_flight(5, 0.25, r, (0, 1.0)))
    assert s.area == pytest.approx(2 * 1.0 * r + math.pi * r * r / 4, rel=0.01)
    assert s.area < 2 * 1.0 * r + 0.9 * r * r


def test_a_landing_does_not_follow_a_winder():
    # a line turned 25 degrees, then a flight turned 65 on from it in one step, its first riser 0.1 m back: a landing leaves from the flight, not from that line
    c, w = math.cos(math.radians(25)), math.sin(math.radians(25))
    winder = ((0.05 * c, 1 + 0.05 * w), (0.95 * c, 1 + 0.95 * w))
    s = max(find(flight(5, 0.25, 0.95, rails=False) + [winder] + side_flight(5, 0.25, 0.95, (-0.1, 1.1))), key=lambda s: len(s.treads))
    assert len(s.treads) == 10 and not any(a.kind == b.kind == "turn" for a, b in pairwise(s.steps))
