"""Gate 2 of the single run on a sheet that is a little off its printed scale: one question, one answer, and the floor is read (W1.480; design:
architecture/design/bim-reader-job.md, "The scale of every drawing"). The sheets are drawn by code."""
from __future__ import annotations

import json
import re

import pytest

from tests.run_house import ROOMS, Job, stand_in, traced

pytest.importorskip("pymupdf")
pytest.importorskip("openpyxl")

G = "Ground floor"


def drawn_at(tmp_path, true) -> Job:
    """A house printed 1:100 and drawn at another scale, with an AI that traces the walls where this sheet has them."""
    job = Job(tmp_path, **{G: {"scale": true, "printed": "1:100"}})
    job.ai = tmp_path / "as drawn"
    job.env = stand_in(job.ai, {G: traced(true)}, list(ROOMS[G]))
    job.sheets()
    job.go()
    return job


def kitchen(draft) -> list:
    return next(r for r in draft["lines"] if r[2] == "Floor, area to finish: Kitchen")


@pytest.mark.parametrize("answer, area", [({"scale": 97}, 30.0), ({"scale": 100}, 31.9), ({"scale": 100, "sure": True}, 31.9)])
def test_a_sheet_three_in_a_hundred_off_asks_what_a_builder_can_answer_and_one_word_goes_on(tmp_path, answer, area):
    job = drawn_at(tmp_path, 97)
    at = job.open(2)[G]
    asked = json.loads((at / "question.json").read_text())
    assert asked["scale"] is None and job.asked == []                                          # nothing was read, and no AI was asked
    assert "about 3.0% off 1:100. Is there a better copy of this sheet, or shall we go on with 1:100?" in asked["text"], asked["text"]
    assert not any(x in asked["text"] for x in ("settings", "sure", "1:97"))
    job.answer(at, says="another scale", **answer)
    job.go()
    read = json.loads((job.open(2)[G] / "question.json").read_text())
    assert read["scale"] == answer["scale"], read["scale_how"]                                  # read: the next question is on its outline
    job.yes()
    job.doubts()
    assert kitchen(job.draft())[3] == pytest.approx(area, abs=0.05)


def test_a_sheet_a_little_off_goes_to_the_draft_unasked_with_one_line_on_its_first_page(tmp_path):
    """The same house twice, true at 1:98.69 and at 1:100: no question on the scale, one line more on the first page, and no other line in doubt."""
    drafts = []
    for true in (98.69, 100):
        (home := tmp_path / f"{true:g}").mkdir()
        job = drawn_at(home, true)
        asked = json.loads((job.open(2)[G] / "question.json").read_text())
        assert asked["scale"] == 100 and "98" not in asked["scale_how"], asked["scale_how"]
        assert "none of them" not in asked["scale_check"] and asked["text"].startswith("Is the scale right"), asked["scale_check"]
        says = "The printed sizes are a little off this scale; how much stands in the question." if true < 100 else "The scale fits"
        assert asked["scale_check"].startswith(says) and (asked["printed_m"] is None) is (true < 100)              # the picture says what the words say (W1.510)
        job.yes()
        job.doubts()
        drafts.append(job.draft())
    off, fits = drafts
    line = "the sheet says 1:100, and by what we could measure its written sizes are about 1.3% off that, so areas may be up to about 3% off"
    assert off["first"].count(line) == 1 and line not in fits["first"], off["first"]
    assert kitchen(off)[3] == pytest.approx(30.8, abs=0.05) and kitchen(fits)[3] == pytest.approx(30.0, abs=0.05)
    words = [[[re.sub(r"\d+(\.\d+)?(?= mm| m2)", "", x) for x in r if isinstance(x, str)] for r in d["lines"]] for d in drafts]
    assert words[0] == words[1]
