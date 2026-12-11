"""ADR 0048: firm lines sorted by kind; the headline counts measured and package lines only."""
import json

from evals import kinds as K
from evals import judge_nrm as N


def _l(ref, text, unit, qty):
    return {"ref": ref, "description": text, "unit": unit, "quantity": qty}


def test_rules_decide_measured_allowance_running():
    assert K.rule_kind(_l("R1", "Facing brickwork", "m2", 237)) == "measured"
    assert K.rule_kind(_l("R2", "Provisional sum for kitchen units", "item", 1)) == "allowance"
    assert K.rule_kind(_l("R3", "Allowance for skip hire", "m3", 6)) == "allowance"
    assert K.rule_kind(_l("R6", "Allow for removal of paving", "m2", 40)) == "measured"
    assert K.rule_kind(_l("R4", "Site manager", "weeks", 20)) == "running"
    assert K.rule_kind(_l("R5", "Kitchen", "item", 1)) is None


def test_model_tags_only_undecided_lines_and_caches():
    lines = [_l("R1", "Facing brickwork", "m2", 237), _l("R2", "Scaffolding", "item", 1), _l("R3", "Kitchen", "item", 1)]
    calls = []

    def call(text):
        calls.append(text)
        return json.dumps({"kinds": [{"line": "L1", "kind": "running"}, {"line": "L2", "kind": "package"}]}), 0.02
    cache, cost = K.tag(lines, call)
    assert [cache[N._key(x)] for x in lines] == ["measured", "running", "package"] and cost == 0.02
    assert "Facing brickwork" not in calls[0]
    K.tag(lines, call, cache)
    assert len(calls) == 1                                    # nothing new to ask


def test_headline_leaves_out_allowance_and_running():
    firm = [_l("R1", "Brick", "m2", 100), _l("R2", "Kitchen", "item", 1), _l("R3", "Scaffolding", "item", 1),
            _l("R4", "PS lighting", "item", 1)]
    kinds = {N._key(firm[0]): "measured", N._key(firm[1]): "package", N._key(firm[2]): "running",
             N._key(firm[3]): "allowance"}
    ours = [{"ref": "O1", "description": "brick", "unit": "m2", "quantity": 103}]
    v = {"R1": {"kind": "same", "ours": "O1"}, "R2": {"kind": "covers", "ours": "O1"},
         "R3": {"kind": "none", "ours": None}, "R4": {"kind": "none", "ours": None}}
    s = K.score(firm, kinds, v, ours)
    assert s["headline"] == 1.0 and s["old_coverage"] == 0.5
    assert s["qty_comparable"] == 1 and s["qty_ok"] == 1
