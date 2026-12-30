"""Every place that reads the length of the outside walls, and what it does with a stretch to the roof space (W1.444): one test a row of the table in
architecture/design/roof-space.md, "Who reads the outside wall's length". The floor is `SMALL`: 17.2 m along the middle, 18.4 m outside; its south wall 5.3 and 5.6 m."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import quantities as qty
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from tests import joblist_house as d
from tests.test_joblist_behind import AIR, ROOF, SMALL, UNSURE, got, looked
from tests.test_joblist_doubts import F, G
from tests.test_joblist_roof_space import floor, readings

THREE = (li.OUTSIDE_WALL, li.ROUND, li.ROOF_WALL)


def small(*say):
    return looked(readings(floor(*SMALL)), dict.fromkeys(say, ROOF))


def parted():
    """A south wall of 8.3 m, 3.1 m of it to the roof space, on a floor nothing is held against."""
    return looked(readings(d.upper(), low=floor(-5.0, -5.0, 14.0, 12.0)), {("S", 1): AIR, ("S", 2): ROOF})


def of(work, item):
    return next((x for x in work.lines if (x.storey, x.item) == (F, item)), None)


def much(work):
    return {i: x.quantity for i in THREE if (x := of(work, i))}


def run(rs, other=None, seen=(), said=None):
    return an.work((rs, other or rs), (), seen, said)


def which(items, off):
    """A question seen by eye: which of these walls count? The answer leaves `off` out."""
    return an.Seen(F, "Which wall counts?", items, ("S", "E"), (qs.Choice("off", "Not that one", qs.LESS, less=off), qs.Choice("on", "All")))


# ---- the BIM model ------------------------------------------------------------------------------------------------

def test_the_ring_itself_is_not_changed():
    """`centre_line`, `outer_girth` and the outer face (on no list yet) are the whole ring's: what is to the roof space is told beside them."""
    was, now = (h.hold(x).model for x in (readings(floor(*SMALL)), small("S")))
    for m in (was, now):
        assert (qty.centre_line(m, F).number, qty.outer_girth(m, F).number, qty.outer_wall_areas(m, F).length.number) == pytest.approx((17.2, 18.4, 18.4))
    assert (qty.to_roof_space(was, F), qty.to_roof_space(now, F)) == ((0.0, 0.0), pytest.approx((5.3, 5.6)))


# ---- the list -----------------------------------------------------------------------------------------------------

def test_the_three_lines_add_up_and_name_every_wall():
    held, now = got(small("S"))
    assert {i: now[i].quantity for i in THREE} == pytest.approx({li.OUTSIDE_WALL: 11.9, li.ROUND: 12.8, li.ROOF_WALL: 5.3})
    assert {e for i in THREE for e in now[i].elements} == {w.id for w in held.model.walls.values() if w.storey == F and w.external}


@pytest.mark.parametrize("closes", [True, False])
def test_where_every_wall_is_to_the_roof_space_the_not_measured_page_says_so(closes):
    """And does not say that none was found."""
    up = floor(*SMALL)
    if not closes:
        up["walls"]["N"]["face_a"], up["walls"]["N"]["face_b"], up["rooms"] = [[5.5, 4.8], [1.2, 4.8]], [[5.5, 4.5], [1.5, 4.5]], {}
    held = h.hold(looked(readings(up), dict.fromkeys("SENW", ROOF)))
    lines = li.lines(held)
    said = {x.name: x.why for x in needs.not_measured(lines, held.model.storeys) if x.storey == F}
    assert held.model.is_closed(F) is closes and said["Outside walls, length"] == said["Outside walls, length round the outside face"] == needs.ALL_ROOF


def test_a_house_of_one_storey_all_to_the_roof_space_says_so_too():
    lines = [x for x in li.lines(h.hold(looked(readings(floor(*SMALL)), dict.fromkeys("SENW", ROOF)))) if x.storey == F]
    said = {x.name: (x.storey, x.why) for x in needs.not_measured(lines, [F])}
    assert said["Outside walls, length"] == (F, needs.ALL_ROOF) and said["Inside doors"] == (None, needs.NOT_FOUND)


def test_a_ring_that_does_not_close_keeps_its_own_reason():
    up = floor(*SMALL)
    up["walls"]["N"]["face_a"], up["walls"]["N"]["face_b"], up["rooms"] = [[5.5, 4.8], [1.2, 4.8]], [[5.5, 4.5], [1.5, 4.5]], {}
    held = h.hold(looked(readings(up), {"S": ROOF}))
    said = {x.name: x.why for x in needs.not_measured(li.lines(held), held.model.storeys) if x.storey == F}
    assert "Outside walls, length" not in said and "do not all meet" in said["Outside walls, length round the outside face"]


def test_a_lost_outside_wall_puts_all_three_in_doubt():
    """It may have stood before open air or before the roof space: nobody looked behind it."""
    up = floor(*SMALL)
    up["walls"]["X"] = {**d.wall(((9.0, 0.0), (9.0, 1.0)), ((9.02, 0.0), (9.02, 1.0)), True), "id": "X"}      # 20 mm thick: no wall can be
    held = h.hold(looked(readings(up), {"S": ROOF}))
    now = {x.item: x for x in li.lines(held) if x.storey == F}
    assert any(x.kind == "outside_wall_lost" for x in held.doubts)
    assert [any(y.kind == "outside_wall_lost" for y in now[i].doubts) for i in THREE] == [True] * 3


# ---- answers ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("items", [(li.OUTSIDE_WALL,), (li.ROUND,), (li.OUTSIDE_WALL, li.ROUND)])
@pytest.mark.parametrize("rs", [small("S"), parted()], ids=["a whole wall", "a part of a wall"])
def test_a_wall_said_not_to_count_comes_off_no_line_where_a_part_of_it_is_to_the_roof_space(rs, items):
    seen = [which(items, ("S",))]
    was, now = (run(rs, seen=seen, said=x) for x in (None, {seen[0].place: "off"}))
    assert much(now) == pytest.approx(much(was)) and [of(now, i).elements for i in THREE] == [of(was, i).elements for i in THREE]
    asked = {i for i in THREE if any(y.kind == "looked" and not y.settled for y in of(now, i).doubts)}
    assert asked == {*items, li.ROOF_WALL} and all("you said" in of(now, i).how for i in asked)


@pytest.mark.parametrize("item", [li.OUTSIDE_WALL, li.ROUND])
def test_on_a_closed_floor_no_wall_comes_off_a_length_measured_round_the_ring(item):
    """No look behind any wall: main's own rule, now for both lengths. Before W1.444 "round the outside" went from 18.4 to 13.1 m, and the length along the middle stood."""
    rs = readings(floor(*SMALL))
    seen = [which((item,), ("S",))]
    was, now = (run(rs, seen=seen, said=x) for x in (None, {seen[0].place: "off"}))
    for w in (was, now):
        assert much(w) == pytest.approx({li.OUTSIDE_WALL: 17.2, li.ROUND: 18.4})
    x = of(now, item)
    assert "S" in {now.names[0][i][1] for i in x.elements} and [y.settled for y in x.doubts if y.kind == "looked"] == [False] and "you said" in x.how


def test_a_wall_said_to_be_none_leaves_the_looks_on_the_others():
    """The east wall, 0.7 m thick, is no wall. The ring is open then: north and west are added up, and the south wall is still to the roof space."""
    up = floor(*SMALL)
    up["walls"]["E"]["face_a"] = [[7.2, y] for _, y in up["walls"]["E"]["face_a"]]
    rs = looked(readings(up), {"S": ROOF})
    before = run(rs)
    place = next(s.place for q in before.questions if q.id == "not_new" for s in q.spots if s.storey == F)
    after = run(rs, said={place: "no"})
    m = after.both[0].model
    left = {after.names[0][i][1]: m.walls[i].length for i in m.walls if m.walls[i].storey == F}
    assert set(left) == {"S", "N", "W"} and not m.is_closed(F)
    assert much(after) == pytest.approx({li.OUTSIDE_WALL: left["N"] + left["W"], li.ROOF_WALL: left["S"]})


def test_what_hangs_on_a_question_is_a_share_of_what_is_left():
    now = run(looked(readings(floor(*SMALL)), {"S": ROOF, "N": UNSURE}))
    for i in (li.OUTSIDE_WALL, li.ROOF_WALL):
        whole = sum(x.quantity for x in now.lines if x.item == i)
        assert now._share(of(now, i)) == pytest.approx(of(now, i).quantity / whole)
    [q] = [q for q in now.questions if q.id == "wall_behind"]
    assert {(now.lines[n - 1].storey, now.lines[n - 1].item) for s in q.spots for n in s.moves} == {(F, i) for i in THREE}


# ---- two readings -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("first", [ROOF, AIR])
def test_a_wall_to_the_roof_space_in_one_reading_only_is_asked_about_on_every_length(first):
    rs = readings(floor(*SMALL))
    roof, air = looked(rs, {"S": ROOF}), looked(rs, {})
    now = run(*((roof, air) if first == ROOF else (air, roof)))
    assert all(any(y.kind == "differ" for y in of(now, i).doubts) for i in (li.OUTSIDE_WALL, li.ROUND))
    if first == ROOF:
        assert not of(now, li.ROOF_WALL).clear and any("the second reading did not find it" in y.found for y in of(now, li.ROOF_WALL).doubts)
    else:
        assert [x.quantity for x in now.extra if (x.storey, x.item) == (F, li.ROOF_WALL)] == pytest.approx([5.3])


def test_the_second_reading_s_number_is_taken_for_the_line_answered_alone():
    """The metres are on one line in one reading and on another in the other: the line not answered stays in doubt, so none is counted twice unseen."""
    rs = readings(floor(*SMALL))
    pair = looked(rs, {"S": ROOF}), looked(rs, {})
    before = run(*pair)
    place = next(y.place for y in of(before, li.OUTSIDE_WALL).doubts if y.kind == "differ")
    now = run(*pair, said={place: next(c.key for c in qs.choices(next(y for y in of(before, li.OUTSIDE_WALL).doubts if y.kind == "differ")) if c.does == qs.OTHER)})
    assert of(now, li.OUTSIDE_WALL).quantity == pytest.approx(17.2)
    assert all(any(not y.settled for y in of(now, i).doubts) for i in (li.ROUND, li.ROOF_WALL))


# ---- the draft take-off --------------------------------------------------------------------------------------------

def test_the_draft_has_each_length_once_with_the_list_s_number():
    held = h.hold(looked(readings(floor(*SMALL)), {"S": ROOF, "N": UNSURE}))
    lines = li.lines(held)
    draft = dr.draft(lines, needs.not_measured(lines, held.model.storeys) + needs.left_out(held), held.doubts)
    for item in THREE:
        [x] = [x for g in draft.groups for x in g.lines if (x.line.storey, x.line.item) == (F, item)]
        assert x.ref.startswith("X.") and x.line in lines
    [q] = [q for q in draft.causes if q.short.startswith("what is behind a stretch")]
    assert q.amount == pytest.approx({"m": sum(x.quantity for x in lines if x.storey == F and x.item in THREE)})


def test_no_other_storey_moves():
    was, now = (li.lines(h.hold(x)) for x in (readings(floor(*SMALL)), small("S")))
    assert [(x.key, x.quantity) for x in was if x.storey == G] == [(x.key, x.quantity) for x in now if x.storey == G]


def test_no_total_holds_any_of_the_three():
    """Walls have no total, of a storey or of the house, so no metre is counted in one a second time."""
    lines = li.lines(h.hold(small("S")))
    assert {x.item for x in lines if x.storey == F} >= set(THREE) and any(x.what == li.TOTAL for x in lines)
    assert [x.key for x in lines if x.item in THREE and x.what == li.TOTAL] == []
