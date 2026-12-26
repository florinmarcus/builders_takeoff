"""Gaps the AI calls "already closed" that still stand open (W1.250, P290). Each case is a small drawn plan in metres."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel.regions import (
    ClosingLine,
    Pier,
    body_of,
    empty_regions,
    free_ends,
)
from bim.reader.job.left_open import left_open
from bim.reader.job.open_lines import fits


def plan(short, *, lines=(), piers=(), since=None, alone=None):
    """A 6 x 4 m box, and an inside wall 0.1 m thick up its middle that stops `short` of the top wall; `since`: a body held after the gap was seen;
    `alone`: ask of this point instead, a wall's end with no wall ahead."""
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    source, missing = Source("made up", 1, "drawn by code"), Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", missing, missing, source))
    for a, b, outside in ((((-0.2, -0.2), (6.2, -0.2)), ((-0.2, 0), (6.2, 0)), True),
                          (((-0.2, 4), (6.2, 4)), ((-0.2, 4.2), (6.2, 4.2)), True),
                          (((-0.2, 0), (-0.2, 4)), ((0, 0), (0, 4)), True), (((6, 0), (6, 4)), ((6.2, 0), (6.2, 4)), True),
                          (((2.95, 0), (2.95, 4 - short)), ((3.05, 0), (3.05, 4 - short)), False)):
        assert model.add_wall(WallIn(storey="00", face_a=a, face_b=b, external=outside, status="existing", height=missing,
                                     basis=Basis.SCALED, source=source)).accepted
    walls, piers = list(model.walls.values()), [Pier(f"P{i}", p) for i, p in enumerate(piers)]
    (end,) = [e for e in free_ends(walls) if e.wall == "W5"]
    solids = [*(body_of(w) for w in walls), *(p.corners for p in piers)]
    return left_open((alone, None) if alone else (end.start, end.end), empty_regions(walls, lines, piers), [*solids, since] if since else solids)


def box(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


@pytest.mark.parametrize("short", [0.06, 0.174, 0.9])
def test_two_rooms_that_run_together_through_a_gap_are_told(short):
    assert plan(short) == (0,)                                 # one space, both rooms in it


def test_a_pier_that_fills_the_gap_closes_it():
    assert plan(0.4, piers=[box(2.9, 3.6, 3.1, 4)]) is None


def test_a_pier_at_the_wall_end_with_a_way_past_it_leaves_the_gap_open():
    assert plan(0.9, piers=[box(2.9, 3.1, 3.1, 3.5)]) == (0,)


def test_a_wall_run_on_through_the_gap_since_closes_it():
    assert plan(0.4, piers=[box(2.95, 3.5, 3.05, 4)], since=box(2.95, 0, 3.05, 4)) is None


def test_an_edge_along_the_gap_closes_it():
    assert plan(0.4, lines=[ClosingLine((3, 3.6), (3, 4), "open", "G9")]) is None


def test_a_line_across_the_gap_does_not_close_it():
    # an edge from side wall to side wall, square to the gap: both spaces run past the wall's end
    assert plan(0.9, lines=[ClosingLine((0, 3.5), (6, 3.5), "open", "G9")]) == (0, 1)


def test_the_next_wall_far_ahead_leaves_it_open_all_the_same():
    assert plan(3.0) == (0,)


@pytest.mark.parametrize("at, touched, why", [
    ((3, 1), (0,), "the inside wall's own end: the room it stands in"),
    ((1, 2), (0,), "in the middle of a room"),
    ((-1, 2), (), "outside every space and every body: asked, no room marked"),
    ((-0.1, 2), None, "deep in a wall held since: closed"),
])
def test_an_end_with_no_wall_ahead_touches_what_it_stands_in(at, touched, why):
    assert plan(3.0, alone=at) == touched, why


def test_an_end_with_no_wall_ahead_in_a_pier_is_closed():
    assert plan(3.0, piers=[box(2.8, 0.9, 3.2, 1.3)], alone=(3, 1.05)) is None


@pytest.mark.parametrize("area, printed, said", [(9.5, None, False), (9.5, 10.0, True), (9.49, 10.0, False), (9.5, 4.7, False)])
def test_only_a_printed_area_that_fits_within_5_percent_keeps_the_room_sure(area, printed, said):
    assert fits(area, printed) is said
