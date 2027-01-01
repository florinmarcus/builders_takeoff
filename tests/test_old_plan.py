"""W1.529: the old plan laid over the new one in the product (bim/reader/job/old_plan.py). What it says of each wall on drawn pairs: `tests/test_old_new.py`, as the
try takes its rule from here. Every size is invented."""
from __future__ import annotations

import json
import random
from itertools import pairwise

import pytest

from bim.bimmodel.wall_parts import NEW, STANDS
from bim.reader.job import old_plan as op
from bim.reader.job import plan_lines as pl
from evals import old_new as on
from tests import test_old_new as tried


def held(w):
    return w.held()


@pytest.mark.parametrize("seed", range(12))
def test_on_plans_made_by_chance_the_parts_run_from_end_to_end_and_no_two_beside_each_other_say_the_same(seed):
    of = random.Random(seed)
    some = [tried.wall(f"x{n}", (x := round(of.uniform(0.5, 10.5), 2), 0.15), (x, round(of.uniform(0.3, 6.5), 2)), of.choice([0.075, 0.1, 0.15])) for n in range(6)]
    new, old = [*tried.ALL, *some[:4]], [*tried.ALL, *some[2:]]
    shaky = [tuple((x + of.uniform(-0.012, 0.012), y + of.uniform(-0.012, 0.012)) for x, y in line) for line in tried.drawn(old, more=tried.furniture())]
    got = op.lay([held(w) for w in new], pl.Lines(tried.drawn(new)), pl.Lines(tried.moved(shaky, (of.uniform(-9, 9), of.uniform(-9, 9)), of.choice([0, 90, 180, 270, 0.3]))))
    assert len(got.parts) == (0 if got.why_not else len(new))
    for w in new if got.parts else ():
        parts = got.parts[w.id]
        assert parts[0].start == 0 and all(x.end == y.start and x.state != y.state for x, y in pairwise(parts)) and parts[-1].end == held(w).length


def test_the_numbers_are_those_that_were_tried():
    """98.7% right on 8 floors was measured with these (W1.521). Another number is another rule, and is measured first."""
    assert (op.STEP_M, pl.NEAR_M, op.SURE_M, op.CROWD, pl.CROWD_M, pl.WIDE_M, pl.TURNED, op.LONG_M, op.LEAST, op.RIVAL, op.GRAIN_M, op.PEAKS, op.OWN_PLAN) == \
        (0.1, 0.05, 0.015, 6, 0.5, 0.15, 3.0, 0.5, 1 / 3, 0.9, 0.3, 12, 0.5)


def test_where_it_does_not_fit_no_wall_gets_a_part():
    other = [tried.wall("a", (0, 9.1), (6.4, 9.1), 0.25), tried.wall("b", (0, 0), (6.4, 0), 0.25), tried.wall("c", (0, 0), (0, 9.1), 0.25)]
    got = op.lay([held(w) for w in tried.ALL], pl.Lines(tried.drawn(tried.ALL)), pl.Lines(tried.moved(tried.drawn(other, {}))))
    assert got.why_not and got.parts == {}
    assert op.lay([], pl.Lines([]), pl.Lines([])).why_not == "no wall is held on it"
    assert "a picture" in op.lay([held(w) for w in tried.ALL], pl.Lines(tried.drawn(tried.ALL)), pl.Lines([])).why_not


def test_the_lines_of_a_sheet_are_those_that_the_try_read(tmp_path):
    run, old = tried.made(tmp_path)
    said = json.loads(old.read_text())["P-901"]["Ground floor"]
    for pdf in (run / "floors" / "ground-floor" / "k" / "plan.pdf", tmp_path / "old.pdf"):
        for box in (said["box_mm"], [60, 100, 200, 240]):
            assert pl.of_sheet(pdf, 1, box, 50).all == on.sheet(pdf, 1, box, 50)[0].all != []


@pytest.mark.parametrize("turned", [False, True])
def test_the_parts_run_from_the_start_of_the_wall(turned):
    """An extension: the wall stands for its first 11 m of 15, whichever end it starts at."""
    wide = [tried.wall("N", (0, 7.0), (15.0, 7.0), 0.3, True), tried.wall("S", (0, 0), (15.0, 0), 0.3, True), tried.OUT[2], tried.wall("E", (15.0, 0), (15.0, 7.0), 0.3, True), *tried.INSIDE]
    walls = [on.Wall(w.id, tuple((b, a) for a, b in w.faces)) if turned else w for w in wide]
    n = op.lay([held(w) for w in walls], pl.Lines(tried.drawn(wide)), pl.Lines(tried.moved(tried.drawn(tried.ALL)))).parts["N"]
    assert [p.state for p in n] == ([NEW, STANDS] if turned else [STANDS, NEW]) and n[0].end == pytest.approx(4.0 if turned else 11.0, abs=0.2)
