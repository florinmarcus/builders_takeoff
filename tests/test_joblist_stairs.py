"""The stair's opening comes off the floor above, assumed and asked (W1.372; architecture/design/quantities.md, "The stair's opening").
The house is drawn in `joblist_house.py`; every size is invented and worked out by hand. Upstairs: Landing 5.0 x 6.0 m, Bathroom 2.9 x 6.0 m from x = 5.1."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblist_house as d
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
BELOW = (Seen(box(3, 0.5, 0.9, 2.0), True, True),)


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
def test_the_opening_comes_off_the_floor_above_assumed_and_asked(stair, off):
    held = house((stair,))
    x = floor(held)
    assert x.quantity == pytest.approx(30.0 - off) and f"less {off:.2f} m2" in x.how
    hole, = held.model.holes.values()
    assert hole.basis is Basis.ASSUMED and hole.question in held.model.questions and hole.under is None
    assert kinds(held).count("stair_off") == 1 and "stair_in" not in kinds(held) and "no_stair" not in kinds(held)
    assert any(q.kind == "stair_off" for q in x.doubts) and f"{off:.2f} m2" in next(q.text for q in held.doubts if q.kind == "stair_off")


def test_only_the_floor_above_loses_it():
    """The room a stair stands in, or under one, keeps its floor; the ceiling under the opening is asked about as before."""
    plain, held = house(None, None), house((STRAIGHT,))
    for a, b in zip([x for x in listed(plain) if x.storey == G], [x for x in listed(held) if x.storey == G], strict=True):
        assert (a.item, a.what, a.quantity) == (b.item, b.what, b.quantity)
    assert "open_above" in kinds(held, G)


def test_no_stairs_handed_over_changes_nothing():
    want = listed(h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, d.upper(), d.doors(), 50, "P-2")]))
    for up, low in ((None, None), (None, BELOW), ((STRAIGHT,), None), ((), ()), ((), BELOW)):
        assert listed(house(up, low)) == want


def asked(held, words):
    assert not held.model.holes and floor(held).quantity == pytest.approx(30.0)
    q, = (x for x in held.doubts if x.storey == F and x.kind == "stair_in")
    assert words in q.text and held.model.rooms[q.about[0]].names == ("Landing",) and q in floor(held).doubts


@pytest.mark.parametrize("up", [Seen(STRAIGHT.outline, True, False, ("the width is not certain",)), Seen(STRAIGHT.outline, False, False)])
def test_a_stair_not_sure_is_a_question_on_its_room(up):
    asked(house((up,)), "may hold a stair")


@pytest.mark.parametrize("low", [(), (Seen(BELOW[0].outline, True, False),), (Seen(BELOW[0].outline, False, False),)])
def test_no_sure_stair_on_the_floor_below_is_a_question(low):
    asked(house((STRAIGHT,), low), "floor below")


OTHER = Seen(box(1.1, 0, 0.9, 3.0), True, True)


@pytest.mark.parametrize("low", [BELOW, (*BELOW, Seen(box(1, 3, 0.9, 2.0), True, True))])
@pytest.mark.parametrize("other", [OTHER, Seen(OTHER.outline, True, False), Seen(OTHER.outline, False, False)])
@pytest.mark.parametrize("top", [None, ()])
def test_more_than_one_on_a_floor_is_a_question_however_many_stand_below(low, other, top):
    """The two may be the runs of one stair, whose landing would then stay in the floor; or one goes up from here."""
    asked(house((STRAIGHT, other), low, top), "more than one")


def test_one_stair_on_a_floor_between_two_comes_off():
    held = house((STRAIGHT,), top=(STRAIGHT,))
    assert floor(held).quantity == floor(held, S).quantity == pytest.approx(27.3)


def test_a_stair_in_its_own_walls_takes_nothing_off_twice():
    u = d.upper()
    u["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": []}
    u["names_read"] = u["names_read"][:1]
    own = Seen(box(5.1, 0, 2.0, 3.0), True, True)
    with_, without = house((own,), upper=u), house(None, None, upper=u)
    assert listed(with_) == listed(without) and not with_.model.holes


def test_an_opening_the_bim_model_refuses_is_a_question():
    asked(house((Seen(box(-1.0, 0, 1.9, 3.0), True, True),)), "could not be held")


def test_the_lowest_floor_read_loses_nothing():
    held = house(None, BELOW)
    assert not held.model.holes and "stair_off" not in kinds(held, G)


def test_a_saved_file_becomes_what_the_list_reads():
    got = seen([{"outline": [[0, 0], [0.9, 0], [0.9, 3], [0, 3]], "is_stair": True, "outline_sure": True, "doubts": []}, {"outline": [], "box": [1, 1, 2, 3], "is_stair": True, "outline_sure": False, "doubts": ["no row"]}])
    assert got[0].sure and got[0].outline == box(0, 0, 0.9, 3) and not got[1].sure and got[1].outline == box(1, 1, 1, 2)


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
    assert seen(json.loads(json.dumps(step.saved(found)))) == (Seen(box(0, 0, 1, 1), True, False, ("no row",)),)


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
    assert not any("is taken off this floor" in q.cause for q in held.model.questions.values())


def test_a_stair_partly_in_another_hole_is_a_question_that_says_so(monkeypatch):
    held = by_eye_too(monkeypatch, box(0, 2.0, 0.9, 2.0))                             # shares 0.9 of its 2.7 m2
    q, = (x for x in held.doubts if x.kind == "stair_in" and x.storey == F)
    assert floor(held).quantity == pytest.approx(28.2) and "part of it is off already" in q.text and "stair_off" not in kinds(held)
    assert not any("is taken off this floor" in x.cause for x in held.model.questions.values())


def test_a_refused_opening_leaves_no_question_that_says_it_is_off():
    held = house((Seen(box(-1.0, 0, 1.9, 3.0), True, True),))
    assert not any("is taken off this floor" in x.cause for x in held.model.questions.values())


@pytest.mark.parametrize(("stairs", "want"), [((STRAIGHT,), "stair_off"), ((Seen(STRAIGHT.outline, True, False),), "stair_in"), ((), "stair_in"), (None, "stair_in")])
def test_a_stair_that_ran_into_the_landing_when_a_wall_was_taken_out_is_asked_about_once(stairs, want):
    r = (h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=BELOW), h.Reading(F, by_stair(), d.doors(), 50, "P-2", stairs=stairs))
    held = an.work((r, r), (), (), {f"not_new|{F}|Z": "no"}).both[0]
    assert [k for k in kinds(held) if "stair" in k] == [want]
    assert floor(held).quantity == pytest.approx(27.3 if want == "stair_off" else 30.0)


def test_the_draft_says_the_opening_on_its_line_and_that_it_is_assumed():
    q = next(x for x in house((STRAIGHT,)).doubts if x.kind == "stair_off")
    assert causes.short(q) == "a stair's opening of 2.70 m2 is taken off, as assumed"
