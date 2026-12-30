"""An outline that touches itself, made into plain ones (W1.420). Every size is invented."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis, HoleIn, Source
from bim.bimmodel import geometry as g
from bim.bimmodel.hole_rules import bad_hole_geometry
from bim.bimmodel.outlines import simple

BOX = ((0, 0), (3, 0), (3, 2), (0, 2))


def bad(ring):
    return bad_hole_geometry(HoleIn("First floor", ring, Source("A1", 1, "drawn"), Basis.ASSUMED))


def area(ring):
    return g.shoelace_area(list(ring))


def test_a_plain_outline_stays_as_it_is():
    assert simple(BOX) == [BOX]


@pytest.mark.parametrize("ring", [
    ((0, 0), (3, 0), (3, 2), (1.5, 2), (1.5, 2.4), (1.5, 2), (0, 2)),               # out and back over itself
    ((0, 0), (3, 0), (3, 2), (1.5, 2), (1.5, 1.4), (1.5, 2), (0, 2)),               # the same, inwards
    ((0, 0), (3, 0), (3, 2), (1.5, 2), (1.502, 2.4), (1.498, 2), (0, 2)),           # not to the hair
    ((0, 0), (3, 0), (3, 2), (1.5, 2), (1.45, 2.1), (1.55, 2.1), (1.5, 2), (0, 2)),   # round a corner of a post, and through one point
])
def test_a_spur_goes(ring):
    (out,) = simple(ring)
    assert not bad(out) and area(out) == pytest.approx(6.0, abs=0.01)


def test_two_places_that_meet_in_a_point_are_two():
    out = simple(((0, 0), (2, 0), (2, 1), (3, 1), (3, 2), (2, 2), (2, 1), (0, 1)))
    assert sorted(area(x) for x in out) == [pytest.approx(1), pytest.approx(2)] and not any(map(bad, out))


def test_nothing_left_is_nothing():
    assert simple(((0, 0), (1, 0), (2, 0))) == [] and simple(((0, 0), (1, 0))) == []
