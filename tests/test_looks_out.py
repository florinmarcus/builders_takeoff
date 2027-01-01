"""Which inside walls look out of the house (W1.511; design: architecture/design/bim-model-inside.md, "An inside wall that looks out"). Every house is drawn here, every size invented, and
the metres are worked out by hand."""
from __future__ import annotations

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel import seen_through
from bim.bimmodel.seen_through import looks_out
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import looks_out as looks
from bim.joblist.doubts import ANY_WALL, text
from bim.run import listing, money, work
from bim.run.listing import Storey
from tests import joblist_house as d
from tests.test_joblist_not_counted import G
from tests.test_run_parts import F, tagged
from tests.test_seen_through import box, court, strip, wings, without


def of(a, st=G):
    """By the reading's own ids."""
    held = h.hold([h.Reading(st, a, d.doors(), 50, "P-1")])
    own = {i: k for (_, k), i in held.ids.items()}
    return {own[i]: [round(g.length(p), 2) for p in x] for i, x in looks_out(list(held.model.walls.values()), held.model.rooms.values()).items()}


def taken(a, *walls):
    """The same reading with these outside walls taken for inside walls."""
    for i in walls:
        a["walls"][i]["external"] = False
    return a


def test_a_good_house_has_none():
    assert of(d.upper()) == {} and of(d.ground()) == {} and of(court()) == {}


@pytest.mark.parametrize(("wall", "long"), [("S", [8.0]), ("E", [6.0]), ("N", [8.0]), ("W", [6.0])])
def test_an_outside_wall_taken_for_an_inside_one_looks_out(wall, long):
    """As far as rooms stand behind it: on the long sides 5.0 and 2.9 m, and the partition of 0.1 m between them."""
    assert of(taken(d.upper(), wall)) == {wall: long}


def test_two_of_them_are_two():
    assert of(taken(d.upper(), "S", "E")) == {"S": [8.0], "E": [6.0]}


def test_a_wall_beside_a_room_we_do_not_hold_does_not():
    """The room is refused, its outside walls stand: the look meets them from the inside."""
    assert of(without(d.upper(), "R2")) == {}


def test_a_wall_that_looks_across_a_yard_at_the_houses_outer_face_does():
    """Two wings 4.0 m apart, a room in each: the wall of one wing that looks at the other, 4.0 m long inside."""
    assert of(taken(wings(), "E1")) == {"E1": [3.6, 0.1]}           # but for the 0.3 m where the back wall of the yard meets it


def test_only_the_part_of_a_wall_that_looks_out_is_named():
    """The Study's wing goes on 1.5 m past the Bedroom's wall W1, held as one inside wall: only what lies past the other wing looks out."""
    a = d.upper()
    a["walls"]["E"]["external"] = False                      # 6.0 m; a porch of 1.5 m stands before its south end, held as a room between walls of its own
    a["walls"] |= {i: {**w, "id": i} for i, w in {"PE": d.wall(((9.6, -d.T), (9.6, 1.8)), ((9.3, 0), (9.3, 1.5)), True), "PN": d.wall(((9.6, 1.8), (8.3, 1.8)), ((9.3, 1.5), (8.3, 1.5)), True)}.items()}
    a["rooms"]["R9"] = box("Store", 8.3, 0, 9.3, 1.5, [("S", "b"), ("PE", "b"), ("PN", "b"), ("E", "a")])
    assert of(a)["E"] == [4.2]                                # from the porch's outer face, y = 1.8, to 6.0


def test_known_limit_two_such_walls_that_look_at_each_other_hide_each_other():
    assert of(taken(wings(), "E1", "W2")) == {}


def test_known_limit_a_room_refused_with_its_outside_wall_missing_makes_a_partition_look_out():
    a = without(d.upper(), "R2")
    del a["walls"]["E"]
    assert of(a) == {"P": [6.0]}


def test_a_line_with_no_room_beside_it_is_not_named():
    """A garden wall held as an inside wall: no room behind either side."""
    assert "X" not in of(strip(external=False), G)


# ---- what the question on an open ring says of them -------------------------------------------------------------------------------------------

LINE = "On this storey we hold these as inside walls, and past them nothing of the house is read: "


def drawn(a):
    of = [Storey(F, h.Reading(F, a, tagged(1, 1.5), 50, "P-1"))]
    return of, listing.works(of, {})


def asked(works):
    return [s for w in works for q in w.open if q.id == "no_ring" for s in q.spots]


def states(of, works):
    return {(x.line.item, x.line.what): x.state for x in listing.draft(of, works).lines if x.line.item in (*ANY_WALL, li.FLOOR)}


def test_the_question_names_the_part_with_its_length_and_its_rooms_and_marks_it():
    _, works = drawn(taken(d.upper(), "S"))
    spot, = asked(works)
    assert spot.text.startswith(text("no_ring")) and f"{LINE}8.00 m beside Landing and Bathroom. Are they outside walls?" in spot.text
    assert len(spot.at) == 2                              # the two ends of the ring that meet no other, and no more: the wall named is marked itself
    assert "S" in {k for (k_st, k), i in works[0].both[0].ids.items() if i in spot.about[0]}
    assert [c.key for c in spot.choices] == ["gap", "meet", "inside"]


def test_the_lines_that_hold_a_named_wall_are_in_doubt_by_that_question_and_the_others_are_not():
    """S is 300 mm thick, a line of its own; the partition P, of 100 mm, is named by nobody."""
    of, works = drawn(taken(d.upper(), "S"))
    now = states(of, works)
    assert now[li.INSIDE_WALL, "280 mm thick and over"] == "In doubt" and now[li.INSIDE_WALL, "60 to 120 mm thick"] == "No doubt found"
    line, = (x for x in listing.draft(of, works).lines if x.line.item == li.INSIDE_WALL and x.state == "In doubt")
    assert line.how.count(h.FACES_OUT[1:]) == 1 and {y.asks for y in line.line.doubts if y.moves(li.INSIDE_WALL)} == {"no_ring"}


@pytest.mark.parametrize("key", ["gap", "meet", "inside"])
def test_no_answer_moves_a_number_or_turns_a_wall_and_each_is_said_once(key):
    of, was = drawn(taken(d.upper(), "S"))
    spot, = asked(was)
    now = listing.works(of, {spot.place: key})
    assert [x.quantity for w in now for x in w.lines] == [x.quantity for w in was for x in w.lines] and not asked(now) and states(of, now) == states(of, was)
    said, = (c.words for c in spot.choices if c.key == key)
    for x in listing.draft(of, now).lines:
        assert x.how.lower().count(f"you said: {said.lower()}") == (x.line.item == li.OUTSIDE_WALL or x.line.what == "280 mm thick and over")
    assert not [w for w in now[0].both[0].model.walls.values() if w.external and w.id not in {i for i, y in was[0].both[0].model.walls.items() if y.external}]


def test_an_open_ring_with_no_such_wall_asks_as_before():
    a = d.upper()
    del a["walls"]["S"]                                       # not read at all, and its rooms with it
    a["rooms"] = {}
    spot, = asked(drawn(a)[1])
    assert spot.text == text("no_ring") and [c.key for c in spot.choices] == ["gap", "meet", "inside"]


def test_where_the_ring_closes_the_look_says_nothing():
    """A partition in a ring that closes, with the room behind it refused and nothing else there, would be named for nothing."""
    _, works = drawn(d.upper())
    assert not asked(works) and not [x for w in works for x in w.both[0].doubts if x.kind == "faces_out"]


def test_a_part_under_half_a_metre_is_not_named_and_one_of_half_a_metre_is(monkeypatch):
    for least, count in ((8.0, 1), (8.01, 0)):
        monkeypatch.setattr(looks, "NAMED_M", least)
        m = h.hold([h.Reading(G, taken(d.upper(), "S"), d.doors(), 50, "P-1")]).model
        assert len(looks.named(m, G).walls) == count


def test_a_crumb_falls_away_in_the_look_itself(monkeypatch):
    monkeypatch.setattr(seen_through, "CRUMB_M", 0.2)
    assert of(taken(wings(), "E1")) == {"E1": [3.6]}          # 0.1 m more without it


def test_two_parts_are_named_the_longest_first():
    a = taken(d.upper(), "S", "E")
    spot, = asked(drawn(a)[1])
    assert f"{LINE}8.00 m beside Landing and Bathroom; 6.00 m beside Bathroom. Are they" in spot.text


def test_two_open_floors_one_of_them_with_a_named_wall_are_one_question_that_says_both():
    of = [Storey(G, h.Reading(G, taken(d.ground(), "E"), tagged(1, 1.5), 50, "P-1")), Storey(F, h.Reading(F, d.upper(), tagged(11, 1.5), 50, "P-2"))]
    del of[1].reading.answers["walls"]["S"]
    of[1].reading.answers["rooms"] = {}
    one, = (x for x in money.doubts(listing.works(of, {}), work.kept(())) if x.question == "no_ring")
    assert one.storeys == (G, F) and [LINE in x for x in one.says] == [True, False]
