"""Inside doors found on held walls (W1.254 part B): swings, breaks, tags, the door schedule and a second sheet. Every case is a small plan
or table drawn here in metres or paper mm; no firm's sheet. Design: architecture/design/bim-reader-job.md, "Inside doors"."""
from __future__ import annotations

import math
import random

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Basis
from bim.reader.job.door_offer import doubts, kind_and_leaf, offset, sizes
from bim.reader.job.door_schedule import Row, read_pages, together
from bim.reader.job.door_tags import (
    Named,
    Size,
    Tag,
    at_no_door,
    give_tags,
    printed_size,
    rooms_agree,
    tags_on,
)
from bim.reader.job.doors import FACE_M, Host, candidates, elsewhere, swings
from bim.reader.job.sheet_fit import fit


def read_schedule(words, rules):
    return read_pages([(words, rules)])


def arc(c, r, a0, a1, n=12):
    """A curve drawn as joined short lines, from angle a0 to a1 in degrees."""
    ps = [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
          for i in range(n + 1)]
    return list(zip(ps, ps[1:]))


def level(y0, y1, *stretches):
    """The two faces of a level wall, drawn only along the stretches, with its cut ends."""
    out = []
    for a, b in stretches:
        out += [((a, y0), (b, y0)), ((a, y1), (b, y1)), ((a, y0), (a, y1)), ((b, y0), (b, y1))]
    return out


W = Host("W1", ((0, 0), (6, 0)), ((0, 0.1), (6, 0.1)))                                  # a level wall 6 m long, 100 mm thick
GAP = level(0, 0.1, (0, 2), (2.9, 6))                                                    # with a doorway 0.9 m wide
SWING = arc((2.03, 0.1), 0.84, 0, 90)                                                    # hinge on the left, shut to the right
LEAF = [((2.03, 0.1), (2.03, 0.94))]


def places(walls, drawn):
    return candidates(walls, swings(drawn), lambda p: any(g.distance_to_segment(p, s) <= FACE_M for s in drawn))


def found(walls, drawn):
    return [(c.wall, c.how, c.leaves, round(c.start, 1), round(c.end, 1)) for c in places(walls, drawn)]


# ---- the swing ------------------------------------------------------------------------------------------------

def test_a_door_of_joined_short_lines_is_one_leaf_with_its_hole():
    [c] = places([W], GAP + SWING + LEAF)
    assert (c.wall, c.how, c.leaves, c.broken) == ("W1", "swing", 1, True)
    assert (round(c.start, 2), round(c.end, 2)) == (2.03, 2.87) and c.hole == pytest.approx((2.0, 2.9), abs=0.05)


def test_a_swing_past_square_is_a_door():                                                  # the leaf stands open at 135 degrees
    assert found([W], GAP + arc((2.03, 0.1), 0.84, 0, 135)) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_pair_is_one_door_with_two_leaves():
    drawn = level(0, 0.1, (0, 2), (3.4, 6)) + arc((2.0, 0.1), 0.7, 0, 90) + arc((3.4, 0.1), 0.7, 180, 90)
    assert found([W], drawn) == [("W1", "swing", 2, 2.0, 3.4)]
    assert places([W], drawn)[0].hole == pytest.approx((2.0, 3.4), abs=0.05)                # the curves meet in the middle; the hole goes on


def test_two_leaves_hung_on_the_same_side_are_no_pair():
    drawn = GAP + SWING + arc((2.2, 0.1), 0.6, 0, 90)
    assert [c[2] for c in found([W], drawn)] == [1, 1]


def test_a_door_in_a_wide_break_does_not_take_all_of_it_for_its_hole():                    # a glazed front with a door in it
    [c] = places([W], level(0, 0.1, (0, 1.5), (4.0, 6)) + SWING)
    assert c.hole is None and c.broken


def test_a_leaf_that_would_shut_across_a_thick_wall_is_no_door_in_it():
    thick = Host("W1", ((0, 0), (6, 0)), ((0, 0.6), (6, 0.6)))
    assert found([thick], level(0, 0.6, (0, 2.5), (3.5, 6)) + arc((3, 0.1), 0.45, 45, 135)) == [("W1", "break", 0, 2.5, 3.5)]


def test_a_door_goes_to_the_wall_that_is_open_not_to_the_nearer_one():
    side = Host("W2", ((1.93, 0.1), (1.93, 3)), ((2.03, 0.1), (2.03, 3)))
    drawn = GAP + arc((2.03, 0.13), 0.84, 0, 90) + [((1.93, 0.1), (1.93, 3)), ((2.03, 0.1), (2.03, 3))]
    assert found([side, W], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_curve_goes_on_as_it_turned_where_a_flatter_line_leaves_it():
    joint, r = SWING[6][0], 1.9                                                             # at 45 degrees, where both run the same way
    c = (joint[0] - r * math.cos(math.radians(45)), joint[1] - r * math.sin(math.radians(45)))
    assert [round(s.radius, 2) for s in swings(SWING + arc(c, r, 45, 75, 6) + arc(c, r, 45, 15, 6))] == [0.84]


def test_a_curve_that_bends_back_after_the_door_is_not_part_of_it():
    assert [s.radius for s in swings(SWING + arc((2.03, 1.44), 0.5, -90, -150, 8))] [:1] == [pytest.approx(0.84, abs=0.02)]


def test_a_leaf_drawn_in_short_pieces_is_not_part_of_the_curve():
    leaf = [((2.03, 0.1 + 0.07 * i), (2.03, 0.17 + 0.07 * i)) for i in range(12)]
    [s] = swings(SWING + leaf)
    assert s.radius == pytest.approx(0.84, abs=0.005)


def test_two_doors_side_by_side_are_not_a_pair():                                           # shut ends apart; and hinges back to back
    apart = level(0, 0.1, (0, 1), (1.8, 2.2), (3.0, 6)) + arc((1, 0.1), 0.8, 0, 90) + arc((3, 0.1), 0.8, 180, 90)
    assert [c[2] for c in found([W], apart)] == [1, 1]
    back = level(0, 0.1, (0, 1.2), (2.0, 2.1), (2.9, 6)) + arc((2.0, 0.1), 0.8, 180, 90) + arc((2.1, 0.1), 0.8, 0, 90)
    assert [c[2] for c in found([W], back)] == [1, 1]


def test_a_pair_that_opens_to_two_sides_is_not_made_one():
    drawn = level(0, 0.1, (0, 2), (3.4, 6)) + arc((2.0, 0.1), 0.7, 0, 90) + arc((3.4, 0), 0.7, 180, 270)
    assert [c[2] for c in found([W], drawn)] == [1, 1]


def test_a_door_in_a_corner_goes_to_the_wall_it_shuts_in_not_the_one_it_opens_against():
    side = Host("W2", ((1.9, 0.1), (1.9, 3)), ((2.0, 0.1), (2.0, 3)))                       # the open leaf lies along it
    drawn = GAP + SWING + LEAF + [((1.9, 0.1), (1.9, 3)), ((2.0, 0.1), (2.0, 3))]
    assert found([side, W], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


OPEN_SIDE = Host("W2", ((1.9, 0.1), (1.9, 3)), ((2.0, 0.1), (2.0, 3)))                   # the open leaf stands in its own doorway


def test_a_swing_given_to_the_wall_its_open_leaf_stands_in_says_where_else_it_may_shut():
    """The one wall is drawn right through, the other open where the leaf stands: the swing goes to the wrong one."""
    got, = [c for c in places([OPEN_SIDE, W], level(0, 0.1, (0, 6)) + SWING) if c.how == "swing"]
    assert got.wall == "W2"
    (x, y), = elsewhere(got, OPEN_SIDE, [])
    assert (x, y) == (pytest.approx(2.45, abs=0.01), pytest.approx(0.1, abs=0.01))
    assert elsewhere(got, OPEN_SIDE, [((2.0, 0.05), (2.9, 0.05))]) == []                 # a place stands there: that door has its own answer
    assert elsewhere(got, OPEN_SIDE, [((1.95, 0.5), (1.95, 1.4))]) == [(x, y)]           # a door beside it is another door
    assert elsewhere(got, OPEN_SIDE, [((2.0, 0.6), (2.9, 0.6))]) == [(x, y)]


def test_a_break_with_no_swing_may_shut_nowhere_else():
    c, = places([W], GAP)
    assert elsewhere(c, W, []) == []


@pytest.mark.parametrize("curve, why", [
    (arc((3, 0.1), 0.2, 0, 90), "a basin's corner"),
    (arc((3, 1.1), 0.75, 0, 330, 40), "a turning circle"),
    (arc((3, 1.0), 0.84, 0, 90), "an arc away from the wall"),
    (arc((3, 0.1), 1.9, 0, 90), "a curved stair"),
    (arc((3, 0.1), 0.84, 0, 20), "a scrap of a curve"),
    (arc((3, 0.1), 0.84, 0, 270, 30), "most of a round table"),
    ([tuple((3 + (x - 3) * 0.6, y) for x, y in s) for s in arc((3, 0.1), 0.84, 0, 90)], "a bath's oval end"),
    (arc((3, 0.1), 0.84, 0, 45, 6) + arc((3 + 0.59 * math.sqrt(0.5), 0.1 + 0.59 * math.sqrt(0.5)), 0.25, 45, 90, 6), "a worktop's end, round in two sizes"),
])
def test_what_is_no_swing_on_a_wall(curve, why):
    assert found([W], level(0, 0.1, (0, 6)) + curve) == [], why


def test_an_arc_on_a_wall_drawn_through_is_offered_as_not_broken():                         # a WC pan or a seat; the AI and a question decide
    drawn = level(0, 0.1, (0, 6)) + SWING
    [c] = places([W], drawn)
    assert not c.broken and c.hole is None


def test_two_curves_that_cross_at_a_joint_are_both_whole():
    other = arc((2.87, 0.1), 0.84, 180, 90)                                                 # 12 pieces each: they cross at a joint
    assert sorted(round(math.degrees(2 * math.asin(math.dist(*s.ends) / 2 / s.radius))) for s in swings(SWING + other)) == [90, 90]


def test_a_curve_cut_by_a_leaf_drawn_over_it_is_whole():
    [s] = swings(SWING[:2] + SWING[3:])                                                     # one piece hidden, 0.11 m
    assert s.ends[0][1] == pytest.approx(0.1, abs=0.001) or s.ends[1][1] == pytest.approx(0.1, abs=0.001)
    assert found([W], GAP + SWING[:2] + SWING[3:]) == [("W1", "swing", 1, 2.0, 2.9)]


def dashed(c, r, a0, a1, on, off, cuts=1):
    """A curve drawn as dashes `on` metres long with `off` metres between, each of `cuts` joined pieces."""
    out, a, end = [], 0.0, math.radians(abs(a1 - a0)) * r
    way = 1 if a1 > a0 else -1
    while a < end - 1e-6:
        b = min(a + on, end)
        out += arc(c, r, a0 + way * math.degrees(a / r), a0 + way * math.degrees(b / r), cuts)
        a = b + off
    return out


DASHES = [(0.012, 0.012, 1), (0.05, 0.03, 1), (0.1, 0.05, 2), (0.14, 0.07, 3), (0.2, 0.05, 4), (0.18, 0.06, 1)]


@pytest.mark.parametrize("dash", DASHES)
@pytest.mark.parametrize("r, open_", [(0.84, 90), (0.6, 90), (0.84, 135)])
def test_a_swing_drawn_dashed_is_a_door(dash, r, open_):
    drawn = level(0, 0.1, (0, 2), (2.06 + r, 6)) + dashed((2.03, 0.1), r, 0, open_, *dash)
    [c] = places([W], drawn)
    assert (c.how, c.leaves, c.broken) == ("swing", 1, True)
    assert c.end - c.start == pytest.approx(r, abs=0.02)


@pytest.mark.parametrize("ahead, long, bend, is_door", [
    (0.03, 0.05, 25, False),                                                                # one more dash, bent more: round in two sizes
    (0.12, 0.05, 25, True),                                                                 # too far on, too long, or bent back: of another line
    (0.03, 0.15, 25, True),
    (0.03, 0.05, -25, True),
])
def test_a_dash_past_the_end_of_a_dashed_swing(ahead, long, bend, is_door):
    way = math.radians(180 + bend)
    a = (2.03 + ahead * math.cos(way), 0.94 + ahead * math.sin(way))
    stray = (a, (a[0] + long * math.cos(way), a[1] + long * math.sin(way)))
    got = swings([s for s in dashed((2.03, 0.1), 0.84, 0, 90, 0.05, 0.02934)] + [stray])
    assert len(got) == is_door


@pytest.mark.parametrize("dash", DASHES)
def test_dashes_in_any_order_and_drawn_either_way_round(dash):
    d = dashed((2.03, 0.1), 0.84, 0, 90, *dash[:2])
    mixed = [s[::-1] if i % 2 else s for i, s in enumerate(d)]
    mixed = mixed[len(d) // 2:] + mixed[:len(d) // 2]                                                           # the first drawn is in the middle
    assert len(swings(mixed)) == 1
    assert found([W], GAP + mixed) == [("W1", "swing", 1, 2.0, 2.9)]


def test_four_dashes_with_the_first_drawn_outwards():                                       # followed both ways from any of them
    first, *rest = dashed((2.03, 0.1), 0.84, 0, 90, 0.25, 0.1065)
    assert len(rest) == 3
    assert found([W], GAP + [first[::-1], *rest]) == [("W1", "swing", 1, 2.0, 2.9)]


def test_the_first_and_the_last_dash_may_be_cut_short():
    d = [s for a, b in [(0, 4), (10, 28), (34, 52), (58, 76), (82, 90)] for s in arc((2.03, 0.1), 0.6, a, b, 1)]
    assert found([W], level(0, 0.1, (0, 2), (2.66, 6)) + d) == [("W1", "swing", 1, 2.0, 2.6)]


def test_short_dashes_with_ends_a_millimetre_off():                                         # as a sheet rounds them
    d = [((a[0], a[1]), (b[0] + (0.001 if i % 2 else -0.001), b[1] - (0.001 if i % 3 else -0.001))) for i, (a, b) in enumerate(dashed((2.03, 0.1), 0.84, 0, 90, 0.008, 0.012))]
    assert found([W], GAP + d) == [("W1", "swing", 1, 2.0, 2.9)]


def turned(lines, by):
    """Each line turned about its own middle."""
    out = []
    for a, b in lines:
        m, n, t = g.midpoint(a, b), math.dist(a, b) / 2, math.atan2(b[1] - a[1], b[0] - a[0]) + math.radians(by)
        out.append(((m[0] - n * math.cos(t), m[1] - n * math.sin(t)), (m[0] + n * math.cos(t), m[1] + n * math.sin(t))))
    return out


@pytest.mark.parametrize("dash", DASHES)
def test_a_dashed_swing_drawn_twice_is_one_door(dash):
    d = dashed((2.03, 0.1), 0.84, 0, 90, *dash)
    assert found([W], GAP + d + [s[::-1] for s in d]) == [("W1", "swing", 1, 2.0, 2.9)]


@pytest.mark.parametrize("long", [0.03, 0.6])
@pytest.mark.parametrize("ends", [(0,), (1,), (0, 1)])
def test_short_lines_that_other_lines_run_to_are_no_dashes(long, ends):                     # the teeth of a comb, a front with ribs
    teeth = dashed((3, 0.1), 0.84, 0, 90, 0.05, 0.03)
    ribs = [(s[e], (3 + (s[e][0] - 3) * (1 + long / 0.84), 0.1 + (s[e][1] - 0.1) * (1 + long / 0.84))) for s in teeth for e in ends]
    assert swings(teeth) and swings(teeth + ribs) == []


def test_dashes_that_branch_are_no_dashes():                                                # two short lines run on from the end of each
    teeth = dashed((3, 0.1), 0.84, 0, 90, 0.05, 0.03)
    forks = [(b, (b[0] + 0.02 * math.cos(w), b[1] + 0.02 * math.sin(w))) for _, b in teeth for w in (0.3, 2.0)]
    assert swings(teeth + forks) == []


def test_a_long_dash_of_many_pieces_is_no_second_swing():                                   # its ends drawn a little off, as a sheet rounds them
    off = [0.001, -0.001, 0.0, 0.001, 0.001, -0.001, 0.0]
    drawn = [tuple((x, y + off[round(x * 1000) % 7]) for x, y in s) for s in dashed((2.03, 0.1), 0.84, 0, 90, 0.2, 0.05, 4)]
    assert len(swings(drawn)) == 1
    assert found([W], GAP + drawn) == [("W1", "swing", 1, 2.0, 2.9)]


@pytest.mark.parametrize("hidden", [3, 4])
def test_a_dashed_swing_with_a_dash_hidden_by_a_label_is_whole(hidden):
    drawn = dashed((2.03, 0.1), 0.84, 0, 90, 0.05, 0.03)
    assert found([W], GAP + drawn[:hidden] + drawn[hidden + 1:]) == [("W1", "swing", 1, 2.0, 2.9)]


@pytest.mark.parametrize("dash", DASHES)
@pytest.mark.parametrize("a, b", [((2.5, -1), (2.5, 2)), ((2, -0.2), (3.4, 1.4)), ((2.87, 0.1), (2.87, 2))])
def test_a_dashed_line_over_a_dashed_swing_does_not_lead_it_astray(dash, a, b):             # across it, slanting, and on from its shut end
    n = math.dist(a, b)
    line = [tuple((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in (s, s + dash[0])) for i in range(int((n - dash[0]) / (dash[0] + dash[1])) + 1) for s in [i * (dash[0] + dash[1])]]
    assert found([W], GAP + dashed((2.03, 0.1), 0.84, 0, 90, *dash) + line) == [("W1", "swing", 1, 2.0, 2.9)]


@pytest.mark.parametrize("dash", DASHES)
def test_a_dashed_pair_is_one_door_with_two_leaves(dash):
    drawn = level(0, 0.1, (0, 2), (3.4, 6)) + dashed((2.0, 0.1), 0.7, 90, 0, *dash) + dashed((3.4, 0.1), 0.7, 90, 180, *dash)
    assert found([W], drawn) == [("W1", "swing", 2, 2.0, 3.4)]


@pytest.mark.parametrize("dash", DASHES)
def test_two_dashed_swings_that_cross_stay_two(dash):
    got = swings(dashed((2.03, 0.1), 0.84, 0, 90, *dash) + dashed((2.87, 0.1), 0.84, 180, 90, *dash))
    assert sorted((round(s.hinge[0], 1), round(s.radius, 1)) for s in got) == [(2.0, 0.8), (2.9, 0.8)]


@pytest.mark.parametrize("dash", DASHES)
@pytest.mark.parametrize("curve, why", [
    (lambda d: dashed((3, 0.85), 0.75, 0, 360, *d), "a turning circle"),
    (lambda d: dashed((3, 0.1), 0.84, 0, 270, *d), "most of a round table"),
    (lambda d: dashed((3, 0.1), 1.9, 0, 90, *d), "a curved stair"),
    (lambda d: dashed((3, 0.1), 0.2, 0, 90, *d), "a basin's corner"),
    (lambda d: dashed((3, 1.0), 0.84, 0, 90, *d), "an arc away from the wall"),
    (lambda d: dashed((3, 0.1), 0.84, 0, 25, *d), "a scrap of a curve"),
    (lambda d: dashed((3, 0.1), 500, 90, 90.2, *d), "a line above, straight"),
])
def test_what_is_dashed_and_no_swing(dash, curve, why):
    assert found([W], level(0, 0.1, (0, 6)) + curve(dash)) == [], why


@pytest.mark.parametrize("dash", DASHES[:4])                                                  # the longest dash was carried on by itself before
def test_a_dashed_worktops_end_round_in_two_sizes_is_no_swing(dash):
    end = dashed((3 + 0.49 * math.sqrt(0.5), 0.1 + 0.49 * math.sqrt(0.5)), 0.35, 45 + 100 * dash[1], 170, *dash)
    assert found([W], level(0, 0.1, (0, 6)) + dashed((3, 0.1), 0.84, 0, 45, *dash) + end) == []


def spokes(c, r, a0, a1, n, long):
    """Short lines that stand across a circle: a hatch round a bend, a stair's treads."""
    out = []
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / (n - 1))
        out.append((*[(c[0] + (r + d) * math.cos(a), c[1] + (r + d) * math.sin(a)) for d in (-long / 2, long / 2)],))
    return out


def rows(x0, x1, y0, y1, on, off, step, lean=0.0):
    """A hatch of dashed lines, every other row shifted."""
    out, y, n = [], y0, 0
    while y < y1:
        x = x0 + (on + off) / 2 * (n % 2)
        while x < x1:
            out.append(((x, y), (x + on * math.cos(lean), y + on * math.sin(lean))))
            x += on + off
        y, n = y + step, n + 1
    return out


@pytest.mark.parametrize("drawn, why", [
    (spokes((3, 0.1), 0.84, 0, 90, 14, 0.03), "short lines across the circle, not along it"),
    (rows(2, 4, 0.12, 1.2, 0.06, 0.04, 0.05), "a dashed hatch"),
    (rows(2, 4, 0.12, 1.2, 0.06, 0.04, 0.05, math.radians(45)), "a dashed hatch that leans"),
    (rows(2, 4, 0.12, 1.2, 0.02, 0.02, 0.02, math.radians(20)), "a fine hatch"),
    (dashed((3, 0.1), 0.84, 0, 90, 0.005, 0.01), "a row of dots"),
    (dashed((3, 0.1), 1.3, 0, 90, 0.36, 0.05), "long lines, a front of many sides"),
    (dashed((3, 0.1), 0.6, 0, 90, 0.28, 0.05), "three dashes only"),
    (turned(dashed((3, 0.1), 0.84, 0, 90, 0.1, 0.05), 12), "dashes askew to the circle"),
    ([s for i in range(8) for a, b in [(0, 2.5), (5, 10)] for s in arc((3, 0.1), 0.84, 12.5 * i + a, 12.5 * i + b, 1)], "every other dash half as long"),
    ([s for i in range(7) for a, b in [(0, 4), (5.5, 9.5)] for s in arc((3, 0.1), 0.84, 13 * i + a, 13 * i + b, 1)], "gaps by turns narrow and wide"),
    ([s for i, s in enumerate(dashed((3, 0.1), 0.84, 0, 90, 0.03, 0.03)) if i % 7 in (0, 1, 3)], "gaps that are not even"),
    ([s for i in range(5) for s in arc((3, 0.1), 0.84, 18 * i, 18 * i + (4 if i % 2 else 14), 1)], "dashes of all lengths"),
])
def test_what_only_lies_like_dashes_is_no_curve(drawn, why):
    assert swings(drawn) == [], why


def test_a_swing_stands_for_the_break_it_lies_over_even_when_a_label_fills_part_of_it():
    label = [((2.0 + i * 0.05, 0.1), (2.0 + i * 0.05, 0.12)) for i in range(7)]             # letters at one end of the doorway
    drawn = GAP + SWING + label
    assert found([W], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_threshold_drawn_along_one_face_does_not_close_the_doorway():
    drawn = GAP + SWING + [((2, 0), (2.9, 0))]
    [c] = places([W], drawn)
    assert c.broken


def test_a_curve_drawn_twice_is_one_door():
    assert len(found([W], GAP + SWING + [((a[0] + 0.002, a[1]), (b[0] + 0.002, b[1])) for a, b in SWING])) == 1


def test_a_straight_jamb_that_runs_on_from_the_curve_is_not_part_of_it():
    end = SWING[0][0]
    jamb = [(end, (end[0] - 0.002, end[1] - 0.3))]
    [s] = swings(jamb + SWING)
    assert s.radius == pytest.approx(0.84, abs=0.005) and max(p[1] for p in s.ends) - min(p[1] for p in s.ends) == pytest.approx(0.84, abs=0.01)


def test_a_door_in_a_leaning_wall():
    t = math.radians(30)

    def turn(p):
        return (p[0] * math.cos(t) - p[1] * math.sin(t), p[0] * math.sin(t) + p[1] * math.cos(t))
    drawn = [(turn(a), turn(b)) for a, b in GAP + SWING]
    host = Host("W1", *[tuple(turn(p) for p in f) for f in (W.face_a, W.face_b)])
    assert found([host], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


# ---- a break with no swing ------------------------------------------------------------------------------------

def test_a_door_wide_break_with_no_swing_is_offered():
    assert found([W], GAP) == [("W1", "break", 0, 2.0, 2.9)]


def test_a_narrow_break_and_a_long_one_are_not_offered():
    assert found([W], level(0, 0.1, (0, 2), (2.3, 6))) == [] and found([W], level(0, 0.1, (0, 1), (4.5, 6))) == []


@pytest.mark.parametrize("y", [0, 0.1])
def test_a_break_in_one_face_only_is_no_doorway(y):                                         # a cupboard front or a niche
    assert found([W], GAP + [((2, y), (2.9, y))]) == []


def test_a_wardrobe_front_away_from_a_wall_is_nothing():
    assert found([W], level(0, 0.1, (0, 6)) + level(1.5, 1.52, (1, 1.8), (1.8, 2.6))) == []


# ---- the schedule -----------------------------------------------------------------------------------------------

def table(heads, rows, title="Door Schedule", x0=10, y0=20, wide=30, high=8, ruled=True):
    """Words and rules of a table in paper mm: a title, a heading row, then the rows; a cell's lines are parted by a new line."""
    words, rules, y = [], [], y0
    n = len(heads)

    def put(text, x, y):
        for j, ln in enumerate(text.split("\n")):
            at = x + 1
            for w in ln.split():
                words.append((w, (at, y + 1 + 3 * j, at + 1.6 * len(w), y + 3 + 3 * j)))
                at += 1.6 * len(w) + 1
    put(title, x0 + wide, y0 - 6)
    for r in (heads, *rows):
        for i, cell in enumerate(r):
            put(cell, x0 + i * wide, y)
        if ruled:
            rules += [((x0 + i * wide, y), (x0 + i * wide, y + high)) for i in range(n + 1)]
            rules += [((x0, y), (x0 + n * wide, y)), ((x0, y + high), (x0 + n * wide, y + high))]
        y += high
    return words, rules


FULL = ["Ref", "Location", "Structural Width", "Structural Height", "Frame Width", "Door Leaf Width", "Door Leaf Height", "Fire Rating"]


def test_the_heading_says_which_number_is_the_hole_the_frame_and_the_leaf():
    rows = [["D1", "Lobby", "900", "2100", "880", "800", "2050", "FD30S"], ["D2", "Blue room", "1580", "2100", "780", "740", "2050", "-"]]
    s = read_schedule(*table(FULL, rows))
    a, b = s["D1"], s["D2"]
    assert (a.hole_w, a.hole_h, a.leaves, a.fire, a.rooms) == (0.900, 2.100, ((0.800, 2.050),), "FD30S", ("Lobby",))
    assert (b.hole_w, b.leaves, b.fire) == (1.580, ((0.740, 2.050),), "none")


def test_the_columns_in_another_order_give_the_same_sizes():
    order = [6, 4, 0, 2, 5, 3, 1, 7]
    row = ["D1", "Lobby", "900", "2100", "880", "800", "2050", "FD30S"]
    s = read_schedule(*table([FULL[i] for i in order], [[row[i] for i in order]] * 1 + [[("D2" if i == 0 else row[i]) for i in order]]))
    assert (s["D1"].hole_w, s["D1"].leaves) == (0.900, ((0.800, 2.050),))


def test_the_clear_way_is_never_the_leaf_and_a_size_cell_gives_both_leaves():
    heads = ["Mark", "From Room", "To Room", "Clear\nwidth", "SO Width", "SO Height", "Leaf Size"]
    s = read_schedule(*table(heads, [["A.1", "Lobby", "Den", "1250", "1370", "2110", "640 x (2060-5)\nx 45,"], ["A.2", "Lobby", "WC", "750", "890", "2110", "810 x 2060 x 45"]]))
    assert s["A.2"].leaves == ((0.810, 2.060),) and s["A.2"].rooms == ("Lobby", "WC") and s["A.2"].hole_w == 0.890
    assert s["A.1"].leaves == ((0.640, 2.055),)
    two = read_schedule(*table(heads, [["A.1", "Lobby", "Den", "1250", "1370", "2110", "640 x 2060,\n640 x 2060"], ["A.2", "", "", "", "", "", ""]]))
    assert two["A.1"].leaves == ((0.640, 2.060), (0.640, 2.060))


def test_numbers_under_no_known_heading_give_no_size():
    s = read_schedule(*table(["Ref", "Width", "W2"], [["D1", "900", "800"], ["D2", "790", "740"]]))
    assert s["D1"].hole_w is None and s["D1"].leaves == ()
    assert "D1" in s and s["D1"].unread                                          # it holds numbers nobody can name


def test_a_table_with_no_rules_and_one_of_windows_give_no_rows():
    rows = [["D1", "Lobby", "900", "2100", "880", "800", "2050", "-"], ["D2", "Lobby", "900", "2100", "880", "800", "2050", "-"]]
    assert read_schedule(*table(FULL, rows, ruled=False)) == {}
    windows = ["Ref", "Location", "Structural Width", "Structural Height"]
    assert read_schedule(*table(windows, [["W1", "Lobby", "900", "2100"], ["W2", "Lobby", "900", "1000"]], title="Window Schedule")) == {}


def test_a_schedule_that_is_not_for_doors_gives_no_rows():
    rows = [["R1", "Lobby", "900", "2100"], ["R2", "Lobby", "900", "2100"]]
    heads = ["Ref", "Location", "Structural Width", "Structural Height"]
    assert read_schedule(*table(heads, rows, title="Hatch Schedule")) == {}
    assert read_schedule(*table(heads, rows, title="Windows, for doors see A2")) == {}
    assert set(read_schedule(*table(heads, rows, title="Doors"))) == {"R1", "R2"}


def test_the_mark_is_the_doors_not_its_types():
    s = read_schedule(*table(["Type Mark", "Mark", "Door Leaf Width"], [["T3", "D1", "800"], ["T3", "D2", "740"]]))
    assert set(s) == {"D1", "D2"} and s["D2"].leaves == ((0.740, None),)


@pytest.mark.parametrize("cell", ["2060 x 810", "810 x 9999", "640 x 2060, 640 x 2060, 640 x 2060", "800/740"])
def test_a_leaf_size_that_cannot_be_read_for_sure_says_so(cell):
    s = read_schedule(*table(["Mark", "Room", "Leaf Size"], [["D1", "Lobby", cell], ["D2", "Lobby", "810 x 2060"]], wide=70))
    assert s["D1"].unread and not s["D2"].unread


def test_a_width_no_door_has_is_not_read():
    s = read_schedule(*table(["Mark", "Room", "Door Leaf Width"], [["D1", "Lobby", "8000"], ["D2", "Lobby", "800"]]))
    assert s["D1"].unread and s["D1"].leaves == ()


def test_a_heading_that_says_both_leaves_is_not_doubled():
    s = read_schedule(*table(["Mark", "Room", "Width both leaves"], [["D1", "Lobby", "1480"], ["D2", "Lobby", "1480"]]))
    assert s["D1"].leaf_is == "both leaves" and printed_size(s["D1"], 2, 1.48).leaf_w == 1.480


def test_a_mark_printed_twice_in_the_schedule_with_two_sizes_is_doubtful():
    a = ["D1", "Lobby", "900", "2100", "880", "800", "2050", "-"]
    s = read_schedule(*table(FULL, [a, ["D1", "Lobby", "790", "2100", "780", "740", "2050", "-"]]))
    assert s["D1"].unread


# ---- tables the reader was not made for ----------------------------------------------------------------------------
# Each: what it is, the tables on the sheet (title, headings, rows), the whole leaf width in mm of each real door (0: no door's mark), how many
# leaves it has, and what the reader should do: "right" (a sure size), "question" or "no rows".

UNSEEN = [
    ("a count of leaves beside the width of one", [("Door Schedule", ["Ref", "No. of Leaves", "Door Leaf Width"], [["D1", "2", "740"], ["D2", "1", "740"]])],
     {"D1": 1480, "D2": 740}, {"D1": 2}, "question"),
    ("a bare Leaves column", [("Door Schedule", ["Ref", "Leaves", "Leaf Width", "Structural Width"], [["D1", "2", "740", "1580"], ["D2", "1", "740", "840"]])],
     {"D1": 1480, "D2": 740}, {"D1": 2}, "question"),
    ("quantities, and hinges counted", [("Door Schedule", ["Mark", "Qty", "Leaf Width", "No. of Hinges"], [["D1", "3", "790", "3"]])], {"D1": 790}, {}, "right"),
    ("row numbers beside the marks", [("Door Schedule", ["No", "Door No", "Leaf Width"], [["1", "D1", "790"], ["2", "D2", "740"]])],
     {"D1": 790, "D2": 740, "1": 0, "2": 0}, {}, "right"),
    ("numbers that may be rows or doors", [("Door Schedule", ["No", "Leaf Width"], [["1", "790"], ["2", "740"]])], {"1": 0, "2": 0}, {}, "question"),
    ("a list of revisions", [("Door revisions", ["No", "Date", "Description"], [["1", "11", "door moved"], ["2", "12", "door wider"]])], {"1": 0, "2": 0}, {}, "no rows"),
    ("a table of door types", [("Door Types", ["Door Type", "Leaf Width", "Core"], [["T1", "790", "solid"], ["T2", "740", "solid"]])], {"T1": 0, "T2": 0}, {}, "no rows"),
    ("an ironmongery list", [("Door Ironmongery", ["Ref", "Item", "Plate Width", "Qty"], [["H1", "kick plate", "750", "4"], ["H2", "push plate", "300", "2"]])],
     {"H1": 0, "H2": 0}, {}, "no rows"),
    ("ironmongery by door, after the schedule", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790"]]), ("Door Ironmongery", ["Ref", "Leaf Kick Plate Width"], [["D1", "750"]])],
     {"D1": 790}, {}, "right"),
    ("windows and doors in one table, holes only", [("Window and Door Schedule", ["Ref", "Structural Width"], [["D1", "900"], ["W1", "1250"]])], {"W1": 0, "D1": 800}, {}, "no rows"),
    ("windows and doors in one table, with leaves", [("Window and Door Schedule", ["Ref", "Structural Width", "Leaf Width"], [["D1", "900", "790"], ["W1", "1250", ""]])],
     {"D1": 790, "W1": 0}, {}, "question"),
    ("windows under the doors, a title between, no new heading", [("Door Schedule", ["Ref", "Structural Width"], [["D1", "900"], ["Window", "Schedule"], ["W1", "1250"]])],
     {"D1": 800, "W1": 0}, {}, "right"),
    ("windows under the doors, with their own heading", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790"], ["Window Ref", "Leaf Width"], ["W1", "650"]])],
     {"D1": 790, "W1": 0}, {}, "right"),
    ("two heading rows, the sides below", [("Door Schedule", ["Ref", "Leaf", "", "Structural", ""], [["", "Width", "Height", "Width", "Height"], ["D1", "790", "2050", "900", "2100"]])],
     {"D1": 790}, {}, "question"),
    ("two heading rows, the marks below", [("Door Schedule", ["", "Leaf", "", "Structural", ""], [["Ref", "Width", "Height", "Width", "Height"], ["D1", "790", "2050", "900", "2100"]])],
     {"D1": 790}, {}, "question"),
    ("two heading rows, first leaf and second leaf", [("Door Schedule", ["Ref", "Leaf Width", ""], [["", "Leaf A", "Leaf B"], ["D1", "790", "440"]])], {"D1": 1230}, {"D1": 2}, "question"),
    ("a column for each leaf", [("Door Schedule", ["Ref", "Leaf 1 Width", "Leaf 2 Width"], [["D1", "790", "440"]])], {"D1": 1230}, {"D1": 2}, "question"),
    ("existing and new widths", [("Door Schedule", ["Ref", "Leaf Width", "Leaf Width"], [["D1", "690", "790"]])], {"D1": 790}, {}, "question"),
    ("the vision panel of a leaf", [("Door Schedule", ["Ref", "Leaf Vision Panel Width", "Structural Width"], [["D1", "310", "900"]])], {"D1": 790}, {}, "question"),
    ("frame and leaf in one heading", [("Door Schedule", ["Ref", "Frame / Leaf Width"], [["D1", "880"]])], {"D1": 790}, {}, "question"),
    ("height before width", [("Door Schedule", ["Ref", "Leaf Size (H x W)"], [["D1", "2050 x 790"]])], {"D1": 790}, {}, "question"),
    ("two unlike leaves in one size", [("Door Schedule", ["Ref", "Leaf Size"], [["D1", "790+440 x 2050"]])], {"D1": 1230}, {"D1": 2}, "question"),
    ("a count inside the size", [("Door Schedule", ["Ref", "Leaf Size"], [["D1", "2 no. 740 x 2050"]])], {"D1": 1480}, {"D1": 2}, "question"),
    ("centimetres and metres", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "79"], ["D2", "0.74"]])], {"D1": 790, "D2": 740}, {}, "question"),
    ("an opening that is the clear way", [("Door Schedule", ["Ref", "Opening Width"], [["D1", "750"]])], {"D1": 790}, {}, "question"),
    ("a door size, of leaf or hole", [("Door Schedule", ["Ref", "Door Size"], [["D1", "900 x 2100"]])], {"D1": 790}, {}, "question"),
    ("marks along the top", [("Door Schedule", ["Door No", "D1", "D2"], [["Leaf Width", "790", "740"], ["Leaf Height", "2050", "2050"]])], {"D1": 790, "D2": 740}, {}, "no rows"),
    ("two tables side by side", [("Door Schedule", ["Ref", "Leaf Width", "Ref", "Leaf Width"], [["D1", "790", "D2", "740"]])], {"D1": 790, "D2": 740}, {}, "no rows"),
    ("a pair's width, overall", [("Door Schedule", ["Ref", "Overall Leaf Width", "Structural Width"], [["D1", "740", "1580"]])], {"D1": 1480}, {"D1": 2}, "question"),
    ("both leaves said, one leaf meant", [("Door Schedule", ["Ref", "Width both leaves", "Structural Width"], [["D1", "740", "1580"]])], {"D1": 1480}, {"D1": 2}, "question"),
    # a second list, written when the reader had stopped changing; five of them got a sure size at first (their titles)
    ("leaves and width in one heading", [("Door Schedule", ["Ref", "Leaf Width (No. of leaves)"], [["D1", "740 (2)"]])],
     {"D1": 1480}, {"D1": 2}, "question"),
    ("a leaf's thickness", [("Door Schedule", ["Ref", "Leaf Thickness", "Structural Width"], [["D1", "444", "900"]])],
     {"D1": 790}, {}, "question"),
    ("size with thickness", [("Door Schedule", ["Ref", "Leaf Size (W x H x T)"], [["D1", "790 x 2050 x 44"]])],
     {"D1": 790}, {}, "question"),
    ("active leaf only", [("Door Schedule", ["Ref", "Active Leaf Width", "Structural Width"], [["D1", "790", "1330"]])],
     {"D1": 1230}, {"D1": 2}, "question"),
    ("a floor number as the mark", [("Door Schedule", ["Floor No", "Leaf Width"], [["1", "790"]])],
     {"1": 0}, {}, "no rows"),
    ("a room number as the mark", [("Door Schedule", ["Room No", "Leaf Width"], [["12", "790"]])],
     {"12": 0}, {}, "no rows"),
    ("drawing references", [("Door details", ["Drawing Ref", "Scale", "Leaf Width"], [["A1", "5", "790"]])],
     {"A1": 0}, {}, "no rows"),
    ("a plain ref list of types with sizes", [("Door Types", ["Ref", "Leaf Width"], [["T1", "790"]])],
     {"T1": 0}, {}, "question"),
    ("a cupboard door list", [("Kitchen Unit Doors", ["Ref", "Leaf Width", "Leaf Height"], [["K1", "597", "715"]])],
     {"K1": 0}, {}, "question"),
    ("a garage and gate schedule", [("Gate Schedule", ["Ref", "Leaf Width"], [["G1", "900"]])],
     {"G1": 0}, {}, "question"),
    ("frame sizes only", [("Door Schedule", ["Ref", "Frame Width", "Frame Height"], [["D1", "880", "2090"]])],
     {"D1": 790}, {}, "question"),
    ("imperial and metric", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "2'6\""]])],
     {"D1": 762}, {}, "question"),
    ("hatches in a door schedule", [("Door and Hatch Schedule", ["Ref", "Structural Width"], [["D1", "900"], ["H1", "600"]])],
     {"D1": 800, "H1": 0}, {}, "question"),
    ("removed doors in the same table", [("Doors to be removed", ["Ref", "Leaf Width"], [["D1", "790"]])],
     {"D1": 0}, {}, "question"),
    ("sizes of the lining", [("Door Schedule", ["Ref", "Lining Width", "Leaf Width"], [["D1", "132", "790"]])],
     {"D1": 790}, {}, "question"),
    # a third list, after that repair; the last of it got a sure size at first, where no leaf was drawn
    ("spare and stock doors", [("Stock Doors", ["Ref", "Leaf Width"], [["S1", "790"]])],
     {"S1": 0}, {}, "question"),
    ("door frames", [("Door Frame Schedule", ["Ref", "Structural Width"], [["F1", "900"]])],
     {"F1": 0}, {}, "question"),
    ("fire doors with intumescent", [("Fire Door Schedule", ["Ref", "Leaf Width", "Fire Rating"], [["D1", "790", "30"]])],
     {"D1": 790}, {}, "question"),
    ("order list", [("Door Schedule", ["Item No", "Door Ref", "Leaf Width", "Order Qty"], [["1", "D1", "790", "2"]])],
     {"D1": 790, "1": 0}, {}, "question"),
    ("wall opening widths", [("Door Schedule", ["Ref", "Wall Thickness", "Structural Opening Width"], [["D1", "125", "900"]])],
     {"D1": 800}, {}, "right"),
    ("glass size in a leaf column", [("Door Schedule", ["Ref", "Leaf", "Size"], [["D1", "glazed", "300 x 900"]])],
     {"D1": 790}, {}, "question"),
    ("size of handle", [("Door Schedule", ["Ref", "Leaf Width", "Handle Height"], [["D1", "790", "1050"]])],
     {"D1": 790}, {}, "question"),
    ("two leaves on two lines", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790\n440"]])],
     {"D1": 1230}, {"D1": 2}, "question"),
    ("leaf width in two units", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790 (2ft 7)"]])],
     {"D1": 790}, {}, "question"),
    ("a merged mark over two rows", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790"], ["", "440"]])],
     {"D1": 1230}, {"D1": 2}, "question"),
    ("no title at all", [("", ["Ref", "Leaf Width"], [["X1", "790"]])],
     {"X1": 0}, {}, "question"),
    ("a height typed under the width", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "1981"]])], {"D1": 762}, {}, "question"),
]


@pytest.mark.parametrize("tables, true, leaves, want", [u[1:] for u in UNSEEN], ids=[u[0] for u in UNSEEN])
def test_no_table_the_reader_was_not_made_for_gives_a_sure_wrong_size(tables, true, leaves, want):
    words, rules = [], []
    for k, (title, heads, rows) in enumerate(tables):
        w, r = table(heads, rows, title=title, y0=20 + 60 * k, wide=45)
        words, rules = words + w, rules + r
    rows = read_schedule(words, rules)
    did = set()
    for mark, r in rows.items():
        for drawn in (None, true.get(mark, 0) / 1000 or None):
            s = printed_size(r, leaves.get(mark, 1), drawn)
            if s.doubts:
                did.add("question")
                continue
            assert true.get(mark), f"{mark} is no door, and has a sure size"
            assert s.leaf_w is None or s.leaf_w == true[mark] / 1000, f"{mark}: {s.leaf_w}"
            did.add("right")
    assert ("question" if "question" in did else "right" if did else "no rows") == want


# ---- the size a door is held with ---------------------------------------------------------------------------------

def row(**kw):
    return Row(**{"mark": "D1", "rooms": (), "hole_w": None, "hole_h": None, "leaves": (), "leaf_is": "one leaf", "fire": "not said", "unread": "", **kw})


def test_a_pair_printed_as_one_leaf_is_held_as_both():
    s = printed_size(row(hole_w=1.580, leaves=((0.740, 2.050),)), 2, 1.48)
    assert (s.leaf_w, s.leaf_h, s.doubts) == (1.480, 2.050, ())


def pair_row(head, width, hole=None):
    """The row of a pair as the schedule is read, not made by hand."""
    heads, cells = ["Mark", "Room", head], ["D1", "Lobby", width]
    if hole:
        heads, cells = [*heads, "Structural Width"], [*cells, hole]
    return read_schedule(*table(heads, [cells, ["D2", *cells[1:]]], wide=70))["D1"]


def test_columns_that_differ_on_one_leaf_or_both_say_neither_on_the_finders_list():
    from bim.reader.job.door_schedule import read_pages
    from tests.test_outside_openings import table
    words, rules = table([["Door ref", "Width of one leaf", "Width of both leaves"], ["D1", "1480", "1480"]])
    row = read_pages([([*words, ("Door", (1, -4, 5, -2)), ("schedule", (6, -4, 14, -2))], rules)], choose=False)["D1"]
    assert row.leaf_is == "not told" and row.unread


def test_two_leaf_columns_that_differ_in_height_alone_hold_no_size_on_the_finders_list():
    from bim.reader.job.door_schedule import read_pages
    from tests.test_outside_openings import table
    words, rules = table([["Door ref", "Leaf size", "Door leaf size"], ["D1", "826 x 2040", "826 x 1981"]])
    row = read_pages([([*words, ("Door", (1, -4, 5, -2)), ("schedule", (6, -4, 14, -2))], rules)], choose=False)["D1"]
    assert row.leaves == () and not row.chosen and "two columns" in row.unread


@pytest.mark.parametrize("width", ["1480", "740"])
def test_a_heading_that_does_not_say_one_leaf_or_both_is_a_question(width):
    s = printed_size(pair_row("Door Leaf Width", width), 2, None)
    assert s.leaf_w == int(width) / 1000 and any("one leaf or both" in d for d in s.doubts)


# Headings and one row; what the row should hold: leaf widths in mm, one leaf or both, fire, and a word of its doubt ("" for none).
CELLS = [
    (["Ref", "Leaf Size", "Door Leaf Size"], ["D1", "790 x 2050", "740 x 2050"], [740], "not told", "not said", "two columns"),
    (["Ref", "Leaf Size", "Door Leaf Size"], ["D1", "790 x 2050", "790 x 2050"], [790], "not told", "not said", ""),
    (["Ref", "Width each leaf", "Width both leaves"], ["D1", "740", "740"], [740], None, "not said", "two columns"),
    (["Ref", "Leaf Width", "Each Leaf"], ["D1", "740", "solid"], [740], "not told", "not said", ""),
    (["Ref", "Leaf Width", "Fire Rating"], ["D1", "740", "-"], [740], "not told", "none", ""),
    (["Ref", "Leaf Width", "Fire Rating"], ["D1", "740", ""], [740], "not told", "not said", ""),
    (["Ref", "Leaf Width", "Glass Width"], ["D1", "740", "310"], [740], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Door Width"], ["D1", "900", "790"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Panel"], ["D1", "900", "790 x 2050"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Door Width"], ["D1", "900", ""], [], "not told", "not said", ""),
    (["Ref", "Structural Width", "Leaf Size"], ["D1", "900", "to follow"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Leaf Size"], ["D1", "900", "n/a"], [], "not told", "not said", ""),
    (["Ref", "Leaf Width", "Frame Width"], ["D1", "740", "830"], [740], "not told", "not said", ""),
    (["Ref", "Structural Width", "Thickness (mm)", "Wall Thickness"], ["D1", "900", "44", "125"], [], "not told", "not said", ""),
    (["Ref", "Structural Width", "Leaf Thickness (mm)"], ["D1", "900", "44"], [], "not told", "not said", ""),
    (["Ref", "Structural Width", "Leaf Size & Thickness"], ["D1", "900", "790 x 2050 x 44"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Width & Thickness"], ["D1", "900", "790"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Thickness"], ["D1", "900", "790 x 2050"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Width", "Glass Thickness (mm)"], ["D1", "900", "310"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Structural Size", "Leaf"], ["D1", "900", "solid"], [], "not told", "not said", "prints what is not read"),
    (["Ref", "Leaf Width", "Leaf Height"], ["D1", "2050", "790"], [2050], "not told", "not said", "wider than it is high"),
]


@pytest.mark.parametrize("heads, cells, widths, leaf_is, fire, doubt", CELLS)
def test_what_a_row_holds_and_doubts(heads, cells, widths, leaf_is, fire, doubt):
    r = read_schedule(*table(heads, [cells], wide=45))["D1"]
    assert [round(1000 * w) for w, _ in r.leaves] == widths and r.fire == fire and leaf_is in (None, r.leaf_is)
    assert (doubt in r.unread) if doubt else r.unread == ""


def test_in_a_window_and_door_schedule_the_doubt_is_on_the_rows_with_no_leaf():
    rows = read_schedule(*table(["Ref", "Structural Width", "Leaf Width"], [["D1", "900", "790"], ["W1", "1250", ""]], title="Window and Door Schedule"))
    assert rows["D1"].unread == "" and "windows too" in rows["W1"].unread


def test_a_line_between_the_rows_is_no_second_heading_row():
    rows = read_schedule(*table(["Ref", "Leaf Width"], [["D1", "790"], ["", "Height"], ["D2", "740"]]))
    assert [rows[m].unread for m in ("D1", "D2")] == ["", ""]


def test_a_second_heading_row_that_changes_what_a_column_says_is_a_question():
    r = read_schedule(*table(["Ref", "Leaf Width", "Core"], [["", "in oak", ""], ["D1", "880", "solid"]]))["D1"]
    assert r.unread == ""                                                                    # it says nothing of a size
    r = read_schedule(*table(["Ref", "Leaf Width", "Core"], [["", "frame width", ""], ["D1", "880", "solid"]]))["D1"]
    assert r.unread == "the headings stand in two rows"


def test_a_title_that_names_another_thing_is_a_question_though_the_heading_says_door():
    assert "title" in read_schedule(*table(["Door Ref", "Leaf Width"], [["D1", "790"]], title="Gate Schedule"))["D1"].unread
    assert read_schedule(*table(["Door Ref", "Leaf Width"], [["D1", "790"]], title="Level 1"))["D1"].unread == ""
    assert read_schedule(*table(["Ref", "Leaf Width"], [["D1", "790"]], title="Door Schedule L77"))["D1"].unread == ""


def test_two_printed_leaves_fit_a_drawn_pair_and_not_a_single_door():
    two = row(hole_w=1.330, leaves=((0.790, 2.050), (0.440, 2.050)))
    assert printed_size(two, 2, 1.23).doubts == () and "two leaves" in " ".join(printed_size(two, 1, 1.23).doubts)


@pytest.mark.parametrize("drawn, sure", [(0.88, True), (0.95, False)])
def test_a_width_more_than_15_in_100_from_the_drawn_door_is_a_question(drawn, sure):
    assert (printed_size(row(hole_w=0.88, leaves=((0.780, 2.050),)), 1, drawn).doubts == ()) is sure


@pytest.mark.parametrize("hole, leaf, sure", [
    (None, 0.626, False), (None, 1.390, True), (1.580, 1.480, True), (0.700, 0.626, False), (1.200, None, False), (1.500, None, True), (None, 2.100, False)])
def test_with_no_swing_the_printed_size_is_checked_against_the_break_in_the_wall(hole, leaf, sure):
    """A break 1.60 m wide: the printed hole, or the leaf where none is printed, more than 15% off it is a question."""
    leaves = 2 if leaf == 1.480 else 1
    s = printed_size(row(hole_w=hole, leaves=((leaf / leaves, 2.050),) if leaf else ()), leaves, None, 1.60)
    assert (s.doubts == ()) is sure and (sure or any("the break in the wall is 1.60 m" in d for d in s.doubts))
    assert (s.leaf_w, s.hole_w) == (leaf, hole)


@pytest.mark.parametrize("width", ["1480", "740"])
def test_the_hole_and_the_drawn_pair_together_settle_one_leaf_or_both(width):
    s = printed_size(pair_row("Door Leaf Width", width, "1580"), 2, 1.5)
    assert (s.leaf_w, s.doubts) == (1.480, ()) and "by the printed hole and the pair as drawn" in s.how
    for hole, drawn in (("1580", None), (None, 1.5)):                                      # one of them alone settles nothing
        s = printed_size(pair_row("Door Leaf Width", width, hole), 2, drawn)
        assert any("one leaf or both" in d for d in s.doubts) and s.how == "", (hole, drawn)


# ---- a schedule of several pages (W1.258) ---------------------------------------------------------------------------

HEADS = ["Ref", "Leaf Width", "Fire Rating"]


def pages(*ps):
    return read_pages([table(h, rows, **k) for h, rows, k in ps])


def test_a_page_that_goes_on_with_the_same_columns_keeps_the_headings():
    rows = pages((HEADS, [["D1", "790", "30"]], {}), (["D2", "740", "30"], [["D3", "690", "-"]], {"title": ""}), (["D4", "840", "60"], [], {"title": "", "y0": 60}))
    assert {m: (round(1000 * r.leaves[0][0]), r.unread) for m, r in rows.items()} == {"D1": (790, ""), "D2": (740, ""), "D3": (690, ""), "D4": (840, "")}


def test_a_page_with_its_own_headings_starts_afresh():
    rows = pages((HEADS, [["D1", "790", "30"]], {}), (["Ref", "Structural Width", "Fire Rating"], [["D2", "900", "30"]], {}))
    assert rows["D2"].leaves == () and rows["D2"].hole_w == 0.9


@pytest.mark.parametrize("heads, more", [
    (["D2", "740", "30"], {"title": "", "wide": 32}),                       # columns elsewhere
    (["D2", "740"], {"title": ""}),                                         # a column less
    (["D2", "740", "30", "x"], {"title": ""}),                              # a column more
    (["D2", "740", "30"], {"title": "Ironmongery"}),
    (["D2", "740", "30"], {"title": "Ironmongery Schedule"}),
    (["Code", "Plate", "Finish"], {"title": ""}),
    (["D2", "740", "30"], {"title": "Window Schedule"}),
    (["Window Ref", "Leaf Width", "Fire Rating"], {"title": ""}),
])
def test_a_page_that_is_another_table_does_not_go_on(heads, more):
    rows = pages((HEADS, [["D1", "790", "30"]], {}), (heads, [["D3", "690", "30"]], more))
    assert rows["D1"].unread == "" and set(rows) <= {"D1", "D3"} and (heads[0] == "Window Ref" or "D3" not in rows)


@pytest.mark.parametrize("marks", [("A.1", "A.2", "A.3"), ("X-05", "X-06", "X-07"), ("QX 07", "QX 08", "QX 09"), ("Q/1", "Q/2", "Q/3")])
@pytest.mark.parametrize("blank", [0, 1])
def test_a_row_with_only_its_mark_filled_is_a_row_and_no_title(marks, blank):
    rows = read_schedule(*table(HEADS, [[m, *(("", "") if i == blank else ("790", "30"))] for i, m in enumerate(marks)]))
    assert set(rows) == set(marks) and all(r.unread == "" for r in rows.values())
    assert rows[marks[blank]].leaves == ()


def test_only_the_last_table_of_a_page_goes_on_to_the_next():
    door, other = table(HEADS, [["D1", "790", "30"]]), table(["Ref", "Item", "Plate Width"], [["H1", "plate", "300"]], title="Ironmongery", y0=80, wide=28)
    rows = read_pages([(door[0] + other[0], door[1] + other[1]), table(["D2", "740", "30"], [], title="")])
    assert set(rows) == {"D1"}


def test_a_page_between_that_is_no_schedule_ends_it():
    rows = pages((HEADS, [["D1", "790", "30"]], {}), (["Item", "Note"], [["a", "b"]], {"title": "", "wide": 40}), (["D2", "740", "30"], [], {"title": ""}))
    assert set(rows) == {"D1"}


def test_one_mark_on_two_pages_with_two_rows_is_not_trusted():
    rows = pages((HEADS, [["D1", "790", "30"]], {}), (["D1", "740", "30"], [], {"title": ""}))
    assert "twice" in rows["D1"].unread
    assert pages((HEADS, [["D1", "790", "30"]], {}), (["D1", "790", "30"], [], {"title": ""}))["D1"].unread == ""


# Tables written after the reader stood still, in five lists (W1.258, W1.259); each list's first run is in architecture/design/bim-reader-job.md, "Unseen
# tables". Pages, each a list of tables (title, headings, rows); the true leaf and hole of each mark in mm (0: none, or no door); leaves; the verdict.
UNSEEN_PAGES = [
    ("overleaf: windows, same columns, a title in the first row", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Windows', ''], [['W1', '900']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: ironmongery, same columns, own headings", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Item', 'Length'], [['H1', '450']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: ironmongery, title only as a row", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Ironmongery', ''], [['H1', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: screens, title in the first row", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Glazed screens', ''], [['S1', '900']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: the headings again, sides swapped", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Leaf Height'], [['D1', '790', '2050']])],
      [('', ['Ref', 'Leaf Height', 'Leaf Width'], [['D2', '2050', '740']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "right"),
    ("overleaf: headings in other words", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Ref', 'Frame Width'], [['D2', '830']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "question"),
    ("overleaf: a legend with numbers", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['1', 'Hinges 100'], [['2', '300']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: a legend, a title above it", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('Notes', ['1', '450'], [['2', '300']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: a list of parts, no title", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['P1', '450'], [['P2', '300']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("two tables on page one, the second goes on", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']]), ('Frames', ['Ref', 'Frame Width'], [['F1', '830']])],
      [('', ['F2', '840'], [])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("three pages, a revision table between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('Revisions', ['Rev', 'Note'], [['A', 'first']])],
      [('', ['D2', '740'], [])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "right"),
    ("a mark twice overleaf, first with no size", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '']])],
      [('', ['D1', '740'], [])],
     ], {'D1': (740, 0)}, {}, "question"),
    ("two buildings, one mark, a page each", [
      [('Plot 1 Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('Plot 2 Door Schedule', ['Ref', 'Leaf Width'], [['D1', '690']])],
     ], {'D1': (0, 0)}, {}, "question"),
    ("struct opening beside the finished opening", [
      [('Door Schedule', ['Ref', 'Struct Opening Width', 'Finished Opening Width'], [['D1', '900', '860']])],
     ], {'D1': (0, 900)}, {}, "question"),
    ("struct opening of the wall steel", [
      [('Door Schedule', ['Ref', 'Struct Opening Lintel Width'], [['D1', '1200']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("struct opng for a duct", [
      [('Door Schedule', ['Ref', 'Struct Opng Duct', 'Leaf Width'], [['D1', '300', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("street opening", [
      [('Door Schedule', ['Ref', 'Str Opening', 'Leaf Width'], [['D1', '6000', '790']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("thickness, then a width typed there", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Wall Thickness'], [['D1', '900', '1200']])],
     ], {'D1': (0, 900)}, {}, "question"),
    ("wall and door thickness in one cell", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Wall / Door Thickness'], [['D1', '790', '125 / 44']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("thickness and width in one heading", [
      [('Door Schedule', ['Ref', 'Leaf Width / Thickness'], [['D1', '790']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("thickness and width in one cell", [
      [('Door Schedule', ['Ref', 'Leaf Thickness'], [['D1', '44 x 790']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("a door id and a room id", [
      [('Door Schedule', ['Door ID', 'Room ID', 'Leaf Width'], [['D1', '12', '790']])],
     ], {'D1': (790, 0), '12': (0, 0)}, {}, "question"),
    ("an id of the type", [
      [('Door Schedule', ['Type ID', 'Leaf Width'], [['T1', '790']])],
     ], {'T1': (0, 0)}, {}, "no rows"),
    ("a bare id", [
      [('Door Schedule', ['ID', 'Leaf Width'], [['1', '790']])],
     ], {'1': (0, 0)}, {}, "question"),
    ("hole read, leaf under Panel Width", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Panel Width'], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf under Leaf, bare number", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf'], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf under Door, bare number", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Door'], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf under Type, a code", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Type'], [['D1', '900', 'FD30 790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf in the notes", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', '790 leaf']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf as 2'6", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['D1', '900', '2\'6"']])],
     ], {'D1': (762, 900)}, {}, "question"),
    ("leaf read, hole to be confirmed", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['D1', 'tbc', '790']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("openings width of windows and doors", [
      [('Openings Schedule', ['Ref', 'Structural Openings Width'], [['O1', '1200']])],
     ], {'O1': (0, 0)}, {}, "no rows"),
    ("tag of a panel", [
      [('Panels', ['Tag', 'Leaf Width'], [['P1', '600']])],
     ], {'P1': (0, 0)}, {}, "question"),
    ("frames after the doors, one line between, same page", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['Frame sizes', ''], ['D2', '830']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "question"),
    ("a line of the maker's name between the rows", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['By Acme', ''], ['D2', '740']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "question"),
    ("hatches, a line of two cells between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['Hatches', 'access'], ['H1', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: a line of two cells, then hatches with D marks", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Hatches', 'access'], [['D2', '450']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: wardrobe doors titled", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Wardrobe doors', ''], [['D2', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: a line of windows, not in the first cell", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Note'], [['D1', '790', '']])],
      [('', ['', 'Windows', ''], [['D9', '900', '']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: a title above, further off", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('Cupboards', ['D2', '450'], [])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: a floor line", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['First Floor', ''], [['D2', '740']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "right"),
    ("overleaf: floor in the mark", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['XG1', '790']])],
      [('', ['XF1', '740'], [])],
     ], {'XG1': (790, 0), 'XF1': (740, 0)}, {}, "question"),
    ("overleaf: units change in a line", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['All in inches', ''], [['D2', '400']])],
     ], {'D1': (790, 0), 'D2': (1016, 0)}, {}, "question"),
    ("overleaf: the columns moved a little", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Ref', 'Leaf Width', 'Leaf Height'], [['D2', '740', '2050']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "question"),
    ("windows and doors, windows overleaf with D marks", [
      [('Door and Window Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['W1', '900'], [['D2', '740']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "question"),
    ("revised row at the end, same mark", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['D2', '740'], [['D1', '840']])],
     ], {'D1': (840, 0), 'D2': (740, 0)}, {}, "question"),
    ("hole read, leaf under Set Width", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Set Width'], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf in the type code, joined", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Type'], [['D1', '900', 'L790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf in the type code, with a stroke", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Type'], [['D1', '900', 'A/790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, two leaves in the notes", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '1300', '790+440']])],
     ], {'D1': (1230, 1300)}, {'D1': 2}, "question"),
    ("hole read, leaf in the notes as feet", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', '2\'6" leaf']])],
     ], {'D1': (762, 900)}, {}, "question"),
    ("hole read, leaf in the room cell", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Location'], [['D1', '900', 'Store 790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf in the fire cell", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Fire Rating'], [['D1', '900', 'FD30 790 leaf']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf in the mark cell", [
      [('Door Schedule', ['Ref', 'Structural Opening Width'], [['D1 (790)', '900']])],
     ], {'D1 (790)': (790, 900)}, {}, "question"),
    ("hole read, a clear width, no leaf", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Clear Width'], [['D1', '900', '750']])],
     ], {'D1': (0, 900)}, {}, "right"),
    ("hole read, leaf under a heading left empty", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', ''], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf under Frame", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Frame'], [['D1', '900', '790 leaf']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole and leaf width in one cell of the hole", [
      [('Door Schedule', ['Ref', 'Structural Opening Width'], [['D1', '900 (790)']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("structural width of the leaf", [
      [('Door Schedule', ['Ref', 'Structural Leaf Width'], [['D1', '790']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("thickness under Leaf with mm", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf mm'], [['D1', '900', '44']])],
     ], {'D1': (0, 900)}, {}, "question"),
    ("overall thickness in the leaf width's place", [
      [('Door Schedule', ['Ref', 'Overall Thickness', 'Leaf Width'], [['D1', '790', '44']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("struct opening height only", [
      [('Door Schedule', ['Ref', 'Struct Opening Height', 'Leaf Width'], [['D1', '2100', '790']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("id and ref", [
      [('Door Schedule', ['ID', 'Door Ref', 'Leaf Width'], [['1', 'D1', '790']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("shutters, a two cell line, marks alike", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['Shutters', 'steel'], ['D2', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("a line with a number in it between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['Phase 2 cupboards', ''], ['D2', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("a line with a number, two words, between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['Cupboards 2', ''], ['D2', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("a line in the size column between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['', 'Cupboards'], ['D2', '450']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("cupboards right under the headings", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Cupboards', ''], ['D2', '450']])],
     ], {}, {}, "question"),
    ("overleaf: cupboards line then more pages", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Cupboards', ''], [['D2', '450']])],
      [('', ['D3', '460'], [])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: page two is ironmongery sets keyed by door", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['D1', '300'], [])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: page two keyed by door, first seen there", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Note'], [['D1', '790', '']])],
      [('Ironmongery', ['D2', '300', 'plate'], [])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("hole read, leaf in the maker's code", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Code'], [['D1', '900', 'XY790Z']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf in the maker's long code", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Code'], [['D1', '900', 'XY07902050']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf as 79 cm", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', 'leaf 79 cm']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf as 0.79 m", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', 'leaf 0.79 m']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf as 2 ft 6", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', '2ft 6 leaf']])],
     ], {'D1': (762, 900)}, {}, "question"),
    ("hole read, leaf under Clear Leaf", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Clear Leaf Width'], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf under Clear Door", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Clear Door Width'], [['D1', '900', '790']])],
     ], {'D1': (0, 900)}, {}, "right"),
    ("hole read, leaf under Overall Door Width", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Overall Door Width'], [['D1', '900', '790']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf under Frame and Door Width", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Frame Door Width'], [['D1', '900', '790']])],
     ], {'D1': (0, 900)}, {}, "right"),
    ("struct opening with a leaf in it", [
      [('Door Schedule', ['Ref', 'Struct Opening for Leaf'], [['D1', '790']])],
     ], {'D1': (790, 890)}, {}, "question"),
    ("thickness column, leaf code", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Thickness', 'Leaf'], [['D1', '900', '44', '790 x 2050']])],
     ], {'D1': (790, 900)}, {}, "right"),
    ("no id, a number and a type", [
      [('Door Schedule', ['ID', 'Type', 'Leaf Width'], [['1', 'A', '790']])],
     ], {}, {}, "question"),
    ("omitted line between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790'], ['Omitted', ''], ['D2', '740']])],
     ], {'D1': (790, 0), 'D2': (0, 0)}, {}, "question"),
    ("floor line between", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Ground Floor', ''], ['D1', '790'], ['First Floor', ''], ['D2', '740']])],
     ], {'D1': (790, 0), 'D2': (740, 0)}, {}, "right"),
    ("overleaf: three columns, a drawing register", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Fire Rating'], [['D1', '790', '30']])],
      [('', ['Drawing', 'Scale', 'Rev'], [['A1', '100', 'B'], ['A2', '500', 'C']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: a register with no headings", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Fire Rating'], [['D1', '790', '30']])],
      [('', ['A1', '500', 'B'], [])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("overleaf: headings read as size but not mark", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Panel', 'Width'], [['D2', '600']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("overleaf: the headings with a digit", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
      [('', ['Ref 2', 'Glass Width'], [['D2', '600']])],
     ], {'D1': (790, 0)}, {}, "question"),
    ("page two of another file kind first", [
      [('Notes', ['a', 'b'], [['1', '2']])],
      [('Door Schedule', ['Ref', 'Leaf Width'], [['D1', '790']])],
     ], {'D1': (790, 0)}, {}, "right"),
    ("hole read, leaf as w790", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Spec'], [['D1', '900', 'w790 h2050']])],
     ], {'D1': (790, 900)}, {}, "question"),
    ("hole read, leaf as 31in", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', '31in leaf']])],
     ], {'D1': (787, 900)}, {}, "question"),
    ("hole read, leaf as 31 and a quote mark", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Notes'], [['D1', '900', '31" leaf']])],
     ], {'D1': (787, 900)}, {}, "question"),
    ("hole read, leaf in the frame's own column", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Frame Width'], [['D1', '900', '790']])],
     ], {'D1': (0, 900)}, {}, "right"),
    ("hole read, leaf counted", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'No of Leaves'], [['D1', '1300', '2']])],
     ], {'D1': (0, 1300)}, {'D1': 2}, "right"),
    ("hole read, a plain row", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Location', 'Fire Rating', 'Colour'], [['D1', '900', 'Store', 'FD30', 'white']])],
     ], {'D1': (0, 900)}, {}, "right"),
    ("hole by size, a plain row on the third floor", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Finish'], [['D301', '900', 'oak']])],
     ], {'D301': (0, 900)}, {}, "right"),
    ("struct opng under a windows title", [
      [('Window Schedule', ['Ref', 'Struct Opng Size'], [['W1', '900 x 1200']])],
     ], {}, {}, "no rows"),
    ("struct openings, no title", [
      [('', ['ID', 'Struct Openings Width'], [['1', '900']])],
     ], {}, {}, "no rows"),
    ("a plain good row", [
      [('Door Schedule', ['Ref', 'Location', 'Structural Opening Width', 'Leaf Width', 'Fire Rating'], [['Q1', 'Store 2', '900', '790', 'FD30']])],
     ], {'Q1': (790, 900)}, {}, "right"),
    ("leaf to match another door", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['Q1', '900', 'as Q2']])],
     ], {'Q1': (790, 900)}, {}, "question"),
    ("leaf width a letter code", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['Q1', '900', 'B']])],
     ], {'Q1': (790, 900)}, {}, "question"),
    ("a ditto mark for the leaf", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['Q1', '900', '790'], ['Q2', '900', '"']])],
     ], {'Q1': (790, 900), 'Q2': (790, 900)}, {}, "question"),
    ("a ditto mark for the hole, no leaf column", [
      [('Door Schedule', ['Ref', 'Structural Opening Width'], [['Q1', '900'], ['Q2', 'do.']])],
     ], {'Q1': (0, 900), 'Q2': (0, 900)}, {}, "question"),
    ("leaf only as nothing, said in the title", [
      [('Door Schedule all leaves 790', ['Ref', 'Structural Opening Width'], [['Q1', '900']])],
     ], {'Q1': (790, 900)}, {}, "question"),
    ("leaf size said in the heading", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf 790 x 2050'], [['Q1', '900', 'oak']])],
     ], {'Q1': (790, 900)}, {}, "no rows"),
    ("leaf size said in the heading, two digits", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf 79 cm'], [['Q1', '900', 'oak']])],
     ], {'Q1': (790, 900)}, {}, "question"),
    ("a note row under the table", [
      [('Door Schedule', ['Ref', 'Structural Opening Width'], [['Q1', '900'], ['', 'All leaves 790']])],
     ], {'Q1': (790, 900)}, {}, "question"),
    ("sizes struck and changed", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1', '790 740']])],
     ], {'Q1': (740, 0)}, {}, "question"),
    ("a revision letter by the size", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1', '790 A']])],
     ], {'Q1': (790, 0)}, {}, "question"),
    ("a tolerance", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1', '790 +/-2']])],
     ], {'Q1': (790, 0)}, {}, "question"),
    ("millimetres to a half in the leaf, whole hole", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['Q1', '900', '790.5']])],
     ], {'Q1': (790.5, 900)}, {}, "right"),
    ("half written with a comma", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['Q1', '900', '790,5']])],
     ], {'Q1': (790.5, 900)}, {}, "question"),
    ("European thousands", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Leaf Width'], [['Q1', '1.900', '1.790']])],
     ], {'Q1': (1790, 1900)}, {}, "question"),
    ("size with deduction", [
      [('Door Schedule', ['Ref', 'Leaf Size'], [['Q1', '790 x (2050-5)']])],
     ], {'Q1': (790, 0)}, {}, "right"),
    ("size with deduction on the width", [
      [('Door Schedule', ['Ref', 'Leaf Size'], [['Q1', '(790-5) x 2050']])],
     ], {'Q1': (785, 0)}, {}, "question"),
    ("a side panel beside the leaf", [
      [('Door Schedule', ['Ref', 'Leaf Size'], [['Q1', '790 x 2050 + 300 panel']])],
     ], {'Q1': (790, 0)}, {}, "question"),
    ("a leaf and a side panel as two sizes", [
      [('Door Schedule', ['Ref', 'Leaf Size'], [['Q1', '790 x 2050, 300 x 2050']])],
     ], {'Q1': (790, 0)}, {}, "question"),
    ("count of leaves with a width", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'No of Leaves'], [['Q1', '790', '2']])],
     ], {'Q1': (1580, 0)}, {'Q1': 2}, "question"),
    ("count of leaves, one drawn", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'No of Leaves'], [['Q1', '1580', '2']])],
     ], {'Q1': (1580, 0)}, {'Q1': 2}, "question"),
    ("fire column holds a height", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Fire Rating'], [['Q1', '900', 'FD30 2050']])],
     ], {'Q1': (0, 900)}, {}, "question"),
    ("fire rating of an odd kind", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Fire Rating'], [['Q1', '790', 'FD45']])],
     ], {'Q1': (790, 0)}, {}, "question"),
    ("room with a size after a dash", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Location'], [['Q1', '900', 'Store - 790']])],
     ], {'Q1': (790, 900)}, {}, "question"),
    ("room number of three digits", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Location'], [['Q1', '790', 'Flat 301']])],
     ], {'Q1': (790, 0)}, {}, "question"),
    ("mark and type in one cell", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1/T2', '790']])],
     ], {'Q1/T2': (790, 0)}, {}, "right"),
    ("two marks in one cell", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1 Q2', '790']])],
     ], {'Q1 Q2': (0, 0)}, {}, "question"),
    ("mark over two lines of a merged row", [
      [('Door Schedule', ['Ref', 'Leaf Width', 'Finish'], [['Q1', '790', 'oak'], ['', '', 'paint'], ['Q2', '740', 'oak']])],
     ], {'Q1': (790, 0), 'Q2': (740, 0)}, {}, "question"),
    ("overleaf: a numbered line first", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1', '790']])],
      [('', ['', '440'], [['Q2', '740']])],
     ], {'Q1': (1230, 0), 'Q2': (740, 0)}, {'Q1': 2}, "question"),
    ("overleaf: notes only", [
      [('Door Schedule', ['Ref', 'Leaf Width'], [['Q1', '790']])],
      [('', ['All leaves 44 thick', ''], [['Q2', '740']])],
     ], {'Q1': (790, 0), 'Q2': (740, 0)}, {}, "question"),
    ("circled figures", [
      [('Door Schedule', ['Ref', 'Structural Opening Width', 'Set'], [['Q1', '900', '②']])],
     ], {'Q1': (0, 900)}, {}, "question"),
]


@pytest.mark.parametrize("pages_, true, leaves, want", [u[1:] for u in UNSEEN_PAGES], ids=[u[0] for u in UNSEEN_PAGES])
def test_no_page_the_reader_was_not_made_for_gives_a_sure_wrong_size_or_hides_a_leaf(pages_, true, leaves, want):
    drawn_pages = []
    for tables in pages_:
        got = [table(heads, rows, title=title, y0=20 + 60 * k, wide=60) for k, (title, heads, rows) in enumerate(tables)]
        drawn_pages.append(([w for ws, _ in got for w in ws], [r for _, rs in got for r in rs]))
    did = set()
    for mark, r in read_pages(drawn_pages).items():
        leaf, hole = (v / 1000 for v in true.get(mark, (0, 0)))
        for drawn in (None, leaf or None):
            s = printed_size(r, leaves.get(mark, 1), drawn)
            if s.doubts:
                did.add("question")
                continue
            assert leaf or hole, f"{mark} is no door, and has a sure size"
            assert (s.leaf_w or 0) == leaf, f"{mark}: a leaf printed and not read, or read wrong"
            assert s.hole_w is None or s.hole_w == hole
            did.add("right")
    assert ("question" if "question" in did else "right" if did else "no rows") == want


@pytest.mark.parametrize("head, cell, hole", [("Structural Width", "912.5", 0.9125), ("Structural Width", "912.5 mm", 0.9125), ("Structural Size", "912.5 x 2100", 0.9125),
                                              ("Structural Size", "900 x 2100.5", 0.9), ("Structural Size", "912.5x2100.5", 0.9125)])
def test_a_size_may_end_in_half_a_millimetre(head, cell, hole):
    r = read_schedule(*table(["Ref", head], [["D1", cell]]))["D1"]
    assert (r.hole_w, r.unread) == (hole, "")


@pytest.mark.parametrize("cell", ["912.4", "912.25", "912.50", "912,5", "91.5", "912.5.5", ".5", "912.", "912.5 x", "0.9125"])
def test_other_decimals_are_a_question(cell):
    assert read_schedule(*table(["Ref", "Structural Width"], [["D1", cell]]))["D1"].unread
    assert read_schedule(*table(["Ref", "Structural Size"], [["D1", f"{cell} x 2100"]]))["D1"].unread


# ---- every cell of the row is accounted for (W1.259): digits put in every cell, in many written forms -------------------

WAYS = ["{n}", "{n}mm", "{n} mm", "({n})", "[{n}]", "{n},", "{n}.", ".{n}", ", {n}", "-{n}", "/{n}", "x{n}", "{n}x2050", "{n} x 2050", "{n}\u00d72050", "{n}*2050",
        "{n} by 2050", "{n}+440", "{n}/440", "{n} 440", "L{n}", "w{n}", "{n}w", "Leaf {n}", "leaf {n}, store", "Store {n}", "Bedroom {n} x 6", "Flat {n} store",
        "{n}.5", "{n},5", "{n}\u00bd", "\u00bd", "{n} cm", "{n}cm", "0.{n}", "0.{n} m", "{n}\"", "{n}'", "{n}'6\"", "{n}ft 6", "{n} in", "FD{n}", "FD{n}S", "{n} mins",
        "FD30 {n}", "30/{n}", "{n}2050", "XY{n}Z", "{n}-{n}", "{n}\n{n}", "{n}*", "{n}?", "D1/{n}", "D1 {n}", "D1 ({n})"]
NUMBERS = ("790", "79", "30")
GOOD = [
    (["Ref", "Location", "Structural Width", "Structural Height", "Frame Width", "Clear Width", "Leaf Width", "Leaf Height", "Fire Rating", "Wall Thickness",
      "No of Hinges", "Notes"], ["D1", "Study", "900", "2100", "830", "750", "790", "2050", "FD30", "125", "3", "oak"]),
    (["Ref", "Location", "Structural Width", "Frame", "Fire Rating", "Thickness", "Colour", "Leaf", "Quantity", "Type", ""],
     ["D1", "Study", "900", "steel", "FD30", "44", "white", "solid", "1", "flush", ""]),
    (["Ref", "Room", "Structural Size", "Leaf Size", "Frame Size", "Clear Opening Size", "Fire Rating", "Comments"],
     ["D1", "Study", "900 x 2100", "790 x 2050", "830 x 2080", "750 x 2000", "-", "none"]),
]
SIZED = {f"{n}{x}2050" for n in ("790",) for x in ("x", " x ")}
MAY = {                                                                       # by heading: every cell of the sweep that is fully read; nothing else is
    **dict.fromkeys(["Structural Width", "Frame Width", "Clear Width", "Leaf Width", "Structural Height", "Leaf Height"], {f"{n}{u}" for n in ("790",) for u in ("", "mm", " mm", ".5")}),
    **{h: SIZED | {f"{own} x{n}" for n in ("79", "30")} for h, own in
       (("Structural Size", "900 x 2100"), ("Leaf Size", "790 x 2050"), ("Frame Size", "830 x 2080"), ("Clear Opening Size", "750 x 2000"))},
    "Leaf": SIZED,
    "Fire Rating": {"30", "30 mins", "FD30", "FD30S"},
    **dict.fromkeys(["Wall Thickness", "Thickness"], {f"{n}{u}" for n in ("79", "30") for u in ("", "mm", " mm", ".5")}),
    **dict.fromkeys(["No of Hinges", "Quantity"], {"79", "30"}),
    **dict.fromkeys(["Location", "Room"], {c for n in ("79", "30") for c in (f"Study {n}", f"Study {n},", *(f"{a}{w}{b}" for w in (f"Store {n}", f"Flat {n} store")
                                                                                 for a, b in (("", ""), ("Study ", ""), ("", " Study"))))}),
}


@pytest.mark.parametrize("heads, good", GOOD)
def test_no_sure_size_comes_out_of_a_row_with_a_cell_not_fully_read(heads, good):
    assert read_schedule(*table(heads, [good], wide=45))["D1"].unread == ""
    for i, head in enumerate(heads):
        for cell in {c for w in WAYS for n in NUMBERS for x in [w.replace("{n}", n)] for c in (x, f"{good[i]} {x}", f"{x} {good[i]}")}:
            for mark, r in read_schedule(*table(heads, [[*good[:i], cell, *good[i + 1:]]], wide=45)).items():
                if r.unread or r.notes or cell == good[i]:
                    continue
                if i == 0:                                                     # the mark is the whole cell: only a tag printed so on the plan can be it
                    assert mark == cell and not {"mm", "cm", "x"} & {mark[-2:], mark[3:4]} and " " not in mark.removeprefix("D1")
                    continue
                assert cell in MAY.get(head, ()), f"{head!r} {cell!r} is not read, and the door is sure"
                if head.startswith(("Structural", "Leaf")):                     # and the number held is the one printed
                    held = {"Structural": (r.hole_w, r.hole_h), "Leaf": r.leaves[0] if r.leaves else ()}[head.split()[0]]
                    assert float(cell.split("x")[0].removesuffix("mm")) / 1000 in held


@pytest.mark.parametrize("lines", [[["D1", "790", "30"], ["", "440", ""]], [["", "440", ""], ["D1", "790", "30"]], [["D1", "790", "30"], ["", "", "790"]],
                                   [["D1", "790", "30"], ["", "less \u00bd", ""]], [["D1", "790", "30"], ["Note", "all leaves 740", ""]]])
def test_a_line_with_a_number_and_no_mark_makes_the_rows_beside_it_questions(lines):
    assert "no mark of its own" in read_schedule(*table(HEADS, lines))["D1"].unread
    assert read_schedule(*table(HEADS, [["", "Level 1", ""], ["D1", "790", "30"]]))["D1"].unread == ""


# ---- words with one plain meaning (W1.258): each kept, and each beside a word that makes it something else ------------

@pytest.mark.parametrize("head, cell, hole", [("Struct. Opening Width", "900", 0.9), ("Struct Opng", "900 x 2100", 0.9), ("Structural Openings (W x H)", "900 x 2100", 0.9), ("Str. Opg Size", "900 x 2100", 0.9)])
def test_short_words_for_the_hole(head, cell, hole):
    r = read_schedule(*table(["Ref", head], [["D1", cell]]))["D1"]
    assert (r.hole_w, r.unread) == (hole, "")


@pytest.mark.parametrize("title, heads, cells", [
    ("Door Schedule", ["Ref", "Struct Steel Size"], ["D1", "152 x 890"]),
    ("Door Schedule", ["Ref", "Struc Width"], ["D1", "900"]),
    ("Door Schedule", ["Ref", "Str Width"], ["D1", "900"]),
    ("Door Schedule", ["Ref", "Vent Opng Size"], ["D1", "300 x 600"]),
    ("Door Schedule", ["Ref", "Glazed Opg Width"], ["D1", "600"]),
    ("Door Schedule", ["Ref", "Openings Width"], ["D1", "750"]),
    ("Fire Door Ironmongery Schedule", ["Ref", "Leaf Width"], ["D1", "750"]),
    ("Fire Damper Schedule", ["Ref", "Leaf Width"], ["D1", "750"]),
    ("Fire Schedule", ["Ref", "Leaf Width"], ["D1", "750"]),
])
def test_a_known_word_beside_an_unknown_one_stays_a_question(title, heads, cells):
    r = read_schedule(*table(heads, [cells], title=title, wide=50)).get("D1")
    assert r is None or r.unread


def test_a_leafs_thickness_makes_no_door_schedule():
    assert read_schedule(*table(["Ref", "Leaf Thickness (mm)"], [["S1", "300"]], title="Shutters")) == {}


def test_an_id_is_a_mark_only_of_the_door():
    assert "D1" in read_schedule(*table(["Door ID", "Leaf Width"], [["D1", "790"]]))
    assert read_schedule(*table(["Room ID", "Leaf Width"], [["12", "790"]])) == {}


# ---- a tag on two lines (W1.258) -----------------------------------------------------------------------------------

def test_a_tag_on_two_lines_is_one_tag():
    ws = [("DX", (10, 10, 13, 12)), ("07", (10.4, 12.6, 12.8, 14.6))]
    (t,) = tags_on(ws, ["DX07"])
    assert t.mark == "DX07" and t.at == pytest.approx((11.5, 12.3), abs=0.3)


@pytest.mark.parametrize("below", [
    ("07", (10.4, 16.5, 12.8, 18.5)),                                       # too far below
    ("07", (14.5, 12.6, 16.9, 14.6)),                                       # not under it
    ("07", (10.4, 7.4, 12.8, 9.4)),                                         # above it
    ("07", (10.4, 12.6, 15.0, 17.0)),                                       # other letters: over twice as high
])
def test_two_lines_that_do_not_belong_together_are_no_tag(below):
    assert tags_on([("DX", (10, 10, 13, 12)), below], ["DX07"]) == []


def test_the_nearest_line_below_is_the_tags_own():
    ws = [("DX", (10, 10, 13, 12)), ("07", (10.4, 12.2, 12.8, 14.2)), ("08", (10.4, 14.4, 12.8, 16.4))]
    assert [t.mark for t in tags_on(ws, ["DX07", "DX08"])] == ["DX07"]


def test_a_whole_tag_takes_no_line_below_and_a_whole_tag_below_is_its_own():
    top, below = (10, 10, 13, 12), (10.4, 12.6, 12.8, 14.6)
    assert [t.mark for t in tags_on([("DX1", top), ("2", below)], ["DX1", "DX12"])] == ["DX1"]
    assert [t.mark for t in tags_on([("DX", top), ("7", below)], ["7", "DX7"])] == ["7"]


def test_a_part_beside_and_a_part_below_give_no_tag():
    ws = [("DX", (10, 10, 13, 12)), ("07", (10.4, 12.6, 12.8, 14.6)), ("08", (13.5, 10, 15.9, 12))]
    assert tags_on(ws, ["DX07", "DX08"]) == []


def test_what_needs_no_settling_names_nothing_that_settled_it():
    assert printed_size(pair_row("Width each leaf", "740", "1580"), 2, 1.5).how == ""
    assert printed_size(pair_row("Door Leaf Width", "1480", "1580"), 1, 1.5).how == ""


def test_a_hole_much_wider_than_its_leaf_is_a_question():
    said = "the printed hole is much wider than the printed leaf"
    assert said in printed_size(row(hole_w=1.580, leaves=((0.740, 2.050),)), 1, 0.74).doubts
    assert said in printed_size(row(hole_w=0.980, leaves=((0.740, 2.050),)), 1, 0.74).doubts
    assert said not in printed_size(row(hole_w=0.930, leaves=((0.740, 2.050),)), 1, 0.74).doubts


def test_a_mark_in_two_schedules_with_two_rows_is_not_trusted():
    one, two = row(hole_w=0.9), row(hole_w=1.1)
    assert together([one, two])["D1"].unread and not together([one, one])["D1"].unread


def test_a_hole_and_a_drawn_pair_that_do_not_agree_settle_nothing():
    s = printed_size(pair_row("Door Leaf Width", "740", "1580"), 2, 0.75)
    assert any("one leaf or both" in d for d in s.doubts)


@pytest.mark.parametrize("head, whole", [("Width each leaf", 1.480), ("Width both leaves", 0.740)])
def test_a_heading_that_says_one_leaf_or_both_is_enough(head, whole):
    s = printed_size(pair_row(head, "740"), 2, None)
    assert (s.leaf_w, s.doubts) == (whole, ())


def test_a_pair_printed_as_two_leaves_is_their_sum():
    assert printed_size(row(hole_w=1.370, leaves=((0.740, 2.06), (0.500, 2.06))), 2, 1.24).leaf_w == 1.240


@pytest.mark.parametrize("r, leaves, drawn, word", [
    (row(leaves=((0.800, 2.050),)), 1, 0.60, "drawn"),                                      # the row of another door
    (row(leaves=((0.740, 2.050), (0.740, 2.050))), 1, 0.76, "leaves"),                       # two leaves printed, one drawn
    (row(hole_w=0.900, leaves=((0.800, 2.050),)), 2, 1.6, "hole"),                          # twice the leaf does not fit the hole
    (row(leaves=((1.480, 2.050),), leaf_is="not told"), 2, None, "one leaf or both"),
    (row(leaves=((0.800, 2.050),), unread="two rows"), 1, 0.80, "two rows"),
    (row(), 1, 0.84, "no size"),
    (row(hole_w=0.900), 1, 0.60, "drawn"),
    (row(leaves=((0.6, 2.04), (0.6, 1.98))), 2, 1.2, "heights"),
])
def test_a_size_that_may_be_wrong_is_a_question(r, leaves, drawn, word):
    assert any(word in d for d in printed_size(r, leaves, drawn).doubts)


# ---- tags --------------------------------------------------------------------------------------------------------

def test_a_tag_goes_to_the_one_door_clearly_nearest():
    got = give_tags([Tag("D1", (2.4, 0.5)), Tag("D2", (9.0, 0.4))], {"K1": (2.45, 0.05), "K2": (9.1, 0.05)})
    assert got.given == {"K1": "D1", "K2": "D2"} and got.doubts == {} and got.no_door == ()


def test_a_tag_given_to_a_place_that_is_no_door_is_not_lost():
    tags = [Tag("D1", (2.4, 0.5)), Tag("L1", (9.0, 0.4)), Tag("D3", (30.0, 0.4))]
    given = give_tags(tags, {"K1": (2.45, 0.05), "K2": (9.1, 0.05)}).given      # K2 is a lift's door: it is never saved
    assert given["K2"] == "L1" and [t.mark for t in at_no_door(tags, {given["K1"], None})] == ["L1", "D3"]


def test_a_tag_between_two_doors_goes_to_neither():
    got = give_tags([Tag("D1", (2.4, 0.5))], {"K1": (2.0, 0.05), "K2": (2.9, 0.05)})
    assert got.given == {} and set(got.doubts) == {"K1", "K2"}


@pytest.mark.parametrize("near, far", [(0.8, 1.15), (0.05, 0.3)])
def test_a_little_nearer_is_not_clearly_nearer(near, far):
    assert give_tags([Tag("D1", (0, 0))], {"K1": (near, 0), "K2": (-far, 0)}).given == {}


def test_a_tag_as_near_to_a_door_that_has_its_own_is_still_a_question():
    got = give_tags([Tag("D1", (2.45, 0.5)), Tag("D2", (2.9, 0.05))], {"K1": (2.0, 0.5), "K2": (2.9, 0.1)})
    assert got.given == {"K2": "D2"} and "K1" in got.doubts


def test_a_tag_printed_again_in_a_list_is_not_a_tag_with_no_door():
    got = give_tags([Tag("D1", (2.4, 0.1)), Tag("D1", (40, 3))], {"K1": (2.45, 0.05)})
    assert got.given == {"K1": "D1"} and got.no_door == ()


def test_two_tags_for_one_door_and_one_tag_for_two_doors_are_questions():
    two = give_tags([Tag("D1", (2.4, 0.5)), Tag("D2", (2.5, 0.4))], {"K1": (2.45, 0.05)})
    assert two.given == {} and "K1" in two.doubts
    same = give_tags([Tag("D1", (2.4, 0.5)), Tag("D1", (9.0, 0.4))], {"K1": (2.45, 0.05), "K2": (9.1, 0.05)})
    assert same.given == {} and set(same.doubts) == {"K1", "K2"}


def test_a_tag_inside_one_doors_swing_is_that_doors_only_on_its_own_sheet():
    doors = {"K1": (2.45, 0.05), "K2": (3.0, 0.5)}
    swept = {"K1": [[(2.03, 0.1), (2.87, 0.1), (2.03, 0.94)]], "K2": [[(3.0, 0.9), (3.0, 0.1), (3.8, 0.9)]]}
    assert give_tags([Tag("D1", (2.5, 0.4), own=True)], doors, swept).given == {"K1": "D1"}
    assert give_tags([Tag("D1", (2.5, 0.4))], doors, swept).given == {}
    both = {**swept, "K2": swept["K1"]}
    assert give_tags([Tag("D1", (2.5, 0.4), own=True)], doors, both).given == {}


def test_a_tag_far_from_a_door_that_has_its_own_does_not_make_it_a_question():       # its own door was not found
    got = give_tags([Tag("D1", (2.45, 0.06)), Tag("D2", (3.4, 0.06))], {"K1": (2.45, 0.05)})
    assert got.given == {"K1": "D1"} and got.doubts == {} and got.no_door == ("D2",)


def test_a_tag_with_no_door_is_listed_never_held():
    got = give_tags([Tag("D7", (20, 20))], {"K1": (2.45, 0.05)})
    assert got.no_door == ("D7",) and got.given == {}


def test_a_tag_whose_text_is_split_in_two_is_still_read():
    words = [("DOO", (10, 10, 18, 13)), ("R7", (18.4, 10, 25, 13)), ("D2", (40, 10, 44, 13)), ("D20", (60, 10, 66, 13))]
    assert sorted((t.mark, round(t.at[0], 1)) for t in tags_on(words, {"DOOR7", "D2"})) == [("D2", 42.0), ("DOOR7", 17.5)]


def test_marks_that_differ_only_in_where_the_sign_stands_are_two_marks():
    at = (10, 10, 18, 13)
    for marks in ({"QQ5.66", "QQ56.6"}, {"QQ5.66"}, {"QQ56.6"}):
        assert [t.mark for t in tags_on([("QQ56.6", at)], marks)] == [m for m in marks if m == "QQ56.6"]
    assert [t.mark for t in tags_on([("qq5-66", at)], {"QQ5.66", "QQ56.6"})] == ["QQ5.66"]                  # another sign in the same place
    assert [t.mark for t in tags_on([("QQ5", at), (".66", (18.2, 10, 21, 13))], {"QQ5.66", "QQ56.6"})] == ["QQ5.66"]


def test_two_marks_that_read_the_same_take_a_tag_only_when_printed_exactly():
    at = (10, 10, 18, 13)
    assert [t.mark for t in tags_on([("D-1", at)], {"D-1", "D1"})] == ["D-1"]
    assert tags_on([("D/1", at)], {"D-1", "D1"}) == []


def test_two_texts_apart_are_not_one_tag():
    marks = {"DOOR7"}
    assert tags_on([("DOO", (10, 10, 18, 13)), ("R7", (30, 10, 37, 13))], marks) == []
    assert tags_on([("DOO", (10, 10, 18, 13)), ("R7", (18.4, 20, 25, 23))], marks) == []


@pytest.mark.parametrize("printed, sides, says", [
    (("Blue room",), (Named(("Green room",)), Named(())), "cannot be read"),
    (("Passage", "Den 1"), (Named(("Den 1",)), Named(("Passage",))), "agree"),
    (("Passage", "Den 1"), (Named(("Den 2",)), Named(("Passage",))), "disagree"),
    (("Passage", "Red room"), (Named(("Amber room", "Red room")), Named(("Passage",))), "agree"),
    (("Passage", "Passage"), (Named(("Passage",)), Named(("Den 1",))), "disagree"),
    (("Passage", "Den 1"), (Named(()), Named(("Passage",))), "cannot be read"),
    (("Blue room",), (Named(("Green room",)), Named(("BLUE ROOM",))), "agree"),
    ((), (Named(("Green room",)), Named(("Blue room",))), "cannot be read"),
])
def test_the_schedules_rooms_check_the_tag(printed, sides, says):
    assert rooms_agree(printed, sides) == says


# ---- two sheets --------------------------------------------------------------------------------------------------

GRID = [(str(i).zfill(2), (4.0 * i, 12.0)) for i in range(1, 6)] + [(c, (0.0, 3.0 * i)) for i, c in enumerate("ABCD")]
WALLS = [((4, 0), (20, 0)), ((4, 0.3), (20, 0.3)), ((7.3, 0.3), (7.3, 8)), ((7.4, 0.3), (7.4, 8)), ((4, 8), (20, 8)), ((11.9, 0.3), (11.9, 8))]


def moved(things, dx, dy):
    if isinstance(things[0][0], str):
        return [(t, (p[0] + dx, p[1] + dy)) for t, p in things]
    return [tuple((p[0] + dx, p[1] + dy) for p in s) for s in things]


def test_two_sheets_line_up_by_their_grid_and_their_walls():
    f = fit(GRID, WALLS, moved(GRID, 30.04, -7.03), moved(WALLS, 30, -7))                    # the numbers stand a little off
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011) and f.share > 0.95


def blocks(n, x):
    """Notes beside the plan in n blocks, and the same notes on the other sheet, each block laid out elsewhere."""
    one = [(f"note {j} {i}", (x + 8 * j + i % 3, 2.0 * i)) for j in range(n) for i in range(12)]
    return one, [(t, (p[0] + 5 + 9 * (k // 12), p[1] + 2 + 3 * (k // 12))) for k, (t, p) in enumerate(one)]


@pytest.mark.parametrize("walls", [WALLS, [((4 + i % 17, 0.3), (4 + i % 17, 8)) for i in range(60)] + WALLS + [((-400, 4), (8, 4))]])
def test_notes_beside_the_plan_do_not_pull_the_sheets_apart(walls):                         # nor when one wall was read far off the plan
    one, two = blocks(8, 60 if walls is WALLS else -120)
    f = fit(GRID + one, walls, moved(GRID, 30, -7) + two, moved(WALLS, 30, -7) + moved(walls[:60], 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


def test_labels_that_agree_on_a_wrong_shift_are_judged_by_the_walls():
    notes = [(f"note {i}", (6.0 + i % 3, 1.0 + i % 6)) for i in range(12)]
    f = fit(GRID + notes, WALLS, moved(GRID, 30, -7) + moved(notes, 5, 2), moved(WALLS, 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


def test_numbers_printed_all_over_say_nothing():
    dims = [(str(50 + n), (4 + 0.4 * ((i * 7 + n) % 40), 0.2 * ((i * 3 + n) % 40))) for n in range(12) for i in range(40)]
    f = fit(GRID + dims, WALLS, moved(GRID, 30, -7) + moved(dims, 12, 3), moved(WALLS, 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


@pytest.mark.parametrize("grid, walls, why", [
    (moved(GRID, 30, -7), moved([((4, 1), (20, 1)), ((9.1, 0.3), (9.1, 8)), ((4, 5), (20, 5))], 30, -7), "the walls are not there"),
    (moved([GRID[4], GRID[5]], 30, -7), moved(WALLS, 30, -7), "too few grid lines in common"),
    ([(t, (1.5 * p[0], 1.5 * p[1])) for t, p in GRID], [tuple((1.5 * p[0], 1.5 * p[1]) for p in s) for s in WALLS], "drawn at another scale"),
    ([], moved(WALLS, 30, -7), "no grid"),
    (moved(GRID, 30, -7), moved([WALLS[2], WALLS[3], WALLS[5]], 30, -7), "only the walls one way are there"),
    (moved(GRID, 30, -7) + moved(GRID, 38, -13), moved(WALLS, 30, -7) + moved(WALLS, 38, -13), "two places fit as well"),
])
def test_sheets_that_do_not_fit_carry_nothing(grid, walls, why):
    f = fit(GRID, WALLS, grid, walls)
    assert not f.ok and f.why, why


# ---- the page ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("turn", [0, 90])
def test_a_true_curve_on_a_page_is_a_swing_as_joined_lines_are(tmp_path, turn):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    pt = 72 / 25.4
    k = 0.05                                                                               # 1:50, so 1 mm of paper is 50 mm

    def at(x, y):
        return pymupdf.Point((20 + x / k) * pt, (100 - y / k) * pt)
    for a, b in GAP:
        page.draw_line(at(*a), at(*b))
    q = 0.5523 * 0.84                                                                      # a quarter circle as one curve
    page.draw_bezier(at(2.87, 0.1), at(2.87, 0.1 + q), at(2.03 + q, 0.94), at(2.03, 0.94))
    page.insert_text(at(2.3, 0.5), "D1", fontsize=6)
    page.set_rotation(turn)
    doc.save(tmp_path / "a.pdf")
    sheet = read_door_sheet(tmp_path / "a.pdf")
    [s] = swings(sheet.lines(50))
    assert s.radius == pytest.approx(0.84, abs=0.005)
    [d1] = tags_on(sheet.words, {"D1"})
    got = (d1.at[0] * k, -d1.at[1] * k)
    assert math.dist(got, s.hinge) == pytest.approx(0.6, abs=0.15)


def test_a_doorway_painted_over_a_solid_wall_is_a_break(tmp_path):
    """A wall is one dark bar; a room's colour is painted over the doorway, and another colour beside the wall, up to its face."""
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    pt = 72 / 25.4

    def bar(x0, y0, x1, y1, fill):
        page.draw_rect(pymupdf.Rect((20 + x0 / 0.05) * pt, (100 - y1 / 0.05) * pt, (20 + x1 / 0.05) * pt, (100 - y0 / 0.05) * pt), color=None, fill=fill)
    bar(0, 0, 6, 0.1, (0, 0, 0))
    bar(0, 0.1, 6, 2, (0.8, 0.9, 0.9))
    bar(2, 0, 2.9, 0.1, (1, 1, 1))
    doc.save(tmp_path / "a.pdf")
    wall = Host("W1", ((1, -5), (7, -5)), ((1, -4.9), (7, -4.9)))
    [c] = candidates([wall], [], read_door_sheet(tmp_path / "a.pdf").ink(50))
    assert (c.how, c.start, c.end) == ("break", pytest.approx(2.0, abs=0.05), pytest.approx(2.9, abs=0.05))


@pytest.mark.parametrize("fill, stroke, wide, seen", [
    ((0.9, 0.9, 0.9), None, 0.1, False),             # a thin pale strip: part of a painted area
    ((0.3, 0.3, 0.3), None, 9.0, False),             # a dark area
    ((0.3, 0.3, 0.3), (0.3, 0.3, 0.3), 9.0, False),  # its edge in its own colour
    ((0.3, 0.3, 0.3), (0, 0, 0), 9.0, True),         # an edge in another colour is a line
    ((0, 0, 0), None, 0.1, True),                    # a thin dark bar is a thick line
])
def test_the_sides_of_a_painted_area_can_be_left_out_and_a_line_elsewhere_never(tmp_path, fill, stroke, wide, seen):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    pt = 72 / 25.4
    page.draw_rect(pymupdf.Rect(20 * pt, 20 * pt, 60 * pt, (20 + wide) * pt), color=stroke, fill=fill, width=0.1)
    page.draw_line((20 * pt, 80 * pt), (60 * pt, 80 * pt))
    doc.save(tmp_path / "a.pdf")
    sheet = read_door_sheet(tmp_path / "a.pdf")

    def at_height(lines, lo, hi):
        return [s for s in lines if all(lo <= -y * 1000 / 50 <= hi for _, y in s)]
    for areas in (True, False):
        lines = sheet.lines(50, areas=areas)
        assert at_height(lines, 79, 81)
        assert bool(at_height(lines, 19, 30)) == (areas or seen)


def test_thin_dark_bars_are_lines_at_any_slant_and_when_many_are_painted_in_one_go(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    shape = page.new_shape()
    shape.draw_polyline([(100, 100), (200, 200), (199.8, 200.2), (99.8, 100.2), (100, 100)])
    shape.finish(color=None, fill=(0, 0, 0))
    shape.draw_rect(pymupdf.Rect(300, 100, 400, 100.3))
    shape.draw_rect(pymupdf.Rect(300, 160, 400, 160.3))
    shape.finish(color=None, fill=(0, 0, 0))
    shape.draw_polyline([(100, 300), (200, 400), (180, 420), (80, 320), (100, 300)])                # as slanted, and thick: painted
    shape.finish(color=None, fill=(0, 0, 0))
    shape.commit()
    doc.save(tmp_path / "a.pdf")
    left = {tuple(sorted(s)) for s in read_door_sheet(tmp_path / "a.pdf").lines(50, areas=False)}
    k = 25.4 / 72 / 1000 * 50
    low = [s for s in left if min(-y for _, y in s) > 290 * k]
    assert not low and sum(math.dist(*s) > 90 * k for s in left) == 6


def test_a_line_on_the_very_points_of_a_painted_side_goes_with_it_a_known_limit(tmp_path):
    """P433: keeping it changes the lines offered on known floors, so it waits for new readings. Doors read all lines and lose nothing."""
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    page.draw_rect(pymupdf.Rect(60, 60, 180, 100), color=None, fill=(0.9, 0.9, 0.9))
    page.draw_line((60, 60), (180, 60))
    doc.save(tmp_path / "a.pdf")
    sheet = read_door_sheet(tmp_path / "a.pdf")
    assert len(sheet.lines(50)) == 5 and sheet.lines(50, areas=False) == []


# ---- what is sure -------------------------------------------------------------------------------------------------

FITS = Size(0.800, 2.050, 0.890, 2.100, ())


def test_a_door_with_a_swing_a_break_a_tag_and_a_size_is_sure():
    assert doubts("single door", 1, True, "D1", rooms="agree", second_sheet=True, size=FITS) == ()
    assert doubts("single door", 1, True, "D1", rooms="cannot be read", size=FITS) == ()       # on its own sheet, a schedule with no rooms
    assert doubts("sliding door", 0, True, "D1", rooms="agree", size=FITS) == () and doubts("opening with no door", 0, True, None) == ()


@pytest.mark.parametrize("args, more, word", [
    (("cannot tell", 1, True, "D1"), {"rooms": "agree"}, "clearly"),
    (("single door", 1, False, "D1"), {"rooms": "agree"}, "drawn right through"),
    (("opening with no door", 0, False, None), {}, "drawn right through"),
    (("single door", 2, True, "D1"), {"rooms": "agree"}, "the curves show 2"),
    (("pair of doors", 1, True, "D1"), {"rooms": "agree"}, "the curves show 1"),
    (("single door", 0, True, None), {}, "no swing"),
    (("single door", 1, True, None), {}, "no size is printed"),
    (("single door", 1, True, None), {"no_tag": "tag D1 stands as near to another door"}, "another door"),
    (("single door", 1, True, "D1"), {"rooms": "disagree"}, "disagree"),
    (("single door", 1, True, "D1"), {"rooms": "cannot be read", "second_sheet": True}, "cannot be read"),
    (("single door", 1, True, "D1"), {"rooms": "agree", "size": Size(0.8, 2.0, None, None, ("two rows",))}, "two rows"),
])
def test_every_reason_a_door_is_not_sure(args, more, word):
    [d] = [d for d in doubts(*args, **more) if word in d]
    assert d


def test_a_doubted_size_is_assumed_and_a_sure_one_is_the_schedules():
    width, height, leaf = sizes(FITS, None, 0.9, "Q1", "Q2")
    assert (width.number, width.basis, height.number, leaf.width.number, leaf.width.basis) == (0.890, Basis.SCHEDULE, 2.100, 0.800, Basis.SCHEDULE)
    width, height, leaf = sizes(FITS, "Q9", 0.9, "Q1", "Q2")
    assert {(v.basis, v.question) for v in (width, height, leaf.width, leaf.height)} == {(Basis.ASSUMED, "Q9")}


def test_with_no_printed_size_the_width_is_the_drawn_one_and_no_leaf_is_made_up():
    width, height, leaf = sizes(None, "Q9", 0.9, "Q1", "Q2")
    assert (width.number, width.basis, height.number, height.question, leaf) == (0.9, Basis.SCALED, None, "Q1", None)


def test_a_leaf_alone_gives_the_holes_height_and_a_hole_alone_no_leaf():
    width, height, leaf = sizes(Size(0.800, 2.050, None, None, ()), None, 0.9, "Q1", "Q2")
    assert (width.basis, height.question, leaf.height.number) == (Basis.SCALED, "Q2", 2.050) and height.number == pytest.approx(2.100)
    width, height, leaf = sizes(Size(None, None, 0.890, None, ()), None, 0.9, "Q1", "Q2")
    assert (width.number, height.question, leaf) == (0.890, "Q1", None)


def test_a_door_beside_the_walls_end_is_moved_in_a_little_never_far():
    assert offset(6.0, 0.4, 0.9) == 0.0 and offset(6.0, 5.6, 0.9) == pytest.approx(5.1) and offset(6.0, 3.0, 0.9) == pytest.approx(2.55)
    assert offset(6.0, 0.1, 0.9) == pytest.approx(-0.35)


def test_the_leaves_a_size_covers():
    assert [kind_and_leaf(*x) for x in (("single door", 1), ("pair of doors", 2), ("cannot tell", 2), ("sliding door", 0), ("opening with no door", 0))] == [
        ("door", "single", 1), ("door", "pair", 2), ("door", "not said", 2), ("door", "sliding", 1), ("opening", "not said", 0)]


def test_a_table_ruled_with_thin_bars_has_one_rule_for_each(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    page.draw_rect(pymupdf.Rect(100, 100, 101, 300), color=None, fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(100, 100, 300, 101), color=None, fill=(0, 0, 0))
    doc.save(tmp_path / "a.pdf")
    rules = read_door_sheet(tmp_path / "a.pdf").rules
    assert sorted((round(a[0] - b[0]), round(abs(a[1] - b[1]))) for a, b in rules) == [(-71, 0), (0, 71)]


def test_every_page_of_a_schedule_file_is_read(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheets
    k, doc = 72 / 25.4, pymupdf.open()
    for words, rules in (table(HEADS, [["D1", "790", "30"]]), table(["D2", "740", "30"], [["D3", "690", "30"]], title="")):
        page = doc.new_page(width=600, height=400)
        for a, b in rules:
            page.draw_line([v * k for v in a], [v * k for v in b])
        for w, (x0, _, _, y1) in words:
            page.insert_text((x0 * k, y1 * k), w, fontsize=5)
    doc.save(tmp_path / "a.pdf")
    rows = read_pages((s.words, s.rules) for s in read_door_sheets(tmp_path / "a.pdf"))
    assert {m: r.leaves[0][0] for m, r in rows.items()} == {"D1": 0.79, "D2": 0.74, "D3": 0.69}


# ---- the same curves, sooner (W1.387) ----------------------------------------------------------------------------------------------------------

def test_the_look_up_by_place_finds_every_piece_on_a_circle():
    from bim.reader.job.doors import NEAR_M, ROUND_M, _by_place, _on_circle
    rnd = random.Random(387)
    for _ in range(60):
        c, r = (rnd.uniform(-3, 3), rnd.uniform(-3, 3)), rnd.uniform(0.35, 1.4)
        if rnd.random() < 0.3:
            c = (round(c[0] / NEAR_M) * NEAR_M, round(c[1] / NEAR_M) * NEAR_M)                 # on the squares' own corners
        def at(off, c=c, r=r):
            t = rnd.choice([rnd.uniform(0, math.tau), rnd.randrange(8) * math.pi / 4])
            return tuple((c[0] + (r + off) * math.cos(t + d), c[1] + (r + off) * math.sin(t + d)) for d in (0, 0.1))
        pieces = [at(rnd.choice([0, ROUND_M * 0.999, -ROUND_M * 0.999, ROUND_M * 1.001, rnd.uniform(-0.2, 0.2)])) for _ in range(200)]
        every = [s for s in pieces if all(abs(math.dist(p, c) - r) <= ROUND_M for p in s)]
        assert every and sorted(_on_circle(_by_place(pieces), c, r)) == sorted(every)


def test_a_dash_of_a_found_curve_is_still_no_second_one_where_the_curve_is_drawn_in_long_pieces():
    small = arc((2.03, 0.1), 0.36, 0, 180, 6)                                                 # each piece cuts well inside its circle
    assert len(swings(small)) == 1
    assert len(swings(small + arc((2.03, 0.1), 0.36, 0, 180, 6))) == len(swings(small))
