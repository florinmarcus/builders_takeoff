"""A wall with a line on one side and only its hatch on the other (W1.394). Each case is drawn here, in paper mm at 1:50, so 1 mm is 50 mm of building."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import geometry as g
from bim.reader.job.faces import faces
from bim.reader.job.hatched import STROKES, hatched

LONG, SKIN, EDGE = 60.0, 0.5, 2.7                      # a wall 3 m long: its lining 25 mm, then hatch to 135 mm from the room's face


def across(y, x0=0.0, x1=LONG):
    return (x0, y), (x1, y)


def strokes(y0, y1, x0=0.0, x1=LONG, step=1.8, ways=(1, -1)):
    """A hatch at 45 degrees between two lines nobody drew: each stroke runs from the one to the other."""
    d, out = y1 - y0, []
    for w in ways:
        x = x0 if w > 0 else x0 + d
        while max(x, x + w * d) <= x1:
            out.append(((x, y0), (x + w * d, y1)))
            x += step
    return out


LINING = [across(0.0), across(SKIN)]
WALL = [*LINING, *strokes(SKIN, EDGE)]
TRACE = across(0.05), across(2.6)


def ys(got):
    return [sorted({round(p[1], 6) for p in f}) for f in got.faces]


@pytest.mark.parametrize("ways", [(1,), (1, -1)])
def test_a_face_with_no_line_is_measured_where_its_hatch_stops(ways):
    drawn = [*LINING, *strokes(SKIN, EDGE, ways=ways)]
    assert faces(*TRACE, drawn, 50) == []                                # two lines give nothing
    got = hatched(*TRACE, drawn, 50)
    assert ys(got) == [[0.0], [EDGE]] and got.edge == 1
    assert ys(hatched(*reversed(TRACE), drawn, 50)) == [[EDGE], [0.0]]


@pytest.mark.parametrize("trace", [(across(0.0), across(SKIN)), (across(SKIN), across(0.0))])
def test_a_traced_lining_with_a_hatch_beside_it_is_the_whole_wall(trace):
    got = hatched(*trace, WALL, 50)
    assert sorted(ys(got)) == [[0.0], [EDGE]]


def test_a_wall_at_a_slant_is_measured_the_same():
    c, s = math.cos(0.6), math.sin(0.6)

    def turned(line):
        return tuple((x * c - y * s, x * s + y * c) for x, y in line)
    a, b = hatched(*map(turned, TRACE), [turned(x) for x in WALL], 50).faces
    for got, want in ((a, turned(across(0.0))), (b, turned(across(EDGE)))):
        assert max(math.dist(p, q) for p, q in zip(got, want, strict=True)) < 0.2 and g.angle_between_deg(got, want) < 1e-6
    assert g.distance_to_line(b[0], a) == pytest.approx(EDGE, abs=1e-6)


def test_a_lining_with_nothing_beside_it_or_hatch_on_both_sides_is_no_wall():
    assert hatched(across(0.0), across(SKIN), LINING, 50) is None
    assert hatched(across(0.0), across(SKIN), [*WALL, *strokes(-2.2, 0.0)], 50) is None


@pytest.mark.parametrize("trace", [TRACE, (across(0.0), across(SKIN))])
def test_a_hatch_between_two_drawn_faces_changes_nothing(trace):
    """Brick: a line is drawn at the hatch's edge. Two lines give the wall, or nothing does, as before."""
    assert hatched(*trace, [*WALL, across(EDGE)], 50) is None


def tiles(y0, y1):
    """A floor or a roof slope: a wide field of hatch, cut by the box it fills, so the strokes stop at all depths."""
    out = []
    for i in range(-30, 40):
        x = i * 1.8
        out.append(((x, y0), (x + y1 - y0, y1)))
        for y in (y0 + 5, y0 + 11):                                       # some are cut by furniture
            out.append(((x + 0.9, y0), (x + 0.9 + y - y0, y)))
    return out


@pytest.mark.parametrize("deep", [25.0, 60.0])
def test_a_floors_or_a_roofs_hatch_that_stops_at_a_walls_face_is_no_wall(deep):
    drawn = [*LINING, *tiles(SKIN, SKIN + deep)]
    assert hatched(across(0.0), across(SKIN), drawn, 50) is None
    assert hatched(*TRACE, drawn, 50) is None


def test_a_hatched_bath_or_unit_beside_a_wall_is_no_wall():
    """Its outline is drawn, all of it."""
    box = [across(0.6, 10, 44), across(14.6, 10, 44), ((10, 0.6), (10, 14.6)), ((44, 0.6), (44, 14.6))]
    assert hatched(across(0.0), across(SKIN), [*LINING, *box, *strokes(0.6, 14.6, 10, 44)], 50) is None


def test_a_door_cuts_the_hatch_and_a_wall_that_is_mostly_door_is_not_measured():
    def cut(x0, x1):
        return [*LINING, *strokes(SKIN, EDGE, 0, x0), *strokes(SKIN, EDGE, x1, LONG)]
    assert ys(hatched(*TRACE, cut(20, 37), 50)) == [[0.0], [EDGE]]
    assert hatched(*TRACE, cut(12, 48), 50) is None


def test_a_few_strokes_or_strokes_every_way_are_no_hatch():
    few = strokes(SKIN, EDGE, ways=(1,))[:STROKES - 1]
    assert hatched(across(0.0, 0, 14), across(2.7, 0, 14), [*LINING, *few], 50) is None
    fan = [((x, SKIN), (x + 0.4 + 0.12 * i, EDGE)) for i, x in enumerate(range(0, 56, 2))]
    assert hatched(*TRACE, [*LINING, *fan], 50) is None


def test_a_ragged_edge_is_no_face():
    ragged = [(a, (b[0], b[1] + (i % 5) * 0.4)) for i, (a, b) in enumerate(strokes(SKIN, EDGE))]
    assert hatched(*TRACE, [*LINING, *ragged], 50) is None


def zigzag(n, x0=0.0):
    """One line up, the next down, end to end: the ends at the edge come in pairs."""
    d = EDGE - SKIN
    return [((x0 + i * d, SKIN), (x0 + (i + 1) * d, EDGE)) if i % 2 == 0 else ((x0 + i * d, EDGE), (x0 + (i + 1) * d, SKIN)) for i in range(n)]


def crossed(n):
    """Two directions whose strokes end on the same points of the edge, two by two."""
    d = EDGE - SKIN
    return [s for x in (d * (i + 1) for i in range(n)) for s in (((x - d, SKIN), (x, EDGE)), ((x + d, SKIN), (x, EDGE)))]


@pytest.mark.parametrize("hatch", [zigzag(26), zigzag(25), zigzag(27), crossed(25), crossed(24)], ids=["even zigzag", "odd zigzag", "odd zigzag, longer", "crosshatch", "even crosshatch"])
def test_strokes_that_meet_at_the_edge_are_a_hatch_too(hatch):
    """W1.394: two ends on one point are one place along the wall, so the usual step is that between places."""
    got = hatched(*TRACE, [*LINING, *hatch], 50)
    assert ys(got) == [[0.0], [EDGE]] and got.edge == 1


def test_strokes_that_all_meet_at_one_point_are_no_hatch():
    d = EDGE - SKIN
    fan = [((30.0 + d * way * (1 + k / 200), SKIN), (30.0, EDGE)) for way in (1, -1) for k in range(STROKES)]
    assert hatched(*TRACE, [*LINING, *fan], 50) is None


def test_a_zigzag_along_less_than_half_of_the_wall_is_no_face():
    assert hatched(*TRACE, [*LINING, *zigzag(12)], 50) is None
