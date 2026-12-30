"""The roof lights step (proto/w1232/roof_lights.py) run whole on a made-up room of 5 x 4 m at 1:50, with made-up answers: from the drawing to the ceiling's line. No AI is called.
Needs pymupdf (the bim group) and the finder of boxes (W1.420). Design: architecture/design/bim-reader-job.md, "Roof lights"."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist.held import Reading, hold
from tests.test_ask_once_more import STAND_IN
from tests.test_rooms_step import SIDES, WHOLE, read

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("bim.reader.job.boxes")

STEP = Path(__file__).resolve().parents[1] / "proto" / "w1232" / "roof_lights.py"


def box(x, y, w, h, cross=True):
    a, b, c, d = (x, y), (x + w, y), (x + w, y + h), (x, y + h)
    return [(a, b), (b, c), (c, d), (d, a), *([(a, c), (b, d)] if cross else [])]


CROSSED, PLAIN, NO_WORD = box(0.6, 2.2, 1.5, 1.2), box(3.0, 2.2, 1.2, 1.4, cross=False), box(3.4, 0.4, 0.9, 0.9, cross=False)
RIGHT = {"K1": "roof light", "K2": "roof light"}


@pytest.fixture
def step(tmp_path):
    """A crossed box, a plain one with a tag in it, a plain one with no word, and a word of a roof light alone."""
    def go(*looks, words=(("RL2", (3.5, 2.9)),), more=()):
        run, here = tmp_path / "run", tmp_path / "stand_in"
        if not run.exists():
            read(tmp_path, SIDES | WHOLE, CROSSED + PLAIN + NO_WORD, words=words, at=(1.0, 0.8))
        here.mkdir(exist_ok=True)
        for old in here.glob("asked_*"):
            old.unlink()
        (here / "answers.json").write_text(json.dumps([{"K": {i: {"what": w, "why": ""} for i, w in x.items()}} for x in looks]))
        (here / "claude").write_text(STAND_IN)
        (here / "claude").chmod(0o755)
        env = {**os.environ, "ANSWERS": str(here), "PATH": f"{here}{os.pathsep}{os.environ['PATH']}"}
        out = [subprocess.run([sys.executable, str(STEP), str(tmp_path / "config.json"), str(run), *a], capture_output=True, text=True, check=False, env=env) for a in ([] if more else [["find"]]) + [["ask", *more]]]
        return out, [x.read_text() for x in sorted(here.glob("asked_*"))], run
    return go


def ceiling(run):
    x = hold([Reading("Ground floor", json.loads((run / "answers.json").read_text()), {"doors": [], "outside": [], "loose_tags": []}, 50, "P-1")])
    return next(y.quantity for y in li.lines(x, nrm.HOLES) if y.item == li.CEILING and y.what == "Bedroom"), [d.text for d in x.doubts if d.kind == "roof_light"]


def test_from_the_drawing_to_the_ceiling(step):
    out, asked, run = step(RIGHT, RIGHT)
    assert [r.returncode for r in out] == [0, 0], out[-1].stderr
    lights = json.loads((run / "answers.json").read_text())["roof_lights"]
    assert [(x["id"], x["what"], x["word"]) for x in lights] == [("K1", "roof light", ""), ("K2", "roof light", "RL2")]
    much, doubts = ceiling(run)
    assert much == pytest.approx(20.0 - 1.5 * 1.2 - 1.2 * 1.4, abs=0.03) and not doubts
    assert len(asked) == 2 and asked[0] == asked[1] and asked[0].rstrip().endswith("- K1\n- K2")


def test_a_look_sees_two_pictures_of_each_and_nothing_else(step):
    _, _, run = step(RIGHT, RIGHT)
    for look in ("look_1", "look_2"):
        assert {f.name for f in (run / "roof_lights" / look).iterdir()} == {"K1.png", "K1_id.png", "K2.png", "K2_id.png", "said.json", "said_raw.json"}


def test_two_looks_that_differ_take_nothing_off_and_ask(step):
    _, _, run = step(RIGHT, RIGHT | {"K1": "something else"})
    much, doubts = ceiling(run)
    assert much == pytest.approx(20.0 - 1.2 * 1.4, abs=0.03) and len(doubts) == 1 and "1.20 x 1.50" in doubts[0]


def test_a_word_with_no_box_is_asked_about_and_takes_nothing_off(step):
    _, _, run = step(*[{"K2": "something else"}] * 2, words=(("RL7", (2.5, 1.6)),))
    lights = json.loads((run / "answers.json").read_text())["roof_lights"]
    assert [x["corners"] is None for x in sorted(lights, key=lambda x: x["word"])] == [False, True]
    much, doubts = ceiling(run)
    assert much == pytest.approx(20.0) and len(doubts) == 1 and '"RL7"' in doubts[0]


def test_a_size_nobody_asked_for_or_a_word_of_its_own_is_refused(step):
    out, asked, run = step(RIGHT | {"K1": "a window"}, RIGHT, RIGHT)
    assert out[-1].returncode == 0 and len(asked) == 3 and "a word outside the set: K1 'a window'" in out[-1].stdout


def test_saved_looks_are_used_again_with_no_call(step):
    _, _, run = step(RIGHT, RIGHT)
    before = (run / "answers.json").read_text()
    out, asked, _ = step(more=["--saved"])
    assert out[-1].returncode == 0 and not asked and (run / "answers.json").read_text() == before
