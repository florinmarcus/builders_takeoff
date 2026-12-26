"""Found pieces and traced walls settled into one set (W1.237). Each case is a small drawn plan in metres; the first test
shows that the BIM model refuses the same strips unsettled."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import free_ends
from bim.reader.job.settle import Strip, settle


def across(i, x0, x1, y0, y1, **more):
    """A strip that runs along x, its faces at y0 and y1."""
    return Strip(i, ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), **more)


def upright(i, y0, y1, x0, x1):
    return Strip(i, ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))


def offered(*strips):
    """The strips offered in their order: the rules that refused, and the walls held."""
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    source = Source("made up", 1, "drawn by code")
    missing = Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", missing, missing, source))
    answers = [model.add_wall(WallIn(storey="00", face_a=s.face_a, face_b=s.face_b, external=False, status="existing",
                                     height=missing, basis=Basis.SCALED, source=source)) for s in strips]
    return [a.rule for a in answers if not a.accepted], list(model.walls.values())


def box(s):
    pts = [*s.face_a, *s.face_b]
    return tuple(round(f(p[k] for p in pts), 4) for k, f in ((0, min), (0, max), (1, min), (1, max)))


LEAF = ([across("H1", 0, 6, 0, 0.1)], [across("T1", 0, 6, 0, 0.3)])
UP_TO_A_DOOR = ([across("H1", 0, 4, 0, 0.1)], [across("T1", 0, 6, 0, 0.1)])
A_DOOR_BETWEEN = ([across("H1", 0, 2.5, 0, 0.1), across("H2", 3.4, 6, 0, 0.1)], [across("T1", 0, 6, 0, 0.1)])
A_LITTLE_OFF = ([across("H1", 0, 4, 0, 0.1)], [across("T1", 0, 6, 0.04, 0.14)])


@pytest.mark.parametrize("pieces, traces", [LEAF, UP_TO_A_DOOR, A_DOOR_BETWEEN, A_LITTLE_OFF])
def test_unsettled_the_trace_is_refused_and_settled_every_wall_is_held(pieces, traces):
    assert offered(*pieces, *traces)[0] == ["no-crossing"]
    done = settle(pieces, traces)
    refused, walls = offered(*done.pieces, *done.traces)
    assert refused == []
    assert len(free_ends(walls)) == 2                                    # the run's own two ends: no gap inside it
    assert sum(w.length for w in walls) == pytest.approx(6.0)


def test_a_leaf_gives_way_to_the_whole_wall_on_its_own_faces():
    done = settle(*LEAF)
    assert done.pieces == () and [box(t) for t in done.traces] == [(0, 6, 0, 0.3)]
    assert done.gave_way == (("H1", "T1"),)


def test_both_leaves_give_way_to_one_trace():
    done = settle([across("H1", 0, 6, 0, 0.1), across("H2", 0, 6, 0.2, 0.3)], [across("T1", 0, 6, 0, 0.3)])
    assert done.pieces == () and [t.id for t in done.traces] == ["T1"]


def test_a_leaf_stays_where_the_trace_does_not_run():
    done = settle([across("H1", 0, 9, 0, 0.1)], [across("T1", 0, 6, 0, 0.3)])
    assert [box(p) for p in done.pieces] == [(6, 9, 0, 0.1)]
    assert offered(*done.pieces, *done.traces)[0] == []


def test_a_piece_keeps_its_measure_and_the_trace_fills_the_rest():
    done = settle(*UP_TO_A_DOOR)
    assert done.pieces == tuple(UP_TO_A_DOOR[0]) and [box(t) for t in done.traces] == [(4, 6, 0, 0.1)]


def test_the_door_between_two_pieces_is_filled():
    done = settle(*A_DOOR_BETWEEN)
    assert [box(t) for t in done.traces] == [(2.5, 3.4, 0, 0.1)]


def test_a_trace_a_little_off_is_set_on_the_pieces_lines():
    assert [box(t) for t in settle(*A_LITTLE_OFF).traces] == [(4, 6, 0, 0.1)]


def test_a_trace_drawn_the_other_way_round_is_the_same_wall():
    t = Strip("T1", ((6, 0.14), (0, 0.14)), ((0, 0.04), (6, 0.04)))
    assert [box(x) for x in settle(A_LITTLE_OFF[0], [t]).traces] == [(4, 6, 0, 0.1)]


def test_a_wall_that_slopes_on_the_sheet_settles_the_same():
    def turned(s, deg=33):
        c, k = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        return Strip(s.id, *[tuple((x * c - y * k, x * k + y * c) for x, y in f) for f in (s.face_a, s.face_b)])
    done = settle([turned(p) for p in A_DOOR_BETWEEN[0]], [turned(t) for t in A_DOOR_BETWEEN[1]])
    assert [round(g.length(t.face_a), 4) for t in done.traces] == [0.9]
    assert offered(*done.pieces, *done.traces)[0] == []


@pytest.mark.parametrize("gap", [0.0, 0.05])
def test_two_real_walls_side_by_side_stay_two(gap):
    """Each is found in part and each is traced whole: two whole walls, neither taken for the other."""
    y = 0.1 + gap
    pieces = [across("H1", 0, 4, 0, 0.1), across("H2", 0, 4, y, y + 0.1)]
    done = settle(pieces, [across("T1", 0, 6, 0, 0.1), across("T2", 0, 6, y, y + 0.1)])
    assert done.pieces == tuple(pieces)
    assert [box(t) for t in done.traces] == [(4, 6, 0, 0.1), (4, 6, round(y, 4), round(y + 0.1, 4))]
    assert offered(*done.pieces, *done.traces)[0] == []


def test_a_t_junction_is_not_merged():
    pieces, traces = [across("H1", 0, 6, 0, 0.1)], [upright("T1", 0.1, 3, 2, 2.1)]
    done = settle(pieces, traces)
    assert done.pieces == tuple(pieces) and done.traces == tuple(traces) and done.gave_way == ()


def test_two_walls_end_to_end_are_not_merged():
    pieces, traces = [across("H1", 0, 3, 0, 0.1)], [across("T1", 3, 6, 0, 0.1)]
    assert settle(pieces, traces).traces == tuple(traces)


def test_a_lining_beside_a_wall_stays_its_own():
    pieces, traces = [across("H1", 0, 6, 0, 0.3)], [across("T1", 0, 6, 0.3, 0.36)]
    done = settle(pieces, traces)
    assert done.pieces == tuple(pieces) and done.traces == tuple(traces) and done.gave_way == ()


def test_a_trace_inside_a_thicker_piece_adds_only_what_runs_past_it():
    done = settle([across("H1", 0, 4, 0, 0.3)], [across("T1", 0, 6, 0.1, 0.2)])
    assert [box(p) for p in done.pieces] == [(0, 4, 0, 0.3)] and [box(t) for t in done.traces] == [(4, 6, 0.1, 0.2)]


def test_a_wall_held_with_its_type_never_gives_way():
    done = settle([across("N1", 0, 4, 0, 0.1, kept=True)], [across("T1", 0, 6, 0, 0.3)])
    assert [box(p) for p in done.pieces] == [(0, 4, 0, 0.1)] and [box(t) for t in done.traces] == [(4, 6, 0, 0.3)]


def test_a_trace_all_covered_adds_nothing_and_is_named():
    done = settle([across("H1", 0, 6, 0, 0.1)], [across("T1", 1, 5, 0, 0.1)])
    assert done.traces == () and done.gave_way == (("T1", "H1"),)


def test_one_wall_traced_twice_is_one_wall():
    done = settle([], [across("T1", 0, 4, 0, 0.1), across("T2", 2, 6, 0.01, 0.11)])
    assert [box(t) for t in done.traces] == [(0, 4, 0, 0.1), (4, 6, 0, 0.1)]


def test_two_traces_cut_in_pieces_keep_apart_ids():
    done = settle([across("H1", 2, 4, 0, 0.1)], [across("T1", 0, 6, 0, 0.1)])
    assert [t.id for t in done.traces] == ["T1/1", "T1/2"]


# ---- a trace's end that runs into the wall it meets ----

@pytest.mark.parametrize("end", [0.03, 0.0, -0.008])
def test_a_trace_that_ends_inside_the_wall_it_meets_stops_at_its_face(end):
    """Drawn to the middle, the far face or a hair past it: refused as it is, held once it stops at the near face."""
    pieces, t = [across("H1", 0, 6, 0, 0.1)], upright("T1", end, 3, 2, 2.1)
    assert offered(*pieces, t)[0] == ["no-crossing"]
    done = settle(pieces, [t])
    assert [box(x) for x in done.traces] == [(2, 2.1, 0.1, 3)] and done.pieces == tuple(pieces)
    refused, walls = offered(*done.pieces, *done.traces)
    assert refused == [] and len(free_ends(walls)) == 3
    assert done.gave_way == (("T1", "H1"),)


def test_at_a_corner_one_trace_stops_at_the_other():
    done = settle([], [across("T1", 0, 4, 0, 0.1), upright("T2", 0, 3, 0, 0.1)])
    assert offered(*done.pieces, *done.traces)[0] == []
    assert sorted(box(t) for t in done.traces) == [(0, 0.1, 0, 3), (0.1, 4, 0, 0.1)]
    assert done.gave_way == (("T1", "T2"),)


def test_a_trace_that_runs_well_past_a_wall_is_left_to_the_bim_model():
    pieces, t = [across("H1", 0, 6, 0, 0.1)], upright("T1", -0.05, 3, 2, 2.1)
    done = settle(pieces, [t])
    assert done.traces == (t,) and offered(*done.pieces, *done.traces)[0] == ["no-crossing"]


def turned(s, deg):
    c, d = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return Strip(s.id, *(tuple((x * c - y * d, x * d + y * c) for x, y in f) for f in (s.face_a, s.face_b)))


@pytest.mark.parametrize("deg", [0, 17, 33.3, 71])
@pytest.mark.parametrize("ends", [(0.1, 3), (3, 0.1)])
def test_a_trace_that_already_stops_at_the_face_is_not_touched(ends, deg):
    """Drawn either way round, and sloped: rounding is no move, so nothing is listed."""
    t = turned(upright("T1", *ends, 2, 2.1), deg)
    done = settle([turned(across("H1", 0, 6, 0, 0.1), deg)], [t])
    assert done.traces == (t,) and done.gave_way == ()


# ---- the edges of each rule ----

def test_a_trace_that_laps_a_little_over_its_neighbour_is_still_its_own_wall():
    """20 mm of a 100 mm wall: a rough trace beside a wall, not the same wall read twice. The BIM model judges it."""
    pieces, t = [across("H1", 0, 6, 0, 0.1)], across("T1", 0, 6, 0.08, 0.18)
    done = settle(pieces, [t])
    assert done.traces == (t,) and done.gave_way == ()


def test_a_thinner_piece_that_sticks_out_of_the_trace_is_no_leaf_and_stays():
    done = settle([across("H1", 0, 4, -0.04, 0.06)], [across("T1", 0, 6, 0, 0.3)])
    assert [box(p) for p in done.pieces] == [(0, 4, -0.04, 0.06)]
    assert [box(t) for t in done.traces] == [(4, 6, 0, 0.3)]


def test_a_few_millimetres_left_over_are_a_join_not_a_wall():
    done = settle([across("H1", 0, 5.995, 0, 0.1)], [across("T1", 0, 6, 0, 0.1)])
    assert done.traces == ()


@pytest.mark.parametrize("top", [0.09, 0.105])
def test_a_trace_with_next_to_nothing_outside_another_wall_is_left_as_it_is(top):
    t = upright("T1", 0.02, top, 2, 2.1)
    assert settle([across("H1", 0, 6, 0, 0.1)], [t]).traces == (t,)


def test_between_two_pieces_the_longer_one_sets_the_line():
    done = settle([across("H1", 0, 1, 0, 0.1), across("H2", 2, 6, 0.02, 0.12)], [across("T1", 0, 6, 0, 0.1)])
    assert [box(t) for t in done.traces] == [(1, 2, 0.02, 0.12)]


# two outside walls 0.5 m thick that meet at a corner; code found one leaf of the upright one, and it runs on through the corner
CORNER = [across("T1", 0, 6, 0, 0.5), upright("T2", 0.5, 4, 0, 0.5)]


def test_what_is_left_of_a_leaf_in_the_corner_does_not_cost_the_whole_wall():
    leaf = upright("H1", 0.1, 4, 0.36, 0.5)
    before, _ = offered(upright("H1", 0.1, 0.5, 0.36, 0.5), *CORNER)
    assert before == ["no-crossing"]                                     # the scrap is held, and T1 is refused whole
    done = settle([leaf], CORNER)
    assert done.pieces == () and [t.id for t in done.traces] == ["T1", "T2"]
    assert done.gave_way == (("H1", "T2"), ("H1", "T1"))
    refused, walls = offered(*done.pieces, *done.traces)
    assert refused == [] and [w.length for w in walls] == pytest.approx([6, 3.5])


def test_a_strip_that_comes_out_of_the_wall_is_no_scrap():
    # a nib 0.3 m past the far face, and a short wall that starts at the near face
    nib, short = upright("H1", -0.3, 0.5, 2, 2.14), upright("H2", 0.5, 0.8, 3, 3.14)
    done = settle([nib, short], CORNER)
    assert done.pieces == (nib, short) and done.gave_way == ()


def test_a_new_wall_and_a_piece_longer_than_the_trace_are_no_scrap():
    kept = Strip("W1", ((2, 0.1), (2, 0.4)), ((2.1, 0.1), (2.1, 0.4)), kept=True)
    assert settle([kept], CORNER).pieces == (kept,)
    stub = across("T1", 0, 0.3, 0, 0.5)                                 # a stub of a trace, thicker than it is long
    piece = upright("H1", 0.05, 0.45, 0.1, 0.2)
    assert settle([piece], [stub]).pieces == (piece,)
