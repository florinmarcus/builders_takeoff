"""A yes about a room settles the room, and no wall beside it (W1.474; design: architecture/design/questions.md, "What an answer does"). Every value is invented."""
from __future__ import annotations

import json

import pytest

from bim.bimmodel import Basis
from bim.joblist import lines as li
from bim.run import money
from bim.run.run import Stop
from tests import joblist_house as d
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import G, asked, get
from tests.test_run_parts import F, Fake, Job, tagged

SIZE = "R1 is 30.00 m2 between its walls and 25.00 m2 printed: a wall that is none, or in the wrong place?"
WALLS = (li.INSIDE_WALL, li.OUTSIDE_WALL, li.ROUND)


def landing(cause=SIZE, *on):
    """The upper floor, its landing of 30.00 m2 asked about. `on`: what the question names, as the reading saved it."""
    a = d.upper()
    a["questions"] = asked(cause, *(on or ("R1", "S", "P", "N", "W")))
    return a


# ---- a yes about a room is no word on a wall (W1.474) -------------------------------------------------------------

@pytest.mark.parametrize(("cause", "on"), [
    (SIZE, ("R1", "S", "P", "N", "W")), (SIZE, ("R1",)), ("outline 30.00 m2, the sheet gives 25 m2 (printed: beside its name)", ("RG1",)),
    ("RG1 (Landing), 30.00 m2, is held as one space: no wall is read where a line of ours stood (1 place(s)). Is it one room?", ("RG1",)),
    ("the homes or the storey print 60 = 60 m2 and this floor's spaces come to 47.4 m2: do they hold more than this floor?", (G,))])
def test_a_yes_about_a_room_settles_the_room_and_leaves_its_walls_in_doubt(cause, on):
    r = read(landing(cause, *on))
    was = run(r)
    place, = (s.place for q in was.open if q.id == "reader" for s in q.spots)
    now = run(r, said={place: "yes"})
    floor = get(now.lines, G, li.FLOOR, li.TOTAL if on == (G,) else "Landing")
    assert any(d.settled for d in (*floor.doubts, *floor.own)) and not any(d.moves(li.FLOOR) for d in (*floor.doubts, *floor.own))
    for x in (x for x in now.lines if x.item in WALLS):
        assert x.basis is Basis.ASSUMED and "you said" not in x.how and x.quantity == get(was.lines, G, x.item, x.what).quantity
    assert place not in {s.place for q in now.open for s in q.spots}


def test_a_yes_about_a_wall_still_settles_the_wall():
    r = read(landing("a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", "P", "R1"))
    place, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    now = run(r, said={place: "yes"})
    assert [x.basis for x in now.lines if x.item == li.INSIDE_WALL] == [Basis.SAID] and "size_walls" not in {q.id for q in now.questions}


def test_the_walls_have_a_question_of_their_own_once_for_two_wordings_of_the_room_and_its_answer_settles_them():
    a = landing()
    a["questions"] += [{"id": "Q9", "cause": "outline 30.00 m2, the sheet gives 25 m2 (printed: beside its name)", "elements": ["RG1"]}]
    r = read(a)
    said = {s.place: "yes" for q in run(r).open if q.id == "reader" for s in q.spots}
    now = run(r, said=said)
    walls, = (s for q in now.open if q.id == "size_walls" for s in q.spots)
    assert len(said) == 2 and "size_walls" not in {q.id for q in run(r).questions}
    after = run(r, said=said | {walls.place: "yes"})
    assert all(x.basis is Basis.SAID for x in after.lines if x.item in WALLS) and "size_walls" not in {q.id for q in after.open}


def test_in_the_run_the_wall_is_a_mark_and_no_question_of_the_ten(tmp_path):
    """Mark (a): the landing is asked about, one wall of it may be wrong. From gate 3 to the draft."""
    job = Job(tmp_path, Fake({F: (landing(), tagged(1, 1.5))}))
    job.look()
    put = []
    while isinstance(got := job.go(), Stop):
        put.append(json.loads((got.folders[0] / "question.json").read_text())["question"])
        job.say(got.folders[0], choice="yes" if put[-1] == "reader" else "unknown")
    state = {x.line.item: x.state for x in got.draft.lines if x.line.item == li.INSIDE_WALL or x.line.what == "Landing"}
    assert put.count("reader") == 1 and "size_walls" not in put
    assert state[li.FLOOR] == "By your answer" and state[li.INSIDE_WALL] == "In doubt"
    wall, = (x for x in got.draft.lines if x.line.item == li.INSIDE_WALL)
    assert any("not about the wall" in w for w in wall.words)
    assert money.SIZE["size_walls"] == money.SMALL
