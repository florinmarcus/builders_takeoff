"""One staircase across the floors, and in two readings (W1.352, W1.418, W1.428; architecture/design/bim-reader-job.md, "One staircase across the floors"). Every stair is invented; what is counted is worked out by hand."""
from __future__ import annotations

import json
from dataclasses import asdict, replace

import joblist_house as d
import pytest

from bim.bimmodel import Basis, BimModel, Source, StaircaseIn, StoreyIn, Value
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist.staircases import Run, saved_runs

G, F, S = "Ground floor", "First floor", "Second floor"
SEEN = Source("S-1", 1, "read by eye: drawn by the test")


def run(x=0.0, y=0.0, width=0.9, going=0.25, treads=13, numbers=(), **more):
    return Run((x, y, x + width, y + going * (treads - 1)), width, going, treads, tuple(numbers), **{"flights": 1, "winders": False, "landings": (), "sure": True, "outline_sure": True, "goes_on": False, "levels": (), **more})


def house(*plans, levels=()):
    """The drawn house of `joblist_house.py`, a storey a plan, with these runs on it."""
    names = (G, F, S)[:len(plans)]
    return h.hold([h.Reading(st, d.ground() if n == 0 else d.upper(), d.doors(), 50, f"P-{n + 1}", seen=(eye.Level(levels[n], SEEN),) if levels else (), stair_runs=None if p is None else tuple(p))
                   for n, (st, p) in enumerate(zip(names, plans, strict=True))])


def counted(held):
    """By the floor it leaves: how many."""
    out = {}
    for x in li.lines(held):
        if x.item == li.STAIRCASE:
            out[x.storey] = out.get(x.storey, 0) + x.quantity
    return out


def kinds(held):
    return sorted(x.kind for x in held.doubts if x.kind.startswith("stair_") and x.kind not in ("stair_beside", "stair_in", "stair_rail", "stair_steps"))


def said(held, kind):
    return [x.text for x in held.doubts if x.kind == kind]


STRAIGHT, L, U = run(), run(flights=2, landings=(0.9,)), run(flights=2, landings=(0.95,), treads=14)
WINDER, CURVED = run(winders=True), run(width=1.2, going=0.255)


# ---- the marks: how many, and which are asked -----------------------------------------------------------------

@pytest.mark.parametrize("shape", [STRAIGHT, L, U, WINDER, CURVED])
def test_a_stair_drawn_on_both_its_floors_is_one_staircase(shape):
    held = house([shape], [shape])
    assert counted(held) == {G: 1} and kinds(held) == []
    c, = held.model.staircases.values()
    assert (c.storey, c.up_to, c.width.number, c.going.number) == (G, F, shape.width, shape.going)


def test_two_side_by_side_with_a_wall_between_stay_two():
    wide = run(x=1.1, width=1.0)
    held = house([STRAIGHT, wide], [STRAIGHT, wide])
    assert counted(held) == {G: 2} and kinds(held) == [] and len({x.what for x in li.lines(held) if x.item == li.STAIRCASE}) == 2


def test_four_alike_are_counted_and_nobody_says_which_is_which():
    held = house([run(x=2.0 * n) for n in range(4)], [run(x=2.0 * n) for n in range(4)])
    assert counted(held) == {G: 4} and kinds(held) == ["stair_which"]
    assert all(x.runs == () for x in held.model.staircases.values())


def test_a_store_under_a_stair_is_no_run_and_changes_nothing():
    """The store's walls and its door are drawn under the flight, and its shelves beside it: read as the stairs step reads a plan, then counted."""
    pytest.importorskip("numpy")
    from bim.reader.job.stair_labels import once, settle
    from bim.reader.job.stair_lines import places
    from bim.reader.job.stair_runs import run_of
    from tests.test_stairs import arrow, flight
    stair = [*flight(13), *arrow(13)]
    store = [((-0.03, 1.6), (0.93, 1.6)), ((-0.03, 1.7), (0.93, 1.7)), ((-0.03, 3.1), (0.93, 3.1)), *(((0.95, 1.8 + 0.35 * n), (1.25, 1.8 + 0.35 * n)) for n in range(4)), ((0.93, 1.8), (1.6, 2.2))]

    def plan(drawn, treads):
        """Every line that is a tread of the drawn flight is called one, its rails its sides, and every other line not of the stair."""
        rails = [s for s in flight(13) if s[0][0] == s[1][0]]

        def word(o):
            on = lambda s: all(min(abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in s) < 0.02 for p in o.points)  # noqa: E731
            return "tread" if any(on(t) for t in treads) else "side" if any(on(r) for r in rails) else "arrow" if any(on(a) for a in arrow(13)) else "not of the stair"
        found = once([(p, settle(p, [{o.id: word(o) for o in p.lines}] * 2, drawn)) for p in places(drawn)])
        return list(saved_runs(json.loads(json.dumps([run_of(f, (), ()) for f in found]))))
    treads = [s for s in flight(13) if s[0][1] == s[1][1]]
    bare, with_store = plan(stair, treads), plan(stair + store, treads)
    assert len(bare) == len(with_store) == 1 and with_store[0].counts
    up = [run()]
    assert counted(house(with_store, up)) == counted(house(bare, up)) == {G: 1} and kinds(house(with_store, up)) == kinds(house(bare, up))


def test_a_stair_a_floor_one_over_the_other_is_two_drawn_apart_or_as_one_on_the_middle_plan():
    assert counted(house([STRAIGHT], [STRAIGHT, run(x=1.0)], [STRAIGHT])) == {G: 1, F: 1}
    assert counted(house([STRAIGHT], [STRAIGHT], [STRAIGHT])) == {G: 1, F: 1}


def test_a_second_stair_elsewhere_stays_its_own():
    held = house([CURVED], [CURVED, STRAIGHT], [STRAIGHT])
    assert counted(held) == {G: 1, F: 1} and kinds(held) == []


# ---- joined by printed numbers ----------------------------------------------------------------------------------

def test_numbers_that_go_on_join_two_runs_on_one_plan_and_two_that_do_not_stay_apart():
    low = run(treads=7, numbers=range(1, 8))
    held = house([low, run(x=1.2, treads=6, numbers=range(9, 14))], [run(treads=7, numbers=range(1, 8)), run(x=1.2, treads=6, numbers=range(9, 14))])
    assert counted(held) == {G: 1} and kinds(held) == []
    assert "13 steps" in next(x.what for x in li.lines(held) if x.item == li.STAIRCASE)
    again = house([low, run(x=3, treads=7, numbers=range(1, 8))], [low, run(x=3, treads=7, numbers=range(1, 8))])
    assert counted(again) == {G: 2}


def test_numbers_that_go_on_from_plan_to_plan_pair_two_that_differ_in_width():
    held = house([run(treads=10, numbers=range(1, 10))], [run(width=0.96, treads=7, numbers=range(10, 16))])
    c, = held.model.staircases.values()
    assert c.steps.number == 15 and c.steps.basis is Basis.DIMENSIONED and kinds(held) == ["stair_width"]


def test_numbers_that_cannot_be_of_one_stair_keep_two_alike_apart():
    held = house([run(treads=8, numbers=range(1, 8))], [run(treads=8, numbers=range(20, 27))])
    assert counted(held) == {} and kinds(held) == ["stair_alone", "stair_alone"]


def test_a_stair_in_a_split_level_house_is_cut_by_no_landing_and_the_words_say_it_stops_between_the_floors():
    """Invented: a rise of 177 mm; 1 to 9 and 10 to 14 on the ground plan; 15 to 21, 22 to 26 and 27 to 35 on the next; 36 to 44 and 45 to 48 on the last. The levels are at steps 0, 21 and 26."""
    levels = (20.0, 23.717, 24.602)
    ground = [run(treads=9, numbers=range(1, 10)), run(x=1.5, treads=5, numbers=range(10, 15))]
    first = [run(x=1.5, treads=8, numbers=range(15, 22), levels=levels), run(treads=5, numbers=range(22, 27), levels=levels), run(x=1.5, y=3, treads=10, numbers=range(27, 36), levels=levels)]
    second = [run(x=1.5, treads=10, numbers=range(36, 45)), run(treads=4, numbers=range(45, 49))]
    held = house(ground, first, second)
    assert counted(held) == {G: 1, F: 1} and set(kinds(held)) == {"stair_split"}
    assert all("20.00, 23.717, 24.602 m" in x for x in said(held, "stair_split"))
    assert all(x.steps.basis is Basis.MISSING for x in held.model.staircases.values())
    assert [x.flights for x in held.model.staircases.values()] == [3, 3]


# ---- what stays a question --------------------------------------------------------------------------------------

@pytest.mark.parametrize(("width", "going", "asked"), [(0.92, 0.25, []), (0.93, 0.25, ["stair_left"]), (0.9, 0.255, []), (0.9, 0.257, ["stair_left"])])
def test_alike_is_2_cm_of_width_and_5_mm_of_going_and_the_one_left_on_each_plan_is_taken_and_asked(width, going, asked):
    held = house([STRAIGHT], [run(width=width, going=going)])
    assert counted(held) == {G: 1} and [k for k in kinds(held) if k != "stair_width"] == asked
    line, = [x for x in li.lines(held) if x.item == li.STAIRCASE]
    assert line.basis is (Basis.ASSUMED if asked else Basis.CALCULATED)


def test_one_with_no_fellow_on_the_next_floors_is_asked_about_and_not_counted():
    held = house([CURVED, STRAIGHT], [CURVED])
    assert counted(held) == {G: 1} and kinds(held) == ["stair_alone"]
    assert not next(x for x in li.lines(held) if x.item == li.STAIRCASE).clear


def test_two_alike_below_and_one_above_are_one_and_a_question():
    held = house([STRAIGHT, run(x=2)], [STRAIGHT])
    assert counted(held) == {G: 1} and kinds(held) == ["stair_alone", "stair_which"]


def test_three_alike_on_the_middle_floor_are_more_than_the_floors_beside_it_explain():
    held = house([STRAIGHT], [STRAIGHT, run(x=2), run(x=4)], [STRAIGHT])
    assert counted(held) == {G: 1, F: 1} and "stair_alone" in kinds(held)


def test_steps_not_sure_to_be_a_stair_are_counted_in_nothing_and_asked_about():
    held = house([STRAIGHT, run(x=5, width=1.0, going=0.3, treads=4, sure=False)], [STRAIGHT])
    assert counted(held) == {G: 1} and kinds(held) == ["stair_alone"] and "may be" in said(held, "stair_alone")[0]


@pytest.mark.parametrize("gone", [{"width": None, "going": None}, {"going": None}])
def test_a_stair_that_was_not_measured_is_counted_in_nothing_and_asked_about(gone):
    x = replace(run(x=5), **gone)
    assert kinds(house([x], [x])) == ["stair_alone", "stair_alone"] and counted(house([x], [x])) == {}
    held = house([STRAIGHT, x], [STRAIGHT])
    assert counted(held) == {G: 1} and "not measured" in said(held, "stair_alone")[0] and not next(y for y in li.lines(held) if y.item == li.STAIRCASE).clear


def test_a_storey_with_none_and_one_read_alone():
    assert counted(house([STRAIGHT], [])) == {} and kinds(house([STRAIGHT], [])) == ["stair_alone"]
    assert kinds(house([STRAIGHT])) == ["stair_alone"]


def test_two_runs_that_may_be_one_stair_are_counted_as_drawn_and_asked_about_unless_their_numbers_say():
    """No numbers, and another row at its end: a U whose two flights are not as wide could be counted twice."""
    a, b = run(goes_on=True), run(x=1.0, width=1.0, goes_on=True)
    held = house([a, b], [a, b])
    assert counted(held) == {G: 2} and kinds(held) == ["stair_runs", "stair_runs"]
    assert not any(x.clear for x in li.lines(held) if x.item == li.STAIRCASE)
    printed = [run(goes_on=True, treads=7, numbers=range(1, 8)), run(x=1.0, width=1.0, goes_on=True, treads=6, numbers=range(8, 14))]
    assert counted(house(printed, printed)) == {G: 1} and kinds(house(printed, printed)) == []


def test_a_width_not_sure_on_one_plan_is_taken_from_the_other():
    held = house([run(width=0.9, outline_sure=False)], [run(width=0.915)])
    c, = held.model.staircases.values()
    assert c.width.number == 0.915 and c.width.basis is Basis.SCALED
    c, = house([run(outline_sure=False)], [run(outline_sure=False)]).model.staircases.values()
    assert c.width.basis is Basis.ASSUMED


# ---- its facts ----------------------------------------------------------------------------------------------------

def test_steps_with_no_number_are_about_and_asked_and_only_drawn_whole_on_two_plans():
    whole = house([run(treads=17)], [run(treads=16)])
    line, = [x for x in li.lines(whole) if x.item == li.STAIRCASE]
    c, = whole.model.staircases.values()
    assert "about 17 steps" in line.what and c.steps.basis is Basis.ASSUMED and "17" in said(whole, "stair_steps")[0]
    part = house([run(treads=9)], [run(treads=12)])
    c, = part.model.staircases.values()
    assert c.steps.number is None and "steps not known, 12 or more" in next(x.what for x in li.lines(part) if x.item == li.STAIRCASE)


@pytest.mark.parametrize(("low", "up", "says"), [
    ({"treads": 13, "numbers": range(1, 7)}, {"treads": 13, "numbers": range(1, 7)}, "6"),          # numbers up to the break line, on two plans that draw it whole
    ({"treads": 9, "numbers": range(1, 10)}, {"treads": 8}, "9"),                                   # the plan that draws the top prints none
    ({"treads": 13, "numbers": range(1, 14)}, {"treads": 9, "numbers": range(1, 10)}, "13")])
def test_numbers_that_do_not_reach_the_top_are_no_count_of_steps(low, up, says):
    held = house([run(**low)], [run(**up)], levels=(0.0, 2.6))
    c, = held.model.staircases.values()
    assert c.steps.basis is Basis.MISSING and held.model.rise(c.id) is None and f"up to {says}," in said(held, "stair_steps")[0]


def test_two_alike_with_other_top_numbers_get_neither_number():
    pair = [run(numbers=range(1, 13)), run(x=2, numbers=range(1, 15))]
    held = house(pair, pair)
    assert counted(held) == {G: 2} and all(c.steps.basis is Basis.MISSING for c in held.model.staircases.values())


def test_the_rise_is_the_two_levels_over_the_printed_steps_and_nothing_else():
    one = run(numbers=range(1, 14))
    c, = house([one], [one], levels=(0.0, 2.6)).model.staircases.values()
    held = house([one], [one], levels=(0.0, 2.6))
    assert "200 mm rise" in next(x.what for x in li.lines(held) if x.item == li.STAIRCASE) and c.steps.number == 13
    for no in (house([one], [one]), house([STRAIGHT], [STRAIGHT], levels=(0.0, 2.6))):
        assert "rise" not in next(x.what for x in li.lines(no) if x.item == li.STAIRCASE) and any("rise" in x for x in said(no, "stair_steps"))


def test_the_balustrade_is_a_question_with_no_number():
    held = house([STRAIGHT], [STRAIGHT])
    assert len(said(held, "stair_rail")) == 1 and next(x for x in li.lines(held) if x.item == li.STAIRCASE).basis is Basis.CALCULATED


# ---- the BIM model's own rules --------------------------------------------------------------------------------------

def two():
    m = BimModel()
    q = m.ask("What heights?", G, (G,)).id
    for st, level in ((G, 0.0), (F, 2.6)):
        m.add_storey(StoreyIn(st, Value(level, Basis.DIMENSIONED), Value(None, Basis.MISSING, q), SEEN))
    return m


def staircase(**more):
    return StaircaseIn(**{"storey": G, "up_to": F, "width": Value(0.9, Basis.SCALED), "going": Value(0.25, Basis.SCALED), "steps": Value(13, Basis.DIMENSIONED), "flights": 1, "turn": "straight",
                          "source": SEEN, "basis": Basis.CALCULATED, "runs": ((G, "a"), (F, "b")), **more})


@pytest.mark.parametrize(("more", "rule"), [
    ({"up_to": "Roof"}, "storey-unknown"), ({"storey": F, "up_to": G}, "staircase-climbs"), ({"up_to": G}, "staircase-climbs"), ({"width": Value(0.4, Basis.SCALED)}, "staircase-size"),
    ({"going": Value(0.5, Basis.SCALED)}, "staircase-size"), ({"steps": Value(12.5, Basis.DIMENSIONED)}, "staircase-size"), ({"basis": Basis.ASSUMED}, "basis-unanswered"),
    ({"steps": Value(None, Basis.MISSING)}, "basis-unanswered"), ({"width": Value(float("nan"), Basis.SCALED)}, "bad-geometry"), ({"turn": "round"}, "bad-geometry")])
def test_the_bim_model_refuses_what_is_no_staircase_and_stays_as_it_was(more, rule):
    m = two()
    before = m.snapshot()
    got = m.add_staircase(staircase(**more))
    assert not got.accepted and got.rule == rule and m.snapshot() == before


def test_a_run_serves_one_staircase_between_two_floors():
    m = two()
    assert m.add_staircase(staircase()).accepted
    got = m.add_staircase(staircase(runs=((G, "a"), (F, "c"))))
    assert not got.accepted and got.rule == "staircase-twice" and len(m.staircases) == 1


# ---- the list, the draft, and what is handed over -------------------------------------------------------------------

def test_no_stairs_handed_over_leaves_the_list_as_it_was_and_some_without_others_stop_the_run():
    held = house(None, None)
    assert counted(held) == {} and not [x for x in held.doubts if x.kind in ("stair_alone", "stair_rail")]
    with pytest.raises(ValueError, match="First floor"):
        house([STRAIGHT], None)


def test_the_stairs_move_no_other_line_of_the_list():
    without, with_ = li.lines(house(None, None), nrm.HOLES), li.lines(house([STRAIGHT, CURVED], [STRAIGHT]), nrm.HOLES)
    assert [x for x in with_ if x.item != li.STAIRCASE] == without


def test_the_draft_has_them_in_section_25_and_the_need_says_what_is_left():
    held = house([STRAIGHT], [STRAIGHT])
    lines = li.lines(held, nrm.HOLES)
    left = needs.not_measured(lines, [G, F])
    assert nrm.section(next(x for x in lines if x.item == li.STAIRCASE)) == "2.4.1"
    assert "counted" in next(x.why for x in left if x.name == needs.STAIRS) and "not measured" in next(x.why for x in needs.not_measured([], [G, F]) if x.name == needs.STAIRS)
    draft = dr.draft(lines, left, held.doubts)
    assert next(g.section for g in draft.groups if any(x.line.item == li.STAIRCASE for x in g.lines)) == 25


def test_a_stair_that_pairs_with_nothing_is_in_the_draft_also_when_no_staircase_is_counted():
    held = house([], [STRAIGHT])
    lines = li.lines(held, nrm.HOLES)
    assert counted(held) == {} and any("0.90 m wide, 13 tread lines" in x.text for x in dr.draft(lines, needs.not_measured(lines, [G, F]), held.doubts).causes)


def test_one_that_stands_alone_upstairs_is_a_doubt_on_the_staircases_of_the_floor_below():
    held = house([STRAIGHT], [STRAIGHT, CURVED])
    assert not next(x for x in li.lines(held) if x.item == li.STAIRCASE).clear


def both(one, two):
    """The list from two readings, each its plans' runs, lowest first."""
    def reading(plans):
        return [h.Reading(st, a, d.doors(), 50, p, stair_runs=tuple(x)) for st, a, p, x in zip((G, F), (d.ground(), d.upper()), ("P-1", "P-2"), plans, strict=True)]
    return an.work([reading(one), reading(two)])


def stairs(work):
    return [x for x in work.lines if x.item == li.STAIRCASE]


def asked(work, *of):
    return sorted(s.place.split("|")[0] for q in work.questions for s in q.spots if q.id in of)


APART = ("differ", "only_second", "stair_once", "stair_apart", "stair_alone")


def test_two_readings_that_agree_ask_once():
    got = both([[STRAIGHT], [STRAIGHT]], [[STRAIGHT], [STRAIGHT]])
    x, = stairs(got)
    assert x.clear and asked(got, "stair_rail") == ["stair_rail"] and asked(got, *APART) == []


@pytest.mark.parametrize("other", [{"width": 0.906}, {"going": 0.253}, {"width": 0.906, "going": 0.253, "treads": 14}])
def test_one_staircase_measured_a_hair_otherwise_by_the_second_reading_is_that_staircase(other):
    """0.904 and 0.906 m are printed as 900 and 910 mm: words that hold a measured number never say which staircase it is."""
    got = both([[run(width=0.904)]] * 2, [[run(**{"width": 0.904, **other})]] * 2)
    x, = stairs(got)
    row = next(r for r in got.rows if r.line.item == li.STAIRCASE)
    assert x.quantity == 1 and x.clear and asked(got, *APART) == [] and row.pair == (1, 1) and got.extra == []
    assert len(asked(got, "stair_steps")) == 1


def test_two_in_one_line_of_the_first_and_in_two_of_the_second_are_the_same_two():
    one = [run(width=0.904), run(x=3, width=0.904, going=0.27)]
    two = [run(width=0.906), run(x=3, width=0.904, going=0.27)]
    got = both([one, one], [two, two])
    assert sum(x.quantity for x in stairs(got)) == 2 and all(x.clear for x in stairs(got)) and asked(got, *APART) == []


@pytest.mark.parametrize(("other", "words"), [({"width": 1.0}, "1.00 m wide, not 0.90"), ({"going": 0.27}, "270 mm going, not 250"), ({"winders": True}, "with winders, not straight"),
                                              ({"numbers": range(1, 15)}, "14 steps, not about 13")])
def test_what_the_second_reading_says_otherwise_of_a_staircase_is_asked_and_the_count_stands(other, words):
    got = both([[STRAIGHT]] * 2, [[run(**other)]] * 2)
    x, = stairs(got)
    assert x.quantity == 1 and x.clear and asked(got, *APART) == ["stair_apart"]
    assert words in next(y.text for y in got.both[0].doubts if y.kind == "stair_apart")


def test_readings_are_paired_by_where_the_stairs_stand_and_not_by_their_order():
    a, b = run(width=0.9), run(x=3, width=1.2, going=0.27)
    got = both([[a, b], [a, b]], [[b, a], [b, a]])
    assert asked(got, *APART) == [] and all(x.clear for x in stairs(got))


def test_a_staircase_of_the_first_reading_alone_is_counted_and_in_doubt():
    more = run(x=3, width=1.2)
    got = both([[STRAIGHT, more]] * 2, [[STRAIGHT]] * 2)
    assert sum(x.quantity for x in stairs(got)) == 2 and asked(got, *APART) == ["stair_once"]
    assert {x.what[:22]: x.clear for x in stairs(got)} == {"up to First floor: 900": True, "up to First floor: 120": False}


def test_a_staircase_of_the_second_reading_alone_is_counted_in_nothing_and_asked_about():
    more = run(x=3, width=1.2)
    got = both([[STRAIGHT]] * 2, [[STRAIGHT, more]] * 2)
    x, = stairs(got)
    assert x.quantity == 1 and not x.clear and asked(got, *APART) == ["stair_alone"] and got.extra == []
    assert "second reading" in next(y.text for y in got.both[0].doubts if y.kind == "stair_alone")
    assert asked(both([[], []], [[more]] * 2), *APART) == ["stair_alone"]


@pytest.mark.parametrize("no", [{"width": 3.2}, {"going": 0.47}])
def test_a_staircase_the_bim_model_refuses_is_counted_nowhere_and_asked_about_once(no):
    """Alike on both plans, so paired, and wider or longer in its going than any staircase: a slip of the scale, not a stair to count, and never silent."""
    odd = run(**no)
    held = house([odd], [odd])
    assert counted(held) == {} and not held.model.staircases and kinds(held) == ["stair_alone"]
    assert "can be. Is it a staircase" in said(held, "stair_alone")[0]
    got = both([[odd], [odd]], [[odd], [odd]])
    assert stairs(got) == [] and asked(got, *APART) == ["stair_alone"]
    assert "can be. Is it a staircase" in repr(dr.draft(got.lines, needs.not_measured(got.lines, [G, F]), got.both[0].doubts))


def test_a_run_that_neither_reading_counts_is_asked_about_once_and_one_only_the_second_saw_too():
    step = run(x=5, width=1.0, going=0.3, treads=4, sure=False)
    near = replace(step, box=(5.02, 0.0, 6.03, 0.92), width=1.01)
    assert asked(both([[STRAIGHT, step], [STRAIGHT]], [[STRAIGHT, near], [STRAIGHT]]), *APART) == ["stair_alone"]
    got = both([[STRAIGHT], [STRAIGHT]], [[STRAIGHT, near], [STRAIGHT]])
    assert asked(got, *APART) == ["stair_alone"] and not stairs(got)[0].clear


def test_four_alike_in_both_readings_are_the_same_four():
    four = [run(x=2.0 * n) for n in range(4)]
    got = both([four, four], [four[::-1], four])
    x, = stairs(got)
    assert x.quantity == 4 and asked(got, *APART) == []


@pytest.mark.parametrize(("ours", "theirs"), [(2, 3), (1, 2), (2, 4)])
def test_more_alike_in_the_second_reading_than_in_the_first_are_asked_about_each(ours, theirs):
    alike = [run(x=2.0 * n) for n in range(4)]
    got = both([alike[:ours]] * 2, [alike[:theirs]] * 2)
    assert sum(x.quantity for x in stairs(got)) == ours and asked(got, "stair_alone") == ["stair_alone"] * (theirs - ours)
    assert not any(x.clear for x in stairs(got))
    assert {x.at[0] for x in got.both[0].doubts if x.kind == "stair_alone"} == {2.0 * n + 0.45 for n in range(ours, theirs)}


def test_two_runs_that_one_reading_joins_and_the_other_counts_as_two_are_asked_about():
    low, up = run(treads=7, numbers=range(1, 8)), run(x=1.2, width=1.0, treads=6, numbers=range(8, 14))
    bare = [replace(low, numbers=()), replace(up, numbers=())]
    got = both([[low, up]] * 2, [bare] * 2)
    assert sum(x.quantity for x in stairs(got)) == 1 and asked(got, "stair_alone") == ["stair_alone"]
    assert "one more" in next(x.text for x in got.both[0].doubts if x.kind == "stair_alone")
    assert asked(both([bare] * 2, [[low, up]] * 2), "stair_once") == ["stair_once"]


def test_what_the_stairs_step_saves_is_what_the_list_reads():
    one = run(numbers=range(1, 14), levels=(1.0, 3.6), landings=(None, 0.9))
    assert saved_runs(json.loads(json.dumps([asdict(one)]))) == (one,)
    with pytest.raises((KeyError, TypeError)):
        saved_runs([{"box": [0, 0, 1, 1]}])


@pytest.mark.parametrize(("choice", "clear"), [("yes", True), ("no", False), (None, False)])
def test_yes_settles_the_count_and_no_leaves_it_in_doubt_and_neither_moves_a_number(choice, clear):
    one = [h.Reading(st, a, d.doors(), 50, p, stair_runs=(s,)) for st, a, p, s in zip((G, F), (d.ground(), d.upper()), ("P-1", "P-2"), (STRAIGHT, CURVED), strict=True)]
    got = an.work([one, one], (), (), {"stair_left|Ground floor|staircase 1": choice} if choice else {})
    line, = [x for x in got.lines if x.item == li.STAIRCASE]
    assert line.quantity == 1 and not any(x.kind == "stair_left" and x.moves(li.STAIRCASE) for x in line.doubts) is clear


def test_two_rows_that_meet_are_asked_about_too_where_the_stair_was_the_one_left_on_each_plan():
    """One of the two rows prints its numbers and the other does not: both are counted, and only the question can say that they are one."""
    low = [run(goes_on=True), run(x=1.5, goes_on=True, numbers=range(1, 8), treads=8)]
    up = [run(width=1.0, goes_on=True), run(x=1.5, goes_on=True, numbers=range(8, 15), treads=8)]
    held = house(low, up)
    said = [x.kind for x in held.doubts if x.kind in ("stair_left", "stair_runs", "stair_which")]
    assert counted(held) == {G: 2} and sorted(said) == ["stair_left", "stair_runs"]


@pytest.mark.parametrize("guess", [None, G, F])
def test_a_rise_from_a_level_that_is_a_guess_is_not_given(guess):
    m = BimModel()
    q = m.ask("What heights and levels?", G, (G,)).id
    for st, level in ((G, 0.0), (F, 2.6)):
        assert m.add_storey(StoreyIn(st, Value(level, *((Basis.ASSUMED, q) if st == guess else (Basis.DIMENSIONED,))), Value(None, Basis.MISSING, q), SEEN)).accepted
    got = m.add_staircase(staircase())
    assert got.accepted and m.rise(got.id) == (None if guess else pytest.approx(0.2))
