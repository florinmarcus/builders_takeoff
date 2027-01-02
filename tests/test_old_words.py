"""W1.592: the first sheet says which walls were told apart, and by whom (design: architecture/design/bim-model-old-walls.md, "In the run and the draft"). The drawn
ground floor has 10.10 m of inside walls and 29.20 m of outside walls; every size invented."""
import re
from types import SimpleNamespace as Some

import pytest

from bim.joblist import lines as li
from bim.joblist import old_walls as ow
from bim.joblist.wall_types import SCREEN, STANDS
from bim.run import by_type, listing, money, old_plans, work
from bim.run.job import NOT_APART
from bim.run.listing import Storey
from tests.test_parted_walls import P, QUESTION, reading, said
from tests.test_run_parts import F, G

ALTERED, ALL = Some(is_all_new=False, is_old_said=False, old=()), "All its walls are counted as new work."
OTHERS = [x["place"] for x in QUESTION["inside_walls"] if x["place"] != P]
TOLD = ow.OldWalls(ow.Source("old.pdf", 1, ""), "", ((((0, 0), (1, 0)), ((0, 1), (1, 1)), (ow.WallPart(0.0, 1.0, "new"),)),))


def lines(types=None, not_yours=()):
    r = reading(types=said(types)) if types else reading()
    of = [Storey(G, r)]
    return [x.line for x in listing.draft(of, listing.works(of, {}), not_yours, all_new=False).lines]


def notes(types=None, floors=None, **more):
    return old_plans.notes(ALTERED, floors or {G: None}, old_plans.of_walls(lines(types, **more)))


def test_nothing_said_has_the_words_of_before():
    assert notes() == [f"OLD AND NEW WALLS WERE NOT TOLD APART: {G}. No old plan was named for this floor. {ALL}"]
    assert notes(floors={G: None, F: None}) == [f"OLD AND NEW WALLS WERE NOT TOLD APART: {G} and {F}. No old plan was named for these floors. All their walls are counted as new work."]
    only_types = notes({"S1": {"walls": [P]}})                # a type says nothing of what stands
    assert only_types == notes()
    assert old_plans.of_job({G: None}, False, old_plans.of_walls(lines())) == NOT_APART


def test_all_inside_walls_of_a_floor_typed_and_some_of_them_stand():
    got, = notes({"S1": {"walls": [P]}, STANDS: {"walls": OTHERS}})
    assert got == (f"OLD AND NEW INSIDE WALLS ARE TOLD APART BY YOUR ANSWER ALONE: {G}. No old plan was named for this floor. What you said stands already of its "
                   "inside walls is no new work. Counted as new work: 6.00 m of inside walls that you gave a type and its outside walls, 29.20 m.")


def test_some_typed_names_the_metres_that_nobody_spoke_of():
    got, = notes({"S1": {"parts": {P: [[0, 2.0]]}}, SCREEN: {"parts": {P: [[2.0, 3.5]]}}, STANDS: {"parts": {P: [[5.0, "end"]]}}})
    assert "What you said stands already of its inside walls is no new work." in got
    assert ("Counted as new work: 1.50 m of glazed screen, which has no area, 2.00 m of inside walls that you gave a type, 5.60 m of inside walls that nobody "
            "spoke of and its outside walls, 29.20 m.") in got


def test_that_a_thickness_is_taken_as_a_type_is_said_only_of_walls_with_no_type():
    def said_of(types=None):
        of = [Storey(G, reading(types=said(types)) if types else reading())]
        return [x for x in money.to_confirm(listing.works(of, {}), work.kept(())) if "one type of wall" in x]
    plain = "each thickness of inside wall is taken as one type of wall: the plan does not say it wall by wall."
    assert said_of() == [f"To confirm: {plain}"]
    for some in ({"S1": {"walls": [P]}}, {STANDS: {"walls": OTHERS}}, {"S1": {"walls": OTHERS, "parts": {P: [[0, 2.0]]}}}):
        assert said_of(some) == [f"To confirm, of the inside walls that you gave no type ({G}): {plain}"]
    assert said_of({"S1": {"walls": [P]}, STANDS: {"walls": OTHERS}}) == []


def test_a_screen_is_new_work_and_only_has_no_area():
    got, = notes({SCREEN: {"walls": [P]}})
    assert got == f"OLD AND NEW WALLS WERE NOT TOLD APART: {G}. No old plan was named for this floor. {ALL} 6.00 m of them is glazed screen, which has no area."


def test_an_old_plan_on_one_floor_and_types_on_the_other():
    types = {STANDS: {"walls": [P]}}
    got = notes(types, {G: None, F: TOLD})
    assert got[0].startswith(f"OLD AND NEW INSIDE WALLS ARE TOLD APART BY YOUR ANSWER ALONE: {G}.") and any(x.startswith(f"Old and new walls are told apart by the old plan on {F}") for x in got)
    assert any("By it floors, ceilings, doors and areas are not told apart." in x for x in got)
    both = notes(types, {G: TOLD, F: None})
    assert any(f"On {G} you said besides that 6.00 m of its inside walls stand already: your word holds." in x for x in both) and f"NOT TOLD APART: {F}. No old plan was named for this floor. {ALL}" in both[0]
    off, = notes(types, {G: ow.OldWalls(TOLD.source, "it lies 80 mm off")})
    assert off.startswith(f"OLD AND NEW WALLS COULD NOT BE TOLD APART BY THE OLD PLAN: {G}. It lies 80 mm off, by the old plan old.pdf, page 1. What you said stands already")


@pytest.mark.parametrize("types", [{STANDS: {"walls": [P]}}, {SCREEN: {"walls": [P]}, STANDS: {"walls": OTHERS}}, {STANDS: {"walls": [P, *OTHERS]}},
                                   {STANDS: {"parts": {P: [[0, 0.5]]}}, SCREEN: {"parts": {P: [[1, 2]]}}}])
def test_it_never_says_all_where_a_wall_stands_and_its_metres_are_the_drafts(types):
    its = lines(types)
    got = " ".join(notes(types))
    assert ALL not in got and "every number counts all" not in got
    stand, screen = (sum(x.quantity for x in its if x.item == li.INSIDE_WALL and x.made == made) for made in (STANDS, SCREEN))
    assert not screen or f"{screen:.2f} m" in got
    told = [float(x) for x in re.findall(r"(\d+\.\d\d) m", got)]
    assert sum(told) == pytest.approx(sum(x.quantity for x in its if x.item in (li.INSIDE_WALL, li.OUTSIDE_WALL)) - stand, abs=0.02)           # all that is new
    beside = by_type.typed(said(types), QUESTION)             # how much stands has one figure, and one place that says it: of these walls, the lines' own metres
    assert f"{stand:.2f} m" in beside
    w = old_plans.of_walls(its)[G]
    assert w.stands + w.screen + w.typed + w.open == pytest.approx(sum(x.quantity for x in its if x.item == li.INSIDE_WALL))


def test_what_is_not_their_work_is_not_spoken_of():
    got, = notes({STANDS: {"walls": [P, *OTHERS]}}, not_yours=("Outside walls",))
    assert got.endswith("is no new work. No other wall is in this draft.")


def test_the_first_sentence_on_the_job_knows_it_too():
    walls = old_plans.of_walls(lines({STANDS: {"walls": [P]}}))
    assert old_plans.of_job({G: None}, False, walls) == (
        "Old and new are told apart only where you said so: the inside walls that you said stand already, as said below by floor. Every other number counts all of it "
        "as new work.")
    assert "the inside walls that you said stand already and the floors and ceilings whose work you named, as said below" in old_plans.of_job({G: None}, True, walls)
    assert "every number still counts all of it as new work, but for the inside walls that you said" in old_plans.of_job({G: TOLD}, False, walls)


def test_the_second_stop_does_not_promise_it_for_good():
    """It is said before anybody answered, and the answer may say which walls stand."""
    assert "As long as nobody says more, all its walls are counted as new work." in old_plans.asked(ow.OldWalls(TOLD.source, "it lies 80 mm off"))
