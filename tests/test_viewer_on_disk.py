"""The viewer's file as the run leaves it: one for each draft, whole, and never the cost of a draft (W1.570; design: architecture/design/viewer.md, "On disk")."""
from __future__ import annotations

import json

import jsonschema
import pytest

from bim import faults
from bim.run import view
from tests.test_run_parts import F, Fake, G, Job, facts, house
from tests.test_viewer_scene import SCHEMA


def read(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("house({") and text.endswith("});\n") and "<" not in text
    return json.loads(text[len("house("):-len(");\n")])


def to_the_draft(tmp_path, steps=None):
    job = Job(tmp_path, steps or Fake({G: house()[G], F: house()[F]}))
    job.look()
    return job, job.doubts()[1]


def drafted(tmp_path):
    return (tmp_path / "draft" / "draft.txt").read_text().splitlines()


def test_each_draft_has_a_file_of_its_own_and_both_say_the_same_edition(tmp_path):
    job, done = to_the_draft(tmp_path)
    first = read(done.view)
    jsonschema.validate(first, SCHEMA)
    n = first["edition"]["number"]
    assert done.view.name == f"house.{n}.js" and drafted(tmp_path)[-1].startswith(f"Edition {n}, ") and first["changed"] == ([] if n == 1 else None)
    assert first["job"] == "A made-up house" and first["floors"][0]["drawing"]["box"] == [-1.0, -1.0, 9.0, 7.0]
    was = done.view.read_bytes()
    again = job.go()
    assert again.view.name == f"house.{n + 1}.js" and drafted(tmp_path)[-1].startswith(f"Edition {n + 1}, ") and read(again.view)["edition"]["number"] == n + 1
    assert done.view.read_bytes() == was and (tmp_path / "viewer" / view.NOW).read_bytes() == again.view.read_bytes()
    page = {p.name for p in view.PAGE.iterdir()}
    assert {p.name for p in (tmp_path / "viewer").iterdir()} == {f"house.{n}.js", f"house.{n + 1}.js", "the-house.js", *page} and "index.html" in page
    assert {"step": view.STEP, "state": "done", "at": f"viewer/house.{n + 1}.js"}.items() <= facts(tmp_path)[-3].items()


def broken(*_, **__):
    raise ValueError("no such folder: /home/somebody/a job")


@pytest.mark.parametrize("where", ["scene", "names", "drawing", "no names", "disk"])
def test_a_fault_in_the_viewers_file_is_told_and_costs_no_draft(tmp_path, monkeypatch, where):
    steps = Fake({G: house()[G]})
    if where == "scene":
        monkeypatch.setattr(view, "scene", broken)
    elif where == "disk":
        (tmp_path / "viewer").write_text("a file where the folder should be")
    elif where == "no names":
        monkeypatch.delattr(Fake, "names")
    else:
        monkeypatch.setattr(steps, where, broken)
    _, done = to_the_draft(tmp_path, steps)
    got = facts(tmp_path)
    assert done.view is None and done.path.exists() and done.draft.lines and (got[-1]["step"], got[-1]["state"]) == ("run", "done")
    said, = (x for x in got[-3:] if x["step"] == view.STEP)
    assert said["state"] == "failed" and said["why"].startswith("a fault in the program: ") and "somebody" not in json.dumps(got)
    assert not list((tmp_path / "viewer").glob("*.js"))
    (one,) = [json.loads(x) for x in (tmp_path / faults.NAME).read_text().splitlines()]          # its words and its line are in the log alone
    assert one["step"] == view.STEP and one["recovered"] and one["line"] and (one["error"] != "ValueError" or "somebody" in one["text"])


def test_no_edition_is_given_twice_after_a_file_that_failed(tmp_path, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(view, "scene", broken)
        job, _ = to_the_draft(tmp_path)
        n = int(drafted(tmp_path)[-1].split()[1].strip(","))
    assert job.go().view.name == f"house.{n + 1}.js"


def test_a_name_with_signs_of_a_page_stands_in_a_script_and_comes_back_as_it_was():
    said = {"job": "</script><b>Nº 5 & sons", "n": 1.5}
    text = view.as_script(said)
    assert "<" not in text and json.loads(text[6:-3]) == said


def test_the_picture_of_a_plan_lies_where_its_outlines_are(tmp_path):
    """A box of 100 x 50 mm at 1:50, and one that runs past the sheet: the picture ends at the sheet's edge, and the box with it."""
    pymupdf = pytest.importorskip("pymupdf")
    import base64

    from proto.w1451 import pictures
    pdf = pymupdf.open()
    pdf.new_page(width=200 * pictures.PT, height=100 * pictures.PT).draw_rect(pymupdf.Rect(0, 0, 50 * pictures.PT, 50 * pictures.PT), fill=(0, 0, 0))
    pdf.save(tmp_path / "plan.pdf")
    for box, want in (([0, 0, 100, 50], [0.0, -2.5, 5.0, 0.0]), ([50, 20, 400, 300], [2.5, -5.0, 10.0, -1.0])):
        got = pictures.plain(tmp_path / "plan.pdf", box, 50)
        pix = pymupdf.Pixmap(base64.b64decode(got["picture"].partition(",")[2]))
        assert got["box"] == pytest.approx(want, abs=1e-3) and pix.width / pix.height == pytest.approx((want[2] - want[0]) / (want[3] - want[1]), rel=0.01)
        dark = pix.pixel(pix.width // 4, pix.height // 2)[0] < 50
        assert dark == (box[0] == 0)                          # the black square is in the left half of the first picture, and not in the second
