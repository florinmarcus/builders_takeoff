"""NRM scorecard: fixed questions per NRM element, answered on quantity and on cost."""
from evals import judge_nrm as N
from evals import scorecard as S


def _l(ref, code, unit, q, text=None):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q, "description": text or ref}


def test_codes_map_to_fixed_questions():
    assert S.question("2.5.1") == "2.5" and S.question("1.1.3") == "1" and S.question("5.8.1") == "5.8"
    assert S.question("5.12.1") == "5.10+" and S.question("8.6.1") == "8.6" and S.question("8.2.1") == "8"
    assert S.question("9") == "0/9/13" and S.question("13.1") == "0/9/13" and S.question("2.10.1") is None


def test_card_answers_quantity_and_cost_per_element():
    firm = [_l("R1", "2.5.1", "m2", 10, "facing brick"), _l("R2", "2.3.2", "m2", 10, "roof tiles"),
            _l("R3", "2.3.2", "item", 1, "roof sundries")]
    kinds = {N._key(f): "measured" for f in firm}
    ours = [_l("O1", "2.5.1", "m2", 10, "facing brick"), _l("O2", "2.3.2", "m2", 20, "roof tiles")]
    groups = [{"firm": ["R1"], "ours": ["O1"], "right": ["R1"]}, {"firm": ["R2"], "ours": ["O2"], "right": []}]
    weights = {"R1": 0.2, "R2": 0.6, "R3": 0.2}
    c = S.card(firm, ours, groups, kinds, weights, {"R1": 10.0, "R2": 30.0})
    assert c["2.5"] == {"his_lines": 1, "counted": 1, "his_share": 0.2, "qty_right": 1.0, "size_close": 1.0,
                        "money_right": 1.0, "cost_close": 1.0}
    assert c["2.3"]["his_share"] == 0.8 and c["2.3"]["qty_right"] == 0 and c["2.3"]["size_close"] == 0.5
    assert c["2.3"]["money_right"] == 0 and c["2.3"]["cost_close"] == 0.5


def test_unpriced_job_answers_quantity_only_and_pooled_skips_missing():
    firm = [_l("R1", "2.5.1", "m2", 10)]
    c = S.card(firm, [], [], {N._key(firm[0]): "measured"}, {}, {})
    assert c["2.5"]["qty_right"] == 0 and c["2.5"]["size_close"] == 0 and c["2.5"]["money_right"] is None
    p = S.pooled({"r": {"F-1": c, "F-2": {}}})
    assert p["2.5"]["jobs"] == 1 and p["2.5"]["qty_right"] == 0 and p["2.5"]["cost_close"] is None
