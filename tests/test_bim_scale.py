"""The scale of each drawing on a sheet: what is printed (bim/reader/scale.py), and the proof on the drawing's own lines
(bim/reader/job/scale_check.py). Design: architecture/design/bim-reader-job.md, "The scale of every drawing". Every sheet here is drawn by code."""
from __future__ import annotations

import json
import math
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import pytest

from bim.reader.scale import paper_sizes, printed_scales

A1, A3 = (841, 594), (420, 297)
STEP = Path(__file__).resolve().parents[1] / "proto" / "w1232" / "find.py"


# ---- what counts as a printed scale -----------------------------------------------------------------------------------------------------------

def printed(*lines):
    return [str(p) for p in printed_scales([(t, (0.0, 10.0 * i)) for i, t in enumerate(lines)])]


@pytest.mark.parametrize("words, said", [
    ("1:50", ["1:50"]), ("1 : 50", ["1:50"]), ("Scale 1-50", ["1:50"]), ("1/100 @ A2", ["1:100 @ A2"]), ("SCALE 1:50 @ A1.", ["1:50 @ A1"]),
    ("1:50, 1:100 @ A1", ["1:50 @ A1", "1:100 @ A1"]), ("1:50@A1 / 1:100@A3", ["1:50 @ A1", "1:100 @ A3"]), ("Scale 1:50/100 @ A1/A3", ["1:50 @ A1", "1:100 @ A3"]),
    ("Location plan 1:1,250", ["1:1250"]), ("1:100 (A3)", ["1:100 @ A3"]),
    ("Pitched Roof Plan 1:100", ["1:100"]), ("Section through ramp - 1:50", ["1:50"]), ("Waterfall House, floor plan 1:50", ["1:50"]),
    ("SCALE:1:50", ["1:50"]), ("Scale:1/50", ["1:50"]), ("Scale:1:100@A1", ["1:100 @ A1"]), ("1:50/1:100", ["1:50", "1:100"]), ("Floor plans 1:50/100", ["1:50", "1:100"]), ("Section 1:50, 100 insulation", ["1:50"]), ("1:50@A1/1:100@A3", ["1:50 @ A1", "1:100 @ A3"])])
def test_every_way_a_scale_is_printed(words, said):
    assert printed(words) == said


@pytest.mark.parametrize("words", ["1/10/2026", "01/50", "1/2 hour fire door", "falls 1:50", "ramp 1:20", "Roof plan: falls to 1:50", "1:50 min fall, see section A", "1:80", "1:50 pm", "11:50", "12:1:50", "Date:1/10/2026", "1:50.5", "Sheet 1/20", "1-50",
    "1:100FALLS", "1:100 FALLS", "FALLS1:100", "Falls 1:100", "1:80 GRADIENT", "GRADIENT1:80", "1:40SLOPE", "slope 1:40", "1:60CROSSFALL", "cross-fall 1:60", "1:20RAMP", "roof plan 1:100FALLS"])
def test_what_is_no_scale(words):
    assert printed(words) == []


def test_a_bare_1_over_100_is_a_scale_beside_the_title_blocks_word_only():
    assert printed("Scale:", "1/100") == ["1:100"]
    assert printed("Sheet:", "1/100") == []


def test_the_paper_a_sheet_prints():
    assert paper_sizes(["Size:", "Checked:", "A1", "1:50"]) == ["A1"] and paper_sizes(["1/100 @ A2"]) == ["A2"]
    assert paper_sizes(["1:50", "A2", "A2-02", "Block A3", "size", "Scale", "A2"]) == []


# ---- sheets drawn by code ----------------------------------------------------------------------------------------------------------------------

class Sheet:
    """A page in paper mm. `house`: a floor of 12.4 x 8.6 m with its dimensions, at a scale."""

    def __init__(self, size=A3):
        pymupdf = pytest.importorskip("pymupdf")
        self.doc, self.mm = pymupdf.open(), 72 / 25.4
        self.page = self.doc.new_page(width=size[0] * self.mm, height=size[1] * self.mm)

    def words(self, x, y, text, size=7):
        self.page.insert_text((x * self.mm, y * self.mm), text, fontsize=size)
        return self

    def line(self, *pts):
        for a, b in pairwise(pts):
            self.page.draw_line([v * self.mm for v in a], [v * self.mm for v in b], width=0.4)

    def house(self, x, y, scale, dims=None, doors=0, leaf=0.8, heads=0.0):
        """`dims`: the scale its numbers are true at (none: no numbers). `heads`: paper mm its arrow heads hide at each end of a dimension."""
        k = 1000 / scale
        w, d = 12.4 * k, 8.6 * k
        for off in (0, 0.3 * k):
            self.line((x + off, y + off), (x + w - off, y + off), (x + w - off, y + d - off), (x + off, y + d - off), (x + off, y + off))
        if dims:
            stops = [0, 2.35, 5.15, 8.9, 12.4]
            for a, b in pairwise(stops):
                self.line((x + a * k + heads, y - 6), (x + b * k - heads, y - 6))
            for s in stops if not heads else ():
                self.line((x + s * k - 1, y - 5), (x + s * k + 1, y - 7))
            for a, b in pairwise(stops if heads else ()):
                for at in (a * k + heads, b * k - heads):
                    self.line((x + at - 1, y - 5), (x + at + 1, y - 7))
            for a, b in pairwise(stops):
                number = str(round((b - a) * k * dims))
                self.words(x + (a + b) / 2 * k - 3, y - 7, number, 6)
        for i in range(doors):
            cx, cy, r = x + (1.5 + 2.2 * i) * k, y + 4 * k, leaf * k
            self.line((cx, cy), (cx, cy - r))
            self.line(*[(cx + r * math.sin(math.radians(t)), cy - r * math.cos(math.radians(t))) for t in range(0, 91, 9)])
        return self

    def pasted(self, x, y, scale, by):
        """The same house as a picture, drawn at one scale and pasted in at another: `by` times as big."""
        import pymupdf
        other = Sheet().house(5, 5, scale)
        clip = pymupdf.Rect(0, 0, (12.4 * 1000 / scale + 10) * self.mm, (8.6 * 1000 / scale + 10) * self.mm)
        self.page.insert_image(pymupdf.Rect(clip * by) + (x * self.mm, y * self.mm) * 2, pixmap=other.page.get_pixmap(dpi=200, clip=clip))
        return self

    def chain(self, x, y, parts):
        """Dimensions end to end along one line: each its length in paper mm, and the number over it."""
        ends = [x + sum(n for n, _ in parts[:i]) for i in range(len(parts) + 1)]
        self.line((ends[0], y), (ends[-1], y))
        for e in ends:
            self.line((e - 1, y + 1), (e + 1, y - 1))
        for a, (n, number) in zip(ends, parts, strict=False):
            self.words(a + n / 2 - 3, y - 1, str(number), 6)
        return self

    def bar(self, x, y, scale, upto=5, marks=True):
        """Its numbers over a line with a mark for each metre; or the numbers alone."""
        if marks:
            self.line((x, y + 2), (x + upto * 1000 / scale, y + 2))
        for m in range(upto + 1):
            self.words(x + m * 1000 / scale - 0.6, y, str(m), 5)
            if marks:
                self.line((x + m * 1000 / scale, y + 1), (x + m * 1000 / scale, y + 2))
        return self

    def save(self, path):
        self.doc.save(path)
        return path


BOX = (40, 40, 330, 250)


def scale_on(sheet, tmp_path, box=BOX, **settings):
    from bim.reader.job.scale_check import drawing_scale
    return drawing_scale(sheet.save(tmp_path / "sheet.pdf"), 0, box, **settings)


@pytest.mark.parametrize("sheet, scale", [
    (lambda: Sheet().house(60, 70, 50, dims=50).words(80, 245, "Ground floor plan 1:50").words(360, 280, "Section A-A 1:100"), 50),        # two on the sheet, one by its title
    (lambda: Sheet().house(60, 70, 50, dims=50).words(360, 280, "Scale 1:50, 1:100 @ A3"), 50),                                            # both joined in the title block
    (lambda: Sheet().house(60, 70, 100, dims=100).words(360, 280, "1/100 @ A3"), 100),
    (lambda: Sheet().house(60, 70, 50, dims=50).words(360, 40, "Location plan, scale 1:1250").words(360, 280, "1:50"), 50),
    (lambda: Sheet().house(60, 70, 50, dims=50).words(360, 280, "1:50 @ A3"), 50),
    (lambda: Sheet().house(60, 70, 100).bar(60, 240, 100, 10).words(360, 280, "1:100 @ A3"), 100)])
def test_the_witness_picks_among_what_is_printed(tmp_path, sheet, scale):
    got = scale_on(sheet(), tmp_path)
    assert got.scale == scale and got.known == "checked", got.how
    assert "4 printed dimensions" in got.how or "the scale bar" in got.how


def test_dimensions_all_short_by_their_arrow_heads_still_say_the_scale(tmp_path):            # 4% short on the long ones, more on the rest: not 1:104
    got = scale_on(Sheet().house(60, 70, 50, dims=50, heads=1.4).words(360, 280, "1:50"), tmp_path)
    assert (got.scale, got.known) == (50, "checked"), got.how


@pytest.mark.parametrize("parts, known", [
    ([(40, 2000), (60, 3000), (75, 3750)], "checked"),                                         # three, of three lengths
    ([(40, 2000), (60, 3000)], "stated"),                                                      # two are too few
    ([(50, 2500), (50, 2500), (50, 2500), (50, 2500)], "stated"),                              # four times one length
    ([(20, 1000), (30, 1500), (40, 2000), (25, 1250), (22, 2200), (33, 3300), (28, 2800)], "stated"),           # four say 1:50, three say 1:100
    ([(20, 1000), (30, 1500), (40, 2000), (25, 1250), (22, 2200), (33, 3300)], "checked")])     # four against two
def test_few_like_or_divided_dimensions_prove_nothing(tmp_path, parts, known):
    got = scale_on(Sheet().chain(60, 100, parts).words(360, 280, "1:50 @ A3"), tmp_path)
    assert (got.scale, got.known) == (50, known), got.how


def test_a_bare_ratio_on_the_drawing_is_not_its_title(tmp_path):                                # a fall drawn as "1:100" by its arrow
    got = scale_on(Sheet().house(60, 70, 50).words(150, 150, "1:100").words(360, 280, "1:50 @ A3"), tmp_path, kind="roof plan")
    assert got.scale is None and "scale_id" in got.how
    assert scale_on(Sheet().house(60, 70, 50, dims=50).words(150, 150, "1:100").words(360, 280, "1:50 @ A3"), tmp_path).scale == 50


def test_a_scale_bar_a_house_denies_is_a_question(tmp_path):                                    # the title block's bar, the drawing twice as big
    sheet = Sheet().house(60, 70, 50).bar(300, 270, 125, 10).words(360, 280, "1:125 @ A3")
    got = scale_on(sheet, tmp_path, kind="elevation")
    assert got.scale is None and "m high" in got.how
    assert scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:125"), tmp_path, kind="elevation").scale is None


def test_a_pasted_picture_is_a_question_whatever_its_sheet_says(tmp_path):                      # half its sheet's scale, which a bar "proved"
    def sheet():
        return Sheet().pasted(60, 70, 100, 1.9).bar(60, 245, 100, 10).words(360, 280, "1:100 @ A3")
    box = (60, 70, 320, 240)
    for kind in ("elevation", "floor plan"):
        got = scale_on(sheet(), tmp_path, box, kind=kind)
        assert got.scale is None and "pasted picture" in got.how and "1:100" in got.how and got.how.count("?") == 1, got.how
    got = scale_on(sheet(), tmp_path, box, told=52.6)                                          # the answer to that question
    assert (got.scale, got.known) == (52.6, "given") and "; a pasted picture, not checked" in got.how


def test_a_scale_picked_for_a_pasted_picture_is_used_and_still_said_to_be_one(tmp_path):
    sheet = Sheet().pasted(60, 70, 100, 1).words(360, 260, "1:100").words(360, 280, "1:20")
    got = scale_on(sheet, tmp_path, (50, 60, 200, 170), pick="S1")
    assert (got.scale, got.known) == (100, "given") and "; a pasted picture, not checked" in got.how, got.how


def test_a_stray_line_on_a_pasted_picture_is_not_its_size(tmp_path):
    sheet = Sheet().pasted(60, 70, 100, 1.9).words(360, 280, "1:100 @ A3")
    sheet.line((70, 235), (100, 235))                                                          # under its title: 1.6 m at 1:52.6
    got = scale_on(sheet, tmp_path, (60, 70, 320, 240), told=52.6)
    assert (got.scale, got.known) == (52.6, "given"), got.how


def test_a_page_read_whole_whose_walls_are_a_picture_is_read_and_says_not_checked(tmp_path):      # the pixel finder's pages (principle 6)
    got = scale_on(Sheet().pasted(20, 20, 40, 1).words(330, 280, "1:40"), tmp_path, box=None)
    assert got.scale is None                                                                   # 1:40 is no usual scale: nothing is printed
    got = scale_on(Sheet().pasted(20, 20, 40, 1).words(330, 280, "1:50"), tmp_path, box=None)
    assert (got.scale, got.known) == (50, "stated") and "; the drawing is a picture, not checked" in got.how, got.how


def test_a_small_picture_on_a_drawing_takes_nothing_from_its_proof(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50).pasted(200, 160, 500, 1).bar(60, 245, 50).words(360, 280, "1:50 @ A3"), tmp_path)
    assert (got.scale, got.known) == (50, "checked"), got.how


@pytest.mark.parametrize("at, known", [((60, 240), "checked"), ((60, 265), "checked"), ((335, 270), "by the bar only")])
def test_a_scale_bar_proves_only_the_drawing_it_stands_in_or_under(tmp_path, at, known):
    got = scale_on(Sheet().house(60, 70, 50).bar(*at, 50, 3).words(360, 285, "1:50 @ A3"), tmp_path)
    assert (got.scale, got.known) == (50, known), got.how
    assert ("; by the scale bar only" in got.how) == (known != "checked") and ("checked: " in got.how) == (known == "checked")


def test_the_settings_answer_a_bar_that_stands_away_from_the_drawing(tmp_path):
    def sheet(*words):
        return Sheet().house(60, 70, 50).bar(335, 270, 100, 5).words(360, 285, *words)
    assert scale_on(sheet("1:50 @ A3"), tmp_path).scale is None                                # our question
    for words in ("1:50 @ A3", "Drawn by us"):
        got = scale_on(sheet(words), tmp_path, told=50)
        assert (got.scale, got.known) == (50, "given") and "; a scale bar away from the drawing says 1:100, not checked" in got.how, got.how
    assert scale_on(sheet("1:50 @ A3"), tmp_path, told=200).scale is None                      # neither the sheet nor its bar says so


@pytest.mark.parametrize("sheet, says", [
    (lambda: Sheet().house(60, 70, 50).bar(300, 270, 125, 10).words(360, 285, "1:125 @ A3"), "1:125"),             # a far bar the house's size denies
    (lambda: Sheet().house(60, 70, 50).words(360, 285, "1:125 @ A3"), "1:125"),                                     # a printed scale it denies
    (lambda: Sheet().house(60, 70, 50, dims=50).bar(60, 247, 100).words(360, 285, "1:50"), "1:100"),                # dimensions against a bar under it
    (lambda: Sheet().house(60, 70, 50).bar(60, 247, 100).words(360, 285, "1:50"), "1:100")])                        # the printed scale against that bar
def test_every_question_can_be_answered_by_the_settings(tmp_path, sheet, says):
    assert scale_on(sheet(), tmp_path, kind="elevation").scale is None
    got = scale_on(sheet(), tmp_path, kind="elevation", told=50)
    assert (got.scale, got.known) == (50, "given") and "; " in got.how and says in got.how and "not checked" in got.how, got.how
    assert scale_on(sheet(), tmp_path, kind="elevation", told=1250).scale is None

def by_a_person(got, scale, *doubts):
    assert (got.scale, got.known) == (scale, "given") and "; " in got.how and all(d in got.how for d in doubts), got.how


def test_a_persons_answer_wins_over_doors_and_the_doubt_stands_beside_it(tmp_path):         # W1.350: a loft was refused for good
    def loft():
        return Sheet().house(60, 70, 50, doors=4).words(360, 260, "1:100").words(360, 280, "1:20")
    by_a_person(scale_on(loft(), tmp_path, pick="S1"), 100, "doors would be", "S1")
    by_a_person(scale_on(loft(), tmp_path, told=100), 100, "doors would be")


def test_the_falls_on_a_roof_are_never_offered_nor_make_several_scales(tmp_path):                       # W1.350: a roof asked which of its slopes was its scale
    sheet = Sheet().house(60, 70, 50).words(100, 100, "1:100FALLS").words(100, 150, "1:100FALLS").words(360, 280, "Scale 1:50 @ A3").bar(330, 200, 50)
    got = scale_on(sheet, tmp_path, kind="roof plan")
    assert got.scale == 50 and "scale bar" in got.how and "1:100" not in got.how, got.how


@pytest.mark.parametrize("answer", [{"pick": "S1"}, {"told": 100}])
def test_a_bar_elsewhere_on_a_sheet_of_several_scales_is_a_doubt_beside_a_persons_answer(tmp_path, answer):
    def sheet(bar):
        return Sheet().house(60, 70, 50).words(360, 260, "1:100").words(360, 280, "1:50").bar(330, 200, bar)
    by_a_person(scale_on(sheet(50), tmp_path, **answer), 100, "but a scale bar away from the drawing says 1:50")
    assert "scale bar away" not in scale_on(sheet(100), tmp_path, **answer).how
    assert "scale_id" in scale_on(sheet(50), tmp_path).how                                 # by itself it still picks nothing


@pytest.mark.parametrize("proof", [lambda s: s.house(60, 70, 50, dims=50), lambda s: s.house(60, 70, 50).bar(60, 245, 50),
                                   lambda s: s.house(60, 70, 50, dims=50).bar(60, 247, 25)])
def test_a_picked_scale_is_the_words_and_a_witness_says_on_which_paper(tmp_path, proof):               # "1:50 @ A1" on an A3 page: 1:50 or 1:100
    def sheet():
        return proof(Sheet()).words(360, 260, "1:50 @ A1").words(360, 280, "1:20 @ A1")
    assert scale_on(sheet(), tmp_path, pick="S1").scale == 50
    assert scale_on(sheet(), tmp_path, pick="S1", sure=True).scale == 50


def test_dimensions_against_a_person_do_not_hide_what_the_size_and_the_doors_say(tmp_path):
    by_a_person(scale_on(Sheet().house(60, 70, 50, dims=50), tmp_path, told=1250, sure=True), 1250, "4 printed dimensions say 1:50", "312.5 m long")
    by_a_person(scale_on(Sheet().house(60, 70, 50, dims=50, doors=4), tmp_path, told=100, sure=True), 100, "doors would be")


def test_a_person_who_says_the_one_printed_scale_again_is_named_beside_the_doubt(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50, doors=4).words(360, 280, "1:100"), tmp_path, told=100)
    by_a_person(got, 100, "doors would be", "settings")


@pytest.mark.parametrize("answer", [{"told": 100}, {"pick": "S1"}])
def test_a_person_who_agrees_with_one_of_two_witnesses_that_disagree_is_used_at_once(tmp_path, answer):
    sheet = Sheet().house(60, 70, 50, dims=50).bar(60, 247, 100).words(360, 260, "1:100").words(360, 280, "1:20")
    by_a_person(scale_on(sheet, tmp_path, **answer), 100, "does not agree with itself")


@pytest.mark.parametrize("words, kind, answer, scale, says", [
    ((), "floor plan", {"told": 1250}, 1250, "310.0 m long"),                                  # a slip of the pen, nothing printed
    (("1:1250", "1:50"), "floor plan", {"pick": "S1"}, 1250, "310.0 m long"),                  # the location plan's
    (("1:125", "1:50"), "elevation", {"pick": "S1"}, 125, "m high"),
    (("1:125",), "elevation", {"told": 1250}, 1250, "m long")])                                # and the printed one is no better
def test_a_size_no_house_has_is_asked_about_once_more_and_sure_ends_it(tmp_path, words, kind, answer, scale, says):
    def sheet():
        s = Sheet().house(60, 70, 50)
        for i, w in enumerate(words):
            s.words(360, 260 + 15 * i, w)
        return s
    got = scale_on(sheet(), tmp_path, kind=kind, **answer)
    assert got.scale is None and says in got.how and '"scale_sure": true' in got.how, got.how
    by_a_person(scale_on(sheet(), tmp_path, kind=kind, sure=True, **answer), scale, says)


def test_doors_and_the_printed_scale_together_ask_once_more(tmp_path):                         # the printed scale is no house's, and the person's no door's
    def sheet():
        return Sheet().house(60, 70, 50, doors=4).words(360, 280, "1:1250")
    got = scale_on(sheet(), tmp_path, told=100)
    assert got.scale is None and '"scale_sure": true' in got.how and "1:1250" in got.how, got.how
    by_a_person(scale_on(sheet(), tmp_path, told=100, sure=True), 100, "doors would be", "1:1250")
    by_a_person(scale_on(sheet(), tmp_path, told=50), 50, "1:1250")


@pytest.mark.parametrize("answer", [{"told": 100}, {"pick": "S1"}])
@pytest.mark.parametrize("proof, says", [
    (lambda s: s.house(60, 70, 50, dims=50), "4 printed dimensions"),
    (lambda s: s.house(60, 70, 50, dims=50).bar(60, 245, 25), "scale bar says 1:25")])
def test_dimensions_against_a_persons_answer_ask_once_more_and_sure_ends_it(tmp_path, answer, proof, says):
    def sheet():
        return proof(Sheet()).words(360, 260, "1:100").words(360, 280, "1:20")
    got = scale_on(sheet(), tmp_path, **answer)
    assert got.scale is None and says in got.how and '"scale_sure": true' in got.how and got.how.count("?") == 1, got.how
    by_a_person(scale_on(sheet(), tmp_path, sure=True, **answer), 100, says, "not checked")


@pytest.mark.parametrize("answer", [{"told": 100}, {"pick": "S1"}])
def test_a_person_and_the_sheet_together_win_over_a_lone_bar_and_a_scale_only_the_person_says_is_asked_once_more(tmp_path, answer):
    def sheet():
        return Sheet().house(60, 70, 50).bar(60, 245, 50).words(360, 260, "1:100").words(360, 280, "1:20")
    by_a_person(scale_on(sheet(), tmp_path, **answer), 100, "scale bar by the drawing says 1:50")
    assert '"scale_sure": true' in scale_on(sheet(), tmp_path, told=200).how
    by_a_person(scale_on(sheet(), tmp_path, told=200, sure=True), 200, "scale bar says 1:50")


def test_sure_ends_every_question_a_persons_scale_can_raise_and_says_nothing_alone(tmp_path):
    by_a_person(scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50 @ A3"), tmp_path, told=100, sure=True), 100, "printed 1:50")
    by_a_person(scale_on(Sheet().house(60, 70, 100).words(360, 280, "1:50 @ A1"), tmp_path, told=50, sure=True), 50, "A3")
    assert scale_on(Sheet().house(60, 70, 50, dims=50).words(360, 280, "1:100"), tmp_path, sure=True).scale is None       # sure of what?
    assert scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50"), tmp_path, pick="S9", sure=True).scale is None
    assert scale_on(Sheet().house(60, 70, 50, dims=50), tmp_path, told=50, sure=True).known == "checked"


def test_the_title_blocks_bar_says_nothing_against_the_drawings_own_dimensions(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50, dims=50).bar(335, 270, 100, 5).words(360, 285, "1:50 @ A3"), tmp_path)
    assert (got.scale, got.known) == (50, "checked") and "bar" not in got.how, got.how


@pytest.mark.parametrize("wide, deep, scale", [(25.0, 9.0, 100), (5.0, 7.0, 50)])
def test_a_long_house_and_a_small_flat_are_both_a_houses_size(tmp_path, wide, deep, scale):
    k = 1000 / scale
    sheet = Sheet()
    sheet.line((60, 70), (60 + wide * k, 70), (60 + wide * k, 70 + deep * k), (60, 70 + deep * k), (60, 70))
    got = scale_on(sheet.words(360, 280, f"1:{scale} @ A3"), tmp_path)
    assert (got.scale, got.known) == (scale, "stated"), got.how


def test_a_raised_2_on_the_sheet_is_no_number_of_a_bar(tmp_path):                               # "m" and its raised 2 come as two pieces of text
    got = scale_on(Sheet().house(60, 70, 50).bar(60, 240, 50).words(200, 240, "\u00b2").words(360, 280, "1:50 @ A3"), tmp_path)
    assert (got.scale, got.known) == (50, "checked"), got.how


def test_a_scale_cut_in_two_pieces_of_text_is_one(tmp_path):
    assert scale_on(Sheet().house(60, 70, 50).words(360, 280, "Scale").words(368, 280, "1:").words(371, 280, "50 @ A3"), tmp_path).scale == 50


@pytest.mark.parametrize("words", ["1:100 @ A3", "Scale 1:1250", "1:20"])
def test_a_scale_the_drawing_denies_is_one_question_that_names_both(tmp_path, words):
    got = scale_on(Sheet().house(60, 70, 50, dims=50).words(360, 280, words), tmp_path)
    assert got.scale is None and "1:50" in got.how and str(printed_scales([(words, (0, 0))])[0].scale) in got.how and got.how.count("?") == 1


def test_the_drawings_own_title_is_not_passed_over_for_another_scale_on_the_sheet(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50, dims=50).words(80, 245, "Ground floor plan 1:100").words(360, 280, "Section 1:50"), tmp_path)
    assert got.scale is None and "1:100" in got.how and "1:50" in got.how


def test_a_neighbours_dimensions_are_not_this_drawings(tmp_path):
    sheet = Sheet(A1).house(60, 70, 50).house(400, 70, 100, dims=100).words(80, 255, "Ground floor plan 1:50").words(420, 170, "First floor plan 1:100")
    got = scale_on(sheet, tmp_path)
    assert (got.scale, got.known) == (50, "stated"), got.how


def test_two_strong_witnesses_that_do_not_agree_are_a_question(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50, dims=50).bar(60, 247, 100).words(360, 280, "1:50"), tmp_path)
    assert got.scale is None and "1:50" in got.how and "1:100" in got.how


def test_no_witness_one_scale_printed_is_used_and_says_not_checked(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50 @ A3"), tmp_path)
    assert (got.scale, got.known) == (50, "stated") and "; not checked" in got.how
    assert "paper size not checked: none printed" in scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50"), tmp_path).how


def test_a_floor_of_no_houses_size_is_a_question(tmp_path):                                    # the worst of the blind test: 25 times too big
    got = scale_on(Sheet().house(60, 70, 50).words(360, 280, "Scale 1:1250"), tmp_path)
    assert got.scale is None and "310.0 m long" in got.how


@pytest.mark.parametrize("said, true", [(100, 50), (50, 100)])
def test_doors_no_person_would_use_are_a_question(tmp_path, said, true):
    got = scale_on(Sheet().house(60, 70, true, doors=4).words(360, 280, f"1:{said}"), tmp_path)
    assert got.scale is None and "doors would be" in got.how
    got = scale_on(Sheet().house(60, 70, true, doors=4).words(360, 280, f"1:{true}"), tmp_path)
    assert (got.scale, got.known) == (true, "stated")


def test_several_scales_and_no_witness_are_one_question_by_id_and_the_id_settles_it(tmp_path):
    def sheet():
        return Sheet().house(60, 70, 50).words(360, 260, "1:50").words(360, 280, "1:100")
    got = scale_on(sheet(), tmp_path)
    assert got.scale is None and all(x in got.how for x in ("S1 1:50 at", "S2 1:100 at", "scale_id"))
    assert scale_on(sheet(), tmp_path, pick="S1").scale == 50 and scale_on(sheet(), tmp_path, pick="S7").scale is None
    denied = scale_on(Sheet().house(60, 70, 50, dims=50).words(360, 260, "1:50").words(360, 280, "1:100"), tmp_path, pick="S2")
    assert denied.scale is None and "1:50" in denied.how and "1:100" in denied.how               # a pick is a voice too


# ---- the settings are a voice like the others -------------------------------------------------------------------------------------------------

def test_two_scales_joined_in_a_title_are_two(tmp_path):
    got = scale_on(Sheet().house(60, 70, 100).words(80, 245, "Floor plans 1:50/100"), tmp_path)
    assert got.scale is None and "S1 1:50" in got.how and "S2 1:100" in got.how


def test_the_settings_are_used_where_the_sheet_does_not_say_and_proved_too(tmp_path):
    assert scale_on(Sheet().house(60, 70, 50), tmp_path).scale is None
    got = scale_on(Sheet().house(60, 70, 50), tmp_path, told=50)
    assert (got.scale, got.known) == (50, "given") and "not checked" in got.how
    assert scale_on(Sheet().house(60, 70, 50, dims=50), tmp_path, told=50).known == "checked"
    wrong = scale_on(Sheet().house(60, 70, 50, dims=50), tmp_path, told=100)
    assert wrong.scale is None and "1:50" in wrong.how and "1:100" in wrong.how


def test_the_settings_never_overrule_a_printed_scale_without_a_witness(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50 @ A3"), tmp_path, told=100)
    assert got.scale is None and "1:100" in got.how and "1:50" in got.how
    got = scale_on(Sheet().house(60, 70, 50, dims=50).words(360, 280, "1:100 @ A3"), tmp_path, told=50)      # the answer to our own question
    assert got.scale == 50 and "1:100" in got.how


def test_nothing_printed_and_a_witness_gives_the_usual_scale_it_lands_on(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50, dims=50), tmp_path)
    assert (got.scale, got.known) == (50, "checked") and "no scale printed" in got.how
    odd = scale_on(Sheet().house(60, 70, 60, dims=60), tmp_path)
    assert odd.scale is None and "1:60" in odd.how


# ---- a printed scale holds for its paper (W1.310) ---------------------------------------------------------------------------------------------

def test_a_scale_for_a1_on_an_a3_page_is_a_question_until_the_lines_or_the_settings_say(tmp_path):
    def sheet(**dims):
        return Sheet().house(60, 70, 100, **dims).words(360, 280, "1:50 @ A1")
    got = scale_on(sheet(), tmp_path)
    assert got.scale is None and all(x in got.how for x in ("1:50 @ A1", "A3", "1:100"))
    assert scale_on(sheet(), tmp_path, told=100).scale == 100
    got = scale_on(sheet(), tmp_path, told=50)                                                 # the sheet's own words, true on A1 only
    assert got.scale is None and all(x in got.how for x in ("1:50 @ A1", "A3", "1:100")), got.how
    got = scale_on(sheet(dims=100), tmp_path)
    assert (got.scale, got.known) == (100, "checked") and "A1" in got.how


def test_each_scale_goes_with_its_own_paper(tmp_path):
    for size, scale in ((A3, 100), (A1, 50)):
        got = scale_on(Sheet(size).house(60, 70, scale).words(330, 260, "1:50@A1 / 1:100@A3"), tmp_path)
        assert got.scale == scale, got.how


@pytest.mark.parametrize("page", [(821, 580), (861, 614), (594, 841)])
def test_a_page_turned_trimmed_or_with_crop_marks_is_still_its_paper(tmp_path, page):
    assert scale_on(Sheet(page).house(60, 70, 50).words(360, 280, "1:50 @ A1"), tmp_path).scale == 50


def test_a_page_of_another_shape_only_the_settings_or_the_lines_can_say(tmp_path):
    got = scale_on(Sheet((700, 300)).house(60, 70, 75).words(360, 280, "1:50 @ A1"), tmp_path)
    assert got.scale is None and "cannot be worked out" in got.how
    assert scale_on(Sheet((700, 300)).house(60, 70, 75).words(360, 280, "1:50 @ A1"), tmp_path, told=75).scale == 75


# ---- a page read whole, by the first reader ---------------------------------------------------------------------------------------------------

def test_the_first_reader_measures_nothing_at_a_scale_the_drawing_denies(tmp_path):
    pytest.importorskip("pymupdf")
    from bim.reader.expert import prepare_sheet
    from bim.reader.offer import NO_SCALE, read_storey
    from bim.reader.walls import read_walls
    pdf = Sheet().house(60, 70, 50, dims=50).words(300, 240, "GROUND FLOOR PLAN", 14).words(300, 280, "1:100").save(tmp_path / "s.pdf")
    got = read_storey(pdf, "00", tmp_path / "t.jsonl", run="r")
    assert got.scale is None and got.outcomes == [] and [q.cause for q in got.model.questions.values()] == [NO_SCALE]
    assert prepare_sheet(pdf, "00", tmp_path / "out").problem == NO_SCALE
    with pytest.raises(ValueError, match="1:100.*1:50"):
        read_walls(pdf, "00")


def test_no_wall_is_measured_on_a_page_whose_scale_nobody_proved(tmp_path):
    from bim.reader.job.scale_check import proved
    from bim.reader.sheet_vectors import read_vectors
    from bim.reader.wall_faces import candidates_of
    pdf = Sheet().house(60, 70, 50, dims=50).words(300, 240, "GROUND FLOOR PLAN", 14).words(300, 280, "1:50").save(tmp_path / "s.pdf")
    with pytest.raises(ValueError, match="never proved"):
        candidates_of(read_vectors(pdf), "00")
    assert candidates_of(proved(read_vectors(pdf), pdf), "00").scale == 50


def test_a_page_read_whole_says_that_not_even_its_size_was_checked(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50 @ A3"), tmp_path, box=None)
    assert (got.scale, got.known) == (50, "stated") and "nor by the size of a house" in got.how
    assert "size of a house" not in scale_on(Sheet().house(60, 70, 50).words(360, 280, "1:50 @ A3"), tmp_path).how


# ---- the rooms route's first step --------------------------------------------------------------------------------------------------------------

def find(tmp_path, sheet, **setting):
    pytest.importorskip("numpy")
    sheet.save(tmp_path / "plan.pdf")
    Sheet().words(10, 10, "none").save(tmp_path / "ceilings.pdf")
    (tmp_path / "new.json").write_text('{"types": {}, "walls": {}}')
    (tmp_path / "config.json").write_text(json.dumps({"plan": str(tmp_path / "plan.pdf"), "ceilings": str(tmp_path / "ceilings.pdf"),
                                                      "new_walls": str(tmp_path / "new.json"), "plan_box_mm": list(BOX), **setting}))
    done = subprocess.run([sys.executable, str(STEP), str(tmp_path / "config.json"), str(tmp_path / "run")], capture_output=True, text=True, check=False)
    return done, tmp_path / "run" / "found.json"


def test_the_first_step_reads_the_plans_own_scale_among_several(tmp_path):
    done, found = find(tmp_path, Sheet().house(60, 70, 50, dims=50).words(80, 245, "Ground floor plan").words(360, 280, "1/50, 1/100 @ A3"))
    assert done.returncode == 0, done.stderr
    assert json.loads(found.read_text())["scale"] == 50


def test_the_first_step_writes_down_where_it_looked_and_keeps_the_persons_box_for_the_rest(tmp_path):
    done, found = find(tmp_path, far_off(), plan_box_mm=list(WALLS))
    assert done.returncode == 0, done.stderr
    got = json.loads(found.read_text())
    assert got["scale"] == 100 and got["scale_looked_mm"][1] < 76 and all("8301" not in str(t) for t in got["texts"])


def test_the_first_step_stops_before_anything_is_measured(tmp_path):
    done, found = find(tmp_path, Sheet().house(60, 70, 50, dims=50).words(360, 40, "Location plan, scale 1:1250"))
    assert done.returncode != 0 and not found.exists()
    assert "Traceback" not in done.stderr and "1:1250" in done.stderr and "1:50" in done.stderr


def test_the_first_step_goes_on_when_the_person_is_sure(tmp_path):
    def sheet():
        return Sheet().house(60, 70, 50, dims=50).words(360, 280, "1:100")
    done, found = find(tmp_path, sheet(), scale=100)
    assert done.returncode != 0 and "scale_sure" in done.stderr and not found.exists()
    done, found = find(tmp_path, sheet(), scale=100, scale_sure=True)
    assert done.returncode == 0, done.stderr
    assert json.loads(found.read_text())["scale"] == 100 and "4 printed dimensions" in json.loads(found.read_text())["scale_how"]


def test_the_first_step_goes_on_by_the_users_scale_and_keeps_the_words(tmp_path):
    done, found = find(tmp_path, Sheet().house(60, 70, 100).words(360, 280, "1:50 @ A1"), scale=100)
    assert done.returncode == 0, done.stderr
    got = json.loads(found.read_text())
    assert got["scale"] == 100 and "settings" in got["scale_how"]


def test_the_roof_step_reads_the_roof_plans_own_scale_and_else_stops_with_the_question(tmp_path):
    pytest.importorskip("numpy")

    def look(title, **plan):
        Sheet().house(60, 70, 50).words(80, 250, title).words(360, 280, "Section 1:20").save(tmp_path / "roof.pdf")
        (tmp_path / "job.json").write_text(json.dumps({"plan": {"pdf": str(tmp_path / "roof.pdf"), "page": 0, "box": list(BOX), "name": "roof", **plan}, "sheets": []}))
        code = "import sys, pathlib; sys.path.insert(0, 'proto/w1330'); import roof; print(roof.Job(pathlib.Path(sys.argv[1])).scale)"
        return subprocess.run([sys.executable, "-c", code, str(tmp_path / "job.json")], capture_output=True, text=True, check=False, cwd=STEP.parents[2])
    assert look("Roof plan 1:50").stdout.strip() == "50"
    assert "the roof plan has no scale" in look("1:50").stderr and "scale_id" in look("1:50").stderr
    assert look("1:50", scale_id="S1").stdout.strip() == "50"
    assert "scale_sure" in look("Roof plan 1:50", scale=100).stderr
    assert look("Roof plan 1:50", scale=100, scale_sure=True).stdout.strip() == "100"


# ---- two lengths, and lengths written with an m (W1.360) ---------------------------------------------------------------------------------------

def upright(sheet, x, y, long, number):
    """A dimension up the drawing, `long` in paper mm, its number beside it."""
    sheet.line((x, y), (x, y + long))
    for e in (y, y + long):
        sheet.line((x - 1, e + 1), (x + 1, e - 1))
    return sheet.words(x + 1, y + long / 2, number, 6)


def plan(across="8301", up="10.5m", scale=100, box=BOX):
    """A plan on a sheet that prints 1:50, 1:100 and 1:1250: one length along it and one up it."""
    sheet = Sheet().words(360, 260, "1:50").words(360, 270, "1:100").words(360, 280, "1:1250").house(60, 80, 100)
    if across:
        sheet.chain(70, 74, [(8301 / scale, across)])
    return upright(sheet, 52, 80, 10486 / scale, up) if up else sheet


def test_two_lengths_that_agree_pick_among_the_printed_scales_and_the_words_say_two(tmp_path):
    got = scale_on(plan(), tmp_path)
    assert (got.scale, got.known) == (100, "checked") and "2 printed dimensions alone" in got.how, got.how


@pytest.mark.parametrize("sheet", [
    lambda: plan(up=None), lambda: plan(across=None),                                     # one never picks
    lambda: plan(across=None).chain(70, 74, [(104.86, "10.5m")]),                         # the same length twice is one
    lambda: plan(scale=75), lambda: plan(scale=200),                                      # they agree on a scale nobody prints
    lambda: plan(up=None).chain(70, 68, [(100, "5000")]),                                 # one says 1:100, the other 1:50
    lambda: plan(across=None, up=None).chain(70, 74, [(4, "0.4m"), (6, "0.6m"), (8, "0.8m")]),          # so short that the rounding fits more than one scale
    lambda: plan(across=None).words(100, 74, "8301"), lambda: plan(up=None).words(45, 130, "10.5m"),    # a number on no line: a note, a level
    lambda: plan(up=None).words(90, 100, "min 10.5m to the boundary")])
def test_what_two_lengths_do_not_settle_is_still_asked(tmp_path, sheet):
    got = scale_on(sheet(), tmp_path)
    assert got.scale is None and "scale_id" in got.how, got.how


def test_a_level_written_10_5m_is_no_length(tmp_path):
    sheet = plan(up=None)
    sheet.line((45, 120), (56, 120))
    sheet.line((50, 120), (48, 117), (52, 117), (50, 120))
    assert scale_on(sheet.words(46, 116, "10.5m"), tmp_path).scale is None


def test_a_neighbours_two_lengths_do_not_pick_this_drawings_scale(tmp_path):
    box = (55, 75, 200, 175)
    beside = upright(upright(plan(across=None, up=None), 206, 80, 60, "3000"), 212, 80, 84, "4200")               # the next plan's, at 1:50, up both
    assert scale_on(beside, tmp_path, box).scale is None
    ours = upright(plan(up=None), 52, 80, 104.86, "10.5m")
    assert scale_on(ours, tmp_path, box).scale == 100                                                              # just outside the box, one each way


def test_the_next_plans_length_is_not_counted_with_this_drawings_two(tmp_path):
    sheet = upright(plan(), 215, 80, 104.86, "10.5m")                                          # 15 mm outside the box
    assert "2 printed dimensions alone" in scale_on(sheet, tmp_path, (45, 60, 200, 190)).how


@pytest.mark.parametrize("sheet", [
    lambda: plan().chain(70, 130, [(30, "1500"), (32, "1600"), (34, "1700")]),                                    # three short ones say 1:50
    lambda: plan().chain(70, 130, [(30, "1500")]),
    lambda: upright(plan(across=None, up=None).chain(70, 74, [(30, "1500")]), 52, 80, 36, "1800"),                # they agree on 1:50, both under 2 m
    lambda: upright(plan(across=None, up=None).chain(70, 74, [(1.76, "2200")]), 52, 80, 2.0, "2500")])           # they agree on 1:1250, on 2 mm of paper
def test_short_lengths_never_pick_but_speak_against(tmp_path, sheet):
    assert scale_on(sheet(), tmp_path).scale is None


def test_the_two_must_be_long_on_paper_too(tmp_path):
    sheet = Sheet().words(360, 260, "1:200").words(360, 280, "1:50").house(60, 80, 200).chain(70, 74, [(12, "2400")])
    assert scale_on(upright(sheet, 52, 80, 14, "2800"), tmp_path).scale is None


def test_a_length_with_an_m_fits_within_its_rounding(tmp_path):                                # 3.54 m printed "3.5m": 0.4 mm off, over 1% and under 5 cm
    two = Sheet().words(360, 260, "1:50").words(360, 280, "1:100").house(60, 80, 100).chain(70, 74, [(35.4, "3.5m")])
    got = scale_on(upright(two, 52, 80, 25.4, "2.5m"), tmp_path)
    assert got.scale == 100 and "2 printed dimensions alone" in got.how, got.how
    three = Sheet().words(360, 280, "1:100").house(60, 80, 100).chain(70, 74, [(35.4, "3.5m"), (25.4, "2.5m"), (45.0, "4.5m")])
    assert "3 printed dimensions" in scale_on(three, tmp_path).how


def test_an_unfitting_length_up_the_side_does_not_vouch_for_two_of_the_next_drawings(tmp_path):
    sheet = plan(across=None, up=None).chain(70, 66, [(60, "3000"), (84, "4200")])                                 # the plan above, at 1:50
    assert scale_on(upright(sheet, 52, 80, 104.86, "7777"), tmp_path, (55, 75, 200, 175)).scale is None


@pytest.mark.parametrize("numbers", [("3.5m", "3500"), ("3500", "3.5m")])
def test_the_same_length_written_both_ways_keeps_each_its_own_rounding(tmp_path, numbers):
    sheet = Sheet().house(60, 80, 100).words(360, 280, "1:100").chain(60, 74, [(35.4, numbers[0]), (35.4, numbers[1]), (23.0, "2300")])
    assert "not checked" in scale_on(sheet, tmp_path).how                                      # "3500" on 35.4 mm is none of three: 1.1% off, and it has no 5 cm


def test_lengths_with_an_m_count_among_three(tmp_path):
    sheet = upright(Sheet().house(60, 80, 100).chain(70, 74, [(83, "8.3m"), (30, "3.0m")]), 52, 80, 104.86, "10.5m").words(360, 280, "1:100")
    got = scale_on(sheet, tmp_path)
    assert got.known == "checked" and "3 printed dimensions" in got.how, got.how


def arrows(sheet, x, y, long, number, axis=0, head=2.0):
    """A dimension between two filled arrow heads, its line stopping at their backs, along the drawing or up it."""
    turn = (lambda p: p) if axis == 0 else (lambda p: (p[1], p[0]))
    a, b = (x, y) if axis == 0 else (y, x)
    sheet.line(turn((a + head, b)), turn((a + long - head, b)))
    for tip, back in ((a, a + head), (a + long, a + long - head)):
        pts = [turn(p) for p in ((tip, b), (back, b - 0.35), (back, b + 0.35), (tip, b))]
        sheet.page.draw_polyline([tuple(v * sheet.mm for v in p) for p in pts], color=(0, 0, 0), fill=(0, 0, 0), width=0)
    return sheet.words(*((x + long / 2 - 3, y - 1) if axis == 0 else (x + 1, y + long / 2)), number, 6)


def swing(sheet, cx, cy, r=9.0):
    """A gate drawn open: its curve in short strokes, across whatever is there."""
    sheet.line(*[(cx + r * math.sin(math.radians(t)), cy - r * math.cos(math.radians(t))) for t in range(0, 91, 5)])
    return sheet


def test_a_gates_swing_across_a_dimension_line_does_not_end_it(tmp_path):
    sheet = Sheet().words(360, 260, "1:50").words(360, 270, "1:100").words(360, 280, "1:1250").house(60, 80, 100)
    swing(arrows(arrows(sheet, 60, 74, 83.0, "8.3m"), 52, 80, 105.0, "10.5m", axis=1), 60, 80)
    got = scale_on(sheet, tmp_path)
    assert (got.scale, got.known) == (100, "checked") and "2 printed dimensions alone" in got.how, got.how


def test_a_chain_of_arrows_is_still_one_length_between_each_two_tips(tmp_path):
    sheet = Sheet().words(360, 280, "1:100").house(60, 80, 100)
    for x, n, number in ((60, 23.5, "2350"), (83.5, 28.0, "2800"), (111.5, 37.5, "3750")):
        arrows(sheet, x, 74, n, number)
    assert "3 printed dimensions" in scale_on(sheet, tmp_path).how


def test_heads_never_take_away_what_the_lines_between_them_prove(tmp_path):
    """Four lengths short by their heads agree; between the tips three fit, one line has no head at its ends, and two small numbers speak against."""
    sheet = Sheet().words(360, 260, "1:50").words(360, 280, "1:100").house(60, 80, 100)
    for x, n, number in ((60, 20.0, "2000"), (80, 60.0, "6000"), (140, 17.0, "1700")):
        arrows(sheet, x, 74, n, number, head=1.25)
        for back in (x + 1.25, x + n - 1.25):
            sheet.line((back - 0.4, 74.4), (back + 0.4, 73.6))                                # where the line meets the head's back
    sheet.line((52, 70), (52, 150))
    for y in (91.25, 133.75):                                                                  # 45 mm less its two heads
        sheet.line((51, y + 1), (53, y - 1))
    sheet.words(53, 112, "4500", 6)
    sheet.chain(62, 178, [(22.0, "1900"), (22.0, "1900")])
    got = scale_on(sheet, tmp_path, (58, 79, 170, 170))
    assert (got.scale, got.known) == (100, "checked"), got.how


def test_arrows_that_are_not_at_both_ends_of_the_line_do_not_take_its_ticks_away(tmp_path):
    sheet = Sheet().words(360, 280, "1:100").house(60, 80, 100).chain(60, 74, [(23.5, "2350"), (28.0, "2800"), (37.5, "3750")])
    for tip in (60.0, 88.0):                                                                   # two heads of leaders that end on the line, one at its end
        pts = [(tip, 74), (tip + 2, 73.65), (tip + 2, 74.35), (tip, 74)]
        sheet.page.draw_polyline([tuple(v * sheet.mm for v in p) for p in pts], color=(0, 0, 0), fill=(0, 0, 0), width=0)
    assert scale_on(sheet, tmp_path).scale == 100


def far_off(sheet=None, x=60, up=True):
    """A plan whose two lengths stand 24 mm off its walls, on a sheet that prints several scales. Its walls are in WALLS."""
    sheet = (sheet or Sheet().words(360, 260, "1:50").words(360, 270, "1:100").words(360, 280, "1:1250")).house(x, 100, 100).chain(x, 76, [(83.01, "8301")])
    for e in (x, x + 83.01):
        sheet.line((e, 78), (e, 98))                                                           # the thin lines from the walls out to the length
    if up:
        upright(sheet, x - 24, 100, 86, "8600")
        for y in (100, 186):
            sheet.line((x - 22, y), (x - 2, y))
    return sheet


WALLS = (62, 102, 182, 184)


def test_the_scale_is_looked_for_as_far_as_the_drawing_reaches(tmp_path):
    got = scale_on(far_off(), tmp_path, WALLS)
    assert (got.scale, got.known) == (100, "checked") and "2 printed dimensions alone" in got.how, got.how
    assert got.looked[0] < 40 and got.looked[1] < 76 and got.looked[2] >= 182 and got.looked[3] >= 184           # what was looked at, for a person to see


def test_a_box_whose_own_lines_prove_its_scale_is_not_made_larger(tmp_path):
    got = scale_on(Sheet().house(60, 70, 50, dims=50).words(360, 280, "1:50 @ A3"), tmp_path)
    assert got.known == "checked" and got.looked == BOX


def test_a_neighbour_with_white_between_stays_out(tmp_path):
    sheet = far_off(up=False).house(230, 100, 100).chain(230, 76, [(60.0, "3000"), (84.0, "4200")])               # the next one's lengths say 1:50
    got = scale_on(sheet, tmp_path, WALLS)
    assert got.scale is None and got.looked[2] < 228, (got.how, got.looked)


def test_a_title_that_stands_apart_is_the_drawings_own(tmp_path):
    sheet = Sheet().words(300, 260, "Location plan 1:1250").house(60, 80, 100).words(62, 193, "Ground floor plan 1:100", 9)
    assert scale_on(sheet, tmp_path, (62, 82, 182, 160)).scale == 100


@pytest.mark.parametrize("second", [
    lambda s: s.house(60, 80, 100).words(70, 252, "Section A-A 1:50", 9),
    lambda s: s.house(60, 80, 100, dims=100).chain(60, 192, [(47, "2350"), (56, "2800"), (21, "1050")])])
def test_an_extent_that_holds_drawings_of_two_scales_asks(tmp_path, second):
    sheet = second(Sheet().words(360, 260, "1:50").words(360, 270, "1:100").words(62, 180, "Ground floor plan 1:100", 9))
    sheet.line((58, 72), (58, 250))                                                            # one line runs down past both
    got = scale_on(sheet.house(60, 200, 200), tmp_path, (75, 95, 170, 230))
    assert got.scale is None and "two scales" in got.how, got.how


def test_the_question_of_two_scales_ends_with_a_persons_answer(tmp_path):
    def sheet():
        two = Sheet().words(360, 260, "1:50").words(360, 270, "1:100").house(60, 80, 100).words(62, 180, "Ground floor plan 1:100", 9)
        two.line((58, 72), (58, 250))
        return two.house(60, 200, 200).words(70, 252, "Section A-A 1:50", 9)
    assert scale_on(sheet(), tmp_path, (75, 95, 170, 230)).scale is None
    assert scale_on(sheet(), tmp_path, (75, 95, 170, 230), told=100).scale == 100
    assert scale_on(sheet(), tmp_path, (75, 95, 170, 230), pick="S3").scale is not None


def test_a_box_drawn_round_two_drawings_of_two_scales_asks_though_one_has_more_lengths(tmp_path):
    sheet = Sheet().words(360, 260, "1:50").words(360, 270, "1:100").house(60, 80, 100, dims=100).chain(200, 74, [(47, "2350"), (56, "2800")])
    got = scale_on(sheet, tmp_path)
    assert got.scale is None and "two scales" in got.how, got.how


def test_short_numbers_that_fit_another_scale_by_chance_are_no_second_drawing(tmp_path):
    sheet = Sheet().words(360, 260, "1:50").words(360, 270, "1:100").house(60, 80, 100).words(62, 180, "Ground floor plan 1:100", 9)
    sheet.chain(70, 74, [(23.5, "2350"), (28.0, "2800")]).chain(130, 74, [(3.0, "150"), (3.4, "170"), (3.8, "190")])
    sheet.line((58, 72), (58, 170))
    assert scale_on(sheet, tmp_path, (75, 115, 170, 160)).scale == 100


def test_a_box_drawn_inside_a_drawing_does_not_hide_its_size_from_a_far_off_bar(tmp_path):
    sheet = Sheet().house(60, 40, 100).bar(330, 270, 200, 10).words(330, 280, "1:200 @ A3")                       # 8.6 m high and drawn at 1:100; with its gable 11 m
    sheet.line((60, 40), (122, 16), (184, 40))
    assert scale_on(sheet, tmp_path, (64, 44, 180, 122), kind="elevation").scale is None


def test_the_groups_on_a_page_leave_its_frame_out(tmp_path):
    from bim.reader.job.extent import groups
    sheet = Sheet().house(60, 80, 100)
    sheet.line((5, 5), (415, 5), (415, 292), (5, 292), (5, 5))
    assert [tuple(round(v) for v in g) for g in groups(sheet.save(tmp_path / "s.pdf"), 0)] == [(60, 80, 184, 166)] or groups(tmp_path / "s.pdf", 0)[0][2] < 190


# ---- a good scale is not doubted, and a bad one still stops (W1.480) ---------------------------------------------------------------------------

def rule(sheet, x, y, scale, upto=5, put="above", kind="line", texts=None):
    """A drawn bar from (x, y) with a mark for each metre. `put`: where its numbers stand: over their marks, under them, or beside them: the first to
    the left of its mark, the others to the right. `kind`: one line with ticks, a line in pieces, blocks, thick strokes, or two rows of blocks."""
    pymupdf = pytest.importorskip("pymupdf")
    k, mm = 1000 / scale, sheet.mm
    at = [x + m * k for m in range(upto + 1)]

    def block(a, b, y0, y1, fill):
        sheet.page.draw_rect(pymupdf.Rect(a * mm, y0 * mm, b * mm, y1 * mm), color=(0, 0, 0), fill=fill, width=0.2)
    if kind == "line":
        sheet.line((at[0], y), (at[-1], y))
    if kind in ("line", "pieces"):
        for v in at:
            sheet.line((v, y - 1), (v, y + 1))
    if kind == "pieces":
        for a, b in pairwise(at):
            sheet.line((a, y), ((a + b) / 2, y), (b, y))
    for i, (a, b) in enumerate(pairwise(at)):
        if kind == "blocks":
            block(a, b, y - 1, y + 1, (0, 0, 0) if i % 2 else None)
        if kind == "strokes" and i % 2 == 0:
            sheet.page.draw_line((a * mm, y * mm), (b * mm, y * mm), width=4)
        if kind == "two rows":
            block(a, b, y - 1.5 * (i % 2), y + 1.5 * (1 - i % 2), (0, 0, 0))
    for i, v in enumerate(at):
        text = (texts or [*map(str, range(upto)), f"{upto}M"])[i]
        wide = pymupdf.get_text_length(text, fontsize=5) / mm
        across = {"above": v - wide / 2, "under": v - wide / 2, "beside": v - wide - 0.8 if i == 0 else v + 0.8, "right": v + 0.4}[put]
        sheet.words(across, {"above": y - 2.5, "under": y + 4.5, "beside": y - 1.6, "right": y - 1.6}[put], text, 5)
    return sheet


KINDS = ("line", "pieces", "blocks", "strokes", "two rows")


@pytest.mark.parametrize("put", ["above", "under", "beside", "right"])
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("scale", [50, 100, 98.7])
def test_a_bar_is_measured_on_its_drawn_marks_wherever_its_numbers_stand(tmp_path, put, kind, scale):
    from bim.reader.job.level_sheet import read_level_sheet
    from bim.reader.job.scale_check import scale_bars
    pdf = rule(Sheet(), 60, 240, scale, put=put, kind=kind).save(tmp_path / "s.pdf")
    assert scale_bars(read_level_sheet(pdf, 0, None, None, "")) == [scale]


@pytest.mark.parametrize("texts", [["0", "1", "2", "3", "4", "5M"], ["0", "1", "2", "3", "4", "5 metres"], ["0m", "1m", "2m", "3m", "4m", "5m"]])
def test_a_plan_whose_bar_has_its_numbers_beside_its_marks_is_read_with_no_question(tmp_path, texts):         # P-020's fault: 53.8 mm between the numbers, 50.0 on the bar
    got = scale_on(rule(Sheet().house(60, 70, 100).words(360, 280, "1:100 @ A3"), 60, 240, 100, put="beside", texts=texts), tmp_path)
    assert (got.scale, got.known) == (100, "checked"), got.how


def test_marks_that_fit_two_scales_are_no_marks(tmp_path):                                  # a bar of 2 m, a tick each 0.1 m: 18, 20 and 22 mm all fit
    sheet = rule(Sheet().house(60, 70, 100).words(360, 280, "1:100 @ A3"), 60, 240, 100, upto=2, texts=["0", "1", "2"])
    for i in range(-3, 24):
        sheet.line((60 + i, 239.5), (60 + i, 240))
    got = scale_on(sheet, tmp_path)
    assert (got.scale, got.known) == (100, "stated") and "read by its numbers alone, says about 1:100, and that proves nothing" in got.how, got.how


def hatched(sheet, x0, x1, y0, y1, step=1.0, slope=0.0):
    x = x0
    while x < x1:
        sheet.line((x, y0), (x + slope, y1))
        x += step
    return sheet


@pytest.mark.parametrize("step, slope", [(0.5, 0.0), (1.0, 0.0), (1.7, 0.0), (1.0, 5.0)])
def test_a_bar_in_thick_hatching_at_a_wrong_printed_scale_still_asks(tmp_path, step, slope):
    for true, said in ((50, 100), (125, 100), (200, 100)):
        sheet = rule(Sheet().house(60, 70, true).words(360, 280, f"1:{said} @ A3"), 60, 245, true)
        got = scale_on(hatched(sheet, 52, 175, 240, 248, step, slope), tmp_path)
        assert got.scale is None, got.how


# the middles of a bar's numbers may stop the run, never prove a scale

def numbers(true, *said, **more):
    """A bar of which only the numbers are drawn."""
    sheet = Sheet().house(60, 70, true, **more).bar(60, 240, true, 5, marks=False)
    for i, w in enumerate(said):
        sheet.words(360, 260 + 10 * i, w)
    return sheet


def test_a_bar_with_no_marks_drawn_is_used_with_the_printed_scale_but_proves_nothing(tmp_path):
    for true in (100, 97):                                                                     # 3% off looks the same by the middles
        got = scale_on(numbers(true, "1:100 @ A3"), tmp_path)
        assert (got.scale, got.known) == (100, "stated") and "; not checked" in got.how and "proves nothing" in got.how, got.how


@pytest.mark.parametrize("marks", [True, False])
def test_the_bar_of_the_blind_test_is_read_on_its_marks_and_asks_without_them(tmp_path, marks):          # 53.8 mm between the middles of 0 and 5M, 50 mm on the bar
    sheet = Sheet().house(60, 70, 100).words(360, 280, "1:100 @ A3")
    for x, text in ((57.8, "0"), (79.5, "2"), (89.5, "3"), (110.8, "5M")):
        sheet.words(x, 240, text, 5)
    if marks:
        sheet.line((60, 242), (110, 242))
        for x in (60, 80, 90, 110):
            sheet.line((x, 241), (x, 242))
    got = scale_on(sheet, tmp_path)
    if marks:
        assert (got.scale, got.known) == (100, "checked"), got.how
    else:
        assert got.scale is None and "read by its numbers alone, says 1:9" in got.how and "1:100" in got.how, got.how


def test_no_scale_printed_and_only_the_middles_asks_and_names_what_they_say(tmp_path):
    got = scale_on(numbers(100), tmp_path)
    assert got.scale is None and "says about 1:100, which proves nothing" in got.how and got.how.count("?") == 1, got.how
    got = scale_on(numbers(100), tmp_path, told=100)
    assert (got.scale, got.known) == (100, "given") and "not checked" in got.how, got.how
    got = scale_on(Sheet().house(60, 70, 100).bar(60, 240, 100), tmp_path)                      # on its marks: used
    assert (got.scale, got.known) == (100, "checked"), got.how


def test_the_middles_against_the_printed_scale_stop_as_they_did(tmp_path):
    got = scale_on(numbers(50, "1:100 @ A3"), tmp_path)
    assert got.scale is None and "1:50" in got.how and "1:100" in got.how, got.how
    by_a_person(scale_on(numbers(50, "1:100 @ A3"), tmp_path, told=100), 100, "1:50")


def test_the_middles_do_not_pick_among_printed_scales(tmp_path):
    got = scale_on(numbers(100, "1:100", "1:50"), tmp_path)
    assert got.scale is None and "scale_id" in got.how, got.how


@pytest.mark.parametrize("put", ["above", "beside"])
def test_a_drawn_bar_at_another_scale_than_the_printed_one_still_stops(tmp_path, put):
    for true, said in ((50, 100), (100, 50), (200, 100), (125, 100), (100, 125)):
        got = scale_on(rule(Sheet().house(60, 70, true).words(360, 280, f"1:{said} @ A3"), 60, 245, true, put=put), tmp_path)
        assert got.scale is None and f"1:{true}" in got.how and f"1:{said}" in got.how, got.how


@pytest.mark.parametrize("second", ["marks", "numbers"])
def test_two_bars_of_two_scales_prove_nothing_though_one_has_no_marks(tmp_path, second):
    sheet = rule(Sheet().house(60, 70, 100).words(360, 280, "1:100 @ A3"), 60, 240, 100)
    got = scale_on(rule(sheet, 200, 240, 50) if second == "marks" else sheet.bar(200, 240, 50, marks=False), tmp_path)
    assert (got.scale, got.known) == (100, "stated"), got.how


# round furniture

def corner(sheet, cx, cy, r, turn, sides):
    """A quarter circle round (cx, cy) with a straight side running on from each end of it."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def at(p):
        return cx + p[0] * c - p[1] * s, cy + p[0] * s + p[1] * c
    arc = [(r * math.sin(math.radians(t)), -r * math.cos(math.radians(t))) for t in range(0, 91, 9)]
    sheet.line(*map(at, [(-sides, -r), *arc, (r, sides)]))
    return sheet


def sofa(sheet, x, y, scale, wide=2.0, deep=0.9, r=0.35, arms=True):
    """A sofa with round corners at its back, and arms as thick as the corners are round: their inner lines pass through the corners' middles."""
    k = 1000 / scale
    x1, y1, r = x + wide * k, y + deep * k, r * k
    left = [(x + r - r * math.sin(math.radians(t)), y + r - r * math.cos(math.radians(t))) for t in range(0, 91, 9)]
    sheet.line((x1, y1), (x, y1), *left[::-1], *[(x1 + x - a, b) for a, b in left], (x1, y1))
    if arms:
        sheet.line((x + r, y), (x + r, y1))
        sheet.line((x1 - r, y), (x1 - r, y1))
    return sheet


def chair(sheet, x, y, scale, size=0.8, r=0.38):
    """A desk chair: a square with four round corners, hardly a side between them."""
    k = 1000 / scale
    a, r = size * k, r * k
    pts = []
    for n, (cx, cy) in enumerate(((x + a - r, y + r), (x + a - r, y + a - r), (x + r, y + a - r), (x + r, y + r))):
        pts += [(cx + r * math.sin(math.radians(t + 90 * n)), cy - r * math.cos(math.radians(t + 90 * n))) for t in range(0, 91, 9)]
    sheet.line(*pts, pts[0])
    return sheet


@pytest.mark.parametrize("arms", [False, True])
@pytest.mark.parametrize("proof", ["bar", "lengths", None])
def test_round_furniture_raises_no_doubt_on_a_scale_that_something_proves(tmp_path, arms, proof):
    sheet = Sheet().house(60, 70, 100, dims=100 if proof == "lengths" else None).words(360, 280, "1:100 @ A3")
    if proof == "bar":
        sheet.bar(60, 240, 100)
    chair(sofa(sofa(sheet, 70, 80, 100, arms=arms), 100, 100, 100, r=0.4, arms=arms), 150, 120, 100)
    corner(corner(sheet, 90, 140, 3.5, 0, 6), 120, 140, 3.2, 180, 6)
    got = scale_on(sheet, tmp_path)
    if proof:
        assert (got.scale, got.known) == (100, "checked"), got.how
    else:                                                                                      # it says why, and calls no sofa a door
        assert got.scale is None and "nothing in the drawing proves it" in got.how and "door" not in got.how, got.how
        by_a_person(scale_on(sheet, tmp_path, told=100), 100, "nothing in the drawing proves it")


def framed_door(sheet, x, y, scale, leaf=0.8, thick=0.0):
    """A door in a wall 0.1 m thick: its curve ends on the jamb, whose line runs on through the wall; its leaf a line, or a thin box."""
    k = 1000 / scale
    r, t = leaf * k, 0.1 * k
    sheet.line((x, y + t), (x, y), (x - 3, y))
    sheet.line((x + r + 3, y), (x + r, y), (x + r, y + t))
    sheet.line(*[(x + r * math.sin(math.radians(a)), y - r * math.cos(math.radians(a))) for a in range(0, 91, 9)])
    if thick:
        sheet.line((x, y), (x, y - r), (x - thick * k, y - r), (x - thick * k, y), (x, y))
    else:
        sheet.line((x, y), (x, y - r))
    return sheet


@pytest.mark.parametrize("said, true", [(100, 50), (50, 100)])
@pytest.mark.parametrize("thick", [0.0, 0.044])
def test_real_doors_at_a_wrong_scale_still_stop_with_furniture_beside_them(tmp_path, said, true, thick):
    sheet = Sheet().house(60, 70, true).words(360, 280, f"1:{said} @ A3")
    for i in range(4):
        framed_door(sheet, 70 + i * 25, 120, true, thick=thick)
    sofa(sheet, 70, 140, true)
    got = scale_on(sheet, tmp_path)
    assert got.scale is None and "4 doors would be" in got.how, got.how


@pytest.mark.parametrize("true, said, sofas, seat, doors", [                                  # found among 1,200 drawn by chance: only the furniture spoke against them
    (194, 200, ((0.3, False), (0.2, True), (0.4, True)), 0.3, 0), (101.3, 125, ((0.35, True),), 0.3, 0), (121.25, 125, ((0.3, True), (0.4, False)), 0.38, 0),
    (50, 75, ((0.4, True),), 0.3, 3), (50, 75, ((0.35, False), (0.35, False), (0.4, False)), 0.3, 0), (48.5, 50, ((0.2, False), (0.35, True), (0.3, False)), 0.38, 0),
    (197.4, 200, ((0.2, False), (0.4, True), (0.3, False)), 0.3, 0), (76.5, 75, ((0.4, True), (0.2, False), (0.4, False)), 0.3, 0),
    (123.375, 125, ((0.2, False), (0.35, False), (0.35, False)), 0.38, 0)])
def test_a_wrong_scale_that_only_furniture_spoke_against_still_asks(tmp_path, true, said, sofas, seat, doors):
    k = 1000 / true
    sheet = Sheet().house(60, 70, true).words(360, 280, f"1:{said} @ A3")
    for i, (r, arms) in enumerate(sofas):
        sofa(sheet, 62 + i * 3 * k, 70 + 5 * k, true, r=r, arms=arms)
    chair(sheet, 62, 70 + 7 * k, true, r=seat)
    for i in range(doors):
        framed_door(sheet, 62 + i * 2.3 * k, 70 + 4 * k, true, leaf=0.7, thick=0.044)
    got = scale_on(sheet, tmp_path)
    assert got.scale is None and got.how.count("?") == 1, got.how


# a sheet a little off its printed scale

OFF = 98.69


def test_dimensions_a_little_off_the_printed_scale_stop_and_ask(tmp_path):
    got = scale_on(Sheet().house(60, 70, OFF, dims=OFF).words(360, 280, "1:100 @ A3"), tmp_path)
    assert got.scale is None and "1:98.7" in got.how and "1:100" in got.how and got.how.count("?") == 1, got.how


def many(true, misread=0, said=("1:100 @ A3",), count=19, up=True, tall=None, x=60, bar=True):
    """A plan with a bar and `count` lengths at its true scale, some of them up it, and some that read 2% shorter than they are drawn. `tall`: the scale up the page."""
    sheet = Sheet().house(x, 90, true)
    for i, w in enumerate(said):
        sheet.words(360, 262 + 9 * i, w)
    sizes = [2100, 2650, 3150, 2400, 1900, 3300, 2050, 2950, 3600, 1750, 2250, 2800, 3400, 2150, 2550, 3050, 1850, 2700, 2000][:count]
    upward, along = (sizes[::4], [n for i, n in enumerate(sizes) if i % 4]) if up else ([], sizes)
    for i in range(0, len(along), 4):
        sheet.chain(x, 55 + 7 * i / 4, [(n / true, n) for n in along[i:i + 4]])
    y = 92
    for n in upward:
        upright(sheet, x - 8, y, n / (tall or true), str(n))
        y += n / (tall or true) + 4
    if misread:
        sheet.chain(x, 205, [(n / 96.7, n) for n in (3100, 2450, 3700)[:misread]])
    return sheet.bar(x, 222, true) if bar else sheet


def as_measured(got, count, scale=98.7):
    assert (got.scale, got.known) == (scale, "checked"), got.how
    assert f"; the sheet prints 1:100. {count} printed sizes say 1:{scale:g}, so we measure at 1:{scale:g}" in got.how, got.how


@pytest.mark.parametrize("misread", [0, 3])
def test_many_lengths_that_agree_are_measured_at_the_scale_they_say_and_it_is_said(tmp_path, misread):
    as_measured(scale_on(many(OFF, misread), tmp_path), 19)
    got = scale_on(many(100, misread), tmp_path)
    assert (got.scale, got.known) == (100, "checked") and "so we measure" not in got.how, got.how


@pytest.mark.parametrize("sheet", [
    lambda: many(OFF, count=5),                                                                # too few
    lambda: many(94.4), lambda: many(106.2),                                                   # over 5% off
    lambda: many(OFF, up=False),                                                               # all one way
    lambda: many(OFF, tall=100.2),                                                             # the page is pulled one way
    lambda: many(OFF, count=10, misread=3),                                                    # 10 of 13
    lambda: many(OFF, bar=False),                                                              # no bar says the same
    lambda: many(OFF, bar=False).bar(60, 222, OFF, marks=False),                               # only the numbers of one
    lambda: many(OFF, bar=False).bar(60, 225, 100),                                            # a bar on its marks says 1:100
    lambda: many(OFF).bar(200, 225, 100)])                                                     # one says the same, and another does not
def test_anything_less_asks_and_names_both(tmp_path, sheet):
    got = scale_on(sheet(), tmp_path)
    assert got.scale is None and "1:100" in got.how and got.how.count("?") == 1, got.how


@pytest.mark.parametrize("scale, heads", [(100, 0.3), (100, 0.5), (50, 0.8), (200, 0.1), (200, 0.3)])
def test_many_lengths_short_by_their_arrow_heads_never_give_a_wrong_scale(tmp_path, scale, heads):      # by their middle one 2 to 4% off, and near enough to each other
    sheet = Sheet((594, 420)).words(500, 400, f"1:{scale} @ A2").house(80, 160, 100)
    sizes = [2000, 2650, 3150, 2400, 2200, 3300, 2050, 2950, 3600, 2750, 2250, 2800]
    for up in (False, True):
        for i, n in enumerate(sizes[up::2]):
            a, b = (80, 100)[up] + (i % 3) * (75 if scale == 50 else 40), (120, 40)[up] + 9 * (i // 3)
            ends = [a + heads, a + n / scale - heads]
            turn = (lambda x, y: (y, x)) if up else (lambda x, y: (x, y))
            sheet.line(turn(ends[0], b), turn(ends[1], b))
            for e in ends:
                sheet.line(turn(e - 0.7, b + 0.7), turn(e + 0.7, b - 0.7))
            x, y = turn(a + n / scale / 2, b)
            sheet.words(x + (1 if up else -3), y - (0 if up else 1), str(n), 6)
    got = scale_on(sheet, tmp_path, (20, 20, 480, 390))
    assert got.scale in (None, scale) and "so we measure" not in got.how, got.how


def test_many_lengths_and_a_bar_with_no_scale_printed(tmp_path):
    got = scale_on(many(100, said=()), tmp_path)
    assert (got.scale, got.known) == (100, "checked") and "no scale printed" in got.how, got.how
    got = scale_on(many(OFF, said=()), tmp_path)                              # nothing printed that it could be a little off
    assert got.scale is None and "1:98.7, which is no usual scale" in got.how, got.how
    assert scale_on(many(OFF, said=()), tmp_path, PLAIN).scale is None


def test_eight_lengths_of_three_sizes_ask(tmp_path):
    sheet = Sheet().house(60, 90, OFF).words(360, 280, "1:100 @ A3")
    sheet.chain(60, 74, [(n / OFF, n) for n in (2100, 2650, 3150, 2100)]).chain(60, 66, [(n / OFF, n) for n in (2650, 3150, 2100)])
    upright(upright(sheet, 52, 92, 2650 / OFF, "2650"), 52, 125, 3150 / OFF, "3150")
    assert scale_on(sheet, tmp_path).scale is None


def test_a_person_who_answers_goes_before_the_scale_the_lengths_say(tmp_path):
    assert scale_on(many(OFF), tmp_path, told=100).scale is None
    by_a_person(scale_on(many(OFF), tmp_path, told=100, sure=True), 100, "1:98.7")
    assert scale_on(many(OFF), tmp_path, told=98.7).scale == 98.7


PLAIN = (200, 75, 345, 195)                                                                    # a floor with no length of its own, beside the one of `many`


def test_a_floor_with_many_lengths_is_measured_at_them_and_the_bare_one_beside_it_asks(tmp_path):
    def sheet(**more):
        return many(OFF, x=50, **more).house(210, 90, OFF)
    as_measured(scale_on(sheet(), tmp_path, (35, 45, 195, 252)), 19)
    got = scale_on(sheet(bar=False), tmp_path, PLAIN)
    assert got.scale is None and "say it is 1:98.7, not 1:100" in got.how and got.how.count("?") == 1, got.how
    for box in ((35, 50, 190, 185), PLAIN):                                                    # too few to go by: both ask
        got = scale_on(sheet(count=5, bar=False), tmp_path, box)
        assert got.scale is None and "1:98.7" in got.how and "1:100" in got.how, got.how


# another drawing may stop a floor, never give it its scale

def dims(sheet, x, y, scale, along=(), up=()):
    """Lengths in rows of four from (x, y), and up the page left of them, true at a scale."""
    for i in range(0, len(along), 4):
        sheet.chain(x, y + 7 * i / 4, [(n / scale, n) for n in along[i:i + 4]])
    for n in up:
        upright(sheet, x - 8, y + 10, n / scale, str(n))
        y += n / scale + 5
    return sheet


TWELVE = (2100, 2650, 3150, 2400, 1900, 3300, 2050, 2950), (2600, 2250, 3400, 1750)


def a1(*others, floor=100, doors=0):
    """A floor of 12.4 x 8.6 m at (200, 200) on an A1 page printed 1:100, at its own scale, and drawings with twelve lengths each at theirs."""
    sheet = Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, floor, doors=doors)
    for i, scale in enumerate(others):
        dims(sheet.house(500, 60 + 230 * i, 100), 500, 30 + 230 * i, scale, *TWELVE)
    return sheet


FLOOR = (190, 190, 330, 295)                                                                   # round that floor at 1:100, with nothing else in it


@pytest.mark.parametrize("others", [(97,), (97, 97), (103,), (96, 98.7)])
def test_a_bare_floor_is_never_given_the_scale_of_the_drawings_beside_it(tmp_path, others):
    got = scale_on(a1(*others), tmp_path, FLOOR)
    assert got.scale is None and "1:100" in got.how and got.how.count("?") == 1, got.how
    by_a_person(scale_on(a1(*others), tmp_path, FLOOR, told=100), 100)
    assert scale_on(a1(100, 100), tmp_path, FLOOR).known == "stated"                           # they all fit: as before, not checked


@pytest.mark.parametrize("floor, doors", [(50, 4), (100, 0), (100, 4), (200, 0)])
@pytest.mark.parametrize("scale", [96, 97, 103])
def test_a_neighbours_lengths_round_the_box_are_not_the_floors_own(tmp_path, floor, doors, scale):
    """Eight over the box and two up its left side, all within 30 mm of it, and the floor truly at another scale: it was "checked" at theirs."""
    k = 1000 / floor
    sheet = Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, floor, doors=doors)
    dims(sheet, 200, 172, scale, TWELVE[0], TWELVE[1][:2])
    got = scale_on(sheet, tmp_path, (195, 195, 205 + 12.4 * k, 205 + 8.6 * k))
    assert got.scale is None and f"1:{scale}" in got.how and "1:100" in got.how, got.how


def test_many_lengths_in_the_box_do_not_pass_over_its_doors(tmp_path):
    """A detail with ten lengths at 1:97 in the box of a plan that is 1:50."""
    sheet = Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 50, doors=4)
    dims(sheet, 215, 300, 97, TWELVE[0], TWELVE[1][:2])
    got = scale_on(sheet, tmp_path, (190, 190, 460, 380))
    assert got.scale is None and "4 doors would be twice as wide as a door" in got.how and got.how.count("?") == 1, got.how


def test_many_lengths_near_one_of_two_printed_scales_ask_unless_the_title_says_which(tmp_path):
    got = scale_on(many(OFF, said=("1:100", "1:50")), tmp_path)
    assert got.scale is None and "1:98.7" in got.how, got.how
    as_measured(scale_on(many(OFF, said=("1:100", "1:50")).words(62, 190, "Ground floor plan 1:100", 9), tmp_path), 19)


def test_lengths_of_its_own_that_fit_the_printed_scale_are_named_beside_what_the_page_says(tmp_path):
    sheet = dims(a1(97), 205, 192, 100, (3500, 4100))
    got = scale_on(sheet, tmp_path, FLOOR)
    assert got.scale is None and "1:97, not 1:100, though 2 of this drawing's own fit 1:100 (3500, 4100)" in got.how, got.how


def test_the_drawings_own_lengths_just_outside_its_box_are_still_its_own(tmp_path):
    sheet = dims(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, OFF), 200, 184, OFF, *TWELVE)
    for x in (200, 300):
        sheet.line((x, 183), (x, 199))                                                         # the thin lines from the walls out to them
    assert scale_on(sheet, tmp_path, (202, 203, 324, 285)).scale is None
    as_measured(scale_on(sheet.bar(700, 500, OFF), tmp_path, (202, 203, 324, 285)), 12)        # a bar elsewhere on the sheet will do


@pytest.mark.parametrize("floor", [50, 98.7, 100, 200])
@pytest.mark.parametrize("scale", [96, 97, 103])
def test_a_detail_with_many_lengths_in_the_box_never_gives_the_floor_its_scale(tmp_path, floor, scale):
    """No door, no bar: nothing but the detail's ten lengths speaks."""
    sheet = Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, floor)
    dims(sheet, 215, 300, scale, TWELVE[0], TWELVE[1][:2])
    got = scale_on(sheet, tmp_path, (190, 190, 460, 390))
    assert got.scale is None and f"({scale}, or 100)" in got.how and got.how.count("?") == 1, got.how
    assert scale_on(sheet, tmp_path, (190, 190, 460, 390), told=scale).scale == scale          # one word ends it


def test_an_own_length_just_outside_the_box_that_fits_the_printed_scale_stops_it_too(tmp_path):
    """The box is drawn on the walls. Round it, joined to them by thin lines, twelve lengths at 1:97 and one that fits 1:100 alone."""
    def sheet(last):
        s = dims(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 97), 200, 184, 97, *TWELVE).bar(700, 500, 97)
        for x in (200, 300):
            s.line((x, 183), (x, 199))
        return s.chain(200, 292, [(last, 4100)]).line((200, 289), (200, 291)) or s
    box = (202, 203, 324, 285)
    got = scale_on(sheet(4100 / 97), tmp_path, box)
    assert got.scale == 97 and "so we measure at 1:97" in got.how, got.how
    got = scale_on(sheet(41.0), tmp_path, box)
    assert got.scale is None and "1 of this drawing's own fits 1:100 (4100)" in got.how, got.how


@pytest.mark.parametrize("off", [2, 9])
@pytest.mark.parametrize("numbers", [(3500, 4100), (4100, 3500)])
def test_own_lengths_just_outside_the_box_stop_a_detail_inside_it(tmp_path, off, numbers):
    """The floor is 1:100. Its own two lengths stand over the box, and in it a detail with ten at 1:97; a loose bar says 1:97 too."""
    sheet = dims(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 100), 205, 195 - off, 100, numbers)
    dims(sheet, 215, 300, 97, TWELVE[0], TWELVE[1][:2]).bar(700, 500, 97)
    got = scale_on(sheet, tmp_path, (195, 195, 460, 390))
    assert got.scale is None and "though 2 of this drawing's own fit 1:100" in got.how and "(97, or 100)" in got.how, got.how


@pytest.mark.parametrize("off", [4, 9])
@pytest.mark.parametrize("across, r", [(215, 6), (225, 9), (235, 9)])
def test_an_own_length_between_arrow_heads_with_a_swing_across_it_stops_a_detail_too(tmp_path, off, across, r):
    """The same with one own length, 80 mm between its heads. A gate's swing cuts its line, so as drawn it is some 50 mm and fits nothing."""
    sheet = Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 100)
    swing(arrows(sheet, 205, 195 - off, 80, "8000"), across, 198 - off, r)
    dims(sheet, 215, 300, 97, TWELVE[0], TWELVE[1][:2]).bar(700, 500, 97)
    got = scale_on(sheet, tmp_path, (195, 195, 460, 390))
    assert got.scale is None and "1 of this drawing's own fits 1:100 (8000)" in got.how and "(97, or 100)" in got.how, got.how


def test_an_own_length_most_of_it_past_the_boxs_edge_stops_a_detail_too(tmp_path):
    """25 of its 40 mm lie outside a box drawn too tight, none of it over 30 mm away."""
    sheet = arrows(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 100), 170, 250, 40, "4000")
    dims(sheet, 215, 300, 97, TWELVE[0], TWELVE[1][:2]).bar(700, 500, 97)
    got = scale_on(sheet, tmp_path, (195, 195, 460, 390))
    assert got.scale is None and "1 of this drawing's own fits 1:100 (4000)" in got.how, got.how


def test_the_answers_a_question_offers_hold_the_printed_scale_near_the_measured_one(tmp_path):
    got = scale_on(many(97, said=("1:50", "1:100")), tmp_path)
    assert got.scale is None and "(97, or 100 or 50)" in got.how, got.how


def test_own_lengths_that_fit_the_printed_scale_stop_a_detail_in_the_same_box(tmp_path):
    sheet = dims(Sheet(A1).words(760, 560, "1:100 @ A1").house(200, 200, 100), 205, 206, 100, (3500, 4100))
    dims(sheet, 215, 300, 97, TWELVE[0], TWELVE[1][:2]).bar(700, 500, 97)
    got = scale_on(sheet, tmp_path, (190, 190, 460, 390))
    assert got.scale is None and "though 2 of this drawing's own fit 1:100 (3500, 4100)" in got.how and "(97, or 100)" in got.how, got.how


@pytest.mark.parametrize("beside", [
    lambda s: s, lambda s: dims(s, 500, 60, 100, *TWELVE), lambda s: dims(s, 500, 60, 97, *TWELVE), lambda s: s.bar(500, 400, 100), lambda s: s.bar(500, 400, 97),
    lambda s: s.bar(500, 400, 100, marks=False), lambda s: dims(s.bar(500, 400, 100), 500, 60, 100, *TWELVE), lambda s: s.words(200, 320, "Ground floor plan 1:100", 9).words(500, 320, "1:50")])
@pytest.mark.parametrize("answer", [{}, {"told": 100}, {"told": 97}, {"told": 100, "sure": True}, {"pick": "S1"}])
def test_checked_is_said_only_where_the_floors_own_lengths_or_bar_prove_it(tmp_path, beside, answer):
    assert scale_on(beside(a1()), tmp_path, FLOOR, **answer).known != "checked"


def test_the_pages_lengths_do_not_hide_what_the_drawing_says_against_them(tmp_path):
    for plain in (lambda s: s.house(210, 90, OFF / 2, doors=4), lambda s: sofa(sofa(s.house(210, 90, OFF), 215, 100, OFF), 215, 130, OFF)):
        got = scale_on(plain(many(OFF, x=50, bar=False)), tmp_path, (200, 75, 470, 275))                  # doors of another scale; and furniture, by which nothing is known
        assert got.scale is None and "1:98.7, not 1:100" in got.how and got.how.count("?") == 1, got.how


def test_the_pages_lengths_at_quite_another_scale_stop_a_drawing_that_proves_nothing(tmp_path):
    got = scale_on(many(75, x=50, bar=False).house(230, 90, 100), tmp_path, (220, 80, 360, 185))
    assert got.scale is None and "1:75, not 1:100" in got.how, got.how


def beside(floors, bar=None):
    """Drawings of 12.4 x 8.6 m in a row on an A1 page printed 1:100, each at its scale, with its four lengths or none."""
    sheet = Sheet(A1).words(760, 560, "1:100 @ A1")
    for i, (true, dims) in enumerate(floors):
        sheet.house(40 + 165 * (i % 4), 80 + 160 * (i // 4), true, dims=true if dims else None)
    return sheet.bar(700, 400, bar) if bar else sheet


BARE = (30, 60, 175, 175)                                                                      # the first of them


@pytest.mark.parametrize("floors, bar", [
    (((OFF, False), (OFF, True), (100, True), (100, True)), None),                             # 4 lengths at 1:98.7, 8 at 1:100
    (((100, False), (OFF, True), (100, True), (100, True), (100, True), (100, True)), None),   # 4 against 16
    (((OFF, False), (100, True), (100, True)), OFF)])                                          # a bar on its marks, against 8
def test_a_floor_that_proves_nothing_asks_where_another_on_the_sheet_is_off(tmp_path, floors, bar):
    got = scale_on(beside(floors, bar), tmp_path, BARE)
    assert got.scale is None and "1:98.7" in got.how and "1:100" in got.how and got.how.count("?") == 1, got.how
    by_a_person(scale_on(beside(floors, bar), tmp_path, BARE, told=100), 100, "1:98.7")


def test_a_floor_is_not_asked_about_for_its_neighbours_that_fit_nor_when_it_proves_its_own(tmp_path):
    got = scale_on(beside(((100, False), (100, True), (100, True), (100, True))), tmp_path, BARE)
    assert (got.scale, got.known) == (100, "stated"), got.how
    got = scale_on(beside(((100, True), (OFF, True), (100, True))), tmp_path, BARE)
    assert (got.scale, got.known) == (100, "checked"), got.how


def test_both_floors_of_a_page_that_is_off_ask(tmp_path):
    for box in (LEFT, (205, 55, 360, 170)):
        got = scale_on(two_floors(), tmp_path, box)
        assert got.scale is None and "1:98.7" in got.how and "1:100" in got.how, got.how


def test_a_bar_a_little_off_the_printed_scale_stops_and_asks(tmp_path):
    for put in ("above", "beside"):
        got = scale_on(rule(Sheet().house(60, 70, OFF).words(360, 280, "1:100 @ A3"), 60, 240, OFF, put=put), tmp_path)
        assert got.scale is None and "the scale bar says 1:98.7" in got.how and "1:100" in got.how, got.how


def two_floors(true=OFF, *scales, dims=True, said=("1:100 @ A3",)):
    """A floor with no dimension of its own in LEFT, and beside it one that has them, both on a sheet of one true scale."""
    sheet = Sheet().house(50, 70, true)
    if dims:
        sheet.house(220, 70, scales[0] if scales else true, dims=scales[0] if scales else true)
    for i, w in enumerate(said):
        sheet.words(360, 260 + 10 * i, w)
    return sheet


LEFT = (40, 60, 185, 170)


def test_a_floor_beside_one_that_is_off_does_not_go_through_unasked(tmp_path):
    got = scale_on(two_floors(), tmp_path, LEFT)
    assert got.scale is None and "4 printed dimensions on the sheet say it is 1:98.7, not 1:100" in got.how and got.how.count("?") == 1, got.how
    got = scale_on(two_floors(100), tmp_path, LEFT)
    assert (got.scale, got.known) == (100, "stated"), got.how


def test_a_plan_of_another_scale_that_is_off_speaks_for_the_whole_sheet(tmp_path):                 # 1:50 and 1:100, both 1.3% too big
    sheet = two_floors(OFF, OFF / 2, said=("1:50", "1:100")).words(60, 180, "Ground floor plan 1:100", 9)
    got = scale_on(sheet, tmp_path, LEFT)
    assert got.scale is None and "1:98.7, not 1:100" in got.how, got.how


def test_a_bar_elsewhere_that_is_off_speaks_for_the_whole_sheet(tmp_path):
    sheet = rule(two_floors(dims=False, said=("1:50", "1:100")).words(60, 180, "Ground floor plan 1:100", 9), 300, 230, OFF)
    got = scale_on(sheet, tmp_path, LEFT)
    assert got.scale is None and "a scale bar on the sheet says it is 1:98.7, not 1:100" in got.how, got.how


@pytest.mark.parametrize("sheet, box", [
    (lambda: Sheet().house(60, 70, OFF, dims=OFF).words(360, 280, "1:100 @ A3"), BOX),
    (lambda: rule(Sheet().house(60, 70, OFF).words(360, 280, "1:100 @ A3"), 60, 240, OFF), BOX),
    (two_floors, LEFT)])
def test_one_answer_ends_the_question_of_a_sheet_that_is_off(tmp_path, sheet, box):
    got = scale_on(sheet(), tmp_path, box, told=98.7)                                           # the scale we measured
    assert got.scale == 98.7 and got.known in ("checked", "given") and "1:100" in got.how, got.how
    got = scale_on(sheet(), tmp_path, box, told=100, sure=True)                                 # the printed one all the same
    by_a_person(got, 100, "1:98.7")


def test_the_question_of_a_sheet_that_is_off_says_how_to_stay_with_the_printed_scale(tmp_path):
    assert '"scale_sure": true' in scale_on(Sheet().house(60, 70, OFF, dims=OFF).words(360, 280, "1:100 @ A3"), tmp_path).how
    by_a_person(scale_on(two_floors(), tmp_path, LEFT, told=100), 100, "1:98.7, not 1:100")


def test_nothing_printed_and_lines_a_little_off_a_usual_scale_ask(tmp_path):
    got = scale_on(Sheet().house(60, 70, OFF, dims=OFF), tmp_path)
    assert got.scale is None and "1:98.7, which is no usual scale" in got.how, got.how


@pytest.mark.parametrize("heads", [0.3, 1.4])
def test_lines_short_by_small_arrow_heads_are_not_a_sheet_that_is_off(tmp_path, heads):
    got = scale_on(Sheet().house(60, 70, 50, dims=50, heads=heads).words(360, 280, "1:50"), tmp_path)
    assert (got.scale, got.known) == (50, "checked"), got.how
