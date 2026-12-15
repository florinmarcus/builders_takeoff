"""Prompt bench, expected-set rewriter (W1.86, W1.87, ADR 0085, 0086): replay the live records of the rewriter on the
synthetic jobs T-EX01 and T-EX02. No live call in CI.

Records: tests/fixtures/prompt-bench/expected_rewrite.v2/T-EX0n.run-{1,2}.json (opus, 15 Dec, W1.87), and the v1
records of W1.86 (expected_rewrite.v1/T-EX01), replayed with the v1 prompt. A prompt or node change moves the prompt
sha256: the replay fails "prompt changed: record again" (`python -m evals.bench_expected --live`).
"""
import json

import pytest

from evals import bench_expected as B
from evals import expected_set as E

V1 = E.PROMPTS / "expected_rewrite.v1.md"


def _replay(run: int, job: str = B.JOB, prompt_file=E.REWRITE) -> dict:
    rec = json.loads(B.record_path(run, prompt_file, job).read_text(encoding="utf-8"))
    return B.run_one(B.Replay(rec), run, job, prompt_file)


# ------------------------------------------------------------------------------------------- v1 (W1.86)
@pytest.mark.parametrize("run", [1, 2])
def test_bench_v1_rewriter_replay_places_the_split_lines_the_light_and_the_sum(run):
    s = B.score(_replay(run, prompt_file=V1))
    for ref in ("R2", "R3", "R4", "R6", "R8", "R11"):                # R9 (make-up concrete) is the hard one
        assert s[ref]["node_right"] and s[ref]["storey_right"], (run, ref)


def test_bench_v1_two_live_runs_disagree_on_one_line_only_and_it_goes_to_the_verifier():
    d = E.diff(_replay(1, prompt_file=V1), _replay(2, prompt_file=V1))
    assert d["counts"] == {"lines": 7, "agreed": 6, "disputed": 1} and list(d["disputed"]) == ["R9"]


# ------------------------------------------------------------------------------------------- v2 (W1.87)
@pytest.mark.parametrize("run", [1, 2])
def test_bench_v2_keeps_t_ex01(run):
    s = B.score(_replay(run))
    for ref in ("R2", "R3", "R4", "R6", "R8", "R11"):                # R9: no_node in both v2 runs (no node holds it)
        assert s[ref]["node_right"] and s[ref]["storey_right"], (run, ref)


@pytest.mark.parametrize("run", [1, 2])
def test_bench_v2_places_parts_alternatives_fire_doors_and_walls_below_dpc(run):
    s = B.score(_replay(run, B.JOB2), B.JOB2)
    assert all(v["node_right"] and v["storey_right"] and v["part_right"] and v["alt_right"] for v in s.values()), \
        {r: v for r, v in s.items() if not all(v.values())}


def test_bench_v2_expected_set_takes_supply_and_install_once_keeps_one_option_and_converts_by_two_dimensions():
    r1, r2 = _replay(1, B.JOB2), _replay(2, B.JOB2)
    d = E.diff(r1, r2, B.LINES2, B.nodes(B.JOB2))
    assert d["counts"] == {"lines": 15, "agreed": 15, "disputed": 0, "by_check": 0}
    exp = E.build_expected(B.LINES2, d, None, B.nodes(B.JOB2), B.JOB2)
    q = {x["node"]: x["quantity"] for x in exp["lines"]}
    assert q["balustrade.juliet_guard_nr"] == 2.0 and q["fence.timber_gate_nr"] == 1.0          # not 4, not 2
    assert q["paving.resin_bound_gravel_m2"] == 350.0 and "paving.asphalt_surface_m2" not in q   # one option
    assert q["fnd.concrete_m"] == 70.0                                                            # 9.45 / 0.6 / 0.225
    assert "wall_finish.plasterboard_board" in q and q["wall_finish.plasterboard_board"] == 120.0  # board alone


# ---------------------------------------------------------------------- measure (W1.87 rule 7, T-EX03)
def _measure(run: int) -> dict:
    rec = json.loads(B.record_path(run, E.MEASURE, B.JOB3).read_text(encoding="utf-8"))
    return B.measure3(B.Replay(rec), run)


@pytest.mark.parametrize("run", [1, 2])
def test_bench_measure_reads_the_wall_height_and_slab_thickness_from_the_section_and_finds_no_hardcore_depth(run):
    assert all(B.score3(_measure(run)).values())


def test_bench_measure_two_runs_convert_the_foundation_wall_to_metres():
    exp = E.build_expected(B.LINES3, B.diff3(), None, B.nodes(B.JOB3), B.JOB3, (_measure(1), _measure(2)))
    q = {x["node"]: x["quantity"] for x in exp["lines"]}
    assert q == {"fnd_wall.cavity_m": 42.0, "low_floor.concrete_slab_m2": 40.0}
    assert [(x["ref"], x["why"]) for x in exp["not_scored"]] == [("R4", "unit_differs")]
