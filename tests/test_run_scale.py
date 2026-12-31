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
