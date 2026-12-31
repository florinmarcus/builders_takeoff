"""One picture, one question, one answer (W1.489; design: architecture/design/run.md, "One picture, one question"): what a question's file says is marked, and what the picture shows of it."""
from __future__ import annotations

import json
from math import dist
from types import SimpleNamespace

import pytest

from bim.joblist import answers as an
from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.joblist.doubts import KINDS
from bim.run import marks as mk
from bim.run import money, work
from bim.run.run import _in_turn, _right
from tests import joblist_house as j
from tests import run_house as h
from tests.run_house import Job
from tests.test_run_parts import F, G, counted, house, listed, tagged, with_stair, wrong_size


def questions():
    """Every open question of a few houses, each with its list."""
    houses = (tuple(house().items()), ((G, (j.ground(), tagged(1, 1.5, doubt="two tags at one door"))), (F, (wrong_size(), tagged(11, 1.5)))), ((F, (counted(), tagged(1, 1.5))),), ((G, (j.ground(), tagged(1, 1.5))), (F, (with_stair(), tagged(11, 1.5)))))
    return [x for of in houses for x in money.doubts(listed(*of), work.kept(()))]


def test_the_marks_are_the_places_of_the_question_one_each_and_no_number_twice():
    every = questions()
    assert len({x.question for x in every}) >= 4
    for x in every:
        got = mk.marks(x)
        assert [m.place for m in got] == list(x.places) and [m.number for m in got] == list(range(1, len(got) + 1)), x.question


@pytest.mark.parametrize("kind", KINDS)
def test_a_question_of_any_kind_marks_what_its_answer_changes_and_nothing_else(kind):
    """Its words name two rooms and two walls; its answer moves one line, of one room or one wall."""
    w, = listed((G, (j.ground(), tagged(1, 1.5))))
    m = w.both[0].model
    rooms, walls = list(m.rooms)[:2], list(m.walls)[:2]
    for item, one in ((li.FLOOR, rooms[0]), (li.INSIDE_WALL, next(i for i, x in m.walls.items() if not x.external))):
        lines = [SimpleNamespace(item=item, elements=(one,), what="", quantity=1.0)]
        spots = [an.Spot(f"{kind}|{k}", G, "", (qs.DONT_KNOW,), ((*rooms, *walls, one), ()), (), (1,), (1,)) for k in "ab"]
        x = money.Asked(kind, "", (), tuple((SimpleNamespace(both=w.both, lines=lines), s) for s in spots), money.BIG, 1.0)
        got = mk.marks(x)
        assert [(m.number, m.place) for m in got] == [(1, f"{kind}|a"), (2, f"{kind}|b")]
        for mark in got:
            assert {s.what for s in mark.shapes} == {mk.ROOM if one in m.rooms else mk.WALL}
            assert one not in m.rooms or [s.loops for s in mark.shapes] == [tuple(tuple(map(tuple, p)) for p in m.rooms[one].points)]


def test_a_question_of_no_element_is_marked_as_about_the_whole_floor():
    w, = listed((G, (j.ground(), tagged(1, 1.5))))
    x = money.Asked("no_stair", "", (), ((SimpleNamespace(both=w.both, lines=[]), an.Spot("p", G, "", (), ((), ()), (), (), ())),), money.BIG, 1.0)
    assert mk.marks(x) == [mk.Mark(1, "p", G, ())]


def test_no_mark_of_a_wall_goes_past_the_room_it_is_asked_about():
    w, = listed((G, (j.ground(), tagged(1, 1.5))))
    m, longer = w.both[0].model, 0
    for r in m.rooms.values():
        xs, ys = zip(*(p for loop in r.points for p in loop), strict=True)
        for i, wall in m.walls.items():
            whole = [(wall.start, wall.end)]
            if (got := mk.cut(m, i, [r.id])) == whole:
                continue                                      # it does not stand at this room, or ends with it
            longer += 1
            t = wall.thickness + 1e-6
            assert all(min(xs) - t <= x <= max(xs) + t and min(ys) - t <= y <= max(ys) + t for part in got for x, y in part), (i, r.id)
            assert sum(dist(*part) for part in got) < wall.length
        assert mk.cut(m, i, []) == whole
    assert longer                                             # some wall here does run on past a room


def test_every_picture_is_the_clean_sheet_beside_the_same_piece_marked(tmp_path, monkeypatch):
    pymupdf = pytest.importorskip("pymupdf")
    pytest.importorskip("openpyxl")
    from proto.w1451 import pictures
    pairs, real = [], pictures._beside
    monkeypatch.setattr(pictures, "_beside", lambda rows, to, key=(): (pairs.extend((c, s) for _, c, s in rows), real(rows, to, key))[1])
    plan = tmp_path / "a.pdf"
    h.sheet(plan, G, h.ROOMS[G], "D1", stair=True)
    shapes = (mk.Shape(mk.ROOM, (((0, 0), (5, 0), (5, 6), (0, 6)),)),)
    at = SimpleNamespace(plan=SimpleNamespace(file="a.pdf", page=1), box_mm=h.BOX)
    pictures.doubt(tmp_path, [mk.Mark(1, "a", G, shapes), mk.Mark(2, "b", G, ()), mk.Mark(3, "c", F, shapes)], {n: (at, SimpleNamespace(scale=50)) for n in (G, F)}, tmp_path / "p.png")
    assert len(pairs) == 2
    for clean, marked in pairs:
        a, b = (s.on.get_pixmap(alpha=False) for s in (clean, marked))
        assert clean.box == marked.box and (a.width, a.height) == (b.width, b.height) and a.samples != b.samples
        assert a.samples == pictures.Sheet(plan, 0, h.BOX).on.get_pixmap(alpha=False).samples                 # nothing at all on the clean one
    assert pymupdf.Pixmap(tmp_path / "p.png").width > 2 * a.width


def test_a_number_never_covers_a_printed_word(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from proto.w1451 import pictures
    h.sheet(tmp_path / "a.pdf", G, h.ROOMS[G], "D1")
    s = pictures.Sheet(tmp_path / "a.pdf", 0, h.BOX)
    word = next(r for r in s.printed if s.on.rect.contains(r))
    middle = (word.tl + word.br) / 2
    q = s.clear(middle, 26)
    assert q != middle and not any(r.intersects(pymupdf.Rect(q.x - 26, q.y - 26, q.x + 26, q.y + 26)) for r in s.printed)


def test_the_stair_that_comes_off_is_shaded_at_stop_2_with_the_m2_the_list_takes_off(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("openpyxl")
    job = Job(tmp_path, (G, F), **{G: {"stair": True}, F: {"stair": True}})
    job.sheets()
    job.go()
    asked = {k: json.loads((p / "question.json").read_text()) for k, p in job.open(2).items()}
    (off,) = asked[F]["stairs_off"]
    assert (off["what"], off["m2"]) == ("taken off", 2.7) and "The stair shaded on the picture comes off this floor: 2.70 m2." in asked[F]["text"]
    assert asked[G]["stairs_off"] == [] and "shaded" not in asked[G]["text"]                                 # it starts there and nothing comes off: held with the floor above, as the list is
    job.yes()
    said = job.doubts()
    bedroom = next(r for r in job.draft()["lines"] if r[1] == F and r[2].endswith("Bedroom") and r[2].startswith("Floor"))
    assert bedroom[3] == pytest.approx(30.0 - off["m2"], abs=0.01)
    q, = (q for q in said if q["question"] == "stair_off")
    assert [(m["number"], [s["what"] for s in m["shapes"]], m["shapes"][0]["m2"]) for m in q["marks"]] == [(1, ["taken off"], 2.7)]            # the stair, not its whole room


def test_a_grey_space_is_asked_in_one_plain_question_and_the_rest_only_where_there_is_floor():
    x = {"letter": "A", "called": "Stairs, 30.00 m2", "most_m2": 30.0, "space": "30.00 m2 at 1.00;1.00"}
    first, much, ceiling = _in_turn(x)
    assert first == "We did not count the grey space A (Stairs). Is there floor to walk on?"
    assert much == "How much of it is floor: all of its 30.00 m2, or how many m2?" and ceiling == "Is there a ceiling over that floor?"
    text = _right(["Stairs, 30.00 m2"], [{**x, "ask": [first, much, ceiling]}])
    assert not any(x in text for x in (first, much, ceiling)) and "The grey space with a letter is asked about apart, after this." in text          # a yes to the floor is no yes to the space
