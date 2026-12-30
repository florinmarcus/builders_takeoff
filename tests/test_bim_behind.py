"""What is behind a stretch of an outside wall, in the BIM model (W1.408; architecture/design/roof-space.md). A box 10 x 8 m outside, walls 0.3 m thick, drawn by hand."""
from __future__ import annotations

import pytest

from bim.bimmodel import (
    BackingIn,
    Basis,
    BimModel,
    OpeningIn,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.bimmodel import quantities as qty

S, SRC = "First floor", Source("P-1", 1, "drawn by the test")
OUT, IN = [(0, 0), (10, 0), (10, 8), (0, 8)], [(0.3, 0.3), (9.7, 0.3), (9.7, 7.7), (0.3, 7.7)]


def house(close=True, window=False, turn=()):
    """W1 south, W2 east, W3 north, W4 west; W5 inside. `turn`: the walls offered the other way round."""
    m = BimModel()
    q = m.ask("how high?", S, (S,)).id
    none = Value(None, Basis.MISSING, q)
    assert m.add_storey(StoreyIn(S, none, none, SRC)).accepted
    for k in range(4):
        faces = [(float(a[k][0]), float(a[k][1])) for a in (OUT, IN)], [(float(a[(k + 1) % 4][0]), float(a[(k + 1) % 4][1])) for a in (OUT, IN)]
        a, b = ((faces[0][i], faces[1][i]) if k not in turn else (faces[1][i], faces[0][i]) for i in (0, 1))
        assert m.add_wall(WallIn(S, a, b, True, SRC, Basis.SCALED)).accepted
    assert m.add_wall(WallIn(S, ((5.0, 0.3), (5.0, 7.7)), ((5.1, 0.3), (5.1, 7.7)), False, SRC, Basis.SCALED, height=none, status_question=q, type_question=q)).accepted
    if window:
        assert m.add_opening(OpeningIn("W1", "window", Value(2.0, Basis.SCALED), none, Value(1.0, Basis.SCALED), none, SRC, status_question=q)).accepted
    if close:
        assert m.close_storey(S).accepted
    return m


def back(wall="W1", start=0.0, end=3.0, behind="roof space", basis=Basis.BY_EYE, question=None):
    return BackingIn(wall, start, end, behind, SRC, basis, question)


def refused(m, b):
    was = m.snapshot()
    got = m.add_backing(b)
    assert not got.accepted and m.snapshot() == was
    return got.rule


@pytest.mark.parametrize(("b", "rule"), [
    (back("W9"), "wall-unknown"), (back(behind="a loft"), "bad-geometry"), (back(start=3.0), "bad-geometry"), (back(end=float("nan")), "bad-geometry"),
    (back("W5"), "behind-on-outside"), (back(start=-0.1), "behind-in-wall"), (back(end=10.5), "behind-in-wall"),
    (back(behind="not said"), "behind-not-said"), (back(basis=Basis.MISSING, question="Q1"), "behind-not-said"),
    (back(behind="not said", basis=Basis.MISSING), "basis-unanswered"), (back(behind="not said", basis=Basis.MISSING, question="Q77"), "basis-unanswered"),
])
def test_what_is_wrong_is_refused_and_changes_nothing(b, rule):
    assert refused(house(), b) == rule


def test_two_stretches_may_meet_and_may_not_share():
    m = house()
    assert m.add_backing(back()).id == "B1" and m.add_backing(back(start=3.0, end=5.0, behind="open air")).accepted
    assert refused(m, back(start=4.9, end=6.0)) == "behind-in-wall"


def test_no_roof_space_behind_a_window():
    m = house(window=True)
    assert refused(m, back()) == "behind-window"
    assert m.add_backing(back(behind="open air")).accepted and m.add_backing(back(start=3.0, end=6.0)).accepted


def test_a_window_added_after_the_stretch_is_refused_too():
    """On a storey not closed yet: the rule holds whichever comes last. A door may stand there, and a window past the stretch or before open air."""
    m = house(close=False)
    none = Value(None, Basis.MISSING, "Q1")

    def hole(at, kind="window"):
        return OpeningIn("W1", kind, Value(at, Basis.SCALED), none, Value(1.0, Basis.SCALED), none, SRC, status_question="Q1")
    assert m.add_backing(back(end=3.0)).accepted and m.add_backing(back(start=3.0, end=6.0, behind="open air")).accepted
    was = m.snapshot()
    got = m.add_opening(hole(2.5))
    assert (got.accepted, got.rule, got.nearby) == (False, "behind-window", ("B1",)) and m.snapshot() == was
    assert m.add_opening(hole(3.0)).accepted and m.add_opening(hole(0.5, "door")).accepted


def test_a_wall_with_nothing_said_is_as_before():
    m = house()
    assert qty.to_roof_space(m, S) == (0.0, 0.0)
    m.add_backing(back(behind="open air"))
    m.add_backing(back("W2", behind="not said", basis=Basis.MISSING, question="Q1"))
    assert qty.to_roof_space(m, S) == (0.0, 0.0)


@pytest.mark.parametrize("turn", [(), (0, 1, 2, 3), (0, 2)])
def test_the_whole_ring_to_the_roof_space_is_the_whole_ring(turn):
    m = house(turn=turn)
    for i in ("W1", "W2", "W3", "W4"):
        assert m.add_backing(back(i, 0.0, m.walls[i].length)).accepted
    assert qty.to_roof_space(m, S) == pytest.approx((34.8, 36.0))
    assert (qty.centre_line(m, S).number, qty.outer_girth(m, S).number) == pytest.approx((34.8, 36.0))


@pytest.mark.parametrize("turn", [(), (0, 1, 2, 3)])
@pytest.mark.parametrize("cut", [1.0, 4.0])
def test_a_stretch_to_a_wall_s_end_runs_to_the_corner_and_the_rest_adds_up(turn, cut):
    """The south wall, cut `cut` m from its west end: by hand, 9.7 m along the middle and 10.0 m outside."""
    west, east = house(turn=turn), house(turn=turn)
    long, at = west.walls["W1"].length, west.walls["W1"].start[0]
    s = abs(cut - at)
    parts = ((0.0, s), (s, long)) if at < 5 else ((s, long), (0.0, s))
    assert west.add_backing(back(start=parts[0][0], end=parts[0][1])).accepted and east.add_backing(back(start=parts[1][0], end=parts[1][1])).accepted
    assert qty.to_roof_space(west, S) == pytest.approx((cut - 0.15, cut)) and qty.to_roof_space(east, S) == pytest.approx((9.85 - cut, 10.0 - cut))


def test_walls_that_do_not_close_are_measured_along_themselves():
    m = house(close=False)
    m.add_backing(back(start=1.0, end=3.5))
    assert qty.to_roof_space(m, S) == pytest.approx((2.5, 2.5))
