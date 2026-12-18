"""The ratchet on the real plans (design: bim-reader.md, "The loop that stops us going in circles"): tiny fake
results, no firm files, no PDF. A job worse on accepted, closed or missed-here fails the check even if others improve;
--update writes only when nothing got worse; jobs left out (a page that is not perfect vector) count neither way.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import real_run as rr


def row(accepted=5, closed=False, missed=4, candidates=50, labelled=8, kind="perfect vector"):
    r = {"accepted": accepted, "candidates": candidates, "closed": closed, "labelled_outside": labelled,
         "missed_here": missed}
    return r if kind is None else {**r, "kind": kind}


BASE = {"from": "test", "left_out": {"F-002": "picture"},
        "jobs": {"F-005": row(), "F-008": row(accepted=3, closed=True)}}


def run_dir(tmp_path, rows):
    tmp_path.mkdir(exist_ok=True)
    for job, r in rows.items():
        d = tmp_path / job
        d.mkdir()
        (d / "result_r1.json").write_text(json.dumps(row(accepted=0)))      # an earlier round: never read
        (d / "result_r3.json").write_text(json.dumps(r))
    return tmp_path


def test_same_numbers_pass():
    assert rr.check(BASE, {"F-005": row(), "F-008": row(accepted=3, closed=True)}) == []


def test_one_job_worse_fails_even_if_another_improves():
    run = {"F-005": row(accepted=9, missed=0), "F-008": row(accepted=2, closed=True)}
    assert rr.check(BASE, run) == ["F-008: accepted 3 -> 2"]


@pytest.mark.parametrize(("now", "why"), [
    (row(accepted=4), "F-005: accepted 5 -> 4"),
    (row(missed=5), "F-005: missed-here tiles 4 -> 5"),
])
def test_each_gated_number_alone_fails(now, why):
    assert why in rr.check(BASE, {"F-005": now, "F-008": row(accepted=3, closed=True)})


def test_a_storey_that_no_longer_closes_fails():
    assert rr.check(BASE, {"F-005": row(), "F-008": row(accepted=3)}) == ["F-008: closed -> not closed"]


def test_a_missing_job_fails_and_a_left_out_job_counts_neither_way():
    assert rr.check(BASE, {"F-005": row()}) == ["F-008: not in the run"]
    assert rr.check(BASE, {"F-002": row(accepted=0, missed=99, kind="picture"), "F-005": row(),
                           "F-008": row(accepted=3, closed=True)}) == []


def test_a_counted_job_whose_page_is_no_longer_perfect_vector_fails():
    got = rr.check(BASE, {"F-005": row(kind="mixed"), "F-008": row(accepted=3, closed=True)})
    assert got == ["F-005: now left out: mixed"]


def test_a_counted_job_of_unknown_page_kind_fails_never_counts_as_perfect():
    got = rr.check(BASE, {"F-005": row(kind=None), "F-008": row(accepted=3, closed=True)})
    assert got == ["F-005: page kind unknown"]


def test_update_moves_a_job_from_left_out_to_counted(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    run = run_dir(tmp_path / "run", {"F-002": row(accepted=2), "F-005": row(), "F-008": row(accepted=3, closed=True)})
    assert rr.ratchet("update", run, base) == 0
    new = json.loads(base.read_text())
    assert "F-002" in new["jobs"] and "F-002" not in new["left_out"]


def test_fewer_candidates_or_labels_alone_do_not_fail():
    assert rr.check(BASE, {"F-005": row(candidates=10, labelled=1), "F-008": row(accepted=3, closed=True)}) == []


def test_update_writes_only_when_nothing_got_worse(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    better = run_dir(tmp_path / "better", {"F-005": row(accepted=7), "F-008": row(accepted=3, closed=True)})
    assert rr.ratchet("update", better, base) == 0
    new = json.loads(base.read_text())
    assert new["jobs"]["F-005"]["accepted"] == 7 and new["left_out"] == BASE["left_out"]
    assert "F-002" not in new["jobs"]                                       # a left-out job is never counted
    worse = run_dir(tmp_path / "worse", {"F-005": row(accepted=1), "F-008": row(accepted=9, closed=True)})
    before = base.read_text()
    assert rr.ratchet("update", worse, base) == 1
    assert base.read_text() == before


def test_check_reads_the_last_round_of_each_job(tmp_path):
    d = run_dir(tmp_path, {"F-005": row(), "F-008": row(accepted=3, closed=True)})
    assert rr.summary_of(d)["F-005"]["accepted"] == 5
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    assert rr.ratchet("check", d, base) == 0


def test_the_baseline_in_git_is_numbers_only_and_holds_only_perfect_vector_jobs():
    b = json.loads((ROOT / "evals" / "real_baseline.json").read_text())
    assert set(b["left_out"].values()) <= {rr.MIXED, rr.PICTURE} and not set(b["left_out"]) & set(b["jobs"])
    for job, r in b["jobs"].items():
        assert job.startswith("F-") and set(r) == set(rr.SHOWN)
        assert all(isinstance(v, (int, bool)) for v in r.values())


def test_update_refuses_a_new_job_of_unknown_page_kind_and_leaves_the_baseline(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    before = base.read_text()
    run = run_dir(tmp_path / "run", {"F-005": row(), "F-008": row(accepted=3, closed=True),
                                     "F-009": row(kind=None)})
    assert rr.ratchet("update", run, base) == 1
    assert base.read_text() == before
