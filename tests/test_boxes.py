"""The one finder of boxes, crossed or plain, whole or dashed (W1.420; architecture/design/stair-holes.md). Every sheet is drawn here, sizes invented, in metres; dashes and
breaks are given in mm on paper with the scale beside them."""
from __future__ import annotations

import math

import pytest

pytest.importorskip("numpy")

from bim.bimmodel import geometry as g  # noqa: E402
from bim.reader.job.boxes import DASHED, WHOLE, boxes  # noqa: E402
from bim.reader.job.second_space import crosses  # noqa: E402

BOX = (2.0, 1.0, 3.4, 2.1)                 # 1.4 x 1.1 m


def dashes(a, b, on=0.1, off=0.05, gap=None):
    """The line in dashes from a on. `gap`: from where to where, in metres along it, nothing is drawn."""
    n, out, t = math.dist(a, b), [], 0.0

    def at(x):
        return a[0] + (b[0] - a[0]) * x / n, a[1] + (b[1] - a[1]) * x / n
    while t < n - 1e-9:
        for p, q in ([(t, min(t + on, n))] if gap is None else [(t, min(t + on, n, gap[0])), (max(t, gap[1]), min(t + on, n))]):
            if q - p > 1e-6:
                out.append((at(p), at(q)))
        t += on + off
    return out


def whole(a, b, gap=None):
    return dashes(a, b, on=99, off=1, gap=gap)


def ring(x0, y0, x1, y1, draw=whole):
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [s for k in range(4) for s in draw(c[k], c[(k + 1) % 4])]


def cross(x0, y0, x1, y1, draw=whole, tag=0.0):
    """Both diagonals; `tag`: so wide a break at the middle."""
    out = []
    for a, b in (((x0, y0), (x1, y1)), ((x0, y1), (x1, y0))):
        n = math.dist(a, b) / 2
        out += draw(a, b, gap=(n - tag / 2, n + tag / 2) if tag else None)
    return out


def turned(lines, by):
    c, s = math.cos(math.radians(by)), math.sin(math.radians(by))
    return [tuple((x * c - y * s, x * s + y * c) for x, y in line) for line in lines]


def found(lines, least=0.3):
    return [(round(b.area, 2), b.sides, b.cross) for b in boxes(lines, least, 100)]


def near(b, want, by=0.03):
    corners = [(want[i], want[j]) for i, j in ((0, 1), (2, 1), (2, 3), (0, 3))]
    return all(min(math.dist(p, q) for q in b.corners) <= by for p in corners)


@pytest.mark.parametrize("by", [0, 90, 31])
@pytest.mark.parametrize(("sides", "diagonals", "said"), [
    (whole, whole, (1.54, WHOLE, WHOLE)), (dashes, dashes, (1.54, DASHED, DASHED)), (whole, dashes, (1.54, WHOLE, DASHED)), (dashes, whole, (1.54, DASHED, WHOLE))])
def test_a_crossed_box_whole_or_dashed_at_any_turn(by, sides, diagonals, said):
    lines = turned(ring(*BOX, draw=sides) + cross(*BOX, draw=diagonals), by)
    (b,) = boxes(lines, 0.3, 100)
    assert (b.sides, b.cross) == said[1:]
    assert abs(b.area - said[0]) <= 0.05
    for p in turned([((BOX[0], BOX[1]), (BOX[2], BOX[3]))], by)[0]:
        assert min(math.dist(p, q) for q in b.corners) <= 0.03


@pytest.mark.parametrize("scale", [50, 100])
@pytest.mark.parametrize("draw", [whole, dashes])
def test_a_tag_on_the_middle_breaks_both_diagonals(scale, draw):
    """1 mm dashes, 0.5 mm apart, and 3 mm of nothing where the tag's circle stands."""
    def on_paper(a, b, gap=None):
        return draw(a, b, gap=gap) if draw is whole else dashes(a, b, scale / 1000, scale / 2000, gap)
    (b,) = boxes(ring(*BOX, draw=on_paper) + cross(*BOX, draw=on_paper, tag=3 * scale / 1000), 0.3, 100)
    assert near(b, BOX) and b.cross == (WHOLE if draw is whole else DASHED)


def test_an_oblong_box_whose_diagonals_do_not_cross_square():
    (b,) = boxes(ring(0, 0, 3.0, 0.6, dashes) + cross(0, 0, 3.0, 0.6, dashes), 0.3, 100)
    assert near(b, (0, 0, 3.0, 0.6)) and b.cross == DASHED


def test_every_box_of_a_room_is_found_from_the_lowest_left():
    three = [(x, 1.0, x + 0.9, 2.2) for x in (1.0, 2.6, 4.2)]
    got = boxes([s for t in three for s in ring(*t, draw=dashes) + cross(*t, draw=dashes)] + ring(0, 0, 6, 4), 0.3, 100)
    assert [b.cross for b in got] == [None, DASHED, DASHED, DASHED]
    assert all(near(b, t) for b, t in zip(got[1:], three, strict=True))


def test_boxes_side_by_side_that_share_a_line_are_each_one():
    lines = [s for x in (0, 1) for y in (0, 1) for s in ring(x, y, x + 1, y + 1) + cross(x, y, x + 1, y + 1)]
    got = [b for b in boxes(lines, 0.3, 100) if b.cross and b.area < 1.1]
    assert [min(b.corners) for b in got] == [(0, 0), (1, 0), (0, 1), (1, 1)]


def test_a_box_whose_sides_are_longer_lines_of_the_plan():
    """Two sides are the faces of walls that run on."""
    lines = [((0, 1.0), (6, 1.0)), ((0, 2.1), (6, 2.1)), ((2.0, 1.0), (2.0, 2.1)), ((3.4, 1.0), (3.4, 2.1)), *cross(*BOX, draw=dashes)]
    assert [near(b, BOX) for b in boxes(lines, 0.3, 100) if b.cross] == [True]


def test_the_least_size_is_the_askers():
    small = ring(0, 0, 0.6, 0.6) + cross(0, 0, 0.6, 0.6)
    assert found(small, 0.3) == [(0.36, WHOLE, WHOLE)]
    assert found(small, 1.0) == []


def test_a_plain_box():
    assert found(ring(*BOX)) == [(1.54, WHOLE, None)]
    (b,) = boxes(ring(*BOX, draw=dashes), 0.3, 100)
    assert near(b, BOX) and (b.sides, b.cross) == (DASHED, None)


def test_two_whole_lines_that_cross_and_no_side_drawn_are_a_box_as_for_a_void():
    assert found(cross(*BOX)) == [(1.54, None, WHOLE)]


@pytest.mark.parametrize(("lines", "why"), [
    (cross(*BOX, draw=dashes), "a dashed cross with no side drawn: any two dashed lines"),
    (ring(*BOX, draw=dashes)[8:] + cross(*BOX, draw=dashes), "one side is not drawn"),
    ([((k * 0.1, 0.0), (k * 0.1 + 2.0, 2.0)) for k in range(12)], "slanted hatching"),
    ([((0, 0), (3, 0)), ((3, 0), (3, 2)), ((3, 2), (0, 2))], "three sides"),
    ([((0, 0), (3, 0)), ((3, 0), (4, 2)), ((4, 2), (1, 2)), ((1, 2), (0, 0))], "not square"),
    ([((0, 0), (4, 0)), ((2, -2), (2, 2))], "two lines of a grid that cross, and no more", ),
])
def test_what_is_no_crossed_box_and_no_plain_one(lines, why):
    assert [b for b in boxes(lines, 0.3, 100) if b.sides] == [], why


def test_slanted_hatching_both_ways_in_a_room_is_no_crossed_box():
    """Lines at 45 degrees, 0.3 m apart, both ways: they cross everywhere, and nothing is drawn round a crossing."""
    lines = ring(0, 0, 5, 4)
    for k in range(-13, 17):
        for a, b in (((k * 0.3, 0), (k * 0.3 + 4, 4)), ((k * 0.3 + 4, 0), (k * 0.3, 4))):
            lines.append((a, b))
    assert [b for b in boxes(lines, 0.3, 100) if b.cross and b.sides] == []


def test_the_whole_crosses_are_the_ones_the_voids_step_takes():
    lines = ring(*BOX) + cross(*BOX) + cross(5, 1, 8, 2)
    assert len(crosses(lines)) == 2 == len([b for b in boxes(lines, 1.0, 100) if b.cross == WHOLE])


def test_nothing_drawn_gives_nothing():
    assert boxes([], 0.3, 100) == []


def test_the_corners_run_round_the_box():
    for lines in (ring(*BOX) + cross(*BOX), ring(*BOX), cross(*BOX)):
        (b,) = boxes(lines, 0.3, 100)
        assert abs(g.shoelace_area(list(b.corners)) - 1.54) < 0.01


def test_a_small_mark_at_the_middle_is_no_cross():
    """A plus or an x of 0.4 m in a box of 1.4 x 1.1 m, on its diagonals: the box is plain."""
    mark = [((2.55, 1.4321), (2.85, 1.6679)), ((2.55, 1.6679), (2.85, 1.4321))]
    assert found(ring(*BOX) + mark) == [(1.54, WHOLE, None)]


def test_a_crossed_strip_is_no_box():
    assert boxes(ring(0, 0, 3.0, 0.2) + cross(0, 0, 3.0, 0.2, dashes), 0.3, 100) == []


def test_a_diagonal_broken_where_the_other_runs_through_whole():
    a, b = cross(*BOX)
    broken = whole(*a, gap=(0.7, 1.05))
    assert found(ring(*BOX) + broken + [b]) == [(1.54, WHOLE, WHOLE)]


# ---- the roof lights' cases (W1.419's session): mm on paper at 1:50, invented sizes ------------------------------

def on_sheet(x, y, w, h, *, crossed=True, turn=0, breaks=(None, None), on=1.2, off=0.6):
    """`on` 0: whole lines. `breaks`: for each diagonal, from where to where in mm nothing is drawn."""
    m, k = 0.05, turned([((0, 0), (w, 0)), ((w, h), (0, h))], turn)
    c = [((x + p[0]) * m, (y + p[1]) * m) for s in k for p in s]

    def draw(a, b, gap=None):
        return dashes(a, b, (on or 9999) * m, off * m, gap and (gap[0] * m, gap[1] * m))
    out = [s for i in range(4) for s in draw(c[i], c[(i + 1) % 4])]
    return out + (draw(c[0], c[2], breaks[0]) + draw(c[1], c[3], breaks[1]) if crossed else [])


def sizes(got):
    return sorted(tuple(sorted(round(math.dist(b.corners[i], b.corners[i + 1]), 1) for i in (0, 1))) for b in got)


@pytest.mark.parametrize(("on", "off"), [(0, 0), (1.2, 0.6), (0.8, 0.4), (3.0, 1.0)])
def test_dashes_of_any_length(on, off):
    (b,) = boxes(on_sheet(100, 200, 26, 18, on=on, off=off), 0.3, 100)
    assert sizes([b]) == [(0.9, 1.3)] and (b.sides, b.cross) == ((DASHED, DASHED) if on else (WHOLE, WHOLE))


def test_a_tag_off_the_middle_of_one_diagonal():
    n = math.hypot(30, 20)
    got = boxes(on_sheet(100, 200, 30, 20, breaks=((n / 2 + 1, n / 2 + 4.4), (n / 2 - 1.7, n / 2 + 1.7))), 0.3, 100)
    assert sizes(got) == [(1.0, 1.5)] and got[0].cross


def test_two_dashed_boxes_with_a_side_in_common():
    got = boxes(on_sheet(100, 200, 20, 16) + on_sheet(120, 200, 20, 16), 0.3, 100)
    assert sizes(b for b in got if b.cross) == [(0.8, 1.0)] * 2


def test_a_dashed_box_that_does_not_stand_square_on_the_page():
    assert sizes(boxes(on_sheet(100, 200, 26, 18, turn=12), 0.3, 100)) == [(0.9, 1.3)]


def test_a_plain_dashed_box_on_paper():
    (b,) = boxes(on_sheet(100, 200, 22, 40, crossed=False), 0.3, 100)
    assert sizes([b]) == [(1.1, 2.0)] and (b.sides, b.cross) == (DASHED, None)


def test_hatching_both_ways_in_a_strip_is_no_row_of_boxes():
    lines = [((5, 10), (8.3, 10)), ((5, 10.3), (8.3, 10.3))]
    lines += [s for n in range(20) for x in [5 + 0.15 * n] for s in (((x, 10), (x + 0.3, 10.3)), ((x + 0.3, 10), (x, 10.3)))]
    assert [b for b in boxes(lines, 0.05, 100) if b.sides] == []


def test_long_dashes_far_apart():
    """6 mm dashes, 3.2 mm between them, at 1:50."""
    (b,) = boxes(on_sheet(100, 200, 30, 50, crossed=False, on=6, off=3.2), 0.3, 100)
    assert sizes([b]) == [(1.5, 2.5)] and (b.sides, b.cross) == (DASHED, None)


def test_short_dashes_far_apart_are_no_line():
    """0.5 mm of line and 3.2 mm of nothing: dots of something else."""
    assert boxes(on_sheet(100, 200, 30, 50, crossed=False, on=0.5, off=3.2), 0.3, 100) == []


def test_two_lines_from_one_point_closed_at_both_ends():
    """A wedge: its two long sides start at one point, so one of the four sides has no length."""
    wedge = [((0, 0), (1, 0)), ((0, 0), (1, 0.0101)), ((0, 0), (0, 0.2)), ((1, 0), (1, 0.2))]
    assert boxes(wedge, 0.0, 100) == []


def test_two_dash_styles_on_one_sheet():
    lines = on_sheet(100, 200, 30, 50, crossed=False, on=6, off=3.2) + on_sheet(200, 200, 26, 18, on=1.2, off=0.6)
    assert [(sizes([b]), b.cross) for b in boxes(lines, 0.3, 50)] == [([(1.5, 2.5)], None), ([(0.9, 1.3)], DASHED)]


@pytest.mark.parametrize("crossed", [True, False])
@pytest.mark.parametrize(("apart", "on", "off"), [(1.0, 3.0, 2.0), (1.8, 6.0, 3.2), (0.8, 0, 0)])
def test_two_boxes_nearer_to_each_other_than_a_gap_stay_two(crossed, apart, on, off):
    lines = [s for x in (100, 130 + apart) for s in on_sheet(x, 200, 30, 40, crossed=crossed, on=on, off=off)]
    assert sizes(b for b in boxes(lines, 0.3, 50) if bool(b.cross) == crossed) == [(1.5, 2.0)] * 2


def test_a_wider_gap_than_any_dash_has_on_paper_is_no_dash():
    assert boxes(on_sheet(100, 200, 120, 120, crossed=False, on=9, off=8), 0.3, 50) == []


@pytest.mark.parametrize("crossed", [True, False])
@pytest.mark.parametrize("end", [0.6, 0.85, 1.0])
@pytest.mark.parametrize("deg", [1, 2, 3])
def test_marks_on_a_slant_take_no_dashes_of_a_side(deg, end, crossed):
    """A plant drawn by one side of the box: some of its marks lie by chance on a line that runs into the side."""
    t = math.radians(deg)
    marks = [((end - r * math.cos(t), r * math.sin(t)), (end - (r + 0.03) * math.cos(t), (r + 0.03) * math.sin(t))) for r in (0.02, 0.12, 0.22, 0.32)]
    got = boxes(on_sheet(0, 0, 28, 28, crossed=crossed, on=0.26, off=0.16) + marks, 0.3, 50)
    assert sizes(b for b in got if bool(b.cross) == crossed) == [(1.4, 1.4)]


def test_a_dashed_cross_with_no_sides_is_nothing():
    assert boxes(cross(*BOX, draw=dashes), 0.3, 100) == [] and [b.sides for b in boxes(cross(*BOX), 0.3, 100)] == [None]


def test_round_things_that_touch_a_side_do_not_break_its_dashes():
    """1:50, a plain dashed box of 2.4 x 1.2 m, dashes 0.318 and gaps 0.159; three things 0.35 m across, drawn as chords of 0.035 m, stand 2 mm under its long side, a top in a gap each."""
    box = on_sheet(0, 0, 48, 24, crossed=False, on=6.36, off=3.18)
    y, r = min(p[1] for s in box for p in s), 0.175
    x0 = min(p[0] for s in box for p in s)
    n = round(2 * math.pi * r / 0.035)
    lines = list(box)
    for k in (0, 1, 3):
        cx, cy = x0 + 0.477 * k + 0.318 + 0.06, y - 0.002 - r
        ring_ = [(cx + r * math.sin(2 * math.pi * (i + 0.3) / n), cy + r * math.cos(2 * math.pi * (i + 0.3) / n)) for i in range(n)]
        lines += zip(ring_, ring_[1:] + ring_[:1], strict=True)
    assert sizes(boxes(lines, 0.3, 50)) == [(1.2, 2.4)]


def test_a_box_with_rounded_corners_keeps_its_sides():
    r, w, h_ = 0.05, 1.2, 0.9
    pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for cx, cy, q in ((w - r, h_ - r, 0), (r, h_ - r, 1), (r, r, 2), (w - r, r, 3)) for a in (math.pi / 2 * (q + k / 6) for k in range(7))]
    lines = [*zip(pts, pts[1:] + pts[:1], strict=True), ((0.01, 0.01), (w - 0.01, h_ - 0.01)), ((0.01, h_ - 0.01), (w - 0.01, 0.01))]
    assert [b.cross for b in boxes(lines, 0.3, 50)] == ["whole"]
