"""Gate 2 of the single run on a sheet that is a little off its printed scale: one question, one answer, and the floor is read (W1.480; design:
architecture/design/bim-reader-job.md, "The scale of every drawing"). The sheets are drawn by code."""
from __future__ import annotations

import json

import pytest

from tests.run_house import ROOMS, Job, stand_in, traced

pytest.importorskip("pymupdf")
pytest.importorskip("openpyxl")

G = "Ground floor"


@pytest.mark.parametrize("answer, area", [({"scale": 98.7}, 30.0), ({"scale": 100, "sure": True}, 30.8)])
def test_a_sheet_a_little_off_its_scale_stops_at_gate_2_and_one_answer_reads_it(tmp_path, answer, area):
    job = Job(tmp_path, **{G: {"scale": 98.69, "printed": "1:100"}})
    job.ai = tmp_path / "as drawn"                             # an AI that traces the walls where this sheet has them
    job.env = stand_in(job.ai, {G: traced(98.69)}, list(ROOMS[G]))
    job.sheets()
    job.go()
    at = job.open(2)[G]
    asked = json.loads((at / "question.json").read_text())
    assert asked["scale"] is None and job.asked == []                                          # nothing was read, and no AI was asked
    assert "printed 1:100" in asked["text"] and "3 printed dimensions say 1:98.7" in asked["text"] and '"sure": true' in asked["text"], asked["text"]
    assert "settings" not in asked["text"] and "scale_sure" not in asked["text"]
    job.answer(at, says="another scale", **answer)
    job.go()
    read = json.loads((job.open(2)[G] / "question.json").read_text())
    assert read["scale"] == answer["scale"] and "1:98.7" in read["scale_how"]                   # read: the next question is on its outline
    job.yes()
    job.doubts()
    kitchen = next(r for r in job.draft()["lines"] if r[2] == "Floor, area to finish: Kitchen")
    assert kitchen[3] == pytest.approx(area, abs=0.05)


def test_many_sizes_that_agree_and_a_bar_ask_and_the_scale_a_person_gives_is_in_the_draft(tmp_path):
    import pymupdf

    from tests.run_house import PT
    job = Job(tmp_path, **{G: {"scale": 98.69, "printed": "1:100"}})
    job.ai = tmp_path / "as drawn"
    job.env = stand_in(job.ai, {G: traced(98.69)}, list(ROOMS[G]))
    pdf = pymupdf.open(tmp_path / "in" / "ground.pdf")
    for i, n in enumerate((2100, 2650, 3150, 2400, 3300, 2050, 2950, 3600, 1750, 2250)):         # sizes in the white beside the house, six along and four up
        long = n / 98.69
        ends = [(185 + 45 * (i % 2), 60 + 10 * (i // 2))] if i < 6 else [(190 + 15 * (i - 6), 110)]
        x, y = ends[0]
        a, b = ((x, y), (x + long, y)) if i < 6 else ((x, y), (x, y + long))
        for p, q in ((a, b), *(((px - 1, py + 1), (px + 1, py - 1)) for px, py in (a, b))):
            pdf[0].draw_line([v * PT for v in p], [v * PT for v in q], width=0.3)
        at = (x + long / 2 - 3, y - 1) if i < 6 else (x + 1, y + long / 2)
        pdf[0].insert_text([v * PT for v in at], str(n), fontsize=6)
    for m in range(6):                                                                          # and a scale bar, its marks and numbers
        x = 185 + m * 1000 / 98.69
        pdf[0].draw_line((x * PT, 170 * PT), (x * PT, 172 * PT), width=0.3)
        pdf[0].insert_text(((x - 0.6) * PT, 168 * PT), str(m), fontsize=5)
    pdf[0].draw_line((185 * PT, 172 * PT), (x * PT, 172 * PT), width=0.3)
    pdf.saveIncr()
    job.sheets()
    job.go()
    at = job.open(2)[G]
    asked = json.loads((at / "question.json").read_text())
    assert asked["scale"] is None and job.asked == [] and "13 printed dimensions" in asked["text"] and "(98.7, or 100)" in asked["text"], asked["text"]
    job.answer(at, says="another scale", scale=98.7)
    job.go()
    said = "the sheet has printed 1:100"
    read = json.loads((job.open(2)[G] / "question.json").read_text())
    assert read["scale"] == 98.7 and said in read["scale_how"], read["scale_how"]
    job.yes()
    job.doubts()
    draft = job.draft()
    assert said in draft["first"]
    assert next(r for r in draft["lines"] if r[2] == "Floor, area to finish: Kitchen")[3] == pytest.approx(30.0, abs=0.05)
