"""W1.42, P164: the review file from a house-route draft (extract/review_file.py; review-file.md, "From a house-route
draft"). Tech golden L3 and L3B replay drafts (no model, no firm data) -> review.v1.json -> the review file's check."""
import copy
import json
from pathlib import Path

import pytest

from extract import review_file as RF
from extract.keyset import DICTIONARY
from takeoff import files as F
from takeoff import views as V
from takeoff.review import validate

pytestmark = [pytest.mark.techgolden]
DIC = json.loads(DICTIONARY.read_text(encoding="utf-8"))
NRM_MAP = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "nrm1-map.v1.json"
CASES = [("T-L3", "run-1"), ("T-L3", "run-2"), ("T-L3B", "run-1"), ("T-L3B", "run-2")]


@pytest.fixture(autouse=True)
def _model_restored(monkeypatch):
    """The replay patches the model call in extract.llm and extract.draft; put the real ones back after each test."""
    from extract import draft, llm
    for mod, name in ((llm, "claude_call"), (llm, "claude_model"), (draft, "claude_call")):
        monkeypatch.setattr(mod, name, getattr(mod, name))


def replayed(tmp_path, job, run):
    from tests.tech_golden.l3 import run as R
    case = R.CASES[job]
    r = R.replay(case.fixtures / run, tmp_path, case)
    assert r["codes"]["draft"] == 0
    out = tmp_path / "out"
    draft = json.loads(Path(r["draft"]).read_text(encoding="utf-8"))
    pages = json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]
    house = json.loads(Path(r["house"]).read_text(encoding="utf-8"))
    return out, draft, pages, RF.read_cards(out / "transcripts"), house


def made(tmp_path, job, run):
    out, draft, pages, cards, house = replayed(tmp_path, job, run)
    review, rep = RF.translate(draft, pages, cards, house, DIC, job, "2026-12-14")
    return draft, review, rep


def all_lines(review):
    return [ln for s in review["sections"] for ln in s["lines"]]


@pytest.mark.parametrize("job,run", CASES)
def test_replay_draft_becomes_a_review_file_that_passes_its_check(tmp_path, job, run):
    out, *_ = replayed(tmp_path, job, run)
    assert RF.main([str(out), "--job", job, "--date", "2026-12-14"]) == 0
    folder = out / "review"
    assert F.check_folder(folder) == []
    doc = json.loads((folder / "review.v1.json").read_text(encoding="utf-8"))
    assert validate(doc) == [] and doc["version"] == 1 and doc["made_by"] == "step1"
    assert V.to_markdown(doc) and V.to_xlsx(doc)[:2] == b"PK"
    assert RF.main([str(out), "--job", job]) == 2, "a review file is never overwritten"


@pytest.mark.parametrize("job,run", CASES)
def test_every_quantity_keeps_its_source(tmp_path, job, run):
    draft, review, rep = made(tmp_path, job, run)
    drawings = {d["id"]: d for d in review["header"]["drawings"]}
    measured = [ln for ln in draft["lines"] if not ln.get("total") and ln.get("quantity") is not None]
    lines = all_lines(review)
    assert len(lines) == len(measured) == rep["lines"]
    by_line = {ln["source"]["how_measured"].rsplit("Draft line ", 1)[1].split(",")[0]: ln for ln in lines}
    for d in measured:
        r = by_line[d["line_id"]]
        assert r["quantity"] == d["quantity"] and r["unit"] == d["unit"]
        assert r["nrm1_code"] == d["section"].split(" ")[0]
        assert r["source"]["drawing"] in drawings and r["source"]["page"] <= drawings[r["source"]["drawing"]]["pages"]
        for s in d["sources"]:
            assert s["id"] in r["source"]["how_measured"]
            assert all(str(x) in r["source"]["how_measured"] for x in s["refs"])
        cited = {x.split(":")[0].split("/")[0] for s in d["sources"] for x in s["refs"] if x.startswith("P")}
        main = next(p for p in drawings.values() if p["id"] == r["source"]["drawing"])
        assert main["file"] and len(main["sha256"]) == 64
        assert cited, "every L3 quantity cites a printed page"


@pytest.mark.parametrize("job,run", CASES)
def test_every_question_is_kept(tmp_path, job, run):
    draft, review, rep = made(tmp_path, job, run)
    texts = {q["text"] for q in review["questions"]}
    for q in draft["questions"]:
        assert q["q"].strip() in texts
    for ln in draft["lines"]:
        for t in ln.get("questions") or []:
            assert t.strip() in texts
    on_line = {q["line_ref"] for q in review["questions"] if "line_ref" in q}
    assert on_line, "line questions sit on their lines"


@pytest.mark.parametrize("job,run", CASES)
def test_a_guess_stays_marked(tmp_path, job, run):
    draft, review, rep = made(tmp_path, job, run)
    flagged = [ln for ln in draft["lines"] if "assumed" in (ln.get("flags") or []) and ln.get("quantity") is not None]
    assert flagged or (job, run) == ("T-L3", "run-2"), "the drafts have assumed lines (T-L3 run-2 has none)"
    asked = {q.get("line_ref") for q in review["questions"]}
    for d in flagged:
        r = next(x for x in all_lines(review) if f"Draft line {d['line_id']}," in x["source"]["how_measured"])
        assert r["source"]["basis"] == "assumed" and r["ref"] in asked
        assert "[assumed:" in r["description"]
        for a in d.get("assumptions") or []:
            assert f"Assumed {a['id']}" in r["source"]["how_measured"]


@pytest.mark.parametrize("run", ["run-1", "run-2"])
def test_l3b_fence_on_the_sketch_is_questions_never_a_line(tmp_path, run):
    draft, review, rep = made(tmp_path, "T-L3B", run)
    nq = [ln for ln in draft["lines"] if ln.get("quantity") is None and not ln.get("total")]
    assert {ln["node"].split(".")[0] for ln in nq} == {"fence"} and rep["no_quantity_as_question"] == len(nq)
    ext = next(s for s in review["sections"] if s["id"] == "external_works")
    assert not any("fence" in ln["description"].lower() for ln in ext["lines"])
    texts = [q["text"] for q in review["questions"] if q["section"] == "external_works"]
    for ln in nq:
        assert any(t.startswith("No quantity for: " + ln["description"]) for t in texts)
    sketch = [d for d in review["header"]["drawings"] if d["title"] == "Landscape sketch"]
    assert sketch and sketch[0]["scale_check"]["status"] in ("no_scale", "do_not_scale")


def test_every_dictionary_group_has_a_section_that_agrees_with_the_plugin_map():
    for g in DIC["groups"]:
        assert RF.section_of(g["nrm"]) in RF.SECTION_IDS
        for e in g["elements"]:
            assert RF.section_of(e["nrm"]) in RF.SECTION_IDS
    nrm_map = json.loads(NRM_MAP.read_text(encoding="utf-8"))["sections"]
    for sec, v in nrm_map.items():
        for e in v["elements"]:
            if sec == "insulation":
                assert RF.section_of(e["code"], layer="insulation") == "insulation"
            else:
                assert RF.section_of(e["code"]) == sec, e["code"]
    assert RF.section_of("1.1.3", node="low_floor.insulation") == "insulation"
    assert RF.section_of("1.1.3", layer="whole", node="low_floor.concrete_slab_m2") == "ground_floor"


def test_an_unknown_code_raises():
    with pytest.raises(RF.TranslationError):
        RF.section_of("6.1.1")


# ---- small drafts: the rules one at a time

PAGES = [{"ref": "P001", "file": "a.pdf", "page": 1, "sha256": "a" * 64, "drawing": True},
         {"ref": "P002", "file": "a.pdf", "page": 2, "sha256": "a" * 64, "drawing": True}]
CARDS = {"P001": {"drawing_number": "001", "title": "Plan", "revision": "A", "scale": "1:100", "do_not_scale": False},
         "P002": {"drawing_number": "002", "title": "Sketch", "revision": "-", "scale": None, "do_not_scale": True}}


def line(**kw):
    base = {"section": "2.5.1 external walls", "node": "ext_wall.brick", "entry": "e1", "line_id": "k:e1/B1/whole",
            "unit": "m2", "quantity": 10.0, "flags": [], "questions": [], "type_status": "confirmed",
            "key": {"building": "B1", "layer": "whole"}, "description": "Brick wall",
            "sources": [{"id": "e1.q1", "refs": ["P001:d1"], "basis": "girth x height"}]}
    return base | kw


def draft_of(*lines, ok=True, questions=()):
    return {"v13": True, "key_check": {"ok": ok}, "lines": list(lines), "questions": list(questions), "problems": []}


def run(d, house=None):
    return RF.translate(d, PAGES, CARDS, house, DIC, "T-1", "2026-12-14")


def test_a_failed_key_check_is_refused():
    with pytest.raises(RF.TranslationError):
        run(draft_of(line(), ok=False))


def test_kg_becomes_t_and_an_off_list_unit_is_refused():
    review, _ = run(draft_of(line(unit="kg", quantity=1500, section="2.1.1 steel frames", node="frame.steel")))
    ln = all_lines(review)[0]
    assert (ln["quantity"], ln["unit"]) == (1.5, "t") and "1500 kg" in ln["source"]["how_measured"]
    with pytest.raises(RF.TranslationError):
        run(draft_of(line(unit="week", quantity=4)))


def test_scaled_lines_ask_and_scaling_a_not_to_scale_sheet_is_a_guess():
    review, rep = run(draft_of(line(sources=[{"id": "e1.q1", "refs": ["WR-P001"], "basis": "wall runs"}])))
    ln = all_lines(review)[0]
    assert ln["source"]["basis"] == "scaled" and rep["scaled"] == 1
    assert any(q.get("line_ref") == ln["ref"] and "not checked" in q["text"] for q in review["questions"])
    review, _ = run(draft_of(line(sources=[{"id": "e1.q1", "refs": ["OL-P002"], "basis": "outline"}])))
    ln = all_lines(review)[0]
    assert ln["source"]["basis"] == "assumed"
    assert any(q.get("line_ref") == ln["ref"] and "do not scale" in q["text"] for q in review["questions"])


def test_no_page_cited_is_a_question_keeping_the_quantity_and_a_frame_figure_finds_its_page():
    review, rep = run(draft_of(line(sources=[{"id": "e1.q1", "refs": ["FR1"], "basis": "frame girth"}])))
    assert all_lines(review) == [] and rep["no_page_as_question"] == 1
    q = next(q for q in review["questions"] if q["section"] == "external_walls")
    assert q["text"].startswith("Measured 10 m2 for: Brick wall") and "e1.q1: frame girth [FR1]" in q["text"]
    review, _ = run(draft_of(line(sources=[{"id": "e1.q1", "refs": ["FR1"], "basis": "frame girth"}])),
                    house={"frame": [{"id": "FR1", "refs": ["P001:d3"]}]})
    ln = all_lines(review)[0]
    assert ln["source"]["basis"] == "dimensioned" and ln["source"]["drawing"] == "D1"


def test_total_rows_are_left_out_and_questions_find_their_section():
    total = line(line_id="t:e1", total=True, quantity=None, total_value=10.0, sources=None)
    qs = [{"entry": "e1", "kind": "facing", "q": "Which facing?", "by": "code"},
          {"node": "rwg", "line_id": None, "q": "Gutters?", "by": "writer"},
          {"entry": None, "kind": "frame", "q": "Floor level?", "by": "frame"}]
    review, rep = run(draft_of(total, line(), questions=qs))
    assert rep["totals_left_out"] == 1 and len(all_lines(review)) == 1
    where = {q["text"]: (q["section"], q.get("line_ref")) for q in review["questions"]}
    assert where["Which facing?"] == ("external_walls", "5.1")
    assert where["Gutters?"][0] == "roof" and where["Floor level?"] == ("provisional_exclusions", None)


def test_the_translator_does_not_change_the_draft():
    d = draft_of(line(flags=["assumed"], assumptions=[{"id": "a1", "what": "height", "value": 2.4, "why": "usual"}]))
    before = copy.deepcopy(d)
    review, _ = run(d)
    assert d == before and all_lines(review)[0]["source"]["basis"] == "assumed"
