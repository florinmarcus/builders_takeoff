"""Technical golden set, level 1: judge and score on invented cases with known answers (tech-golden.md).

Each case plants one trap a scorer bug would fall into, runs through the real scorer path (judge_flow.judge_job
from the judge's saved answers, qty_compare.rescore, money_right, ledger, compare) with no model, and asserts its
exact numbers. Headline mode: pair judge, count once (method.md); the other modes are asserted beside it.
"""
import json

import pytest

from evals import compare as C
from evals import judge_flow as F
from evals import ledger as LG
from evals import money_right as M
from evals import qty_compare as QC
from extract import keyed as KD
from extract import keyset as KS
from tests.tech_golden import l1 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l1]


def _modes(r: dict) -> dict:
    """Quantity right of one judged job under each count mode; the file ends in once (the headline)."""
    out = {"plain": r["plain"]["headline_qty"]}
    for name, once, join in (("plain+join", False, True), ("once+join", True, True), ("once", True, False)):
        out[name] = QC.rescore(r["golden"], r["jd"], once=once, join=join)["headline_qty"]
    return out


def _ledger(r: dict) -> list[dict]:
    return LG.qty_rows(r["golden"], r["weights"], [r["run"]], "tech golden", "test", "2026-12-13", once=True)


def test_l1_01_tolerance_edge(tmp_path):
    c = T.case("T-L1-01")
    r = T.pair_job(tmp_path, c["job"], c)
    s = r["plain"]
    assert (s["measured_n"], s["measured_covered"], s["qty_lines"], s["qty_right"]) == (4, 4, 4, 4)
    assert (s["qty_comparable"], s["qty_ok"]) == (4, 1)                    # pair check: only 4.9% is within 5%
    assert _modes(r) == {"plain": 1.0, "plain+join": 1.0, "once+join": 1.0, "once": 1.0}
    assert M.job_money(r["golden"], r["weights"], r["jd"], once=True)["money_right"] == 1.0
    row = _ledger(r)[0]
    assert (row["job"], row["qty_lines"], row["qty_right"], row["money_right"], row["count_mode"]) == \
           (c["job"], 4, 4, 1.0, "once")
    # the twin: 25.1% over is wrong
    twin = [dict(o, quantity=c["twin"].get(o["id"], o["quantity"])) for o in c["ours"]]
    r2 = T.pair_job(tmp_path / "twin", c["job"], c, twin)
    assert _modes(r2)["once"] == 0.75
    m = M.job_money(r2["golden"], r2["weights"], r2["jd"], once=True)
    assert m["money_right"] == 0.6 and m["money_by_cause"]["wrong_amount"] == 0.4


def test_l1_02_unit_mismatch_and_also(tmp_path):
    c = T.case("T-L1-02")
    r = T.pair_job(tmp_path, c["job"], c)
    assert (r["plain"]["qty_lines"], r["plain"]["qty_right"]) == (4, 3)   # the item line is outside the base
    assert _modes(r) == {"plain": 0.75, "plain+join": 0.75, "once+join": 0.75, "once": 0.75}
    m = M.job_money(r["golden"], r["weights"], r["jd"], once=True)
    assert m["money_right"] == round(0.75 / 0.95, 4)
    assert m["money_by_cause"]["different_unit"] == round(0.2 / 0.95, 4)
    assert m["counted_share_of_money"] == 0.95
    # without the draft beside it, our window line has no second unit: the windows are lost
    r2 = T.pair_job(tmp_path / "no-also", c["job"], c, also=False)
    assert _modes(r2)["once"] == 0.5


def test_l1_03_storey_split_with_and_without_the_join(tmp_path):
    c = T.case("T-L1-03")
    r = T.pair_job(tmp_path, c["job"], c)
    assert _modes(r) == {"plain": 0.0, "plain+join": 0.25, "once": 0.5, "once+join": 0.75}
    s = QC.rescore(r["golden"], r["jd"], once=True, join=True)
    assert s["storey_joins"] == 1 and s["count_mode"] == "once+join"      # our FF skirting joins its GF sibling
    s = QC.rescore(r["golden"], r["jd"], once=True)                       # back to the headline mode
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    ceil = next(g for g in data["qty_groups"] if r["refs"]["F1"] in g["firm"])
    assert ceil["firm"] == sorted([r["refs"]["F1"], r["refs"]["F2"]]) and len(ceil["ours"]) == 3
    assert sorted(ceil["right"]) == sorted([r["refs"]["F1"], r["refs"]["F2"]])
    assert M.job_money(r["golden"], r["weights"], r["jd"], once=True)["money_right"] == 0.6


def test_l1_04_double_count_inner_and_outer_leaf(tmp_path):
    c = T.case("T-L1-04")
    r = T.pair_job(tmp_path, c["job"], c)
    assert _modes(r) == {"plain": 0.0, "plain+join": 0.0, "once+join": 0.25, "once": 0.25}
    assert M.job_money(r["golden"], r["weights"], r["jd"], once=True)["money_right"] == 0.5


def test_l1_05_wrong_job_scores_zero(tmp_path):
    c = T.case("T-L1-05")
    r = T.pair_job(tmp_path, c["job"], c)
    s = r["plain"]
    assert (s["measured"], s["headline"]) == (1.0, 1.0)                    # every kind of work found ...
    assert _modes(r) == {"plain": 0.0, "plain+join": 0.0, "once+join": 0.0, "once": 0.0}   # ... none right
    m = M.job_money(r["golden"], r["weights"], r["jd"], once=True)
    assert m["money_right"] == 0.0 and m["money_by_cause"]["wrong_amount"] == 1.0


def test_l1_06_generic_node_never_proves_a_match(tmp_path):
    c = T.case("T-L1-06")
    r = T.node_job(tmp_path, c["job"], c)
    s = QC.rescore(r["golden"], r["jd"], once=True)
    assert (s["qty_lines"], s["qty_right"], s["headline_qty"]) == (4, 2, 0.5)
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    assert sorted(g["node"] for g in data["qty_groups"] if g["generic"]) == ["ext_wall.general_m2",
                                                                             "int_wall.unspecified"]
    assert QC.rescore(r["golden"], r["jd"], once=False)["headline_qty"] == 0.5
    with pytest.raises(F.ModeError):              # the code pull mends the pair judge's groups only (ADR 0076)
        QC.rescore(r["golden"], r["jd"], once=True, pull=True)
    row = _ledger(r)[0]
    assert (row["qty_right"], row["money_right"], row["count_mode"]) == (2, 0.5, "node-once")


def _rule4_draft(c: dict) -> tuple[list[dict], dict]:
    d = c["draft"]
    nodes = KS.dict_nodes(d["dictionary"])
    lines, _ = KD.v13_lines(d["keyset"], d["house"], nodes)
    KD.v13_words(lines, [])
    return lines, nodes


def test_l1_07_rule_4_guess_flagged_in_the_draft_and_scored(tmp_path):
    c = T.case("T-L1-07")
    d = c["draft"]
    lines, nodes = _rule4_draft(c)
    (line,) = lines
    assert line["flags"] == ["assumed"] and "[assumed: trench width (m) = 0.6]" in line["description"]
    kc = KD.check_v13(lines, d["keyset"], d["house"], nodes)
    assert kc["ok"] and kc["assumed"] == 1 and kc["assumed_unflagged"] == []
    # the flag stripped: the draft's key check refuses the line
    bare = [dict(line, flags=[], type_status="confirmed")]
    kc = KD.check_v13(bare, d["keyset"], d["house"], nodes)
    assert kc["assumed_unflagged"] == [line["line_id"]] and not kc["ok"]
    # the flagged line, as the draft wrote it, is scored like any other: right when its quantity is right
    ours = [dict(o, description=line["description"]) if o["id"] == "O2" else o for o in c["ours"]]
    r = T.pair_job(tmp_path, c["job"], c, ours)
    assert _modes(r) == {"plain": 0.75, "plain+join": 0.75, "once+join": 0.75, "once": 0.75}
    assert M.job_money(r["golden"], r["weights"], r["jd"], once=True)["money_right"] == 0.75


def _mcnemar_runs(tmp_path, c):
    ours = lambda qs: [{"id": f"O{i + 1}", "code": "2.5.1", "description": w, "quantity": q, "unit": "m2"}
                       for i, (w, q) in enumerate(zip(c["ours_words"], qs))]
    runs = {}
    for name, qs in c["drafts"].items():
        r = T.pair_job(tmp_path, c["job"], c, ours(qs), run=name)
        QC.rescore(r["golden"], r["jd"], once=True)
        cov = c["covered"][name]                 # judge v2 verdicts for evals.compare (ADR 0033)
        verdicts = {r["refs"][f"F{i + 1}"]: ({"ours": r["refs"][f"O{i + 1}"], "kind": "same"} if k
                                            else {"ours": None, "kind": "none"}) for i, k in enumerate(cov)}
        (r["jd"] / "plain" / "judge-nrm.json").write_text(json.dumps({"verdicts": verdicts}), encoding="utf-8")
        runs[name] = r
    return runs


def test_l1_08_mcnemar_known_p(tmp_path):
    c = T.case("T-L1-08")
    runs = _mcnemar_runs(tmp_path, c)
    golden = runs["a1"]["golden"]
    a, b = [runs["a1"]["run"], runs["a2"]["run"]], [runs["b1"]["run"], runs["b2"]["run"]]
    for by in ("cluster", "line"):               # the pair judge's quantity right (headline)
        res = QC.compare(golden, a, b, by=by, mode_a="once", mode_b="once")
        j = res["jobs"][c["job"]]
        assert (j["clusters"], j["right_a"], j["right_b"], j["lost"], j["won"], j["noise"]) == (10, 1, 8, 1, 8, 1)
        assert (res["lost"], res["won"], res["p"], res["verdict"], res["worse_jobs"]) == (1, 8, 0.0391, "better", [])
    assert C.binom_p(1, 8) == 20 / 512
    res = C.compare(golden, a, b)                # judge v2 coverage (python -m evals.compare)
    j = res["jobs"][c["job"]]
    assert (j["lines"], j["covered_a"], j["covered_b"], j["lost"], j["won"], j["noise"]) == (9, 1, 8, 1, 8, 1)
    assert res["pooled"] == {"lost": 1, "won": 8, "p": 0.0390625} and res["verdict"] == "better"
    rows = LG.qty_rows(golden, runs["a1"]["weights"], a + b, "tech golden", "test", "2026-12-13", once=True)
    assert [(x["run"], x["qty_right"]) for x in rows] == [("a1", 2), ("a2", 1), ("b1", 8), ("b2", 8)]


def test_l1_09_split_sockets_pulled_by_sub_code_and_the_control_catches_a_rise(tmp_path):
    """ADR 0076 (W1.54): our unmatched line of the group's NRM 1 sub-code and unit joins the judge's group."""
    from evals import judge_node as JN
    from evals import scorecard as SC
    c = T.case("T-L1-09")
    r = T.pair_job(tmp_path / "right", c["job"], c)
    old = QC.rescore(r["golden"], r["jd"], once=True)
    assert (old["qty_lines"], old["bands"]["b10"], old["bands"]["over50"], old["headline_qty"]) == (2, 1, 1, 0.5)
    new = QC.rescore(r["golden"], r["jd"], once=True, pull=True)
    assert (new["bands"]["b10"], new["bands_within"]["le10"], new["headline_qty"]) == (2, 2, 1.0)
    assert new["count_mode"] == "once+pull" and new["code_pulls"] == 1
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    assert [p["ref"] for p in data["code_pulls"]["pulled"]] == [r["refs"]["O2"]]     # the cable (m) stays out
    assert M.job_money(r["golden"], r["weights"], r["jd"], once=True, pull=True)["money_right"] == 1.0
    # a once score and a once+pull score never mix in a compare
    with pytest.raises(F.ModeError):
        F.load_flow(r["jd"], "once")
    # the wrong-job control: the pull can lift it (7 unmatched sockets of a smaller house make 8), and the check sees it
    w = dict(c, ours=c["control"]["ours"], judge=c["control"]["judge"])
    rw = T.pair_job(tmp_path / "wrong", c["job"], w, run="WRONG")
    bar = JN.controls()["bar"]
    assert not JN.control_rises(QC.rescore(rw["golden"], rw["jd"], once=True), bar)
    assert JN.control_rises(QC.rescore(rw["golden"], rw["jd"], once=True, pull=True), bar)
    h = SC.headline([r["run"]], [rw["run"]], r["golden"], rw["golden"], once=True, pull=True)[c["job"]]
    assert h["right"] == [1.0] and h["wrong"] == [0.5]


def test_l1_10_pull_by_item_family_and_one_candidate_and_the_control_stays_down(tmp_path):
    """ADR 0081 (W1.61): pull by item family, not by sub-code; a firm group with no line of ours takes its one
    candidate. ADR 0076's sub-code rule pulled the radiators and the screen (F-007) and lifts this control to 33%."""
    from evals import judge_node as JN
    from evals import scorecard as SC
    c = T.case("T-L1-10")
    r = T.pair_job(tmp_path / "right", c["job"], c)
    old = QC.rescore(r["golden"], r["jd"], once=True)
    assert (old["qty_lines"], old["bands"]["b50"], old["bands"]["not_found"], old["headline_qty"]) == (3, 2, 1, 0.0)
    new = QC.rescore(r["golden"], r["jd"], once=True, pull=True)
    assert (new["bands"]["b10"], new["bands_within"]["le10"], new["headline_qty"]) == (3, 3, 1.0)
    assert new["count_mode"] == "once+pull" and (new["code_pulls"], new["code_pairs"]) == (2, 1)
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    ref = {v: k for k, v in r["refs"].items() if k in {o["id"] for o in c["ours"]}}
    assert sorted(ref[p["ref"]] for p in data["code_pulls"]["pulled"]) == ["S2", "T2"]    # not RAD, not SCR
    assert [ref[p["ref"]] for p in data["code_pulls"]["paired"]] == ["B1"]
    assert M.job_money(r["golden"], r["weights"], r["jd"], once=True, pull=True)["money_right"] == 1.0
    # the wrong-job control (another box house): neither the family pull nor the one-candidate pair lifts it
    w = dict(c, ours=c["control"]["ours"], judge=c["control"]["judge"])
    rw = T.pair_job(tmp_path / "wrong", c["job"], w, run="WRONG")
    bar = JN.controls()["bar"]
    plain_w = QC.rescore(rw["golden"], rw["jd"], once=True)
    pulled_w = QC.rescore(rw["golden"], rw["jd"], once=True, pull=True)
    assert plain_w["headline_qty"] == pulled_w["headline_qty"] == 0.0
    assert pulled_w["code_pulls"] == 0 and pulled_w["code_pairs"] == 1          # the 42 m2 build-up: over 50%
    assert not JN.control_rises(plain_w, bar) and not JN.control_rises(pulled_w, bar)
    h = SC.headline([r["run"]], [rw["run"]], r["golden"], rw["golden"], once=True, pull=True)[c["job"]]
    assert h["right"] == [1.0] and h["wrong"] == [0.0]


def test_l1_11_one_candidate_pair_needs_the_item_not_only_code_and_unit(tmp_path):
    """W1.63 (ADR 0081): F-007 with --pull paired our DPC (104.45 m, written under 1.1.1) to the firm strip foundation
    (77.45 m, 1.1.1): the one candidate of the sub-code and unit. The candidate's node must sit in the firm lines'
    NRM 1 element; same-item pairs (a floor build-up, an upper floor insulation, our scope smaller) still pair."""
    c = T.case("T-L1-11")
    r = T.pair_job(tmp_path, c["job"], c)
    new = QC.rescore(r["golden"], r["jd"], once=True, pull=True)
    assert new["code_pairs"] == 2
    assert (new["bands_within"]["le10"], new["bands_within"]["le25"], new["bands_within"]["le50"]) == (0, 2, 2)
    assert new["bands"]["not_found"] == 1
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    ref = {v: k for k, v in r["refs"].items() if k in {o["id"] for o in c["ours"]}}
    assert sorted(ref[p["ref"]] for p in data["code_pulls"]["paired"]) == ["B1", "INS"]    # never the DPC
    assert F.band_of(32.4, 37.0) == "b25" and F.band_of(48.0, 60.0) == "b25"
    assert F.node_element("ext_wall.dpc_m") == "2.5" and F.node_element("fnd.dpc_m") == "1.1"
    assert F.node_element("fnd.dpc_item") == "1.1" and F.node_element("5.6.other") is None


def test_l1_12_one_candidate_pair_needs_the_item_named_not_only_its_element(tmp_path):
    """W1.65 (ADR 0081): on the real F-007 v3 run our DPC sits on fnd.dpc_m, which the dictionary places in 1.1.1, the
    firm strip foundation's own sub-code. Node element, sub-code and unit agree; the item does not. The firm line's
    text must name the node's item (judge_flow.names_item); build-up and floor insulation still pair."""
    c = T.case("T-L1-12")
    r = T.pair_job(tmp_path, c["job"], c)
    new = QC.rescore(r["golden"], r["jd"], once=True, pull=True)
    assert new["code_pairs"] == 2
    assert (new["bands_within"]["le10"], new["bands_within"]["le25"], new["bands_within"]["le50"]) == (0, 2, 2)
    assert new["bands"]["not_found"] == 1
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    ref = {v: k for k, v in r["refs"].items() if k in {o["id"] for o in c["ours"]}}
    assert sorted(ref[p["ref"]] for p in data["code_pulls"]["paired"]) == ["B1", "INS"]    # never the DPC
    assert F.node_element("fnd.dpc_m") == "1.1" and F.sub_code("1.1.1") == "1.1.1"       # code and element agree


def test_l1_13_a_composite_node_is_named_by_its_layers(tmp_path):
    """W1.66 (ADR 0081): W1.65 lost the real F-002 floor build-up (ours 32.4, firm 37.0 m2, 1.1.3): the firm text names
    the floor's layers, never 'build'. A composite node's item is also named by the parts its dictionary row lists
    (judge_flow.COMPOSITE_WORDS, keyed by node); the DPC still never pairs the strip foundation."""
    c = T.case("T-L1-13")
    r = T.pair_job(tmp_path, c["job"], c)
    new = QC.rescore(r["golden"], r["jd"], once=True, pull=True)
    assert new["code_pairs"] == 2
    assert (new["bands_within"]["le10"], new["bands_within"]["le25"], new["bands_within"]["le50"]) == (1, 2, 2)
    assert new["bands"]["not_found"] == 1
    data = json.loads((r["jd"] / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    ref = {v: k for k, v in r["refs"].items() if k in {o["id"] for o in c["ours"]}}
    assert sorted(ref[p["ref"]] for p in data["code_pulls"]["paired"]) == ["B1", "TF"]     # never the DPC
    assert not F.names_item("fnd.dpc_m", "Concrete strip foundation")
    assert not F.names_item("low_floor.build_up_m2", "Make up levels")            # still: "up" proves nothing
    assert F.names_item("drain.system_item", "Below ground drainage")
    assert not F.names_item("rwg.system_item", "Below ground drainage")      # by node, not by the shared word 'system'
