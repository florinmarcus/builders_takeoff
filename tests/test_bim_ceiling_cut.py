"""A room's outline cut once by the lines on its ceiling (W1.424; architecture/design/bim-model-ceiling.md).

Every size is invented. The room unless said: 4.0 m along the low wall W1 (y = 0), 5.0 m deep; the slope runs 1.2 m in, then the
flat. The cases named after faults are the plan shapes of the 28 cases a fresh check wrote for the first design: each side of
each shape is given as a line, as it was drawn there. Areas are measured here with code of the test's own.
"""
from __future__ import annotations

import math
import random
import time
from collections import Counter
from fractions import Fraction

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.ceiling_cut import CeilingCut, CeilingLine, cut_ceiling
from bim.bimmodel.elements import Edge, Refused

SEED = 1424
ROOMS = 2000


def ring(*pts):
    return [Edge(p, pts[(i + 1) % len(pts)], "wall", f"W{i + 1}", "a") for i, p in enumerate(pts)]


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def lines(*shapes):
    """Every side of every shape, as a line of its own."""
    return [CeilingLine(f"{'abcdefgh'[k]}{i + 1}", p, s[(i + 1) % len(s)]) for k, s in enumerate(shapes) for i, p in enumerate(s)]


def path(name, *pts):
    return [CeilingLine(f"{name}{i + 1}", p, q) for i, (p, q) in enumerate(zip(pts, pts[1:], strict=False))]


def area(loops) -> Fraction:
    """Of loops walked with the piece on the left: the ones standing free in it come off."""
    f = [[(Fraction(x), Fraction(y)) for x, y in loop] for loop in loops]
    return sum((a[0] * b[1] - b[0] * a[1] for p in f for a, b in zip(p, p[1:] + p[:1], strict=True)), Fraction(0)) / 2


def whole(outline) -> float:
    each = [abs(float(area([[e.start for e in loop]]))) for loop in outline]
    return each[0] - sum(each[1:])


def check(cut: CeilingCut, outline) -> None:
    """What must hold of any cut."""
    pts = {p.id: cut.points(p.id) for p in cut.pieces}
    assert float(sum(area(p) for p in pts.values())) == pytest.approx(whole(outline), abs=1e-4)
    assert all(area(p) > 0.004 for p in pts.values())                 # no sliver: 0.1 m apart everywhere
    ids = list(pts)
    for i, a in enumerate(ids):
        for b in ids[:i]:
            assert g.shared_area(pts[a], pts[b]) < 1e-6, (a, b)
    edge = {e.id: e for e in cut.edges}
    walked = Counter((i, on, p.id) for p in cut.pieces for loop in p.loops for i, on in loop)
    assert set(walked.values()) == {1}
    want = {(e.id, True, e.left) for e in cut.edges} | {(e.id, False, e.right) for e in cut.edges if e.right}
    assert set(walked) == want                                       # each edge: one piece on each side that has one
    for e in cut.edges:
        assert (e.right is None) == (e.wall is not None) == (e.line is None) and e.start != e.end and e.left != e.right
    for p in cut.pieces:
        for loop in p.loops:                                         # each side starts where the one before stops
            at = [(edge[i].start, edge[i].end) if on else (edge[i].end, edge[i].start) for i, on in loop]
            assert all(at[k - 1][1] == at[k][0] for k in range(len(at)))
    walls = sum(math.dist(e.start, e.end) for e in cut.edges if e.wall)
    assert walls == pytest.approx(sum(math.dist(e.start, e.end) for loop in outline for e in loop), abs=1e-4)
    assert all(m.by <= 0.05 + 1e-9 for m in cut.moved)


def areas(cut, outline=None):
    assert isinstance(cut, CeilingCut), cut
    check(cut, outline or [ROOM])
    return sorted(round(float(area(cut.points(p.id))), 6) for p in cut.pieces)


def refused(got, rule):
    assert isinstance(got, Refused) and got.rule == rule and got.hint, got
    return got


ROOM = ring(*box(0, 0, 4, 5))
SMALL = ring(*box(0, 0, 3, 2.5))
NARROW = ring(*box(0, 0, 2, 3))
LOW, FLAT = box(0, 0, 4, 1.2), box(0, 1.2, 4, 5)

# ---- mark 1: the plan shapes of the 28 cases ----------------------------------------------------------------

CUT = {
    "2: 30.1 mm short": (ROOM, [LOW, FLAT, box(1, 0.0301, 2.5, 0.9)], [1.35, 3.45, 15.2]),
    "2: 31 mm short": (ROOM, [LOW, FLAT, box(1, 0.031, 2.5, 0.9)], [1.35, 3.45, 15.2]),
    "2: 39.9 mm short": (ROOM, [LOW, FLAT, box(1, 0.0399, 2.5, 0.9)], [1.35, 3.45, 15.2]),
    "2: 40.1 mm short": (ROOM, [LOW, FLAT, box(1, 0.0401, 2.5, 0.9)], [1.35, 3.45, 15.2]),
    "2: 31 mm short, a window in it": (ROOM, [LOW, FLAT, box(1, 0.031, 2.5, 0.9)], [1.35, 3.45, 15.2]),
    "2: 35 mm short of an end wall": (ROOM, [LOW, FLAT, box(0.035, 0, 1.5, 0.9)], [1.35, 3.45, 15.2]),
    "3: slope and flat 31 mm short": (SMALL, [box(0.031, 0, 3, 1.2), box(0.031, 1.2, 3, 2.5)], [3.6, 3.9]),
    "3: slope and flat 38 mm short": (SMALL, [box(0.038, 0, 3, 1.2), box(0.038, 1.2, 3, 2.5)], [3.6, 3.9]),
    "3: two slopes at a ridge": (SMALL, [box(0.031, 0, 3, 1.25), box(0.031, 1.25, 3, 2.5)], [3.75, 3.75]),
    "4: a gap of 40.1 mm": (NARROW, [box(0, 0, 2, 1.2), box(0, 1.2401, 2, 3)], [2.4, 3.6]),
    "4: a gap of 45 mm": (NARROW, [box(0, 0, 2, 1.2), box(0, 1.245, 2, 3)], [2.4, 3.6]),
    "4: a gap of 49 mm": (NARROW, [box(0, 0, 2, 1.2), box(0, 1.249, 2, 3)], [2.4, 3.6]),
    "5: two dormers that touch": (ROOM, [LOW, FLAT, box(0.5, 0, 2, 0.9), box(2, 0, 3.5, 0.9)], [1.35, 1.35, 2.1, 15.2]),
    "5: the same, one height not known": (ROOM, [LOW, FLAT, box(0.5, 0, 2, 0.9), box(2, 0, 3.5, 0.9)], [1.35, 1.35, 2.1, 15.2]),
    "6: a window added after the close": (ROOM, [LOW, FLAT], [4.8, 15.2]),
    "right: a slope down to the floor": (ROOM, [box(0, 0, 4, 2.4), box(0, 2.4, 4, 5)], [9.6, 10.4]),
    "right: two dormers apart": (ROOM, [LOW, FLAT, box(0.2, 0, 1.5, 0.9), box(2.5, 0, 3.8, 0.9)], [1.17, 1.17, 2.46, 15.2]),
    "right: drawn the other way round": (ROOM, [s[::-1] for s in (LOW, FLAT, box(1, 0, 2.5, 0.9))], [1.35, 3.45, 15.2]),
    "right: a height missing at one end": (ROOM, [LOW, FLAT], [4.8, 15.2]),
    "right: a flat not read": (ROOM, [LOW], [4.8, 15.2]),
    "right: a step over 20 mm": (NARROW, [box(0, 0, 2, 1.2), box(0, 1.22, 2, 3)], [2.4, 3.6]),
    "right: a step over 39.9 mm": (NARROW, [box(0, 0, 2, 1.2), box(0, 1.2399, 2, 3)], [2.4, 3.6]),
}
NO = {
    "1: 0.3 m past the low wall": (ROOM, [LOW, FLAT, box(1, -0.3, 2.5, 0.9)], "line-outside"),
    "1: 0.1 m past the low wall": (ROOM, [LOW, FLAT, box(1, -0.1, 2.5, 0.9)], "line-outside"),
    "1: 0.2 m past an end wall": (ROOM, [LOW, FLAT, box(2.8, 0, 4.2, 0.9)], "line-outside"),
    "2: 80 mm short": (ROOM, [LOW, FLAT, box(1, 0.08, 2.5, 0.9)], "places-close"),
    "right: a slope 0.4 m past the wall": (ROOM, [box(0, -0.4, 4, 1.2), FLAT], "line-outside"),
}


@pytest.mark.parametrize("case", CUT)
def test_a_shape_of_the_fresh_check_is_cut_exactly(case):
    room, shapes, hand = CUT[case]
    assert areas(cut_ceiling([room], lines(*shapes)), [room]) == pytest.approx(hand)


@pytest.mark.parametrize("case", NO)
def test_a_shape_of_the_fresh_check_is_refused(case):
    room, shapes, rule = NO[case]
    refused(cut_ceiling([room], lines(*shapes)), rule)


def test_a_dormer_up_to_the_flat_and_one_that_runs_into_it():
    """The 28th: level with the flat. To its edge, 1.5 x 1.2, with the slope left and right of it, 1.0 and 1.5 x 1.2. Run on to
    1.7, the line at 1.2 crosses it: 1.5 x 0.5 more."""
    for back, hand in ((1.2, [1.2, 1.8, 1.8, 15.2]), (1.7, [0.75, 1.2, 1.8, 1.8, 14.45])):
        assert areas(cut_ceiling([ROOM], lines(LOW, FLAT, box(1, 0, 2.5, back)))) == pytest.approx(hand)
    assert len(CUT) + len(NO) + 1 == 28


# ---- what an edge says ---------------------------------------------------------------------------------------

EDGE = path("s", (0, 1.2), (4, 1.2))


def test_an_edge_is_one_object_with_two_sides():
    cut = cut_ceiling([ROOM], [*EDGE, *path("d", (1, 0), (1, 0.9), (2.5, 0.9), (2.5, 0))])
    assert areas(cut) == [1.35, 3.45, 15.2]
    piece = {round(float(area(cut.points(p.id))), 2): p.id for p in cut.pieces}
    slope, dormer, flat = piece[3.45], piece[1.35], piece[15.2]
    cheeks = [e for e in cut.edges if {e.left, e.right} == {slope, dormer}]
    assert sorted((e.line, round(math.dist(e.start, e.end), 3)) for e in cheeks) == [("d1", 0.9), ("d2", 1.5), ("d3", 0.9)]
    assert [e.line for e in cut.edges if {e.left, e.right} == {slope, flat}] == ["s1"]
    front = [e for e in cut.edges if e.wall and e.wall.id == "W1"]
    assert sorted((e.left, round(math.dist(e.start, e.end), 3)) for e in front) == sorted([(slope, 1.0), (dormer, 1.5), (slope, 1.5)])


def test_two_dormers_that_touch_share_one_edge():
    room, shapes, _ = CUT["5: two dormers that touch"]
    cut = cut_ceiling([room], lines(*shapes))
    dormers = {p.id for p in cut.pieces if float(area(cut.points(p.id))) == pytest.approx(1.35)}
    assert len([e for e in cut.edges if {e.left, e.right} == dormers]) == 1
    assert "d4" in cut.idle                                          # the side drawn a second time is named, not lost


def test_no_line_leaves_the_room_whole():
    cut = cut_ceiling([ROOM], [])
    assert areas(cut) == [20.0] and [e.wall for e in cut.edges] == ROOM


def test_a_ring_of_lines_and_a_column_stand_free_in_a_piece():
    column = ring(*box(3, 3, 3.4, 3.4))
    cut = cut_ceiling([ROOM, column], lines(box(1, 1, 2, 2)))
    assert areas(cut, [ROOM, column]) == pytest.approx([1.0, 18.84])
    assert sorted(len(p.loops) for p in cut.pieces) == [1, 3]


def test_a_line_that_carries_on_a_wall_of_an_l():
    room = ring((0, 0), (4, 0), (4, 5), (2, 5), (2, 2), (0, 2))
    assert areas(cut_ceiling([room], path("a", (2, 5), (2, 0))), [room]) == [4.0, 10.0]


def test_two_walls_in_one_line_keep_their_own_edges():
    room = ring((0, 0), (2, 0), (4, 0), (4, 5), (0, 5))
    cut = cut_ceiling([room], path("a", (2.03, 0), (2.03, 5)))
    assert len(areas(cut, [room])) == 2
    assert Counter(e.wall.id for e in cut.edges if e.wall) == {"W1": 1, "W2": 2, "W3": 1, "W4": 2, "W5": 1}


def test_an_end_on_a_slanting_wall_is_on_it():
    room = ring((0, 0), (4.1, 0.37), (3.3, 5.11), (-0.7, 4.9))
    cut = cut_ceiling([room], path("a", (-0.2, 1.63), (3.87, 1.71)))
    assert isinstance(cut, CeilingCut)
    check(cut, [room])
    assert len(cut.pieces) == 2 and [m.line for m in cut.moved] == ["a1", "a1"]


# ---- the limits (mark 3), and each rule broken on purpose ------------------------------------------------------

def test_49_mm_is_moved_and_told_51_is_refused():
    cut = cut_ceiling([ROOM], [CeilingLine("a", (0.049, 1.2), (4, 1.2))])
    assert areas(cut) == [4.8, 15.2]
    assert [(m.line, m.at, round(m.by, 6), m.to) for m in cut.moved] == [("a", "start", 0.049, (0.0, 1.2))]
    refused(cut_ceiling([ROOM], [CeilingLine("a", (0.051, 1.2), (4, 1.2))]), "line-loose")
    assert areas(cut_ceiling([ROOM], [CeilingLine("a", (-0.049, 1.2), (4, 1.2))])) == [4.8, 15.2]
    refused(cut_ceiling([ROOM], [CeilingLine("a", (-0.051, 1.2), (4, 1.2))]), "line-outside")


@pytest.mark.parametrize(("off", "fits"), [(0.049, True), (0.051, False)])
def test_the_same_on_another_line(off, fits):
    for y in (1.2 - off, 1.2 + off):
        got = cut_ceiling([ROOM], [*EDGE, CeilingLine("b", (2, 0), (2, y))])
        if fits:
            assert areas(got) == [2.4, 2.4, 15.2] and got.moved[0].to == (2.0, 1.2)
        else:
            refused(got, "line-loose")


def test_two_ends_at_one_corner_go_to_one_place_or_are_refused():
    def two(p, q):
        return cut_ceiling([ROOM], [CeilingLine("a", p, (4, 2)), CeilingLine("b", q, (2, 5))])
    for p, q in (((0.04, 0), (0, 0.04)), ((0.02, 0.02), (0, 0.049)), ((0, 0), (0.03, 0.03))):
        cut = two(p, q)
        assert len(areas(cut)) == 3 and {m.to for m in cut.moved} == {(0.0, 0.0)}
    refused(two((0.02, 0), (0, 0.06)), "places-close")
    refused(two((0.04, 0), (0.06, 0)), "places-close")


def test_three_ends_that_nearly_meet_go_to_one_place():
    cut = cut_ceiling([ROOM], [CeilingLine("a", (0, 0), (2, 2)), CeilingLine("b", (4, 0), (2.03, 2.01)), CeilingLine("c", (2.01, 2.04), (2, 5))])
    assert len(areas(cut)) == 3
    assert {m.to for m in cut.moved} == {(2.0, 2.0)}


def test_an_end_near_a_crossing_goes_to_the_crossing():
    cut = cut_ceiling([ROOM], [*EDGE, CeilingLine("b", (2, 0), (2, 5)), CeilingLine("c", (4, 4), (2.03, 1.22))])
    assert len(areas(cut)) == 5 and [m.to for m in cut.moved] == [(2.0, 1.2)]


def test_lines_that_wait_for_each_other_are_refused():
    wheel = [CeilingLine("a", (0, 2), (2.5, 2)), CeilingLine("b", (2.5, 0), (2.5, 3)), CeilingLine("c", (4, 3), (1.5, 3)), CeilingLine("d", (1.5, 5), (1.5, 2))]
    refused(cut_ceiling([ROOM], wheel), "line-loose")


def test_the_other_rules():
    room = ring((0, 0), (4, 0), (4, 5), (2, 5), (2, 2), (0, 2))
    refused(cut_ceiling([room], path("a", (0, 1), (3, 5))), "line-outside")                       # across the notch
    refused(cut_ceiling([ROOM], [*lines(box(1, 1, 2, 2)), CeilingLine("z", (0, 0), (1, 1))]), "line-divides")
    refused(cut_ceiling([ROOM], [*EDGE, *EDGE]), "bad-geometry")
    refused(cut_ceiling([ROOM], [CeilingLine("a", (0, 1), (0.02, 1))]), "bad-geometry")
    refused(cut_ceiling([ROOM], [CeilingLine("a", (0, 1), (float("nan"), 1))]), "bad-geometry")
    refused(cut_ceiling([ring((0, 0), (1, 0), (2, 0))], []), "bad-geometry")
    refused(cut_ceiling([ROOM], path("a", (0.08, 0), (0.08, 5))), "places-close")
    assert areas(cut_ceiling([ROOM], path("a", (0.1, 0), (0.1, 5)))) == [0.5, 19.5]


def test_a_line_that_runs_close_past_a_corner_is_refused():
    room = ring((0, 0), (4, 0), (4, 5), (2, 5), (2, 2), (0, 2))
    got = refused(cut_ceiling([room], path("a", (2.06, 5), (2.06, 0))), "places-close")
    assert got.nearby == ("a1",) and got.numbers["gap_m"] == pytest.approx(0.06)


@pytest.mark.parametrize("turn", range(0, 360, 30))
def test_60_mm_from_a_wide_corner_is_close_whichever_way_the_room_is_drawn(turn):
    """A bay: its corner is 135 degrees. One line ending beside it, and one there and one beside it."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def at(x, y):
        return x * c - y * s, x * s + y * c
    pts = [at(*p) for p in ((0, 0), (4, 0), (5, 1), (5, 5), (0, 5))]
    for room in (ring(*pts), ring(*pts[::-1])):
        refused(cut_ceiling([room], [CeilingLine("a", at(3.94, 0), at(3, 5))]), "places-close")
        refused(cut_ceiling([room], [CeilingLine("a", at(4, 0), at(5, 4)), CeilingLine("b", at(3.94, 0), at(0, 4))]), "places-close")
        assert len(areas(cut_ceiling([room], [CeilingLine("a", at(3.89, 0), at(3, 5))]), [room])) == 2


def test_a_thin_wall_does_not_bring_two_places_together():
    """A nib 75 mm thick stands into the room: a line on its one face is not close to its other face."""
    room = ring((0, 0), (2, 0), (2, 3), (2.075, 3), (2.075, 0), (4, 0), (4, 5), (0, 5))
    assert len(areas(cut_ceiling([room], path("a", (0, 1.5), (2, 1.5))), [room])) == 2


@pytest.mark.parametrize("off", [0.0000004, -0.0000004, 0.0004, -0.0004])
def test_a_line_along_two_walls_whose_joint_is_a_hair_off_it(off):
    """A slanting wall in two pieces: no sliver between the line and the joint, and the line does not leave the room."""
    room = ring((0, 0), (2 + off, 1 - 2 * off), (4, 2), (2, 6), (-2, 4))
    cut = cut_ceiling([room], [CeilingLine("a", (0, 0), (4, 2)), CeilingLine("b", (2, 1), (0, 5))])
    assert len(areas(cut, [room])) == 2 and cut.idle == ("a",)


def test_a_line_past_a_joint_that_stands_out_4_mm_is_refused():
    room = ring((0, 0), (2, -0.004), (4, 0), (4, 5), (0, 5))
    refused(cut_ceiling([room], path("a", (0, 0), (4, 0))), "places-close")


@pytest.mark.parametrize("loops", [
    [[(0, 0), (4, 5), (4, 0), (0, 5)]],                                          # a bow tie
    [box(0, 0, 4, 5), box(0, 2, 0.4, 2.4)],                                      # a column that shares a side with a wall
    [box(0, 0, 4, 5), box(-0.2, 2, 0.4, 2.4)],                                   # through a wall
    [box(0, 0, 4, 5), box(6, 2, 6.4, 2.4)],                                      # outside
    [box(0, 0, 4, 5), box(1, 2, 2, 3), box(1.5, 2.5, 2.5, 3.5)],                 # two that overlap
    [box(0, 0, 4, 5), box(1, 2, 2, 3), box(2, 2, 3, 3)],                         # two side by side
    [[(0, 0), (4, 0), (4, 5), (4, 7), (4, 5), (0, 5)]],                          # a spike
], ids=["bow tie", "on a wall", "through a wall", "outside", "overlap", "side by side", "spike"])
def test_an_outline_no_room_has_is_refused(loops):
    for drawn in ([], [CeilingLine("a", (0, 1.2), (4, 1.2))], [CeilingLine("a", (0, 4), (4, 4))]):
        assert cut_ceiling([ring(*p) for p in loops], drawn).rule in ("bad-geometry", "line-outside", "places-close")


def test_a_small_step_in_a_wall_can_take_a_line():
    """The room's own corners may stand nearer than 0.1 m to each other."""
    room = ring((0.09, 0), (4, 0), (4, 5), (0, 5), (0, 1.2), (0.09, 1.2))
    for x in (0.09, 0):
        assert areas(cut_ceiling([room], [CeilingLine("a", (x, 1.2), (4, 1.2))]), [room]) == [4.692, 15.2]


def test_a_place_is_a_tenth_of_a_metre_from_a_side_to_the_millimetre():
    refused(cut_ceiling([ROOM], path("a", (0.099, 0), (0.099, 5))), "places-close")
    refused(cut_ceiling([ROOM], [*EDGE, *path("b", (0, 1.299), (4, 1.299))]), "places-close")
    assert len(areas(cut_ceiling([ROOM], [*EDGE, *path("b", (0, 1.3), (4, 1.3))]))) == 3


def flat(cut):
    """All a cut says, whichever end of a line was called its start."""
    return cut if isinstance(cut, Refused) else (cut.pieces, cut.edges, cut.idle, sorted((m.line, m.by, m.to) for m in cut.moved))


def test_the_order_of_the_lines_and_of_their_ends_does_not_matter():
    """Two ends 40 mm apart go to one place: the same one, whichever line comes first."""
    a, b, c = CeilingLine("a", (0, 0), (2, 2)), CeilingLine("b", (4, 0), (2.03, 2.01)), CeilingLine("c", (2.01, 2.04), (2, 5))
    want = flat(cut_ceiling([ROOM], [a, b, c]))
    for drawn in ([c, b, a], [b, c, a], [CeilingLine(x.id, x.end, x.start) for x in (c, a, b)]):
        assert flat(cut_ceiling([ROOM], drawn)) == want
    got = cut_ceiling([ROOM], [CeilingLine("a", (4, 1.2), (0.03, 1.2))])
    assert [(m.line, m.at) for m in got.moved] == [("a", "end")]


def test_random_lines_shuffled_and_turned_give_the_same_cut():
    r = random.Random(SEED + 1)
    cuts = 0
    for _ in range(200):
        outline = _random_room(r)
        drawn = _random_lines(r, outline)
        other = [CeilingLine(x.id, x.end, x.start) if r.random() < 0.5 else x for x in r.sample(drawn, len(drawn))]
        got = cut_ceiling(outline, drawn)
        assert flat(cut_ceiling(outline, other)) == flat(got)
        cuts += isinstance(got, CeilingCut)
    assert cuts > 50


def chain(n):
    """Slanted lines, each from a wall to the one before it."""
    out = [CeilingLine("L0", (0, 0.31), (20, 1.17))]
    for k in range(1, n + 1):
        p = out[-1]
        t = 0.61 if k % 2 else 0.37
        x, y = p.start[0] + (p.end[0] - p.start[0]) * t, p.start[1] + (p.end[1] - p.start[1]) * t
        out.append(CeilingLine(f"L{k}", (x + 0.011, y), (1 + k, 20) if k % 2 else (20, 1 + k)))
    return out


def test_a_long_chain_of_slanted_lines_ends_soon():
    big = ring(*box(0, 0, 20, 20))
    assert isinstance(cut_ceiling([big], chain(3)), CeilingCut)
    began = time.monotonic()
    refused(cut_ceiling([big], chain(12)), "line-chain")
    assert time.monotonic() - began < 5


# ---- mark 2: random rooms, random lines ------------------------------------------------------------------------

def _random_room(r: random.Random):
    w, d, kind = r.uniform(2.5, 7), r.uniform(2.5, 7), r.choice(["box", "l", "odd", "column", "t"])
    pts = box(0, 0, w, d)
    if kind == "l":
        x, y = r.uniform(0.3, 0.7) * w, r.uniform(0.3, 0.7) * d
        pts = [(0, 0), (w, 0), (w, y), (x, y), (x, d), (0, d)]
    elif kind == "odd":
        n = r.randint(3, 8)
        at = sorted((k + r.uniform(0, 0.7)) * 2 * math.pi / n for k in range(n))
        pts = [(math.cos(a) * (q := r.uniform(1.8, 4)), math.sin(a) * q) for a in at]
    elif kind == "t":                                                # a wall in two pieces
        pts = [(0, 0), (w / 2, 0), (w, 0), (w, d), (0, d)]
    loops = [pts]
    if kind == "column":
        x, y = r.uniform(0.3, 0.6) * w, r.uniform(0.3, 0.6) * d
        loops.append(box(x, y, x + 0.4, y + 0.4))
    if r.random() < 0.5:
        a = r.uniform(0, 2 * math.pi)
        loops = [[(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in p] for p in loops]
    if r.random() < 0.3:
        loops = [p[::-1] for p in loops]
    return [ring(*p) for p in loops]


def _random_lines(r: random.Random, outline):
    outer = [e for loop in outline for e in loop]

    def on(e, t):
        return tuple(a + (b - a) * t for a, b in zip(e.start, e.end, strict=True))
    out: list = []
    for _ in range(r.randint(1, 4)):
        kind = r.choice(["across", "corner", "along", "point", "from line", "from line", "ring"]) if r.random() < 0.95 else "any"
        a, b = r.choice(outer), r.choice(outer)
        p, q = on(a, r.random()), on(b, r.random())
        if kind == "corner":
            p, q = a.start, r.choice([q, b.start])
        elif kind == "along":
            p, q = a.start, on(a, r.choice([1.0, r.random()]))
        elif kind == "from line" and out:
            c, e = r.choice(out)
            t = r.random()
            p = (c[0] + (e[0] - c[0]) * t, c[1] + (e[1] - c[1]) * t)
        elif kind in ("ring", "point"):                              # a triangle, or one that touches a wall at one point
            m = (sum(e.start[0] for e in outline[0]) / len(outline[0]), sum(e.start[1] for e in outline[0]) / len(outline[0]))
            u = p if kind == "point" else (m[0] + r.uniform(-1, 1), m[1] + r.uniform(-1, 1))
            v, w = (m[0] + r.uniform(-0.8, 0.8), m[1] + r.uniform(-0.8, 0.8)), (m[0] + r.uniform(-0.8, 0.8), m[1] + r.uniform(-0.8, 0.8))
            out += [(u, v), (v, w), (w, u)]
            continue
        elif kind == "any":
            p, q = (r.uniform(-1, 8), r.uniform(-1, 8)), (r.uniform(-1, 8), r.uniform(-1, 8))
        out.append((p, q))
    off = r.choice([0, 0, 0.02, 0.045])
    return [CeilingLine(f"L{i}", (p[0] + r.uniform(-off, off), p[1] + r.uniform(-off, off)), (q[0] + r.uniform(-off, off), q[1] + r.uniform(-off, off)))
            for i, (p, q) in enumerate(out)]


def test_random_rooms_with_random_lines():
    r, said = random.Random(SEED), Counter()
    for n in range(ROOMS):
        outline = _random_room(r)
        drawn = _random_lines(r, outline)
        got = cut_ceiling(outline, drawn)
        if isinstance(got, Refused):
            assert got.hint and got.nearby, (n, got)
            said[got.rule] += 1
        else:
            said["cut"] += 1
            said["cut in 3 or more"] += len(got.pieces) > 2
            check(got, outline)
    print(dict(said))
    assert said["cut"] > ROOMS / 3 and said["cut in 3 or more"] > ROOMS / 10, said


def test_a_corner_given_twice_is_still_a_corner():
    twice = ring((0, 0), (0, 0), (5, 0), (5, 0), (5, 4), (0, 4), (0, 0))
    got = cut_ceiling([twice], [CeilingLine("a", (0.04, 0), (5, 4))])
    assert [(m.line, m.to) for m in got.moved] == [("a", (0.0, 0.0))]
    assert got.pieces == cut_ceiling([ring((0, 0), (5, 0), (5, 4), (0, 4))], [CeilingLine("a", (0.04, 0), (5, 4))]).pieces
    refused(cut_ceiling([twice], [CeilingLine("a", (0.06, 0), (5, 4))]), "places-close")


def test_an_outline_that_touches_itself_at_a_point_is_refused():
    refused(cut_ceiling([ring((0, 0), (2, 0), (2, 2), (4, 2), (4, 4), (2, 4), (2, 2), (0, 2))], []), "bad-geometry")
    room = ring((0, 0), (5, 0), (5, 4), (0, 4))
    refused(cut_ceiling([room, ring((0, 2), (1, 3), (1, 1))], []), "bad-geometry")          # a column's corner on a wall
    refused(cut_ceiling([room, ring((0, 0), (1, 2), (2, 1))], []), "bad-geometry")          # and in the room's corner
    assert cut_ceiling([room, ring((1, 2), (2, 3), (2, 1))], []).pieces
