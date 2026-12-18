"""The ratchet on the real plans, two gates (design: bim-reader.md, "The loop that stops us going in circles"): tiny
fake results, no firm files, no PDF. Code gate: exact. AI gate: two runs a side, a job fails only when both new runs
are worse than the worse base run. Jobs left out (a page that is not perfect vector) count neither way.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import real_run as rr


def ai(accepted=5, closed=False, missed=4, candidates=50, labelled=8):
    return {"accepted": accepted, "candidates": candidates, "closed": closed, "labelled_outside": labelled,
            "missed_here": missed}


def code(found=200, candidates=50, kind="perfect vector"):
    return {"found": found, "candidates": candidates, "kind": kind}


BASE = {"from": "test", "left_out": {"F-002": "picture"},
        "jobs": {"F-005": {"code": {"found": 200, "candidates": 50}, "ai": [ai(accepted=4), ai(accepted=6)]},
                 "F-008": {"code": {"found": 300, "candidates": 60},
                           "ai": [ai(accepted=3, closed=True), ai(accepted=3, closed=True)]}}}
SAME_CODE = {"F-005": code(), "F-008": code(found=300, candidates=60)}


def runs(f005=None, f008=None):
    f005 = f005 or (ai(), ai())
    f008 = f008 or (ai(accepted=3, closed=True), ai(accepted=3, closed=True))
    return [{"F-005": a, "F-008": b} for a, b in zip(f005, f008)]


def test_the_same_numbers_pass():
    assert rr.check(BASE, runs(), SAME_CODE) == []


def test_noise_inside_the_band_passes():
    # base accepted 4 and 6; new 3 and 7: one new run is not worse than the worse base run (4)
    assert rr.check(BASE, runs(f005=(ai(accepted=3), ai(accepted=7))), SAME_CODE) == []


def test_both_new_runs_worse_than_the_worse_base_run_fails():
    got = rr.check(BASE, runs(f005=(ai(accepted=3), ai(accepted=2))), SAME_CODE)
    assert got == ["F-005: accepted [4, 6] -> [3, 2]"]


def test_missed_here_fewer_is_better_and_closed_fails_only_when_both_base_runs_closed():
    got = rr.check(BASE, runs(f005=(ai(missed=5), ai(missed=6)),
                              f008=(ai(accepted=3), ai(accepted=3))), SAME_CODE)
    assert got == ["F-005: missed_here [4, 4] -> [5, 6]", "F-008: closed [True, True] -> [False, False]"]
    assert rr.check(BASE, runs(f008=(ai(accepted=3), ai(accepted=3, closed=True))), SAME_CODE) == []


def test_one_job_worse_fails_even_if_another_improves():
    got = rr.check(BASE, runs(f005=(ai(accepted=9), ai(accepted=9)),
                              f008=(ai(accepted=1, closed=True), ai(accepted=2, closed=True))), SAME_CODE)
    assert got == ["F-008: accepted [3, 3] -> [1, 2]"]


def test_any_change_in_a_code_number_fails_the_check():
    got = rr.check(BASE, runs(), {**SAME_CODE, "F-005": code(found=201)})
    assert got == ["F-005: code changed: found 200 -> 201"]


def test_two_runs_a_side_are_needed(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    assert rr.ratchet("check", [tmp_path], base) == 1


def test_a_missing_job_fails_and_a_left_out_job_counts_neither_way():
    r = runs()
    del r[1]["F-008"]
    assert rr.check(BASE, r, SAME_CODE) == ["F-008: not in the run"]
    assert rr.check(BASE, runs(), {**SAME_CODE, "F-002": code(kind="picture")}) == []


@pytest.mark.parametrize(("kind", "why"), [("mixed", "F-005: now left out: mixed"),
                                           (None, "F-005: page kind unknown")])
def test_a_counted_page_no_longer_perfect_vector_or_of_unknown_kind_fails(kind, why):
    assert rr.check(BASE, runs(), {**SAME_CODE, "F-005": code(kind=kind)}) == [why]


def write_run(d, rows, codes):
    d.mkdir(parents=True)
    for job, r in rows.items():
        (d / job).mkdir()
        (d / job / "result_r1.json").write_text(json.dumps(ai(accepted=0)))     # an earlier round: never read
        (d / job / "result_r2.json").write_text(json.dumps(r))
        (d / job / "code.json").write_text(json.dumps(codes[job]))
    return d


def test_update_takes_a_code_change_with_two_runs_not_worse_and_rebuilds_left_out(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    codes = {"F-002": code(found=10, candidates=4), "F-005": code(found=150, candidates=40),
             "F-008": code(found=300, candidates=60)}
    rows = {"F-002": ai(), "F-005": ai(accepted=6), "F-008": ai(accepted=3, closed=True)}
    a, b = write_run(tmp_path / "a", rows, codes), write_run(tmp_path / "b", rows, codes)
    assert rr.ratchet("check", [a, b], base) == 1                       # the code changed
    assert rr.ratchet("update", [a, b], base) == 0
    new = json.loads(base.read_text())
    assert new["jobs"]["F-005"]["code"] == {"found": 150, "candidates": 40}
    assert [r["accepted"] for r in new["jobs"]["F-005"]["ai"]] == [6, 6]
    assert "F-002" in new["jobs"] and "F-002" not in new["left_out"]  # its page is now perfect vector
    assert rr.ratchet("check", [a, b], base) == 0


def test_update_refuses_when_the_ai_gate_fails_or_a_kind_is_unknown(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE))
    before = base.read_text()
    codes = {"F-005": code(), "F-008": code(found=300, candidates=60), "F-009": code(kind=None)}
    rows = {"F-005": ai(), "F-008": ai(accepted=3, closed=True), "F-009": ai()}
    a, b = write_run(tmp_path / "a", rows, codes), write_run(tmp_path / "b", rows, codes)
    assert rr.ratchet("update", [a, b], base) == 1
    worse = {**rows, "F-005": ai(accepted=1)}
    codes2 = {k: v for k, v in codes.items() if k != "F-009"}
    c = write_run(tmp_path / "c", {k: v for k, v in worse.items() if k != "F-009"}, codes2)
    d = write_run(tmp_path / "d", {k: v for k, v in worse.items() if k != "F-009"}, codes2)
    assert rr.ratchet("update", [c, d], base) == 1
    assert base.read_text() == before


def test_the_baseline_in_git_is_numbers_only_and_holds_only_perfect_vector_jobs():
    b = json.loads((ROOT / "evals" / "real_baseline.json").read_text())
    assert set(b["left_out"].values()) <= {rr.MIXED, rr.PICTURE} and not set(b["left_out"]) & set(b["jobs"])
    for job, r in b["jobs"].items():
        assert job.startswith("F-") and set(r["code"]) == set(rr.CODE) and len(r["ai"]) == 2
        for run in r["ai"]:
            assert set(run) == set(rr.SHOWN) and all(isinstance(v, (int, bool)) for v in run.values())
