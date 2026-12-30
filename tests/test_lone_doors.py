"""A door drawn where no wall is held (W1.377; design: architecture/design/bim-reader-job.md, "A door with no wall"). Every value is invented."""
from __future__ import annotations

import json
import math
from itertools import pairwise

import pytest

from bim.bimmodel import (
    Basis,
    BimModel,
    LoneDoorIn,
    OpeningIn,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.reader.job.doors import Host, swings
from bim.reader.job.lone_doors import in_front, lone
from tests import joblist_house as d
from tests.test_joblist_answers import place_of, read, run
from tests.test_joblist_doubts import G

HERE = Source("P-1", 1, "drawn by the test")


# ---- found on the plan --------------------------------------------------------------------------------------

def swing(x, y, r=0.8, way=1, leaf=True):
    """A door hinged at (x, y) that shuts along the x axis, to the right or (`way` -1) to the left, its leaf open up the y axis."""
    arc = [(x + way * r * math.cos(n * math.pi / 24), y + r * math.sin(n * math.pi / 24)) for n in range(13)]
    return [*pairwise(arc), *([((x, y), (x, y + r))] if leaf else [])]


def found(lines, walls=(), standing=(), taken=()):
    return lone(swings(lines), lines, walls, standing, taken)


def test_a_swing_with_its_leaf_and_no_door_there_is_found_where_it_shuts():
    one, = found(swing(1, 1))
    assert one.leaves == 1 and one.width == pytest.approx(0.8, abs=0.01) and one.middle == pytest.approx((1.4, 1.0), abs=0.01)


def test_a_curve_with_no_leaf_is_no_sign():
    assert found(swing(1, 1, leaf=False)) == []


def test_two_leaves_that_shut_against_each_other_are_one_door():
    one, = found([*swing(1, 1), *swing(2.6, 1, way=-1)])
    assert one.leaves == 2 and one.width == pytest.approx(1.6, abs=0.01) and one.middle == pytest.approx((1.8, 1.0), abs=0.01)


def test_two_doors_side_by_side_that_open_the_same_way_are_two():
    assert [x.leaves for x in found([*swing(1, 1), *swing(1.8, 1)])] == [1, 1]


@pytest.mark.parametrize(("place", "doors"), [(((1.0, 1.3), (1.8, 1.3)), 0), (((1.4, 1.1), (1.4, 1.9)), 1), (((1.0, 1.8), (1.8, 1.8)), 1)])
def test_a_door_of_ours_there_the_same_way_takes_it(place, doors):
    """Off its wall by 0.3 m: the same door. In a wall that crosses, or 0.8 m away: another."""
    assert len(found(swing(1, 1), standing=[place])) == doors


def test_the_swing_of_a_door_that_stands_is_not_looked_at_again():
    """Its leaf is drawn shut, so it seems to shut at the other end of its curve, square to the door held."""
    lines = [*swing(1, 1, leaf=False), ((1, 1), (1.8, 1))]
    held = ((1.0, 1.0), (1.8, 1.0))
    assert len(found(lines, standing=[held])) == 1 and found(lines, standing=[held], taken=swings(lines)) == []


def test_a_leaf_drawn_to_both_ends_shuts_by_the_wall():
    wall = Host("W1", ((0.95, 0.0), (0.95, 3.0)), ((0.85, 0.0), (0.85, 3.0)))
    one, = found([*swing(1, 1), ((1, 1), (1.8, 1))], walls=[wall])
    assert one.middle == pytest.approx((1.0, 1.4), abs=0.01)


# ---- in front of an opening we hold --------------------------------------------------------------------------

BEHIND = Host("W1", ((-2.0, 0.0), (6.0, 0.0)), ((-2.0, -0.1), (6.0, -0.1)))            # the wall, and in it the opening
HOLE = ((1.0, -0.05), (2.6, -0.05))
PAIR = [*swing(1, 0.7), *swing(2.6, 0.7, way=-1)]                                      # its leaves open away from the wall


def sides(x0, x1, y0=0.0, y1=0.7):
    return [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]


def faces(lines, hole=HOLE, walls=(BEHIND,), y=0.7):
    one, = [x for x in found(lines) if x.middle[1] == pytest.approx(y, abs=0.05)]
    return in_front(one, {"K1": ("W1", hole)}, walls, lines)


@pytest.mark.parametrize("y", [0.3, 0.7, 2.0])
def test_a_pair_hung_before_an_opening_with_closed_sides_is_in_front_of_it_however_far(y):
    assert faces([*swing(1, y), *swing(2.6, y, way=-1), *sides(0.95, 2.65, 0.0, y)], y=y) == ("K1", pytest.approx(y + 0.05, abs=0.01))


def test_a_side_drawn_in_pieces_closes_too():
    left = [((0.95, 0.0), (0.95, 0.4)), ((0.9, 0.38), (0.9, 0.7))]
    assert faces([*PAIR, *left, ((2.65, 0.0), (2.65, 0.7))])


def test_across_a_corridor_with_open_sides_it_is_another_door():
    assert faces(PAIR) is None
    assert faces([*PAIR, *sides(-1.5, 5.5)]) is None                                    # the ends of the corridor
    assert faces([*PAIR, ((0.95, 0.0), (0.95, 0.7))]) is None                           # one side only
    assert faces([*PAIR, *sides(0.95, 2.65, 0.0, 0.4)]) is None                         # half the way


def test_a_lobby_wider_than_its_doors_holds_both_doors():
    assert faces([*swing(1.4, 1.2), *sides(0.95, 2.45, 0.0, 1.2)], ((1.3, -0.05), (2.1, -0.05)), y=1.2) is None


def test_a_lobby_as_wide_as_its_door_is_asked_about():
    assert faces([*swing(1.4, 1.2), *sides(1.35, 2.25, 0.0, 1.2)], ((1.3, -0.05), (2.1, -0.05)), y=1.2)[0] == "K1"


@pytest.mark.parametrize(("off", "front"), [(0.08, True), (0.11, True), (0.14, False), (0.24, False)])
def test_the_sides_stand_at_the_ends_of_the_leaf_or_it_is_another_door(off, front):
    assert (faces([*PAIR, *sides(1 - off, 2.6 + off)]) is not None) == front
    assert (faces([*PAIR, *sides(0.95, 2.6 + off)]) is not None) == front              # one side is enough to part them


def test_a_pair_across_a_room_lined_with_units_is_another_door():
    """Units 0.6 m deep at both sides, their ends and a wall's face well off the leaves."""
    units = [((x, 0.1 + 0.6 * n), (x, 0.7 + 0.6 * n)) for x in (0.7, 3.0) for n in range(5)]
    assert faces([*swing(1, 2.6), *swing(2.6, 2.6, way=-1), *units, *sides(0.4, 3.3, 0.0, 2.6)], y=2.6) is None


def test_two_doors_side_by_side_are_two():
    """In one line of wall, 0.65 m from middle to middle; and one before the wall that covers next to nothing of the opening."""
    assert faces([*swing(1, -0.05, r=0.6), *sides(0.95, 1.65, -0.5, 0.5)], ((1.65, -0.05), (2.25, -0.05)), y=-0.05) is None
    assert faces([*swing(0.1, 0.7), *sides(0.05, 2.65)], y=0.7) is None


def test_with_a_wall_between_or_square_to_it_it_is_another_door():
    """Doors at the two sides of one wall, and a leaf that shuts square to the wall."""
    between = Host("W2", ((0.0, 0.4), (4.0, 0.4)), ((0.0, 0.3), (4.0, 0.3)))
    assert faces([*PAIR, *sides(0.95, 2.65)], walls=(BEHIND, between)) is None
    turned = [((-y + 2.5, x), (-v + 2.5, u)) for (x, y), (u, v) in swing(0.3, 0.7)]
    one, = found(turned)
    assert in_front(one, {"K1": ("W1", HOLE)}, (BEHIND,), [*turned, *sides(0.95, 2.65)]) is None


# ---- held by itself -----------------------------------------------------------------------------------------

def model():
    m = BimModel()
    q = m.ask("heights not printed", "G", ("G",)).id
    none = Value(None, Basis.MISSING, q)
    m.add_storey(StoreyIn("G", none, none, HERE))
    r = m.add_wall(WallIn(storey="G", face_a=((0, 0), (4, 0)), face_b=((0, 0.1), (4, 0.1)), external=False, source=HERE, basis=Basis.SCALED, height=none, own_wall=True, status="new", type_question=q))
    assert r.accepted, r
    return m, q


def by_itself(q, shut=((1.0, 2.0), (1.8, 2.0)), basis=Basis.ASSUMED, wide=0.8, **more):
    return LoneDoorIn("G", shut, Value(wide, basis, q), HERE, "single", **more)


def test_a_door_by_itself_is_held_and_is_no_opening():
    m, q = model()
    r = m.add_lone_door(by_itself(q))
    assert r.accepted and list(m.lone_doors) == [r.id] and m.openings == {} and m.lone_doors[r.id].width.basis is Basis.ASSUMED


@pytest.mark.parametrize(("change", "rule"), [
    ({"basis": Basis.SCALED}, "lone-door-asked"), ({"q": "Q99"}, "basis-unanswered"), ({"q": None}, "basis-unanswered"), ({"wide": 0.0}, "opening-size"),
    ({"shut": ((1.0, 0.15), (1.8, 0.15))}, "lone-door-has-wall"), ({"shut": ((1.0, math.nan), (1.8, 2.0))}, "bad-geometry")])
def test_a_door_by_itself_is_refused_and_leaves_the_bim_model_as_it_was(change, rule):
    m, q = model()
    before = m.snapshot()
    r = m.add_lone_door(by_itself(**{"q": q} | change))
    assert not r.accepted and r.rule == rule and m.snapshot() == before


def test_a_door_that_crosses_a_wall_or_stands_clear_of_it_has_none():
    m, q = model()
    assert m.add_lone_door(by_itself(q, ((2.0, 0.1), (2.0, 0.9)))).accepted and m.add_lone_door(by_itself(q, ((1.0, 0.4), (1.8, 0.4)))).accepted


def test_no_two_doors_stand_at_one_place():
    m, q = model()
    assert m.add_lone_door(by_itself(q)).accepted
    assert m.add_lone_door(by_itself(q, ((1.1, 2.1), (1.9, 2.1)))).rule == "openings-overlap"
    hole = OpeningIn("W1", "door", Value(1.0, Basis.SCALED), Value(0.0, Basis.ASSUMED, q), Value(0.8, Basis.SCALED), Value(None, Basis.MISSING, q), HERE, status="new")
    assert m.add_opening(hole).accepted
    assert m.add_lone_door(by_itself(q, ((1.4, -0.2), (1.4, 0.6)))).rule == "openings-overlap"


# ---- on the list --------------------------------------------------------------------------------------------

def alone(what="inside door", at=(6.5, 3.0), i="S1", **more):
    x, y = at
    held = "O1" if what in ("inside door", "cupboard door") else None
    return {"id": i, "at": [x, y], "shut": [[x - 0.4, y], [x + 0.4, y]], "width_m": 0.8, "leaf": "single", "what": what, "mark": None, "held": held, **more}


IN_WALL = d.door(1, "P", (5.05, 1.0))


def with_alone(*doors, inside=(IN_WALL,)):
    return read(doors={**d.doors(*inside), "alone": list(doors)})


def told(work):
    return {x.key: (round(x.quantity, 6), x.basis, x.questions) for x in work.lines}


@pytest.mark.parametrize("what", ["inside door", "cupboard door"])
def test_the_list_counts_it_as_assumed_and_nothing_else_moves(what):
    was, now = told(run(with_alone())), told(run(with_alone(alone(what))))
    new, = set(now) - set(was)
    assert new[1] == li.INSIDE_DOOR and "no wall held" in new[2] and now[new][:2] == (1, Basis.ASSUMED) and len(now[new][2]) == 1
    assert {k: now[k] for k in was} == was


def test_no_door_there_takes_it_off_and_yes_settles_it():
    base = run(with_alone(alone()))
    place = place_of(base, "lone_door")
    out = run(with_alone(alone()), said={place: "no"})
    assert told(out) == told(run(with_alone())) and any(x.name == "A door left out by your answer" for x in needs.left_out(out.both[0]))
    line, = [x for x in run(with_alone(alone()), said={place: "yes"}).lines if "no wall held" in x.what]
    assert line.quantity == 1 and line.basis is Basis.SAID


def test_the_other_words_count_nothing():
    was = told(run(with_alone()))
    for what in ("outside door", "screen or shower door", "not a door", "cannot tell", "not asked"):
        now = run(with_alone(alone(what)))
        assert {k: v[0] for k, v in told(now).items()} == {k: v[0] for k, v in was.items()}
        asked = [x.kind for x in now.both[0].doubts if x.at == (6.5, 3.0)]
        assert asked == {"outside door": ["outside_door_lost"], "screen or shower door": ["screen_door"], "not a door": []}.get(what, ["inside_door_lost"])


def test_a_screens_door_is_said_by_name():
    assert "A screen's or a shower's door" in {x.name for x in needs.left_out(run(with_alone(alone("screen or shower door"))).both[0])}


FACED = {"id": "D1", "far_m": 0.65}


@pytest.mark.parametrize(("inside", "kind"), [(IN_WALL, "door_in_front"), ({**IN_WALL, "kind": "opening", "leaf": "not said", "leaf_w": None}, "door_before_way")])
def test_a_door_in_front_of_an_opening_is_one_question_on_it_and_no_number_moves(inside, kind):
    was, now = run(with_alone(inside=(inside,))), run(with_alone(alone(held=None, faces=FACED), inside=(inside,)))
    h = now.both[0]
    asked = [x for x in h.doubts if x.at == (6.5, 3.0) or x.kind.startswith("door_") and "in front" in x.text]
    assert [x.kind for x in asked] == [kind] and "0.65 m in front" in asked[0].text and asked[0].about[0] in h.model.openings
    numbers = [sorted((k[:3], v[0]) for k, v in told(x).items()) for x in (now, was)]      # a door in question has a line of its own: the same number, no longer clear
    assert not h.model.lone_doors and numbers[0] == numbers[1]


def test_with_its_opening_taken_out_the_door_in_front_is_still_asked_about():
    got = h.hold(read(doors={**d.doors(IN_WALL), "alone": [alone(held=None, faces={"id": "K9", "far_m": 0.65})]}))
    assert "inside_door_lost" in {x.kind for x in got.doubts}


def test_one_the_bim_model_refuses_is_asked_about():
    """It runs along a held wall, so it is no door by itself."""
    got = run(with_alone(alone(at=(5.05, 4.0), shut=[[5.05, 3.6], [5.05, 4.4]])))
    assert not got.both[0].model.lone_doors and "inside_door_lost" in {x.kind for x in got.both[0].doubts}


def test_two_readings_with_the_door_one_way_and_the_other_have_the_same_door():
    lone_here = alone(at=(5.05, 4.0), shut=[[4.65, 4.0], [5.45, 4.0]])
    one, two = with_alone(lone_here), with_alone(inside=(IN_WALL, d.door(2, "P", (5.05, 4.0))))
    for a, b in ((one, two), (two, one)):
        said = [x.text for x in run(a, b).both[0].doubts]
        assert not [x for x in said if "second reading" in x and "door" in x.lower()]
    only_one = [x.text for x in run(one, with_alone()).both[0].doubts]
    assert any("did not find this door" in x for x in only_one)
    assert any("Our second reading found a door here with no wall held" in x.text for x in run(with_alone(), one).both[0].doubts)


@pytest.mark.parametrize("turned", [False, True])
def test_no_door_there_takes_it_out_of_both_readings_when_one_has_it_in_a_wall(turned):
    lone_here = alone(at=(5.05, 4.0), shut=[[4.65, 4.0], [5.45, 4.0]])
    both = (with_alone(lone_here), with_alone(inside=(IN_WALL, {**d.door(2, "P", (5.05, 4.0)), "mark": None, "doubts": ["no swing is drawn and no tag stands by it"]})))
    both = both[::-1] if turned else both
    base = run(*both)
    place, = {x.place for x in base.both[0].doubts if x.kind in ("lone_door", "door") and any(i in base.both[0].model.lone_doors or base.both[0].model.openings[i].offset.number > 2 for i in x.about if i[0] == "O")}
    out = run(*both, said={place: "no"})
    for h_ in out.both:
        assert not h_.model.lone_doors and len(h_.model.openings) == 1
    assert not [x.text for x in out.both[0].doubts if x.kind.endswith("door_lost")]


def test_a_saved_run_from_before_reads_as_it_did():
    got = h.hold(read(doors=d.doors(IN_WALL)))
    assert not got.model.lone_doors and [x.quantity for x in li.lines(got) if x.storey == G and x.item == li.INSIDE_DOOR] == [1]


# ---- the step, whole ----------------------------------------------------------------------------------------

def test_the_step_asks_once_with_one_picture_and_holds_what_is_said(tmp_path):
    pytest.importorskip("pymupdf")
    from tests import test_ask_once_more as step
    from tests.test_rooms_step import SIDES, WHOLE
    from tests.test_rooms_step import read as rooms
    step.drawn_room(tmp_path)
    kept = (tmp_path / "run" / "answers.json").read_text()
    rooms(tmp_path / "again", SIDES | WHOLE, [((3, 0), (3, 4)), *swing(1, 1.5), *swing(3.7, 1.5, leaf=False)], words=(("Store", (4, 2)),)) if (tmp_path / "again").mkdir() is None else None
    (tmp_path / "again" / "run" / "answers.json").write_text(kept)
    (tmp_path / "again" / "sheets.json").write_text('{"schedules": [], "plans": []}')
    answer = {"S": {"S1": {"what": "inside door"}}}
    r, asked, folder = step.run(tmp_path / "again", "doors", {"S": {"S1": {"what": "a fence"}}}, answer)
    assert r.returncode == 0, r.stderr
    assert len(asked) == 2 and asked[0].rstrip().endswith("- S1") and "a word outside the set: S1 'a fence'" in asked[1]
    assert [x.name for x in (folder / "doors" / "near").iterdir()] == ["S1.png"]
    got = step.saved(folder, "doors/doors")
    one, = got["alone"]
    assert (one["what"], bool(one["held"]), got["doors"], got["ai_calls"]) == ("inside door", True, [], 2) and one["width_m"] == pytest.approx(0.8, abs=0.02)
    again, asked, _ = step.run(tmp_path / "again", "doors", more=("--saved",))
    assert again.returncode == 0 and not asked and step.saved(folder, "doors/doors")["alone"] == json.loads(json.dumps(got["alone"]))
    (folder / "doors" / "near.json").unlink()
    step.run(tmp_path / "again", "doors", more=("--saved",))
    one, = step.saved(folder, "doors/doors")["alone"]
    assert (one["what"], one["held"]) == ("not asked", None)
