"""The bim reader's step 1: the sheet's printed scale (bim/reader/scale.py; architecture/design/bim-reader.md)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim.reader.scale import page_scale, scale_of


def test_scale_one_printed():
    assert scale_of(["GA First Floor Plan", "Scale 1:50 @ A1"]) == (50, "printed 1:50")


def test_scale_missing_is_a_question_not_a_guess():
    assert scale_of(["GA First Floor Plan"])[0] is None


def test_scale_several_uses_the_title_block_else_none():
    assert scale_of(["Detail 1:5", "Scale: 1:50"])[0] == 50
    assert scale_of(["Detail A 1:5", "Detail B 1:10"])[0] is None


def test_scale_ignores_ratios_that_are_not_scales():
    assert scale_of(["falls 1:80", "1:50"])[0] == 50        # 1:80 is a gradient, not a drawing scale


# A printed scale holds for the paper printed with it (W1.310, bim-reader-job.md "A printed scale holds for its paper")
A1, A3 = (841, 594), (420, 297)


@pytest.mark.parametrize("words", [["1:50 @ A1"], ["1:50@A1"], ["Scale at A1:", "1:50"], ["Scale 1:50 at A1"], ["Sheet size: A1", "1:50"], ["1:50", "A1 SHEET"], ["Size:", "Checked:", "A1", "1:50"]])
def test_a_scale_printed_for_a1_is_not_the_scale_of_an_a3_page(words):
    assert page_scale(words, A1) == (50, scale_of(words)[1])                  # on its own paper: as before, word for word
    scale, how = page_scale(words, A3)
    assert scale is None and all(x in how for x in ("1:50", "A1", "841 x 594 mm", "A3", "420 x 297 mm", "1:100"))


@pytest.mark.parametrize("page", [(594, 841), (821, 580), (861, 614)])
def test_a_page_turned_trimmed_or_with_crop_marks_is_still_its_paper(page):
    assert page_scale(["1:50 @ A1"], page) == (50, "printed 1:50")


def test_a_turned_page_of_another_size_is_caught():
    assert page_scale(["1:50 @ A1"], (297, 420))[0] is None


@pytest.mark.parametrize("words, said", [(["1:50"], "none printed"), (["1:50 @ A1", "A3 sheet"], "A1 and A3 printed"), (["1:50", "A2", "A2-02", "Block A3", "size", "Scale", "A2"], "none printed")])
def test_no_paper_size_or_two_goes_on_and_says_not_checked(words, said):
    assert page_scale(words, A3) == (50, f"printed 1:50; paper size not checked: {said}")


def test_the_users_scale_is_used_only_where_it_is_the_one_worked_out():
    scale, how = page_scale(["1:50 @ A1"], A3, told=100)
    assert scale == 100 and how.startswith("printed 1:50; ") and "A1" in how and "A3" in how and "settings" in how
    for other in (50, 200):
        scale, how = page_scale(["1:50 @ A1"], A3, told=other)
        assert scale is None and all(x in how for x in (f"settings say 1:{other}", "printed 1:50", "1:100"))


def test_the_users_scale_never_overrules_a_sheet_on_its_own_paper_or_not_checked():
    assert page_scale(["1:50 @ A1"], A1, told=50) == (50, "printed 1:50")
    for words in (["1:50 @ A1"], ["1:50"]):
        scale, how = page_scale(words, A1, told=100)
        assert scale is None and "1:100" in how and "1:50" in how


def test_a_worked_out_scale_may_be_no_standard_one():
    assert "1:70.8" in page_scale(["1:50 @ A1"], (594, 420))[1]
    assert page_scale(["1:50 @ A1"], (594, 420), told=70.7)[0] == 70.7


def test_a_page_of_another_shape_has_no_worked_out_scale_and_only_the_user_can_say():
    scale, how = page_scale(["1:50 @ A1"], (700, 300))
    assert scale is None and "cannot be worked out" in how
    scale, how = page_scale(["1:50 @ A1"], (700, 300), told=75)
    assert scale == 75 and how.startswith("printed 1:50; ") and "paper size not checked" in how and "700 x 300 mm" in how


def test_no_scale_printed_is_still_none_whatever_the_paper():
    assert page_scale(["Sheet size: A1"], A3, told=100) == (None, "no scale printed")


def find(tmp_path, **setting):
    """The rooms route's first step on a drawn A3 page that says 1:50 @ A1."""
    pymupdf = pytest.importorskip("pymupdf")
    pytest.importorskip("numpy")
    for name, words in (("plan.pdf", "1:50 @ A1"), ("ceilings.pdf", "none")):
        (pdf := pymupdf.open()).new_page(width=1191, height=842).insert_text((900, 800), words)
        pdf.save(tmp_path / name)
    (tmp_path / "new.json").write_text('{"types": {}, "walls": {}}')
    (tmp_path / "config.json").write_text(json.dumps({"plan": str(tmp_path / "plan.pdf"), "ceilings": str(tmp_path / "ceilings.pdf"), "new_walls": str(tmp_path / "new.json"), "plan_box_mm": [10, 10, 100, 80], **setting}))
    step = Path(__file__).resolve().parents[1] / "proto" / "w1232" / "find.py"
    return subprocess.run([sys.executable, str(step), str(tmp_path / "config.json"), str(tmp_path / "run")], capture_output=True, text=True, check=False), tmp_path / "run" / "found.json"


def test_the_first_step_stops_before_anything_is_measured(tmp_path):
    done, found = find(tmp_path)
    assert done.returncode != 0 and not found.exists()
    assert "Traceback" not in done.stderr and "A1" in done.stderr and "A3" in done.stderr and "1:100" in done.stderr


def test_the_first_step_goes_on_by_the_users_scale_and_keeps_the_words(tmp_path):
    done, found = find(tmp_path, scale=100)
    assert done.returncode == 0, done.stderr
    got = json.loads(found.read_text())
    assert got["scale"] == 100 and "settings" in got["scale_how"]
