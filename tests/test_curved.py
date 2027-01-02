"""A traced wall that no straight line gives, measured on two drawn arcs (W1.336). Made-up arcs in paper mm."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.regions import empty_regions
from bim.bimmodel.rules import JOIN_M, PARALLEL_DEG
from bim.reader.job.curved import curved, run_together

SCALE = 50
AT = (200.0, 200.0)


def arc(r, a0, a1, at=AT, step=3.0):
    """An arc of radius r (m), from a0 to a1 degrees, as the short pieces a page's curve is cut into."""
    n = max(1, math.ceil(abs(a1 - a0) / step))
    pts = [on(r, a0 + (a1 - a0) * i / n, at) for i in range(n + 1)]
    return list(zip(pts, pts[1:], strict=False))


def on(r, deg, at=AT):
    k = r * 1000 / SCALE
    return (at[0] + k * math.cos(math.radians(deg)), at[1] + k * math.sin(math.radians(deg)))


def trace(r, thick, a0, a1, off=0.0):
    """What the AI gives: a straight stretch along the wall, each face from end to end."""
    return tuple((on(q + off, a0), on(q + off, a1)) for q in (r, r + thick))


WALL = [*arc(2.5, 0, 90), *arc(2.7, 0, 90)]


def test_traces_along_two_arcs_are_one_wall_from_end_to_end_of_them():
    got, = curved({"T1": trace(2.5, 0.2, 2, 30), "T2": trace(2.5, 0.2, 30, 60, 0.02), "T3": trace(2.5, 0.2, 60, 85)}, WALL, SCALE)
    assert set(got.traces) == {"T1", "T2", "T3"}
    assert sorted(round(r * SCALE / 1000, 2) for r in got.radii) == [2.5, 2.7]
    ends = [got.walls[0][0][0], got.walls[-1][0][1]]
    assert sorted(round(math.dist(e, AT) * SCALE / 1000, 2) for e in ends) == [2.5, 2.5]
    assert math.dist(*ends) == pytest.approx(math.dist(on(2.5, 0), on(2.5, 90)), abs=0.05)


def test_stretches_that_name_the_faces_the_other_way_round_are_one_wall():
    one, two, three = (trace(2.5, 0.2, a, a + 26) for a in (2, 32, 62))
    got, = curved({"T1": one, "T2": two[::-1], "T3": three}, WALL, SCALE)
    assert set(got.traces) == {"T1", "T2", "T3"}
    assert curved({"T1": one[::-1]}, WALL, SCALE)[0].walls == curved({"T1": one}, WALL, SCALE)[0].walls


def test_each_piece_is_one_the_bim_model_takes_and_leaves_its_arc_by_no_more_than_half_a_join():
    got, = curved({"T1": trace(2.5, 0.2, 5, 40)}, WALL, SCALE)
    k = SCALE / 1000
    for (a, b), (c, d) in got.walls:
        assert g.angle_between_deg((a, b), (c, d)) < PARALLEL_DEG
        assert 0.19 < g.distance_to_line(a, (c, d)) * k < 0.201
        for r, s in ((2.5, (a, b)), (2.7, (c, d))):
            assert r - math.dist(AT, g.midpoint(*s)) * k <= JOIN_M / 2 + 1e-3
    for one, two in zip(got.walls, got.walls[1:], strict=False):
        assert one[0][1] == two[0][0] and one[1][1] == two[1][0]


def test_an_opening_in_the_curved_wall_is_no_end_of_it():
    drawn = [s for r in (2.5, 2.7) for s in (*arc(r, 0, 40), *arc(r, 60, 90))]
    got, = curved({"T1": trace(2.5, 0.2, 0, 35), "T2": trace(2.5, 0.2, 62, 88)}, drawn, SCALE)
    assert math.dist(got.walls[0][0][0], got.walls[-1][0][1]) == pytest.approx(math.dist(on(2.5, 0), on(2.5, 90)), abs=0.1)


@pytest.mark.parametrize("turned", [0, 100, 190, 280])
def test_two_walls_on_one_circle_with_a_way_through_between_them_are_two(turned):
    """A round landing: its left and its right wall have one centre, and nothing is drawn over the ways in."""
    sides = ((0, 100), (180, 280))
    drawn = [s for r in (2.5, 2.7) for a, b in sides for s in arc(r, turned + a, turned + b)]
    got = curved({f"T{n}": trace(2.5, 0.2, turned + a, turned + a + 30) for n, a in enumerate((2, 60, 185, 240), 1)}, drawn, SCALE)
    assert sorted(c.traces for c in got) == [("T1", "T2"), ("T3", "T4")]
    for c in got:
        assert sum(g.length(a) for a, _ in c.walls) * SCALE / 1000 == pytest.approx(2.5 * math.radians(100), rel=0.01)


@pytest.mark.parametrize("turned", [0, 100, 190, 280])
def test_one_trace_across_a_way_through_is_the_wall_on_both_sides_of_it(turned):
    """W1.452: nothing is drawn over 3 m of it. The wall past them went lost, with nobody asked."""
    drawn = [s for r in (2.5, 2.7) for a, b in ((0, 100), (170, 280)) for s in arc(r, turned + a, turned + b)]
    got = curved({"T1": trace(2.5, 0.2, turned + 20, turned + 195)}, drawn, SCALE)
    assert [c.traces for c in got] == [("T1",)] * 2
    assert sorted(sum(g.length(a) for a, _ in c.walls) * SCALE / 1000 for c in got) == [pytest.approx(2.5 * math.radians(d), rel=0.01) for d in (100, 110)]


@pytest.mark.parametrize("a0", [5, 230])
def test_a_wall_round_three_quarters_of_a_circle_stops_where_its_arcs_do(a0):
    """Past the far side of the circle from the trace the angles wrap round: no wall is held over the open quarter."""
    drawn = [*arc(2.5, 0, 270), *arc(2.7, 0, 270)]
    got, = curved({"T1": trace(2.5, 0.2, a0, a0 + 35)}, drawn, SCALE)
    ends = sorted([got.walls[0][0][0], got.walls[-1][0][1]])
    for end, want in zip(ends, sorted([on(2.5, 0), on(2.5, 270)]), strict=True):
        assert end == pytest.approx(want, abs=0.02)
    assert sum(g.length(a) for a, _ in got.walls) * SCALE / 1000 == pytest.approx(2.5 * math.pi * 1.5, rel=0.01)


def test_a_wall_all_round_a_circle_goes_round_once():
    got, = curved({"T1": trace(2.5, 0.2, 5, 40)}, [*arc(2.5, 0, 360), *arc(2.7, 0, 360)], SCALE)
    assert sum(g.length(a) for a, _ in got.walls) * SCALE / 1000 == pytest.approx(5 * math.pi, rel=0.01)


@pytest.mark.parametrize(("drawn", "why"), [
    ([], "nothing drawn"),
    (arc(2.5, 0, 90), "one arc is no wall"),
    ([*arc(2.5, 0, 90), *arc(2.53, 0, 90)], "thinner than any wall"),
    ([*arc(2.5, 0, 90), *arc(2.7, 0, 10)], "the second face is drawn along a small part only"),
    ([*arc(2.5, 0, 90), *arc(2.7, 0, 90, at=(206.0, 200.0))], "not round one centre"),
])
def test_what_is_no_curved_wall_stays_not_measured(drawn, why):
    assert curved({"T1": trace(2.5, 0.2, 5, 40)}, drawn, SCALE) == [], why


def test_a_tight_curve_is_no_wall():
    """A basin or a handrail's end: 0.4 m round at the most."""
    assert curved({"T1": trace(0.3, 0.1, 5, 60)}, [*arc(0.3, 0, 90, step=9), *arc(0.4, 0, 90, step=9)], SCALE) == []


def test_two_curved_walls_on_one_plan_stay_two():
    far = (400.0, 200.0)
    drawn = [*WALL, *arc(1.5, 90, 180, far), *arc(1.6, 90, 180, far)]
    other = tuple((on(r, 95, far), on(r, 130, far)) for r in (1.5, 1.6))
    got = curved({"T1": trace(2.5, 0.2, 5, 40), "T2": other}, drawn, SCALE)
    assert sorted(c.traces for c in got) == [("T1",), ("T2",)]


def test_no_trace_no_work():
    assert curved({}, WALL, SCALE) == []


def test_the_pieces_part_two_rooms_in_the_bim_model():
    """A quarter circle across a 3 m square corner room: the BIM model takes every piece, and there are two spaces."""
    from tests.test_open_lines import held
    model, q = held((-0.1, 3.1, -0.1, 0), (-0.1, 3.1, 3, 3.1), (-0.1, 0, 0, 3), (3, 3.1, 0, 3))
    from bim.bimmodel import Basis, Source, Value, WallIn
    drawn = [((x[0] * 20, x[1] * 20), (y[0] * 20, y[1] * 20)) for r in (2.0, 2.1) for x, y in _quarter(r)]
    rough = tuple(((r * 20 * math.cos(0.2), r * 20 * math.sin(0.2)), (r * 20 * math.cos(1.0), r * 20 * math.sin(1.0))) for r in (2.0, 2.1))
    got, = curved({"T1": rough}, drawn, SCALE)
    for a, b in got.walls:
        a, b = [tuple((p[0] / 20, p[1] / 20) for p in f) for f in (a, b)]
        r = model.add_wall(WallIn(storey="00", face_a=a, face_b=b, external=False, status="existing", height=Value(None, Basis.MISSING, q),
                                  basis=Basis.SCALED, source=Source("made up", 1, "drawn by code")))
        assert r.accepted, r.message
    inner, outer = sorted(x.area for x in empty_regions(model.walls.values()))
    assert inner == pytest.approx(math.pi, rel=0.01) and outer == pytest.approx(9 - math.pi * 2.1 ** 2 / 4, rel=0.01)


def _quarter(r):
    pts = [(r * math.cos(math.pi / 2 * i / 30), r * math.sin(math.pi / 2 * i / 30)) for i in range(31)]
    return zip(pts, pts[1:], strict=False)


def test_a_curved_wall_that_goes_on_straight_shares_its_two_corners_with_it():
    """The straight wall was read 1 mm (paper) short of it; every face stays on its own line."""
    got, = curved({"T1": trace(2.5, 0.2, 5, 40)}, WALL, SCALE)
    (x0, y0), (x1, _) = on(2.5, 0), on(2.7, 0)
    for wall in [((x0, y0 - 1), (x0, y0 - 40)), ((x1, y0 - 1), (x1, y0 - 40))], [((x1, y0 - 40), (x1, y0 - 1)), ((x0, y0 - 40), (x0, y0 - 1))]:
        walls, moved = run_together(got.walls, {"T9": tuple(wall), "far": (((0, 0), (9, 0)), ((0, 4), (9, 4)))}, 1.6)
        assert set(moved) == {"T9"} and walls[1:] == list(got.walls[1:])
        ends = {tuple(round(v, 6) for v in p) for p in (walls[0][0][0], walls[0][1][0])}
        mine = {tuple(round(v, 6) for v in p) for f in moved["T9"] for p in f}
        assert ends <= mine or max(min(math.dist(p, q) for q in mine) for p in ends) < 0.1
        assert {round(p[0], 6) for f in moved["T9"] for p in f} == {round(x0, 6), round(x1, 6)}


def test_a_straight_wall_too_far_from_the_curve_is_left_alone():
    got, = curved({"T1": trace(2.5, 0.2, 5, 40)}, WALL, SCALE)
    (x0, y0), (x1, _) = on(2.5, 0), on(2.7, 0)
    walls, moved = run_together(got.walls, {"T9": (((x0, y0 - 5), (x0, y0 - 40)), ((x1, y0 - 5), (x1, y0 - 40)))}, 1.6)
    assert walls == list(got.walls) and moved == {}


def test_a_straight_wall_at_an_angle_meets_the_curve_face_to_face():
    got, = curved({"T1": trace(2.5, 0.2, 5, 40)}, WALL, SCALE)
    (x0, y0), (x1, _) = on(2.5, 0), on(2.7, 0)
    lean = 0.4
    wall = (((x0 + lean, y0 - 1), (x0 + 40 * lean, y0 - 40)), ((x1 + lean, y0 - 1), (x1 + 40 * lean, y0 - 40)))
    walls, moved = run_together(got.walls, {"T9": wall}, 1.6)
    a, b = moved["T9"]
    assert math.dist(walls[0][0][0], a[0]) < 1e-9 or math.dist(walls[0][0][0], b[0]) < 1e-9
    assert g.angle_between_deg(a, wall[0]) < 1e-6 and g.angle_between_deg(*walls[0]) < PARALLEL_DEG


def test_a_straight_piece_that_two_round_walls_leave_no_length_is_met_by_no_other():
    """W1.553: three bays of 2 m round, 2 m apart, on one row. The outer faces of two meet at one point, 1.85 m up, where a piece of 100 mm was traced: each bay runs
    one end of it to that point. The third bay then divided by its length."""
    def bay(n):
        return [x for r in (2.0, 2.1) for x in arc(r, math.degrees(math.acos(1 / r)), 180 - math.degrees(math.acos(1 / r)), (AT[0] + 40 * n, AT[1]))]

    def half(n, a0, a1):
        return tuple(tuple(on(r, a, (AT[0] + 40 * n, AT[1])) for a in (a0, a1)) for r in (2.0, 2.1))
    got = curved({f"T{n}{a0}": half(n, a0, a1) for n in range(3) for a0, a1 in ((64, 90), (90, 116))}, [x for n in range(3) for x in bay(n)], SCALE)
    straight = {f"S{n}": tuple(((AT[0] + 40 * n + 19, y), (AT[0] + 40 * n + 21, y)) for y in (AT[1] + 20 * math.sqrt(r * r - 1) for r in (2.0, 2.1))) for n in (0, 1)}
    for c in got:
        straight |= run_together(c.walls, straight, 1.6)[1]
    assert len(got) == 3 and all(g.length(b) < 1e-9 and g.length(a) < 0.5 for a, b in straight.values())
    for n, (_, b) in enumerate(straight.values()):
        assert b[0] == pytest.approx((AT[0] + 40 * n + 20, AT[1] + 20 * math.sqrt(2.1 ** 2 - 1)))
