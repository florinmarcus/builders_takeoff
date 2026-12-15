"""NRM scorecard v2: a fixed master list of sub-element questions; a job asks only those it has; money-weighted
job score where priced; right drafts against the wrong job, uninformative questions flagged."""
from evals import judge_nrm as N
from evals import scorecard as S


def _l(ref, code, unit, q, text=None):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q, "description": text or ref}


def test_master_list_is_fixed_generic_and_unique():
    ids = [q for q, _, _ in S.QUESTIONS]
    assert len(ids) == len(set(ids)) and 40 <= len(ids) <= 70


def test_codes_map_to_sub_elements_specific_first():
    assert S.question("2.3.2") == "2.3.2" and S.question("2.3.3") == "2.3" and S.question("2.5.1") == "2.5.1"
    assert S.question("5.8.3") == "5.8.3" and S.question("5.8.6") == "5.8" and S.question("5.9.2") == "5"
    assert S.question("9") == "9" and S.question("9.2") == "9" and S.question("13.1") == "13"
    assert S.question("7.4") == "7" and S.question("8.6.1") == "8.6" and S.question("1.1.5") == "1.1"
    assert S.question("other") is None and S.question(None) is None


FIRM = [_l("R1", "2.5.1", "m2", 10), _l("R2", "2.3.2", "m2", 10), _l("R3", "2.6.1", "item", 1)]
KINDS = {N._key(f): "measured" for f in FIRM}
OURS = [_l("O1", "2.5.1", "m2", 10), _l("O2", "2.3.2", "m2", 20)]
GROUPS = [{"firm": ["R1"], "ours": ["O1"], "right": ["R1"]}, {"firm": ["R2"], "ours": ["O2"], "right": []}]


def test_a_job_asks_only_sub_elements_with_a_counted_line_of_his():
    c = S.card(FIRM, OURS, GROUPS, KINDS, {})
    assert set(c) == {"2.5.1", "2.3.2"}                       # windows: only an item line, so not asked ("-")
    assert c["2.3.2"]["qty_right"] == 0 and c["2.3.2"]["size_close"] == 0.5 and c["2.3.2"]["money_right"] is None


def test_job_score_is_money_weighted_where_priced_and_plain_elsewhere():
    priced = S.card(FIRM, OURS, GROUPS, KINDS, {"R1": 0.2, "R2": 0.6, "R3": 0.2})
    assert priced["2.5.1"]["his_share"] == 0.2 and priced["2.3.2"]["money_right"] == 0
    assert S.job_score(priced) == {"questions": 2, "weighting": "money", "plain": 0.5, "weighted": 0.25}
    assert S.job_score(S.card(FIRM, OURS, GROUPS, KINDS, {}))["weighting"] == "equal"
    assert S.job_score({})["weighted"] is None


def test_wrong_job_as_good_as_right_is_flagged():
    assert S.informative({"qty_right": 0.4}, {"qty_right": 0.1}) == "yes"
    assert S.informative({"qty_right": 0.2}, {"qty_right": 0.17}) == "no: wrong job as good"
    assert S.informative({"qty_right": 0.0}, {"qty_right": 0.0}) == "no: both 0"
    assert S.informative({"qty_right": 0.3}, None) is None


def test_pooled_counts_only_jobs_that_ask_the_question():
    c = S.card(FIRM, OURS, GROUPS, KINDS, {})
    p = S.pooled({"r": {"F-1": c, "F-2": {}}})
    assert p["2.5.1"]["jobs"] == 1 and p["2.5.1"]["qty_right"] == 1 and "2.6.1" not in p


def test_tighter_tolerance_rebuilds_quantity_right_from_the_groups():
    firm = [_l("R1", "2.5.1", "m2", 10)]
    ours = [_l("O1", "2.5.1", "m2", 12)]                       # 20% over
    groups = [{"firm": ["R1"], "ours": ["O1"], "right": ["R1"]}]
    assert S.right_at(firm, ours, groups, 0.25) == {"R1"} and S.right_at(firm, ours, groups, 0.10) == set()
    kinds = {N._key(firm[0]): "measured"}
    assert S.card(firm, ours, groups, kinds, {})["2.5.1"]["qty_right"] == 1
    assert S.card(firm, ours, groups, kinds, {}, tol=0.10)["2.5.1"]["qty_right"] == 0


def _c(q, n=1):
    return {"2.5.1": {"qty_right": q, "counted": n}}


def test_flag_is_on_the_wrong_mean_and_best_of_5_only_where_the_question_has_enough_lines():
    right = {"r1": {"F-1": _c(0.6, 25), "F-2": _c(0.2, 3)}, "r2": {"F-1": _c(0.4, 25), "F-2": _c(0.2, 3)}}
    wrong = {"w1": {"F-1": _c(0.1), "F-2": _c(0.0)}, "w2": {"F-1": _c(0.48), "F-2": _c(0.2)}}
    s = S.spread(right, wrong)["2.5.1"]
    assert s["right"] == 0.35 and s["wrong_mean"] == 0.195 and s["flag"] == "yes"
    assert s["tested_jobs"] == 1 and s["close_jobs"] == 1        # F-1 (25 lines): best 48% vs 50%; F-2 untested
    s = S.spread(right, wrong, min_lines=30)["2.5.1"]
    assert s["tested_jobs"] == 0 and s["close_jobs"] is None
    close = {"w1": {"F-1": _c(0.45), "F-2": _c(0.2)}}
    assert S.spread(right, close)["2.5.1"]["flag"] == "no: wrong job as good"
    assert S.spread(right, {})["2.5.1"]["flag"] is None


def test_headline_separates_only_when_every_right_draft_beats_every_wrong(tmp_path):
    import json

    def put(run, job, q):
        d = tmp_path / run / job / "plain"
        d.mkdir(parents=True)
        (d / "judge-flow.json").write_text(json.dumps({"score": {"headline_qty": q, "count_mode": "plain"}}))
    put("r1", "F-001", 0.3), put("r2", "F-001", 0.2), put("w1", "F-001", 0.1), put("w2", "F-001", 0.25)
    h = S.headline([tmp_path / "r1", tmp_path / "r2"], [tmp_path / "w1", tmp_path / "w2"])["F-001"]
    assert h["right"] == [0.3, 0.2] and not h["separates"] and h["gap"] == -0.05


def test_once_counts_layers_once_in_the_rebuilt_tolerance():
    """Three firm layers of one 100 m2 area vs our 100: plain 300 vs 100, once 100 vs 100 (judge_flow.side_total)."""
    firm = [_l(r, "3.3.2", "m2", 100) for r in ("R1", "R2", "R3")]
    ours = [_l("O1", "3.3.2", "m2", 100)]
    groups = [{"firm": ["R1", "R2", "R3"], "ours": ["O1"], "right": []}]
    assert S.right_at(firm, ours, groups, 0.25) == set()
    assert S.right_at(firm, ours, groups, 0.25, once=True) == {"R1", "R2", "R3"}
    kinds = {N._key(f): "measured" for f in firm}
    assert S.card(firm, ours, groups, kinds, {}, tol=0.25, once=True)["3.3.2"]["qty_right"] == 1


def test_headline_once_reads_the_rebuilt_score(tmp_path, monkeypatch):
    import json
    from evals import judge_flow as F, money_right as M
    for run, s in (("r1", 0.2), ("w1", 0.1)):
        d = tmp_path / run / "F-001" / "plain"
        d.mkdir(parents=True)
        (d / F.OUT_FILE).write_text(json.dumps({"score": {"headline_qty": s, "count_mode": "plain"}}))
    monkeypatch.setattr(M, "regroup", lambda g, jd, once=False, **kw: ([], {"headline_qty": 0.5 if jd.parent.name == "r1" and once else 0.2 if jd.parent.name == "r1" else 0.1}))
    assert S.headline([tmp_path / "r1"], [tmp_path / "w1"])["F-001"]["right"] == [0.2]
    assert S.headline([tmp_path / "r1"], [tmp_path / "w1"], tmp_path, once=True)["F-001"]["right"] == [0.5]
