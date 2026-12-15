"""Prompt bench, fix-turn unit (W1.75, ADR 0080): replay the live records of keyset_fix.v1 on the bench houses.

Records: tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX0n.run-{1,2}.json (opus, 15 Dec). A prompt or house change
moves the prompt sha256: the replay fails "prompt changed: record again" (`python -m evals.bench_keyset_fix --live`).
"""
import json

import pytest

from evals import bench_keyset_fix as B


@pytest.mark.parametrize("job", sorted(B.HOUSES))
@pytest.mark.parametrize("run", [1, 2])
def test_bench_fix_turn_replay_every_planted_miss_right(tmp_path, job, run):
    rec = json.loads(B.record_path(job, run).read_text(encoding="utf-8"))
    s = B.score(job, B.run_one(tmp_path, job, B.Replay(rec)))
    assert set(s["misses"]) == set(B.HOUSES[job]["truth"])
    for rule, m in s["misses"].items():
        assert m["outcome_right"] and m["node_right"] and m["place_right"] and m["taken"] and m["gone"], (rule, m)
