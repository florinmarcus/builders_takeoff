"""A space between walls that is in no room is on the list of what we did not count, for the second stop and for the draft (W1.491; design:
architecture/design/quantities.md, "Spaces left out"). The house is drawn in `joblist_house.py`, every size invented: downstairs 25.59, 4.00 and 17.40 m2."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.joblist import answers as an
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import not_counted as nc
from bim.run import listing
from tests import joblist_house as d
from tests.test_joblist_not_counted import F, G, as_stair, gaps, read, total

GARAGE = "an empty space of 17.40 m2 at (6.50, 3.00) is no room: a room or a shaft not held?"
CALLED = "about 17.4 m2 between walls, in no room"


def missing(cause=GARAGE, **more):
    """The ground floor whose garage nobody held: the floor check asks about the empty space between its walls."""
    a = d.ground()
    del a["rooms"]["R3"]
    a["names_read"] = [x for x in a["names_read"] if x["name"] != "Garage"]
    a["questions"] = [{"id": "Q1", "cause": cause, "elements": ["S", "E", "N", "P"]}]
    return {**a, **more}


def drafted(ground, said=None, up=None):
    of = [listing.Storey(r.storey, r) for r in read(up or d.upper(), ground)]
    return listing.draft(of, listing.works(of, said or {}))


def spaces(ground, up=None):
    return nc.not_counted(h.hold(read(up or d.upper(), ground)))


def test_it_is_named_for_the_second_stop_with_its_rough_size_and_its_place():
    one, = spaces(missing())
    assert nc.named([one]) == [CALLED] == [nc.added_up([one])]
    assert (one.storey, one.at, one.place, one.add) == (G, (6.5, 3.0), "", nc.ADD) and nc.asked(h.hold(read(d.upper(), missing()))) == []


def test_the_draft_says_it_once_at_the_total_and_once_under_not_measured_and_no_number_moves():
    got = drafted(missing())
    for st in (G, li.HOUSE):
        x = total(got, st=st)
        assert x.how.count("17.4 m2") == 1 and f"ot in it: {CALLED}, named under 'Not measured'" in x.how and x.state == "In doubt"
    entry, = gaps(got)
    assert (entry.name, entry.storey) == (f"Not counted: {CALLED}", G) and entry.why == "" and len(entry.words) == 1             # the question says it in full, once
    assert [c.text.count("in no room") for c in got.causes if "in no room" in c.text] == [1]
    assert total(got, st=G).line.quantity == pytest.approx(29.59)


@pytest.mark.parametrize(("key", "named"), [("out", False), ("shaft", False), ("room", True), ("unknown", True)])
def test_one_that_a_person_settled_is_not_named(key, named):
    pair = (read(d.upper(), missing()),) * 2
    place, = (s.place for q in an.work(pair).open if q.id == "space" for s in q.spots)
    assert [x.called for x in nc.not_counted(an.work(pair, said={place: key}).both[0])] == [CALLED] * named


def test_a_floor_with_nothing_missing_says_nothing():
    assert spaces(d.ground()) == [] and not gaps(drafted(d.ground())) and "ot in it" not in total(drafted(d.ground()), st=G).how


@pytest.mark.parametrize(("cause", "why"), [
    ("an empty space of 0.20 m2 at (6.50, 3.00) is no room: a room or a shaft not held?", "too small to name"),
    ("an empty space of 3.20 m2 at (2.00, 2.00) is no room: a room or a shaft not held?", "the kitchen is held there")])
def test_a_scrap_and_a_place_where_a_room_is_held_are_not_named(cause, why):
    assert spaces(missing(cause)) == [], why


def beside(m2=17.4, at="(6.50, 3.00)", **more):
    """A garage beside the house, a wall held as outside between the two: a real room, and the walls say "outside" as they would of a yard."""
    a = missing(f"an empty space of {m2:.2f} m2 at {at} is no room: a room or a shaft not held?", **more)
    a["walls"]["P"]["external"] = True
    return a


UNSURE = f"{CALLED} (we cannot tell if it is a room or outside)"
NOWHERE = "(20.00, 3.00)"                                    # nothing is found there between the walls held


@pytest.mark.parametrize("at", ["(6.50, 3.00)", NOWHERE])
def test_a_large_one_that_the_walls_do_not_show_to_be_inside_is_named_in_the_same_words_in_all_three_places(at):
    """W1.492. A stop that names the small spaces and leaves out the large one says that nothing else is missing."""
    a = beside(at=at)
    one, = spaces(a)
    assert nc.named([one]) == [UNSURE] == [nc.added_up([one])] and not one.is_inside and one.add == nc.ADD
    got, without = drafted(a), drafted(beside(3.9, at))
    entry, = gaps(got)
    assert (entry.name, entry.storey, entry.why) == (f"Not counted: {UNSURE}", G, "") and len(entry.words) == 1
    for st in (G, li.HOUSE):
        x = total(got, st=st)
        assert f"ot in it: {UNSURE}, named under 'Not measured'" in x.how and x.how.count("17.4 m2") == 1 and x.state == "In doubt"
    assert [(x.ref, x.line.quantity, x.state) for x in got.lines] == [(x.ref, x.line.quantity, x.state) for x in without.lines]


@pytest.mark.parametrize(("m2", "named"), [(3.9, 0), (4.0, 1)])
def test_one_under_4_m2_keeps_its_question_and_is_on_no_list(m2, named):
    a = beside(m2)
    got = drafted(a)
    assert len(spaces(a)) == len(gaps(got)) == named
    assert [q.id for q in an.work((read(d.upper(), a),) * 2).open if q.id == "space"] == ["space"]
    assert total(got, st=G).state == "In doubt" and ("in no room" in total(got, st=G).how) is bool(named)


def test_one_of_no_known_size_that_the_walls_do_not_show_to_be_inside_is_on_no_list():
    held = h.hold(read(d.upper(), beside()))
    held.doubts = [replace(x, text="Words of another day.") if x.kind == "space" else x for x in held.doubts]
    assert nc.not_counted(held) == []


def test_more_of_them_are_one_line_and_never_one_sum_and_the_proven_ones_stand_apart():
    sure, = spaces(missing())
    one, = spaces(beside())
    stairs = nc.Space(G, "R2", "Stairs, 12.00 m2", 12.0, "")
    of = [one, sure, stairs, replace(one, called=UNSURE.replace("17.4", "5.0"), m2=5.0)]
    both = "about 17.4 m2 and about 5.0 m2 between walls, in no room (we cannot tell if they are rooms or outside)"
    assert nc.named(of) == [both, CALLED, "Stairs, 12.00 m2"]
    assert nc.added_up(of) == f"1 space, 12.00 m2, and {CALLED}, and {both}"
    den = replace(one, called=f"{UNSURE}, which may hold Den, 9.00 m2 as read")
    assert nc.named([den, *of]) == [den.called, both, CALLED, "Stairs, 12.00 m2"]            # what may be counted twice is said with its own space


def test_each_has_a_mark_with_its_place_and_its_size_for_the_picture_and_nothing_else_has():
    one, sure = spaces(beside())[0], spaces(missing())[0]
    assert nc.marks([one, sure, nc.Space(G, "R2", "Stairs, 4.00 m2", 4.0, "")]) == [
        {"at": [6.5, 3.0], "words": "about 17.4 m2, in no room: a room, or outside?"}, {"at": [6.5, 3.0], "words": "about 17.4 m2, in no room"}]


def test_a_measured_size_and_a_rough_one_are_never_one_sum():
    a = as_stair(missing(), "R2", ["Stairs"])
    of = spaces(a)
    assert nc.named(of) == [CALLED, "Stairs, 4.00 m2"] and nc.added_up(of) == f"1 space, 4.00 m2, and {CALLED}"
    whole = total(drafted(a, up=as_stair(d.upper(), names=["Riser"])), st=li.HOUSE).how
    assert f"ot in it: 2 spaces, 34.00 m2, and {CALLED}, named" in whole and "51.4" not in whole
    two = [*of, nc.Space(F, "x", "about 3.0 m2 between walls, in no room", 3.0, "", at=(1.0, 1.0))]
    assert nc.added_up(two) == "1 space, 4.00 m2, and about 17.4 m2 and about 3.0 m2 between walls, in no room"


@pytest.mark.parametrize(("at", "called"), [((7.0, 1.0), ["Garage, 17.40 m2 as read"]), ((1.0, 5.0), [CALLED, "Garage, 17.40 m2 as read"])])
def test_a_refused_room_in_the_same_empty_space_is_named_and_the_rough_one_is_not(at, called):
    """In the same space, another corner of it; and one refused elsewhere, which leaves both."""
    a = missing(not_held=[{"id": "RG9", "what": "room", "names": ["Garage"], "outline_m2": 17.4, "rule": "room-closed", "message": "", "at": list(at)}])
    assert sorted(x.called for x in spaces(a)) == sorted(called)


def refused(name, m2, at=None):
    return {"id": f"RG{name}", "what": "room", "names": [name], "outline_m2": m2, "rule": "room-closed", "message": "", **({"at": at} if at else {})}


@pytest.mark.parametrize(("rooms", "may"), [
    ([refused("Cupboard", 2.0, [7.0, 1.0])], "Cupboard, 2.00 m2 as read"),
    ([refused("Den", 9.5, [7.0, 1.0])], "Den, 9.50 m2 as read"),                       # over half of it: 7.9 m2 would be named nowhere
    ([refused("Den", None, [7.0, 1.0])], "Den"),
    ([refused("Garage", 17.4)], "Garage, 17.40 m2 as read")])                          # nobody knows where it is: it may be this one
def test_a_space_that_the_refused_rooms_do_not_fill_is_named_and_says_what_may_be_a_part_of_it(rooms, may):
    of = spaces(missing(not_held=rooms))
    one, = (x for x in of if x.at)
    assert one.called == f"{CALLED}, which may hold {may}" and len(of) == 2 and nc.added_up([one]) == CALLED


def test_two_refused_rooms_that_fill_it_together_stand_for_it():
    of = spaces(missing(not_held=[refused("Den", 9.0, [7.0, 1.0]), refused("Larder", 8.0, [7.0, 5.0])]))
    assert nc.named(of) == ["Den, 9.00 m2 as read", "Larder, 8.00 m2 as read"]


def test_the_spaces_between_the_walls_are_worked_out_once_a_storey(monkeypatch):
    """However many spaces are asked about, and with a refused room to place among them: it is slow on a large storey."""
    a, up, done = missing(not_held=[refused("Cupboard", 2.0, [7.0, 1.0])]), d.upper(), []
    del a["rooms"]["R2"], up["rooms"]["R2"]
    a["questions"].append({"id": "Q2", "cause": "an empty space of 4.00 m2 at (1.00, 5.00) is no room: a room or a shaft not held?", "elements": ["U", "V"]})
    up["questions"] = [{"id": "Q3", "cause": GARAGE, "elements": ["P"]}]
    monkeypatch.setattr(nc, "spaces_between", lambda walls, real=nc.spaces_between: done.append({w.storey for w in walls}) or real(walls))
    held = h.hold(read(up, a))
    done.clear()
    assert len([s for s in nc.not_counted(held) if s.at]) == 3 and sorted(done, key=str) == [{F}, {G}]


def test_a_size_that_cannot_be_read_out_of_the_words_loses_no_space():
    held = h.hold(read(d.upper(), missing()))
    held.doubts = [replace(x, text="Words of another day.") if x.kind == "space" else x for x in held.doubts]
    assert nc.named(nc.not_counted(held)) == ["a space of no known size between walls, in no room"]


def test_the_refused_room_wins_where_the_space_is_open_on_one_side_too():
    a = missing("about 17.4 m2 at (6.50, 3.00) is held as no room; it is open by 1.0 m: is a wall missed there?",
                not_held=[{"id": "RG9", "what": "room", "names": ["Garage"], "outline_m2": 17.4, "rule": "room-closed", "message": "", "at": [7.0, 1.0]}])
    a["walls"]["P"]["face_a"][0][1] = a["walls"]["P"]["face_b"][0][1] = 1.0             # a gap of 1 m from the south wall
    held = h.hold([h.Reading(G, a, d.doors(), 50, "P-1")])
    assert "Garage, 17.40 m2 as read" in nc.named(nc.not_counted(held)) and CALLED not in nc.named(nc.not_counted(held))
