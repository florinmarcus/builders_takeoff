"""Holes in floors and ceilings on the list, by the standard (W1.313; architecture/design/measuring.md, "Holes in floors and ceilings").
The house is drawn in `joblist_house.py`; every size is invented and worked out by hand. Landing 5.0 x 6.0 m, Bathroom 2.9 x 6.0 m from x = 5.1."""
from __future__ import annotations

import joblist_house as d
import pytest

from bim.bimmodel import Basis, CeilingHoleIn, Source
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist.doubts import text

G, F, SEEN = "Ground floor", "First floor", Source("S-1", 1, "read by eye: drawn by the test")


def box(x, y, a, b):
    return (x, y), (x + a, y), (x + a, y + b), (x, y + b)


def holed(monkeypatch, *shapes, room="Landing", upper=None):
    """The house with holes of these shapes in its first floor, wherever they stand."""
    left = list(shapes)
    monkeypatch.setattr(eye, "outline", lambda x, loop: left.pop(0))
    seen = tuple(eye.Hole(room, (1.0, 1.0), SEEN, (0.0, 0.0)) for _ in shapes)
    return h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, upper or d.upper(), d.doors(), 50, "P-2", seen=seen)])


def listed(held):
    return li.lines(held, nrm.HOLES)


def get(lines, st, item, what):
    return next(x for x in lines if (x.storey, x.item, x.what) == (st, item, what))


BIG = "Kitchen + Dining Room (one open space)"


@pytest.mark.parametrize(("shape", "off"), [
    (box(2, 2, 1.2, 1.2), 1.44),          # over 1 m2, inside
    (box(2, 2, 1.0, 0.9), 0.0),           # 0.9 m2, inside
    (box(2, 2, 1.0, 1.0), 0.0),           # 1 m2 itself stays in
    (box(2, 0, 1.0, 0.9), 0.9),           # 0.9 m2, at the edge
    (box(2, 0.008, 1.0, 0.9), 0.9),       # 8 mm off the wall is at the edge
    (box(2, 0.05, 1.0, 0.9), 0.0),        # 50 mm off it is not
    (box(0, 0, 3.0, 2.0), 6.0)])          # a stairwell in the corner
def test_a_hole_comes_off_by_its_size_and_its_place(monkeypatch, shape, off):
    got = listed(holed(monkeypatch, shape))
    for st, item, what, whole in ((F, li.FLOOR, "Landing", 30.0), (G, li.CEILING, BIG, 25.59)):
        x = get(got, st, item, what)
        assert x.quantity == pytest.approx(whole - off)
        assert "NRM 2 3.2.1 and section 28" in x.how and ("left in" in x.how) == (off == 0.0) and ("less" in x.how.split(";")[0]) == (off > 0.0)


def test_a_total_is_the_sum_of_its_lines_with_a_small_hole_put_back(monkeypatch):
    got = listed(holed(monkeypatch, box(2, 2, 1.0, 0.9), box(0, 0, 1.0, 0.5)))
    for st, item in ((F, li.FLOOR), (G, li.CEILING)):
        rooms = [x.quantity for x in got if (x.storey, x.item) == (st, item) and x.what != li.TOTAL]
        assert get(got, st, item, li.TOTAL).quantity == pytest.approx(sum(rooms))
    assert get(got, F, li.FLOOR, "Landing").quantity == pytest.approx(29.5)


def test_a_hole_in_two_rooms_is_judged_whole_and_not_by_each_share(monkeypatch):
    """1.0 x 1.4 m over the wall between them: 0.7 and 0.56 m2 of floor, each under 1 m2."""
    monkeypatch.setattr(h.holes, "hole_in_storey", lambda *_: None)     # the reading names one room for a hole; the validator lets it lie in two
    got = listed(holed(monkeypatch, box(4.5, 2, 1.0, 1.4)))
    assert get(got, F, li.FLOOR, "Landing").quantity == pytest.approx(29.3)
    assert get(got, F, li.FLOOR, "Bathroom").quantity == pytest.approx(17.4 - 0.56)


def test_the_plain_quantities_know_no_limit(monkeypatch):
    held = holed(monkeypatch, box(2, 2, 1.0, 0.9))
    assert get(li.lines(held), F, li.FLOOR, "Landing").quantity == pytest.approx(29.1)
    assert get(listed(h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1")])), G, li.FLOOR, "Garage") == get(li.lines(h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1")])), G, li.FLOOR, "Garage")


# ---- a space with no floor upstairs opens the ceiling under it ----------------------------------------------

def says(a, word, x, y):
    """The word printed at this place, and taken for no room's name."""
    a["unsure_texts"] = [*a["unsure_texts"], {"text": word, "box": [*d.at(x - 0.05, y + 0.1), *d.at(x + 0.05, y)]}]
    return a


def upstairs(label, ceiling="none", by=0.0, word=None, **more):
    """`word`: what the sheet prints in it; none said: its label's own word."""
    u = says(d.upper(), word or label.upper(), 6.5, 3.0)
    u["rooms"]["R2"] |= {"is": label, "ceiling": ceiling, "names": [], **more}            # the space over the garage, 17.40 m2
    u["names_read"] = u["names_read"][:1] + [{"name": n, "at": d.at(6.5, 3.0)} for n in more.get("names", ())]
    for t in u["unsure_texts"] if by else ():
        t["box"] = [v + by * 1000 / 50 * (n % 2 == 0) for n, v in enumerate(t["box"])]
    return d.moved(u, by) if by else u


def two(u, *over):
    return h.hold([h.Reading(st, a, d.doors(), 50, "P-1") for st, a in ((G, d.ground()), (F, u), *over)])


OPEN = text("open_above")


@pytest.mark.parametrize("label", ["stair", "lift", "void"])
def test_the_ceiling_under_a_space_with_no_floor_is_open_and_not_asked_about(label):
    held = two(upstairs(label, by=20.0))
    got = listed(held)
    assert not [x for x in got if (x.storey, x.item, x.what) == (G, li.CEILING, "Garage")] 
    garage = next(r.id for r in held.model.rooms.values() if r.names == ("Garage",))
    assert not any(x.kind == "open_above" and garage in x.about for x in held.doubts)
    assert get(got, G, li.FLOOR, "Garage").quantity == pytest.approx(17.4)


def strip(word=None):
    """A dead space 0.25 m wide between two walls, 1.50 m2, which the reading's label calls a void."""
    u = d.upper()
    u["walls"]["Q"] = {**d.wall(((5.35, 0), (5.35, 6.0)), ((5.45, 0), (5.45, 6.0))), "id": "Q"}
    u["rooms"]["R2"] = d.room("RG2", [], d.loop(((5.1, 0), "wall", "S", "b"), ((5.35, 0), "wall", "Q", "a"), ((5.35, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b")), 1.5, "void") | {"ceiling": "none"}
    u["rooms"]["R3"] = d.room("RG3", ["Bathroom"], d.loop(((5.45, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.45, 6.0), "wall", "Q", "b")), 15.3)
    return says(u, word, 5.2, 3.0) if word else u


@pytest.mark.parametrize("word", [None, "A/C unit", "Lift"])
def test_a_gap_between_two_walls_labelled_a_void_takes_nothing_off_unless_the_sheet_says_void(word):
    held = two(strip(word))
    x = get(listed(held), G, li.CEILING, "Garage")
    assert not held.model.holes and x.quantity == pytest.approx(17.4) and OPEN in x.questions


@pytest.mark.parametrize("word", ["VOID", "Void over garage"])
def test_the_same_gap_with_void_printed_in_it_comes_off(word):
    held = two(strip(word))
    x = get(listed(held), G, li.CEILING, "Garage")
    assert x.quantity == pytest.approx(17.4 - 1.5) and OPEN not in x.questions


@pytest.mark.parametrize(("label", "name"), [("lift", "Lift 1"), ("stair", "Stairwell"), ("stair", "Staircase"), ("void", "Void")])
def test_the_word_may_be_the_space_s_printed_name(label, name):
    held = two(upstairs(label, word="x", names=[name]))
    assert [x.storey for x in held.model.holes.values()] == [F]


def test_a_stair_on_the_top_storey_with_no_word_stays_a_question():
    held = two(upstairs("stair", word="UP"))
    assert not held.model.holes and OPEN in get(listed(held), G, li.CEILING, "Garage").questions


def test_one_whose_place_below_is_not_found_stays_a_question(monkeypatch):
    monkeypatch.setattr("bim.joblist.places.shift_down", lambda *_: None)
    held = two(upstairs("stair"))
    assert not held.model.holes and OPEN in get(listed(held), G, li.CEILING, li.TOTAL).questions


@pytest.mark.parametrize("label", ["shaft", "cannot tell"])
def test_a_space_that_may_start_on_its_own_floor_stays_a_question(label):
    held = two(upstairs(label))
    x = get(listed(held), G, li.CEILING, "Garage")
    assert not held.model.holes and OPEN in x.questions and x.quantity == pytest.approx(17.4)


def test_a_stair_with_a_storey_above_may_only_go_up_and_stays_a_question():
    held = two(upstairs("stair"), ("Second floor", upstairs("stair")))
    assert {x.storey for x in held.model.holes.values()} == {"Second floor"}
    assert OPEN in get(listed(held), G, li.CEILING, "Garage").questions


@pytest.mark.parametrize(("room", "under", "m2"), [("R1", BIG, 25.59), ("R2", "Garage", 17.4)])       # over all of the big room; over part of the garage
def test_a_space_whose_outline_is_a_guess_takes_nothing_off_and_stays_a_question(room, under, m2):
    u = upstairs("void")
    if room == "R1":
        u = says(d.upper(), "VOID", 2.5, 3.0)
        u["rooms"]["R1"] |= {"is": "void", "ceiling": "none", "names": []}
        u["names_read"] = u["names_read"][1:]
    else:                                                     # its north side is a line our code drew, 2 m short of the wall
        u["rooms"]["R2"]["loops"] = [d.loop(((5.1, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 4.0), "assumed", "X1", None), ((5.1, 4.0), "wall", "P", "b"))]
        u["rooms"]["R2"]["outline_m2"] = 11.6
    u["rooms"][room]["outline_basis"] = "assumed"
    held = two(u)
    x = get(listed(held), G, li.CEILING, under)
    assert not held.model.holes and x.quantity == pytest.approx(m2) and OPEN in x.questions


# ---- only a word, and the answers ---------------------------------------------------------------------------

def lift(seen=(), word="Lift"):
    a = d.ground()
    a["unsure_texts"] = [{"text": word, "box": [*d.at(5.4, 0.5), *d.at(5.6, 0.4)]}]
    r = [h.Reading(G, a, d.doors(), 50, "P-1", seen=seen)]
    return r, r


SHAFT = (eye.Hole("Garage", (1.326, 0.993), SEEN, (5.1, 0.0)),)
PLACE = f"lift_in|{G}|R3"


@pytest.mark.parametrize(("word", "kind", "key"), [("Lift", "lift_in", "stops"), ("Void", "void_in", "some"), ("Stair", "stair_in", "some")])
def test_a_word_alone_keeps_the_number_its_doubt_and_the_reason(word, kind, key):
    for said in ({}, {f"{kind}|{G}|R3": key}):
        x = get(an.work(lift(word=word), said=said).lines, G, li.FLOOR, "Garage")
        assert x.quantity == pytest.approx(17.4) and x.basis is Basis.ASSUMED and any("no outline and no size" in q for q in x.questions)


def test_a_lift_with_its_printed_size_comes_off_and_is_not_asked_about():
    w = an.work(lift(SHAFT))
    x = get(w.lines, G, li.FLOOR, "Garage")
    assert x.quantity == pytest.approx(17.4 - 1.326 * 0.993) and "less 1.32 m2" in x.how and nrm.HOLES.words in x.how
    assert "lift_in" not in {q.id for q in w.questions} and x.questions == ()


def test_an_old_answer_the_outline_made_needless_is_read_and_changes_nothing():
    _, (step,) = an.play(lift(SHAFT), (), (), [an.Answer("lift_in", {PLACE: "stops"})])
    assert step.changes == [] and step.chosen == ("Yes, there is a hole for the lift (not needed: its outline is known)",)
    for wrong in (an.Answer("lift_in", {PLACE: "nonsense"}), an.Answer("lift_in", {f"lift_in|{G}|R2": "stops"}), an.Answer("lift_in", {f"lift_in|{G}|R9": "stops"}), an.Answer("lift_in", {f"lift_in|{G}": "stops"}),
                  an.Answer("door", {f"door|{G}|R3": "yes"})):
        with pytest.raises(ValueError):
            an.play(lift(SHAFT), (), (), [wrong])


def test_an_old_answer_about_a_ceiling_the_outline_opens_is_read_too():
    r = [h.Reading(st, a, d.doors(), 50, "P-1") for st, a in ((G, d.ground()), (F, upstairs("lift")))]
    _, (step,) = an.play((r, r), (), (), [an.Answer("open_above", {f"open_above|{G}|R3": "yes"})])
    assert step.changes == [] and "not needed" in step.chosen[0]


# ---- roof lights (W1.419): a hole in the room's own ceiling, the same rule for small ones -------------------------------------------------

def lit(held, room, *shapes, storey=F):
    closed, held.model._closed = held.model._closed, set()          # `hold` closes each storey; the step that offers roof lights will do so before that
    rid = next(r.id for r in held.model.rooms.values() if r.storey == storey and room in r.names)
    for shape in shapes:
        got = held.model.add_ceiling_hole(CeilingHoleIn(rid, shape, SEEN, Basis.SCALED))
        assert got.accepted, got
    held.model._closed = closed
    return held


@pytest.mark.parametrize(("shape", "off"), [
    (box(2, 2, 1.2, 1.2), 1.44),          # over 1 m2, inside
    (box(2, 2, 1.0, 0.9), 0.0),           # 0.9 m2, inside: stays in
    (box(2, 0, 1.0, 0.9), 0.9)])          # 0.9 m2, at the edge
def test_a_roof_light_comes_off_its_own_ceiling_only_by_the_same_rule(monkeypatch, shape, off):
    before, held = listed(holed(monkeypatch)), holed(monkeypatch)
    got = listed(lit(held, "Landing", shape))
    x = get(got, F, li.CEILING, "Landing")
    assert x.quantity == pytest.approx(30.0 - off) and "the roof light in it" in x.how and ("left in" in x.how) == (off == 0.0) and "L1" in x.elements
    assert get(got, F, li.CEILING, li.TOTAL).quantity == pytest.approx(get(before, F, li.CEILING, li.TOTAL).quantity - off)
    changed = {(a.storey, a.item, a.what) for a, b in zip(before, got, strict=True) if a != b}
    assert changed <= {(F, li.CEILING, "Landing"), (F, li.CEILING, li.TOTAL), (li.HOUSE, li.CEILING, li.TOTAL)}


def test_a_void_above_and_a_roof_light_in_one_ceiling_are_each_named(monkeypatch):
    held = lit(holed(monkeypatch, box(2, 2, 1.2, 1.2)), "Kitchen", box(0.2, 0.2, 1.0, 1.5), storey=G)
    x = get(listed(held), G, li.CEILING, BIG)
    assert x.quantity == pytest.approx(25.59 - 1.44 - 1.5) and "less 1.44 m2 for the hole in the floor above" in x.how and "less 1.50 m2 for the roof light in it" in x.how
