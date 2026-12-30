"""The roof lights of a saved reading into the BIM model and the list (W1.419; architecture/design/bim-reader-job.md, "Roof lights"). The house is `joblist_house.py`, every
size invented: Landing 5.0 x 6.0 = 30.0 m2 and Bathroom 2.9 x 6.0 = 17.4 m2 upstairs; Garage 17.4 m2, Kitchen + Dining Room 25.59 m2 and Utility 4.0 m2 below."""
from __future__ import annotations

from types import SimpleNamespace

import joblist_house as d
import pytest

from bim.bimmodel import Basis
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist import questions as qs
from bim.joblist import roof_lights as rl

G, F = "Ground floor", "First floor"


def light(n, x, y, a, b, what="roof light"):
    return {"id": f"K{n}", "at": [x + a / 2, y + b / 2], "corners": [[x, y], [x + a, y], [x + a, y + b], [x, y + b]], "word": "", "what": what}


def word(n, x, y, text="RL3"):
    return {"id": f"K{n}", "at": [x, y], "corners": None, "word": text, "what": "cannot tell"}


def held(upper=(), lower=(), far=0.0, room=None, change=None):
    """`far`: the upper plan is drawn so far east on its sheet. `change`: what is said of a room upstairs."""
    a, b = d.ground(), d.upper()
    if change:
        b["rooms"][room].update(change)
    if far:
        b = d.moved(b, far)
    a["roof_lights"], b["roof_lights"] = list(lower), list(upper)
    return h.hold([h.Reading(G, a, d.doors(), 50, "P-1"), h.Reading(F, b, d.doors(), 50, "P-2")])


def ceiling(x, what, st=F):
    return next(y.quantity for y in li.lines(x, nrm.HOLES) if (y.storey, y.item, y.what) == (st, li.CEILING, what))


def asked(x):
    return [y for y in x.doubts if y.kind == "roof_light"]


def test_a_roof_light_comes_off_the_ceiling_it_is_drawn_in_and_nothing_is_asked():
    x = held([light(1, 1, 1, 1.5, 1.2)])
    assert ceiling(x, "Landing") == pytest.approx(30.0 - 1.8) and ceiling(x, "Bathroom") == pytest.approx(17.4)
    (one,) = x.model.ceiling_holes.values()
    assert one.basis is Basis.SCALED and one.source.drawing == "P-2" and "roof light" in one.source.how and not asked(x)


def test_a_reading_with_no_such_step_is_as_before():
    a, b = (h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, d.upper(), d.doors(), 50, "P-2")]) for _ in range(2))
    assert li.lines(a) == li.lines(b) == li.lines(held()) and a.doubts == held().doubts


@pytest.mark.parametrize("what", ["hatch", "something else"])
def test_what_is_no_roof_light_takes_nothing_off_and_is_not_asked_about(what):
    x = held([light(1, 1, 1, 1.5, 1.2, what)])
    assert ceiling(x, "Landing") == pytest.approx(30.0) and not x.model.ceiling_holes and not asked(x)


@pytest.mark.parametrize("one", [light(1, 1, 1, 1.5, 1.2, "cannot tell"), word(1, 2, 2)])
def test_what_nobody_can_tell_takes_nothing_off_and_is_asked_about(one):
    x = held([one])
    assert ceiling(x, "Landing") == pytest.approx(30.0)
    (q,) = asked(x)
    assert q.kind == "roof_light" and [x.model.rooms[i].names for i in q.about] == [("Landing",)] and q.storey == F


def test_one_over_a_wall_is_one_question_on_both_rooms_and_comes_off_neither():
    x = held([light(1, 4.5, 1, 1.4, 1.2)])
    assert (ceiling(x, "Landing"), ceiling(x, "Bathroom")) == (pytest.approx(30.0), pytest.approx(17.4))
    (q,) = asked(x)
    assert {x.model.rooms[i].names[0] for i in q.about} == {"Landing", "Bathroom"} and "wall" in q.text


def test_two_that_lie_over_each_other_come_off_once():
    x = held([light(1, 1, 1, 1.5, 1.2), light(2, 1.2, 1, 1.5, 1.2)])
    assert ceiling(x, "Landing") == pytest.approx(30.0 - 1.8) and len(asked(x)) == 1


def test_one_in_a_space_with_no_ceiling_is_asked_about():
    x = held([light(1, 6, 1, 1.5, 1.2)], room="R2", change={"is": "stair", "ceiling": "none", "names": []})
    (q,) = asked(x)
    assert "no ceiling" in q.text and ceiling(x, "Landing") == pytest.approx(30.0)


@pytest.mark.parametrize(("x0", "off"), [(2.0, 1.2), (2.25, 0.9), (2.6, 0.48), (3.2, 0.0)])
def test_part_over_a_stair_only_what_is_ceiling_comes_off_however_the_box_lies(x0, off):
    """The Landing is 3.0 x 6.0 = 18.0 m2, open to a stair of 2.0 x 6.0 m on its east side; the light is 1.5 x 1.2 m from x0."""
    b = d.upper()
    b["rooms"]["R1"] = d.room("RG1", ["Landing"], d.loop(((0, 0), "wall", "S", "b"), ((3, 0), "open", "G1", None), ((3, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b")), 18.0, "corridor")
    b["rooms"]["R3"] = {**d.room("RG3", [], d.loop(((3, 0), "wall", "S", "b"), ((5, 0), "wall", "P", "a"), ((5, 6), "wall", "N", "b"), ((3, 6), "open", "G1", None)), 12.0, "stair"), "ceiling": "none"}
    b["roof_lights"] = [light(1, x0, 1, 1.5, 1.2)]
    x = h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, b, d.doors(), 50, "P-2")])
    assert ceiling(x, "Landing") == pytest.approx(18.0 - off) and ["no ceiling" in q.text for q in asked(x)] == ([] if off else [True])


def test_in_a_slope_it_comes_off_as_drawn_assumed_under_the_slope_s_own_question():
    x = held([light(1, 1, 1, 1.5, 1.2)], room="R1", change={"ceiling": "sloping or stepped"})
    (one,) = x.model.ceiling_holes.values()
    assert one.basis is Basis.ASSUMED and "How steep" in x.model.questions[one.question].cause and ceiling(x, "Landing") == pytest.approx(28.2)


# ---- the ceiling under a floor above: a light is taken off where the ceiling is the roof
# The upper storey as drawn stands over all of the ground floor; `small` leaves its Bathroom out, so that the Garage has a roof of its own.

LOW = light(1, 5.8, 1, 1.5, 1.2)                 # in the Garage


def small():
    """The first floor over the west side only: 5.0 x 6.0 m."""
    a = d.upper()
    walls = d.ring()
    for i, (o, n) in {"S": (((-0.3, -0.3), (5.3, -0.3)), ((0, 0), (5, 0))), "E": (((5.3, -0.3), (5.3, 6.3)), ((5, 0), (5, 6))), "N": (((5.3, 6.3), (-0.3, 6.3)), ((5, 6), (0, 6)))}.items():
        walls[i] = d.wall(o, n, True)
    a = d.room("RG1", ["Landing"], d.loop(((0, 0), "wall", "S", "b"), ((5, 0), "wall", "E", "b"), ((5, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b")), 30.0, "corridor")
    return d.storey(walls, {"R1": a}, [("Landing", (2.0, 3.0))])


def under(monkeypatch, up, lower=(LOW,), upper=(), shift=(0.0, 0.0), leave=()):
    """`shift`: how the first floor stands over the ground floor, None where it is not known. `leave`: walls upstairs that were not read."""
    a = d.ground()
    a["roof_lights"], up["roof_lights"] = list(lower), list(upper)
    up["walls"] = {i: w for i, w in up["walls"].items() if i not in leave}
    monkeypatch.setattr(h.pl, "shift_down", lambda *_: shift)
    return h.hold([h.Reading(G, a, d.doors(), 50, "P-1"), h.Reading(F, up, d.doors(), 50, "P-2")])


def test_one_in_a_lower_roof_clear_of_the_floor_above_comes_off(monkeypatch):
    x = under(monkeypatch, small())
    assert ceiling(x, "Garage", G) == pytest.approx(17.4 - 1.8) and not asked(x)
    assert not any("no floor above" in y.how for y in li.lines(x, nrm.HOLES))


def test_the_same_where_the_upper_plan_stands_elsewhere_on_its_sheet(monkeypatch):
    x = under(monkeypatch, d.moved(small(), 20.0), shift=(-20.0, 0.0))
    assert ceiling(x, "Garage", G) == pytest.approx(15.6) and not asked(x)


def test_outside_a_floor_whose_walls_do_not_close_it_comes_off_as_a_wall_shows_its_outside(monkeypatch):
    """A stray outside wall further north keeps the floor from closing."""
    up = small()
    up["walls"]["X"] = d.wall(((0, 10.3), (3, 10.3)), ((0, 10), (3, 10)), True)
    x = under(monkeypatch, up)
    assert not x.model.is_closed(F) and ceiling(x, "Garage", G) == pytest.approx(15.6) and not asked(x)


def test_one_under_no_room_but_inside_walls_that_do_not_close_is_asked_about(monkeypatch):
    up = d.upper()
    up["rooms"].pop("R2")
    x = under(monkeypatch, up, leave=("W",))
    assert ceiling(x, "Garage", G) == pytest.approx(17.4) and ["do not know if" in q.text for q in asked(x)] == [True]


def test_the_same_when_one_side_wall_of_that_floor_was_not_read_at_all(monkeypatch):
    """Two ways out are open now; the inside wall still shows a held room before it, so it is inside."""
    up = d.upper()
    up["rooms"].pop("R2")
    x = under(monkeypatch, up, leave=("W", "E", "S"))
    assert ceiling(x, "Garage", G) == pytest.approx(17.4) and len(asked(x)) == 1


def test_beside_a_wall_with_no_held_room_behind_it_is_asked_about(monkeypatch):
    up = small()
    up["rooms"].clear()
    x = under(monkeypatch, up, leave=("W",))
    assert ceiling(x, "Garage", G) == pytest.approx(17.4) and len(asked(x)) == 1


def test_one_drawn_again_on_the_plan_above_comes_off_there_only(monkeypatch):
    x = under(monkeypatch, d.upper(), upper=[light(1, 5.8, 1, 1.5, 1.2)])
    assert (ceiling(x, "Garage", G), ceiling(x, "Bathroom")) == (pytest.approx(17.4), pytest.approx(15.6)) and not asked(x)


def test_one_under_the_floor_above_where_none_is_drawn_is_asked_about(monkeypatch):
    x = under(monkeypatch, d.upper(), upper=[light(1, 1, 1, 1.5, 1.2)])
    assert (ceiling(x, "Garage", G), ceiling(x, "Landing")) == (pytest.approx(17.4), pytest.approx(28.2))
    (q,) = asked(x)
    assert q.storey == G and "where none is drawn" in q.text


def test_under_it_wherever_the_upper_plan_stands_on_its_sheet(monkeypatch):
    x = under(monkeypatch, d.moved(d.upper(), 20.0), shift=(-20.0, 0.0))
    assert ceiling(x, "Garage", G) == pytest.approx(17.4) and ["where none is drawn" in q.text for q in asked(x)] == [True]


BOX_AT_0 = ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))


@pytest.mark.parametrize(("external", "rooms_on", "outside"), [(True, "b", True), (False, "b", False), (True, "ab", False), (True, "", False), (None, "", False)])
def test_which_side_of_a_wall_is_the_outside_is_told_by_its_rooms(external, rooms_on, outside):
    """One wall east of the box, its face a towards it; None: no wall at all, so nothing shows where that floor is."""
    wall = SimpleNamespace(id="W1", storey=F, external=external, face_a=((3, -2), (3, 2)), face_b=((3.3, -2), (3.3, 2)))
    room = SimpleNamespace(storey=F, loops=[[SimpleNamespace(kind="wall", id="W1", face=f) for f in rooms_on]])
    assert rl._outside(SimpleNamespace(walls={} if external is None else {"W1": wall}, rooms={"R1": room}), F, BOX_AT_0) is outside


def test_one_half_under_the_floor_above_is_asked_about(monkeypatch):
    x = under(monkeypatch, small(), lower=[light(1, 5.12, 1, 1.0, 1.0)], shift=(0.5, 0.0))
    assert ceiling(x, "Garage", G) == pytest.approx(17.4) and len(asked(x)) == 1


def test_where_the_storeys_are_not_laid_the_lower_one_is_asked_about_and_every_upper_one_comes_off(monkeypatch):
    """One below, three alike above and one of another size."""
    x = under(monkeypatch, d.upper(), upper=[light(1, 1, 1, 1.5, 1.2), light(2, 6, 1, 1.5, 1.2), light(3, 1, 4, 1.2, 1.5), light(4, 6, 4, 1.0, 1.1)], shift=None)
    assert (ceiling(x, "Garage", G), ceiling(x, "Landing"), ceiling(x, "Bathroom")) == (pytest.approx(17.4), pytest.approx(30.0 - 3.6), pytest.approx(17.4 - 1.8 - 1.1))
    (q,) = asked(x)
    assert q.storey == G and "1.20 x 1.50 m" in q.text and "3 like it are drawn" in q.text


def test_an_upper_one_over_a_stair_takes_nothing_off_and_both_are_asked_about(monkeypatch):
    up = d.upper()
    up["rooms"]["R2"].update({"is": "stair", "ceiling": "none", "names": []})
    x = under(monkeypatch, up, upper=[light(1, 5.8, 1, 1.5, 1.2)], shift=None)
    assert ceiling(x, "Garage", G) == pytest.approx(17.4) and [q.storey for q in asked(x)] == [G, F]


def test_on_a_storey_with_none_read_above_it_comes_off():
    a = d.ground()
    a["roof_lights"] = [LOW]
    x = h.hold([h.Reading(G, a, d.doors(), 50, "P-1")])
    assert ceiling(x, "Garage", G) == pytest.approx(15.6) and not asked(x)


def test_the_line_says_so_where_no_floor_above_was_read():
    """A floor that was not read is known to nobody: the light comes off, and not in silence."""
    x = held([light(1, 1, 1, 1.5, 1.2)])
    how = {(y.storey, y.what): y.how for y in li.lines(x, nrm.HOLES) if y.item == li.CEILING}
    assert "no floor above was read" in how[F, "Landing"] and "no floor above" not in how[F, "Bathroom"] + how[G, "Garage"]


def test_an_answer_that_it_is_no_roof_light_settles_it():
    assert qs.ASKED["roof_light"][1][0].does == qs.SETTLES
