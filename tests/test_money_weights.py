"""Money weights: similar-line rates, active share (money mix vs the firm's), capped line weights, risk ranking."""
import pytest

from evals import money_weights as W


def _l(ref, code, unit, q, text=None):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q, "description": text or ref}


FIRM = [_l("R1", "2.5.1", "m2", 10, "facing brick outer leaf"), _l("R2", "2.5.1", "m2", 10, "wall ties stainless"),
        _l("R3", "2.3.2", "m2", 10, "roof tiles on battens")]
RATES = {"R1": 10.0, "R2": 1.0, "R3": 30.0}


def test_our_line_takes_the_rate_of_his_most_similar_line_not_the_group_mean():
    lib = W.library(FIRM, RATES)
    assert W.similar_rate(_l("O1", "2.5.1", "m2", 5, "stainless wall ties to cavity"), lib) == (1.0, "similar")
    assert W.similar_rate(_l("O2", "2.5.1", "m2", 5, "facing brick to match"), lib) == (10.0, "similar")


def test_no_similar_line_falls_back_to_the_group_median_then_none():
    lib = W.library(FIRM, RATES)
    assert W.similar_rate(_l("O1", "2.5.1", "m2", 5, "render"), lib) == (5.5, "group")
    assert W.similar_rate(_l("O2", "5.8.1", "nr", 5, "socket"), lib) == (None, "none")


def test_provisional_sums_get_no_weight():
    money, how = W.our_money([_l("O1", "2.5.1", "m2", 5, "Provisional sum: brick repairs")], W.library(FIRM, RATES))
    assert money == {} and how == {"provisional": 1}


def test_same_take_off_gives_zero_active_share_and_level_one():
    s = W.active_share(FIRM, [dict(f, ref="O" + f["ref"]) for f in FIRM], RATES)
    assert s["active_share"] == 0 and s["level"] == 1


def test_missing_the_roof_moves_its_share_of_the_money():
    s = W.active_share(FIRM, [dict(f, ref="O" + f["ref"]) for f in FIRM[:2]], RATES)   # walls 110 of 410
    assert s["active_share"] == pytest.approx(300 / 410, abs=1e-4)
    assert s["top_active"][0]["key"] == "2.3|m2" and s["top_active"][0]["ours"] == 0


def test_line_weights_cap_then_share_again():
    ours = [_l("O1", "2.3.2", "m2", 100, "roof tiles"), _l("O2", "2.5.1", "m2", 1, "facing brick")]
    w = W.line_weights(ours, W.library(FIRM, RATES), cap=0.10)
    assert set(w) == {"O1", "O2"} and sum(w.values()) == pytest.approx(1) and w["O1"] > w["O2"]


def test_risk_ranks_by_weight_times_miss_rate_with_unit_fallback():
    ours = [_l("O1", "2.5.1", "m2", 1), _l("O2", "2.3.2", "m2", 1)]
    firm = [_l("R1", "2.5.1", "m2", 1), _l("R2", "2.3.2", "m2", 1), _l("R3", "2.3.2", "m2", 1)]
    mr = W.miss_rates([(firm, {"R1", "R2", "R3"}, {"R1", "R2"})])
    assert mr["2.3|m2"] == 0.5 and mr["2.5|m2"] == 0 and mr["*|m2"] == 1 / 3
    assert [x["ref"] for x in W.risk_list(ours, {"O1": 0.6, "O2": 0.4}, mr)] == ["O2", "O1"]


def test_caught_counts_missed_money_in_groups_the_lines_touch():
    groups = [{"firm": ["R1"], "ours": ["O1"]}, {"firm": ["R2"], "ours": ["O2"]}]
    assert W.caught(["O1"], groups, {"R1": 0.3, "R2": 0.1}) == pytest.approx(0.75)
    assert W.caught(["O9"], groups, {"R1": 0.3}) == 0
    assert W.caught(["O1"], groups, {}) is None
