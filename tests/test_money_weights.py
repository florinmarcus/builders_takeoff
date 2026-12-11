"""Money weights: active share (money mix vs the firm's), pooled rates, capped line weights, risk ranking."""
import pytest

from evals import money_weights as W


def _l(ref, code, unit, q):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q, "description": ref}


RATES = {"2.5.1|m2": [100.0, 10.0], "2.3.2|m2": [300.0, 10.0]}        # rate 10 and 30 per m2


def test_same_mix_gives_zero_active_share_and_level_one():
    firm = [_l("R1", "2.5.1", "m2", 10), _l("R2", "2.3.2", "m2", 10)]
    s = W.active_share(firm, [_l("O1", "2.5.1", "m2", 10), _l("O2", "2.3.2", "m2", 10)], RATES)
    assert s["active_share"] == 0 and s["level"] == 1


def test_double_everything_keeps_the_mix_but_level_shows_it():
    firm = [_l("R1", "2.5.1", "m2", 10), _l("R2", "2.3.2", "m2", 10)]
    s = W.active_share(firm, [_l("O1", "2.5.1", "m2", 20), _l("O2", "2.3.2", "m2", 20)], RATES)
    assert s["active_share"] == 0 and s["level"] == 2


def test_missing_the_roof_moves_three_quarters_of_the_money():
    firm = [_l("R1", "2.5.1", "m2", 10), _l("R2", "2.3.2", "m2", 10)]          # walls 25%, roof 75%
    s = W.active_share(firm, [_l("O1", "2.5.1", "m2", 10)], RATES)
    assert s["active_share"] == 0.75
    assert s["top_active"][0] == {"key": "2.3.2|m2", "active": -0.75, "his": 0.75, "ours": 0.0}


def test_our_line_in_a_unit_he_did_not_price_is_unpriced_not_weighted():
    firm = [_l("R1", "2.5.1", "m2", 10)]
    s = W.active_share(firm, [_l("O1", "2.5.1", "m2", 10), _l("O2", "2.5.1", "m", 10)], RATES)
    assert s["active_share"] == 0 and s["our_lines_unpriced"] == 0.5


def test_rates_pool_over_jobs_and_roll_up_to_element():
    t = W.rate_table([{"2.5.1|m2": [100.0, 10.0]}, {"2.5.2|m2": [300.0, 10.0]}], "element")
    assert t == {"2.5|m2": 20.0}


def test_line_weights_cap_one_big_line_then_share_again():
    ours = [_l("O1", "2.3.2", "m2", 100), _l("O2", "2.5.1", "m2", 1), _l("O3", "9.9.9", "m2", 1)]
    w = W.line_weights(ours, W.rate_table([RATES]), W.rate_table([RATES], "element"), cap=0.10)
    assert set(w) == {"O1", "O2"}                                               # no rate: no weight
    assert abs(sum(w.values()) - 1) < 1e-9 and w["O1"] > w["O2"]


def test_risk_ranks_by_weight_times_miss_rate_with_unit_fallback():
    ours = [_l("O1", "2.5.1", "m2", 1), _l("O2", "2.3.2", "m2", 1)]
    firm = [_l("R1", "2.5.1", "m2", 1), _l("R2", "2.3.2", "m2", 1), _l("R3", "2.3.2", "m2", 1)]
    mr = W.miss_rates([(firm, {"R1", "R2", "R3"}, {"R1", "R2"})])
    assert mr["2.3|m2"] == 0.5 and mr["2.5|m2"] == 0 and mr["*|m2"] == 1 / 3
    risk = W.risk_list(ours, {"O1": 0.6, "O2": 0.4}, mr)
    assert [x["ref"] for x in risk] == ["O2", "O1"]


def test_caught_counts_missed_money_in_groups_the_lines_touch():
    groups = [{"firm": ["R1"], "ours": ["O1"]}, {"firm": ["R2"], "ours": ["O2"]}]
    assert W.caught(["O1"], groups, {"R1": 0.3, "R2": 0.1}) == pytest.approx(0.75)
    assert W.caught(["O9"], groups, {"R1": 0.3}) == 0
    assert W.caught(["O1"], groups, {}) is None
