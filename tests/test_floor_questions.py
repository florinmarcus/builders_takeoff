"""W1.559: the questions of the second stop stand in one list (design: architecture/design/run-questions.md, "To add a question"). The proof is a question that only this
test knows: one line in the list, and the whole run asks it, takes it, says it and uses it. No file of `bim/` or `proto/` knows its name."""
import ast
import json
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from bim.joblist import lines as li
from bim.run import floor_questions as fq
from bim.run import gates
from bim.run import run as the_run
from bim.run.gates import Refused
from bim.run.question import FloorQuestion
from tests import joblist_house as d
from tests.test_run_parts import F, Fake, G, Job

ROOT = Path(__file__).resolve().parents[1]
ASK = " How many steps lead up to this floor?"


@dataclass(frozen=True)
class Steps:
    when: str
    number: int


def taken(got, question, at):
    if (n := got.get("steps")) is None:
        return None
    if not question or not isinstance(n, int):
        raise Refused(f"the second stop, {at.floor}, steps: {n!r} is no number of steps")
    return Steps(gates.when(got, at.floor), n)


def onto(lines, st, _, said):
    return [replace(x, how=f"{x.how}; {said.number} steps up, by your answer") if x.storey == st and x.item == li.OUTSIDE_WALL else x for x in lines]


NEW = FloorQuestion(
    "steps", ("outside",), how='"steps": a whole number.', seen=lambda h, st: {"outside": sum(w.external for w in h.model.walls.values() if w.storey == st)},
    asked=lambda seen, at: {} if "Stairs" in at.not_yours else {"outside": seen["outside"]},
    words=lambda _, at: ASK + f" {len(at.before)} given before." * bool(at.before), taken=taken, typed=lambda _, said, __: f" You typed {said.number} steps." if said else "",
    into_reading=lambda r, said: replace(r, sheet=f"{r.sheet}, {said.number} steps up"), read=lambda x: Steps(**x), onto_lines=onto)


class Real(Fake):
    """As the real steps do with the list: what each question needs of the floor as held, and each answer into the reading."""
    def read(self, f, at, tell):
        from bim.joblist.held import hold
        got = super().read(f, at, tell)
        held = hold([super().reading(f, at)])
        return replace(got, seen={**got.seen, **{k: v for q in fq.QUESTIONS for k, v in q.seen(held, f.name).items()}})

    def reading(self, f, at):
        r = super().reading(f, at)
        for q in (q for q in fq.QUESTIONS if q.into_reading and f.told.get(q.key)):
            r = q.into_reading(r, q.read(json.loads(json.dumps(vars(f.told[q.key])))))
        return r


@pytest.fixture
def with_one_more(monkeypatch):
    monkeypatch.setattr(fq, "QUESTIONS", (*fq.QUESTIONS, NEW))


def job(tmp_path, **more):
    tmp_path.mkdir(exist_ok=True)
    return Job(tmp_path, Real({G: (d.ground(), d.doors()), F: (d.upper(), d.doors())}), **more)


def files(tmp_path):
    return {x["floor"]: x for p in tmp_path.rglob("gate2/*/question.json") for x in [json.loads(p.read_text())]}


def test_a_new_question_is_one_line_in_the_list(tmp_path, with_one_more):
    """Asked after the others, with its words and how to answer; taken; on the first sheet; in the reading and on the lines of its own floor alone."""
    run = job(tmp_path)
    run.go()
    asked = files(tmp_path)
    assert asked[G]["text"].endswith(ASK) and asked[F]["text"].endswith(ASK + " 1 given before.") and asked[G]["outside"] == 4
    assert all(x["how_to_answer"].endswith(NEW.how) and list(x)[-4:] == ["outside", "says", "how_to_answer", "picture"] for x in asked.values())
    run.look(Ground={"says": "yes", "steps": 3})
    _, done = run.doubts()
    notes, by = "\n".join(done.notes), {st: [x.line for x in done.draft.lines if (x.line.storey, x.line.item) == (st, li.OUTSIDE_WALL)] for st in (G, F)}
    assert notes.count("You typed 3 steps.") == 1
    assert "3 steps up, by your answer" in by[G][0].how and by[G][0].sources[0].drawing.endswith("3 steps up") and "steps" not in by[F][0].how + by[F][0].sources[0].drawing


def test_one_that_is_not_asked_is_nowhere_and_an_answer_that_cannot_be_is_refused(tmp_path, with_one_more):
    run = job(tmp_path / "a", not_yours=["Stairs"])
    run.go()
    assert all(ASK not in x["text"] and "outside" not in x for x in files(tmp_path / "a").values())
    other = job(tmp_path / "b")
    other.look(Ground={"says": "yes", "steps": "three"})
    with pytest.raises(Refused, match="'three' is no number of steps"):
        other.go()


def test_the_real_steps_hand_it_on_through_the_file_of_the_house(tmp_path, with_one_more):
    pytest.importorskip("pymupdf")
    from proto.w1272 import house
    from proto.w1451.steps import Scripts
    (tmp_path / "steps.json").write_text('{"failed": "", "scale": 50}')
    f = gates.Floor(G, gates.Page("p.pdf", 1), (0, 0, 1, 1), "P-1", told={"steps": Steps("now", 3), "shared": None})
    s = json.loads(json.dumps(Scripts(tmp_path)._storey(f, tmp_path, 50.0)))
    assert s["steps_said"] == {"when": "now", "number": 3} and not {"shared_said", "height_said"} & set(s)
    for name, x in (("a.json", d.ground()), ("b.json", d.doors())):
        (tmp_path / name).write_text(json.dumps(x))
    (r,) = house.reading({"storeys": [{"name": G, "readings": [[str(tmp_path / "a.json"), str(tmp_path / "b.json")]], "scale": 50, "sheet": "P-1", "page": 1, "steps_said": s["steps_said"]}]}, 0)
    assert r.sheet == "P-1, 3 steps up"


def test_every_question_of_the_list_has_a_word_and_names_of_its_own_and_one_way_back_from_the_file():
    keys, held = [q.key for q in fq.QUESTIONS], [x for q in fq.QUESTIONS for x in q.holds]
    assert keys == ["not_supported", "height", "shared", "types", "not_mine", "old_work"]                 # the order on the screen and in the answer file
    assert len({*keys}) == len(keys) and sorted(x for x in {*held} if held.count(x) > 1) == ["rooms"] and all(bool(q.into_reading) == bool(q.read) for q in fq.QUESTIONS)


def test_the_run_names_no_question_of_the_second_stop():
    """What it still names of them is not of this stop: what the first one asks, by type or not and a part or the whole, with the notes that follow from it once for
    the job; and what was said of the height as an answer to the third."""
    tree = ast.parse(Path(the_run.__file__).read_text(encoding="utf-8"))
    used = {(x.value.id, x.attr) for x in ast.walk(tree) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name)}
    mine = {(m, a) for m, a in used if m in ("by_type", "how_high", "shared", "part", "height_on_walls")}
    assert mine == {("by_type", "FIRST_ASK"), ("by_type", "FIRST_HOW"), ("by_type", "wanted"), ("by_type", "notes"), ("part", "FIRST_ASK"), ("part", "FIRST_HOW"), ("part", "not_my_floors"), ("part", "NOT_THEIRS"),
                    ("part", "notes"), ("height_on_walls", "on_the_walls")}
