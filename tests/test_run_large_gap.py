"""A large part of a floor that is in no room is said first of all, with its number (W1.519; design: architecture/design/run.md, "A large part is missing").
The house is `joblist_house.py`, every size invented: with the garage held by nobody the ground floor lists 29.59 m2, and about 17.4 m2 is in no room."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from bim.joblist import not_counted as nc
from bim.joblist.held import hold
from bim.run import large_gap, refusals
from tests import joblist_house as d
from tests.test_joblist_not_counted import F, G
from tests.test_run_parts import Fake, Job
from tests.test_space_in_no_room import beside, missing

SAYS = f"{G}: about 17.4 m2 is in no room, and the list has 29.59 m2 of floor there. It is in no number."


class Seen(Fake):
    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        h = hold([self.reading(f, at)])
        return replace(got, seen={**large_gap.seen(h, f.name), **refusals.QUESTION.seen(h, f.name)})


def open_ring(a):
    """The same floor with 1 m of its south wall not read: its outside walls do not meet."""
    a["walls"]["S"]["face_a"][1][0] = a["walls"]["S"]["face_b"][1][0] = 7.0
    a["questions"][0]["cause"] = "about 17.4 m2 at (6.50, 3.00) is held as no room; it is open by 1.0 m: is a wall missed there?"
    return a


def done(tmp_path, ground):
    j = Job(tmp_path, Seen({G: (ground, d.doors()), F: (d.upper(), d.doors())}))
    questions = {q["floor"]: q for q in (json.loads((x / "question.json").read_text()) for x in j.go().folders)}
    j.look(Ground={"says": "yes", refusals.KEY: refusals.REST})             # without it such a floor is in no number: `test_refusals.py`
    return questions, j.doubts()[1]


OUTSIDE, WAY = " These may be rooms, or outside the house: look at the plan.", "a part of the house is missing, this floor can be read again before you go on, once: it may or may not find it."


@pytest.mark.parametrize(("ground", "more"), [(missing(), ""), (beside(), OUTSIDE), (open_ring(missing()), "")], ids=["inside", "we cannot tell", "an open ring"])
def test_it_stands_first_of_all_notes_and_at_the_second_stop_with_the_way_on(tmp_path, ground, more):
    questions, got = done(tmp_path, ground)
    assert got.notes[0] == SAYS + more and sum(SAYS in x for x in got.notes) == 1
    assert f"and the rooms we found have 29.59 m2 of floor.{more} {'Only if' if more else 'If'} {WAY} Say" in questions[G]["text"]
    assert questions[G]["read_again"] == f"start the same run again with --read-again '{G}'" and not {"read_again", "large_gap"} & set(questions[F])


@pytest.mark.parametrize(("m2", "said"), [(7.3, False), (7.5, True)])
def test_under_a_quarter_of_what_the_floor_lists_says_nothing_new(m2, said):
    """A quarter of 29.59 is 7.40."""
    held = hold([Fake({G: (missing(f"an empty space of {m2:.2f} m2 at (6.50, 3.00) is no room: a room or a shaft not held?"), d.doors())}).reading(type("f", (), {"name": G, "number": "P-1"}), None)])
    assert bool(large_gap.seen(held, G)) is said and len(nc.not_counted(held)) == 1


def test_the_second_stop_sends_to_its_picture_only_where_that_marks_every_space(tmp_path):
    """`marks` holds each space that is weighed here; one beyond the picture's edge has none, and then it is the plan."""
    steps = pytest.importorskip("proto.w1451.steps")
    held = hold([Fake({G: (beside(), d.doors())}).reading(type("f", (), {"name": G, "number": "P-1"}), None)])
    weighed = [s for s in nc.not_counted(held) if s.at and s.m2]
    for box, word in (((0, -400, 400, 0), "picture"), ((0, -1, 1, 0), "plan")):
        seen = steps.left_out(held, (), (box[0], box[1], box[2], box[3]), 50)
        on_it = not any(steps.EDGE in x for x in seen["not_counted"])
        assert on_it is (word == "picture") and len(seen.get("in_no_room", ())) == (len(weighed) if on_it else 0)
        text = large_gap.words(large_gap.seen(held, G, on_picture=on_it))
        assert f"look at the {word}. Only if {WAY}" in text


def test_no_number_of_the_draft_moves_and_a_plain_house_says_nothing(tmp_path):
    questions, got = done(tmp_path, d.ground())
    assert "is in no room" not in " ".join((*got.notes, *(q["text"] for q in questions.values())))


def test_a_floor_with_no_room_at_all_says_it_too():
    a = missing()
    a["rooms"] = {}
    held = hold([Fake({G: (a, d.doors())}).reading(type("f", (), {"name": G, "number": "P-1"}), None)])
    assert "the list has no floor there" in large_gap.seen(held, G)["large_gap"]


def test_two_places_of_one_size_are_both_said():
    from bim.draft.causes import _name
    from bim.joblist import doubts as db
    of = [db.Doubt("space", G, db.text("space", "4.0"), at=(x, 5.0)) for x in (1.0, 7.0)]
    assert _name(of) == "about 4.0 and 4.0 m2 between walls is in no room"
    screens = [db.Doubt("at_screen", G, db.text("at_screen", "1.2"), about=(r,)) for r in ("K", "L")]
    parts = [db.Doubt("two_parts", G, db.text("two_parts", *c), about=(r,)) for r, c in (("K", ("30.00", "20.00")), ("L", ("30.00", "20.00")), ("M", ("25.00", "20.00")))]
    assert _name(parts[:2]) == "the sheet prints 30.00 m2 for this open space, and its two parts measure 20.00 m2 together"
    assert "prints 30.00 and 25.00 m2" in _name(parts) and "measure 20.00 and 20.00 m2" in _name(parts)              # each print with its own parts
    assert _name(screens).startswith("1.2 and 1.2 m of glass screen") and _name(of[:1] * 2) == "about 4.0 m2 between walls is in no room"


def test_the_first_sheet_has_a_number_where_three_dots_stood(tmp_path):
    from bim.draft import workbook
    a = missing()
    del a["rooms"]["R2"]
    a["questions"].append({"id": "Q2", "cause": "an empty space of 4.00 m2 at (1.00, 5.00) is no room: a room or a shaft not held?", "elements": ["U", "V"]})
    _, got = done(tmp_path, a)
    short = {c.short for c in got.draft.causes}
    assert "about 17.4 and 4.0 m2 between walls is in no room" in short and not any("…" in x for x in short)
    assert workbook.TOP
