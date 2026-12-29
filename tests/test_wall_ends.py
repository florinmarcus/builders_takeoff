"""Wall ends run on over a slit to the wall they meet (W1.246). Each case is a small drawn plan in metres: the walls as drawn,
then as measured, a little short. The expected lengths are the drawn ones."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import (
    Basis,
    BimModel,
    Source,
    StoreyIn,
    Value,
    WallIn,
    WallTypeIn,
)
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import empty_regions
from bim.bimmodel.rules import THICK_EXISTING_M, THICK_INSIDE_M
from bim.reader.job.ends import CLOSED, SLIT_M, THROUGH, run_on, strips_of
from bim.reader.job.settle import Strip


def across(i, x0, x1, y0, y1):
    return Strip(i, ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)))


def upright(i, y0, y1, x0, x1):
    return Strip(i, ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))


def says(**words):
    """The word for an end: `T1_0="..."`; every other end has none."""
    return lambda wall, at: words.get(f"{wall}_{at}")


def all_closed(wall, at):
    return CLOSED


def to(**walls):
    """The wall the gap at an end leads to: `T1_1="T2"`."""
    return lambda wall, at: walls.get(f"{wall}_{at}")


def run(strips, word, leads=lambda wall, at: None):
    return run_on(strips, word, leads)


def held(strips, new=()):
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    source, missing = Source("made up", 1, "drawn by code"), Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", missing, missing, source))
    row = model.add_wall_type(WallTypeIn("P1", "partition", "not said", source)).id
    answers = [model.add_wall(WallIn(storey="00", face_a=s.face_a, face_b=s.face_b, external=False, height=missing, basis=Basis.SCALED,
                                     source=source, status="new" if s.id in new else "existing", type=row if s.id in new else None))
               for s in strips]
    assert all(a.accepted for a in answers), answers
    return list(model.walls.values())


def by_id(done):
    return {w.id: w for w in done.walls}


def middle(s):
    return math.dist(g.midpoint(s.face_a[0], s.face_b[0]), g.midpoint(s.face_a[1], s.face_b[1]))


# a room 4 x 3 m inside, walls 0.1 m: T1 and T2 run through, T3 and T4 stop at their faces
DRAWN = [across("T1", -0.1, 4.1, -0.1, 0), across("T2", -0.1, 4.1, 3, 3.1), upright("T3", 0, 3, -0.1, 0),
         upright("T4", 0, 3, 4, 4.1)]


def test_a_corner_read_short_is_closed_to_the_drawn_length_and_only_the_end_moves():
    read = [*DRAWN[:3], upright("T4", 0.02, 2.97, 4, 4.1)]
    assert empty_regions(held(read)) == []
    done = run(read, says(T4_0=CLOSED, T4_1=CLOSED, T1_1=CLOSED, T2_1=CLOSED))
    assert [r.area for r in empty_regions(held(done.walls))] == [pytest.approx(12, abs=0.01)]
    t4 = by_id(done)["T4"]
    assert middle(t4) == pytest.approx(3)
    assert {p[0] for p in t4.face_a} == {4} and {p[0] for p in t4.face_b} == {4.1}
    assert [(r.wall, r.to, round(r.by, 6)) for r in done.ran] == [("T4", "T1", 0.02), ("T4", "T2", 0.03)]
    assert sum(r.by for r in done.ran) == pytest.approx(sum(map(middle, done.walls)) - sum(map(middle, read)))
    assert done.walls[:3] == tuple(read[:3]) and done.left == ()


def test_a_tee_stops_at_the_near_face():
    read = [*DRAWN, upright("T5", 0.012, 3, 2, 2.1)]
    done = run(read, says(T5_0=CLOSED))
    assert by_id(done)["T5"].face_a[0] == pytest.approx((2, 0)) and done.ran[0].by == pytest.approx(0.012)
    assert sorted(round(r.area, 2) for r in empty_regions(held(done.walls))) == [5.7, 6.0]


def test_a_sloped_corner_ends_on_the_slope_across_its_whole_end():
    # T9 leans at 45 degrees; the level wall is drawn up to it, read 0.02 short along its own line
    leaning = Strip("T9", ((0, -1), (3, 2)), ((0.1, -1.1), (3.1, 1.9)))
    read = [Strip("T1", ((-3, 0.2), (1.17, 0.2)), ((-3, 0.1), (1.07, 0.1))), leaning]
    done = run(read, says(T1_1=CLOSED))
    t1 = by_id(done)["T1"]
    assert t1.face_a[1] == pytest.approx((1.2, 0.2)) and t1.face_b[1] == pytest.approx((1.1, 0.1))
    assert done.ran[0].by == pytest.approx(0.03)
    square = [Strip("T1", ((-3, 0.2), (1.07, 0.2)), ((-3, 0.1), (1.07, 0.1))), leaning]          # cut square: a wedge is left
    t1 = by_id(run(square, says(T1_1=CLOSED)))["T1"]
    assert t1.face_a[1] == pytest.approx((1.2, 0.2)) and t1.face_b[1] == pytest.approx((1.1, 0.1))


def test_the_far_face_does_not_run_out_beside_a_leaning_wall_that_stops():
    short = Strip("T9", ((0, -1), (1.12, 0.12)), ((0.1, -1.1), (1.22, 0.02)))
    read = [Strip("T1", ((-3, 0.2), (1.07, 0.2)), ((-3, 0.1), (1.07, 0.1))), short]
    done = run(read, says(T1_1=CLOSED))
    assert done.ran == () and [s.why for s in done.left] == ["the wall it meets stops part way across its end"]


def test_a_real_narrow_opening_stays_open_whatever_the_word():
    # 60 mm: a wall could stand in it. The reach is the thinnest wall the BIM model holds, and no more
    assert SLIT_M == THICK_EXISTING_M[0] == THICK_INSIDE_M[0]
    read = [*DRAWN[:3], upright("T4", 0.06, 3, 4, 4.1)]
    done = run(read, all_closed)
    assert done == (type(done))(tuple(read), (), ())


@pytest.mark.parametrize("word", ["wall line through an opening", "open between rooms", "glazed screen", "not sure"])
def test_a_gap_said_to_be_anything_else_stays_open(word):
    read = [*DRAWN[:3], upright("T4", 0.03, 3, 4, 4.1)]
    done = run(read, says(T4_0=word, T1_1=word))
    assert done.walls == tuple(read) and done.ran == () and done.left == ()


@pytest.mark.parametrize("word, why", [("glazed screen", []), ("open between rooms", []), (None, ["no word for an end"])])
def test_at_a_tee_one_word_decides_and_nothing_is_said_to_disagree(word, why):
    read = [*DRAWN, upright("T5", 0.03, 3, 2, 2.1)]
    done = run(read, says(T5_0=word))
    assert done.ran == () and [s.why for s in done.left] == why


def test_a_doorway_stays_open_even_when_every_word_says_closed():
    # one wall with a door 0.9 m wide in it, and a door between the end of a wall and the wall it would meet
    read = [*DRAWN, across("T5", 0, 1.2, 1.5, 1.6), across("T6", 2.1, 3.1, 1.5, 1.6)]
    done = run(read, all_closed)
    assert done.walls == tuple(read) and done.ran == () and done.left == ()


def test_no_word_for_the_end_is_asked_about():
    read = [*DRAWN[:3], upright("T4", 0.03, 3, 4, 4.1)]
    done = run(read, says())
    assert done.walls == tuple(read)
    assert [(s.wall, s.to, s.why, round(s.gap, 6)) for s in done.left] == [("T4", "T1", "no word for an end", 0.03)]


@pytest.mark.parametrize("word, back, why", [("open between rooms", "T1", "the two ends' words disagree"), ("glazed screen", "T1", "the two ends' words disagree"),
                                             (CLOSED, "T1", None), (None, "T1", "no word for an end"), ("open between rooms", "T9", None), (None, "T9", None)])
def test_two_words_on_one_slit_must_agree_and_a_word_on_another_gap_is_none(word, back, why):
    # one wall read as two, end to end, 0.03 m apart
    read = [across("T1", 0, 2, 0, 0.1), across("T2", 2.03, 4, 0, 0.1)]
    done = run(read, says(T1_1=CLOSED, T2_0=word), to(T1_1="T2", T2_0=back))
    if why:
        assert done.walls == tuple(read) and {s.why for s in done.left} == {why} and len(done.left) == 2
    else:
        assert by_id(done)["T1"].face_a[1] == (2.03, 0) and len(done.ran) == 1 and done.left == ()


def test_at_a_corner_a_word_that_leads_to_a_far_wall_does_not_stop_the_other_end():
    # both ends stand open at the corner; straight ahead of T1 is not T4 but T9, 3 m away, and there it is open between rooms
    read = [across("T1", 0, 3.97, 0, 0.1), upright("T4", 0.12, 3, 3.9, 4), upright("T9", -1, 0.1, 7, 7.1)]
    words = says(T4_0=CLOSED, T1_1="open between rooms")
    done = run(read, words, to(T4_0="T1", T1_1="T9"))
    assert [(r.wall, r.to, round(r.by, 6)) for r in done.ran] == [("T4", "T1", 0.02)] and done.left == ()
    done = run(read, words, to(T4_0="T1", T1_1="T4"))                        # were it asked about this slit, the two would disagree
    assert done.ran == () and {s.why for s in done.left} == {"the two ends' words disagree"}


def test_two_walls_within_reach_the_nearest_along_its_own_line_is_met():
    # T8 stands nearer, but beside the line of T4; T7 is ahead at 0.04, T6 behind T7
    read = [upright("T4", 0.04, 3, 4, 4.1), across("T7", 3, 5, -0.03, 0), across("T6", 3, 5, -0.2, -0.05),
            across("T8", 4.115, 5, 0.05, 0.15)]
    done = run(read, says(T4_0=CLOSED))
    assert [(r.wall, r.to) for r in done.ran] == [("T4", "T7")] and by_id(done)["T4"].face_a[0] == pytest.approx((4, 0))


def test_an_end_that_would_run_through_a_third_wall_is_left_and_asked():
    # the leaning wall is met by one face; before the other face gets there it would run through T5
    leaning = Strip("T9", ((0, -1), (3, 2)), ((0.1, -1.1), (3.1, 1.9)))
    read = [Strip("T1", ((-3, 0.2), (1.07, 0.2)), ((-3, 0.1), (1.07, 0.1))), leaning, upright("T5", 0.18, 1, 1.125, 1.165)]
    done = run(read, says(T1_1=CLOSED))
    assert done.walls == tuple(read) and ("T1", "a third wall stands there") in [(s.wall, s.why) for s in done.left]


def test_a_wall_thinner_than_the_end_it_faces_is_seen():
    read = [across("T1", -3, 0, 0, 0.3), across("T2", 0.03, 2, 0.1, 0.16)]          # T2 starts between the two faces of T1
    done = run(read, says(T1_1=CLOSED, T2_0=CLOSED))
    assert [(r.wall, r.to, round(r.by, 6)) for r in done.ran] == [("T1", "T2", 0.03)]


def test_faces_given_opposite_ways_round_are_one_wall():
    turned = Strip("T4", ((4, 0.02), (4, 3)), ((4.1, 3), (4.1, 0.02)))
    done = run([*DRAWN[:3], turned], all_closed)
    assert by_id(done)["T4"].face_a[0] == (4, 0) and by_id(done)["T4"].face_b[0] == (4.1, 0)


def test_an_end_that_meets_a_wall_already_is_not_moved():
    read = [*DRAWN[:3], upright("T4", 0.009, 3, 4, 4.1)]
    assert run(read, all_closed).ran == ()


def test_a_new_wall_held_with_its_type_keeps_its_end():
    # the reading calls it C5, the BIM model W4: what keeps it is that it is new, whatever its id
    walls = held([*DRAWN[:3], upright("C5", 0.03, 3, 4, 4.1)], new=("C5",))
    strips = strips_of({w.id: w for w in walls}, {"W1": "T1", "W2": "T2", "W3": "T3", "W4": "C5"})
    assert [(s.id, s.kept) for s in strips] == [("T1", False), ("T2", False), ("T3", False), ("C5", True)]
    done = run(strips, all_closed)
    assert done.ran == () and [s.why for s in done.left] == ["a new wall, held with its type"]


# ---- on through an opening (W1.356): the label, and only the label, allows a wider gap ----

SIDE = upright("T8", 0, 3, 4, 4.1)                             # the wall a sliding door shuts against
STUB = across("T5", 0, 3.1, 1.5, 1.6)                          # traced up to the door only: 0.9 m short of T8


def on(strips, word=says(T5_1=THROUGH), leads=lambda wall, at: None, inside=("T5", "T6")):
    return run_on(strips, word, leads, inside)


def test_a_wall_stopped_at_a_door_runs_on_to_the_wall_that_crosses():
    done = on([SIDE, STUB])
    new, = done.stretches
    assert (new.of, new.at, new.to, round(new.by, 6)) == ("T5", 1, "T8", 0.9)
    assert new.wall.face_a == (STUB.face_a[1], pytest.approx((4, 1.5))) and new.wall.face_b == (STUB.face_b[1], pytest.approx((4, 1.6)))
    assert done.walls == (SIDE, STUB) and done.ran == () and done.left == ()              # what was measured stays as it was
    assert held([*done.walls, new.wall])


def test_a_wall_in_two_stretches_is_joined_once():
    read = [STUB, across("T6", 4, 6, 1.5, 1.6)]
    done = on(read, says(T5_1=THROUGH, T6_0=THROUGH), to(T5_1="T6", T6_0="T5"))
    assert [(x.of, x.to, x.back, round(x.by, 6)) for x in done.stretches] == [("T5", "T6", 0, 0.9)] and done.left == ()


@pytest.mark.parametrize("word", [None, CLOSED, "open between rooms", "glazed screen", "not sure"])
def test_no_other_word_lets_a_wall_cross_a_doorway(word):
    done = on([SIDE, STUB], says(T5_1=word))
    assert done.stretches == () and done.left == ()


def test_an_outside_wall_is_not_run_through_its_arch():
    done = on([SIDE, STUB], inside=())
    assert done == type(done)((SIDE, STUB), (), ())


@pytest.mark.parametrize("gap, runs, asked", [(0.44, 0, 0), (0.46, 1, 0), (3.09, 1, 0), (3.11, 0, 1)])
def test_the_gap_is_as_wide_as_an_opening_may_be(gap, runs, asked):
    done = on([SIDE, across("T5", 0, 4 - gap, 1.5, 1.6)])
    assert (len(done.stretches), len(done.left)) == (runs, asked)
    assert all(x.why == "wider than an opening" and x.through for x in done.left)


@pytest.mark.parametrize("y0, y1", [(1.52, 1.62), (1.5, 1.62), (1.55, 1.65)])
def test_a_stretch_beside_its_line_or_of_another_thickness_is_asked(y0, y1):
    done = on([STUB, across("T6", 4, 6, y0, y1)])
    assert done.stretches == () and [x.why for x in done.left] == ["the wall ahead is not in line, or not as thick"]


def test_the_words_at_the_two_ends_of_one_opening_must_agree():
    read = [STUB, across("T6", 4, 6, 1.5, 1.6)]
    done = on(read, says(T5_1=THROUGH, T6_0="open between rooms"), to(T5_1="T6", T6_0="T5"))
    assert done.stretches == () and [x.why for x in done.left] == ["the two ends' words disagree"]


def test_a_wall_that_crosses_only_part_of_the_end_is_asked():
    done = on([upright("T8", 1.55, 3, 4, 4.1), STUB])
    assert done.stretches == () and [x.why for x in done.left] == ["the wall it meets stops part way across its end"]


def test_a_label_given_for_a_gap_to_another_wall_is_not_used():
    done = on([SIDE, STUB, across("T7", 3.8, 3.9, 1.58, 2.5)], leads=to(T5_1="T8"))
    assert done.stretches == () and [x.why for x in done.left] == ["another wall stands in the gap"]


def test_a_new_wall_is_not_run_on():
    new = Strip("T5", STUB.face_a, STUB.face_b, kept=True)
    done = on([SIDE, new])
    assert done.stretches == () and [x.why for x in done.left] == ["a new wall, held with its type"]
