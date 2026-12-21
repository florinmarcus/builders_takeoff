"""Job ids of both firms (W1.202): F-0xx and B-0xx are jobs; the holdout of both firms is refused for tuning."""
import json

import pytest

from evals import drawn, judge_nrm, ledger
from evals import judge_flow as F
from evals import run as R


@pytest.mark.parametrize("name, ok", [("F-005", True), ("B-002", True), ("F-1234", True), ("B-01", False),
                                      ("X-001", False), ("b-002", False), ("F-005-out", False)])
def test_job_re(name, ok):
    assert bool(R.JOB_RE.match(name)) is ok


def test_holdout_holds_both_firms():
    assert R.HOLDOUT == {"F-003", "F-006", "F-010", "B-001", "B-003"}
    assert drawn.HOLDOUT is R.HOLDOUT and ledger.HOLDOUT is R.HOLDOUT


@pytest.mark.parametrize("job", ["B-001", "B-003", "F-003"])
def test_tagger_refuses_holdout(tmp_path, job):
    with pytest.raises(SystemExit, match="holdout"):
        drawn.tag_job(tmp_path, tmp_path, job, call=None)


def test_ledger_refuses_second_firm_holdout_in_work_set(tmp_path):
    run = tmp_path / "run"
    (run / "B-003" / "plain").mkdir(parents=True)
    (run / "B-003" / "plain" / F.OUT_FILE).write_text("{}")
    with pytest.raises(SystemExit, match="B-003 is holdout"):
        ledger.qty_rows(tmp_path, tmp_path, [run], "t", "c", "w", st="work")


def test_ledger_row_marks_second_firm_holdout(tmp_path):
    (tmp_path / "holdout.json").write_text(json.dumps({"holdout": ["F-003", "F-006", "F-010"]}))
    assert judge_nrm.context(tmp_path, tmp_path, "B-001")["set"] == "holdout"
    assert judge_nrm.context(tmp_path, tmp_path, "B-002")["set"] == "work"


def test_find_jobs_takes_second_firm(tmp_path):
    for j in ("F-002", "B-002"):
        (tmp_path / j).mkdir()
    assert R.find_jobs(tmp_path) == ["B-002", "F-002"]


def test_new_split_holds_out_second_firm_holdout(tmp_path):
    sp = R.split(tmp_path, ["B-001", "B-002", "B-003", "B-004"])
    assert sp["holdout"] == ["B-001", "B-003"] and sp["work"] == ["B-002", "B-004"]
    assert json.loads((tmp_path / "holdout.json").read_text())["work"] == sp["work"]


def test_saved_split_cannot_put_holdout_in_work(tmp_path):
    (tmp_path / "holdout.json").write_text(json.dumps({"holdout": ["F-003", "B-002"], "work": ["B-001", "F-002"]}))
    sp = R.split(tmp_path, [])
    assert sp["holdout"] == ["B-001", "F-003"] and sp["work"] == ["B-002", "F-002"]


def test_first_firm_draw_unchanged_by_second_firm_jobs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    f = [f"F-00{i}" for i in range(1, 9)]
    sa, sb = R.split(a, f), R.split(b, f + ["B-001", "B-002", "B-003", "B-004"])
    assert set(sb["holdout"]) - {"B-001", "B-003"} == set(sa["holdout"])


def test_saved_first_firm_split_places_second_firm_jobs(tmp_path):
    (tmp_path / "holdout.json").write_text(json.dumps({"holdout": ["F-003"], "work": ["F-002"]}))
    sp = R.split(tmp_path, ["F-002", "F-003", "B-001", "B-002", "B-003", "B-004", "F-009"])
    assert sp["holdout"] == ["B-001", "B-003", "F-003"] and sp["work"] == ["B-002", "B-004", "F-002"]
