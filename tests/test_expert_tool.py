"""tools/expert_run.py: prepare tiles for every job, then apply the drawing expert's and the checker's answers
(design: bim-reader.md, "The drawing expert labels every candidate"). Red first. Tiny PDFs; a fake expert.
"""
import json
import sys
from pathlib import Path

import pytest

from tests.test_finders import outline_file
from tests.test_reader_offer import BOX, SCALE, TITLE, tiny_sheet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
pytest.importorskip("pymupdf")


@pytest.fixture
def setup(tmp_path):
    box = tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX)
    (tmp_path / "jobs.json").write_text(json.dumps({"F-002": {"pdf": str(box), "page": 1,
                                                                        "outline": str(outline_file(tmp_path / "o.json", BOX))}}))
    (tmp_path / "counts.json").write_text(json.dumps(
        {"frozen": "2026-12-17", "jobs": {"F-002": {"page": 1, "pages": 1, "external_walls": 4}}}))
    return tmp_path


def test_prepare_then_apply_a_fake_expert(setup):
    from expert_run import apply_job, prepare
    got = prepare(setup / "jobs.json", setup / "counts.json", setup / "out")
    assert got["F-002"]["candidates"] == 4 and got["F-002"]["tiles"] >= 1
    ids = json.loads((setup / "out" / "F-002" / "job" / "candidates.json").read_text())
    expert = {"labels": {c["id"]: "outside wall" for c in ids}, "missed_here": []}
    (setup / "expert.json").write_text(json.dumps(expert))
    (setup / "checker.json").write_text(json.dumps({"labels": {}, "missed_here": []}))
    row = apply_job(setup / "counts.json", setup / "out", "F-002", setup / "expert.json", setup / "checker.json", 1)
    assert row["external_walls"] == 4 and row["candidates"] == 4 and row["labelled_outside"] == 4
    assert row["accepted"] == 4 and row["closed"] is True and row["problems"] == []
    assert (setup / "out" / "F-002" / "result_r1.json").exists()


def test_the_holdout_is_refused(setup):
    from expert_run import prepare
    counts = json.loads((setup / "counts.json").read_text())
    counts["jobs"]["F-010"] = {"page": 1, "pages": 1, "external_walls": 4}
    (setup / "counts.json").write_text(json.dumps(counts))
    with pytest.raises(SystemExit):
        prepare(setup / "jobs.json", setup / "counts.json", setup / "out")


def test_on_a_turned_page_the_numbers_land_on_the_tiles(tmp_path):
    import pymupdf
    from expert_run import prepare
    box = tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX)
    doc = pymupdf.open(box)
    doc[0].set_rotation(90)
    doc.save(tmp_path / "turned.pdf")
    (tmp_path / "jobs.json").write_text(json.dumps({"F-002": {"pdf": str(tmp_path / "turned.pdf"), "page": 1,
                                                                        "outline": str(outline_file(tmp_path / "o.json", BOX))}}))
    (tmp_path / "counts.json").write_text(json.dumps(
        {"frozen": "2026-12-17", "jobs": {"F-002": {"page": 1, "pages": 1, "external_walls": 4}}}))
    got = prepare(tmp_path / "jobs.json", tmp_path / "counts.json", tmp_path / "out")
    assert got["F-002"]["candidates"] == 4
    tiles = json.loads((tmp_path / "out" / "F-002" / "job" / "tiles.json").read_text())
    job = tmp_path / "out" / "F-002" / "job"
    for t in tiles:
        if t["ids"]:
            assert pymupdf.Pixmap(str(job / t["left"])).samples != pymupdf.Pixmap(str(job / t["right"])).samples
