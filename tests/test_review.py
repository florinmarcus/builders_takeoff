"""Review file v0 (W1.7): schema, rules, version check, views. The example is a made-up job."""
import copy
import csv
import io
import json
import shutil
from pathlib import Path

import pytest

from takeoff.__main__ import main
from takeoff.review import (SECTION_IDS, ReviewError, check_folder, compare_versions, effective_line, latest,
                            load, validate)
from takeoff.views import CSV_COLUMNS, to_csv, to_markdown

EX = Path(__file__).resolve().parents[1] / "examples" / "rear-extension"


@pytest.fixture
def v1():
    return load(EX / "review.v1.json")


@pytest.fixture
def v2():
    return load(EX / "review.v2.json")


def line(doc, ref):
    return next(ln for s in doc["sections"] for ln in s["lines"] if ln["ref"] == ref)


def section(doc, sid):
    return next(s for s in doc["sections"] if s["id"] == sid)


def has(problems, text):
    return any(text in p for p in problems), problems


# ---------------------------------------------------------------- the example

def test_example_is_valid(v1, v2):
    assert validate(v1) == []
    assert validate(v2) == []
    assert compare_versions(v1, v2) == []
    assert check_folder(EX) == []
    assert latest(EX)["version"] == 2


def test_example_has_15_sections_in_build_order(v1):
    assert [s["id"] for s in v1["sections"]] == SECTION_IDS
    assert len(SECTION_IDS) == 15


def test_committed_views_are_up_to_date(v2):
    assert (EX / "review.md").read_text() == to_markdown(v2)
    assert (EX / "review.csv").read_text() == to_csv(v2)


# ---------------------------------------------------------------- one file: schema and rules

def test_schema_errors_are_reported(v1):
    bad = copy.deepcopy(v1)
    line(bad, "5.1")["unit"] = "sq m"
    del line(bad, "4.1")["source"]["how_measured"]
    probs = validate(bad)
    assert has(probs, "sq m")
    assert has(probs, "how_measured")


def test_sections_fixed_order(v1):
    bad = copy.deepcopy(v1)
    bad["sections"][0], bad["sections"][1] = bad["sections"][1], bad["sections"][0]
    assert has(validate(bad), "build order")


def test_not_applicable_needs_reason_and_no_lines(v1):
    bad = copy.deepcopy(v1)
    del section(bad, "fittings")["reason"]
    assert has(validate(bad), "reason")
    bad = copy.deepcopy(v1)
    s = section(bad, "fittings")
    s["lines"].append(copy.deepcopy(line(v1, "8.1")) | {"ref": "13.1"})
    assert validate(bad)


def test_applies_needs_all_four_confidence_dimensions(v1):
    bad = copy.deepcopy(v1)
    del section(bad, "roof")["confidence"]["consistency"]
    assert has(validate(bad), "consistency")
    bad = copy.deepcopy(v1)
    section(bad, "roof")["confidence"]["drawings"]["level"] = "73%"
    assert has(validate(bad), "73%")


def test_empty_applying_section_needs_a_question(v1):
    bad = copy.deepcopy(v1)
    bad["questions"] = [q for q in bad["questions"] if q["section"] != "external_works"]
    assert has(validate(bad), "no lines")


def test_line_needs_header_drawing_and_page(v1):
    bad = copy.deepcopy(v1)
    line(bad, "5.1")["source"]["drawing"] = "D9"
    assert has(validate(bad), "drawing from the header")
    bad = copy.deepcopy(v1)
    del line(bad, "5.1")["source"]["page"]
    assert has(validate(bad), "page")


def test_provisional_needs_no_drawing(v1):
    assert "drawing" not in line(v1, "15.1")["source"]
    assert validate(v1) == []


def test_guess_needs_a_question(v1):
    bad = copy.deepcopy(v1)
    bad["questions"] = [q for q in bad["questions"] if q.get("line_ref") != "10.2"]
    assert has(validate(bad), "line 10.2: a guess")


def test_scaled_from_unchecked_drawing_needs_a_question(v1):
    bad = copy.deepcopy(v1)
    line(bad, "7.3")["source"]["basis"] = "scaled"          # D3: scale not checked
    assert has(validate(bad), "scale is not checked")
    ok = copy.deepcopy(v1)
    line(ok, "5.1")["source"]["basis"] = "scaled"           # D1: scale checked
    assert validate(ok) == []


def test_source_tracing_page_within_pages(v1):
    """ADR 0005 section 5: a line's page must be a page of its drawing."""
    ok = copy.deepcopy(v1)
    ok["header"]["drawings"][0]["pages"] = 3
    line(ok, "5.1")["source"]["page"] = 3
    assert validate(ok) == []
    line(ok, "5.1")["source"]["page"] = 4
    assert has(validate(ok), "line 5.1: page 4 is not in D1, which has 3 page(s)")


@pytest.mark.parametrize("status", ["no_scale", "do_not_scale"])
def test_never_scaled_from_a_no_scale_drawing(v1, status):
    """A drawing marked no scale or do not scale: scaled is an error even with a question; assumed is the way."""
    bad = copy.deepcopy(v1)
    bad["header"]["drawings"][0]["scale_check"]["status"] = status
    line(bad, "5.1")["source"]["basis"] = "scaled"
    bad["questions"].append({"id": "Q99", "section": "external_walls", "line_ref": "5.1", "text": "Scale?",
                             "asked_in_version": 1, "answers": []})
    assert has(validate(bad), "use basis assumed with a question")
    line(bad, "5.1")["source"]["basis"] = "assumed"
    assert validate(bad) == []


def test_a_line_can_cite_more_than_one_drawing(v1):
    """W1.19: 'also' names other drawings a line's figures come from, each checked like the main one."""
    assert line(v1, "5.1")["source"]["also"] == [{"drawing": "D2", "page": 1}]
    assert validate(v1) == []
    bad = copy.deepcopy(v1)
    line(bad, "5.1")["source"]["also"].append({"drawing": "D9", "page": 1})
    assert has(validate(bad), "line 5.1: also source 2: drawing D9 is not in the header")
    bad = copy.deepcopy(v1)
    line(bad, "5.1")["source"]["also"][0]["page"] = 2
    assert has(validate(bad), "line 5.1: also source 1: page 2 is not in D2, which has 1 page(s)")


def test_also_needs_a_main_drawing(v1):
    bad = copy.deepcopy(v1)
    line(bad, "15.1")["source"]["also"] = [{"drawing": "D1", "page": 1}]       # a provisional sum, no drawing
    assert has(validate(bad), "also sources need a main drawing")


def test_old_files_without_also_stay_valid(v1):
    old = copy.deepcopy(v1)
    for sec in old["sections"]:
        for ln in sec["lines"]:
            ln["source"].pop("also", None)
    assert validate(old) == []


def test_views_show_every_cited_drawing(v1):
    md, out = to_markdown(v1), to_csv(v1)
    assert "EX-101 rev B, p1; EX-201 rev B, p1" in md and "EX-101 rev B, p1; EX-201 rev B, p1" in out


def test_drawings_carry_file_hash_and_pages(v1):
    for d in v1["header"]["drawings"]:
        assert d["file"] and len(d["sha256"]) == 64 and d["pages"] >= 1


def test_refs_unique_and_in_their_section(v1):
    bad = copy.deepcopy(v1)
    line(bad, "8.2")["ref"] = "8.1"
    assert has(validate(bad), "used twice")
    bad = copy.deepcopy(v1)
    line(bad, "8.2")["ref"] = "9.1"
    assert has(validate(bad), "section number 8")


def test_question_points_to_real_line(v1):
    bad = copy.deepcopy(v1)
    bad["questions"][0]["line_ref"] = "2.9"
    assert has(validate(bad), "does not exist")


def test_version_one_has_no_builder_content(v1, v2):
    bad = copy.deepcopy(v1)
    bad["sections"][0]["lines"].append(copy.deepcopy(line(v2, "1.2")))
    assert has(validate(bad), "builder lines")
    bad = copy.deepcopy(v1)
    bad["made_by"] = "step2"
    assert has(validate(bad), "made by step1")


def test_change_was_must_match(v2):
    bad = copy.deepcopy(v2)
    next(c for c in line(bad, "3.1")["changes"] if c["field"] == "quantity")["was"] = 7.0
    assert has(validate(bad), "was 7.0, but it was 6.96")


def test_change_now_keeps_its_type(v2):
    bad = copy.deepcopy(v2)
    next(c for c in line(bad, "3.1")["changes"] if c["field"] == "quantity")["now"] = "lots"
    assert has(validate(bad), "quantity must be a number")


def test_effective_line(v2):
    eff = effective_line(line(v2, "3.1"))
    assert eff["quantity"] == 8.35 and eff["source"]["basis"] == "builder" and eff["removed"] is False
    assert effective_line(line(v2, "15.1"))["removed"] is True
    assert line(v2, "3.1")["quantity"] == 6.96             # step 1's value is kept


# ---------------------------------------------------------------- versions

def test_changing_an_earlier_value_is_caught(v1, v2):
    bad = copy.deepcopy(v2)
    line(bad, "3.1")["quantity"] = 8.35                     # overwritten instead of a builder change
    assert has(compare_versions(v1, bad), "earlier values never change")


def test_removing_an_item_is_caught(v1, v2):
    bad = copy.deepcopy(v2)
    bad["questions"].pop()
    assert has(compare_versions(v1, bad), "removed")


def test_inserting_not_appending_is_caught(v1, v2):
    bad = copy.deepcopy(v2)
    s = section(bad, "preliminaries")
    s["lines"].insert(0, s["lines"].pop())                  # builder line moved in front of step 1's
    assert compare_versions(v1, bad)


def test_new_items_carry_the_new_version(v1, v2):
    bad = copy.deepcopy(v2)
    line(bad, "1.2")["origin"] = "step1"
    line(bad, "1.2")["added_in_version"] = 1
    line(bad, "1.2")["source"]["basis"] = "counted"
    line(bad, "1.2")["source"] |= {"drawing": "D1", "page": 1}
    assert has(compare_versions(v1, bad), "origin builder")


def test_version_number_must_step_by_one(v1, v2):
    bad = copy.deepcopy(v2)
    bad["version"] = 3
    for s in bad["sections"]:
        for ln in s["lines"]:
            for c in ln["changes"]:
                c["version"] = 3
    assert has(compare_versions(v1, bad), "must be 2")


def test_header_cannot_change(v1, v2):
    bad = copy.deepcopy(v2)
    bad["header"]["drawings"][2]["scale_check"]["status"] = "checked"
    assert has(compare_versions(v1, bad), "earlier values never change")


def test_folder_gaps_and_names(tmp_path, v1, v2):
    shutil.copy(EX / "review.v1.json", tmp_path / "review.v1.json")
    (tmp_path / "review.v3.json").write_text(json.dumps(v2))
    assert has(check_folder(tmp_path), "no gaps")
    with pytest.raises(ReviewError):
        latest(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    assert has(check_folder(empty), "no review")


def test_folder_file_says_wrong_version(tmp_path, v1):
    (tmp_path / "review.v1.json").write_text(json.dumps(v1))
    (tmp_path / "review.v2.json").write_text(json.dumps(v1))
    assert has(check_folder(tmp_path), "says version 1")


# ---------------------------------------------------------------- views

def test_csv_rate_blank_and_removed_left_out(v2):
    rows = list(csv.DictReader(io.StringIO(to_csv(v2))))
    assert list(rows[0]) == CSV_COLUMNS
    assert all(r["Rate"] == "" for r in rows)
    refs = [r["Ref"] for r in rows]
    assert "15.1" not in refs and "1.2" in refs
    r31 = next(r for r in rows if r["Ref"] == "3.1")
    assert r31["Quantity"] == "8.35" and "was 6.96, now 8.35" in r31["Builder change"]


def test_views_hide_nrm_code(v2):
    assert "nrm" not in to_markdown(v2).lower()
    assert "nrm" not in to_csv(v2).lower()


def test_markdown_shows_every_section_and_open_questions(v2):
    md = to_markdown(v2)
    for n, s in enumerate(v2["sections"], start=1):
        assert f"## {n}. {s['title']}" in md
    assert "Not applicable: Single storey" in md
    assert "~~15.1~~" in md
    assert "GUESS" in md
    assert md.count("Open.") == 4


def test_cli(capsys):
    assert main(["check", str(EX)]) == 0
    assert main(["csv", str(EX)]) == 0
    assert capsys.readouterr().out.count("\n") > 10
    assert main(["nonsense"]) == 1
