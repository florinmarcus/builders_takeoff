"""A stair comes off the floor of the room it is drawn in, assumed and asked (W1.372; architecture/design/quantities.md, "A stair drawn in a room").
The house is drawn in `joblist_house.py`; every size is invented and worked out by hand. Upstairs: Landing 5.0 x 6.0 m, Bathroom 2.9 x 6.0 m from x = 5.1."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblist_house as d
import re

import pytest
from test_joblist_no_wall import by_stair

from bim.bimmodel import Basis, Source
from bim.draft import causes
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist.stairs import Seen, seen

G, F, S = "Ground floor", "First floor", "Second floor"


def box(x, y, a, b):
    return (x, y), (x + a, y), (x + a, y + b), (x, y + b)


STRAIGHT = Seen(box(0, 0, 0.9, 3.0), True, True)                                       # 2.7 m2, along the landing's west wall
WINDER = Seen(((0, 0), (2.0, 0), (2.0, 0.9), (0.9, 0.9), (0.9, 2.5), (0, 2.5)), True, True)             # 1.8 + 1.44 = 3.24 m2
U = Seen(box(0, 0, 2.0, 2.6), True, True)                                              # both runs, the landing and the well: 5.2 m2
BELOW = ()                                                                             # the ground floor: the step ran, and no stair was found


def house(up, low=BELOW, top=None, upper=None):
    rs = [h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=low), h.Reading(F, upper or d.upper(), d.doors(), 50, "P-2", stairs=up)]
    if top is not None:
        rs.append(h.Reading(S, d.upper(), d.doors(), 50, "P-3", stairs=top))
    return h.hold(rs)


def listed(held):
    return li.lines(held, nrm.HOLES)


def floor(held, st=F, what="Landing"):
    return next(x for x in listed(held) if (x.storey, x.item, x.what) == (st, li.FLOOR, what))


def kinds(held, st=F):
    return [x.kind for x in held.doubts if x.storey == st]


@pytest.mark.parametrize(("stair", "off"), [(STRAIGHT, 2.7), (WINDER, 3.24), (U, 5.2)])
def test_a_stair_comes_off_the_room_it_is_drawn_in_assumed_and_asked(stair, off):
    held = house((stair,))
    x = floor(held)
    assert x.quantity == pytest.approx(30.0 - off) and f"less {off:.2f} m2 for the stair drawn in it" in x.how
    hole, = held.model.holes.values()
    assert hole.basis is Basis.ASSUMED and hole.question in held.model.questions and hole.under is None
    assert kinds(held).count("stair_off") == 1 and "stair_in" not in kinds(held) and "no_stair" not in kinds(held)
    assert any(q.kind == "stair_off" for q in x.doubts) and f"{off:.2f} m2" in next(q.text for q in held.doubts if q.kind == "stair_off")


CUT_END = (((2.9, 2.4), (4.0, 2.55)),)                                                # the break line at the stair's last tread, a little aslant


def ground(held, what="Kitchen + Dining Room (one open space)"):
    return floor(held, G, what)


def test_the_floor_a_stair_stands_on_loses_it_too_and_each_floor_by_its_own_plan():
    foot = Seen(box(3, 0.5, 0.9, 2.0), True, True, cuts=CUT_END)                                     # 1.8 m2, up to its cut line; what is beyond stays floor
    held = house((STRAIGHT,), (foot,))
    assert ground(held).quantity == pytest.approx(25.59 - 1.8) and floor(held).quantity == pytest.approx(27.3)
    assert kinds(held, G).count("stair_off") == kinds(held).count("stair_off") == 1 and "open_above" in kinds(held, G)
    one = h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=(foot,))])
    assert ground(one).quantity == pytest.approx(25.59 - 1.8)


def test_no_stairs_handed_over_changes_nothing():
    want = listed(h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, d.upper(), d.doors(), 50, "P-2")]))
    for up, low in ((None, None), (None, ()), ((), None), ((), ())):
        assert listed(house(up, low)) == want


def asked(held, words):
    assert not held.model.holes and floor(held).quantity == pytest.approx(30.0)
    q, = (x for x in held.doubts if x.storey == F and x.kind == "stair_in")
    assert words in q.text and held.model.rooms[q.about[0]].names == ("Landing",) and q in floor(held).doubts


@pytest.mark.parametrize("up", [Seen(STRAIGHT.outline, True, False, ("the width is not certain",)), Seen(STRAIGHT.outline, False, False)])
def test_a_stair_not_sure_is_a_question_on_its_room(up):
    asked(house((up,)), "may hold a stair")


def test_a_stair_up_and_one_from_below_both_come_off_one_landing():
    held = house((STRAIGHT, Seen(box(3.0, 0, 0.9, 2.0), True, True)), top=())
    assert floor(held).quantity == pytest.approx(30.0 - 2.7 - 1.8) and kinds(held).count("stair_off") == 1


def test_one_sure_and_one_not_takes_the_one_off_and_asks_about_the_other():
    held = house((STRAIGHT, Seen(box(3.0, 0, 0.9, 2.0), True, False, ("a tread is missing between two others",))))
    assert floor(held).quantity == pytest.approx(27.3) and [k for k in kinds(held) if "stair" in k] == ["stair_more"]


@pytest.mark.parametrize("turned", [False, True])
def test_two_outlines_over_one_another_are_taken_once(turned):
    part = Seen(box(0, 0, 0.9, 1.5), True, True)
    held = house((part, STRAIGHT) if turned else (STRAIGHT, part))
    assert floor(held).quantity == pytest.approx(27.3) and [k for k in kinds(held) if "stair" in k] == ["stair_off"]


def test_a_cupboard_under_a_stair_keeps_its_floor():
    """Utility on the ground floor, 2.0 x 2.0 m, in its own walls. The hall's stair stops at its cut line before it; or its lines run on over the cupboard."""
    before = Seen(box(2.1 + 0.2, 1.0, 0.9, 2.5), True, True, cuts=(((2.2, 3.4), (3.3, 3.55)),))
    held = house(None, (before,))
    assert floor(held, G, "Utility").quantity == pytest.approx(4.0) and ground(held).quantity == pytest.approx(25.59 - 2.25)
    for over in (box(0.5, 2.0, 0.9, 3.5), box(0, 4.0, 2.0, 2.0)):                       # over both rooms; over all of the cupboard
        held = house(None, (Seen(over, True, True, cuts=(((over[3][0], over[3][1]), over[2]),)),))
        assert floor(held, G, "Utility").quantity == pytest.approx(4.0) and ground(held).quantity == pytest.approx(25.59)
        assert any(q.kind == "stair_in" and "under" in q.text for q in floor(held, G, "Utility").doubts)


def test_a_stair_in_its_own_walls_takes_nothing_off_twice():
    u = d.upper()
    u["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": []}
    u["names_read"] = u["names_read"][:1]
    own = Seen(box(5.1, 0, 2.0, 3.0), True, True)
    with_, without = house((own,), upper=u), house(None, None, upper=u)
    assert listed(with_) == listed(without) and not with_.model.holes


def test_an_opening_the_bim_model_refuses_is_a_question():
    asked(house((Seen(box(-1.0, 0, 1.9, 3.0), True, True),)), "could not be held")


def test_a_saved_file_becomes_what_the_list_reads():
    got = seen([{"outline": [[0, 0], [0.9, 0], [0.9, 3], [0, 3]], "is_stair": True, "outline_sure": True, "doubts": [], "cuts": [], "up_to": [[0, 0], [0.9, 0], [0.9, 1], [0, 1]], "climbs": True}, {"outline": [], "box": [1, 1, 2, 3], "is_stair": True, "outline_sure": False, "doubts": ["no row"], "cuts": [], "up_to": [], "climbs": False}])
    assert got[0].sure and got[0].outline == box(0, 0, 0.9, 3) and not got[1].sure and got[1].outline == box(1, 1, 1, 2)
    assert got[0].up_to == box(0, 0, 0.9, 1) and got[0].climbs and got[1].up_to == () and not got[1].climbs


@pytest.mark.parametrize("gone", ["cuts", "up_to", "climbs"])
def test_a_file_saved_before_the_break_lines_were_stops_the_run(gone):
    x = {"outline": [[0, 0], [0.9, 0], [0.9, 3], [0, 3]], "is_stair": True, "outline_sure": True, "doubts": [], "cuts": [], "up_to": [], "climbs": False}
    with pytest.raises(KeyError, match=gone):
        seen([{k: v for k, v in x.items() if k != gone}])


def test_the_question_of_the_opening_can_be_answered_and_a_no_leaves_the_doubt():
    r = (h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=BELOW), h.Reading(F, d.upper(), d.doors(), 50, "P-2", stairs=(STRAIGHT,)))
    for said, open_ in (("yes", False), ("no", True)):
        _, (step,) = an.play((r, r), (), (), [an.Answer("stair_off", {f"stair_off|{F}|R1": said})])
        x = next(x for x in step.work.lines if (x.storey, x.item, x.what) == (F, li.FLOOR, "Landing"))
        assert x.quantity == pytest.approx(27.3) and any(q.kind == "stair_off" and not q.settled for q in x.doubts) == open_


def test_the_stairs_step_saves_the_stair_and_its_well_as_one():
    pytest.importorskip("numpy")                              # the drawing reader needs the bim group; the list does not
    from bim.reader.job.stair_labels import Found
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto" / "w1232"))
    import stairs as step
    found = [Found((0, 0, 1, 1), None, True, False, ("no row",))]
    assert seen(json.loads(json.dumps(step.saved(found)))) == (Seen(box(0, 0, 1, 1), True, False, ("no row",), False),)


def printed(x, y):
    """The word Stairs printed on the landing at this place, and taken for no room's name."""
    u = d.upper()
    u["unsure_texts"] = [{"text": "Stairs", "box": [*d.at(x - 0.05, y + 0.1), *d.at(x + 0.05, y)]}]
    return u


@pytest.mark.parametrize("at", [(0.45, 1.5), (3.0, 4.0)])
def test_one_stair_is_asked_about_once_where_its_word_is_printed_too(at):
    held = house((STRAIGHT,), upper=printed(*at))
    assert [k for k in kinds(held) if "stair" in k] == ["stair_off"] and floor(held).quantity == pytest.approx(27.3)
    asked(house((Seen(STRAIGHT.outline, True, False),), upper=printed(*at)), "may hold a stair")


def by_eye_too(monkeypatch, shape, stair=STRAIGHT):
    monkeypatch.setattr(h.eye, "outline", lambda x, loop: shape)
    seen_ = (eye.Hole("Landing", (1.0, 1.0), Source("S-1", 1, "read by eye: drawn by the test"), (0.0, 0.0)),)
    return h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=BELOW), h.Reading(F, d.upper(), d.doors(), 50, "P-2", stairs=(stair,), seen=seen_)])


@pytest.mark.parametrize("sure", [True, False])
def test_an_opening_read_by_eye_is_not_taken_off_again_nor_asked_about(monkeypatch, sure):
    held = by_eye_too(monkeypatch, box(0, 0, 1.0, 3.0), Seen(STRAIGHT.outline, True, sure))
    assert floor(held).quantity == pytest.approx(27.0) and not {"stair_off", "stair_in"} & set(kinds(held))
    assert not any("aken off this floor" in q.cause for q in held.model.questions.values())


def test_a_stair_partly_in_another_hole_is_a_question_that_says_so(monkeypatch):
    held = by_eye_too(monkeypatch, box(0, 2.0, 0.9, 2.0))                             # shares 0.9 of its 2.7 m2
    q, = (x for x in held.doubts if x.kind == "stair_in" and x.storey == F)
    assert floor(held).quantity == pytest.approx(28.2) and "part of it is off already" in q.text and "stair_off" not in kinds(held)
    assert not any("aken off this floor" in x.cause for x in held.model.questions.values())


@pytest.mark.parametrize("sure", [True, False])
def test_a_hole_in_one_room_does_not_silence_the_stair_in_the_next(monkeypatch, sure):
    """W1.452: 1.5 of its 2.5 m2 are off the landing, read by eye; 0.9 stand in the bathroom, where nothing is off."""
    held = by_eye_too(monkeypatch, box(3.5, 0, 1.5, 1.0), Seen(box(3.5, 0, 2.5, 1.0), True, sure))
    q, = (x for x in held.doubts if x.storey == F and "stair" in x.kind)
    assert q.kind == "stair_in" and [held.model.rooms[i].names for i in q.about] == [("Bathroom",)] and "part of it is off already" in q.text
    assert floor(held).quantity == pytest.approx(28.5) and floor(held, what="Bathroom").quantity == pytest.approx(17.4) and q in floor(held, what="Bathroom").doubts


NO_STAIR = Seen(box(5.0, 0, 0.9, 2.0), False, False)                                   # treads in the bathroom that the AI says are no stair


@pytest.mark.parametrize(("stairs", "upper", "rooms"), [
    ((NO_STAIR,), None, [("Bathroom",), ("Landing",)]),                                # so the storey's stair is still somewhere: its landing is asked about, as with none found
    ((NO_STAIR, Seen(box(5.2, 0, 0.9, 2.0), True, False)), None, [("Bathroom",)]),     # a stair there too, not sure: it is in there
    ((NO_STAIR,), (5.4, 1.0), [("Bathroom",)])])                                       # its word is printed there
def test_what_is_no_stair_does_not_say_where_the_stair_is(stairs, upper, rooms):
    """W1.452: the landing was counted as all floor, with nobody asked."""
    held = house(stairs, upper=printed(*upper) if upper else None)
    assert sorted(held.model.rooms[i].names for x in held.doubts if x.storey == F and x.kind == "stair_in" for i in x.about) == rooms


@pytest.mark.parametrize(("word", "kind"), [("Void", "void_in"), ("Lift", "lift_in"), (None, "void_in")])
def test_a_drawn_stair_does_not_answer_for_a_void_whose_word_or_middle_is_on_it(word, kind):
    """W1.452: the void may reach past the steps, and only the steps are off."""
    u = printed(0.45, 1.5)
    if word:
        u["unsure_texts"][0]["text"] = word
    else:
        u["unsure_texts"], u["voids"] = [], [{"space": u["rooms"]["R1"]["region"], "what": "a crossed box", "at": [0.45, 1.5]}]
    held = house((STRAIGHT,), upper=u)
    assert floor(held).quantity == pytest.approx(27.3) and {"stair_off", kind} <= {q.kind for q in floor(held).doubts}


def test_a_small_stair_that_the_standard_leaves_in_is_not_said_to_be_off():
    """W1.452: 0.9 m2, clear of every side: the line leaves it in, and its question said it was off."""
    held = house((Seen(box(2.0, 2.0, 0.9, 1.0), True, True),))
    x, = (x for x in listed(held) if (x.storey, x.item, x.what) == (F, li.FLOOR, "Landing"))
    q, = (q for q in x.doubts if q.kind == "stair_off")
    assert x.quantity == pytest.approx(30.0) and "0.90 m2, left in" in x.how
    assert "but for a small one that its line says is left in" in q.text and "off" not in causes.short(q)


def test_a_refused_opening_leaves_no_question_that_says_it_is_off():
    held = house((Seen(box(-1.0, 0, 1.9, 3.0), True, True),))
    assert not any("aken off this floor" in x.cause for x in held.model.questions.values())


@pytest.mark.parametrize(("stairs", "want"), [((STRAIGHT,), "stair_off"), ((Seen(STRAIGHT.outline, True, False),), "stair_in"), ((), "stair_in"), (None, "stair_in")])
def test_a_stair_that_ran_into_the_landing_when_a_wall_was_taken_out_is_asked_about_once(stairs, want):
    r = (h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=BELOW), h.Reading(F, by_stair(), d.doors(), 50, "P-2", stairs=stairs))
    held = an.work((r, r), (), (), {f"not_new|{F}|Z": "no"}).both[0]
    assert [k for k in kinds(held) if "stair" in k] == [want]
    assert floor(held).quantity == pytest.approx(27.3 if want == "stair_off" else 30.0)


def test_the_draft_says_the_opening_on_its_line_and_that_it_is_assumed():
    q = next(x for x in house((STRAIGHT,)).doubts if x.kind == "stair_off")
    assert causes.short(q) == "2.70 m2 is taken as stair, assumed"


def test_two_runs_and_their_landing_in_one_outline_come_off_as_one_and_found_apart_they_leave_the_landing():
    whole = Seen(((0, 0), (2.0, 0), (2.0, 3.4), (0, 3.4)), True, True)                 # two runs 0.9 wide and 2.5 long, 0.2 between them, and a landing 2.0 x 0.9 m
    assert floor(house((whole,))).quantity == pytest.approx(30.0 - 6.8)
    runs = Seen(box(0, 0, 0.9, 2.5), True, True), Seen(box(1.1, 0, 0.9, 2.5), True, True)
    held = house(runs)
    assert floor(held).quantity == pytest.approx(30.0 - 4.5) and kinds(held).count("stair_off") == 1


def test_two_stairs_off_one_room_are_one_question_that_names_both_areas():
    """A place is a kind of question on a room, so two questions there would show the first alone, and one yes would settle both."""
    two = (STRAIGHT, Seen(box(3.0, 0, 0.9, 2.0), True, True))
    r = (h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=BELOW), h.Reading(F, d.upper(), d.doors(), 50, "P-2", stairs=two))
    first, _ = an.play((r, r), (), (), [])
    q, = (x for x in first.open if x.id == "stair_off")
    spot, = q.spots
    assert "2.70 and 1.80 m2" in spot.text
    held = house(two)
    assert [x.kind for x in held.doubts].count("stair_off") == 1 and len({x.question for x in held.model.holes.values()}) == 1 and floor(held).quantity == pytest.approx(25.5)


@pytest.mark.parametrize("stair", [box(0, 0, 0.913, 2.0), box(4.2, 0, 0.95, 2.0), box(1.0, 1.0, 0.73, 2.5)])
def test_the_line_and_the_question_say_one_size_of_a_stair(stair):
    """Rounded in one way, and without what of it lies in a wall: 1.825 m2 was 1.82 on one and 1.83 on the other (W1.472)."""
    held = house((Seen(stair, True, True),))
    here = [x for x in li.lines(held) if x.item == li.FLOOR and x.storey == F and x.what != li.TOTAL]
    off = [float(m) for x in here for m in re.findall(r"less ([\d.]+) m2 for the stair drawn in it", x.how)]
    said, = (re.search(r"on this plan: ([\d.]+) m2", q.text)[1] for q in held.doubts if q.kind == "stair_off")
    assert off and float(said) == pytest.approx(sum(off)) and (len(off) > 1 or f"{off[0]:.2f}" == said)


@pytest.mark.parametrize("n", [0, 1])
def test_every_stair_in_doubt_in_one_room_is_in_its_one_question(n):
    doubt = Seen(STRAIGHT.outline, True, False, ("a tread is missing",)), Seen(box(3.0, 0, 0.9, 2.0), True, False, ("the width is not certain",))
    q, = (x for x in house(doubt[::-1] if n else doubt).doubts if x.kind == "stair_in" and x.storey == F)
    assert "tread is missing" in q.text and "width is not certain" in q.text


# ---- who is asked what: the design page's table, a case a row (W1.393) --------------------------------------

SECOND = Seen(box(3.0, 0, 0.9, 2.0), True, True)                                       # 1.8 m2
SPILLS = Seen(box(4.2, 0, 0.95, 2.0), True, True)                                      # 1.6 m2 on the landing, 0.2 in the wall, 0.1 in the bathroom
UNSURE = Seen(SECOND.outline, True, False, ("a tread is missing",))
TABLE = {                                                                              # stairs; off the landing, off the bathroom; the question's kind, its rooms, what it says
    "one": ((STRAIGHT,), 2.7, 0, "stair_off", 1, ("2.70 m2",)),
    "two in one room": ((STRAIGHT, SECOND), 4.5, 0, "stair_off", 1, ("2.70 and 1.80 m2",)),
    "over two rooms": ((Seen(box(3.0, 0, 4.0, 1.0), True, True),), 0, 0, "stair_in", 2, ("4.00 m2", "more than one room")),
    "one of two spills": ((STRAIGHT, SPILLS), 4.3, 0.1, "stair_off", 2, ("2.70 and 1.70 m2",)),
    "touches": ((Seen(box(5.0, 0, 0.115, 3.0), True, True),), 0, 0, None, 0, ()),
    "nearly all of a room": ((Seen(box(5.1, 0, 2.9, 5.0), True, True),), 0, 0, "stair_in", 1, ("14.50 m2", "nearly all of this room")),
    "not sure": ((UNSURE,), 0, 0, "stair_in", 1, ("1.80 m2", "a tread is missing")),
    "not measured": ((Seen(SECOND.outline, True, False, ("no row",), measured=False),), 0, 0, "stair_in", 1, ("no known size", "no row")),
    "not sure beside a sure one": ((UNSURE, STRAIGHT), 2.7, 0, "stair_more", 1, ("2.70 m2", "1.80 m2", "a tread is missing")),
    "not sure beside one that spills": ((UNSURE, SPILLS), 1.6, 0.1, "stair_more", 2, ("1.70 m2", "1.80 m2")),
}


@pytest.mark.parametrize("row", TABLE)
@pytest.mark.parametrize("turned", [False, True])
def test_who_is_asked_what(row, turned):
    stairs, landing, bath, kind, rooms, says = TABLE[row]
    r = (h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=BELOW), h.Reading(F, d.upper(), d.doors(), 50, "P-2", stairs=stairs[::-1] if turned else stairs))
    first = an.work((r, r), (), ())
    held = first.both[0]
    assert floor(held).quantity == pytest.approx(30.0 - landing) and floor(held, what="Bathroom").quantity == pytest.approx(17.4 - bath)
    if kind is None:
        assert listed(house(stairs)) == listed(house(())) and not held.model.holes
        return
    asked_ = [x for x in held.doubts if x.storey == F and "stair" in x.kind]
    assert [x.kind for x in asked_] == [kind] and len(asked_[0].about) == rooms
    spots = [x for q in first.open for x in q.spots if "stair" in q.id and x.storey == F]
    assert len(spots) == 1 and all(x in spots[0].text for x in says)
    for key, settled in ((spots[0].choices[0].key, True), (spots[0].choices[1].key, False)):         # one answer, for every area named
        now = an.work((r, r), (), (), {spots[0].place: key})
        for what in ("Landing", "Bathroom")[:rooms] if row != "nearly all of a room" else ("Bathroom",):
            x = next(x for x in now.lines if (x.storey, x.item, x.what) == (F, li.FLOOR, what))
            assert any("stair" in q.kind and not q.settled for q in x.doubts) != settled


def test_a_stair_in_a_space_of_its_own_that_spills_a_little_into_the_hall_asks_nothing_there():
    u = d.upper()
    u["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": []}
    u["names_read"] = u["names_read"][:1]
    spill = Seen(box(4.95, 0, 2.0, 3.0), True, True)                                   # 0.15 of its 6.0 m2 on the landing
    assert listed(house((spill,), upper=u)) == listed(house(None, None, upper=u))
    half = house((Seen(box(4.0, 0, 2.0, 3.0), True, True),), upper=u)                  # 1.0 x 3.0 m of it on the landing
    assert floor(half).quantity == pytest.approx(27.0) and kinds(half).count("stair_off") == 1
    said, = (q.text for q in half.doubts if q.kind == "stair_off")
    assert ": 3.00 m2" in said                                                         # what its line takes off: not the 0.3 in the wall between, nor the 2.7 in its own space, which are in no floor (W1.452, W1.472)


def test_the_same_stair_in_a_space_of_its_own_or_inside_the_landing_leaves_the_same_floor():
    """W1.349 takes the line between them away: the landing's outline then holds the stair."""
    own, inside = house((STRAIGHT,), upper=by_stair()), house((Seen(box(0, 0, 1.0, 6.0), True, True),))
    assert floor(own).quantity == pytest.approx(3.3 * 6.0) and "stair_off" not in kinds(own)
    assert floor(inside).quantity == pytest.approx(30.0 - 6.0) and kinds(inside).count("stair_off") == 1


# ---- where a stair starts, and where it arrives (W1.393) ----------------------------------------------------

def low_stair(cuts, shape=box(3, 0.5, 0.9, 2.0)):
    return house((), (Seen(shape, True, True, cuts=cuts),))


def test_where_it_starts_the_steps_come_off_to_the_break_line_and_the_floor_past_it_stays():
    held = low_stair(CUT_END)                                                          # drawn 2.0 m long, up to the break line; the hall is open past it
    assert ground(held).quantity == pytest.approx(25.59 - 1.8) and kinds(held, G).count("stair_off") == 1


@pytest.mark.parametrize(("cuts", "says"), [
    ((((2.9, 1.5), (4.0, 1.7)),), "runs on past its break line"),                      # drawn whole, half of it under the break line
    ((((2.9, 1.5), (3.4, 1.7)), ((3.4, 1.7), (3.5, 1.4)), ((3.5, 1.4), (4.0, 1.6))), "runs on past its break line"),        # the same, a zigzag
    ((), "no break line")])
def test_where_it_starts_a_stair_past_its_break_line_or_with_none_is_asked_and_never_taken_whole(cuts, says):
    held = low_stair(cuts)
    q, = (x for x in held.doubts if x.storey == G and "stair" in x.kind)
    assert ground(held).quantity == pytest.approx(25.59) and q.kind == "stair_in" and says in q.text and q in ground(held).doubts


def test_where_it_arrives_no_break_line_is_needed_and_the_landing_beside_the_top_step_stays():
    held = house((U,))
    assert floor(held).quantity == pytest.approx(30.0 - 5.2) and kinds(held).count("stair_off") == 1


def test_a_stair_that_goes_on_up_from_a_middle_floor_is_asked_where_it_runs_past_its_break_line():
    up = Seen(SECOND.outline, True, True, cuts=(((2.9, 0.9), (4.0, 1.1)),))
    held = house((STRAIGHT, up), top=())
    assert floor(held).quantity == pytest.approx(27.3) and [k for k in kinds(held) if "stair" in k] == ["stair_more"]


def test_the_stairs_step_saves_the_break_lines_near_a_stair_only():
    pytest.importorskip("numpy")
    from bim.reader.job.stair_labels import Found
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto" / "w1232"))
    import stairs as step
    near, far = ((0.0, 0.9), (1.0, 1.1)), ((5.0, 5.0), (6.0, 5.0))
    got, = seen(json.loads(json.dumps(step.saved([Found((0, 0, 1, 1), None, True, False, ())], [near, far]))))
    assert got.cuts == (near,)


def test_on_the_top_floor_a_break_line_is_the_arriving_stairs_and_the_whole_opening_comes_off():
    held = house((Seen(STRAIGHT.outline, True, True, cuts=(((-0.1, 1.4), (1.0, 1.6)),)),))
    assert floor(held).quantity == pytest.approx(27.3) and kinds(held).count("stair_off") == 1


# ---- up to its break line (W1.416) ----------------------------------------------------------------------------

HALF = (((2.9, 2.0), (4.0, 2.0)),)                                                     # the break line half way up a flight drawn whole, 3.0 m long
FLIGHT = Seen(box(3, 0.5, 0.9, 3.0), True, True, cuts=HALF, up_to=box(3, 0.5, 0.9, 1.5))


def test_where_it_starts_a_stair_drawn_whole_comes_off_up_to_its_break_line():
    held = house((), (FLIGHT,))
    assert ground(held).quantity == pytest.approx(25.59 - 1.35) and [k for k in kinds(held, G) if "stair" in k] == ["stair_off"]
    assert "1.35 m2" in next(q.text for q in held.doubts if q.kind == "stair_off")


def test_a_room_past_the_line_keeps_its_floor_and_the_hall_loses_the_steps():
    over = Seen(box(0.5, 1.8, 0.9, 4.0), True, True, cuts=(((0.4, 3.8), (1.5, 3.8)),), up_to=box(0.5, 1.8, 0.9, 2.0))          # its far end is over the Utility, y from 4.0
    held = house((), (over,))
    assert ground(held).quantity == pytest.approx(25.59 - 1.8) and floor(held, G, "Utility").quantity == pytest.approx(4.0)
    assert not [q for q in floor(held, G, "Utility").doubts if q.kind in ("stair_off", "stair_in")]


def test_where_the_drawing_does_not_tell_the_side_or_the_stair_is_not_sure_it_is_asked_and_not_cut():
    for s in (Seen(FLIGHT.outline, True, True, cuts=HALF), Seen(FLIGHT.outline, True, False, ("a tread is missing",), cuts=HALF, up_to=FLIGHT.up_to, climbs=True)):
        held = house((), (s,))
        assert ground(held).quantity == pytest.approx(25.59) and [k for k in kinds(held, G) if "stair" in k] == ["stair_in"]


@pytest.mark.parametrize(("climbs", "off", "kind"), [(True, 1.35, "stair_off"), (False, 0.0, "stair_in")])
def test_between_two_floors_it_is_cut_only_where_it_says_that_it_goes_up_from_here(climbs, off, kind):
    held = house((Seen(FLIGHT.outline, True, True, cuts=HALF, up_to=FLIGHT.up_to, climbs=climbs),), top=())
    assert floor(held).quantity == pytest.approx(30.0 - off) and [k for k in kinds(held) if "stair" in k] == [kind]


def test_a_stair_that_comes_off_whole_today_is_never_cut():
    low = Seen(box(3, 0.5, 0.9, 2.0), True, True, cuts=CUT_END, up_to=box(3, 0.5, 0.9, 1.9), climbs=True)
    assert ground(house((), (low,))).quantity == pytest.approx(25.59 - 1.8)
    top = Seen(STRAIGHT.outline, True, True, cuts=(((-0.1, 1.5), (1.0, 1.5)),), up_to=box(0, 0, 0.9, 1.5), climbs=True)
    assert floor(house((top,))).quantity == pytest.approx(27.3)


def test_a_u_cut_in_its_second_flight_comes_off_whole_up_to_the_line():
    ring = box(2.5, 0.5, 2.0, 2.6)                                                     # two flights 0.9 m wide with 0.2 m between them and a landing 0.9 m deep; the second stops at y = 1.5
    up_to = ((2.5, 0.5), (3.4, 0.5), (3.4, 2.2), (3.6, 2.2), (3.6, 1.5), (4.5, 1.5), (4.5, 3.1), (2.5, 3.1))
    held = house((), (Seen(ring, True, True, cuts=(((3.55, 1.5), (4.55, 1.5)),), up_to=up_to),))
    assert ground(held).quantity == pytest.approx(25.59 - (5.2 - 0.2 * 1.7 - 0.9 * 1.0)) and [k for k in kinds(held, G) if "stair" in k] == ["stair_off"]
