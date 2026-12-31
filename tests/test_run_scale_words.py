"""A scale that the printed sizes prove, though the sheet prints another, is said on the picture and in the question of stop 2 (W1.480; design: architecture/design/run.md, "What the picture of gate 2 may claim").
The scale finder's words are put in by hand: what it finds is tested in `test_bim_scale.py`."""
from __future__ import annotations

import json

import pytest

from tests import run_house as h
from tests.run_house import Job

pymupdf = pytest.importorskip("pymupdf")

OFF = "the sheet prints 1:51. 19 printed sizes say 1:50, so we measure at 1:50"


def words_on(pictures, monkeypatch) -> list[str]:
    said, real = [], pictures.Sheet.words
    monkeypatch.setattr(pictures.Sheet, "words", lambda s, p, text, *a, **k: (said.append(text), real(s, p, text, *a, **k))[1])
    return said


def test_from_the_drawing_to_the_question_and_its_picture(tmp_path):
    job = Job(tmp_path)
    job.sheets()
    job.go()
    (at,) = job.open(2).values()
    was, plain = json.loads((at / "question.json").read_text()), (at / "picture.png").read_bytes()
    (log,) = (job.run / "floors").rglob("steps.json")
    log.write_text(json.dumps({**json.loads(log.read_text()), "how": OFF}))
    job.go()
    q = json.loads((at / "question.json").read_text())
    assert q["text"] == f"The sheet prints 1:51. 19 printed sizes say 1:50, so we measure at 1:50. {was['text']}" and q["scale_how"] == OFF
    assert (q["printed_m"], q["measured_m"]) == (was["printed_m"], was["measured_m"]) == (8.6, pytest.approx(8.6, abs=0.01)) and q["scale_check"].startswith("The scale fits 19 printed sizes;")
    assert "scale_off" not in was and (at / "picture.png").read_bytes() != plain


@pytest.mark.parametrize("box", [h.BOX, [50, 45, 120, 235]])
def test_the_whole_sentence_stands_on_the_picture_also_on_a_narrow_one(tmp_path, monkeypatch, box):
    from bim.run.gates import Floor, Page
    from proto.w1451 import pictures
    h.sheet(plan := tmp_path / "a.pdf", "Ground floor", ("Kitchen", "Study"), "D1", sizes=False)
    seen, said = pictures.longest(plan, box, 50, OFF), words_on(pictures, monkeypatch)
    reading = type("R", (), {"scale": 50})()
    monkeypatch.setattr(pictures, "_outline", lambda *a, **k: None)
    monkeypatch.setattr(pictures.held, "hold", lambda x: type("H", (), {"model": None})())
    pictures.floor(plan, Floor("Ground floor", Page("a.pdf", 1), tuple(box), "P"), reading, seen, tmp_path / "p.png")
    lines = said[:-1]
    wide = pymupdf.Pixmap(str(tmp_path / "p.png")).width
    assert " ".join(lines) == "The sheet prints 1:51. 19 printed sizes say 1:50, so we measure at 1:50." and said[-1] == seen["scale_check"]
    assert all(pymupdf.get_text_length(x, "hebo", 20) + 12 <= wide for x in lines)


@pytest.mark.parametrize("how", ["printed 1:50, checked: 1:50 by 3 printed dimensions", "given by a person, not checked by any dimension; the sheet has printed 1:100", "printed 1:50; not checked by any dimension or scale bar"])
def test_of_any_other_scale_nothing_more_is_said(tmp_path, how):
    from proto.w1451 import pictures
    h.sheet(plan := tmp_path / "a.pdf", "Ground floor", ("Kitchen", "Study"), "D1")
    assert "scale_off" not in pictures.longest(plan, h.BOX, 50, how)
