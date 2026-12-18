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
        assert job.startswith("F-") and set(rr.CODE) <= set(r["code"]) <= {*rr.CODE, "habits", "hashes"}
        assert len(r["ai"]) == 2
        assert all(isinstance(h, str) for h in r["code"].get("habits", []))
        assert all(len(v) == 16 and int(v, 16) >= 0 for v in r["code"].get("hashes", {}).values())
        for run in r["ai"]:
            assert set(run) == set(rr.SHOWN) and all(isinstance(v, (int, bool)) for v in run.values())


# ---- the isolation gate (design: testing.md, "The isolation gates") ------------------------------------------------

H0 = {"candidates": "a" * 16, "bands": "b" * 16, "externals": "c" * 16}


def hashed(habits=(), **moved_to):
    return {**code(), "habits": list(habits), "hashes": {**H0, **moved_to}}


HBASE = {"from": "test", "commit": "abc", "left_out": {},
         "jobs": {"F-005": {"code": {"found": 200, "candidates": 50, "habits": [], "hashes": H0},
                            "ai": [ai(), ai()]},
                  "F-009": {"code": {"found": 200, "candidates": 50, "habits": ["window_frame"], "hashes": H0},
                            "ai": [ai(), ai()]}}}


def hruns():
    return [{"F-005": ai(), "F-009": ai()}, {"F-005": ai(), "F-009": ai()}]


def test_a_moved_stage_hash_is_a_code_change():
    got = rr.check(HBASE, hruns(), {"F-005": hashed(bands="d" * 16), "F-009": hashed(["window_frame"])})
    assert got == ["F-005: code changed: hash bands"]


def test_a_habit_change_that_moves_a_job_without_that_habit_fails():
    codes = {"F-005": hashed(candidates="e" * 16), "F-009": hashed(["window_frame"], candidates="f" * 16)}
    got = rr.check(HBASE, hruns(), codes, changed={"window_frame"})
    assert "F-005: habit window_frame changed and moved candidates, but window_frame is not detected here" in got
    assert not any(g.startswith("F-009: habit") for g in got)          # detected there: only a code change
    assert "F-009: code changed: hash candidates" in got


def test_a_habit_change_that_moves_only_its_own_jobs_passes_the_isolation_check():
    codes = {"F-005": hashed(), "F-009": hashed(["window_frame"], candidates="f" * 16)}
    assert rr.habit_leaks(HBASE, codes, {"window_frame"}) == []
    assert rr.habit_leaks(HBASE, {"F-005": hashed(candidates="e" * 16)}, None) == []    # no commit: off


def test_update_refuses_a_habit_leak():
    codes = {"F-005": hashed(candidates="e" * 16), "F-009": hashed(["window_frame"])}
    with pytest.raises(ValueError, match="habit window_frame changed"):
        rr.updated(HBASE, hruns(), codes, changed={"window_frame"})
    new = rr.updated(HBASE, hruns(), {"F-005": hashed(), "F-009": hashed(["window_frame"], bands="9" * 16)},
                     changed={"window_frame"}, commit="def")
    assert new["commit"] == "def" and new["jobs"]["F-009"]["code"]["hashes"]["bands"] == "9" * 16
    assert new["jobs"]["F-009"]["code"]["habits"] == ["window_frame"]


def test_changed_habits_reads_git(tmp_path):
    import subprocess
    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)
    git("init", "-q")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    habits = tmp_path / "bim" / "reader" / "habits"
    habits.mkdir(parents=True)
    for n in ("__init__", "window_frame"):
        (habits / f"{n}.py").write_text("")
    assert rr.changed_habits("HEAD", tmp_path) == {"window_frame"}
    assert rr.changed_habits(None, tmp_path) is None


@pytest.mark.parametrize("now", [{}, {"candidates": "a" * 16}])
def test_baseline_hashes_and_no_or_fewer_current_hashes_is_every_stage_moved(now):
    """Fail closed: a job that now stops early (no scale, no title: no hashes) is a code change, never 'moved nothing'.
    Only a baseline with no hashes yet skips the hash check."""
    c = {**code(), "habits": [], "hashes": now}
    assert rr.moved(HBASE["jobs"]["F-005"]["code"], c) == list(rr.HASHED)
    assert rr.moved({"found": 1, "candidates": 1}, c) == []
    got = rr.check(HBASE, hruns(), {"F-005": c, "F-009": hashed(["window_frame"])})
    assert [g for g in got if "hash" in g] == [f"F-005: code changed: hash {k}" for k in rr.HASHED]
