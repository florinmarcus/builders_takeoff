"""Which metres of a wall a line holds (W1.572; design: architecture/design/part-of-a-job.md, "A part of a wall"). The wall P is 6.0 m, sizes invented."""
import random
from dataclasses import replace
from itertools import pairwise

import pytest

from bim.bimmodel import Basis, BimModel, OpeningIn, Source, StoreyIn, Value, WallIn
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import spans as sp
from bim.joblist.held import Reading
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_run_parts import G

SRC = Source("drawn", 1, "by the test")


@pytest.fixture(scope="module")
def m():
    return hh.hold([Reading(G, d.ground(), d.doors(d.door(1, "P", (5.05, 1.5)), d.door(2, "P", (5.05, 4.0))), 50, "P-1", seen=(HIGH,))]).model


def test_what_is_in_both_and_those_that_meet_are_one():
    assert sp.common([(0.0, 2.0), (3.0, 6.0)], [(1.0, 4.0)]) == ((1.0, 2.0), (3.0, 4.0))
    assert sp.common([(0.0, 2.0)], [(2.0, 4.0)]) == () and sp.joined([(2.0, 4.0), (0.0, 2.0), (5.0, 6.0)]) == ((0.0, 4.0), (5.0, 6.0))


@pytest.mark.parametrize("seed", range(30))
def test_the_parts_of_a_wall_make_up_its_length_its_areas_and_its_openings_each_once(m, seed):
    """Cut anywhere, also through a door: each part loses its own piece of it, and names it."""
    by = random.Random(seed)
    w = next(w for w in m.walls.values() if not w.external and w.length > 5.9)
    cuts = [0.0, *sorted(by.uniform(0.0, w.length) for _ in range(by.randint(1, 4))), w.length]
    of = [{w.id: ((a, b),)} for a, b in pairwise(cuts)]
    got, all_ = [li.parts_of_walls(m, x) for x in of], li.inside_walls(m, [w.id])
    assert sum(map(sp.length, of)) == pytest.approx(w.length) and {i for x in got for i in x.doors} == {*all_.doors} and len(all_.doors) == 2
    assert all(bool(x.doors) == (x.off > 0) for x in got) and sum(sp.share(w, x[w.id], m.openings[all_.doors[0]]) for x in of) == pytest.approx(1.0)
    assert (sum(x.gross for x in got), sum(x.off for x in got)) == pytest.approx((all_.gross, all_.off)) and all_.off > 0


@pytest.mark.parametrize(("offset", "shares"), [(-0.1, [1.0, 0.0]), (5.3, [0.0, 1.0]), (-1.0, [1.0, 0.0]), (6.2, [0.0, 1.0]), (2.55, [0.5, 0.5])])
def test_an_opening_past_the_end_of_the_middle_line_goes_whole_with_that_end(m, offset, shares):
    """A face may run past the wall's middle line, as at a corner, and a door with it (`rules.opening_in_wall`)."""
    o = next(iter(m.openings.values()))
    w = m.walls[o.wall]
    o = replace(o, offset=replace(o.offset, number=offset), width=replace(o.width, number=0.9))
    assert [sp.share(w, [x], o) for x in ((0.0, 3.0), (3.0, w.length))] == pytest.approx(shares)


def longer(model, i, by):
    """The wall with its middle line run on at both ends, as where it meets others: then its faces are shorter than it."""
    w = model.walls[i]
    model._walls[i] = replace(w, start=(w.start[0] - by / 2, w.start[1]), end=(w.end[0] + by / 2, w.end[1]))
    return model.walls[i]


def mitred(by):
    """A model with one inside wall whose faces may be shorter than its middle line, or longer, at either end, and doors on it, one as wide or as high as it goes."""
    long, high, thick = by.uniform(1.1, 4.0), 2.4, 0.3
    a0, a1, b0, b1 = (by.choice([0.0, 0.0, by.uniform(-0.12, 0.12)]) for _ in range(4))
    model = BimModel()
    assert model.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), Value(2.4, Basis.DIMENSIONED), SRC)).accepted
    got = model.add_wall(WallIn("00", ((a0, 0.0), (long + a1, 0.0)), ((b0, thick), (long + b1, thick)), False, SRC, Basis.SCALED, height=Value(high, Basis.DIMENSIONED), status="existing", own_wall=True))
    assert got.accepted, got
    w, at = longer(model, got.id, by.choice([0.0, 0.0, 0.1, 0.2])), -0.1
    while at < w.length:
        wide = by.choice([0.8, 0.9, 1.5, w.length])
        on = OpeningIn(got.id, "door", Value(at, Basis.SCALED), Value(0.0, Basis.SCALED), Value(wide, Basis.SCALED), Value(by.choice([2.0, 2.1, 2.4]), Basis.SCALED), SRC, status="existing")
        at += wide + by.uniform(0.0, 1.0) if model.add_opening(on).accepted else 0.05
    return model, w


@pytest.mark.parametrize("seed", range(400))
def test_the_parts_make_up_any_wall_to_the_square_millimetre_and_none_is_below_zero(seed):
    """The test that ends it (the architect, W1.580): random walls, mitred ones with them, random doors, and cuts anywhere or at a door's very edge."""
    by = random.Random(seed)
    model, w = mitred(by)
    assert model.openings
    edges = [t for o in model.openings.values() for t in sp.along(w, o)]
    cuts = sorted({0.0, w.length, *(by.choice([*edges, by.uniform(0, w.length)]) for _ in range(by.randint(1, 5)))})
    spans = [[] for _ in range(by.randint(1, 3))]             # of each kind, the stretches it has anywhere along the wall
    for s in pairwise(cuts):
        by.choice(spans).append(s)
    parts = [li.parts_of_walls(model, {w.id: sp.joined(s)}) for s in spans if s]
    all_ = li.inside_walls(model, [w.id])
    assert all_.gross - all_.off >= -1e-9                     # a whole wall is never below zero: an opening is cut to its faces
    assert sum(x.gross for x in parts) == pytest.approx(all_.gross, abs=1e-6) and sum(x.gross - x.off for x in parts) == pytest.approx(all_.gross - all_.off, abs=1e-6)
    assert all(x.gross - x.off >= -1e-9 and x.off >= -1e-9 for x in parts)
    for o in model.openings.values():
        for s, x in zip([s for s in spans if s], parts, strict=True):
            assert (o.id in x.doors) == (sp.share(w, sp.joined(s), o) > 0)


def test_the_wall_of_the_review_makes_up_its_net():
    """Middle line 1.2 m, both faces 1.0, a door of 0.9 x 2.1 m, cut at the door's edges: 0.51 m2 are left of the whole, and of the parts together."""
    model = BimModel()
    assert model.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), Value(2.4, Basis.DIMENSIONED), SRC)).accepted
    i = model.add_wall(WallIn("00", ((0.0, 0.0), (1.0, 0.0)), ((0.0, 0.3), (1.0, 0.3)), False, SRC, Basis.SCALED, height=Value(2.4, Basis.DIMENSIONED), status="existing", own_wall=True)).id
    w = longer(model, i, 0.2)
    assert model.add_opening(OpeningIn(i, "door", Value(0.1, Basis.SCALED), Value(0.0, Basis.SCALED), Value(0.9, Basis.SCALED), Value(2.1, Basis.SCALED), SRC, status="existing")).accepted
    door, rest = (li.parts_of_walls(model, {i: x}) for x in (((0.1, 1.0),), ((0.0, 0.1), (1.0, w.length))))
    assert w.length == pytest.approx(1.2) and (door.gross - door.off, rest.gross - rest.off) == pytest.approx((0.0, 0.51)) and door.gross + rest.gross == pytest.approx(2.4)
    assert not rest.doors and "less 0.09 m2 for its share of the openings in this wall" in rest.less


def test_a_wall_held_whole_is_whole_whatever_its_last_decimal(m):
    w = next(w for w in m.walls.values() if not w.external)
    almost = ((0.0, w.length - 4e-16),)
    assert sp.parts(m, {w.id: almost}) == () and sp.is_whole(w, almost) and not sp.is_whole(w, ((0.0, w.length - 0.001),))


def test_an_opening_in_the_middle_of_a_cut_stands_in_one_part(m):
    o = next(iter(m.openings.values()))
    w, t = m.walls[o.wall], o.offset.number + o.width.number / 2
    assert [sp.holds(w, [x], o) for x in ((0.0, t), (t, w.length))] == [False, True]
