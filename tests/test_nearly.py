"""The second stop's "nearly" (W1.593; design: architecture/design/run.md, "Nearly right"): the floor is measured as it stands, all of it is in doubt, and the
first sheet says what the person said is wrong."""
from __future__ import annotations

import json
import re
from dataclasses import replace

import openpyxl
import pytest

from bim.draft import workbook
from bim.joblist import lines as li
from bim.run import gates
from bim.run.gates import Refused
from tests import joblist_house as d
from tests.test_refusals import missing
from tests.test_run_parts import SHOWN, F, Fake, G, Job, S, house

WHERE = "a corner by the kitchen is missing, about 3 m2."
NEARLY = {"says": "nearly", "where": WHERE}
ONE_BY_ONE = (li.INSIDE_DOOR, li.OUTSIDE_DOOR, li.WINDOW)


def run(at, floors=None, **by_floor):
    at.mkdir(exist_ok=True)
    job = Job(at, Steps(floors or house()))
    job.look(**by_floor)
    return job, *job.doubts()


class Steps(Fake):
    """As the real steps: the reading has what was said of the outline."""
    def reading(self, f, at):
        return replace(super().reading(f, at), nearly=f.nearly)


def test_the_floor_is_measured_as_it_stands_and_every_line_and_total_it_is_in_says_in_doubt(tmp_path):
    (_, asked, yes), (_, again, near) = run(tmp_path / "yes"), run(tmp_path / "nearly", Ground=NEARLY)
    assert [(x.line.key, x.line.quantity, x.description) for x in near.draft.lines] == [(x.line.key, x.line.quantity, x.description) for x in yes.draft.lines]
    was, mine = ({x.line.key: x for x in d.draft.lines} for d in (yes, near))
    here = [x for x in mine.values() if x.line.storey in (G, li.HOUSE) and x.line.item not in ONE_BY_ONE]
    assert len(here) > 10 and {x.line.item for x in here} >= {li.FLOOR, li.CEILING, li.INSIDE_WALL, li.OUTSIDE_WALL, li.ROUND}
    assert {x.state for x in here} == {"In doubt"} and any(was[x.line.key].state != "In doubt" for x in here)
    others = [k for k, x in mine.items() if x.line.storey in (F, S)]
    assert others and all((mine[k].state, mine[k].how) == (was[k].state, was[k].how) for k in others)
    assert [q["question"] for q in again] == [q["question"] for q in asked]                  # no stop asks it a second time


def test_the_first_sheet_and_the_questions_have_the_persons_words_and_no_number_is_made_of_them(tmp_path):
    _, _, done = run(tmp_path, Ground=NEARLY)
    note, = (x for x in done.notes if x.startswith(f"{G} ("))
    assert f'its outline is nearly right, and what is wrong: "{WHERE}"' in note and "scale and its outline are right" not in note
    assert sum("nearly right" in x for x in done.notes) == 1
    book = openpyxl.load_workbook(workbook.write(done.draft, "Drawn", tmp_path / "x.xlsx", done.notes))
    asks = [str(c.value) for row in book["Questions"].iter_rows() for c in row if "nearly right" in str(c.value)]
    assert asks and all(WHERE.rstrip(".") in x and ".." not in x for x in asks if "what is wrong" in x)
    assert not any(x.line.quantity == pytest.approx(3.0) for x in done.draft.lines)


def test_two_floors_each_keep_their_own_words(tmp_path):
    _, _, done = run(tmp_path, Ground=NEARLY, First={"says": "nearly", "where": "the landing is too wide"})
    one, = (c for c in done.draft.causes if "nearly right" in c.text)
    assert set(one.storeys) >= {G, F} and re.search(rf"{G}: .*a corner by the kitchen", one.text) and re.search(rf"{F}: .*the landing is too wide", one.text)


@pytest.mark.parametrize("where", [{}, {"where": " "}])
def test_without_what_is_wrong_it_is_refused(where):
    with pytest.raises(Refused, match="where the outline is wrong is missing"):
        gates.look({**SHOWN, "says": "nearly", **where}, G, (gates.YES, gates.NEARLY))


def test_it_holds_all_that_a_yes_may():
    space = {"space": "30.00 m2 at 2.50;3.00", "letter": "A", "called": "Stairs, 30.00 m2", "most_m2": 30.0}
    said = {**SHOWN, **NEARLY, "spaces": {space["space"]: {"floor": 4.0, "ceiling": True}}, "height": {}}
    got = gates.look(said, G, (gates.YES, gates.NEARLY), [space], ["height"])
    assert (got.says, got.where, [x.m2 for x in got.said]) == ("nearly", WHERE, [4.0])


def test_the_question_says_what_each_answer_does_and_how_much_floor_goes(tmp_path):
    steps = Steps(house())
    was = steps.read
    steps.read = lambda f, at, tell: _with(was(f, at, tell), floor_m2=58.2)
    for folder in Job(tmp_path, steps).go().folders:
        q = json.loads((folder / "question.json").read_text())
        assert q["says"] == ["yes", "nearly", "another scale", "outline wrong", "leave it out"]
        assert '"Nearly": it is measured as it stands and marked in doubt; say in one line what is wrong' in q["text"]
        assert 'With "nearly" the answer may hold all that it may with "yes".' in q["how_to_answer"]
        assert '"Outline wrong" or "leave it out": this floor, 58.20 m2 of floor as read, is in no number' in q["text"]


@pytest.mark.parametrize("says", [{"says": "outline wrong", "where": WHERE}, {"says": "leave it out"}])
def test_the_first_sheet_says_how_much_floor_was_left_out_with_a_floor(tmp_path, says):
    steps = Steps(house())
    was = steps.read
    steps.read = lambda f, at, tell: _with(was(f, at, tell), floor_m2=58.2 if f.name == G else 0.0)
    job = Job(tmp_path, steps)
    job.look(Ground=says, First={"says": "leave it out"})
    notes = job.doubts()[1].notes
    assert sum(x.startswith(f"NOT MEASURED: {G} (58.20 m2 of floor as read), {F}.") for x in notes) == 1


def _with(got, **seen):
    return replace(got, seen={**got.seen, **seen})


def test_of_a_floor_that_is_not_supported_the_question_does_not_say_that_a_yes_measures_it(tmp_path):
    from tests.test_refusals import asked, job
    text = {k: q["text"] for k, q in asked(job(tmp_path, missing())).items()}
    assert "it is measured" not in text[G] and "you measure it by hand" in text[G] and "it is measured" in text[F]


def test_nearly_does_not_bring_a_floor_back_that_is_not_supported(tmp_path):
    from tests.test_refusals import drafted
    done = drafted(tmp_path, missing(), **NEARLY)
    assert G not in {x.line.storey for x in done.draft.lines} and any(x.why.startswith("Not supported") for x in done.draft.not_measured)


def test_how_each_line_was_measured_stays_as_it_was(tmp_path):
    """Only how far to trust it changes."""
    (*_, yes), (*_, near) = run(tmp_path / "yes"), run(tmp_path / "nearly", Ground=NEARLY)
    was, now = ([(x.line.known, x.line.how) for x in of.draft.lines if x.line.what != li.TOTAL] for of in (yes, near))        # a total says how much of it is a question
    assert was == now and len(was) > 10


def test_the_real_steps_hand_the_words_on_through_the_file_of_the_house(tmp_path):
    pytest.importorskip("pymupdf")
    from proto.w1272 import house as real
    from proto.w1451.steps import Scripts
    (tmp_path / "steps.json").write_text('{"failed": "", "scale": 50}')
    f = gates.Floor(G, gates.Page("p.pdf", 1), (0, 0, 1, 1), "P-1")
    assert "nearly" not in Scripts(tmp_path)._storey(f, tmp_path, 50.0)
    s = json.loads(json.dumps(Scripts(tmp_path)._storey(replace(f, nearly=WHERE), tmp_path, 50.0)))
    for name, x in (("a.json", d.ground()), ("b.json", d.doors())):
        (tmp_path / name).write_text(json.dumps(x))
    at = {"name": G, "readings": [[str(tmp_path / "a.json"), str(tmp_path / "b.json")]], "scale": 50, "sheet": "P-1", "page": 1}
    (r,), (without,) = (real.reading({"storeys": [x]}, 0) for x in ({**at, "nearly": s["nearly"]}, at))
    assert (r.nearly, without.nearly) == (WHERE, "")
