"""The bim reader's step 1: the sheet's printed scale (bim/reader/scale.py; architecture/design/bim-reader.md)."""
from bim.reader.scale import scale_of


def test_scale_one_printed():
    assert scale_of(["GA First Floor Plan", "Scale 1:50 @ A1"]) == (50, "printed 1:50")


def test_scale_missing_is_a_question_not_a_guess():
    assert scale_of(["GA First Floor Plan"])[0] is None


def test_scale_several_uses_the_title_block_else_none():
    assert scale_of(["Detail 1:5", "Scale: 1:50"])[0] == 50
    assert scale_of(["Detail A 1:5", "Detail B 1:10"])[0] is None


def test_scale_ignores_ratios_that_are_not_scales():
    assert scale_of(["falls 1:80", "1:50"])[0] == 50        # 1:80 is a gradient, not a drawing scale
