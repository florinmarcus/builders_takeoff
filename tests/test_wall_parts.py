"""W1.529: which part of a held wall stands, is new, or is not clear (bim/bimmodel/wall_parts.py). Every size is invented."""
from __future__ import annotations

import pytest

from bim.bimmodel import (
    Basis,
    BimModel,
    Source,
    StoreyIn,
    Value,
    WallIn,
    WallPart,
    WallPartsIn,
)
from bim.bimmodel import quantities as qty

OLD, PLAN, G = Source("P-002", 1, "the old plan laid over the new one"), Source("P-101", 1, "scaled"), "Ground floor"
S, N, U = "stands", "new", "not clear"


def house(thick=(0.3, 0.3, 0.3, 0.3), wide=10.0, deep=8.0, turned=False):
    """A box by its middle lines, closed, each wall with its own thickness, and one wall inside. `turned`: every wall drawn from its other end."""
    m = BimModel()
    m.add_storey(StoreyIn(G, Value(0.0, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), PLAN))
    c = [(0.0, 0.0), (wide, 0.0), (wide, deep), (0.0, deep)]
    for n, t in enumerate(thick):
        add(m, c[n], c[(n + 1) % 4], t, True, turned)
    add(m, (4.0, 0.15), (4.0, deep - 0.15), 0.1, False, turned)
    got = m.close_storey(G)
    assert got.accepted, got
    return m


def add(m, a, b, t, external, turned=False, thick=None):
    a, b = (b, a) if turned else (a, b)
    n = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    u = (-(b[1] - a[1]) / n * t / 2, (b[0] - a[0]) / n * t / 2)
    got = m.add_wall(WallIn(G, *(((a[0] + s * u[0], a[1] + s * u[1]), (b[0] + s * u[0], b[1] + s * u[1])) for s in (1, -1)), external, PLAN, Basis.SCALED, height=None if external else Value(2.4, Basis.DIMENSIONED), status=None if external else "existing",
                            thickness=thick))
    assert got.accepted, got


def parts(m, wall, *cuts):
    """`cuts`: (to, state), from the wall's start."""
    at, out = 0.0, []
    for end, state in cuts:
        out.append(WallPart(at, end, state))
        at = end
    return m.add_wall_parts(WallPartsIn(wall, tuple(out), OLD))


def test_the_parts_of_a_wall_are_held_and_nothing_else_changes():
    m = house()
    before, walls, girth = m.snapshot(), m.walls, qty.outer_girth(m, G)
    assert parts(m, "W1", (6.0, S), (10.0, N)).accepted
    assert [(p.start, p.end, p.state) for p in m.wall_parts["W1"].parts] == [(0.0, 6.0, S), (6.0, 10.0, N)] and m.wall_parts["W1"].source == OLD
    assert m.walls == walls and m.walls["W1"].status is None and qty.outer_girth(m, G) == girth and m.snapshot() != before


@pytest.mark.parametrize("wall, given, why", [
    ("W1", [(0.0, 4.0, S), (4.5, 10.0, N)], "starts at 4.500 m, and the one before it ends at 4.000 m"),
    ("W1", [(0.0, 6.0, S), (5.0, 10.0, N)], "starts at 5.000 m"), ("W1", [(0.0, 9.0, S)], "end at 9.000 m, and the wall at 10.000 m"),
    ("W1", [(0.0, 10.2, S)], "end at 10.200 m"), ("W1", [(0.5, 10.0, S)], "starts at 0.500 m"), ("W1", [(0.0, 6.0, S), (6.0, 6.0, N), (6.0, 10.0, S)], "has no length"),
    ("W1", [(0.0, 6.0, S), (6.0, 5.0, N), (5.0, 10.0, S)], "has no length"), ("W1", [(0.0, 10.0, "existing")], "'existing'"), ("W1", [], "no parts"),
    ("W1", [(0.0, float("nan"), S)], "no place"), ("W9", [(0.0, 10.0, S)], "No wall W9")])
def test_parts_that_do_not_make_up_the_wall_are_refused_and_nothing_is_held(wall, given, why):
    m = house()
    before = m.snapshot()
    got = m.add_wall_parts(WallPartsIn(wall, tuple(WallPart(*p) for p in given), OLD))
    assert not got.accepted and why in got.message and m.snapshot() == before


def test_a_second_record_of_a_wall_and_one_with_no_source_are_refused():
    m = house()
    assert parts(m, "W1", (10.0, S)).accepted
    got = parts(m, "W1", (10.0, N))
    assert not got.accepted and "already" in got.message and m.wall_parts["W1"].parts[0].state == S
    assert not m.add_wall_parts(WallPartsIn("W2", (WallPart(0.0, 8.0, S),), Source("", 1, ""))).accepted


def total(x):
    return sum(x.values())


def test_where_no_part_is_held_nothing_is_said_and_a_wall_with_none_among_others_is_not_clear():
    m = house()
    assert qty.centre_line_by_state(m, G) is qty.outer_girth_by_state(m, G) is qty.walls_by_state(m, ["W5"]) is None
    parts(m, "W1", (10.0, S))
    assert qty.centre_line_by_state(m, G) == {S: 10.0, N: 0.0, U: 26.0}
    assert qty.walls_by_state(m, ["W5"]) is None


@pytest.mark.parametrize("turned", [False, True])
def test_each_length_in_its_three_parts_and_the_corner_goes_with_its_own_wall(turned):
    """10 x 8 m by the middle, walls of 0.3 m: 36 m along the middle, 37.2 m round the outside, 0.15 m more at each end of each side."""
    m = house(turned=turned)
    first, last = (4.0, 10.0) if not turned else (6.0, 10.0)                   # the part that stands is the 4 m at x = 0, whichever end the wall starts at
    parts(m, "W1", *(((first, S), (last, N)) if not turned else ((first, N), (last, S))))
    parts(m, "W2", (8.0, N))
    parts(m, "W3", (10.0, U))
    parts(m, "W4", (8.0, S))
    parts(m, "W5", (3.0, S), (7.7, N))
    assert qty.centre_line_by_state(m, G) == pytest.approx({S: 12.0, N: 14.0, U: 10.0})
    assert qty.outer_girth_by_state(m, G) == pytest.approx({S: 4.15 + 8.3, N: 6.15 + 8.3, U: 10.3})
    assert qty.walls_by_state(m, ["W5"]) == pytest.approx({S: 3.0, N: 4.7, U: 0.0})


@pytest.mark.parametrize("thick", [(0.3, 0.3, 0.3, 0.3), (0.31, 0.215, 0.35, 0.44), (0.1, 0.6, 0.1, 0.33)])
def test_the_three_make_up_the_length_of_today(thick):
    m = house(thick, 7.123, 5.077)
    for n, w in enumerate(m.walls.values()):
        parts(m, w.id, (w.length / 3, STATE[n % 3]), (w.length / 2.1, STATE[(n + 1) % 3]), (w.length, STATE[(n + 2) % 3]))
    assert total(qty.centre_line_by_state(m, G)) == pytest.approx(qty.centre_line(m, G).number, abs=1e-9)
    assert total(qty.outer_girth_by_state(m, G)) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-9)
    assert total(qty.walls_by_state(m, ["W5"])) == pytest.approx(m.walls["W5"].length, abs=1e-12)


STATE = (S, N, U)


def stepped(turned=False, thick=None):
    """The north side is half a wall of 0.5 m (W4, by x = 0) and half one of 0.3 m: 0.1 m of step at the outside face, at x = 5."""
    m = BimModel()
    m.add_storey(StoreyIn(G, Value(0.0, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), PLAN))
    thick = thick or Value(0.5, Basis.SCALED)
    if thick.number is None:
        thick = Value(None, Basis.MISSING, m.ask("thickness not read", G, ("W4",)).id)
    for a, b, t in (((0, 0), (10, 0), 0.3), ((10, 0), (10, 8), 0.3), ((10, 8), (5, 8), 0.3), ((5, 8), (0, 8), 0.5), ((0, 8), (0, 0), 0.3)):
        add(m, tuple(map(float, a)), tuple(map(float, b)), t, True, turned, thick if t == 0.5 else None)
    got = m.close_storey(G)
    assert got.accepted, got
    return m


def test_the_step_between_two_walls_in_one_line_goes_with_the_thicker_one():
    m = stepped()
    for i, w in m.walls.items():
        parts(m, i, (w.length, S if i == "W4" else N))
    got = qty.outer_girth_by_state(m, G)
    assert total(got) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-9)
    assert got[S] == pytest.approx(5.15 + 0.1)


@pytest.mark.parametrize("turned", [False, True])
def test_the_step_goes_with_the_part_at_its_own_end_of_the_thicker_wall(turned):
    """The 3 m of the thicker wall beside the step stand, and the 2 m by the corner are new, whichever end the wall is drawn from."""
    m = stepped(turned)
    for i, w in m.walls.items():
        parts(m, i, *(((w.length, U),) if i != "W4" else ((2.0, N), (5.0, S)) if turned else ((3.0, S), (5.0, N))))
    got = qty.outer_girth_by_state(m, G)
    assert (got[S], got[N]) == pytest.approx((3.0 + 0.1, 2.0 + 0.15))
    assert total(got) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-9)


def test_with_a_thickness_missing_the_outside_is_not_known_by_state_either():
    m = stepped(thick=Value(None, Basis.MISSING, "not asked yet"))
    assert qty.outer_girth(m, G).number is None and qty.outer_girth_by_state(m, G) is None
    parts(m, "W1", (10.0, S))
    assert qty.outer_girth_by_state(m, G) is None and qty.centre_line_by_state(m, G)[S] == 10.0


# ---- a ring by the walls' bodies (W1.505): its corners stand on the outer faces, and its middle is half way between outside and inside ---------------

def by_bodies(*walls):
    """Each wall by its two faces; what is known of it: from its start, `half` stands and the rest is new."""
    m = BimModel()
    m.add_storey(StoreyIn(G, Value(0.0, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), PLAN))
    for a, b in walls:
        got = m.add_wall(WallIn(G, a, b, True, PLAN, Basis.SCALED))
        assert got.accepted, got
    assert not m.close_storey(G).accepted
    got = m.close_storey(G, by_bodies=m.ask("Do they go round?", G, (G,)).id)
    assert got.accepted and m.body_ring(G), got
    return m


def across(x0, x1, y0, y1):
    return ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))


def upright(y0, y1, x0, x1):
    return ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))


EAST, NORTH, WEST = upright(0.3, 7.7, 9.7, 10.0), across(0.0, 10.0, 7.7, 8.0), upright(0.3, 7.7, 0.0, 0.3)
THICKER = by_bodies, (across(0.0, 5.0, 0.0, 0.3), across(5.0, 10.0, -0.1, 0.3), EAST, NORTH, WEST)                   # the south side steps out by 0.1 m at x = 5
RUNS_IN = by_bodies, (across(0.0, 4.0, 0.0, 0.3), upright(0.0, 3.3, 4.0, 4.3), across(4.3, 10.0, 0.0, 0.3), EAST, NORTH, WEST)          # its second wall goes 3 m on into the house


def make_up(m):
    """The three add up to both lengths of today."""
    for by, whole in ((qty.centre_line_by_state, qty.centre_line), (qty.outer_girth_by_state, qty.outer_girth)):
        assert total(by(m, G)) == pytest.approx(whole(m, G).number, abs=1e-9)


@pytest.mark.parametrize("made", [THICKER, RUNS_IN])
@pytest.mark.parametrize("one", range(5))
def test_by_bodies_too_the_three_make_up_the_lengths_of_today(made, one):
    m = made[0](*made[1])
    for n, (i, w) in enumerate(m.walls.items()):
        if n != one:                                          # one of them with no part: not clear
            parts(m, i, (w.length / 3, STATE[n % 3]), (w.length, STATE[(n + 1) % 3]))
    make_up(m)


def test_a_step_in_a_ring_by_bodies_goes_with_the_wall_whose_end_shows():
    m = THICKER[0](*THICKER[1])
    parts(m, "W2", (2.0, S), (5.0, N))                        # the thicker one, from x = 5
    for i in ("W1", "W3", "W4", "W5"):
        parts(m, i, (m.walls[i].length, U))
    got = qty.outer_girth_by_state(m, G)
    assert (got[S], got[N]) == pytest.approx((2.0 + 0.1, 3.0), abs=0.003)                       # the step; its other end, 0.4 m, is a part of the east side it stands in
    got = qty.centre_line_by_state(m, G)
    assert (got[S], got[N]) == pytest.approx(((2.1 + 2.0) / 2, (3.0 + 2.7) / 2), abs=0.003)       # inside it shows from x = 5 to 9.7
    make_up(m)


def test_what_a_wall_runs_on_into_the_house_is_in_no_part():
    """Its end shows in the line of the south side, 0.3 m, and is a part of the walls beside it there. Its 3 m inside are another wall's, and are in neither length."""
    m = RUNS_IN[0](*RUNS_IN[1])
    assert [i for i, _ in m.body_ring(G)[0].runs_in] == ["W2"]
    parts(m, "W2", (0.3, S), (3.3, N))
    for i in ("W1", "W3", "W4", "W5", "W6"):
        parts(m, i, (m.walls[i].length, U))
    assert qty.outer_girth_by_state(m, G) == pytest.approx({S: 0.0, N: 0.0, U: 36.0}, abs=0.003)
    got = qty.centre_line_by_state(m, G)
    assert (got[S], got[N]) == (0.0, 0.0)
    make_up(m)
