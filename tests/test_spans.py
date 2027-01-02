"""Which metres of a wall a line holds (W1.572; design: architecture/design/part-of-a-job.md, "A part of a wall"). The wall P is 6.0 m, sizes invented."""
import random
from dataclasses import replace
from itertools import pairwise

import pytest

from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import spans as sp
from bim.joblist.held import Reading
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_run_parts import G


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


def test_an_opening_in_the_middle_of_a_cut_stands_in_one_part(m):
    o = next(iter(m.openings.values()))
    w, t = m.walls[o.wall], o.offset.number + o.width.number / 2
    assert [sp.holds(w, [x], o) for x in ((0.0, t), (t, w.length))] == [False, True]
