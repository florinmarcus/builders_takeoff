"""What a floor is made of (W1.333; architecture/design/build-ups.md). Every word and size here is made up."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis, BimModel, BuildUpIn, Layer, Source, StoreyIn, Value
from bim.reader.job import floor_notes as fn
from bim.reader.job.build_up_offer import Tied, holds, names_another, offer
from tests.test_bim_model import refuse

SRC = Source("X-1", 1, "printed note")
JOB = ("ground", "first", "second")


def mm(n):
    return Value(n / 1000, Basis.DIMENSIONED)


def new(*storeys):
    m = BimModel()
    for s in storeys or JOB:
        q = m.ask("height", s, (s,)).id
        assert m.add_storey(StoreyIn(s, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), SRC)).accepted
    return m


def layers(*words):
    return tuple(fn.layer(w) for w in words)


FLOOR = BuildUpIn(("ground",), (Layer("65mm screed", mm(65)), Layer("DPM"), Layer("120mm insulation", mm(120))), SRC)


def add(b):
    return lambda m: m.add_build_up(b)


# ---- the validator ----

def test_a_build_up_is_held_as_printed():
    m = new()
    assert m.add_build_up(FLOOR).id == "B1"
    assert [x.words for x in m.build_ups["B1"].layers] == ["65mm screed", "DPM", "120mm insulation"]


@pytest.mark.parametrize(("change", "rule"), [
    ({"source": Source("", 1, "x")}, "source-missing"),
    ({"storeys": ("attic",)}, "storey-unknown"),
    ({"storeys": ()}, "bad-build-up"),
    ({"storeys": ("ground", "ground")}, "bad-build-up"),
    ({"layers": ()}, "bad-build-up"),
    ({"layers": (Layer(" "),)}, "bad-build-up"),
    ({"part": " "}, "bad-build-up"),
    ({"layers": (Layer("screed", mm(65)),)}, "layer-printed"),
    ({"layers": (Layer("65mm screed", mm(75)),)}, "layer-printed"),
    ({"layers": (Layer("65mm screed", Value(0.065, Basis.ASSUMED, "Q1")),)}, "layer-printed"),
    ({"part": "garage"}, "part-unplaced"),
    ({"question": "Q99"}, "basis-unanswered"),
])
def test_what_is_refused(change, rule):
    refuse(new(), add(replace(FLOOR, **change)), rule)


def test_two_build_ups_of_one_floor_stand_only_under_one_question():
    m = new()
    q = m.ask("which note holds", "ground", ("a", "b")).id
    other = m.ask("another", "ground", ("a",)).id
    assert m.add_build_up(replace(FLOOR, question=q)).accepted
    refuse(m, add(FLOOR), "build-up-twice")
    refuse(m, add(replace(FLOOR, question=other)), "build-up-twice")
    assert m.add_build_up(replace(FLOOR, question=q)).accepted
    assert m.add_build_up(replace(FLOOR, storeys=("first",))).accepted
    assert m.add_build_up(replace(FLOOR, part="garage", question=q)).accepted


# ---- the size a layer prints ----

@pytest.mark.parametrize(("words", "want"), [
    ("65mm screed", 0.065), ("SCREED 65 MM THICK", 0.065), ("9.5mm plasterboard", 0.0095), ("min 80mm quilt between joists", 0.08),
    ("200mm deep joists at 400mm centres", 0.2), ("90mm quilt @ 450mm c/c", 0.09), ("90mm quilt, lapped 150mm", 0.09), ("25mm plywood with 16mm pipes", 0.025),
    ("140mm high performance insulation", 0.14), ("65mm screed with pipes", 0.065), ("insulation: 90mm", 0.09), ("90mm rigid closed cell foil faced insulation", 0.09),
    ("DPM with 120mm overlaps", None), ("joists, minimum bearing 90mm onto the wall", None), ("hardcore laid in 200mm layers", None), ("sheet on DPM, 90mm turned up", None), ("30mm of anything", None),
    ("screed", None), ("65 screed", None), ("50 x 100mm battens", None), ("240x45mm joists", None), ("3-7mm adhesive", None), ("3 to 7mm adhesive", None), ("30mm and 60mm boards", None),
    ("8mm sheet and a 20mm deck", None), ("1200g DPM", None), ("0mm gap", None), ("60mm + 30mm board", None),
])
def test_one_plain_size_is_a_thickness(words, want):
    assert fn.thickness(words) == pytest.approx(want) if want else fn.thickness(words) is None


# ---- notes and pieces ----

def column(texts, x=10.0, y=10.0, h=2.0, wide=60.0, gap=0.5):
    return [fn.Line(t, (x, y + i * (h + gap), x + wide, y + i * (h + gap) + h), h) for i, t in enumerate(texts)]


def test_lines_close_under_one_another_are_one_note():
    a = column(["65mm screed on", "120mm insulation"])
    b = column(["18mm board deck", "joists"], x=100)
    far = column(["carpet and underlay"], y=40)
    got = fn.grouped([*b, *far, *a, fn.Line("·", (8, 10, 9, 12), 2.0)])
    assert sorted(n.words for n in got) == ["18mm board deck joists", "65mm screed on 120mm insulation", "carpet and underlay"]


def test_a_note_of_one_material_is_none():
    assert fn.notes(column(["65mm screed", "to falls"])) == []


def test_the_word_list_only_helps_to_offer_a_note():
    unknown, one, none = (fn.all_notes(column(t))[0] for t in (["20mm cork", "on 30mm hemp"], ["screed to falls"], ["see the engineer"]))
    assert fn.offered(unknown) and fn.unasked(unknown) is None
    assert not fn.offered(one) and fn.unasked(one) == "one known material"
    assert fn.unasked(none) is None and fn.unasked(fn.all_notes(column(["20mm cork"]))[0]) == "a size, no known material"


def test_letters_of_another_size_are_another_note():
    assert len(fn.grouped([*column(["FLOOR A"], h=4.0), *column(["65mm screed"], y=14.5)])) == 2


def test_prose_is_cut_before_a_size_but_not_inside_one():
    n = fn.Note(tuple(column(["235mm deep joists @ 450mm c/c with 20mm deck. Ceiling of 50 x 25mm battens + 13mm board"])))
    assert n.pieces == ["235mm deep joists @ 450mm c/c with", "20mm deck.", "Ceiling of 50 x 25mm battens", "+", "13mm board"]
    assert "".join(n.pieces).replace(" ", "") == n.words.replace(" ", "")


def test_layers_are_the_words_the_ids_name():
    p = {"P1": "Floor A", "P2": "65mm screed on", "P3": "insulation", "P4": "120mm thick", "P5": "see the engineer", "P6": "Floor B", "P7": "20mm deck"}
    said = dict(zip(p, ["heading", "layer", "layer", "more", "other", "heading", "layer"], strict=True))
    got = fn.printed(p, said)
    assert [(x.heading, [y.words for y in x.layers]) for x in got] == [("Floor A", ["65mm screed on", "insulation 120mm thick"]), ("Floor B", ["20mm deck"])]
    assert [y.thickness and y.thickness.number for y in got[0].layers] == [0.065, 0.12]


@pytest.mark.parametrize("said", [["more", "layer"], ["other", "more"]])
def test_a_piece_cannot_go_on_from_nothing(said):
    p = {"P1": "a", "P2": "b"}
    assert fn.refused(p, dict(zip(p, said, strict=True)))


def test_the_line_over_a_note_is_beside_it():
    head = fn.Line("GARAGE FLOOR", (10, 4, 40, 7), 3.0)
    far = fn.Line("KITCHEN", (200, 4, 230, 7), 3.0)
    body = column(["65mm screed", "120mm insulation"])
    assert [x.words for x in fn.beside(fn.Note(tuple(body)), [head, far, *body])] == ["GARAGE FLOOR"]


def test_paragraphs_of_one_column_are_one_note_and_the_next_section_is_another():
    page = [*column(["65mm screed on", "120mm insulation"]), *column(["DPM lapped", "at the edges"], y=17.5), *column(["18mm plywood on joists"], y=40), *column(["carpet on underlay"], x=90, y=22)]
    assert sorted(n.words for n in fn.notes(page)) == ["18mm plywood on joists", "65mm screed on 120mm insulation DPM lapped at the edges", "carpet on underlay"]


@pytest.mark.parametrize(("words", "want"), [
    ("6MM BOARD & 20MM DECKING", ["6MM BOARD &", "20MM DECKING"]),                       # capitals are cut as small letters are
    ("tiles on adhesive on plywood fixed to joists", ["tiles", "on adhesive", "on plywood fixed to joists"]),
    ("screed on top of the works", ["screed on top of the works"]),                      # one side names no material
    ("insulation with quilt", ["insulation with quilt"]),                                # nor another one
])
def test_layers_in_one_line_are_cut_apart(words, want):
    assert fn.Note(tuple(column([words]))).pieces == want


# ---- which floor ----

A = layers("65mm screed", "separating layer", "120mm insulation", "DPM", "200mm beam and block")
B = layers("65mm screed", "120mm insulation", "200mm beam and block")
C = layers("65mm screed", "120mm insulation", "150mm beam and block")


def test_the_fuller_note_holds_the_shorter_and_never_another_size():
    assert holds(A, B) and holds(A, tuple(reversed(B)))
    assert not holds(B, A) and not holds(A, C)


@pytest.mark.parametrize(("words", "storeys", "want"), [
    ("FIRST FLOOR", ("ground",), True), ("FIRST & SECOND FLOOR CORK", ("first",), False), ("ground floor", ("ground",), False),
    ("FIRST FLOOR", ("first", "second"), True), ("ground floor", ("basement",), True), ("lower ground floor", ("ground",), True), ("general floor", ("ground",), False), ("first fix", ("ground",), False),
])
def test_a_heading_that_names_another_floor(words, storeys, want):
    assert names_another(words, storeys) is want


def tie(i, of, storeys=("ground",), part=None, sure=True, sheet="X-1"):
    return Tied(i, of, storeys, part, sure, Source(sheet, 1, "printed note"))


def asked(m):
    return {s: [q.cause for q in m.questions.values() if q.storey == s and q.cause != "height"] for s in m.storeys}


def test_one_note_and_its_shorter_double_are_one_build_up_with_no_question():
    m = new("ground")
    offer(m, ("ground",), [tie("b", B, sheet="X-2"), tie("a", A)])
    assert [b.layers for b in m.build_ups.values()] == [A]
    assert "X-2" in m.build_ups["B1"].source.how and asked(m) == {"ground": []}


def test_two_notes_that_differ_are_both_held_under_one_question_naming_both():
    m = new("ground")
    offer(m, ("ground",), [tie("a", A), tie("c", C, sheet="X-2")])
    (q,) = asked(m)["ground"]
    assert "X-1" in q and "X-2" in q
    assert len(m.build_ups) == 2 and all(b.question for b in m.build_ups.values())


def test_nothing_printed_is_one_question_and_nothing_held():
    m = new()
    offer(m, JOB, [])
    assert not m.build_ups and [len(q) for q in asked(m).values()] == [1, 1, 1]


def test_all_that_is_open_on_a_floor_is_one_question():
    m = new("ground", "first")
    offer(m, ("ground", "first"), [tie("a", A), tie("c", C, sheet="X-2"), tie("g", layers("90mm topping", "slab"), part="GARAGE", sure=False), tie("u", layers("20mm deck", "joists"), storeys=(), sheet="X-9")])
    got = asked(m)
    assert [len(v) for v in got.values()] == [1, 1]
    assert "GARAGE" in got["ground"][0] and "X-9" in got["first"][0]


@pytest.mark.parametrize(("of", "asks"), [
    (("18mm plywood", "240mm joists"), "structure only"), (("65mm screed", "DPM with 120mm overlaps"), "120mm overlaps"), (("18mm plywood", "240mm joists", "carpet"), None),
])
def test_a_whole_floor_in_doubt_carries_the_question(of, asks):
    m = new("ground")
    offer(m, ("ground",), [tie("a", layers(*of))])
    assert bool(m.build_ups["B1"].question) == bool(asks)
    assert [asks in q for q in asked(m)["ground"]] == ([True] if asks else [])


def test_a_part_is_never_folded_into_another_part():
    m = new("ground")
    offer(m, ("ground",), [tie("a", A, part="COLD ROOMS"), tie("b", B, part="CARPET"), tie("c", B, part="Cold rooms", sheet="X-2")])
    assert {b.part for b in m.build_ups.values()} == {"COLD ROOMS", "CARPET"}


def test_one_layer_is_no_build_up_and_is_named_only_where_nothing_else_is():
    m = new("ground", "first")
    offer(m, ("ground", "first"), [tie("a", A), tie("s", layers("18mm plywood"), storeys=("ground", "first"), sheet="X-2")])
    got = asked(m)
    assert [b.layers for b in m.build_ups.values()] == [A] and got["ground"] == [] and "X-2" in got["first"][0]


def test_a_note_no_storey_is_told_for_is_asked_about_even_when_every_floor_has_one():
    m = new("ground")
    offer(m, ("ground",), [tie("a", A), tie("u", layers("20mm deck", "joists"), storeys=(), sheet="X-9")])
    assert "X-9" in asked(m)["ground"][0] and len(m.build_ups) == 1


def test_a_note_not_told_whole_or_part_is_never_held_as_the_whole():
    m = new("ground")
    offer(m, ("ground",), [tie("a", A, sure=False)])
    assert m.build_ups["B1"].part and m.build_ups["B1"].question


# ---- the whole step on a drawn page, the AI's answers made up ----

@pytest.fixture
def step(tmp_path, monkeypatch):
    pymupdf = pytest.importorskip("pymupdf")
    import importlib
    import sys

    monkeypatch.syspath_prepend(str(STEP.parent))
    kept = sys.modules.pop("build_ups", None)
    mod = importlib.import_module("build_ups")
    doc = pymupdf.open()
    page = doc.new_page(width=800, height=600)
    page.insert_text((50, 60), "FIRST FLOOR", fontsize=14)
    for n, t in enumerate(("20mm plywood deck", "with 90mm quilt between", "", "refer to the engineer")):
        page.insert_text((50, 80 + 12 * n), t, fontsize=10)
    page.insert_text((400, 80), "65mm screed on", fontsize=10)
    page.insert_text((400, 92), "120mm insulation", fontsize=10)
    page.insert_text((400, 300), "a wall of blockwork", fontsize=10)
    doc.save(tmp_path / "X-1.pdf")
    (tmp_path / "c.json").write_text(json.dumps({"storeys": ["ground", "first"], "files": [str(tmp_path / "X-1.pdf"), str(tmp_path / "X-1.pdf")]}))
    asked = []

    def ask(run, prompt, _model, name, refused):
        asked.append(name)
        y = ANSWERS[name]
        assert refused(y) is None, refused(y)
        (run / f"{name}.json").write_text(json.dumps(y))
        return y
    monkeypatch.setattr(mod, "ask", ask)
    yield lambda **k: (mod.main(tmp_path / "c.json", tmp_path / "out", "none", **k), json.loads((tmp_path / "out" / "build_ups.json").read_text()), asked, tmp_path / "out")[1:]
    sys.modules.pop("build_ups", None)
    if kept:
        sys.modules["build_ups"] = kept


STEP = Path(__file__).resolve().parents[1] / "proto" / "w1232" / "build_ups.py"
ANSWERS = {
    "pieces1": {"N": {"N1": {"about": "floor", "pieces": {"P1": "layer", "P2": "more", "P3": "layer", "P4": "other"}}, "N2": {"about": "floor", "pieces": {"P1": "layer", "P2": "layer"}}}},
    "ties1": {"B": {"B1": {"what": "floor", "storeys": ["S2"], "covers": "whole", "named_by": "L1"}, "B2": {"what": "floor", "storeys": ["S1"], "covers": "whole", "named_by": "drawing"}}},
}


def test_the_step_holds_each_floor_as_printed(step):
    got, asked, out = step(saved=False)
    notes = json.loads((out / "notes.json").read_text())
    assert len(notes) == 2                                        # the same page twice in the files is read once
    floors = {tuple(h["storeys"]): [(x["words"], x["thickness_mm"]) for x in h["layers"]] for h in got["held"]}
    assert floors == {("first",): [("20mm plywood deck with", 20.0), ("90mm quilt between", 90.0)], ("ground",): [("65mm screed on", 65.0), ("120mm insulation", 120.0)]}
    assert got["not_asked"] == {}
    assert got["questions"] == [] and asked == ["pieces1", "ties1"]
    assert (out / "pages" / "page1.png").exists() and (out / "notes" / "B1.png").exists()
    asked.clear()
    assert step(saved=True)[0] == got and asked == []


def test_a_label_printed_apart_is_asked_about_and_not_held(step, monkeypatch):
    b = ANSWERS["ties1"]["B"]["B2"]
    monkeypatch.setitem(b, "apart", ["L1"])
    got = step(saved=False)[0]
    ground = next(h for h in got["held"] if h["storeys"] == ["ground"])
    assert [x["words"] for x in ground["layers"]] == ["65mm screed on", "120mm insulation"] and ground["question"]
    assert [q["storey"] for q in got["questions"]] == ["ground"] and "a wall of blockwork" in got["questions"][0]["cause"]


@pytest.mark.parametrize("apart", [["L99"], ["L1"]])
def test_a_label_apart_must_be_one_given_and_not_the_one_that_names_the_floor(apart):
    import sys
    sys.path.insert(0, str(STEP.parent))
    from build_ups import ties_wrong
    y = {"B": {"B1": {"what": "floor", "storeys": ["S1"], "covers": "whole", "named_by": "L1", "apart": apart}}}
    assert "apart" in ties_wrong(y, ["B1"], {"B1": {"L1": "a", "L2": "b"}}, {"S1": "ground"})


@pytest.mark.parametrize("left_out", ["covers", "storeys"])
def test_an_answer_with_a_part_left_out_is_asked_again(left_out):
    import sys
    sys.path.insert(0, str(STEP.parent))
    from build_ups import ties_wrong
    said = {"what": "floor", "storeys": ["S1"], "covers": "whole", "named_by": "drawing"}
    def check(v):
        return ties_wrong({"B": {"B1": v}}, ["B1"], {"B1": {}}, {"S1": "ground"})
    assert check(said) is None
    assert "not said" in check({k: v for k, v in said.items() if k != left_out})


def test_the_same_words_on_other_lines_are_asked_about_by_themselves(step, tmp_path, monkeypatch):
    import pymupdf
    doc = pymupdf.open()
    for texts in (("65mm screed on insulation", "to falls"), ("65mm screed", "on insulation to falls")):
        for n, t in enumerate(texts):
            (doc.new_page(width=800, height=600) if n == 0 else doc[-1]).insert_text((50, 80 + 12 * n), t, fontsize=10)
    doc.save(tmp_path / "X-1.pdf")
    two = {"about": "floor", "pieces": {"P1": "layer", "P2": "layer", "P3": "more"}}
    monkeypatch.setitem(ANSWERS, "pieces1", {"N": {"N1": two, "N2": {"about": "floor", "pieces": {"P1": "layer", "P2": "layer"}}}})
    monkeypatch.setitem(ANSWERS, "ties1", {"B": {b: {"what": "floor", "storeys": [s], "covers": "whole", "named_by": "drawing"} for b, s in (("B1", "S1"), ("B2", "S2"))}})
    got = step(saved=False)[0]
    assert [[x["words"] for x in h["layers"]] for h in got["held"]] == [["65mm screed", "on insulation to falls"]] * 2


def test_a_heading_of_another_floor_is_a_question(step, monkeypatch):
    monkeypatch.setitem(ANSWERS["ties1"]["B"]["B1"], "storeys", ["S1"])
    got = step(saved=False)[0]
    assert [h["storeys"] for h in got["held"]] == [["ground"]]
    assert [q["storey"] for q in got["questions"]] == ["first"] and "X-1.pdf" in got["questions"][0]["cause"]
