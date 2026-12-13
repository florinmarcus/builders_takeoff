"""Money right: each counted firm line weighted by its share of the firm's priced total; misses split by cause."""
from evals import judge_nrm as N
from evals import money_right as M


def _f(ref, unit, q=10.0, code="2.5.1"):
    return {"ref": ref, "description": f"line {ref}", "unit": unit, "quantity": q, "code": code}


FIRM = [_f("R1", "m2"), _f("R2", "m2"), _f("R3", "m"), _f("R4", "nr"), _f("R5", "item", 1.0)]
KINDS = {N._key(f): "measured" for f in FIRM[:4]} | {N._key(FIRM[4]): "package"}
OURS = [{"ref": "O1", "unit": "m2", "quantity": 10.0}, {"ref": "O2", "unit": "m2", "quantity": 30.0},
        {"ref": "O3", "unit": "m2", "quantity": 5.0}]
GROUPS = [{"firm": ["R1"], "ours": ["O1"], "right": ["R1"]},      # right
          {"firm": ["R2"], "ours": ["O2"], "right": []},          # ours in his unit, 3x: wrong amount
          {"firm": ["R3"], "ours": ["O3"], "right": []},          # ours only in m2, his in m: different unit
          {"firm": ["R4"], "ours": [], "right": []}]              # nothing of ours: not found
W = {"R1": 0.1, "R2": 0.4, "R3": 0.2, "R4": 0.1, "R5": 0.2}


def test_causes_split_every_counted_line():
    c = M.causes(FIRM, OURS, GROUPS, M.base_refs(FIRM, KINDS))
    assert c == {"R1": "right", "R2": "wrong_amount", "R3": "different_unit", "R4": "not_found"}


def test_money_right_weights_lines_by_their_share_and_leaves_item_lines_outside():
    s = M.money_right(FIRM, OURS, GROUPS, KINDS, W)
    assert s["headline_qty"] == 0.25                    # one line of four
    assert s["money_right"] == 0.125                    # 0.1 of 0.8 counted money
    assert s["money_by_cause"] == {"right": 0.125, "wrong_amount": 0.5, "different_unit": 0.25, "not_found": 0.125}
    assert s["counted_share_of_money"] == 0.8           # R5 (item, package) is outside quantity right
    assert [m["ref"] for m in s["top_misses"]] == ["R2", "R3", "R4"]
    assert s["top_misses"][0] == {"ref": "R2", "code": "2.5.1", "unit": "m2", "share_of_total": 0.4,
                                  "cause": "wrong_amount"}


def test_job_without_prices_gives_none_not_zero():
    s = M.money_right(FIRM, OURS, GROUPS, KINDS, {})
    assert s["money_right"] is None and s["counted_share_of_money"] is None and s["top_misses"] == []
    assert s["headline_qty"] == 0.25


def test_line_missing_from_groups_counts_as_not_found():
    s = M.money_right(FIRM, OURS, GROUPS[:1], KINDS, W)
    assert s["money_by_cause"]["not_found"] == 0.875                       # R2, R3, R4: 0.7 of 0.8


def _job(tmp_path, firm, groups_saved, score_saved):
    """A made-up job folder: saved judge-flow.json (pieces, groups as saved) and the golden kinds file."""
    import json
    from evals import judge_flow as F, kinds as K
    jd = tmp_path / "run" / "F-001"
    (jd / "plain").mkdir(parents=True)
    (jd / "plain" / F.OUT_FILE).write_text(json.dumps({"pieces": {}, "qty_groups": groups_saved, "score": score_saved | {"count_mode": "plain"}}))
    g = tmp_path / "golden" / "F-001"
    g.mkdir(parents=True)
    (g / K.FILE).write_text(json.dumps({N._key(f): "measured" for f in firm}))
    return tmp_path / "golden", jd


def test_once_rebuilds_the_groups_by_the_counting_rule_and_off_keeps_the_saved_ones(tmp_path, monkeypatch):
    """Three firm layers of one 100 m2 ceiling vs our one 100 m2 line: plain sums 300 vs 100 (wrong), counted once
    100 vs 100 (right). Off: the saved groups exactly, so no change for anyone not asking for once."""
    from evals import judge_flow as F, qty_groups as Q
    firm = [_f(r, "m2", 100.0, "3.3.2") for r in ("R1", "R2", "R3")]
    ours = [{"ref": "O1", "unit": "m2", "quantity": 100.0, "description": "ceiling"}]
    saved = [{"firm": ["R1", "R2", "R3"], "ours": ["O1"], "right": []}]
    golden, jd = _job(tmp_path, firm, saved, {"headline_qty": 0.0})
    monkeypatch.setattr(Q, "job_lines", lambda g, j, once=False: ([dict(f) for f in firm], [dict(o) for o in ours]))
    monkeypatch.setattr(F, "match_groups", lambda *a, **k: [{"firm": ["R1", "R2", "R3"], "ours": ["O1"]}])
    off, s_off = M.regroup(golden, jd)
    assert off == saved and s_off == {"headline_qty": 0.0, "count_mode": "plain"}
    on, s_on = M.regroup(golden, jd, once=True)
    assert on[0]["right"] == ["R1", "R2", "R3"] and s_on["headline_qty"] == 1.0
    w = {"R1": 0.5, "R2": 0.3, "R3": 0.2}
    monkeypatch.setattr(M, "load_weights", lambda wdir, job: w)
    assert M.job_money(golden, tmp_path, jd)["money_right"] == 0.0
    assert M.job_money(golden, tmp_path, jd, once=True)["money_right"] == 1.0
