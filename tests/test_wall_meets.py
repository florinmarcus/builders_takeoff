"""Walls that end at one point, each face run to its neighbour's (W1.367). Made-up walls in metres."""
from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bim.bimmodel import geometry as g
from bim.reader.job.meets import meeting, slanted

REACH = 0.1


def body(p, q, t):
    """A wall from p to q, its faces t / 2 to each side of that line, cut square."""
    n = math.dist(p, q)
    x, y = -(q[1] - p[1]) / n * t / 2, (q[0] - p[0]) / n * t / 2
    return ((p[0] + x, p[1] + y), (q[0] + x, q[1] + y)), ((p[0] - x, p[1] - y), (q[0] - x, q[1] - y))


def short(p, q, t, by):
    """The same, `by` short of q."""
    n = math.dist(p, q)
    return body(p, (q[0] - (q[0] - p[0]) / n * by, q[1] - (q[1] - p[1]) / n * by), t)


def bay(deg, t=0.3, front=2.0, side=0.8):
    """A bay window's three walls, their middle lines end to end, the two sides turned `deg` off the front."""
    dx, dy = side * math.cos(math.radians(deg)), side * math.sin(math.radians(deg))
    pts = [(-dx, -dy), (0, 0), (front, 0), (front + dx, -dy)]
    return {f"T{i}": body(p, q, t) for i, (p, q) in enumerate(pairwise(pts), 1)}


def corners(wall, near):
    return sorted(tuple(round(v, 6) for v in min(f, key=lambda p: math.dist(p, near))) for f in wall)


def same(a, b):
    return all(math.dist(p, q) < 1e-6 for p, q in zip(a, b, strict=True))


def on_their_lines(was, now):
    return all(g.distance_to_line(p, f) < 1e-9 for i in was for f, h in zip(was[i], now[i], strict=True) for p in h)


@pytest.mark.parametrize("deg", [45, 30])
def test_a_bays_front_and_its_two_sides_share_both_corners_at_each_turn(deg):
    walls = bay(deg)
    now = slanted(walls, REACH)
    half = 0.15 * math.tan(math.radians(deg / 2))
    for one, two, at, out in (("T1", "T2", (0, 0), -1), ("T2", "T3", (2, 0), 1)):
        assert same(corners(now[one], at), corners(now[two], at))
        assert same(corners(now[two], at), sorted([(at[0] + out * half, 0.15), (at[0] - out * half, -0.15)]))
    assert on_their_lines(walls, now)


def y(third=(-2, 0), by=0.0, t=0.1):
    """Three walls whose middle lines meet at (0, 0): two at 45 degrees to the right, one from the left, `by` short of it."""
    return {"T1": body((0, 0), (1, 1), t), "T2": body((0, 0), (1, -1), t), "T3": short(third, (0, 0), t, by)}


@pytest.mark.parametrize("by", [0.0, 0.03])
def test_three_walls_at_a_y_meet_with_no_gap(by):
    walls = y(by=by)
    now = slanted(walls, REACH)
    a, b, c = (corners(now[i], (0, 0)) for i in ("T1", "T2", "T3"))
    shared = [[p for p in m if any(math.dist(p, q) < 1e-6 for q in n)] for m, n in ((a, b), (b, c), (c, a))]
    assert [len(s) for s in shared] == [1, 1, 1] and len({p for s in shared for p in s}) == 3    # one corner for each two neighbours
    assert on_their_lines(walls, now)


def test_which_face_is_called_a_and_which_way_a_wall_runs_says_nothing():
    walls = y()
    want = {i: corners(w, (0, 0)) for i, w in slanted(walls, REACH).items()}
    turned = {"T3": walls["T3"][::-1], "T2": tuple(f[::-1] for f in walls["T2"]), "T1": walls["T1"]}
    assert all(same(corners(w, (0, 0)), want[i]) for i, w in slanted(turned, REACH).items())


HOUSE = {"T1": (((0, 0), (5.15, 0)), ((0, 0.3), (4.85, 0.3))), "T2": (((5.15, 0), (5.15, 4)), ((4.85, 0.3), (4.85, 4)))}      # a corner already met

NEAR_MISSES = {
    "a slanted garden wall that starts at the house's corner": HOUSE | {"T3": body((5.2, -0.05), (7, -1.85), 0.1)},
    "a slanted wall that stops free of the next": {"T1": body((0, 0), (1, 1), 0.1), "T2": body((-2, 0), (-0.3, 0), 0.1)},
    "two walls a door apart, one slanted": {"T1": body((0, 0), (2, 0), 0.1), "T2": body((2.64, 0.64), (4, 2), 0.1)},
    "a corner that would need more than the reach": {"T1": body((0, 0), (2, 0), 0.3), "T2": body((2.05, 0.12), (3, 2.2), 0.3)},
    "two walls square to each other": {"T1": body((0, 0), (2, 0), 0.1), "T2": body((2, 0), (2, 3), 0.1)},
    "a slanted wall against the side of a long one": {"T1": body((0, 0), (5, 0), 0.1), "T2": body((2.5, 0.05), (4, 1.55), 0.1)},
}


@pytest.mark.parametrize("case", NEAR_MISSES)
def test_walls_that_do_not_meet_are_left_as_they_were(case):
    assert slanted(NEAR_MISSES[case], REACH) == NEAR_MISSES[case]


def test_a_short_wall_with_both_ends_at_turns_is_met_at_both():
    now = slanted(bay(45, t=0.1, front=0.25), REACH)
    assert same(corners(now["T1"], (0, 0)), corners(now["T2"], (0, 0))) and same(corners(now["T2"], (0.25, 0)), corners(now["T3"], (0.25, 0)))


def test_an_end_cut_back_meets_from_where_it_was_said_to_end_and_one_that_meets_nothing_stays_cut():
    said = y() | {"T4": body((5, 0), (7, 1), 0.1)}
    cut = said | {"T3": (said["T3"][0], (said["T3"][1][0], (-0.4, said["T3"][1][1][1]))), "T4": body((5, 0), (6, 0.5), 0.1)}      # one face cut 0.4 m short
    now = slanted(cut, REACH, said)
    assert same(corners(now["T3"], (0, 0)), corners(slanted(y(), REACH)["T3"], (0, 0))) and now["T4"] == cut["T4"]


IN_LINE = {
    "both run the same way from one level, 2 m apart": (body((0, 0), (0, 2), 0.1), body((2, 0), (2, 1), 0.1)),
    "one lies over the other": (body((0, 0), (0, 2), 0.1), body((0.01, 0), (0.01, 1), 0.1)),
    "end to end, but 2 m aside": (body((0, 0), (0, 2), 0.1), body((2, 0), (2, -1), 0.1)),
}


@pytest.mark.parametrize("case", IN_LINE)
def test_two_walls_along_each_other_are_not_one_going_on_from_the_other(case):
    one, two = IN_LINE[case]
    assert meeting([(one, 0), (two, 0)], REACH) is None


def test_a_wall_that_goes_on_from_another_takes_its_corners():
    one, two = body((0, 0), (0, 2), 0.1), body((0, -0.05), (0, -1), 0.1)
    far, (mine, its) = meeting([(one, 0), (two, 0)], REACH)
    assert far == pytest.approx(0.05) and same(sorted(mine), sorted(its)) and same(mine, (one[0][0], one[1][0]))
