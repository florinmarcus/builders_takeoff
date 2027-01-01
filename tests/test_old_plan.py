"""W1.529: the old plan laid over the new one in the product (bim/reader/job/old_plan.py). Its rule is that of the try (evals/old_new.py): on every drawn pair of the
try's own tests, and on many made by chance, both say the same of each wall. Every size is invented."""
from __future__ import annotations

import json
import random
from itertools import pairwise

import pytest

from bim.bimmodel import Basis, Source
from bim.bimmodel.elements import Wall
from bim.bimmodel.wall_parts import NEW, STANDS, UNCLEAR
from bim.reader.job import old_plan as op
from bim.reader.job import plan_lines as pl
from evals import old_new as on
from tests import test_old_new as tried


def held(w):
    """The same wall, as the BIM model holds it: both faces run one way, the axis between them."""
    a, b = w.faces
    (p, q), (r, s) = a, b
    mid = [((x[0] + y[0]) / 2, (x[1] + y[1]) / 2) for x, y in ((p, r), (q, s))]
    return Wall(w.id, "Ground floor", *mid, 0.1, w.external, Source("P-1", 1, ""), Basis.SCALED, None, face_a=a, face_b=b)


def both(now, before, walls):
    """What the product says, by wall: its parts, or why not; held against the try's."""
    got = op.lay([held(w) for w in walls], pl.Lines(now), pl.Lines(before))
    was = tried.lay(now, before, walls)
    assert bool(got.why_not) == bool(was.why_not) and len(got.parts) == (0 if got.why_not else len(walls))
    if got.fit and was.fit:
        assert (got.fit.turn, got.fit.share, got.fit.rival) == pytest.approx((was.fit.turn, was.fit.share, was.fit.rival)) and got.fit.move == pytest.approx(was.fit.move)
    by: dict[str, list] = {}
    for p in was.pieces:
        by.setdefault(p.wall, []).append((p.state, p.metres))
    for i, parts in got.parts.items():
        assert [(p.state, pytest.approx(p.end - p.start, abs=0.0011)) for p in parts] == by[i]
        assert parts[0].start == 0 and all(x.end == y.start for x, y in pairwise(parts)) and parts[-1].end == held(next(w for w in walls if w.id == i)).length
    return got


def test_on_every_drawn_pair_of_the_try_the_product_says_the_same(monkeypatch):
    """Each of the try's own cases is played again, with both."""
    seen, was = [], tried.lay

    def also(now, before, walls, strips=()):
        monkeypatch.setattr(tried, "lay", was)
        seen.append(both(now, before, walls))
        monkeypatch.setattr(tried, "lay", also)
        return was(now, before, walls, strips)
    monkeypatch.setattr(tried, "lay", also)
    for name, test in vars(tried).items():
        if not name.startswith("test_") or "tmp_path" in test.__code__.co_varnames[:test.__code__.co_argcount]:
            continue
        marks = [m.args for m in getattr(test, "pytestmark", []) if m.name == "parametrize"]
        if name == "test_what_is_kept_of_a_line":
            continue
        for args in marks[0][1] if marks else [()]:
            test(*(args if marks and "," in marks[0][0] else [args] if marks else ()))
    assert len(seen) > 30 and {bool(x.why_not) for x in seen} == {True, False}
    assert {p.state for x in seen for parts in x.parts.values() for p in parts} == {STANDS, NEW, UNCLEAR}


@pytest.mark.parametrize("seed", range(12))
def test_on_plans_made_by_chance_both_say_the_same(seed):
    of = random.Random(seed)
    some = [tried.wall(f"x{n}", (x := round(of.uniform(0.5, 10.5), 2), 0.15), (x, round(of.uniform(0.3, 6.5), 2)), of.choice([0.075, 0.1, 0.15])) for n in range(6)]
    new, old = [*tried.ALL, *some[:4]], [*tried.ALL, *some[2:]]
    shaky = [tuple((x + of.uniform(-0.012, 0.012), y + of.uniform(-0.012, 0.012)) for x, y in line) for line in tried.drawn(old, more=tried.furniture())]
    both(tried.drawn(new), tried.moved(shaky, (of.uniform(-9, 9), of.uniform(-9, 9)), of.choice([0, 90, 180, 270, 0.3])), new)


def test_the_numbers_are_those_of_the_try():
    assert (op.STEP_M, pl.NEAR_M, op.SURE_M, op.CROWD, pl.CROWD_M, pl.WIDE_M, pl.TURNED, op.LONG_M, op.LEAST, op.RIVAL, op.GRAIN_M, op.PEAKS) == \
        (on.STEP_M, on.NEAR_M, on.SURE_M, on.CROWD, on.CROWD_M, on.WIDE_M, on.TURNED, on.LONG_M, on.LEAST, on.RIVAL, on.GRAIN_M, on.PEAKS)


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
