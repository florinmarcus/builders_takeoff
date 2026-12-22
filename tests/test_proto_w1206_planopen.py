"""W1.220 prototype (scratch): an opening's place in its wall, taken from the floor plan. A made-up building, every
number invented: a 10 x 8 m block, walls 0.3 m, one storey 2.7 m high.
"""
import pytest

from proto.w1206 import modelopen as MO
from proto.w1206 import planopen as PO
from proto.w1206 import storeys as ST

T = 0.3
A, B = (0.0, 0.0), (10.0, 0.0)                    # the south wall's outer face; the inside is at y > 0
OUTER = [(0, 0), (10, 0), (10, 8), (0, 8)]
INNER = [(T, T), (10 - T, T), (10 - T, 8 - T), (T, 8 - T)]
MAIN = {"id": "P1", "name": "block", "heights": [{"storey": "ground", "height_mm": 2700, "source": "printed dimension", "judgement": False}]}


def jamb(x):
    """A drawn line across the whole wall at x: from its outer face to its inner face."""
    return ((x, 0.0), (x, T))


def test_a_point_on_a_wall_is_given_along_it_and_off_its_line():
    t, off = PO.along((4.0, 0.2), A, B)
    assert t == pytest.approx(4.0) and off == pytest.approx(0.2)


def test_the_jamb_points_choose_the_wall_they_lie_on_when_the_named_wall_is_wrong():
    walls = {"south": (OUTER[0], OUTER[1]), "east": (OUTER[1], OUTER[2]), "north": (OUTER[2], OUTER[3])}
    pts = [(10.0, 3.0), (10.0, 4.2)]
    assert PO.wall_of(pts, "east", walls) == ("east", "named")
    assert PO.wall_of(pts, "south", walls) == ("east", "by place")     # named the wrong wall: the points say which
    assert PO.wall_of(pts, None, walls) == ("east", "by place")


def test_jamb_points_on_no_wall_are_not_placed():
    walls = {"south": (OUTER[0], OUTER[1])}
    key, why = PO.wall_of([(4.0, 3.0), (5.0, 3.0)], "south", walls)   # 3 m inside the building
    assert key is None and "no traced wall" in why


def test_jamb_points_on_two_walls_in_line_are_not_placed():
    walls = {"a": ((0, 0), (6, 0)), "b": ((5, 0), (10, 0))}           # two traced walls that overlap in line
    key, why = PO.wall_of([(5.2, 0.0), (5.8, 0.0)], None, walls)
    assert key is None and "more than one" in why


def test_both_jambs_on_drawn_lines_the_place_and_width_are_measured():
    lines = [jamb(4.0), jamb(5.2)]
    p = PO.place([(4.06, 0.02), (5.13, 0.0)], A, B, T, lines)          # the AI's points, 60 and 70 mm off
    assert p["measured"] and p["width"] == pytest.approx(1.2) and p["along"] == pytest.approx(4.6)
    assert p["moved"] == [pytest.approx(-0.06), pytest.approx(0.07)]


def test_a_sill_end_or_a_frame_line_is_not_the_end_of_the_wall():
    sill_ends = [((3.95, -0.05), (3.95, 0.10)), ((5.25, -0.05), (5.25, 0.10))]      # short lines at the outer leaf only
    frame = [((4.05, 0.10), (4.05, 0.18)), ((5.15, 0.10), (5.15, 0.18))]
    p = PO.place([(4.0, 0.0), (5.2, 0.0)], A, B, T, sill_ends + frame)
    assert not p["measured"] and p["width"] == pytest.approx(1.2)      # the AI's points stand, assumed
    assert PO.jamb_lines(A, B, T, sill_ends + frame) == []


def test_a_slanted_line_across_the_wall_is_not_a_jamb_line():
    assert PO.jamb_lines(A, B, T, [((4.0, 0.0), (4.1, T))]) == []      # about 18 degrees off square


def test_a_wall_traced_the_other_way_round_finds_its_jambs_too():
    p = PO.place([(4.0, 0.0), (5.2, 0.0)], B, A, T, [jamb(4.0), jamb(5.2)])   # from B to A the inside is on the other side
    assert p["measured"] and p["width"] == pytest.approx(1.2) and p["along"] == pytest.approx(5.4)


def test_one_jamb_line_only_is_not_a_measure():
    p = PO.place([(4.0, 0.0), (5.2, 0.0)], A, B, T, [jamb(4.0)])
    assert not p["measured"] and p["jambs"] == (4.0, 5.2)


def test_a_jamb_line_too_far_from_the_point_is_not_taken():
    p = PO.place([(4.0, 0.0), (5.2, 0.0)], A, B, T, [jamb(4.0 - PO.SNAP - 0.05), jamb(5.2)])
    assert not p["measured"]


def test_no_plan_lines_the_points_stand_as_given():
    p = PO.place([(5.2, 0.0), (4.0, 0.0)], A, B, T, None)              # given end first: the order does not matter
    assert not p["measured"] and p["along"] == pytest.approx(4.6) and p["width"] == pytest.approx(1.2)


def test_two_jamb_points_at_one_place_are_no_opening():
    assert PO.place([(4.0, 0.0), (4.05, 0.0)], A, B, T, None) is None


def test_a_mark_is_compared_by_its_letters_and_digits():
    assert PO.norm("1 W-01") == PO.norm("1w_01") == "1W01"
    assert PO.norm(None) is None and PO.norm(" - ") is None


def s(i, mark, key, al, width=1.2, storey=0, kind="window"):
    return dict(id=i, mark=mark, key=key, along=al, width=width, storey=storey, kind=kind)


def test_a_mark_printed_once_on_each_side_pairs_whatever_wall_the_elevation_reading_named():
    saved = [s("O1", "W-01", ("g", 1), 2.0), s("O2", "W-02", None, None)]
    plan = [s("P1", "W 02", ("u", 1, 3), 1.5, storey=1), s("P2", "W01", ("g", 2), 4.0)]
    pairs, sl, pl = PO.match(saved, plan)
    assert sorted(pairs) == [("O1", "P2", "mark"), ("O2", "P1", "mark")] and not sl and not pl


def test_alike_marks_on_one_wall_pair_in_order_along_it():
    saved = [s("O1", "W1", ("g", 1), 6.1), s("O2", "W1", ("g", 1), 2.0)]
    plan = [s("P1", "W1", ("g", 1), 1.8), s("P2", "W1", ("g", 1), 6.4)]
    pairs, sl, pl = PO.match(saved, plan)
    assert sorted(pairs) == [("O1", "P2", "wall and mark"), ("O2", "P1", "wall and mark")]


def test_a_mark_printed_on_two_storeys_pairs_each_opening_on_its_own_storey():
    saved = [s("O1", "W1", None, None, width=1.2, storey=0), s("O2", "W1", None, None, width=1.2, storey=1)]   # no wall named
    plan = [s("P1", "W1", ("u", 1, 0), 3.0, width=1.2 + PO.WTOL + 0.2, storey=1),                               # so size alone cannot pair them
            s("P2", "W1", ("g", 2), 3.0, width=1.2 + PO.WTOL + 0.2, storey=0)]
    pairs, sl, pl = PO.match(saved, plan)
    assert sorted(pairs) == [("O1", "P2", "storey and mark"), ("O2", "P1", "storey and mark")] and not sl and not pl


def test_two_of_one_mark_on_one_storey_with_no_wall_named_are_not_guessed():
    saved = [s("O1", "W1", None, None, storey=1), s("O2", "W1", None, None, storey=1)]
    plan = [s("P1", "W1", ("u", 1, 0), 3.0, storey=1, width=2.0), s("P2", "W1", ("u", 1, 2), 3.0, storey=1, width=2.0)]
    pairs, sl, pl = PO.match(saved, plan)
    assert not pairs and sl == ["O1", "O2"] and pl == ["P1", "P2"]


def test_no_marks_pair_by_wall_and_place_and_the_rest_is_listed():
    saved = [s("O1", None, ("g", 1), 2.0), s("O2", None, ("g", 1), 6.0), s("O3", None, ("g", 2), 3.0, width=2.4)]
    plan = [s("P1", None, ("g", 1), 6.3), s("P2", None, ("g", 1), 2.2), s("P3", None, ("g", 3), 3.0, width=0.6)]
    pairs, sl, pl = PO.match(saved, plan)
    assert sorted(pairs) == [("O1", "P2", "wall and place"), ("O2", "P1", "wall and place")]
    assert sl == ["O3"] and pl == ["P3"]                               # listed on both sides, not guessed


def test_openings_on_one_wall_too_far_apart_are_not_paired():
    pairs, sl, pl = PO.match([s("O1", None, ("g", 1), 2.0, width=1.2)], [s("P1", None, ("g", 1), 2.0 + PO.POS + 0.1, width=2.0)])
    assert not pairs and sl == ["O1"] and pl == ["P1"]


def test_an_opening_with_no_wall_named_pairs_by_size_alone_only_when_one_fits():
    saved = [s("O1", None, None, None, width=1.8, storey=1)]
    assert PO.match(saved, [s("P1", None, ("u", 1, 0), 3.0, width=1.75, storey=1)])[0] == [("O1", "P1", "size alone")]
    two = [s("P1", None, ("u", 1, 0), 3.0, width=1.75, storey=1), s("P2", None, ("u", 1, 2), 5.0, width=1.85, storey=1)]
    pairs, sl, pl = PO.match(saved, two)                               # two fit: not guessed
    assert not pairs and sl == ["O1"] and pl == ["P1", "P2"]
    other_storey = [s("P1", None, ("g", 1), 3.0, width=1.8, storey=0)]
    assert not PO.match(saved, other_storey)[0]


def test_two_saved_openings_that_fit_one_plan_opening_by_size_are_not_guessed():
    saved = [s("O1", None, None, None, width=1.8, storey=1), s("O2", None, None, None, width=1.8, storey=1)]
    pairs, sl, pl = PO.match(saved, [s("P1", None, ("u", 1, 0), 3.0, width=1.8, storey=1)])
    assert not pairs and sl == ["O1", "O2"] and pl == ["P1"]


def test_a_printed_width_stays_and_a_plan_width_far_from_it_is_a_question():
    assert PO.width_for(1.2, "printed", 1.23, True) == (1.2, "printed", False)
    assert PO.width_for(1.2, "printed", 1.2 + PO.WTOL + 0.05, True) == (1.2, "printed", True)
    assert PO.width_for(1.2, "printed", 1.5, False) == (1.2, "printed", False)      # the AI's points are no measure


def test_a_width_the_ai_read_gives_way_to_a_width_measured_on_the_plan():
    assert PO.width_for(1.3, "assumed", 1.2, True) == (1.2, "scaled", False)
    assert PO.width_for(1.3, "assumed", 1.2, False) == (1.3, "assumed", False)


def build(o):
    floors = {0: dict(outer=OUTER, inner=INNER, basis=["measured"] * 4, parts=["P1"] * 4)}

    def before_close(bm, faces):
        return MO.add(bm, o, [faces[(0, 0)]["id"]], OUTER[0], OUTER[1])
    return ST.to_storey_model([MAIN], floors, None, before_close=before_close)


def op(**kw):
    return {**dict(id="O1", kind="window", along=4.6, base=0.9, width=1.2, height=1.5, basis="printed", how="made up"), **kw}


def test_a_place_measured_on_the_plan_goes_in_with_no_question_on_its_offset():
    r = build(op(place_measured=True, source="floor plan of storey 1; elevation E1"))
    assert r["extra"]["accepted"]
    bm = r["model"]
    o = next(iter(bm.openings.values()))
    assert o.offset.basis.value == "scaled" and o.offset.question is None
    assert o.sill.basis.value == "assumed" and bm.questions[o.sill.question].cause == MO.Q_SILL
    assert o.offset.number == pytest.approx(4.6 - 0.6 - T / 2)         # from the start of the wall's axis
    assert MO.read_back(bm)["outer_net"] == pytest.approx(r["gross"] - 1.8, abs=0.01)


def test_a_place_from_the_ai_points_keeps_its_question():
    r = build(op())
    o = next(iter(r["model"].openings.values()))
    assert o.offset.basis.value == "assumed" and r["model"].questions[o.offset.question].cause == MO.Q_PLACE


def test_a_plan_width_beside_a_height_the_ai_read_is_not_a_judged_size():
    r = build(op(basis="assumed", width_basis="scaled", place_measured=True))
    assert r["extra"]["accepted"]
    o = next(iter(r["model"].openings.values()))
    assert o.width.basis.value == "scaled" and o.height.basis.value == "assumed" and not o.size_judged
    assert r["model"].questions[o.height.question].cause == MO.Q_SIZE


def test_a_printed_width_that_differs_from_the_plan_asks_its_question():
    r = build(op(width_differs=True))
    assert MO.Q_WIDTH in {q.cause for q in r["model"].questions.values()}
