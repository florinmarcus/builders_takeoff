"""What is behind each stretch of a floor's outside walls, from two saved looks to the list (W1.408; architecture/design/roof-space.md). Every storey is drawn by
code, sizes invented: the ground floor is 8.6 x 6.6 m outside, walls 0.3 m thick."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace as Made

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import behind as bh
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from bim.joblist.compare import doorways_apart, pair_rooms
from tests import joblist_house as d
from tests.test_joblist_doubts import F, G
from tests.test_joblist_roof_space import floor, readings

AIR, ROOF, UNSURE = bh.AIR, bh.ROOF, bh.UNSURE
KIND = "wall_behind"
SMALL = (1.5, 1.5, 6.5, 4.5)              # 5 x 3 m inside: 16.0 + 4 x 0.3 = 17.2 m along the middle, 18.4 m outside; it cannot be laid on the floor below


def looked(rs, say, other=None):
    """The same readings with two looks at the upper floor. `say`: a wall's name, or (name, number of the stretch along it), to its word; the rest is open air."""
    held = h.hold(rs)
    names = {i: k[1] for k, i in held.ids.items() if k[0] == F and i in held.model.walls}
    places, count, out = bh.to_look_at(held.model, F), {}, {}
    for (b, at), x in zip(places.items(), bh.stretches(held.model, F), strict=True):
        n = names[x.wall]
        count[n] = count.get(n, 0) + 1
        words = [s.get((n, count[n]), s.get(n, AIR)) for s in (say, say if other is None else other)]
        out[b] = {**{k: list(v) for k, v in at.items()}, "looks": words}
    return [rs[0], replace(rs[1], behind={"stretches": out})]


def got(rs):
    held = h.hold(rs)
    assert held.refused == []
    return held, {x.item: x for x in li.lines(held) if x.storey == F and not x.room and x.what != li.TOTAL}


def asked(held):
    return [x.text for x in held.doubts if x.kind == KIND]


# ---- the stretches ----------------------------------------------------------------------------------------------

def test_a_wall_is_cut_where_the_room_beside_it_changes():
    held = h.hold(readings(d.upper()))
    names = {i: k[1] for k, i in held.ids.items() if k[0] == F}
    cut = [(names[x.wall], names[x.room], round(x.end - x.start, 3)) for x in bh.stretches(held.model, F)]
    assert cut == [("S", "R1", 5.2), ("S", "R2", 3.1), ("E", "R2", 6.3), ("N", "R2", 3.1), ("N", "R1", 5.2), ("W", "R1", 6.3)]      # the middle of the wall between them, at 5.05 m


def test_a_length_beside_no_room_held_is_a_stretch_of_its_own():
    a = d.upper()
    del a["rooms"]["R2"]
    held = h.hold(readings(a))
    names = {i: k[1] for k, i in held.ids.items() if k[0] == F}
    cut = {(names[x.wall], names.get(x.room)): x.end - x.start for x in bh.stretches(held.model, F)}
    assert cut["S", None] + cut["S", "R1"] == pytest.approx(8.3) and cut["E", None] == pytest.approx(6.3) and len(cut) == 6


@pytest.mark.parametrize("up", [d.upper(), floor(*SMALL), d.moved(d.upper(), 30.0)])
def test_the_stretches_cover_every_wall_end_to_end(up):
    m = h.hold(readings(up)).model
    for w in (w for w in m.walls.values() if w.storey == F and w.external):
        of = [x for x in bh.stretches(m, F) if x.wall == w.id]
        assert of[0].start == 0 and of[-1].end == w.length and all(x.end == y.start for x, y in zip(of, of[1:], strict=False))


@pytest.mark.parametrize(("sides", "cut"), [
    ([("A", 0.0, 4.0), ("B", 4.1, 4.28), ("C", 4.38, 6.0)], [("A", 0.0, 4.33), ("C", 4.33, 6.0)]),            # B: 0.28 m, with half of each wall beside it
    ([("A", 0.0, 4.0), ("B", 4.1, 4.4), ("C", 4.5, 6.0)], [("A", 0.0, 4.05), ("B", 4.05, 4.45), ("C", 4.45, 6.0)]),
    ([("A", 0.0, 2.0), ("B", 2.1, 2.25), ("C", 2.3, 6.0)], [("A", 0.0, 2.05), ("C", 2.05, 6.0)]),             # the longer neighbour takes it
    ([("A", 0.0, 3.0), ("A", 3.2, 6.0)], [("A", 0.0, 6.0)]),                                                  # one room, its side broken by a boxing
    ([("A", 0.0, 3.0), ("A", 3.4, 6.0)], [("A", 0.0, 3.0), (None, 3.0, 3.4), ("A", 3.4, 6.0)])])
def test_a_side_under_300_mm_goes_with_its_longer_neighbour(sides, cut):
    wall = Made(id="W1", storey=F, external=True, start=(0.0, 0.0), end=(6.0, 0.0), length=6.0)
    rooms = {n: Made(id=n, storey=F, loops=[[Made(kind="wall", id="W1", start=(a, 0.1), end=(b, 0.1)) for x, a, b in sides if x == n]]) for n, *_ in sides}
    got = bh.stretches(Made(walls={"W1": wall}, rooms=rooms), F)
    assert [(x.room, pytest.approx(x.start), pytest.approx(x.end)) for x in got] == cut


# ---- the numbers ------------------------------------------------------------------------------------------------

def test_low_walls_come_off_the_outside_walls_and_get_their_own_line():
    """South and north, 5.3 m each along the middle and 5.6 m outside."""
    held, now = got(looked(readings(floor(*SMALL)), {"S": ROOF, "N": ROOF}))
    assert now[li.OUTSIDE_WALL].quantity == pytest.approx(17.2 - 10.6) and now[li.ROUND].quantity == pytest.approx(18.4 - 11.2) and now[li.ROOF_WALL].quantity == pytest.approx(10.6)
    assert {i: len(now[i].elements) for i in (li.OUTSIDE_WALL, li.ROUND, li.ROOF_WALL)} == {li.OUTSIDE_WALL: 2, li.ROUND: 2, li.ROOF_WALL: 2}
    assert "no closed ring" in now[li.ROUND].how and asked(held) == [] and "roof_behind" not in {x.kind for x in held.doubts}


def test_what_two_looks_say_is_read_by_eye_and_never_clear():
    for say in ({"S": ROOF}, {}):
        _, now = got(looked(readings(floor(*SMALL)), say))
        for x in (now[i] for i in (li.OUTSIDE_WALL, li.ROUND, li.ROOF_WALL) if i in now):
            assert x.known is Basis.BY_EYE and not x.clear and "read by eye, in two looks" in x.how


def test_all_open_air_moves_no_number():
    rs = readings(floor(*SMALL))
    was, now = got(rs)[1], got(looked(rs, {}))[1]
    assert {i: x.quantity for i, x in now.items()} == {i: x.quantity for i, x in was.items()}


def test_every_wall_to_the_roof_space_leaves_no_outside_line_and_never_a_nought():
    _, now = got(looked(readings(floor(*SMALL)), dict.fromkeys("SENW", ROOF)))
    assert now[li.ROOF_WALL].quantity == pytest.approx(17.2) and li.OUTSIDE_WALL not in now and li.ROUND not in now


@pytest.mark.parametrize("words", [((("S", 1), AIR), (("S", 2), ROOF)), ((("S", 1), ROOF), (("S", 2), AIR))])
def test_a_wall_that_is_a_room_s_and_then_a_loft_s_is_parted(words):
    """The upper floor of the drawn house laid beside a far bigger one, so that nothing is held against the looks."""
    rs = readings(d.upper(), low=floor(-5.0, -5.0, 14.0, 12.0))
    was, (_, now) = got(rs)[1], got(looked(rs, dict(words)))
    long = 5.2 if words[0][1] == ROOF else 3.1
    assert now[li.ROOF_WALL].quantity == pytest.approx(long) and now[li.OUTSIDE_WALL].quantity == pytest.approx(was[li.OUTSIDE_WALL].quantity - long)
    assert set(now[li.ROOF_WALL].elements) < set(now[li.OUTSIDE_WALL].elements)                       # it stands in both


def test_nothing_else_moves():
    rs = readings(floor(*SMALL))
    was, now = (li.lines(h.hold(x)) for x in (rs, looked(rs, {"S": ROOF})))
    mine = (li.OUTSIDE_WALL, li.ROUND, li.ROOF_WALL)
    assert [(x.key, x.quantity, x.basis) for x in was if x.storey == G or x.item not in mine] == [(x.key, x.quantity, x.basis) for x in now if x.storey == G or x.item not in mine]


def test_walls_that_do_not_close_are_measured_along_themselves():
    up = floor(*SMALL)
    up["walls"]["N"]["face_a"] = [[5.5, 4.8], [1.2, 4.8]]
    up["walls"]["N"]["face_b"] = [[5.5, 4.5], [1.5, 4.5]]
    up["rooms"] = {}
    rs = readings(up)
    was, (held, now) = got(rs)[1], got(looked(rs, {"S": ROOF}))
    assert not held.model.is_closed(F) and now[li.OUTSIDE_WALL].quantity + now[li.ROOF_WALL].quantity == pytest.approx(was[li.OUTSIDE_WALL].quantity) and li.ROUND not in now


# ---- what is not sure is asked, and stays where it was ------------------------------------------------------------

@pytest.mark.parametrize(("say", "other", "why"), [({"S": ROOF}, {"S": AIR}, bh.DISAGREE), ({"S": UNSURE}, {"S": UNSURE}, bh.UNSEEN), ({"S": UNSURE}, {"S": ROOF}, bh.UNSEEN), ({"S": AIR}, {"S": UNSURE}, bh.UNSEEN)])
def test_two_looks_that_differ_or_cannot_tell_are_a_question_and_the_metres_stay(say, other, why):
    rs = readings(floor(*SMALL))
    was, (held, now) = got(rs)[1], got(looked(rs, say, other))
    assert now[li.OUTSIDE_WALL].quantity == was[li.OUTSIDE_WALL].quantity and now[li.ROUND].quantity == was[li.ROUND].quantity and li.ROOF_WALL not in now
    [text] = asked(held)
    assert why in text and "5.3 m long" in text and all(now[i].basis is Basis.ASSUMED for i in (li.OUTSIDE_WALL, li.ROUND))


def test_a_stretch_not_said_is_named_on_the_line_of_the_others():
    held, now = got(looked(readings(floor(*SMALL)), {"S": ROOF, "N": UNSURE}))
    assert asked(held)[0] in now[li.ROOF_WALL].questions and now[li.ROOF_WALL].basis is Basis.ASSUMED and now[li.ROOF_WALL].quantity == pytest.approx(5.3)


@pytest.mark.parametrize("place", ["held", "found"])
def test_no_roof_space_behind_a_window(place):
    rs = looked(readings(floor(*SMALL)), {"S": ROOF, "N": ROOF})
    o = {"id": "O1", "kind": "window", "what": "window", "wall": "S", "at": [3.0, 1.35], "mark": "W1", "width": [1.0, "schedule"], "height": [1.2, "schedule"], "why": []}
    if place == "found":
        o = {**o, "at": [3.0, 0.95], "message": "no wall there"}      # beside the wall and not in it: no window is held
    empty = {"openings": [], "not_held": [], "loose_tags": [], "storey_questions": []}
    rs[1] = replace(rs[1], openings={**empty, "openings" if place == "held" else "not_held": [o]})
    held, now = got(rs)
    assert len(held.windows) == (place == "held") and bh.WINDOW in asked(held)[0] and len(asked(held)) == 1 and now[li.ROOF_WALL].quantity == pytest.approx(5.3)


def test_roof_space_over_the_outside_wall_below_is_asked():
    """The upper floor stands right on the ground floor: nothing is behind its walls but air."""
    held, now = got(looked(readings(d.upper()), {"W": ROOF}))
    assert held.laid == {F} and bh.OVER in asked(held)[0] and li.ROOF_WALL not in now


def jogged(x0=0.0):
    """`floor`, its south wall drawn as two that meet at 6.0 m: a plain box can be laid on another in more ways than one."""
    a = floor(x0)
    w = a["walls"].pop("S")
    (o0, o1), (i0, i1) = w["face_a"], w["face_b"]
    a["walls"] |= {n: {**d.wall((p, q), (r, s), True), "id": n} for n, p, q, r, s in (("S1", o0, [6.0, o0[1]], i0, [6.0, i0[1]]), ("S2", [6.0, o0[1]], o1, [6.0, i0[1]], i1))}
    side = a["rooms"]["R1"]["loops"][0]
    side[:1] = [{**side[0], "to": [6.0, i0[1]], "id": "S1"}, {**side[0], "from": [6.0, i0[1]], "id": "S2"}]
    return a


@pytest.mark.parametrize("window", [False, True])
def test_open_air_that_stands_in_over_a_room_below_is_asked_unless_it_has_a_window(window):
    """The floor is 4 m narrower than the one below it: its west wall stands in, over a room."""
    rs = looked(readings(jogged(4.0), low=jogged()), {})
    if window:
        o = {"id": "O1", "kind": "window", "what": "window", "wall": "W", "at": [3.85, 3.0], "mark": "W1", "width": [1.0, "schedule"], "height": [1.2, "schedule"], "why": []}
        rs[1] = replace(rs[1], openings={"openings": [o], "not_held": [], "loose_tags": [], "storey_questions": []})
    held, now = got(rs)
    assert held.laid == {F} and "could not be laid" not in now[li.ROUND].how
    assert [bh.SET_IN in x and "6.3 m long" in x for x in asked(held)] == [True] * (not window)


def test_roof_space_that_stands_in_from_the_walls_below_is_held_on_a_floor_that_is_laid():
    """The same floor: its west wall, 4 m in, is where a roof comes down. The other walls stand over those below."""
    held, now = got(looked(readings(jogged(4.0), low=jogged()), {"W": ROOF}))
    assert held.laid == {F} and asked(held) == [] and now[li.ROOF_WALL].quantity == pytest.approx(6.3)


@pytest.mark.parametrize(("long", "question"), [(0.9, False), (1.1, True)])
def test_open_air_set_in_is_asked_only_from_one_metre(long, question):
    """The west wall again, looked at in three parts: open air for so long in its middle, the roof space on both sides."""
    rs = looked(readings(jogged(4.0), low=jogged()), {"W": ROOF})
    s = rs[1].behind["stretches"]
    b, x = next((b, x) for b, x in s.items() if x["looks"][0] == ROOF)
    (p, q), far = (x["from"], x["to"]), 6.3
    one, two = ([a + (c - a) * t / far for a, c in zip(p, q, strict=True)] for t in (2.5, 2.5 + long))
    s |= {b: {"from": p, "to": one, "looks": [ROOF, ROOF]}, "B8": {"from": one, "to": two, "looks": [AIR, AIR]}, "B9": {"from": two, "to": q, "looks": [ROOF, ROOF]}}
    held, now = got(rs)
    assert [bh.SET_IN in x for x in asked(held)] == [True] * question and now[li.ROOF_WALL].quantity == pytest.approx(6.3 - long)


def test_a_floor_that_cannot_be_laid_on_the_one_below_says_so():
    held, now = got(looked(readings(floor(*SMALL)), {"S": ROOF}))
    assert held.laid == set() and all("could not be laid on the one below" in now[i].how for i in (li.OUTSIDE_WALL, li.ROUND, li.ROOF_WALL))


def test_one_look_alone_is_no_answer_and_a_wall_with_none_is_asked_about():
    rs = looked(readings(floor(*SMALL)), {"S": ROOF})
    saved = rs[1].behind["stretches"]
    first = next(iter(saved))
    for change in ({**saved, first: {**saved[first], "looks": [ROOF]}}, {k: x for k, x in saved.items() if k != first}):
        held, now = got([rs[0], replace(rs[1], behind={"stretches": change})])
        assert bh.NO_LOOK in asked(held)[0] and li.ROOF_WALL not in now


# ---- doors, the second reading, answers ---------------------------------------------------------------------------

def test_a_door_to_the_loft_is_an_inside_door():
    out = {"wall": "S", "at": [3.0, 1.35], "hole": [0.8, 2.0], "mark": "D9"}
    rs = readings(floor(*SMALL), doors=d.doors(outside=[out]))
    was, now, air = (got(x)[1] for x in (rs, looked(rs, {"S": ROOF}), looked(rs, {"N": ROOF})))
    assert li.OUTSIDE_DOOR in was and li.INSIDE_DOOR not in was and li.OUTSIDE_DOOR in air and li.INSIDE_DOOR not in air
    assert li.INSIDE_DOOR in now and li.OUTSIDE_DOOR not in now and now[li.INSIDE_DOOR].quantity == 1


def loft_door(wide=0.8):
    return readings(floor(*SMALL), doors=d.doors(outside=[{"wall": "S", "at": [3.0, 1.35], "hole": [wide, 2.0], "mark": "D9"}]))


def test_the_floor_in_the_doorway_goes_with_a_door_to_the_loft():
    """The hole 0.8 m wide in a wall 0.3 m thick."""
    now, air = (got(looked(loft_door(), say))[1] for say in ({"S": ROOF}, {}))
    assert now[li.DOORWAY].quantity == pytest.approx(0.8 * 0.3) and li.DOORWAY not in air


@pytest.mark.parametrize(("say", "said"), [({"S": ROOF}, [F]), ({}, [])])
def test_a_door_to_the_loft_with_no_width_is_named_as_not_measured(say, said):
    held, now = got(looked(loft_door(None), say))
    assert li.DOORWAY not in now and [x.storey for x in needs.left_out(held) if x.name == li.DOORWAY] == said


def test_a_door_that_leads_to_the_loft_in_one_reading_only_is_asked_about():
    roof, air = looked(loft_door(), {"S": ROOF}), looked(loft_door(), {})
    for (one, two), item, there in (((roof, air), li.INSIDE_DOOR, "outside"), ((air, roof), li.OUTSIDE_DOOR, "inside")):
        now = an.work((one, two), (), (), None)
        x = next(x for x in now.lines if (x.storey, x.item) == (F, item))
        assert not x.clear and any(f"has it in an {there} wall" in y.text for y in x.doubts)
        ours = [x for x in now.lines if (x.storey, x.item) == (F, li.DOORWAY)]
        assert [x.quantity for x in ours] == pytest.approx([0.24] * (item == li.INSIDE_DOOR)) and all(not x.clear for x in ours)


@pytest.mark.parametrize(("one", "two", "floors"), [
    ((0.8, ROOF), (0.8, ROOF), (0.24, 0.24)), ((0.8, ROOF), (None, ROOF), (0.24, 0.0)), ((None, ROOF), (0.8, ROOF), (0.0, 0.0)),      # no width in the first: asked about at the door, which has a line
    ((0.8, ROOF), (0.8, AIR), (0.0, 0.0)), ((0.8, AIR), (0.8, ROOF), (0.0, 0.24)), ((0.8, AIR), (0.8, AIR), (0.0, 0.0))])
def test_the_floor_in_the_doorways_of_two_readings_is_compared_as_each_has_the_door(one, two, floors):
    a, b = (h.hold(looked(loft_door(wide), {"S": say})).model for wide, say in (one, two))
    assert doorways_apart(a, b, pair_rooms(a, b))[F] == pytest.approx(floors)


def test_a_door_to_the_loft_the_first_reading_does_not_have_is_an_inside_door_lost():
    base = looked(readings(floor(*SMALL)), {"S": ROOF})
    for say, kind in (({"S": ROOF}, "inside_door_lost"), ({}, "outside_door_lost")):
        now = an.work((base, looked(loft_door(), say)), (), (), None)
        assert [x.kind for x in now.both[0].doubts if x.kind.endswith("door_lost")] == [kind]


@pytest.mark.parametrize("closes", [True, False])
@pytest.mark.parametrize("off", ["S", "E"])
def test_no_wall_comes_off_whole_where_a_part_of_it_may_be_on_the_other_line(closes, off):
    """An answer to a look at the plans says that a wall does not count. What each line holds of that wall is not its whole length, so nothing is taken off and the answer is written down."""
    up = floor(*SMALL)
    if not closes:
        up["walls"]["N"]["face_a"], up["walls"]["N"]["face_b"], up["rooms"] = [[5.5, 4.8], [1.2, 4.8]], [[5.5, 4.5], [1.5, 4.5]], {}
    rs = looked(readings(up), {"S": ROOF})
    seen = [an.Seen(F, "Which wall counts?", (li.OUTSIDE_WALL,), ("S", "E"), (qs.Choice("off", "Not that one", qs.LESS, less=(off,)), qs.Choice("on", "All")))]
    was, now = (an.work((rs, rs), (), seen, said) for said in (None, {seen[0].place: "off"}))
    for item in (li.OUTSIDE_WALL, li.ROOF_WALL):
        x, y = (next(x for x in w.lines if (x.storey, x.item) == (F, item)) for w in (was, now))
        assert y.quantity == pytest.approx(x.quantity) and y.elements == x.elements and [z.settled for z in y.doubts if z.kind == "looked"] == [False]


def test_the_second_reading_takes_the_same_looks_by_place():
    """Its walls are drawn a little otherwise, and have other numbers."""
    first = looked(readings(floor(*SMALL)), {"S": ROOF})
    walls = floor(1.52, 1.5, 6.5, 4.51)
    walls["walls"] = dict(reversed(walls["walls"].items()))
    second = [first[0], replace(readings(walls)[1], behind=first[1].behind)]
    now = an.work((first, second), (), (), None)
    x = next(x for x in now.lines if x.item == li.ROOF_WALL)
    assert x.quantity == pytest.approx(5.3) and not any(q.kind in ("differ", "only_second", KIND) for q in x.doubts) and pair_rooms(now.both[0].model, now.both[1].model)


def test_a_wall_the_second_reading_has_longer_is_asked_about_not_passed_over():
    first = looked(readings(floor(*SMALL)), {"S": ROOF})
    held, now = got([first[0], replace(readings(floor(1.5, 1.5, 7.5, 4.5))[1], behind=first[1].behind)])
    assert any(bh.NO_LOOK in x for x in asked(held)) and now[li.ROOF_WALL].quantity == pytest.approx(5.3, abs=0.2)


@pytest.mark.parametrize(("said", "settled"), [("air", True), ("roof", False), ("unknown", False)])
def test_each_stretch_is_answered_by_itself(said, settled):
    rs = looked(readings(d.upper(), low=floor(-5.0, -5.0, 14.0, 12.0)), {"S": UNSURE})
    base = an.work((rs, rs), (), (), None)
    [q] = [q for q in base.questions if q.id == KIND]
    assert len(q.spots) == 2 and len({s.place for s in q.spots}) == 2                                 # one wall, two rooms beside it
    now = an.work((rs, rs), (), (), {q.spots[0].place: said})
    left = [s for q in now.questions if q.id == KIND for s in q.spots if not s.settled]
    assert len(left) == (1 if settled else 2)


# ---- every way out (roof-space.md, "Where the metres go") ---------------------------------------------------------

def damaged(change):
    """Both looks say the roof space of the south wall; then `change` spoils its saved stretch."""
    rs = looked(readings(floor(*SMALL)), {"S": ROOF})
    x = next(x for x in rs[1].behind["stretches"].values() if x["looks"][0] == ROOF)
    change(x)
    return rs


@pytest.mark.parametrize(("change", "why"), [
    (lambda x: x.update(looks=["loft", "loft"]), bh.NO_WORD), (lambda x: x.update(looks=["Roof space", "Roof space"]), bh.NO_WORD), (lambda x: x.update(looks=[ROOF]), bh.NO_LOOK),
    (lambda x: x.update(looks=ROOF), bh.NO_LOOK), (lambda x: x.pop("looks"), bh.NO_LOOK), (lambda x: x.pop("to"), bh.NO_LOOK), (lambda x: x.update({"to": x["from"]}), bh.NO_LOOK)])
def test_a_saved_look_that_is_spoiled_is_asked_about_and_its_metres_stay(change, why):
    held, now = got(damaged(change))
    assert [why in x for x in asked(held)] == [True] and li.ROOF_WALL not in now
    assert now[li.OUTSIDE_WALL].quantity == pytest.approx(17.2) and KIND in {x.kind for x in now[li.OUTSIDE_WALL].doubts if x.moves(li.OUTSIDE_WALL)}


@pytest.mark.parametrize("saved", [{}, {"stretches": {}}])
def test_a_file_with_no_stretch_in_it_asks_about_every_wall(saved):
    rs = readings(floor(*SMALL))
    held, now = got([rs[0], replace(rs[1], behind=saved)])
    assert len(asked(held)) == 4 and all(bh.NO_LOOK in x for x in asked(held)) and now[li.OUTSIDE_WALL].quantity == pytest.approx(17.2) and not now[li.OUTSIDE_WALL].clear


def test_what_the_bim_model_refuses_is_asked_about_and_its_metres_stay(monkeypatch):
    """A window is held in the south wall, and our own look for it is blinded: only the BIM model's rule is left."""
    monkeypatch.setattr(bh, "_has_window", lambda *_: False)
    up = floor(*SMALL)
    o = {"id": "O1", "kind": "window", "what": "window", "wall": "S", "at": [3.0, 1.35], "mark": "W1", "width": [1.0, "schedule"], "height": [1.2, "schedule"], "why": []}
    rs = looked(readings(up), {"S": ROOF})
    rs[1] = replace(rs[1], openings={"openings": [o], "not_held": [], "loose_tags": [], "storey_questions": []})
    held = h.hold(rs)
    now = {x.item: x for x in li.lines(held) if x.storey == F and not x.room}
    assert ["window" in x for x in asked(held)] == [True] and any("behind-window" in x for x in held.refused)
    assert li.ROOF_WALL not in now and now[li.OUTSIDE_WALL].quantity == pytest.approx(17.2) and not now[li.OUTSIDE_WALL].clear


def test_two_saved_stretches_over_each_other_in_other_words_are_asked_about():
    rs = looked(readings(floor(*SMALL)), {"S": ROOF})
    s = rs[1].behind["stretches"]
    b, x = next((b, x) for b, x in s.items() if x["looks"][0] == ROOF)
    s["B9"] = {**x, "from": [2.5, x["from"][1]], "to": [4.0, x["to"][1]], "looks": [AIR, AIR]}
    held, now = got(rs)
    assert [bh.DISAGREE in t for t in asked(held)] == [True] and li.ROOF_WALL not in now and now[li.OUTSIDE_WALL].quantity == pytest.approx(17.2)


def test_a_look_at_the_lowest_floor_is_used_too():
    """No floor stands below it, so nothing drawn is held against the looks."""
    one = readings(floor(*SMALL))[1]
    names = {i: k[1] for k, i in h.hold([one]).ids.items()}
    m = h.hold([one]).model
    looks = {b: {**at, "looks": [ROOF if names[x.wall] == "S" else AIR] * 2} for (b, at), x in zip(bh.to_look_at(m, F).items(), bh.stretches(m, F), strict=True)}
    now = {x.item: x for x in li.lines(h.hold([replace(one, behind={"stretches": looks})])) if x.storey == F}
    assert now[li.ROOF_WALL].quantity == pytest.approx(5.3) and now[li.OUTSIDE_WALL].quantity == pytest.approx(17.2 - 5.3)


def twice():
    """A store stands in the middle of the bedroom's south side, so the bedroom is beside that wall at two places."""
    a = floor(-3.0, 1.0, 9.0, 6.0)
    a["walls"] |= {n: {**d.wall(p, q), "id": n} for n, p, q in (("P", ((2.0, 1.0), (2.0, 3.0)), ((2.1, 1.0), (2.1, 2.9))), ("Q", ((4.0, 3.0), (4.0, 1.0)), ((3.9, 2.9), (3.9, 1.0))),
                                                              ("V", ((2.0, 3.0), (4.0, 3.0)), ((2.1, 2.9), (3.9, 2.9))))}
    big = d.room("RG1", ["Bedroom"], d.loop(((-3.0, 1.0), "wall", "S", "b"), ((2.0, 1.0), "wall", "P", "a"), ((2.0, 3.0), "wall", "V", "a"), ((4.0, 3.0), "wall", "Q", "a"),
                                            ((4.0, 1.0), "wall", "S", "b"), ((9.0, 1.0), "wall", "E", "b"), ((9.0, 6.0), "wall", "N", "b"), ((-3.0, 6.0), "wall", "W", "b")), 56.0)
    small = d.room("RG2", ["Store"], d.loop(((2.1, 1.0), "wall", "S", "b"), ((3.9, 1.0), "wall", "Q", "b"), ((3.9, 2.9), "wall", "V", "b"), ((2.1, 2.9), "wall", "P", "b")), 3.42)
    return d.storey(a["walls"], {"R1": big, "R2": small}, [("Bedroom", (0.0, 4.5)), ("Store", (3.0, 2.0))])


@pytest.mark.parametrize("bare", [False, True])
def test_two_stretches_of_one_wall_beside_one_room_or_none_are_two_places(bare):
    """An answer to one says nothing of the other."""
    up = twice()
    if bare:                                                  # the bedroom could not be held: no room beside the wall, at both ends
        del up["rooms"]["R1"]
    rs = looked(readings(up, low=floor(-9.0, -9.0, 20.0, 20.0)), {("S", 1): UNSURE, ("S", 3): UNSURE})
    base = an.work((rs, rs), (), (), None)
    [q] = [q for q in base.questions if q.id == KIND]
    assert len({s.place for s in q.spots}) == len(q.spots) == 2
    now = an.work((rs, rs), (), (), {q.spots[0].place: "air"})
    x = next(x for x in now.lines if (x.storey, x.item) == (F, li.OUTSIDE_WALL))
    assert [s.settled for q in now.questions if q.id == KIND for s in q.spots].count(False) == 1 and any(y.kind == KIND and y.moves(x.item) for y in x.doubts)


def test_no_area_is_given_and_the_list_says_why():
    held, now = got(looked(readings(floor(*SMALL)), {"S": ROOF}))
    assert now[li.ROOF_WALL].unit == "m" and any(x.name == "Walls to the roof space, area" and x.storey == F for x in needs.left_out(held))


def test_a_reading_nobody_looked_behind_is_as_before():
    held, now = got(readings(floor(*SMALL)))
    assert held.model.backings == {} and li.ROOF_WALL not in now and [x.kind for x in held.doubts].count("roof_behind") == 1
