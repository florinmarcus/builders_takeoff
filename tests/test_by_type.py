"""The stops ask whether inside walls are priced by type, and which type each is (W1.546; design: architecture/design/wall-types.md).
The house is `joblist_house`; every name is invented."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from bim.faults import BadAnswer
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist.wall_types import TypesSaid, runs_of
from bim.run import by_type
from bim.run.gates import Refused
from tests import joblist_house as d
from tests.test_run_height import Rooms
from tests.test_run_parts import F, Fake, G
from tests.test_shared_sides import AT, WHEN, Job

INSIDE = (li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET)
RUNS = [{"place": "6.00 m at 5.05;3.00", "long_m": 6.0, "at": [5.05, 3.0], "walls": ["P"]}, {"place": "2.00 m at 2.05;5.00", "long_m": 2.0, "at": [2.05, 5.0], "walls": ["U", "U2"]}]
QUESTION = by_type.asked({"inside_walls": RUNS, "sides": [{}, {}]}, True)
P, U = (x["place"] for x in RUNS)


def test_every_inside_wall_is_in_one_run_with_its_place():
    h = hh.hold([hh.Reading(G, d.ground(), d.doors(), 50, "P-1")])
    got = runs_of(h, G)
    assert sorted(i for x in got for i in x["walls"]) == ["P", "U", "V"] and len({x["place"] for x in got}) == len(got) == 3
    assert [x["at"][1] for x in got] == sorted((x["at"][1] for x in got), reverse=True)           # from the top of the plan down


def test_a_wall_has_one_number_on_both_pictures():
    """The outside sides come first, and the inside walls go on from them."""
    assert [x["wall"] for x in QUESTION["inside_walls"]] == [3, 4] and QUESTION["walls_picture"] == "walls.png"
    assert by_type.asked({"inside_walls": RUNS}, True)["inside_walls"][0]["wall"] == 1


@pytest.mark.parametrize(("seen", "is_wanted"), [({"inside_walls": RUNS}, False), ({"inside_walls": []}, True), ({}, True)])
def test_it_is_not_asked_without_the_yes_or_without_a_wall(seen, is_wanted):
    assert by_type.asked(seen, is_wanted) == {} and by_type.words({}) == ""


def test_the_first_stop_says_it_and_only_where_inside_walls_are_the_persons_work():
    assert by_type.wanted({"by_type": True}, ()) and not by_type.wanted({"by_type": True}, ("Inside walls",)) and not by_type.wanted({"by_type": False}, ()) and not by_type.wanted({}, ())
    with pytest.raises(Refused, match="not true or false"):
        by_type.wanted({"by_type": "yes"}, ())


def test_many_walls_are_drawn_twice_as_large_and_it_is_said():
    many = by_type.asked({"inside_walls": [{**RUNS[0], "place": str(n)} for n in range(41)]}, True)
    assert "There are 41 inside walls" in by_type.words(many) and "twice as large" not in by_type.words({**many, "inside_walls": many["inside_walls"][:40]})


def test_an_answer_goes_by_the_places_and_one_type_takes_many_walls():
    got = by_type.taken({**AT, "types": {"  Twin   stud ": {"walls": [P, U], "made": "framed"}}}, G, QUESTION)
    assert got == TypesSaid(WHEN, (("Twin stud", "framed", ("P", "U", "U2")),)) and by_type.taken(AT, G, QUESTION) is None
    assert by_type.typed(got, QUESTION) == " You typed the types of its inside walls: Twin stud, framed."
    some = by_type.taken({**AT, "types": {"S1": {"walls": [P]}}}, G, QUESTION)
    assert by_type.typed(some, QUESTION) == " You typed the types of its inside walls: S1. 1 of its 2 inside walls have no type given."


@pytest.mark.parametrize(("bad", "words"), [
    ("S1", "is no answer"), ({}, "is no answer"), ({" ": {"walls": [P]}}, "has no name"), ({"Not given": {"walls": [P]}}, "are called so"), ({"S1": {"walls": []}}, "has no walls"), ({"S1": [P]}, "has no walls"),
    ({"S1": {"walls": ["3"]}}, "not by its number"), ({"S1": {"walls": [3]}}, "not by its number"), ({"S1": {"walls": [P, P]}}, "type 1: wall 3 has type 1 already"), ({"S1": {"walls": [P]}, "S2": {"walls": [P]}}, "type 2: wall 3 has type 1 already"),
    ({"S1": {"walls": [P]}, "s 1": {"walls": [U]}}, "capitals or spaces alone"), ({"S1": {"walls": [P], "made": "glass"}}, "made of is 'framed' or"), ({"S1": {"walls": [P], "by": "somebody"}}, "no more than walls, parts and made")])
def test_what_cannot_be_is_refused_in_a_plain_sentence(bad, words):
    with pytest.raises(Refused, match=words):
        by_type.taken({**AT, "types": bad}, G, QUESTION)


@pytest.mark.parametrize("types", [
    '{"Zorb": {"walls": []}}', '{"Zorb": {"walls": ["Zorb"]}}', '{"Zorb": {"walls": ["PLACE"], "made": "Zorb"}}', '{"Zorb": {"walls": ["PLACE"], "Zorb": 1}}', '{"Zorb": {"walls": ["PLACE"]}, "zorb": {"walls": ["PLACE"]}}',
    '{"Zorb": {"walls": ["PLACE"]}, "Zorb 2": {"walls": ["PLACE"]}}', '{"Zorb": {"walls": ["PLACE"]}, "Zorb": {"walls": ["PLACE"]}}', '"Zorb"'])
def test_a_refused_answer_is_told_without_the_persons_own_word_in_any_file_of_the_state(tmp_path, types):
    """The name of a type is the firm's own, and a refusal goes into the status file and on the screen. One name written twice is refused too: the first would be lost."""
    run = job(tmp_path, by_type=True)
    folder, place = run.go().folders[0], None
    place = json.loads((folder / "question.json").read_text())["inside_walls"][0]["place"]
    (folder / "answer.json").write_text(json.dumps({**AT, "says": "yes"})[:-1] + ', "types": ' + types.replace("PLACE", place) + "}")
    with pytest.raises(Refused) as e:
        run.go()
    assert "no JSON" not in str(e.value)
    assert "zorb" not in str(e.value).casefold() and "zorb" not in (tmp_path / "status.jsonl").read_text().casefold()


def test_types_that_nobody_asked_for_are_refused_and_not_dropped_without_a_word():
    with pytest.raises(Refused, match='"by_type": true'):
        by_type.taken({**AT, "types": {"S1": {"walls": [P]}}}, G, {})
    assert by_type.taken(AT, G, {}) is None


# ---- the whole run -------------------------------------------------------------------------------------------------------------------------------

class Walls(Fake):
    """As the real steps do: the question holds the runs of the floor as they are held, and the reading the types that were given."""
    def __init__(self, *args, **more):
        super().__init__(*args, **more)
        self.shown = []

    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        return replace(got, seen={**got.seen, "inside_walls": runs_of(hh.hold([super().reading(f, at)]), f.name)})

    def reading(self, f, at):
        return replace(super().reading(f, at), types=f.told.get("types"))

    def show_floor(self, f, at, got, to):
        self.shown.append(len(got.seen["inside_walls"]))
        super().show_floor(f, at, got, to)


def job(tmp_path, **more):
    return Job(tmp_path, Walls({G: (d.ground(), d.doors()), F: (d.upper(), d.doors())}), **more)


def questions(tmp_path):
    return {x["floor"]: x for p in tmp_path.rglob("gate2/*/question.json") for x in [json.loads(p.read_text())]}


def inside(done, st):
    return {x.line.what: round(x.line.quantity, 2) for x in done.draft.lines if x.line.storey == st and x.line.item == li.INSIDE_WALL}


def test_from_the_first_stop_to_the_draft(tmp_path):
    """The same name on both floors; on the ground floor two walls have none."""
    run = job(tmp_path, by_type=True)
    run.go()
    asked = questions(tmp_path)
    assert all("Which type is each inside wall?" in x["text"] and '"types"' in x["how_to_answer"] and x["walls_picture"] == "walls.png" for x in asked.values()) and run.steps.shown == [3, 1]
    place = {st: next(w["place"] for w in x["inside_walls"] if w["walls"] == ["P"]) for st, x in asked.items()}
    run.look(Ground={"says": "yes", "types": {"S1": {"walls": [place[G]], "made": "framed"}}}, First={"says": "yes", "types": {"S1": {"walls": [place[F]], "made": "brick or block"}}})
    done = run.end()
    assert inside(done, G) == {"type S1, 60 to 120 mm thick": 6.0, "type not given, 60 to 120 mm thick": 4.1} and inside(done, F) == {"type S1, 60 to 120 mm thick": 6.0}
    assert {(g.section, x.line.storey) for g in done.draft.groups for x in g.lines if "S1" in x.line.what} == {(20, G), (14, F)}
    notes = "\n".join(done.notes)
    assert notes.count("one name may mean two walls") == 1 and "S1, framed. 2 of its 3 inside walls have no type given." in notes and "S1, brick or block." in notes
    assert "S1" not in (tmp_path / "status.jsonl").read_text()


class Both(Walls, Rooms):
    """The stop asks for the heights too."""


def test_a_height_given_for_the_doors_of_the_house_comes_off_the_type_that_holds_them(tmp_path):
    """Two doors of 0.9 m with no height read, in the wall of 6 m; 2.4 m high: 14.40 less 2 x 0.9 x 2.0. The floor above takes that height with its own types."""
    doors = [d.door(n, "P", (5.05, y), hole_h=[None, "missing"], leaf_h=[None, "missing"]) for n, y in ((1, 1.0), (2, 4.5))]
    run = Job(tmp_path, Both({G: (d.ground(), d.doors(*doors)), F: (d.upper(), d.doors(doors[0]))}), by_type=True)
    run.go()
    place = {st: next(w["place"] for w in x["inside_walls"] if w["walls"] == ["P"]) for st, x in questions(tmp_path).items()}
    tall = {"ceiling_m": 2.4, "walls_stop": "yes"}
    run.look(Ground={"says": "yes", "height": {**tall, "doors": {"m": 2.0, "of": "hole"}}, "types": {"S1": {"walls": [place[G]]}}},
             First={"says": "yes", "height": tall, "types": {"S2": {"walls": [place[F]]}}})
    of = {(x.line.storey, x.line.item, x.line.what.split(",")[0]): x for x in run.end().draft.lines if x.line.item in INSIDE}
    assert [round(of[G, i, "type S1"].line.quantity, 2) for i in INSIDE] == [6.0, 14.4, 10.8] and [round(of[F, i, "type S2"].line.quantity, 2) for i in INSIDE] == [6.0, 14.4, 12.6]
    assert "2 at 2.000 m, as you gave it" in of[G, li.WALL_NET, "type S1"].how and round(of[G, li.WALL_NET, "type not given"].line.quantity, 2) == round(4.1 * 2.4, 2)


@pytest.mark.parametrize("more", [{}, {"by_type": False}, {"by_type": True, "not_yours": ["Inside walls"]}])
def test_without_the_yes_the_second_stop_asks_and_shows_nothing_new(tmp_path, more):
    run = job(tmp_path, **more)
    run.go()
    for x in questions(tmp_path).values():
        assert "type" not in x["text"] and "types" not in x.get("how_to_answer", "") and not {"inside_walls", "walls_picture"} & set(x)
    assert run.steps.shown == [0, 0]
    run.look()
    done = run.end()
    assert not any("type " in x.line.what for x in done.draft.lines) and "priced by type" not in "\n".join(done.notes)


def test_a_yes_with_no_type_given_is_as_it_was(tmp_path):
    (tmp_path / "a").mkdir(), (tmp_path / "b").mkdir()
    drafts = []
    for to, more in ((tmp_path / "a", {}), (tmp_path / "b", {"by_type": True})):
        run = job(to, **more)
        run.look()
        drafts.append(run.end())
    assert drafts[0].draft == drafts[1].draft and [x for x in drafts[0].notes if "took" not in x] == [x for x in drafts[1].notes if "took" not in x]


def test_the_question_which_type_a_wall_is_stays_for_those_with_none():
    def about(*types):
        h = hh.hold([hh.Reading(G, d.ground(), d.doors(), 50, "P-1", types=TypesSaid(WHEN, types) if types else None)])
        back = {now: i for (_, i), now in h.ids.items()}
        return sorted(back[i] for x in h.doubts if x.kind == "type" for i in x.about)
    assert about() == ["P", "U", "V"] and about(("S1", "", ("P",))) == ["U", "V"] and about(("S1", "", ("P", "U", "V"))) == []


def test_a_type_that_the_bim_model_refuses_is_a_persons_to_mend_and_no_fault_of_ours():
    with pytest.raises(BadAnswer, match="refused by the rule type-said"):
        hh.hold([hh.Reading(G, d.ground(), d.doors(), 50, "P-1", types=TypesSaid(WHEN, (("S1", "", ("P",)), ("s1", "", ("U",)))))])


def test_the_second_picture_marks_each_inside_wall_and_many_are_drawn_twice_as_large(tmp_path):
    pictures, pymupdf = (pytest.importorskip(x, reason="needs the PDF tools") for x in ("proto.w1451.pictures", "pymupdf"))
    from bim.run.gates import Floor, Page
    pdf = pymupdf.open()
    pdf.new_page(width=1190, height=842)
    pdf.save(tmp_path / "plan.pdf")
    reading = hh.Reading(G, d.ground(), d.doors(), 50, "P-1")
    f = Floor(G, Page("plan.pdf", 1), (-20.0, -140.0, 200.0, 20.0), "P-1")
    runs = by_type.asked({"inside_walls": runs_of(hh.hold([reading]), G)}, True)["inside_walls"]
    for n, name in ((1, "few.png"), (20, "many.png")):
        pictures.walls(tmp_path / "plan.pdf", f, reading, runs * n, tmp_path / name)
    few, many = (pymupdf.Pixmap(tmp_path / x) for x in ("few.png", "many.png"))
    assert many.width == 2 * few.width and abs(many.height - 2 * few.height) <= 1
    assert sum(few.pixel(x, y)[0] > 150 > few.pixel(x, y)[1] for x in range(0, few.width, 7) for y in range(0, few.height, 7)) > 20


def test_the_numbers_stand_on_the_plan_in_the_sheets_own_colours_for_its_key(tmp_path):
    """W1.580: the sheet fills its one partition blue. One picture keeps that blue whole, with the wall's number off the wall; the other draws over it."""
    pymupdf = pytest.importorskip("pymupdf", reason="needs the PDF tools")
    from tests import run_house as rh
    run = rh.Job(tmp_path)
    plan = tmp_path / "in" / rh.FILES["Ground floor"]
    with pymupdf.open(plan) as pdf:
        a, b = (((rh.AT[0] + x * 20) * rh.PT, (rh.AT[1] - y * 20) * rh.PT) for x, y in ((rh.P, rh.D), (rh.P + 0.1, 0.0)))
        pdf[0].draw_rect(pymupdf.Rect(a, b), color=None, fill=(0.0, 0.4, 1.0), overlay=False)
        pdf.save(tmp_path / "new.pdf")
    (tmp_path / "new.pdf").replace(plan)
    run.sheets()
    first = run.run / "gate1" / "answer.json"
    first.write_text(json.dumps({**json.loads(first.read_text()), "by_type": True}))
    run.go()
    folder, = run.open(2).values()
    asked = json.loads((folder / "question.json").read_text())

    def blue(name):
        pix = pymupdf.Pixmap(folder / name)
        return sum(pix.pixel(x, y)[:3] == (0, 102, 255) for x in range(pix.width) for y in range(0, pix.height, 3))
    assert blue(asked["walls_as_drawn"]) > 1000 and blue(asked["walls_picture"]) == 0
    assert "Go by the colours on the plan, never by the key alone" in asked["how_to_answer"] and "say both in that same question" in asked["how_to_answer"]
    assert "one yes for all" in asked["how_to_answer"] and (run.run / "gate1" / "pages" / "01.png").exists()


def test_the_same_through_drawn_sheets_and_the_real_steps(tmp_path):
    """A type's name with signs in it, typed on a job of PDFs: on the picture, in the saved list and in the workbook, where it is a word and no formula."""
    pytest.importorskip("pymupdf", reason="needs the PDF tools")
    from tests import run_house as rh
    run = rh.Job(tmp_path)
    run.sheets()
    first = run.run / "gate1" / "answer.json"
    first.write_text(json.dumps({**json.loads(first.read_text()), "by_type": True}))
    run.go()
    folder, = run.open(2).values()
    asked = json.loads((folder / "question.json").read_text())
    assert asked["inside_walls"] and (folder / asked["walls_picture"]).stat().st_size > 1000
    assert [x["wall"] for x in asked["inside_walls"]] == list(range(len(asked["sides"]) + 1, len(asked["sides"]) + 1 + len(asked["inside_walls"])))
    name = '=S1 <"a">, 1/2'
    run.answer(folder, says="yes", types={name: {"walls": [asked["inside_walls"][0]["place"]], "made": "framed"}})
    run.doubts()
    got = run.draft()
    of = [r for r in got["lines"] if f"type {name}, " in str(r[2])]
    assert of and {str(r[0]).split(".")[0] for r in of} == {"20"} and name in got["first"] and "one name may mean two walls" in got["first"]
    saved, = run.run.rglob("list/list.json")
    assert any(f"type {name}, " in x["what"] for x in json.loads(saved.read_text())["lines"])
    assert name not in run.said and not any(name in p.read_text() for p in (run.run / "status.jsonl", run.run / "clock.json"))
