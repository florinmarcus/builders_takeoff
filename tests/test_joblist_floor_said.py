"""A person says how much of a space that is not counted is floor (W1.470; architecture/design/quantities.md, "Floor that a person gave").
The house is drawn in `joblist_house.py`, every size invented: upstairs a west space of 30.00 m2, read as a stair here, and a Bathroom of 17.40 m2; downstairs 25.59 + 4.00 m2 under it."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, FloorSaidIn, HoleIn, Room, Source, Value
from bim.bimmodel import floor_said as mfs
from bim.joblist import answers as an
from bim.joblist import floor_said as fs
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import not_counted as nc
from bim.joblist.stairs import Seen
from tests import joblist_house as d
from tests.test_bim_holes import box
from tests.test_joblist_not_counted import (
    F,
    G,
    as_stair,
    drafted,
    gaps,
    read,
    total,
    two_scraps,
)

FLOOR_THERE = 'Floor given by you (sheet prints "Void" there)'
WHEN = "2026-03-02T09:02:00+00:00"
PLACE = "30.00 m2 at {:.2f};{:.2f}"


def up(names=("Stairs",)):
    return as_stair(d.upper(), names=names)


def at(readings, n=0):
    return nc.asked(h.hold(readings))[n]["space"]


def said(m2=None, ceiling=None, a=None, **more):
    """The house with this answer on the west space upstairs. `m2` None: all of it."""
    low, high = read(a or up(), **more)
    return [low, replace(high, floor_said=(fs.FloorAnswer(at([low, high]), m2, ceiling, WHEN),))]


def line(draft, item, what="Stairs", st=F):
    return next((x for x in draft.lines if (x.line.storey, x.line.item, x.line.what) == (st, item, what)), None)


def shown(draft):
    return [(x.line.storey, x.line.item, x.line.what, x.line.quantity, x.how, x.state, x.words) for x in draft.lines], [vars(x) for x in draft.not_measured], draft.causes


def judged(draft):
    return [x for x in draft.not_measured if x.name.startswith("No floor, by your answer")]


def test_none_of_it_is_floor_it_leaves_the_list_and_the_doubt_and_the_draft_says_that_a_person_judged_it():
    got = drafted(said(0))
    one, = judged(got)
    assert not gaps(got) and one.name == "No floor, by your answer: Stairs, 30.00 m2" and one.why == f"It was given by a person at gate 2, {WHEN}: none of it is floor."
    x = total(got)
    assert x.line.quantity == pytest.approx(17.4) and "ot in it" not in x.how and "you said: no floor in Stairs, 30.00 m2" in x.how and not [y for y in x.words if "left out" in y]
    assert line(got, li.FLOOR) is None is line(got, li.CEILING)


def test_none_keeps_the_hole_over_the_floor_below():
    was, now = (line(drafted(r), li.CEILING, "Utility", G) for r in (read(up()), said(0)))
    assert was is None is now                                 # the space lies over all of it


@pytest.mark.parametrize(("m2", "ceiling", "floor"), [(None, True, 30.0), (12.5, True, 12.5), (None, False, 30.0), (12.5, None, 12.5)])
def test_all_or_a_number_goes_on_the_floor_line_as_given_by_a_person_and_the_ceiling_only_if_said(m2, ceiling, floor):
    got = drafted(said(m2, ceiling))
    x, up_ = line(got, li.FLOOR), line(got, li.CEILING)
    assert x.line.quantity == pytest.approx(floor) and x.line.basis is Basis.SAID and x.state == "By your answer"
    assert f"iven by a person at gate 2, {WHEN}; its outline is 30.00 m2" in x.how and "its skirting and walls are not measured" in x.how
    assert total(got).line.quantity == pytest.approx(17.4 + floor) and total(got, st=li.HOUSE).line.quantity == pytest.approx(17.4 + floor + 46.99)
    assert not gaps(got) and not judged(got)
    assert any(y.name == "Skirting and walls: Stairs, 30.00 m2" for y in got.not_measured)
    assert (up_ and up_.line.quantity) == (pytest.approx(floor) if ceiling else None)
    unsaid = [y for y in got.not_measured if y.name == "Ceiling: Stairs, 30.00 m2"]
    mark = [y for y in total(got, li.CEILING).words if "nobody said whether a space whose floor a person gave has a ceiling" in y]
    assert bool(unsaid) is bool(mark) is (ceiling is None)
    assert total(got, li.CEILING).line.quantity == pytest.approx(17.4 + (floor if ceiling else 0))


def test_all_takes_the_hole_off_the_ceiling_below_and_a_number_leaves_it_in_doubt_and_says_why():
    whole, part = (drafted(said(m2, True)) for m2 in (None, 12.5))
    plain = drafted(read(d.upper()))
    for what in ("Kitchen + Dining Room (one open space)", "Utility"):
        assert line(whole, li.CEILING, what, G).line.quantity == pytest.approx(line(plain, li.CEILING, what, G).line.quantity)
        assert not [y for y in line(whole, li.CEILING, what, G).words if "above" in y]
    x = total(part, li.CEILING, G)
    assert x.line.quantity == pytest.approx(total(drafted(read(up())), li.CEILING, G).line.quantity)
    assert x.state == "In doubt" and any("a part of the space above was given as floor, and all of it is off this ceiling" in y for y in x.words)


def test_a_space_said_to_be_all_floor_holds_no_stair_so_the_storeys_stair_is_asked_about_again():
    def asked(r):
        return [x for x in h.hold(r).doubts if x.storey == F and x.kind in ("no_stair", "stair_in")]
    assert not asked(read(up())) and not asked(said(12.5)) and asked(said())


def test_after_all_the_doubt_on_the_stair_gives_its_true_reason():
    """W1.472: a person gave the space read as the stair as floor, so "no stair was found" is false."""
    for names, called in ((("Stairs",), "Stairs, 30.00 m2"), (("Void",), "Void, 30.00 m2")):
        words = total(drafted(said(a=up(names)))).words
        assert any(f"no stair is held on this storey, as a person gave all of {called}, as floor, so none is taken off" in y for y in words) and not any("was found" in y for y in words)
    text = next(x.text for x in h.hold(said()).doubts if x.kind == "no_stair" and x.storey == F)
    assert text.startswith("No stair is held on this storey, as a person gave all of Stairs, 30.00 m2, as floor, and nothing shows where it is")
    # a void given as floor says nothing of the stair: none was found
    a = d.upper()
    a["rooms"]["R1"] |= {"is": "room", "names": ["Living Room"]}
    a["rooms"]["R2"] |= {"is": "void", "names": ["Void"], "ceiling": "none"}
    assert any("no stair was found on this storey" in y for y in total(drafted(said(a=a))).words)


@pytest.mark.parametrize("m2", [0, 12.5])
def test_a_storeys_total_by_your_answer_is_no_question_of_the_whole_house(m2):
    got = drafted(said(m2, True))
    assert total(got).state == "By your answer" and "First floor total is a question" not in total(got, st=li.HOUSE).how
    assert "First floor total is a question of its own" in total(drafted(said()), st=li.HOUSE).how          # "all": where the stair is is open


@pytest.mark.parametrize(("names", "what"), [(("Void",), FLOOR_THERE), (("Landing", "Void"), 'Landing (sheet prints "Void" there)'), (("Stairs",), "Stairs")])
def test_a_line_of_floor_that_a_person_gave_is_not_called_void(names, what):
    held = read(up(names))
    if not nc.asked(h.hold(held)):                            # with a room's name in it the rule counts it already (W1.462)
        assert names == ("Landing", "Void")
        return
    got = drafted(said(12.5, True, up(names)))
    assert line(got, li.FLOOR, what).line.quantity == 12.5 == line(got, li.CEILING, what).line.quantity


def test_a_space_where_the_sheet_prints_void_is_not_said_to_be_a_stair():
    one, = gaps(drafted(read(up(("Void",)))))
    assert one.why.startswith("We took it for a void,") and 'the sheet prints "Void" there' in one.why
    assert gaps(drafted(read(up())))[0].why.startswith("We took it for a stair,")


def test_a_hole_we_hold_in_the_space_comes_off_all_and_off_the_most():
    """A stair drawn 0.9 x 3.0 m in the Bathroom that runs on into the space: what lies there is off already."""
    def held(*answer):
        m = h.hold(read(up(())))
        rid = next(iter(m.no_floor))
        return m.model, rid
    m, rid = held()
    assert mfs.most_floor(m, rid) == pytest.approx(30.0)
    r = m.rooms[rid]
    other = Room(**{**vars(r), "id": "R99", "loops": r.loops})
    hole = HoleIn(F, tuple(box(1, 1, 3, 2)), Source("P-2", 1, "drawn"), Basis.SCALED)
    from bim.bimmodel import Hole
    cut = Hole(**{**vars(hole), "id": "H9"})
    assert mfs.free_area(r, [r], [cut]) == pytest.approx(28.0) and mfs.free_area(r, [r, other], []) == pytest.approx(0.0)
    x = FloorSaidIn(rid, Value(28.5, Basis.SAID, "Q1"), Source("P-2", 1, "said"))
    no = mfs.floor_said_fits(x, r, [], [r], [cut])
    assert no.message == "28.50 m2 is more than the 28.00 m2 that can be floor there." and mfs.floor_said_fits(replace(x, floor=Value(28.0, Basis.SAID, "Q1")), r, [], [r], [cut]) is None


@pytest.mark.parametrize("change", ["too much", "below nothing", "no number", "not said", "no question", "a room", "twice", "no source", "closed"])
def test_the_bim_model_refuses_what_does_not_fit_and_stays_as_it_was(change):
    held = h.hold(read(up()))
    m, rid = held.model, next(iter(held.no_floor))
    m._closed.discard(F)
    q = m.ask("How much?", F, (rid,)).id
    m.answer(q, "some")
    x = FloorSaidIn(rid, Value(12.0, Basis.SAID, q), Source("P-2", 1, "given by a person"))
    if change == "twice":
        assert m.say_floor(x).accepted
    if change == "closed":
        m._closed.add(F)
    bad = {"too much": {"floor": Value(30.1, Basis.SAID, q)}, "below nothing": {"floor": Value(-1.0, Basis.SAID, q)}, "no number": {"floor": Value(math.nan, Basis.SAID, q)}, "not said": {"floor": Value(12.0, Basis.SCALED)},
           "no question": {"floor": Value(12.0, Basis.SAID, None)}, "a room": {"room": next(i for i, r in m.rooms.items() if r.names == ("Bathroom",))}, "no source": {"source": Source("", 1, "")}}
    was = m.snapshot()
    got = m.say_floor(replace(x, **bad.get(change, {})))
    assert not got.accepted and m.snapshot() == was
    assert got.rule == {"no number": "bad-geometry", "no question": "basis-unanswered", "no source": "source-missing", "closed": "storey-closed"}.get(change, "floor-said")


def test_an_answer_on_a_space_that_is_not_there_any_more_is_not_used_and_said():
    """The same place, and the later reading holds the space as a room: never both."""
    old = said()[1].floor_said
    low, high = read(d.upper())
    got = h.hold([low, replace(high, floor_said=old)])
    assert not got.model.floor_said and any(x.kind == "no_effect" and "is not used: no space that is left out lies there now" in x.text for x in got.doubts)
    was = [(x.key, x.quantity, x.how) for x in li.lines(h.hold([low, high]))]
    assert [(x.key, x.quantity, x.how) for x in li.lines(got)] == was


def test_with_no_answer_every_line_is_as_it_was_and_only_what_to_do_says_more():
    got = drafted(read(up()))
    one, = gaps(got)
    assert one.where.endswith(nc.SAY) and shown(got) == shown(drafted([replace(r, floor_said=()) for r in read(up())]))


def test_a_refused_room_and_a_scrap_get_no_such_question():
    a = as_stair(two_scraps(d.upper()), names=("Stairs",))
    a["not_held"] = [{"id": "RG7", "what": "room", "names": ["Larder"], "outline_m2": 9.0, "rule": "rooms-overlap", "message": ""}]
    held = h.hold(read(a))
    assert [(x["letter"], x["called"], x["most_m2"]) for x in nc.asked(held)] == [("A", "Stairs, 30.00 m2", 30.0)]
    where = {x.name: x.where for x in needs.left_out(held) if x.name.startswith("Not counted")}
    assert {n: w.endswith(nc.ADD) for n, w in where.items()} == {"Not counted: Stairs, 30.00 m2": False, "Not counted: Larder, 9.00 m2 as read": True, "Not counted: 2 scraps under 0.25 m2": True}


def test_the_stair_measured_in_a_space_stands_beside_it_and_changes_nothing_else():
    held, stair = h.hold(read(up())), Seen(tuple(box(0, 1, 0.9, 4)), True, True)
    one, = nc.asked(held, (stair, replace(stair, sure=False), replace(stair, is_stair=False, outline=tuple(box(2, 1, 4, 4))), replace(stair, outline=tuple(box(6, 1, 7, 4)))))
    plain, = nc.asked(held)
    assert one == {**plain, "stair_m2": 2.7} and "stair_m2" not in plain          # drawn twice: once; the one beside it, and what is no stair: not


def test_a_very_small_floor_with_a_ceiling_has_both_lines():
    got = drafted(said(0.2, True))
    assert [line(got, i).line.quantity for i in (li.FLOOR, li.CEILING)] == [0.2, 0.2] and not [x for x in got.not_measured if x.name.startswith("Ceiling: Stairs")]


def test_two_spaces_each_take_their_own_answer_by_where_they_lie():
    low, high = read(as_stair(up(), "R2", ["Void"]))
    of = nc.asked(h.hold([low, high]))
    assert [x["called"] for x in of] == ["Stairs, 30.00 m2", "Void, 17.40 m2"]
    high = replace(high, floor_said=(fs.FloorAnswer(of[1]["space"], 5.0, False, WHEN), fs.FloorAnswer(of[0]["space"], 0, None, WHEN)))
    got = drafted([low, high])
    assert line(got, li.FLOOR, FLOOR_THERE).line.quantity == 5.0 and len(judged(got)) == 1 and total(got).line.quantity == 5.0


def test_the_two_readings_of_a_run_are_the_same_with_it_and_no_doubt_is_lost():
    r = said(12.5)
    w = an.work([r, r])
    assert all(x.agrees for x in w.rows) and not w.extra and not [x for x in w.lines if any(y.kind in ("differ", "only_second") for y in x.doubts)]
    q = [x for x in w.both[0].model.questions.values() if x.cause.startswith("How much of this space is floor")]
    assert [x.answer for x in q] == [f"12.50 m2 of Stairs, 30.00 m2, is floor. Given at gate 2, {WHEN}."]


def both_stairs(m2=None, ceiling=True, upstairs="Stairs"):
    """The Kitchen side downstairs is no floor either, 25.59 m2, wholly under the space upstairs, whose hole is cut where its word is printed.
    No known room's name: those are counted (W1.462)."""
    low, high = read(up((upstairs,)), as_stair(d.ground(), names=("Riser",)))
    return [replace(low, floor_said=(fs.FloorAnswer(at([low, high]), m2, ceiling, WHEN),)), high]


def test_what_is_open_to_the_floor_above_is_no_ceiling_of_a_space_a_person_gave():
    got = drafted(both_stairs())
    assert line(got, li.FLOOR, "Riser", G).line.quantity == pytest.approx(25.59) and line(got, li.CEILING, "Riser", G) is None
    assert [x.why for x in got.not_measured if x.name == "Ceiling: Riser, 25.59 m2"] == ["The floor above is open over it."]
    held = h.hold(both_stairs())                              # a hole over a part of it: 2.0 x 1.0 m
    m = held.model
    hole = next(iter(m.holes))
    m._holes[hole] = replace(m._holes[hole], outline=tuple(box(1, 1, 3, 2)))
    x = next(x for x in li.lines(held) if (x.storey, x.item, x.what) == (G, li.CEILING, "Riser"))
    assert x.quantity == pytest.approx(23.59) and hole in x.elements and "the floor given there, less 2.00 m2 that is open to the floor above" in x.how


def test_a_part_with_a_ceiling_under_an_open_floor_is_in_doubt():
    held = h.hold(both_stairs(10.0))
    x = next(x for x in held.doubts if x.kind == "said_open")
    assert x.storey == G and "may be smaller" in x.text
    assert "said_open" not in {x.kind for x in h.hold(both_stairs(10.0, ceiling=False)).doubts}


def test_where_the_floor_above_only_may_be_open_the_ceiling_a_person_gave_carries_that_question():
    got = drafted(both_stairs(upstairs="Zephyr"))            # no word of a stair there: no hole
    x = line(got, li.CEILING, "Riser", G)
    assert x.line.quantity == pytest.approx(25.59) and x.state == "In doubt" and any("the floor above may be open" in y for y in x.words)


def test_a_hole_in_the_spaces_own_floor_makes_its_ceiling_no_smaller():
    """As for any room: "all" of a space with a 2.0 x 1.0 m hole in its floor is 23.59 m2 of floor under 25.59 m2 of ceiling, less only what is open above."""
    from bim.bimmodel import Hole
    held = h.hold(both_stairs())
    m = held.model
    top, (fid, x) = next(iter(m.holes)), next(iter(m._floor_said.items()))
    m._holes[top] = replace(m._holes[top], outline=tuple(box(3, 3, 4, 5)))
    m._holes["H9"] = Hole(**{**vars(HoleIn(G, tuple(box(1, 1, 3, 2)), Source("P-1", 1, "drawn"), Basis.SCALED)), "id": "H9"})

    def ceiling(m2):
        m._floor_said[fid] = replace(x, floor=replace(x.floor, number=m2))
        return next(y for y in li.lines(held) if (y.storey, y.item, y.what) == (G, li.CEILING, "Riser"))
    whole, part = ceiling(23.59), ceiling(10.0)
    assert whole.quantity == pytest.approx(23.59) and top in whole.elements and "H9" not in whole.elements
    assert "25.59 m2 lie under a ceiling, as a hole in the space's own floor makes its ceiling no smaller, less 2.00 m2 that is open to the floor above" in whole.how
    assert part.quantity == pytest.approx(10.0) and "as large as the floor given there" in part.how
    del m._holes[top]
    assert ceiling(23.59).quantity == pytest.approx(25.59)
