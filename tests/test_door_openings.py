"""An opening between two jambs, whatever its door looks like (W1.328). Every case is a wall drawn here in metres; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "An opening between two jambs"."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import geometry as g
from bim.reader.job.door_openings import with_openings
from bim.reader.job.doors import FACE_M, Host, candidates, swings
from tests.test_inside_doors import GAP, LEAF, SWING, W, arc, level

THROUGH = [((0, 0), (6, 0)), ((0, 0.1), (6, 0.1))]                                      # both faces drawn from end to end
JAMBS = [((2.0, 0), (2.0, 0.1)), ((2.9, 0), (2.9, 0.1))]
HATCH = [((x / 20, 0), (x / 20 + 0.1, 0.1)) for x in [*range(38), *range(58, 118)]]    # the wall is filled, but for the opening


def places(drawn, walls=(W,), inside=None):
    def ink(p):
        return any(g.distance_to_segment(p, s) <= FACE_M for s in drawn)
    found = swings(drawn)
    return with_openings(walls, {w.id for w in walls} if inside is None else inside, candidates(walls, found, ink), found, drawn, ink)


def found(drawn, **kw):
    return [(c.how, round(c.start, 1), round(c.end, 1)) for c in places(drawn, **kw)]


def bar(x0, x1, y0, y1):
    return [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]


def leaf(deg, long=0.84, at=(2.03, 0.1)):
    a = math.radians(deg)
    return [(at, (at[0] + long * math.cos(a), at[1] + long * math.sin(a)))]


HERE = [("opening", 2.0, 2.9)]
# a pocket's jamb is open where the panel runs through
SLOT = [((2.0, 0), (2.0, 0.03)), ((2.0, 0.07), (2.0, 0.1)), ((2.9, 0), (2.9, 0.1))]
DOORS = {
    "a swing of 30 degrees over a face drawn through": THROUGH + JAMBS + leaf(30) + arc((2.03, 0.1), 0.84, 0, 30, 6),
    "a swing of 45 degrees over a face drawn through": THROUGH + JAMBS + leaf(45) + arc((2.03, 0.1), 0.84, 0, 45, 6),
    "a leaf with no curve": THROUGH + JAMBS + leaf(90),
    "a leaf drawn as a thin bar": THROUGH + JAMBS + bar(2.0, 2.04, 0.1, 0.95),
    "a panel shut in its frame": level(0, 0.1, (0, 2), (2.9, 6)) + bar(2.0, 2.9, 0.03, 0.07) + [((2.0, 0), (2.9, 0))],
    "a pocket door": THROUGH + SLOT + bar(1.2, 2.1, 0.035, 0.065),
    "a sliding pair in the wall": THROUGH + [((x, y), (x, z)) for x in (2.0, 2.9) for y, z in ((0, 0.03), (0.07, 0.1))]
    + bar(1.4, 2.08, 0.035, 0.065) + bar(2.82, 3.5, 0.035, 0.065),
    "a panel slid along the wall, one face drawn on": level(0, 0.1, (0, 2), (2.9, 6)) + [((2.0, 0), (2.9, 0))] + bar(1.1, 2.1, 0.13, 0.17),
    "a threshold along both faces of a wall drawn filled": THROUGH + JAMBS + HATCH,
    "walls that meet it on both sides, in line with the jambs": THROUGH + JAMBS + leaf(90)
    + [((x, y), (x, z)) for x in (2.0, 2.9) for y, z in ((0.1, 3), (-3, 0))],
    "a jamb in two lines 30 mm apart, as a rebate is": THROUGH + [((2.0, 0), (2.0, 0.05)), ((2.03, 0.05), (2.03, 0.1)), JAMBS[1]] + leaf(90),
    "jambs a little off square": THROUGH + [((x, 0), (x + 0.01, 0.1)) for x in (2.0, 2.9)] + leaf(90),
}


@pytest.mark.parametrize("drawn", DOORS.values(), ids=DOORS)
def test_an_opening_is_offered_however_its_door_is_drawn(drawn):
    assert found(drawn) == HERE


@pytest.mark.parametrize("drawn", [
    THROUGH + [((0.9, 0), (0.9, 0.1))] + leaf(90, at=(0.87, 0.1)),
    THROUGH + [((5.1, 0), (5.1, 0.1))] + leaf(90, at=(5.13, 0.1)),
], ids=["the start", "the end"])
def test_the_walls_own_end_is_a_jamb(drawn):
    """The one jamb drawn stands 0.9 m from an end of the wall: a door in the corner of a room."""
    lo = 0.0 if drawn[2][0][0] < 3 else 5.1
    assert found(drawn) == [("opening", lo, round(lo + 0.9, 1))]


NO_DOOR = {
    "a wall between two studs": THROUGH + JAMBS,
    "a radiator on the wall": THROUGH + bar(2.0, 2.9, 0.12, 0.2),
    "a radiator between two studs": THROUGH + JAMBS + bar(2.0, 2.9, 0.12, 0.2),
    "a cupboard's front away from the wall": THROUGH + JAMBS + [((2.0, 0.1), (2.0, 0.9)), ((2.9, 0.1), (2.9, 0.9)), ((2.0, 0.9), (2.9, 0.9))],
    "the edge of a hatch": THROUGH + JAMBS + [((x / 20, 0), (x / 20 + 0.1, 0.1)) for x in range(118)],
    "a pipe box in a corner": THROUGH + [((2.0, 0.1), (2.0, 0.35)), ((2.0, 0.35), (2.4, 0.35)), ((2.4, 0.35), (2.4, 0.1))],
    "two walls that meet it": THROUGH + JAMBS + [((x, 0.1), (x, 3)) for x in (1.9, 2.0, 2.9, 3.0)],
    "the lines of the wall's layers": THROUGH + JAMBS + [((0, 0.03), (6, 0.03)), ((0, 0.07), (6, 0.07))],
    "a grid line and a dimension's beside it": THROUGH + [((x, -0.06), (x, 0.16)) for x in (2.0, 2.9)] + leaf(90),
    "a grid line in dashes": THROUGH + [((x, y), (x, z)) for x in (2.0, 2.9) for y, z in ((-0.12, -0.045), (-0.04, 0.04), (0.045, 0.12))] + leaf(90),
    "a label's ground laid over the wall": THROUGH + bar(2.0, 2.9, -0.02, 0.12) + [((2.0, -0.02), (2.9, 0.12))] + leaf(90),
    "a grid line with a dash across the wall": THROUGH + [((x, y), (x, z)) for x in (2.0, 2.9) for y, z in ((-0.2, -0.05), (-0.02, 0.12), (0.15, 0.3))] + leaf(90),
    "lines that lean": THROUGH + [((x, 0), (x + 0.05, 0.1)) for x in (2.0, 2.9)] + leaf(90),
    "a gap wider than two doors": level(0, 0.1, (0, 1.4), (4.6, 6)) + [((x, 0), (x, 0.1)) for x in (1.4, 4.6)],
    "a jamb open over more than 0.7 of the wall": THROUGH + [((x, y), (x, z)) for x in (2.0, 2.9) for y, z in ((0, 0.012), (0.088, 0.1))] + leaf(90),
    "a shelf beside the wall, past a stud": THROUGH + JAMBS + bar(1.2, 2.1, 0.12, 0.16),
    "a line off the wall from the middle of the stretch": THROUGH + JAMBS + leaf(90, at=(2.45, 0.1)),
    "a jamb too near and one too far": THROUGH + [((x, 0), (x, 0.1)) for x in (2.0, 2.4, 5.6)] + leaf(90),
}


@pytest.mark.parametrize("drawn", NO_DOOR.values(), ids=NO_DOOR)
def test_what_is_no_opening_gets_no_place(drawn):
    assert found(drawn) == []


def test_a_short_wall_as_long_as_the_opening_is_no_leaf():
    side = Host("W2", ((2.0, 0.1), (2.0, 0.95)), ((2.1, 0.1), (2.1, 0.95)))
    drawn = THROUGH + JAMBS + bar(2.0, 2.1, 0.1, 0.95)
    assert found(drawn, walls=(W, side), inside={"W1"}) == []


def test_the_pocket_is_no_second_opening():
    drawn = THROUGH + SLOT + [((1.1, 0), (1.1, 0.1))] + bar(1.2, 2.1, 0.035, 0.065)
    assert found(drawn) == HERE


def test_a_frame_that_stands_proud_of_the_wall_is_a_jamb():
    drawn = THROUGH + [((2.0, -0.02), (2.0, 0.12)), ((2.9, -0.02), (2.9, 0.12))] + leaf(90)
    assert found(drawn) == HERE


def test_a_place_that_is_found_already_is_the_same_place():
    drawn = GAP + SWING + LEAF
    assert places(drawn) == candidates([W], swings(drawn), lambda p: any(g.distance_to_segment(p, s) <= FACE_M for s in drawn))


def test_a_break_as_wide_as_the_opening_stays_a_break():
    drawn = level(0, 0.1, (0, 2), (2.9, 6)) + JAMBS
    assert found(drawn) == [("break", 2.0, 2.9)]


THICK = Host("W1", ((0, 0), (6, 0)), ((0, 0.3), (6, 0.3)))


def test_a_bar_in_a_thick_wall_is_a_panel_only_when_it_is_thin():
    drawn = [((0, y), (6, y)) for y in (0, 0.3)] + [((x, 0), (x, 0.3)) for x in (2.0, 2.9)]
    assert found(drawn + bar(1.2, 2.1, 0.13, 0.17), walls=(THICK,)) == HERE
    assert found(drawn + bar(1.2, 2.1, 0.1, 0.2), walls=(THICK,)) == []


def test_a_slot_over_80_mm_is_no_jamb_in_a_thick_wall_either():
    def slotted(wide):
        return [((0, y), (6, y)) for y in (0, 0.3)] + leaf(90, at=(2.03, 0.3)) + [
            ((x, y), (x, z)) for x in (2.0, 2.9) for y, z in ((0, 0.1), (0.1 + wide, 0.3))]
    assert found(slotted(0.07), walls=(THICK,)) == HERE
    assert found(slotted(0.1), walls=(THICK,)) == []


def test_a_swing_in_a_much_wider_opening_stays_a_swing():
    """Only a break gives way; a leaf that is seen does not."""
    drawn = level(0, 0.1, (0, 2), (3.8, 6)) + [((x, 0), (x, 0.1)) for x in (2.0, 3.8)] + arc((2.0, 0.1), 0.7, 0, 90) + leaf(90, 0.7, at=(2.0, 0.1))
    assert [c.how for c in places(drawn)] == ["swing"]


def test_two_breaks_in_one_opening_give_way_to_it():
    """A line down the middle of a wide opening, as an arrow's or a grid's, parts it in two."""
    drawn = level(0, 0.1, (0, 1.6), (4.4, 6)) + [((2.95, 0), (3.05, 0)), ((2.95, 0.1), (3.05, 0.1))]
    assert found(drawn) == [("opening", 1.6, 4.4)]


def test_an_outside_wall_is_left_alone():
    assert found(DOORS["a pocket door"], inside=set()) == []


def test_the_leaf_of_a_swing_found_beside_it_is_no_sign():
    drawn = THROUGH + JAMBS + arc((2.0, 0.12), 0.84, 90, 180) + leaf(90, at=(2.0, 0.12))
    assert [(c.how, round(c.start, 1), round(c.end, 1)) for c in places(drawn)] == [("swing", 1.2, 2.0)]


def reverse(lines):
    return [(q, p) for p, q in lines]


def nudged(lines):
    """Drawn again a hair beside itself, as a file with two layers does."""
    return [((p[0] + 0.001, p[1] + 0.001), (q[0] + 0.001, q[1] + 0.001)) for p, q in lines]


AGAIN = {"the same way": list, "the other way": reverse, "the same way, a hair beside": nudged, "the other way, a hair beside": lambda x: nudged(reverse(x))}


@pytest.mark.parametrize("again", AGAIN.values(), ids=AGAIN)
@pytest.mark.parametrize("name", [*DOORS, *NO_DOOR])
def test_every_line_drawn_twice_changes_nothing(name, again):
    """A PDF may draw a line twice, and the second time from its other end."""
    drawn = {**DOORS, **NO_DOOR}[name]
    assert found(drawn + again(drawn)) == (HERE if name in DOORS else [])


def test_a_leaf_drawn_again_in_pieces_is_one_leaf():
    (hinge, tip), = leaf(90)
    middle = g.midpoint(hinge, tip)
    assert found(THROUGH + JAMBS + leaf(90) + [(tip, middle), (middle, hinge)]) == HERE


def test_a_line_that_runs_on_past_the_leaf_is_another_line():
    """It lies along the leaf but not on it: the line of something larger."""
    (hinge, tip), = leaf(90)
    assert found(THROUGH + JAMBS + leaf(90) + [(tip, (tip[0], tip[1] + 1.5))]) == []
