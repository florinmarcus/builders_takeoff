"""How an upper plan stands on the one below (W1.353): drawn cases, invented sizes. Design: bim-reader-job.md, "Putting an upper plan in the ground plan's frame"."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

from bim.bimmodel.storeys_laid import AGAIN, STAIRCASE, WALLS, Drawn, lay

HOUSE = [(0, 0), (9, 0), (9, 5), (6, 5), (6, 8), (0, 8)]          # an L, so it fits itself one way only
MOVE = (20.0, -3.0)                                               # what to add to a place above to stand on the same place below


def ring(corners, thick=0.3):
    """Outside walls round these outer corners (anticlockwise, square), each an outer and an inner face."""
    n, out = len(corners), []
    for i in range(n):
        p, q = corners[i], corners[(i + 1) % n]
        d = math.dist(p, q)
        u = (q[0] - p[0]) / d, (q[1] - p[1]) / d
        w = -u[1] * thick, u[0] * thick
        out.append((((p[0], p[1]), (q[0], q[1])), ((p[0] + w[0], p[1] + w[1]), (q[0] + w[0], q[1] + w[1]))))
    return out


def move(x, by):
    if isinstance(x[0], int | float):
        return x[0] + by[0], x[1] + by[1]
    return type(x)(move(y, by) for y in x)


def turned(x, deg):
    if isinstance(x[0], int | float):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        return x[0] * c - x[1] * s, x[0] * s + x[1] * c
    return type(x)(turned(y, deg) for y in x)


def treads(x, y, n=8, wide=0.9, go=0.25):
    return [((x, y + i * go), (x + wide, y + i * go)) for i in range(n)]


def near(got, want=MOVE):
    return got.shift is not None and math.dist(got.shift, want) < 0.03


def test_the_same_ring_moved_is_laid_back():
    got = lay(Drawn(ring(HOUSE)), Drawn(move(ring(HOUSE), MOVE)))
    assert near(got) and got.by == WALLS and got.share > 0.95 and got.why == ""


def test_a_small_set_back_above_is_no_fault():
    above = [(0, 0), (9, 0), (9, 5), (6, 5), (6, 7), (0, 7)]      # the rear wall stands 1 m in
    assert near(lay(Drawn(ring(above)), Drawn(move(ring(HOUSE), MOVE))))


def test_a_thinner_wall_above_is_laid_by_its_outer_face():
    assert near(lay(Drawn(ring(HOUSE, 0.2)), Drawn(move(ring(HOUSE, 0.3), MOVE))))


def test_both_plans_turned_alike_are_laid_and_a_turn_between_them_is_a_question():
    low = turned(move(ring(HOUSE), MOVE), 0.7)
    got = lay(Drawn(turned(ring(HOUSE), 0.7)), Drawn(low))
    assert near(got, turned(MOVE, 0.7))
    got = lay(Drawn(turned(ring(HOUSE), 0.7 + 0.5)), Drawn(low))  # half a degree over 12 m is 100 mm at the corner
    assert got.shift is None and "turned" in got.why


def test_slanted_walls_do_not_turn_the_plan():
    slant = [turned(w, 30) for w in ring([(0, 0), (6, 0), (6, 2), (0, 2)])]      # a wing at 30 degrees, on the lower plan only
    assert near(lay(Drawn(ring(HOUSE)), Drawn(move(ring(HOUSE) + slant, MOVE))))


TWO_HOMES = ring([(0, 0), (6, 0), (6, 8), (0, 8)]) + ring([(6, 0), (12, 0), (12, 8), (6, 8)])


def test_a_home_that_fits_two_places_is_a_question_and_its_staircase_settles_it():
    one = ring([(0, 0), (6, 0), (6, 8), (0, 8)])
    low = Drawn(move(TWO_HOMES, MOVE))
    got = lay(Drawn(one), low)
    assert got.shift is None and got.why and got.share > 0.95 and got.share - got.next_share < 0.10
    stair = treads(1.0, 3.0)
    got = lay(Drawn(one, stairs=[stair]), Drawn(low.walls, stairs=[move(stair, MOVE)]))
    assert near(got) and got.by == f"{WALLS}, and {STAIRCASE}"


def test_the_same_stair_in_both_homes_settles_nothing():
    one, stair = ring([(0, 0), (6, 0), (6, 8), (0, 8)]), treads(1.0, 3.0)
    got = lay(Drawn(one, stairs=[stair]), Drawn(move(TWO_HOMES, MOVE), stairs=[move(stair, MOVE), move(stair, (MOVE[0] + 6, MOVE[1]))]))
    assert got.shift is None


def test_a_staircase_never_makes_a_move_the_walls_do_not_offer():
    one = ring([(0, 0), (6, 0), (6, 8), (0, 8)])
    got = lay(Drawn(one, stairs=[treads(1.0, 3.0)]), Drawn(move(TWO_HOMES, MOVE), stairs=[move(treads(1.0, 3.0), (MOVE[0] + 1.3, MOVE[1]))]))
    assert got.shift is None
    got = lay(Drawn([], stairs=[treads(1.0, 3.0)]), Drawn([], stairs=[move(treads(1.0, 3.0), MOVE)]))
    assert got.shift is None


IN_THE_ROOF = ring([(1.5, 1.7), (7.2, 1.7), (7.2, 4.1), (1.5, 4.1)], 0.1)


def test_a_floor_in_the_roof_is_laid_by_the_lines_drawn_again():
    edge = [a for a, _ in ring(HOUSE)]                            # the outside of the walls below, drawn again on the plan above
    low = move(ring(HOUSE), MOVE)
    got = lay(Drawn(IN_THE_ROOF, lines=edge), Drawn(low, lines=[f for w in low for f in w]))
    assert near(got) and got.by == AGAIN and len(got.lines) >= 4
    got = lay(Drawn(IN_THE_ROOF), Drawn(low, lines=[f for w in low for f in w]))
    assert got.shift is None and got.why


def test_lines_drawn_again_are_not_asked_where_the_walls_say_two_things():
    one = ring([(0, 0), (6, 0), (6, 8), (0, 8)])
    line = [((-2.0, -1.0), (5.0, -1.0)), ((-2.0, -1.0), (-2.0, 9.0))]
    assert lay(Drawn(one, lines=line), Drawn(move(TWO_HOMES, MOVE), lines=move(line, MOVE))).shift is None


def test_one_wall_each_way_fits_by_chance_and_is_a_question():
    corner = ring(HOUSE)[:2]                                      # two walls at one corner: all of them lie on the plan below, at more than one corner
    low = [w for w in ring(HOUSE) if w not in ring(HOUSE)[2:4]]
    got = lay(Drawn(corner), Drawn(move(low, MOVE)))
    assert got.shift is None and "one place only" in got.why


def test_a_staircase_does_not_pick_a_move_with_walls_at_one_place_only():
    whole = ring([(0, 0), (10, 0), (10, 8), (0, 8)])
    whole[2] = (((10.0, 8.0), (9.0, 8.0)), ((10.0, 7.7), (9.0, 7.7)))              # the rear wall is a stub of 1 m
    low = [*move(whole, MOVE), *move(whole, (0.0, 50.0)), *(w for i, w in enumerate(move(whole, (60.0, 0.0))) if i != 2)]     # a second one like it, with no rear wall
    stair = treads(1.0, 3.0)
    first = lay(Drawn(whole, stairs=[stair]), Drawn(low, stairs=[move(stair, MOVE)]))
    assert near(first) and first.share - first.next_share < 0.10
    got = lay(Drawn(whole, stairs=[stair]), Drawn(low, stairs=[move(stair, (60.0, 0.0))]))
    assert got.shift is None and "one place only" in got.why


def test_a_staircase_does_not_pick_a_move_that_almost_nothing_else_lays():
    def field(step, n=14):                                        # two drawings with nothing in common but a staircase
        return [((0, step * i), (4, step * i)) for i in range(n)] + [((step * i, 0), (step * i, 4)) for i in range(n)]
    up = Drawn(IN_THE_ROOF, lines=field(0.67), stairs=[treads(3.0, 2.0)])
    low = Drawn(ring(HOUSE), lines=field(2.9, 9), stairs=[treads(3.0, 2.0)])       # one line each way lies on one below with no move at all
    assert lay(up, low).shift is None


def test_a_neighbours_house_on_one_sheet_only_is_no_fault():
    next_door = ring([(9, 0), (16, 0), (16, 8.4), (9, 8.4)])
    assert near(lay(Drawn(ring(HOUSE)), Drawn(move(ring(HOUSE) + next_door, MOVE))))


def test_a_grid_line_drawn_off_moves_nothing():
    grid = [((-3.0, 4.0), (12.0, 4.0))]
    assert near(lay(Drawn(ring(HOUSE), lines=grid), Drawn(move(ring(HOUSE), MOVE), lines=move(grid, (MOVE[0], MOVE[1] - 0.36)))))


def test_the_command_reads_two_plans_and_says_how_far_off_it_is(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto" / "w1232"))
    import storeys
    pdf, pt = tmp_path / "drawn.pdf", 72 / 25.4
    doc = pymupdf.open()
    for x, y in ((40, 40), (70, 55)):                              # the plan below, then the one above: 30 mm right and 15 mm down at 1:100
        page = doc.new_page(width=297 * pt, height=210 * pt)
        for (a, b), (c, d) in ring(HOUSE):
            page.draw_polyline([((x + p[0] * 10) * pt, (y + (8 - p[1]) * 10) * pt) for p in (a, b, d, c, a)], color=(0, 0, 0), fill=(0, 0, 0), width=0.5)
    doc.save(pdf)
    plans = {n: {"pdf": str(pdf), "page": i, "scale": 100, "box": [0, 0, 1, 1]} for i, n in enumerate(("low", "up"))}
    got, = storeys.main({"plans": plans, "pairs": [["low", "up"]]}, [{"lower": "low", "upper": "up", "shift": [-3.0, -1.5]}])
    assert got["right"] and got["off_mm"] < 20 and got["walls"] == "as drawn"
    got, = storeys.main({"plans": plans, "pairs": [["low", "up"]]}, [{"lower": "low", "upper": "up", "shift": [-3.0, -1.4]}])
    assert got["right"] is False


@pytest.mark.parametrize("empty", [Drawn([]), Drawn(ring(HOUSE)[:1])])
def test_too_few_walls_are_a_question(empty):
    low = Drawn(move(ring(HOUSE), MOVE))
    assert lay(empty, low).shift is None and lay(low, empty).shift is None


def test_walls_one_way_only_leave_the_other_way_open():
    along = [w for w in ring(HOUSE) if abs(w[0][0][1] - w[0][1][1]) < 1e-9]
    long = [(((-30, y), (40, y)), ((-30, y + 0.3), (40, y + 0.3))) for y in (0, 4.7, 7.7)]
    assert lay(Drawn(along), Drawn(long)).shift is None


# ---- the one table: each row, whoever proposes the move ------------------------------------------------------------

BOX = [(0, 0), (10, 0), (10, 8), (0, 8)]
AWAY, FAR, FIRST, NEXT = (60.0, 0.0), (0.0, 50.0), (5.2, 6.5, 5.2, 6.5), (5.2, 5.2, 5.2, 5.2)      # of BOX's 36 m: 65% and 58%
STAIR = treads(4.0, 3.0)


def cut(corners, keep, by):
    """The walls round these corners, each drawn only this long from where it begins, and moved."""
    out = []
    for w, k in zip(ring(corners), keep, strict=True):
        if k:
            long = math.dist(*w[0])
            out.append(tuple((p, tuple(a + (b - a) * k / long for a, b in zip(p, q, strict=True))) for p, q in w))
    return move(out, by)


def plans(kind, copies, stairs, noise=0.0):
    """BOX above, and below it one copy for each (lengths kept, where), drawn as walls or as lines; `noise`: metres of upper line that lie on nothing below."""
    above, low = ring(BOX), [w for keep, by in copies for w in cut(BOX, keep, by)]
    st, below = [STAIR] if stairs else [], [move(STAIR, by) for by in stairs]
    if kind == WALLS:
        return Drawn(above, stairs=st), Drawn(low, stairs=below)
    stray = [((-20 - 0.77 * i, -9.0 - 1.13 * i), (-20 - 0.77 * i + noise / 12, -9.0 - 1.13 * i)) for i in range(12)] if noise else []
    return Drawn(IN_THE_ROOF, lines=[w[0] for w in above] + stray, stairs=st), Drawn(ring([(200, 200), (230, 200), (230, 217), (200, 217)]), lines=[w[0] for w in low], stairs=below)


ALL = (10, 8, 10, 8)
THIN = {WALLS: 0.0, AGAIN: 48.5}                                   # lines need 25%, walls 60%: the same two copies then stand on both sides of either


@pytest.mark.parametrize("kind", [WALLS, AGAIN])
def test_a_move_that_meets_every_row_is_sure_by_itself_or_by_the_staircase(kind):
    assert near(lay(*plans(kind, [(ALL, MOVE)], [])))
    got = lay(*plans(kind, [(ALL, MOVE), (ALL, AWAY)], [AWAY]))
    assert near(got, AWAY) and got.by == f"{kind}, and {STAIRCASE}"


@pytest.mark.parametrize("kind", [WALLS, AGAIN])
@pytest.mark.parametrize("stairs", [[], [MOVE]])
def test_row_1_too_small_a_share_is_a_question(kind, stairs):
    few = NEXT if kind == WALLS else (5.2, 4.2, 5.2, 4.2)
    assert lay(*plans(kind, [(few, MOVE)], stairs, 2 * THIN[kind])).shift is None


@pytest.mark.parametrize("kind", [WALLS, AGAIN])
@pytest.mark.parametrize("stairs", [[], [MOVE]])
def test_row_2_one_place_across_is_a_question(kind, stairs):
    got = lay(*plans(kind, [((10, 8, 0, 8), MOVE)], stairs))
    assert got.shift is None and "one place only" in got.why


def test_row_2_holds_for_the_move_the_staircase_picks_among_lines():       # among walls: the case with the stub of 1 m above
    got = lay(*plans(AGAIN, [(ALL, MOVE), ((10, 8, 0, 8), AWAY)], [AWAY], 66.0))      # so much line on nothing brings the two within 10 points
    assert got.shift is None and got.share - got.next_share < 0.10


@pytest.mark.parametrize("kind", [WALLS, AGAIN])
@pytest.mark.parametrize("stairs", [[], [MOVE]])
def test_row_3_the_next_move_within_ten_points_is_a_question_though_it_is_too_small_itself(kind, stairs):
    got = lay(*plans(kind, [(FIRST, MOVE), (NEXT, AWAY)], stairs, THIN[kind]))
    least = 0.60 if kind == WALLS else 0.25
    assert got.share >= least > got.next_share > got.share - 0.10 and got.shift is None


@pytest.mark.parametrize("kind", [WALLS, AGAIN])
def test_row_3_a_staircase_that_fits_a_second_close_move_settles_nothing_though_that_one_is_too_small(kind):
    copies = [(FIRST, MOVE), (FIRST, FAR), (NEXT, AWAY)]
    assert near(lay(*plans(kind, copies, [MOVE], THIN[kind])))
    assert lay(*plans(kind, copies, [MOVE, AWAY], THIN[kind])).shift is None


@pytest.mark.parametrize("kind", [WALLS, AGAIN])
def test_a_staircase_never_brings_in_a_move_that_is_far_behind(kind):
    assert near(lay(*plans(kind, [(ALL, MOVE), (NEXT, AWAY)], [AWAY])))
