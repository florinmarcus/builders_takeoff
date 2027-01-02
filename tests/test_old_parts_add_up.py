"""W1.529: under each length of walls of the draft, "stands", "new" and "not clear" add up to that length, whatever moved it on the way to the draft (design:
architecture/design/bim-model-old-walls.md, "In the run and the draft"). The house of `tests/test_shared_sides.py`, 8.0 x 6.0 m inside; every size invented."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import WallPart
from bim.bimmodel import quantities as qty
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import old_walls as ow
from bim.joblist.held import Reading
from bim.run import listing
from bim.run.listing import Storey
from tests import joblist_house as d
from tests.test_ring_questions import butted
from tests.test_run_parts import G, tagged
from tests.test_shared_sides import (
    OUT,
    ROUND,
    SHARED,
    SHARED_ROUND,
    model,
    said,
    split,
)

LENGTHS = (OUT, ROUND, SHARED, SHARED_ROUND, li.INSIDE_WALL)


def read(ground, new=("E",)):
    """The ground floor as read, with its old plan: the walls called `new` are new, of each other one the first 0.5 m stand, the next 0.5 m are not clear,
    and the rest stands."""
    r = Reading(G, ground, tagged(1, 1.5), 50, "P-1")
    h = hh.hold([r])
    of = []
    for i, w in h.model.walls.items():
        is_new = i in {h.ids[G, n] for n in new if (G, n) in h.ids}
        parts = (WallPart(0.0, w.length, "new"),) if is_new else (WallPart(0.0, 0.5, "stands"), WallPart(0.5, 1.0, "not clear"), WallPart(1.0, w.length, "stands"))
        of.append((w.face_a, w.face_b, parts))
    return replace(r, old=ow.OldWalls(ow.Source("old.pdf", 1, "the old plan"), "", tuple(of)))


def draft(ground, shared=None, new=("E",), all_new=False):
    of = [Storey(G, read(ground, new), told={"shared": shared})]
    return {x.line.item: x.line for x in listing.draft(of, listing.works(of, {}), all_new=all_new).lines if x.line.item in LENGTHS}


def whole(x):
    return x.of_it.stands + x.of_it.new + x.of_it.unclear


@pytest.mark.parametrize("ground", [d.ground, butted])
def test_with_no_shared_side_they_make_up_every_length(ground):
    got = draft(ground())
    assert set(got) == {OUT, ROUND, li.INSIDE_WALL} and all(whole(x) == pytest.approx(x.quantity, abs=0.001) for x in got.values())
    assert got[OUT].of_it.new == pytest.approx(6.3, abs=0.002) and got[ROUND].of_it.new == pytest.approx(6.6, abs=0.002)


@pytest.mark.parametrize("ground", [d.ground, butted])
@pytest.mark.parametrize("which", ["E", "W"])
def test_of_a_semi_with_one_whole_side_shared_each_line_has_the_parts_of_its_own_walls(ground, which):
    """The east wall is new. Shared, it is all of the shared line, and nothing of the outside length is new; with the west one shared it stays in that."""
    got = draft(a := ground(), said(a, which))
    assert set(got) == {*LENGTHS} and all(whole(x) == pytest.approx(x.quantity, abs=0.001) for x in got.values())
    new = {i: round(x.of_it.new, 2) for i, x in got.items()}
    assert new == ({OUT: 0, ROUND: 0, SHARED: 6.3, SHARED_ROUND: 6.6, li.INSIDE_WALL: 0} if which == "E" else {OUT: 6.3, ROUND: 6.6, SHARED: 0, SHARED_ROUND: 0, li.INSIDE_WALL: 0})
    some = "the old plan does not say whether it stands already"
    assert (some in got[SHARED].how) is (which == "W") and some in got[OUT].how and sum(d_.kind == "some_there" for d_ in got[SHARED].doubts) == (which == "W")


def test_with_a_part_of_a_side_shared_neither_line_is_told_apart_and_both_say_why():
    """Nobody knows which 4 m of the east wall it is."""
    got = draft(a := d.ground(), said(a, ("E", 4.0)))
    for i in (OUT, ROUND, SHARED, SHARED_ROUND):
        assert got[i].of_it is None and "not told apart by the old plan, as only a part of side 1 is shared" in got[i].how
        assert any(x.kind == "some_there" for x in got[i].doubts)
    assert whole(got[li.INSIDE_WALL]) == pytest.approx(got[li.INSIDE_WALL].quantity)


def test_with_a_part_of_a_side_not_of_this_home_the_line_says_that_and_not_shared():
    a = d.ground()
    its = said(a, ("E", 4.0))
    got = draft(a, replace(its, sides=None, not_home=its.sides))
    for i in (OUT, ROUND):
        assert "not told apart by the old plan, as only a part of side 1 is not of this home" in got[i].how and "is shared" not in got[i].how


def test_a_wall_that_an_answer_took_off_a_line_takes_its_parts_along_and_another_number_has_none():
    """As `answers._looked` takes walls off, and `compare` puts in the second reading's number."""
    h = hh.hold([read(d.ground())])
    (x,) = (x for x in li.lines(h) if x.item == li.INSIDE_WALL)
    two = replace(x, quantity=x.quantity - 2.0)
    (as_is, other, less) = ow.on_lines([x, two, replace(x, elements=(), quantity=0.0)], {G: (h.model, h.old[G])})
    assert whole(as_is) == pytest.approx(x.quantity) and other.of_it is less.of_it is None and "not told apart by the old plan" in other.how
    a = d.ground()
    some = [w for w in h.model.walls.values() if w.external]
    line = next(y for y in li.lines(h) if y.item == OUT)
    (open_,) = ow.on_lines([replace(line, elements=tuple(w.id for w in some[:2]), quantity=99.0)], {G: (h.model, h.old[G])})
    assert open_.of_it is None and a


@pytest.mark.parametrize("ground", [d.ground, butted, lambda: split(d.ground(), 3.0), lambda: split(d.ground(), 3.0, 0.1), lambda: split(butted(), 3.0)])
def test_each_walls_parts_make_up_its_own_share_of_the_ring(ground):
    """One rule says which wall a piece of the way round belongs to: `ring_parts`, which the shared sides go by."""
    a = ground()
    m = model(a)
    ow.hold(m, G, read(a, ()).old)
    assert m.is_closed(G)
    for i, (middle, outer) in qty.ring_parts(m, G).items():
        for by, want in ((qty.centre_line_by_state(m, G, (i,)), middle), (qty.outer_girth_by_state(m, G, (i,)), outer)):
            assert sum(by.values()) == pytest.approx(want, abs=1e-6)
