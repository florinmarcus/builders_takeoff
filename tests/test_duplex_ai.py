"""AI mode's truth and score, and its ratchet (design: bim-reader.md, "The loop that stops us going in circles").
Pure: candidates and walls written by hand; the tool's own end to end with the FAKE expert is marked `bim`.
"""
import json
import sys
from pathlib import Path

import pytest

from evals.duplex_ai import (
    INSIDE,
    NOT_A_WALL,
    OUTSIDE,
    fake_expert,
    score_ai,
    truly_missing,
    truth_of,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ORIGIN, K = (100.0, 300.0), 20.0                       # model (0, 0) at paper (100, 300); 20 paper mm a metre
EXT = [[(0, 0), (10, 0), (10, 0.3), (0, 0.3)]]          # one external wall along the south, metres
OTHER = [[(4.9, 0.3), (5.1, 0.3), (5.1, 6), (4.9, 6)]]  # one inside wall


def cand(i, a, b):
    p = lambda q: (ORIGIN[0] + q[0] * K, ORIGIN[1] - q[1] * K)
    return {"id": i, "axis_mm": [list(p(a)), list(p(b))]}


CANDS = [cand("C1", (0, 0.15), (10, 0.15)), cand("C2", (5, 0.3), (5, 6)), cand("C3", (2, 4), (3, 4))]


def test_the_truth_comes_from_the_reference_walls():
    assert truth_of(CANDS, ORIGIN, K, EXT, OTHER) == {"C1": OUTSIDE, "C2": INSIDE, "C3": NOT_A_WALL}


def test_the_fake_expert_is_the_truth_and_nothing_else():
    t = truth_of(CANDS, ORIGIN, K, EXT, OTHER)
    assert fake_expert(t) == {"labels": t, "missed_here": []}


def test_a_tile_an_external_wall_crosses_with_no_true_outside_candidate_is_truly_missing():
    t = {"C1": NOT_A_WALL}
    tiles = [{"id": "t01", "box_mm": [90, 280, 150, 320], "ids": ["C1"]},        # holds the wall's west end
             {"id": "t02", "box_mm": [90, 100, 150, 150], "ids": []}]           # far north: no wall
    assert truly_missing(tiles, t, ORIGIN, K, EXT) == {"t01"}


def test_the_ai_is_scored_against_the_truth():
    truth = {"C1": OUTSIDE, "C2": INSIDE, "C3": NOT_A_WALL, "C4": NOT_A_WALL}
    expert = {"C1": OUTSIDE, "C2": NOT_A_WALL, "C3": NOT_A_WALL, "C4": OUTSIDE}
    s = score_ai(truth, expert, {"C1": NOT_A_WALL}, ["t01", "t02"], {"t02"}, 3, 4, False)
    assert s == {"noise_thrown_out": 0.5, "real_walls_kept": 1.0, "wrong_labels": 2, "false_missed_here": 1,
                 "disagreements": 1, "paired_within_10": 3, "walls": 4, "closed": False}


def row(**k):
    base = {"real_walls_kept": 1.0, "noise_thrown_out": 1.0, "paired_within_10": 4, "closed": True,
            "wrong_labels": 0, "false_missed_here": 0}
    return {**base, **k}


def test_the_duplex_ratchet_uses_the_noise_band_per_flavour():
    import duplex_ai_run as d
    base = {"flavours": {"plain": [row(), row(wrong_labels=1)]}}
    assert d.check(base, [{"plain": row(wrong_labels=1)}, {"plain": row(wrong_labels=2)}]) == []
    got = d.check(base, [{"plain": row(wrong_labels=2)}, {"plain": row(wrong_labels=3)}])
    assert got == ["plain: wrong_labels [0, 1] -> [2, 3]"]
    got = d.check(base, [{"plain": row(closed=False)}, {"plain": row(closed=False)}])
    assert got == ["plain: closed [True, True] -> [False, False]"]


@pytest.mark.bim
def test_the_tool_scores_a_fake_expert_as_perfect(tmp_path, monkeypatch):
    pytest.importorskip("pymupdf")
    import duplex_ai_run as d

    from tests.test_bim_plans import (
        duplex as _d,  # noqa: F401  (caches the pinned model)
    )
    request_model = None
    try:
        d.prepare(tmp_path)
    except SystemExit:
        pytest.skip("the pinned Duplex model is not cached")
    t = json.loads((tmp_path / "plain" / "truth.json").read_text())
    (tmp_path / "e.json").write_text(json.dumps(fake_expert(t["labels"])))
    r = d.score(tmp_path, "plain", tmp_path / "e.json", tmp_path / "e.json")
    assert request_model is None
    assert r["real_walls_kept"] == 1.0 and r["noise_thrown_out"] == 1.0 and r["wrong_labels"] == 0
    assert r["paired_within_10"] == 4 and r["closed"] is True
