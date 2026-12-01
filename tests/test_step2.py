"""W1.14: step 2 helpers and the review-takeoff skill. From the made-up example v1, scripted builder answers make a
v2 that passes check_folder, with the expected changes."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from takeoff.review import BASES, CHANGE_FIELDS, check_folder, compare_versions, effective_line, load, validate
from takeoff.step2 import (Step2Error, add_line, answer, apply, change_line, next_version, open_questions,
                           review_order, weakest)
from takeoff.views import to_markdown

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "rear-extension"
SKILL_DIR = ROOT / "plugin" / "skills" / "review-takeoff"
WHY_Q1 = "Answer to Q1: the engineer's size and bearing."
WHY_CLAY = "Clay ground on this street: building control usually asks for 1.2 m deep."

# The builder's answers that turn the example's v1 into its hand-made v2.
EXAMPLE_ANSWERS = [
    {"do": "note", "section": "preliminaries", "text": "Access through the side passage only: allow for barrow runs."},
    {"do": "add_line", "section": "preliminaries", "description": "Skip hire, 8 yard", "quantity": 3, "unit": "nr",
     "how_measured": "Builder's usual for an extension this size"},
    {"do": "change", "ref": "2.2", "field": "description", "now": "Steel beam 203 x 133 UB over new opening",
     "why": WHY_Q1},
    {"do": "change", "ref": "2.2", "field": "quantity", "now": 3.3, "why": WHY_Q1},
    {"do": "change", "ref": "2.2", "field": "how_measured",
     "now": "Opening 3.00 m plus 150 mm bearing each end (engineer)", "why": WHY_Q1},
    {"do": "change", "ref": "3.1", "field": "description",
     "now": "Excavate strip foundation trench, 600 mm wide x 1200 mm deep, cart away", "why": WHY_CLAY},
    {"do": "change", "ref": "3.1", "field": "quantity", "now": 8.35, "why": WHY_CLAY},
    {"do": "change", "ref": "3.1", "field": "how_measured", "now": "11.60 x 0.60 x 1.20 = 8.352; depth from the builder",
     "why": WHY_CLAY},
    {"do": "change", "ref": "3.1", "field": "basis", "now": "builder", "why": "Depth from the builder, not the drawing."},
    {"do": "remove", "ref": "15.1", "why": "The extension is well clear of the boundary."},
    {"do": "answer", "question": "Q1", "text": "Engineer gives 203 x 133 UB, 150 mm bearing each end."},
    {"do": "answer", "question": "Q3", "text": "Falls to the rear; D3 is right. The architect will revise D2."},
]


@pytest.fixture
def v1():
    return load(EX / "review.v1.json")


def _line(doc, ref):
    return next(ln for s in doc["sections"] for ln in s["lines"] if ln["ref"] == ref)


def test_scripted_answers_rebuild_the_example_v2(v1):
    v2 = next_version(v1, "2026-12-02")
    assert apply(v2, EXAMPLE_ANSWERS) == []
    assert v2 == load(EX / "review.v2.json")
    assert v1 == load(EX / "review.v1.json"), "v1 must not change"


def test_scripted_answers_pass_check_folder(v1, tmp_path):
    shutil.copy(EX / "review.v1.json", tmp_path)
    v2 = next_version(v1, "2026-12-02")
    assert apply(v2, EXAMPLE_ANSWERS) == []
    (tmp_path / "review.v2.json").write_text(json.dumps(v2))
    assert check_folder(tmp_path) == []
    line = effective_line(_line(v2, "2.2"))
    assert (line["quantity"], line["source"]["basis"]) == (3.3, "builder")
    assert effective_line(_line(v2, "15.1"))["removed"] is True
    assert [q["id"] for q in open_questions(v2)] == ["Q2", "Q4", "Q5", "Q6"]


def test_a_quantity_from_the_builder_has_basis_builder(v1):
    v2 = next_version(v1, "2026-12-02")
    assert apply(v2, [{"do": "change", "ref": "5.1", "field": "quantity", "now": 30, "why": "I measured it."}]) == []
    [q, b] = _line(v2, "5.1")["changes"]
    assert (q["field"], q["was"], q["now"]) == ("quantity", 25.02, 30)
    assert (b["field"], b["was"], b["now"], b["why"]) == ("basis", "dimensioned", "builder", "I measured it.")
    assert validate(v2) == [] and compare_versions(v1, v2) == []


def test_v3_builds_on_v2_was_is_the_value_as_it_stands(v1):
    v2 = next_version(v1, "2026-12-02")
    apply(v2, EXAMPLE_ANSWERS)
    v3 = next_version(v2, "2026-12-03")
    assert apply(v3, [{"do": "change", "ref": "3.1", "field": "quantity", "now": 9.0, "why": "Deeper again."},
                      {"do": "answer", "question": "Q2", "text": "Soakaway."},
                      {"do": "add_line", "section": "preliminaries", "description": "Skip, extra", "quantity": 1,
                       "unit": "nr", "how_measured": "Builder"}]) == []
    last = _line(v3, "3.1")["changes"][-1]
    assert (last["version"], last["was"], last["now"]) == (3, 8.35, 9.0)
    assert _line(v3, "3.1")["changes"][-2]["field"] == "basis"      # v2's; already builder, so no new one
    assert _line(v3, "1.3")["added_in_version"] == 3
    assert compare_versions(v2, v3) == []


@pytest.mark.parametrize("action,text", [
    ({"do": "change", "ref": "9.9", "field": "quantity", "now": 1, "why": "x"}, "no line 9.9"),
    ({"do": "change", "ref": "5.1", "field": "rate", "now": 1, "why": "x"}, "field must be"),
    ({"do": "change", "ref": "5.1", "field": "quantity", "now": 1, "why": " "}, "why must"),
    ({"do": "change", "ref": "5.1", "field": "unit", "now": "m2", "why": "x"}, "already"),
    ({"do": "answer", "question": "Q99", "text": "x"}, "no question Q99"),
    ({"do": "add_line", "section": "loft", "description": "x", "quantity": 1, "unit": "nr", "how_measured": "x"},
     "no section"),
    ({"do": "add_line", "section": "fittings", "description": "x", "quantity": 1, "unit": "nr",
      "how_measured": "x"}, "not applicable"),
    ({"do": "ask", "section": "roof", "text": "x", "line_ref": "3.1"}, "not in section"),
    ({"do": "ask", "section": "loft", "text": "x"}, "no section"),
    ({"do": "add_line", "section": "roof", "description": "x", "quantity": 1, "unit": "nr", "how_measured": "x",
      "page": 1}, "page needs its drawing"),
    ({"do": "answer", "question": "Q1"}, "text is missing"),
    ({"do": "price", "ref": "5.1"}, "do must be one of"),
])
def test_bad_actions_are_reported_plainly(v1, action, text):
    v2 = next_version(v1, "2026-12-02")
    problems = apply(v2, [action])
    assert len(problems) == 1 and text in problems[0], problems


def test_ask_adds_the_next_open_question(v1):
    v2 = next_version(v1, "2026-12-02")
    assert apply(v2, [{"do": "ask", "section": "roof", "text": "Which tiles?"},
                      {"do": "ask", "section": "roof", "text": "Fascia colour?", "line_ref": "7.1"}]) == []
    q7, q8 = v2["questions"][-2:]
    assert q7 == {"id": "Q7", "section": "roof", "text": "Which tiles?", "asked_in_version": 2, "answers": []}
    assert (q8["id"], q8["line_ref"], q8["asked_in_version"], q8["answers"]) == ("Q8", "7.1", 2, [])
    assert [q["id"] for q in open_questions(v2)][-2:] == ["Q7", "Q8"]
    assert validate(v2) == [] and compare_versions(v1, v2) == []


def test_ask_with_a_line_in_another_section_or_an_unknown_section(v1):
    v2 = next_version(v1, "2026-12-02")
    problems = apply(v2, [{"do": "ask", "section": "roof", "text": "x", "line_ref": "3.1"},
                          {"do": "ask", "section": "loft", "text": "x"}])
    assert len(problems) == 2
    assert "line 3.1 is not in section roof" in problems[0] and "no section 'loft'" in problems[1]


def test_add_line_with_drawing_and_page(v1):
    v2 = next_version(v1, "2026-12-02")
    line = add_line(v2, "roof", "Lead flashing", 4.2, "m", "Scaled from D3", drawing="D3", page=1)
    assert (line["source"]["drawing"], line["source"]["page"]) == ("D3", 1)
    assert validate(v2) == [] and compare_versions(v1, v2) == []


def test_add_line_page_without_drawing_is_refused(v1):
    v2 = next_version(v1, "2026-12-02")
    before = len(next(s for s in v2["sections"] if s["id"] == "roof")["lines"])
    with pytest.raises(Step2Error, match="page needs its drawing"):
        add_line(v2, "roof", "Lead flashing", 4.2, "m", "Scaled", page=1)
    assert len(next(s for s in v2["sections"] if s["id"] == "roof")["lines"]) == before


def test_a_bad_value_is_caught_by_the_check(v1):
    v2 = next_version(v1, "2026-12-02")
    assert apply(v2, [{"do": "change", "ref": "5.1", "field": "unit", "now": "sq m", "why": "x"}]) == []
    assert any("unit must be one of" in p for p in validate(v2))


def test_review_order_weakest_first(v1):
    order = review_order(v1)
    levels = [level for _, level in order]
    assert levels == sorted(levels, key=["missing", "partial", "good"].index)
    assert all(s["status"] == "applies" for s in v1["sections"] if s["id"] in dict(order))
    assert weakest(next(s for s in v1["sections"] if s["id"] == "fittings")) is None


def test_helpers_never_touch_earlier_values(v1):
    v2 = next_version(v1, "2026-12-02")
    change_line(v2, "5.1", "quantity", 1, "x")
    answer(v2, "Q2", "y")
    add_line(v2, "roof", "z", 1, "nr", "w")
    assert compare_versions(v1, v2) == []
    with pytest.raises(Step2Error):
        answer(v2, "Q2", "  ")


# ---------------------------------------------------------------- the skill and its script

def _run(*args, cwd):
    return subprocess.run([sys.executable, "-I", "-S", str(SKILL_DIR / "save_answers.py"), *args],
                          capture_output=True, text=True, cwd=cwd)


def test_script_status(tmp_path):
    shutil.copy(EX / "review.v1.json", tmp_path)
    out = _run(str(tmp_path), cwd=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.startswith("ok. ") and "6 open questions of 6" in out.stdout
    assert "Review order" in out.stdout


def test_script_saves_v2_and_views(tmp_path):
    shutil.copy(EX / "review.v1.json", tmp_path)
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps(EXAMPLE_ANSWERS))
    out = _run(str(tmp_path), str(answers), "--date", "2026-12-02", cwd=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert load(tmp_path / "review.v2.json") == load(EX / "review.v2.json")
    assert (tmp_path / "review.md").read_text() == (EX / "review.md").read_text()
    assert (tmp_path / "review.csv").read_text() == (EX / "review.csv").read_text()
    assert load(tmp_path / "review.v1.json") == load(EX / "review.v1.json")


def test_script_saves_nothing_when_an_action_or_the_check_fails(tmp_path):
    shutil.copy(EX / "review.v1.json", tmp_path)
    answers = tmp_path / "answers.json"
    for bad, text in [([{"do": "answer", "question": "Q99", "text": "x"}], "no question Q99"),
                      ([{"do": "change", "ref": "5.1", "field": "unit", "now": "sq m", "why": "x"}], "unit must be")]:
        answers.write_text(json.dumps(bad))
        out = _run(str(tmp_path), str(answers), "--date", "2026-12-02", cwd=tmp_path)
        assert out.returncode == 1 and text in out.stdout, out.stdout
        assert not (tmp_path / "review.v2.json").exists() and not (tmp_path / "review.md").exists()


def test_skill_front_matter_and_size():
    text = (SKILL_DIR / "SKILL.md").read_text()
    front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert front and re.search(r"^name: review-takeoff$", front.group(1), re.M)
    assert re.search(r"^description: \S.{40,}$", front.group(1), re.M)
    assert len(text.splitlines()) <= 110 and len(text) <= 7000
    for words in ("never price", "never overwrite", "one at a time", "`builder`", "save_answers.py"):
        assert words in text.lower() or words in text, words


def test_skill_names_only_real_fields_and_actions():
    text = (SKILL_DIR / "SKILL.md").read_text()
    for field in re.findall(r'"field": "(\w+)"', text):
        assert field in CHANGE_FIELDS
    from takeoff.step2 import ACTIONS
    assert set(re.findall(r'"do": "(\w+)"', text)) == set(ACTIONS)
    assert "builder" in BASES


def test_markdown_shows_the_builder_changes(v1):
    v2 = next_version(v1, "2026-12-02")
    apply(v2, EXAMPLE_ANSWERS)
    md = to_markdown(v2)
    assert "quantity was 3.4, now 3.3" in md and "Answer (v2)" in md
