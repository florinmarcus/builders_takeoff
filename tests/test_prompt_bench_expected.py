"""Prompt bench, expected-set rewriter (W1.86, ADR 0085): replay the live records of expected_rewrite.v1 on the
synthetic job T-EX01. No live call in CI.

Records: tests/fixtures/prompt-bench/expected_rewrite.v1/T-EX01.run-{1,2}.json (opus, 15 Dec). A prompt or node
change moves the prompt sha256: the replay fails "prompt changed: record again" (`python -m evals.bench_expected --live`).
"""
import json

import pytest

from evals import bench_expected as B
from evals import expected_set as E


def _replay(run: int) -> dict:
    rec = json.loads(B.record_path(run).read_text(encoding="utf-8"))
    return B.run_one(B.Replay(rec), run)


@pytest.mark.parametrize("run", [1, 2])
def test_bench_rewriter_replay_places_the_split_lines_the_light_and_the_sum(run):
    s = B.score(_replay(run))
    for ref in ("R2", "R3", "R4", "R6", "R8", "R11"):                # R9 (make-up concrete) is the hard one
        assert s[ref]["node_right"] and s[ref]["storey_right"], (run, ref)


def test_bench_two_live_runs_disagree_on_one_line_only_and_it_goes_to_the_verifier():
    d = E.diff(_replay(1), _replay(2))
    assert d["counts"] == {"lines": 7, "agreed": 6, "disputed": 1} and list(d["disputed"]) == ["R9"]
