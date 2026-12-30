"""What two plans that show one staircase settle of a stair's floor (W1.430; architecture/design/quantities.md, "What the floor below tells"). Every stair is invented; the sums are by hand.
The house is drawn in `joblist_house.py`: upstairs the Landing is 5.0 x 6.0 m, on the ground floor the open space is 25.59 m2 without its stair."""
from __future__ import annotations

from dataclasses import replace

import joblist_house as d
import pytest
from test_joblist_stairs import F, G, S, box, floor, ground, kinds

from bim.joblist import held as h
from bim.joblist.staircases import Run
from bim.joblist.stairs import WIDTH, Seen

LINE = (((-0.1, 1.2), (1.0, 1.2)),)                                                    # across a flight 3.0 m long, 1.2 m from its foot
UP = box(0, 0, 0.9, 3.0)                                                               # 2.7 m2


def stair(ring=UP, numbers=(), width=None, going=0.25, sure=True, stair_sure=True, **more):
    """One stair as the two files of the stairs step have it: its outline, and what pairs it."""
    x0, y0, x1, y1 = (f(p[i] for p in ring) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1)))
    return (Seen(ring, stair_sure, sure and stair_sure, () if sure else (WIDTH,), box=(x0, y0, x1, y1), **more),
            Run((x0, y0, x1, y1), width or x1 - x0, going, 13, tuple(numbers), 1, False, (), stair_sure, sure, False, ()))


def house(*plans):
    names, sheets = (G, F, S), (d.ground, d.upper, d.upper)
    return h.hold([h.Reading(names[n], sheets[n](), d.doors(), 50, f"P-{n + 1}", stairs=tuple(s for s, _ in p), stair_runs=tuple(r for _, r in p)) for n, p in enumerate(plans)])


FOOT = stair(box(3, 0.5, 0.9, 2.0), cuts=(((2.9, 2.4), (4.0, 2.55)),))                 # on the ground floor, up to its break line: 1.8 m2
ARRIVES = stair(cuts=LINE)                                                             # drawn whole on the floor above, its foot dashed past the break line
AWAY = box(3, 0, 1.0, 2.0)                                                             # another stair, 1.0 m wide, that goes on up


def stairs_asked(held, st=F):
    return [k for k in kinds(held, st) if k in ("stair_in", "stair_off", "stair_more")]


def test_a_stair_that_comes_up_from_the_floor_below_is_all_open_on_a_middle_floor():
    held = house([FOOT], [ARRIVES, stair(AWAY)], [stair(AWAY)])
    assert floor(held).quantity == pytest.approx(30.0 - 2.7 - 2.0) and stairs_asked(held) == ["stair_off"]
    text = next(x.text for x in held.doubts if x.kind == "stair_off" and x.storey == F)
    assert "2.70" in text and "floor laid over the lowest steps" in text


def test_the_same_where_the_printed_numbers_pair_them():
    held = house([stair(box(3, 0.5, 0.95, 2.0), range(1, 8), cuts=FOOT[0].cuts)], [stair(numbers=range(8, 14), cuts=LINE)], [])
    assert floor(held).quantity == pytest.approx(27.3) and stairs_asked(held) == ["stair_off"]


def test_both_runs_of_one_that_comes_up_are_open_where_their_numbers_go_on():
    """8 to 10 and 11 to 13 on the landing, two outlines of 1.35 and 1.26 m2; the foot of the lower one lies past its break line."""
    low, high = stair(box(0, 0, 0.9, 1.5), range(8, 11), cuts=(((-0.1, 0.6), (1.0, 0.6)),)), stair(box(0, 1.6, 0.9, 1.4), range(11, 14))
    held = house([stair(box(3, 0.5, 0.9, 2.0), range(1, 8), cuts=FOOT[0].cuts)], [low, high], [])
    assert floor(held).quantity == pytest.approx(30.0 - 1.35 - 1.26) and stairs_asked(held) == ["stair_off"]


def test_a_stair_that_starts_here_with_a_store_past_its_line_keeps_the_stores_floor():
    """Paired with the floor above alone: it starts here, and past its break line is floor. Its drawing tells no side, so it is asked, not taken."""
    held = house([], [stair(cuts=LINE)], [stair()])
    assert floor(held).quantity == pytest.approx(30.0) and stairs_asked(held) == ["stair_in"]
    cut = house([], [stair(cuts=LINE, up_to=box(0, 0, 0.9, 1.2), climbs=True)], [stair()])
    assert floor(cut).quantity == pytest.approx(30.0 - 1.08)


def test_two_beside_each_other_in_one_well_are_never_told_apart():
    """One comes up and one goes on up, of one size: which is which is not known, whether the plan above draws the second or not."""
    beside = stair(box(1.0, 0, 0.9, 3.0), cuts=(((0.9, 1.2), (2.0, 1.2)),))
    for above in ([stair()], []):
        held = house([FOOT], [ARRIVES, beside], above)
        assert floor(held).quantity == pytest.approx(30.0) and set(stairs_asked(held)) == {"stair_in"}


def test_where_two_fit_the_stair_below_and_one_of_them_goes_on_up_neither_is_taken():
    """The second's printed numbers go on in the plan above; it may still be the one that comes up from below."""
    on = stair(box(1.0, 0, 0.9, 3.0), range(1, 8), cuts=(((0.9, 1.2), (2.0, 1.2)),))
    held = house([FOOT], [ARRIVES, on], [stair(numbers=range(8, 14))])
    assert floor(held).quantity == pytest.approx(30.0) and set(stairs_asked(held)) == {"stair_in"}


def test_a_stair_below_that_may_be_another_ones_settles_nothing():
    """The one drawn past its line fits the stair below; but a second here was not read for sure, or one above fits nothing, so the pair may be a wrong one."""
    unsure = stair(box(1.5, 0, 0.9, 3.0), stair_sure=False)
    for here, above in (([ARRIVES, unsure], []), ([ARRIVES], [stair(AWAY)]), ([ARRIVES], [stair()])):
        held = house([FOOT], here, above)
        assert "runs on past its break line" in next(x.text for x in held.doubts if x.storey == F and x.kind == "stair_in")
        assert floor(held).quantity == pytest.approx(30.0)


def test_one_left_on_each_plan_is_a_guess_and_stays_asked():
    held = house([stair(box(3, 0.5, 1.2, 2.0), cuts=FOOT[0].cuts)], [ARRIVES], [])
    assert floor(held).quantity == pytest.approx(30.0) and stairs_asked(held) == ["stair_in"]


def test_its_own_arrow_against_the_plan_below_is_asked():
    held = house([FOOT], [stair(cuts=LINE, up_to=box(0, 0, 0.9, 1.2), climbs=True)], [])
    assert floor(held).quantity == pytest.approx(30.0) and stairs_asked(held) == ["stair_in"]
    assert "a stair like it is drawn on the floor below" in next(x.text for x in held.doubts if x.storey == F and x.kind == "stair_in")


@pytest.mark.parametrize(("other", "off"), [(0.9, 1.8), (0.92, 1.8), (0.93, 0.0)])
def test_a_width_in_doubt_is_sure_where_the_other_plan_gives_the_same(other, off):
    foot = stair(box(3, 0.5, 0.9, 2.0), sure=False, cuts=FOOT[0].cuts)
    held = house([foot], [stair(box(0, 0, other, 3.0))])
    assert ground(held).quantity == pytest.approx(25.59 - off) and stairs_asked(held, G) == ["stair_off" if off else "stair_in"]


def test_no_other_doubt_and_no_doubted_plan_settles_a_width():
    foot = stair(box(3, 0.5, 0.9, 2.0), sure=False, cuts=FOOT[0].cuts)
    more = replace(foot[0], doubts=(WIDTH, "a tread is missing between two others")), foot[1]
    for low, up in ((foot, stair(sure=False)), (more, stair())):
        assert ground(house([low], [up])).quantity == pytest.approx(25.59)


def test_the_doubt_on_a_width_has_the_words_the_stairs_step_writes():
    pytest.importorskip("numpy")                              # the drawing reader needs the bim group; the list does not
    from bim.reader.job import stair_labels
    assert WIDTH == stair_labels.WIDTH


def test_two_files_of_two_runs_stop_the_list():
    with pytest.raises(ValueError, match="stair"):
        h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=(FOOT[0],), stair_runs=()), h.Reading(F, d.upper(), d.doors(), 50, "P-2", stairs=(), stair_runs=())])


def test_without_the_facts_that_pair_nothing_changes():
    held = h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=(FOOT[0],)), h.Reading(F, d.upper(), d.doors(), 50, "P-2", stairs=(ARRIVES[0],)), h.Reading(S, d.upper(), d.doors(), 50, "P-3", stairs=())])
    assert floor(held).quantity == pytest.approx(30.0) and stairs_asked(held) == ["stair_in"]
