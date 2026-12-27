"""An outside wall drawn in layers is one wall (W1.266). Every case is a few strips drawn here in metres with made-up sizes; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "One wall of several layers"."""
from __future__ import annotations

import math

import pytest

from bim.reader.job.layers import ACROSS, AWAY, INSIDE, PART, THICK, join, layered
from bim.reader.job.settle import Strip, settle


def strip(i, lo, hi, a=0.0, b=10.0):
    return Strip(i, ((a, lo), (b, lo)), ((a, hi), (b, hi)))


def walls(got):
    out = []
    for w, ids in got.walls:
        xs = [p[0] for p in (*w.face_a, *w.face_b)]
        out.append((round(min(xs), 3), round(max(xs), 3), *(round((f[0][1] + f[1][1]) / 2, 3) for f in (w.face_a, w.face_b)), "".join(sorted(ids))))
    return out


OUTER, INNER = strip("A", 0, 0.11), strip("B", 0.21, 0.35)


def test_two_layers_and_the_cavity_are_one_wall():
    got = layered([OUTER, INNER], [])
    assert walls(got) == [(0, 10, 0, 0.35, "AB")] and got.unclear == ()


@pytest.mark.parametrize("by", [37, 90, 180])
def test_the_same_turned_and_drawn_either_way(by):
    c, s = math.cos(math.radians(by)), math.sin(math.radians(by))

    def turn(line):
        return tuple((c * x - s * y, s * x + c * y) for x, y in line)
    b = Strip("B", INNER.face_b[::-1], INNER.face_a[::-1])
    [(w, ids)] = layered([Strip(x.id, turn(x.face_a), turn(x.face_b)) for x in (OUTER, b)], []).walls
    corners = {(round(c * x + s * y, 3) + 0, round(c * y - s * x, 3) + 0) for x, y in (*w.face_a, *w.face_b)}
    assert corners == {(0, 0), (10, 0), (0, 0.35), (10, 0.35)} and ids == ("A", "B")


def test_layers_that_touch_and_a_third_one_past_the_second():
    assert walls(layered([OUTER, strip("B", 0.11, 0.25), strip("C", 0.35, 0.45)], [])) == [(0, 10, 0, 0.45, "ABC")]


def test_a_layer_in_pieces_is_one_layer():                                                  # cut at a window 1.4 m wide; the face is the longer piece's
    assert walls(layered([OUTER, strip("B", 0.21, 0.36, 0, 4), strip("C", 0.215, 0.35, 5.4, 10)], [])) == [(0, 10, 0, 0.35, "ABC")]


def test_ends_in_one_corner_are_at_the_longest_layer():
    assert walls(layered([OUTER, strip("B", 0.21, 0.35, 0.35, 9.65)], [])) == [(0, 10, 0, 0.35, "AB")]


def test_an_end_well_short_is_where_the_wall_ends():
    assert walls(layered([OUTER, strip("B", 0.21, 0.35, 0, 9)], [])) == [(0, 9, 0, 0.35, "AB")]
    assert walls(layered([OUTER, strip("B", 0.21, 0.35, 1, 10)], [])) == [(1, 10, 0, 0.35, "AB")]


def test_a_face_that_leans_a_hair_stays_on_its_line():
    b = Strip("B", ((0.2, 0.21), (9.8, 0.21)), ((0.2, 0.35), (9.8, 0.36)))
    [(w, _)] = layered([OUTER, b], []).walls
    assert w.face_b[0] == pytest.approx((0, 0.3498), abs=1e-4) and w.face_b[1] == pytest.approx((10, 0.3602), abs=1e-4)


@pytest.mark.parametrize("strips, why", [
    ([OUTER], "one strip"),
    ([OUTER, strip("B", 0.0, 0.1)], "one layer found twice"),
    ([OUTER, strip("B", 0.0, 0.13)], "found twice, once with its render line"),
    ([strip("A", 0, 0.2), strip("B", -0.02, 0.1)], "a part of it found again, a line's thickness out"),
    ([OUTER, strip("B", 0.28, 0.39)], "0.17 m apart: a duct, a slot, two walls"),
    ([OUTER, strip("B", 0.21, 0.35, 9, 14)], "side by side along 1 m only"),
    ([OUTER, Strip("B", ((0, 0.21), (10, 0.31)), ((0, 0.35), (10, 0.45)))], "it runs off at an angle"),
])
def test_what_is_not_one_wall(strips, why):
    got = layered(strips, [])
    assert got.walls == () and got.unclear == (), why


@pytest.mark.parametrize("strips, inside, why", [
    ([OUTER, INNER], [strip("I", 0.13, 0.19, 2, 6)], INSIDE),
    ([OUTER, strip("B", 0.21, 0.35, 0, 6)], [], PART),
    ([OUTER, strip("B", 0.21, 0.35, 0, 6.5), strip("B", 0.21, 0.35, 2, 7)], [], PART),
    ([OUTER, strip("B", 0.21, 0.35, 0, 4.5), strip("B", 0.21, 0.29, 5, 10)], [], PART),
    ([OUTER, strip("B", 0.21, 0.35, 0, 4.5), strip("B", 0.27, 0.35, 5, 10)], [], PART),
    ([OUTER, strip("B", 0.04, 0.16)], [], ACROSS),
    ([strip("A", 0, 0.11, 0, 6), strip("B", 0.21, 0.35, 0, 4.5), strip("C", 0.21, 0.35, 4.8, 10)], [], PART),
    ([OUTER, strip("B", 0.15, 0.25, 0, 4.5), strip("B", 0.18, 0.28, 5, 10)], [], PART),
    ([strip("A", 0, 0.3), strip("B", 0.3, 0.62)], [], THICK),
])
def test_what_is_asked(strips, inside, why):
    got = layered(strips, inside)
    assert got.walls == () and [({*u.strips} - {"C"}, u.why) for u in got.unclear] == [({"A", "B"}, why)]


def test_an_inside_wall_elsewhere_or_in_a_layer_asks_nothing():
    for i in (strip("I", 0.13, 0.19, 11, 14), strip("I", 0.23, 0.33, 2, 6), strip("I", 0.35, 0.45), strip("I", -0.1, 0), Strip("I", ((5, 0.1), (5, 0.3)), ((5.1, 0.1), (5.1, 0.3)))):
        assert walls(layered([OUTER, INNER], [i])) == [(0, 10, 0, 0.35, "AB")]


def test_each_wall_of_a_house_by_itself():
    far = [strip("C", 8, 8.11), strip("D", 8.2, 8.3)]
    assert [w[4] for w in walls(layered([OUTER, *far, INNER], []))] == ["AB", "CD"]


# ---- among the AI's traces --------------------------------------------------------------------------------------

def settled(strips, traces=(), fits=lambda w: True):
    got = join(layered(strips, []), strips, traces, fits)
    return got, {s.id: tuple(round(v, 3) for v in (*s.face_a[0], *s.face_b[1])) for s in (*got.settled.pieces, *got.settled.traces)}


def test_the_layers_give_way_to_the_wall_they_make():
    got, held = settled([OUTER, INNER])
    assert held == {"J1": (0, 0, 10, 0.35)} and got.layers.unclear == ()


def test_where_the_ai_traced_the_whole_wall_nothing_is_joined():
    got, held = settled([OUTER, INNER], [strip("T", -0.02, 0.36)])
    assert set(held) == {"T"} and got.layers.walls == ()


def test_a_trace_of_a_part_stands_and_the_joined_wall_fills_the_rest():
    got, held = settled([OUTER, INNER], [strip("T", 0.02, 0.33, 0, 6)])                      # thinner than the layers together by more than a drawn line
    assert held == {"T": (0, 0.02, 6, 0.33), "J1": (6, 0, 10, 0.35)} and not any(t.kept for t in got.settled.traces)


def test_a_scrap_of_a_layer_in_a_corner_joins_nothing():
    got, held = settled([OUTER, INNER], [strip("T", 0, 0.35, 0.3, 10)])
    assert got.layers.walls == () and "J1" not in held


def test_the_joined_wall_stops_at_a_wall_it_runs_into():
    across = Strip("T", ((9.7, -3), (9.7, 3)), ((10, -3), (10, 3)))
    assert settled([OUTER, INNER], [across])[1] == {"T": (9.7, -3, 10, 3), "J1": (0, 0, 9.7, 0.35)}


def test_a_partition_traced_up_to_one_layer_stops_at_the_wall():
    inside = Strip("T", ((4, 0.12), (4, 3)), ((4.1, 0.12), (4.1, 3)))
    got, held = settled([OUTER, INNER], [inside])
    assert held["T"] == (4, 0.35, 4.1, 3) and ("T", "J1") in got.settled.gave_way


def test_a_wall_the_bim_model_does_not_take_is_handed_back_and_the_layers_stay():
    got, held = settled([OUTER, INNER], fits=lambda w: False)
    assert set(held) == {"A", "B"} and [w.id for w, _ in got.refused] == ["J1"]


def test_strips_are_asked_about_only_where_one_stands_by_itself():
    strips = [OUTER, strip("B", 0.21, 0.35, 0, 6)]
    assert [u.why for u in settled(strips)[0].layers.unclear] == [PART]
    assert settled(strips, [strip("T", 0, 0.35)])[0].layers.unclear == ()


def test_what_a_trace_in_the_middle_leaves_open_is_filled_on_both_sides():
    assert settled([OUTER, INNER], [strip("T", 0, 0.35, 4, 6)])[1] == {"T": (4, 0, 6, 0.35), "J1/1": (0, 0, 4, 0.35), "J1/2": (6, 0, 10, 0.35)}


def test_only_the_wall_that_does_not_fit_is_handed_back():
    got, held = settled([OUTER, INNER, strip("C", 8, 8.11), strip("D", 8.2, 8.3)], fits=lambda w: w.face_a[0][1] < 5)
    assert set(held) == {"J1", "C", "D"} and [w.id for w, _ in got.refused] == ["J2"]


def test_layers_cut_by_the_same_window_are_one_wall_on_each_side_of_it():
    cut = [strip("A", 0, 0.11, 0, 4), strip("B", 0.21, 0.35, 0, 4), strip("C", 0, 0.11, 5.4, 10), strip("D", 0.21, 0.35, 5.4, 10)]
    assert sorted(walls(layered(cut, []))) == [(0, 4, 0, 0.35, "AB"), (5.4, 10, 0, 0.35, "CD")]
    assert walls(layered([*cut, strip("E", 0.45, 0.5)], [])) == [(0, 10, 0, 0.5, "ABCDE")]                       # a layer that runs on under the window


def test_a_wall_in_line_far_away_does_not_hide_a_layer():
    assert walls(layered([OUTER, INNER, strip("C", 0.21, 0.35, 20, 29)], [])) == [(0, 10, 0, 0.35, "AB")]


@pytest.mark.parametrize("far", [[], [strip("D", 8, 8.3, 9.5, 18)]])
def test_a_layer_beside_a_part_is_asked_about_though_its_line_goes_on_elsewhere(far):
    got = layered([OUTER, strip("B", 0.21, 0.35, 0, 4), strip("C", 0.21, 0.35, 17.5, 26), *far], [])
    assert got.walls == () and [(sorted(u.strips), u.why) for u in got.unclear] == [(["A", "B"], PART)]


def test_a_strip_that_is_no_layer_does_not_bridge_a_window():
    cut = [strip("A", 0, 0.11, 0, 4), strip("B", 0.21, 0.35, 0, 4), strip("C", 0, 0.11, 5.4, 10), strip("D", 0.21, 0.35, 5.4, 10)]
    assert sorted(walls(layered([*cut, strip("E", 0.55, 0.59, 3, 6)], []))) == [(0, 4, 0, 0.35, "AB"), (5.4, 10, 0, 0.35, "CD")]


@pytest.mark.parametrize("at", [4, 6])
def test_every_layer_parted_at_one_place_by_less_than_a_join_is_one_wall(at):
    cut = [strip(i, lo, hi, *span) for i, lo, hi, span in (("A", 0, 0.11, (0, at)), ("B", 0, 0.11, (at + 0.005, 10)), ("C", 0.21, 0.35, (0, at)), ("D", 0.21, 0.35, (at + 0.005, 10)))]
    assert walls(layered(cut, [])) == [(0, 10, 0, 0.35, "ABCD")]


def test_the_longest_wall_is_the_first():
    pair = [strip("C", 8, 8.11, 0, 3), strip("D", 8.2, 8.3, 0, 3)]
    assert [ids for _, ids in layered([*pair, OUTER, INNER], []).walls] == [("A", "B"), ("C", "D")]


def test_a_layer_in_two_pieces_that_touch_is_one_layer():
    assert walls(layered([strip("A", 0, 0.11, 0, 6), strip("C", 0, 0.11, 6.005, 10), INNER], [])) == [(0, 10, 0, 0.35, "ABC")]


def test_layers_whose_plaster_lines_lap_are_layers():
    assert walls(layered([OUTER, strip("B", 0.06, 0.2)], [])) == [(0, 10, 0, 0.2, "AB")]


def test_a_strip_inside_a_layer_changes_nothing():
    for inner in (strip("B", 0.05, 0.15), strip("B", 0.01, 0.12)):
        assert walls(layered([strip("A", 0, 0.2), inner, strip("C", 0.25, 0.35)], [])) == [(0, 10, 0, 0.35, "ABC")]
    assert walls(layered([strip("A", 0, 0.2), strip("B", -0.02, 0.1), strip("C", 0.25, 0.35)], [])) == [(0, 10, -0.02, 0.35, "ABC")]     # inside but for a drawn line


def test_a_joined_wall_is_never_moved_on_to_a_trace_that_stands_elsewhere():
    trace = strip("T", 0.1, 0.45, 0, 4)                                                       # as thick, 100 mm to one side
    got, held = settled([OUTER, INNER], [trace])
    assert held["T"] == (0, 0.1, 4, 0.45) and "J1" not in held
    assert got.layers.walls == () and [u.why for u in got.layers.unclear] == [AWAY]
    got, held = settled([OUTER, INNER, strip("C", 8, 8.11), strip("D", 8.2, 8.3)], [trace])    # the other wall is joined all the same
    assert held["J2"] == (0, 8, 10, 8.3) and "J1" not in held


def test_a_joined_wall_goes_on_a_traces_lines_by_a_drawn_line():
    assert settled([OUTER, INNER], [strip("T", 0.02, 0.37, 0, 4)])[1]["J1"] == (4, 0.02, 10, 0.37)


@pytest.mark.parametrize("order", [1, -1])
def test_one_wall_of_layers_does_not_touch_how_the_rest_of_the_floor_settles(order):
    thin, whole = strip("T1", 20.02, 20.12, 1, 9), strip("T2", 20, 20.35)
    pair, leaf = [thin, whole][::order], strip("C", 20.2, 20.35, 2, 5)
    alone = settle([leaf], pair)
    got, held = settled([OUTER, INNER, leaf], pair)
    assert held.pop("J1") == (0, 0, 10, 0.35)
    assert got.settled.pieces == alone.pieces and [t for t in got.settled.traces if t.id != "J1"] == [*alone.traces]
    assert {*alone.gave_way} < {*got.settled.gave_way} and {("A", "J1"), ("B", "J1")} <= {*got.settled.gave_way}


def test_what_was_settled_is_not_settled_a_second_time():
    pieces = [strip("P", 20.13, 20.28, 2, 3), strip("Q", 20.1, 20.35, 4, 9)]                   # the trace takes Q's lines, and then P lies inside it
    traces = [strip("T", 20.21, 20.46, 0.1, 6.1), Strip("U", ((0.2, 22), (0.2, 28)), ((0.55, 22), (0.55, 28)))]
    alone = settle(pieces, traces)
    got, _ = settled([OUTER, INNER, *pieces], traces)
    assert got.settled.pieces == alone.pieces and got.settled.traces[:-1] == alone.traces and "P" in {p.id for p in alone.pieces}


def test_the_mark_is_for_this_step_only():
    pieces = [OUTER, INNER, strip("N", 20, 20.1), strip("M", 23, 23.1)]
    new = Strip("N", pieces[2].face_a, pieces[2].face_b, kept=True)                          # a new wall held with its type keeps its own mark
    got = join(layered(pieces[:2], []), [*pieces[:2], new, pieces[3]], [strip("T", 26, 26.3)], lambda w: True).settled
    assert {s.id: s.kept for s in (*got.pieces, *got.traces)} == {"N": True, "M": False, "T": False, "J1": False}
