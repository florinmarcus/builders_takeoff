"""The real-plan runner (design: architecture/design/bim-reader.md, "Real-plan run"), on tiny PDFs drawn by code.
Red first. Firm files are never read here: the job list points at local generated PDFs.
"""
import json
import sys
from pathlib import Path

import pytest

from tests.test_finders import outline_file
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
    given = str(outline_file(tmp_path / "box_outline.json", BOX))
    jobs = {"F-002": {"pdf": str(two_pages(tmp_path / "two.pdf", blank, box)), "page": 2, "outline": given},
            "F-005": {"pdf": str(u), "page": 1, "outline": given},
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


@pytest.mark.parametrize(("kind", "make"), [("mixed", "image_part"), ("picture", "image_all")])
def test_a_page_that_is_not_perfect_vector_is_left_out_and_never_read(tmp_path, monkeypatch, kind, make):
    import pymupdf
    import real_run

    from bim.reader import offer
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE, SCALE], walls=BOX)
    doc = pymupdf.open(pdf)
    pg = doc[0]
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), 0)
    pix.set_rect(pix.irect, (120, 120, 120))
    r = pg.rect
    box = pymupdf.Rect(r.x0, r.y0, r.x1, r.y0 + r.height * (0.3 if make == "image_part" else 0.9))
    pg.insert_image(box, pixmap=pix)
    doc.save(tmp_path / "with_picture.pdf")
    (tmp_path / "jobs.json").write_text(json.dumps({"F-005": {"pdf": str(tmp_path / "with_picture.pdf"), "page": 1}}))
    (tmp_path / "counts.json").write_text(json.dumps(
        {"frozen": "2026-12-18", "jobs": {"F-005": {"page": 1, "pages": 1, "external_walls": 4}}}))
    called = []
    monkeypatch.setattr(offer, "read_storey", lambda *a, **k: called.append(a))
    row = real_run.run(tmp_path / "jobs.json", tmp_path / "counts.json", tmp_path / "out")["F-005"]
    assert called == [] and row["kind"] == kind and row["why"] == [f"left out: {kind}"]
    assert row["found"] == row["accepted"] == 0 and row["crash"] is None


def test_code_of_reads_the_kind_and_the_code_numbers_from_the_page(tmp_path):
    import real_run
    d = tmp_path / "F-005"
    d.mkdir()
    tiny_sheet(d / "page.pdf", texts=[TITLE, SCALE], walls=BOX)
    outline_file(d / "outline.json", BOX)
    (d / "result_r1.json").write_text(json.dumps({"accepted": 1, "candidates": 4, "closed": False,
                                                  "labelled_outside": 4, "missed_here": 0}))
    code = real_run.code_of(tmp_path)["F-005"]
    assert code["kind"] == "perfect vector" and code["found"] >= 4 and code["candidates"] == 4
    assert json.loads((d / "code.json").read_text()) == code          # kept beside the page once worked out


def test_a_job_with_no_outline_is_left_out_and_never_read(tmp_path, monkeypatch):
    """W1.180: the outline is given; a job whose spec names none is listed as left out, not read."""
    from real_run import NO_OUTLINE, run

    from bim.reader import offer
    called = []
    monkeypatch.setattr(offer, "read_storey", lambda *a, **k: called.append(a))
    box = tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX)
    (tmp_path / "jobs.json").write_text(json.dumps({"F-005": {"pdf": str(box), "page": 1}}))
    (tmp_path / "counts.json").write_text(json.dumps(
        {"frozen": "2026-12-17", "jobs": {"F-005": {"page": 1, "pages": 1, "external_walls": 4}}}))
    rows = run(tmp_path / "jobs.json", tmp_path / "counts.json", tmp_path / "out")
    assert rows["F-005"]["why"] == [f"left out: {NO_OUTLINE}"] and rows["F-005"]["found"] == 0
    assert called == []


def test_a_job_with_no_outline_counts_neither_way_and_keeps_its_baseline(tmp_path):
    """The decision (W1.180, the manager): a job in the baseline whose outline is not given yet is skipped by --check,
    never reported worse, and --update keeps its baseline entry as it was; another job is still checked."""
    import real_run as rr
    code = rr.code_numbers(tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX))
    assert code["no_outline"] is True and code["kind"] == rr.PERFECT
    ai = {"accepted": 5, "candidates": 50, "closed": False, "labelled_outside": 8, "missed_here": 4}
    ok = {"kind": rr.PERFECT, "found": 100, "candidates": 40}
    base = {"from": "t", "left_out": {}, "jobs": {"F-005": {"code": {"found": 200, "candidates": 50}, "ai": [ai, ai]},
                                                  "F-009": {"code": {"found": 100, "candidates": 40}, "ai": [ai, ai]}}}
    runs = [{"F-005": {**ai, "accepted": 0}, "F-009": ai}, {"F-005": {**ai, "accepted": 0}, "F-009": ai}]
    assert rr.check(base, runs, {"F-005": code, "F-009": ok}) == []
    assert rr.updated(base, runs, {"F-005": code, "F-009": ok})["jobs"]["F-005"] == base["jobs"]["F-005"]


def test_check_fails_closed_when_no_job_was_checked(tmp_path):
    """Every job left out for want of an outline: --check compared nothing, so it must not pass."""
    import real_run as rr
    code = rr.code_numbers(tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX))
    ai = {"accepted": 5, "candidates": 50, "closed": False, "labelled_outside": 8, "missed_here": 4}
    base = {"from": "t", "left_out": {}, "jobs": {"F-005": {"code": {"found": 200, "candidates": 50}, "ai": [ai, ai]}}}
    got = rr.check(base, [{"F-005": ai}, {"F-005": ai}], {"F-005": code})
    assert len(got) == 1 and got[0].startswith("no job checked") and rr.NO_OUTLINE in got[0]


def test_a_run_keeps_the_outline_beside_the_page_so_code_of_reads_it(tmp_path):
    """run() then code_of(), no outline file written by hand: the job is read on its outline, not 'no outline'."""
    import real_run as rr
    box = tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX)
    jobs = {"F-005": {"pdf": str(box), "page": 1, "outline": str(outline_file(tmp_path / "o.json", BOX))}}
    (tmp_path / "jobs.json").write_text(json.dumps(jobs))
    (tmp_path / "counts.json").write_text(json.dumps(
        {"frozen": "2026-12-17", "jobs": {"F-005": {"page": 1, "pages": 1, "external_walls": 4}}}))
    rr.run(tmp_path / "jobs.json", tmp_path / "counts.json", tmp_path / "out")
    (tmp_path / "out" / "F-005" / "result_r1.json").write_text(json.dumps(
        {"accepted": 4, "candidates": 4, "closed": True, "labelled_outside": 4, "missed_here": 0}))
    code = rr.code_of(tmp_path / "out")["F-005"]
    assert not code.get("no_outline") and code["candidates"] == 4
