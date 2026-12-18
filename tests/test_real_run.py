"""The real-plan runner (design: architecture/design/bim-reader.md, "Real-plan run"), on tiny PDFs drawn by code.
Red first. Firm files are never read here: the job list points at local generated PDFs.
"""
import json
import sys
from pathlib import Path

import pytest

from tests.test_reader_offer import BOX, SCALE, TITLE, U, tiny_sheet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

pytest.importorskip("pymupdf")


def two_pages(path, first, second):
    """A two-page PDF: page 1 and page 2 from two tiny sheets."""
    import pymupdf
    doc = pymupdf.open()
    for p in (first, second):
        doc.insert_pdf(pymupdf.open(p))
    doc.save(path)
    return path


@pytest.fixture
def setup(tmp_path):
    box = tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX)
    u = tiny_sheet(tmp_path / "u.pdf", texts=[TITLE, SCALE], walls=U)
    blank = tiny_sheet(tmp_path / "blank.pdf", texts=[TITLE])
    jobs = {"F-002": {"pdf": str(two_pages(tmp_path / "two.pdf", blank, box)), "page": 2},
            "F-005": {"pdf": str(u), "page": 1},
            "F-007": {"pdf": str(tmp_path / "missing.pdf"), "page": 1}}
    (tmp_path / "jobs.json").write_text(json.dumps(jobs))
    counts = {"frozen": "2026-12-17", "jobs": {"F-002": {"page": 2, "pages": 2, "external_walls": 4},
                                               "F-005": {"page": 1, "pages": 1, "external_walls": 4},
                                               "F-007": {"page": 1, "pages": 1, "external_walls": 6}}}
    (tmp_path / "counts.json").write_text(json.dumps(counts))
    return tmp_path


def test_a_clean_box_on_page_2_is_read_in_full(setup):
    from real_run import run
    rows = run(setup / "jobs.json", setup / "counts.json", setup / "out")
    r = rows["F-002"]
    assert r["external_walls"] == 4 and r["found"] == 4 and r["accepted"] == 4
    assert r["accepted_after_look_again"] == 0 and r["refused"] == 0 and r["unresolved"] == 0
    assert r["closed"] is True and r["questions"] == 0 and r["why"] == []
    assert (setup / "out" / "F-002" / "trace.jsonl").exists()


def test_walls_that_do_not_close_say_why(setup):
    from real_run import run
    r = run(setup / "jobs.json", setup / "counts.json", setup / "out")["F-005"]
    assert r["found"] == 3 and r["closed"] is False
    assert "external walls do not close" in r["why"] and r["questions"] >= 1


def test_a_crash_is_a_result_and_the_run_goes_on(setup):
    from real_run import run
    rows = run(setup / "jobs.json", setup / "counts.json", setup / "out")
    r = rows["F-007"]
    assert r["crash"] and r["found"] == 0 and r["why"] == [r["crash"]]
    assert set(rows) == {"F-002", "F-005", "F-007"}


def test_the_summary_holds_numbers_and_causes_only(setup):
    from real_run import run
    run(setup / "jobs.json", setup / "counts.json", setup / "out")
    summary = json.loads((setup / "out" / "summary.json").read_text())
    for row in summary["jobs"].values():
        assert set(row) == {"external_walls", "found", "accepted", "accepted_after_look_again", "refused",
                            "unresolved", "questions", "closed", "crash", "why", "page", "scale", "kind"}
        assert row["kind"] in ("perfect vector", "mixed", "picture", None)     # None: it crashed before the check


@pytest.mark.parametrize("job", ["F-003", "F-006", "F-010", "B-004"])
def test_the_holdout_and_other_jobs_are_refused(setup, job):
    from real_run import run
    counts = json.loads((setup / "counts.json").read_text())
    counts["jobs"][job] = {"page": 1, "pages": 1, "external_walls": 4}
    (setup / "counts.json").write_text(json.dumps(counts))
    with pytest.raises(SystemExit):
        run(setup / "jobs.json", setup / "counts.json", setup / "out")


@pytest.mark.parametrize("prefix,ok", [
    ("s3://builders-estimate-jobs-090536882862/takeoff/bt-cloud/real-run-w1.168/2026-12-17/", True),
    ("s3://builders-estimate-jobs-090536882862/takeoff/bt-cloud/survey-w1.162/", False),
    ("s3://builders-estimate-jobs-090536882862/takeoff/F-002/", False),
    ("s3://another-bucket/takeoff/bt-cloud/real-run-x/", False),
])
def test_uploads_only_under_real_run(prefix, ok):
    from real_run import upload_allowed
    assert upload_allowed(prefix) is ok


def test_the_frozen_counts_in_git_are_the_work_set_only():
    counts = json.loads((ROOT / "evals" / "real_plans.json").read_text())
    assert set(counts["jobs"]) == {"F-002", "F-005", "F-007", "F-008", "F-009", "F-011", "F-012", "F-013"}
    for row in counts["jobs"].values():
        assert set(row) == {"page", "pages", "external_walls"}
        assert all(isinstance(v, int) and v >= 1 for v in row.values())
