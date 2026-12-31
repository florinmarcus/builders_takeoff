"""The printed scale is used where what the drawing measures lies within 2% of it, and an odd scale is never offered (W1.502; design:
architecture/design/bim-reader-job.md, "A scale is a drawing's, and is proved on its lines"). Every sheet is drawn by code, its values made up."""
from __future__ import annotations

import re

import pytest

from tests.test_bim_scale import (
    A1,
    BOX,
    FLOOR,
    OFF,
    TWELVE,
    Sheet,
    a_copy,
    dims,
    many,
    rule,
    scale_on,
    sofa,
    taken,
)

ASKS_FOR_A_COPY = "Is there a better copy of this sheet, or shall we go on with 1:{}?"


def own(true, printed="1:100 @ A3", x=60):
    """A house with its own four lengths, both true at one scale."""
    return Sheet().house(x, 70, true, dims=true).words(360, 280, printed)


def bare():
    return Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 100)


def elsewhere(sheet, x):
    """Another drawing, with twelve sizes true at x."""
    return dims(sheet.house(520, 100, 100), 520, 60, x, *TWELVE)


def names_no_odd_scale(got, printed=100):
    """What a person may choose from: a whole number, and the printed one alone."""
    assert got.scale is None and got.how.count("?") == 1, got.how
    assert not re.search(r"1:\d+\.\d|scale_sure|\(\d+(\.\d+)?, or ", got.how) and f"1:{printed}" in got.how, got.how


@pytest.mark.parametrize("sheet", [
    lambda: own(OFF), lambda: many(OFF), lambda: many(OFF, bar=False),
    lambda: rule(own(OFF), 60, 240, 100)])                                                     # its own bar is right, its lengths are 1.3% off
def test_a_floor_a_little_off_by_its_own_witness_is_read_at_the_printed_scale(tmp_path, sheet):
    taken(scale_on(sheet(), tmp_path), 100, 1.3)


def test_a_bar_a_little_off_is_said_to_be_the_bar(tmp_path):
    taken(scale_on(rule(Sheet().house(60, 70, OFF).words(360, 280, "1:100 @ A3"), 60, 240, OFF), tmp_path), 100, 1.3, "its scale bar is")


@pytest.mark.parametrize("sheet, box, off, what", [
    (lambda x: rule(own(100), 60, 240, x), BOX, OFF, "its scale bar is"),                      # its sizes fit, its bar does not
    (lambda x: rule(own(100), 60, 240, x), BOX, 97, "its scale bar is"),
    (lambda x: rule(own(x), 60, 240, 100), BOX, 97, "its written sizes are"),                  # its bar fits, its sizes do not
    (lambda x: elsewhere(bare().bar(650, 500, 100), x), FLOOR, OFF, "the sizes written on the sheet are"),              # a bar that fits, and sizes elsewhere that do not
    (lambda x: elsewhere(bare(), x), FLOOR, 97, "the sizes written on the sheet are"),
    (lambda x: bare().bar(650, 500, x).words(200, 310, "Ground floor plan 1:100", 9).words(650, 540, "1:50"), FLOOR, OFF, "a scale bar on the sheet is")])
def test_the_line_and_the_question_name_the_one_that_is_off(tmp_path, sheet, box, off, what):
    got = scale_on(sheet(off), tmp_path, box)
    if off == OFF:
        taken(got, 100, 1.3, what)
    else:
        a_copy(got, 3)
        assert f"{what[0].upper()}{what[1:]} about 3.0% off" in got.how, got.how


@pytest.mark.parametrize("printed", [50, 100, 200])
@pytest.mark.parametrize("off", [-0.019, -0.015, 0.015, 0.019])
def test_up_to_two_in_a_hundred_the_printed_scale_is_used_either_way(tmp_path, printed, off):
    taken(scale_on(own(printed * (1 + off), f"1:{printed} @ A3"), tmp_path), printed, abs(off) * 100)


@pytest.mark.parametrize("printed", [50, 100, 200])
@pytest.mark.parametrize("off", [-0.09, -0.03, -0.022, 0.022, 0.03, 0.09])
def test_further_off_it_asks_for_a_better_copy_and_one_word_goes_on(tmp_path, printed, off):
    sheet = own(printed * (1 + off), f"1:{printed} @ A3")
    got = scale_on(sheet, tmp_path)
    names_no_odd_scale(got, printed)
    assert ASKS_FOR_A_COPY.format(printed) in got.how, got.how
    on = scale_on(sheet, tmp_path, told=printed)
    assert (on.scale, on.known) == (printed, "given") and "?" not in on.how, on.how


@pytest.mark.parametrize("true", [91, 93, 97, 98, 98.69, 101.5, 103, 109])
def test_the_areas_it_names_are_never_less_than_what_they_are_off_by(tmp_path, true):
    """At 1:100 a sheet that is truly 1:91 gives areas (100 / 91) squared, 20.8% too large; one at 1:109 gives them 15.8% too small."""
    got = scale_on(own(true), tmp_path, told=100)
    real, said = abs((100 / true) ** 2 - 1) * 100, int(re.search(r"up to about (\d+)% off", got.how)[1])
    assert real - 0.15 <= said <= real + 1.15, (real, got.how)


@pytest.mark.parametrize("true, printed", [(50, 100), (200, 100), (75, 100), (125, 100)])
def test_half_twice_or_a_quarter_off_stops_as_before(tmp_path, true, printed):
    got = scale_on(own(true, f"1:{printed} @ A3"), tmp_path)
    assert got.scale is None and f"4 printed dimensions say 1:{true}. Which one is it?" in got.how and "better copy" not in got.how, got.how


def test_two_printed_scales_with_no_title_ask_as_before(tmp_path):
    got = scale_on(many(OFF, said=("1:100", "1:50")), tmp_path)
    assert got.scale is None and "1:100" in got.how and "1:50" in got.how and got.how.count("?") == 1, got.how


def test_where_no_scale_is_printed_it_asks_and_names_the_usual_one(tmp_path):
    sheet = Sheet().house(60, 70, OFF, dims=OFF)
    got = scale_on(sheet, tmp_path)
    names_no_odd_scale(got)
    assert "No scale is printed on this sheet. Its written sizes are close to 1:100. What is its scale?" in got.how, got.how
    got = scale_on(sheet, tmp_path, told=100)
    assert (got.scale, got.known) == (100, "given") and "the sheet says" not in got.how, got.how
    assert "; no scale is printed on this sheet, and by what we could measure its written sizes are about 1.3% off 1:100, so areas" in got.how, got.how


def test_a_scale_printed_for_another_paper_counts_as_what_it_is_on_this_page(tmp_path):
    got = scale_on(own(OFF, "1:50 @ A1"), tmp_path)                                             # an A1 sheet printed on A3: 1:100 here
    taken(got, 100, 1.3)
    assert "the sheet says 1:50 for A1 paper, which is 1:100 on this page" in got.how, got.how


@pytest.mark.parametrize("floor", [50, 97, 100, 200])
@pytest.mark.parametrize("doors", [0, 4])
@pytest.mark.parametrize("put", [
    lambda s, x: dims(s, 205, 205, x, TWELVE[0], TWELVE[1][:2]), lambda s, x: dims(s, 200, 172, x, *TWELVE), lambda s, x: dims(s, 500, 60, x, *TWELVE),
    lambda s, x: s.bar(650, 500, x), lambda s, x: rule(s, 205, 202 + 8600 / 97, x)])
def test_what_is_a_little_off_never_counts_for_more_than_what_fits_exactly(tmp_path, floor, doors, put):
    """The mark of this rule: sizes in the box, round it and far off, a bar elsewhere and one under the plan, at 1:98.7 and again at exactly 1:100."""
    k, answers = 1000 / floor, []
    for x in (OFF, 100):
        sheet = put(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, floor, doors=doors), x)
        answers.append(scale_on(sheet, tmp_path, (195, 195, 205 + 12.4 * k, 205 + 8.6 * k)))
    near, fits = answers
    assert near.scale in (fits.scale, None) and near.known != "checked", (near.how, fits.how)
    assert fits.scale != 100 or near.scale is None or near.how.count("% off that, so areas") == 1, near.how


def sofas(sheet, true):
    """Six round corners of 0.35 m: at half their scale's size they would pass for door leaves of 0.7 m."""
    for y in (130, 160, 190):
        sofa(sheet, 66, y, true)
    return sheet


def test_round_furniture_does_not_stop_a_floor_whose_own_witness_is_a_little_off(tmp_path):
    """As on a real floor: four lengths of its own say 1:98.7, six round corners would be doors at 1:200, and none is one at 1:100."""
    taken(scale_on(sofas(own(OFF), OFF), tmp_path), 100, 1.3)
    a_bar = rule(Sheet().house(60, 70, OFF).words(360, 280, "1:100 @ A3"), 60, 240, OFF)
    taken(scale_on(sofas(a_bar, OFF), tmp_path), 100, 1.3, "its scale bar is")


@pytest.mark.parametrize("sheet, box, says", [
    (lambda: elsewhere(bare(), OFF), FLOOR, "nothing in the drawing proves it"),                             # nothing of its own
    (lambda: sofas(own(97), 97), BOX, "about 3.0% off 1:100. Is there a better copy"),                                    # its own, but 3% off
    (lambda: dims(Sheet().words(360, 280, "1:100 @ A3").house(60, 70, 50, doors=4), 65, 200, OFF, TWELVE[0]), BOX, "4 doors would be twice as wide")])
def test_round_furniture_real_leaves_and_three_in_a_hundred_still_ask(tmp_path, sheet, box, says):
    sheet = sheet()
    if box is FLOOR:
        for y in (225, 245, 265):
            sofa(sheet, 206, y, 100)
    got = scale_on(sheet, tmp_path, box)
    assert got.scale is None and says in got.how and got.how.count("?") == 1, got.how


def test_what_else_speaks_against_a_persons_answer_stands_beside_the_sentence(tmp_path):
    """A sheet of two scales, a bar elsewhere that says 1:50, and sizes elsewhere 1.3% off: the person says 1:100. And doors that say another scale."""
    sheet = elsewhere(bare().words(200, 310, "Ground floor plan 1:100", 9).words(650, 540, "1:50"), OFF).bar(650, 500, 50)
    got = scale_on(sheet, tmp_path, FLOOR, told=100)
    assert got.scale == 100 and "about 1.3% off that" in got.how and got.how.endswith("; but a scale bar away from the drawing says 1:50"), got.how
    sheet = dims(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 50, doors=4), 215, 300, OFF, TWELVE[0], TWELVE[1][:2])
    got = scale_on(sheet, tmp_path, (190, 190, 460, 380), told=100)
    assert got.scale == 100 and "about 1.3% off that" in got.how and "; but at 1:100 its 4 doors would be twice as wide as a door" in got.how, got.how


def test_a_person_who_gives_the_odd_scale_is_heard(tmp_path):
    assert scale_on(own(OFF), tmp_path, told=98.7).scale == 98.7


def test_doors_of_another_scale_still_stop_a_floor_a_little_off(tmp_path):
    """Its lengths are those of a detail: at the printed scale its doors would be twice as wide as a door."""
    sheet = dims(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 50, doors=4), 215, 300, OFF, TWELVE[0], TWELVE[1][:2])
    got = scale_on(sheet, tmp_path, (190, 190, 460, 380))
    assert got.scale is None and "4 doors would be twice as wide as a door" in got.how, got.how
