"""Tiles for the drawing expert and the code around its answers, with a fake expert (design: bim-reader.md, "The
drawing expert labels every candidate"). Red first. Tiny sheets drawn by code; no AI.
"""
import json

import pytest

from tests.test_finders import outline_of
from tests.test_reader_offer import BOX, SCALE, TITLE, tiny_sheet

pymupdf = pytest.importorskip("pymupdf")

L = [(0, 0, 12, 0.3), (11.7, 0.3, 12, 5), (6, 4.7, 11.7, 5), (6, 5, 6.3, 9), (0, 8.7, 6, 9), (0, 0.3, 0.3, 8.7)]


def prepared(tmp_path, walls):
    from bim.reader.expert import prepare_sheet
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE, SCALE], walls=walls)
    return pdf, prepare_sheet(pdf, "00", tmp_path / "job", outline_of(walls))


def all_outside(prep):
    return {"labels": {c: "outside wall" for c in prep.ids}, "missed_here": []}


def test_tiles_cover_every_candidate_and_the_left_image_is_the_page_untouched(tmp_path):
    pdf, prep = prepared(tmp_path, BOX)
    assert prep.ids == ["C1", "C2", "C3", "C4"]
    tiles = json.loads((tmp_path / "job" / "tiles.json").read_text())
    assert {i for t in tiles for i in t["ids"]} == set(prep.ids)
    page = pymupdf.open(pdf)[0]
    for t in tiles:
        x0, y0, x1, y1 = (v * 72 / 25.4 for v in t["box_mm"])
        src = page.get_pixmap(dpi=150, clip=pymupdf.Rect(x0, y0, x1, y1))
        left = pymupdf.Pixmap(str(tmp_path / "job" / t["left"]))
        assert (left.width, left.height) == (src.width, src.height)
        assert left.samples == src.samples                     # pixel for pixel
        right = pymupdf.Pixmap(str(tmp_path / "job" / t["right"]))
        assert (right.width, right.height) == (src.width, src.height)
        if t["ids"]:
            assert right.samples != src.samples


def test_the_right_image_names_every_candidate_in_its_tile(tmp_path):
    prepared(tmp_path, BOX)
    marked = pymupdf.open(tmp_path / "job" / "marked.pdf")[0]
    tiles = json.loads((tmp_path / "job" / "tiles.json").read_text())
    for t in tiles:
        x0, y0, x1, y1 = (v * 72 / 25.4 for v in t["box_mm"])
        words = marked.get_text(clip=pymupdf.Rect(x0, y0, x1, y1)).split()
        for cid in t["ids"]:
            assert cid[1:] in words, (t["id"], cid)


def test_the_candidate_list_holds_what_the_checks_need(tmp_path):
    _, prep = prepared(tmp_path, BOX)
    cands = json.loads((tmp_path / "job" / "candidates.json").read_text())
    assert [c["id"] for c in cands] == prep.ids
    assert all({"thickness", "finders", "poly"} <= set(c) for c in cands)


def test_a_fake_expert_saying_outside_for_every_wall_closes_the_storey(tmp_path):
    from bim.reader.expert import apply_answers
    pdf, prep = prepared(tmp_path, BOX)
    r = apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker={"labels": {}, "missed_here": []})
    assert r.problems == [] and r.closed and r.accepted == 4
    assert r.questions == []


def test_a_refused_answer_measures_nothing(tmp_path):
    from bim.reader.expert import apply_answers
    pdf, prep = prepared(tmp_path, BOX)
    bad = all_outside(prep)
    bad["labels"]["C9"] = "outside wall"
    r = apply_answers(pdf, "00", tmp_path / "job", bad, checker={"labels": {}, "missed_here": []})
    assert r.problems and r.accepted == 0 and not r.closed


def test_a_wall_labelled_inside_leaves_the_storey_open_and_says_why(tmp_path):
    from bim.reader.expert import apply_answers
    pdf, prep = prepared(tmp_path, BOX)
    a = all_outside(prep)
    a["labels"]["C2"] = "inside wall"
    r = apply_answers(pdf, "00", tmp_path / "job", a, checker={"labels": {}, "missed_here": []})
    # its neighbours end at the given outline's corners: 3 walls accepted, the storey open
    assert not r.closed and r.accepted == 3
    assert r.ask_again and r.ask_again["rule"] == "walls-close"


def test_a_disagreement_code_can_settle_is_settled_without_a_question(tmp_path):
    from bim.reader.expert import apply_answers
    pdf, prep = prepared(tmp_path, L)
    assert "C5" in prep.check_ids                       # every fifth id is checked
    chk = {"labels": {c: "outside wall" for c in prep.check_ids}, "missed_here": []}
    chk["labels"]["C5"] = "inside wall"
    r = apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker=chk)
    assert r.disagree == ["C5"] and r.settled_by_code == ["C5"]     # only "outside" lets the storey close
    assert r.closed and r.accepted == 6 and r.questions == [] and r.ask_expert is None


def test_a_disagreement_code_cannot_settle_goes_back_to_the_expert_then_becomes_a_question(tmp_path):
    from bim.reader.expert import apply_answers
    from bim.reader.labels import DISAGREE
    pdf, prep = prepared(tmp_path, L)
    a = all_outside(prep)
    a["labels"]["C2"] = "inside wall"                   # a wall missing: no label of C5 closes the storey
    chk = {"labels": {c: a["labels"][c] for c in prep.check_ids}, "missed_here": []}
    chk["labels"]["C5"] = "inside wall"
    r = apply_answers(pdf, "00", tmp_path / "job", a, checker=chk, final_round=False)
    assert r.settled_by_code == [] and r.questions == []
    assert r.ask_expert["ids"] == ["C5"] and r.ask_expert["checker"] == {"C5": "inside wall"}
    r3 = apply_answers(pdf, "00", tmp_path / "job", a, checker=chk, final_round=True)
    assert (DISAGREE, ("C5",)) in r3.questions and "C5" not in r3.outside


def test_missed_here_is_a_question_never_a_wall(tmp_path):
    from bim.reader.expert import apply_answers
    from bim.reader.labels import MISSED
    pdf, prep = prepared(tmp_path, BOX)
    a = all_outside(prep)
    tiles = json.loads((tmp_path / "job" / "tiles.json").read_text())
    a["missed_here"] = [tiles[0]["id"]]
    r = apply_answers(pdf, "00", tmp_path / "job", a, checker={"labels": {}, "missed_here": []})
    assert (MISSED, (tiles[0]["id"],)) in r.questions and r.accepted == 4


def test_two_closing_combinations_settle_nothing_and_become_a_question(tmp_path, monkeypatch):
    import bim.reader.expert as ex
    from bim.reader.labels import DISAGREE
    pdf, prep = prepared(tmp_path, L)
    real = ex._measure
    monkeypatch.setattr(ex, "_measure", lambda vec, storey, outside, trace, model=None:
                        (len(outside), True, None) if trace.run == "try" else real(vec, storey, outside, trace, model))
    chk = {"labels": {c: "outside wall" for c in prep.check_ids}, "missed_here": []}
    chk["labels"]["C5"] = "inside wall"                 # both labels of C5 "close": code must not pick one
    r = ex.apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker=chk, final_round=True)
    assert r.settled_by_code == [] and (DISAGREE, ("C5",)) in r.questions and "C5" not in r.outside


def test_more_than_four_disagreements_are_not_tried_by_code(tmp_path, monkeypatch):
    import bim.reader.expert as ex
    pdf, prep = prepared(tmp_path, L)
    monkeypatch.setattr(ex, "check_ids_for", lambda out, answer: (list(prep.ids), []))
    tries = []
    real = ex._measure
    def spy(vec, storey, outside, trace, model=None):
        if trace.run == "try":
            tries.append(outside)
        return real(vec, storey, outside, trace, model)
    monkeypatch.setattr(ex, "_measure", spy)
    chk = {"labels": {c: "inside wall" for c in prep.ids}, "missed_here": []}
    assert len(prep.ids) > ex.SETTLE_MAX
    r = ex.apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker=chk, final_round=False)
    assert tries == [] and r.settled_by_code == [] and sorted(r.ask_expert["ids"]) == sorted(prep.ids)


def test_a_checker_label_no_longer_needed_after_the_expert_changes_is_ignored_not_refused(tmp_path, monkeypatch):
    import bim.reader.expert as ex
    pdf, prep = prepared(tmp_path, L)
    chk = {"labels": {"C1": "outside wall", "C5": "outside wall"}, "missed_here": []}   # C1 was doubtful in round 1
    monkeypatch.setattr(ex, "check_ids_for", lambda out, answer: (["C5"], []))       # round 3: no longer doubtful
    r = ex.apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker=chk)
    assert r.problems == [] and r.closed
    r = ex.apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker=json.dumps(chk))   # as the tool reads it
    assert r.problems == [] and r.closed


def test_a_checker_label_for_an_id_the_job_does_not_have_is_still_refused(tmp_path):
    from bim.reader.expert import apply_answers
    pdf, prep = prepared(tmp_path, L)
    chk = {"labels": {c: "outside wall" for c in prep.check_ids}, "missed_here": []}
    chk["labels"]["C99"] = "outside wall"
    r = apply_answers(pdf, "00", tmp_path / "job", all_outside(prep), checker=chk)
    assert any("C99" in p for p in r.problems) and r.accepted == 0
