"""The count of why a stair stays in the floor (`tools/why_stairs.py`, issue 421 step 1): one drawn house for each reason and each end. Every size is invented.
Upstairs: Landing 5.0 x 6.0 m, Bathroom 2.9 x 6.0 m from x = 5.1. The house is `joblist_house.py`'s, as in `test_joblist_stairs.py`."""
from __future__ import annotations

import json
import shutil

import joblist_house as d
import pytest
from test_joblist_stairs import CUT_END, STRAIGHT, F, G, box

from bim.bimmodel import Source
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist.stairs import Seen
from tools import why_stairs as w


def counted(up, low=(), upper=None, seen=(), one=False):
    """The rows of the floor in question: upstairs, or the lowest floor where `one`."""
    rs = [h.Reading(G, d.ground(), d.doors(), 50, "P-1", stairs=low), h.Reading(F, upper or d.upper(), d.doors(), 50, "P-2", stairs=up, seen=seen)]
    held, settled = w.held_with(rs)
    n = 0 if one else 1
    return w.of_floor("job/r1", rs[n], held, settled.get(rs[n].storey, []), n == 0, n == 1)


def the(rows):
    x, = rows
    return x


def test_a_stair_that_comes_off_has_no_reason_and_leaves_nothing():
    x = the(counted((STRAIGHT,)))
    assert (x.end, x.found, x.on_floor, x.off, x.left, x.reasons) == (w.OFF, 2.7, 2.7, 2.7, 0.0, ())


def low(s):
    return the(counted((), (s,), one=True))


@pytest.mark.parametrize("row, says, left", [
    (lambda: the(counted((Seen(STRAIGHT.outline, True, False, ("the width is not certain",)),))), ["not sure: the width is not certain"], 2.7),
    (lambda: the(counted((Seen(STRAIGHT.outline, True, False, ("a tread is missing", "the width is not certain")),))), ["not sure: a tread is missing", "not sure: the width is not certain"], 2.7),
    (lambda: the(counted((Seen(STRAIGHT.outline, False, False),))), [w.NO_STAIR], 2.7),
    (lambda: the(counted((Seen(STRAIGHT.outline, True, False, (), False),))), [w.NO_SIZE], 2.7),
    (lambda: the(counted((Seen(STRAIGHT.outline, True, False),))), [w.UNSAID], 2.7),
    (lambda: low(Seen(box(3, 0.5, 0.9, 2.0), True, True)), ["found no break line"], 1.8),
    (lambda: low(Seen(box(3, 0.5, 0.9, 4.0), True, True, cuts=CUT_END)), ["runs on past its break line"], 3.6),
    (lambda: the(counted((Seen(box(0, 0, 4.0, 6.0), True, True),))), ["nearly all of this room"], 24.0),
    (lambda: low(Seen(box(0.5, 2.0, 0.9, 3.5), True, True, cuts=(((0.5, 5.5), (1.4, 5.5)),))), ["over more than one room"], None),
    (lambda: the(counted((Seen(box(-1.0, 0, 1.9, 3.0), True, True),))), ["could not be held"], 2.7)])
def test_each_reason_shows_by_itself(row, says, left):
    x = row()
    assert x.end == w.IN and x.off == 0 and len(x.reasons) == len(says) and all(a in b for a, b in zip(says, x.reasons, strict=True)), x
    assert left is None or x.left == pytest.approx(left)


def test_every_reason_that_holds_is_counted_not_only_the_first():
    """Not sure of it for two reasons, no break line on the lowest floor, and drawn over the hall and the cupboard beside it."""
    x = low(Seen(box(0.5, 2.0, 0.9, 3.5), True, False, ("a tread is missing", "the width is not certain")))
    assert len(x.reasons) == 4 and all(any(s in r for r in x.reasons) for s in ("tread is missing", "width is not certain", "no break line", "more than one room")), x.reasons
    past = low(Seen(box(3, 0.5, 0.9, 4.0), True, False, ("a tread is missing",), cuts=CUT_END))
    assert [r.split(",")[0] for r in past.reasons] == ["not sure: a tread is missing", "it runs on past its break line"]


def test_over_two_rooms_and_nearly_all_of_one_of_them_are_two_reasons():
    x = low(Seen(box(0, 2.9, 2.0, 3.1), True, True, cuts=(((0, 6.0), (2.0, 6.0)),)))
    assert len(x.reasons) == 2 and "more than one room" in x.reasons[0] and "nearly all of this room" in x.reasons[1], x.reasons


def test_nearly_all_of_the_room_that_holds_the_smaller_part_of_it_is_a_reason_too():
    """6.8 m2 of it in the hall, and all 4.0 of the cupboard."""
    x = low(Seen(box(0, 0.5, 2.0, 5.5), True, True, cuts=(((0, 6.0), (2.0, 6.0)),)))
    assert len(x.reasons) == 2 and "more than one room" in x.reasons[0] and "nearly all of this room" in x.reasons[1], x.reasons


def test_no_reason_is_put_under_the_nearest_one_when_the_rules_give_none(monkeypatch):
    monkeypatch.setattr(w, "every_why", lambda *a: [])
    assert the(counted((Seen(STRAIGHT.outline, True, False),))).reasons == (w.UNKNOWN,)


def test_only_the_steps_up_to_the_break_line_came_off():
    s = Seen(box(3, 0.5, 0.9, 4.0), True, True, cuts=CUT_END, up_to=box(3, 0.5, 0.9, 2.0))
    x = low(s)
    assert (x.end, x.found, x.off, x.left) == (w.PART, 3.6, 1.8, 1.8) and "up to its break line" in x.reasons[0]


def test_a_cut_stair_whose_steps_lie_in_no_room_is_not_said_to_be_off_with_a_hole():
    """Its steps up to the break line lie past the outside wall, and 1.8 m2 beyond it in the hall."""
    s = Seen(box(3, -2.0, 0.9, 4.0), True, True, cuts=(((3, 0), (3.9, 0)),), up_to=box(3, -2.0, 0.9, 1.7))
    x = low(s)
    assert (x.end, x.off, x.left, x.reasons) == (w.IN, 0.0, 1.8, (w.UNKNOWN,)), x


def by_eye(monkeypatch, shape):
    monkeypatch.setattr(h.eye, "outline", lambda x, loop: shape)
    return the(counted((STRAIGHT,), seen=(eye.Hole("Landing", (1.0, 1.0), Source("S-1", 1, "read by eye: drawn by the test"), (0.0, 0.0)),)))


def test_a_hole_that_runs_on_past_the_rooms_takes_off_only_what_lies_in_both():
    """A hole of 2 m2, half of it past the room's edge; the stair is drawn over the half inside."""
    room, stair, hole = [list(box(0, 0, 5.0, 5.0))], box(4.0, 0, 1.0, 1.0), box(4.0, 0, 2.0, 1.0)
    assert w._outside(stair, [room], [hole]) == pytest.approx(0.0)
    assert w._outside(box(3.0, 0, 2.5, 1.0), [room], [hole]) == pytest.approx(1.0)


def test_two_outlines_over_one_another_leave_their_shared_m2_once():
    a, b = (Seen(box(0, y, 0.9, 3.0), True, False, ("a tread is missing",)) for y in (0, 1.0))
    assert [x.left for x in counted((a, b))] == [2.7, 0.9]


def test_off_already_with_another_hole(monkeypatch):
    x = by_eye(monkeypatch, box(0, 0, 1.0, 3.0))
    assert (x.end, x.off, x.left, x.reasons) == (w.OTHER, 2.7, 0.0, ())


def test_a_part_off_with_another_hole_and_the_rest_left(monkeypatch):
    x = by_eye(monkeypatch, box(0, 2.0, 0.9, 2.0))
    assert (x.end, x.off, x.left) == (w.PART, 0.9, 1.8) and x.reasons == (w.SHARES,)


def test_a_small_one_that_the_standard_leaves_in_is_an_end_of_its_own():
    x = the(counted((Seen(box(2.0, 2.0, 0.9, 1.0), True, True),)))
    assert (x.end, x.off, x.left, x.reasons) == (w.SMALL, 0.0, 0.9, ())


def test_a_floor_with_no_stair_and_one_where_the_step_did_not_run():
    assert the(counted(())).end == w.NONE and the(counted(None)).end == w.NOT_RUN


def test_a_stair_in_its_own_space_or_in_no_room_is_on_no_floor_line():
    u = d.upper()
    u["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": []}
    u["names_read"] = u["names_read"][:1]
    x = the(counted((Seen(box(5.1, 0, 2.0, 3.0), True, True),), upper=u))
    assert (x.end, x.found, x.on_floor, x.left) == (w.OWN, 6.0, 0.0, 0.0)
    assert the(counted((Seen(box(20, 0, 2.0, 3.0), True, True),))).end == w.NOWHERE


def test_two_stairs_of_one_room_are_two_rows_that_add_up():
    rows = counted((STRAIGHT, Seen(box(3.0, 0, 0.9, 2.0), True, False, ("a tread is missing",))))
    assert [(x.stair, x.end, x.left) for x in rows] == [("S1", w.OFF, 0.0), ("S2", w.IN, 1.8)]
    by = w.table([*rows, *counted((Seen(STRAIGHT.outline, True, False, ("a tread is missing", "the width is not certain")),))])
    assert by["not sure: a tread is missing"] == {"stairs": 2, "runs": 1, "m2": 4.5, "of_boxes_m2": 0, "alone_stairs": 1, "alone_m2": 1.8}
    assert by["not sure: the width is not certain"]["alone_m2"] == 0


def test_the_m2_of_a_stair_nobody_measured_stand_apart():
    by = w.table(counted((Seen(STRAIGHT.outline, True, False, (), False),)))
    assert by[w.NO_SIZE]["m2"] == by[w.NO_SIZE]["of_boxes_m2"] == 2.7


def test_counting_leaves_the_products_rules_as_they_were():
    was = h._stairs, w.sr.groups
    counted((STRAIGHT,))
    assert (h._stairs, w.sr.groups) == was


def test_a_saved_run_is_read_where_it_lies_now(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("openpyxl")
    from tests.run_house import Job
    (tmp_path / "made").mkdir()
    job = Job(tmp_path / "made", **{G: {"stair": True}})
    job.sheets()
    job.go()
    job.yes()
    job.doubts()
    shutil.move(tmp_path / "made" / "run", tmp_path / "r1")
    shutil.rmtree(tmp_path / "made")
    x = the(w.rows(tmp_path / "r1", "H-1"))
    assert (x.run, x.floor) == ("H-1", G) and x.end in (w.IN, w.OFF, w.NONE), x
    kept = tmp_path / "r1" / "list" / "answers.json"
    assert {v for a in json.loads(kept.read_text())["answers"] for v in a["spots"].values()} == {"unknown"}          # "I don't know" to each changes nothing
    kept.write_text('{"answers": [{"question": "not_new", "spots": {"a": "no"}}]}')
    with pytest.raises(SystemExit, match="1 answers at stop 3"):
        w.rows(tmp_path / "r1")
