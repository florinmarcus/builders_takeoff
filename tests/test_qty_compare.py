"""McNemar on the bands (verdict within 10%, ADR 0075): firm lines sharing a group are one cluster, and a side counts
only lines stable inside the band."""
from evals import qty_compare as Q


def _d(groups):
    return {"qty_groups": groups}


def test_clusters_join_lines_grouped_together_in_any_draft():
    a = _d([{"firm": ["R1", "R2"], "ours": ["O1"], "right": []}])
    b = _d([{"firm": ["R3"], "ours": ["O2"], "right": ["R3"]}])
    cl = Q.clusters({"R1", "R2", "R3", "R4"}, [a, b])
    assert sorted(sorted(c) for c in cl) == [["R1", "R2"], ["R3"], ["R4"]]


def test_a_side_counts_a_cluster_right_only_when_every_draft_has_it_all_right():
    cl = [{"R1", "R2"}, {"R3"}]
    d1 = _d([{"firm": ["R1", "R2"], "ours": [], "right": ["R1", "R2"]}, {"firm": ["R3"], "ours": [], "right": ["R3"]}])
    d2 = _d([{"firm": ["R1", "R2"], "ours": [], "right": ["R1"]}, {"firm": ["R3"], "ours": [], "right": ["R3"]}])
    assert Q.side_right(cl, [d1, d2]) == [False, True]


def _base(monkeypatch, refs):
    monkeypatch.setattr(Q.Q.J, "firm_lines", lambda golden, job: [{"ref": r} for r in refs])
    monkeypatch.setattr(Q, "base_lines", lambda golden, job, firm: set(refs))


def _g(firm, inside):
    """A group with saved bands: refs inside the verdict band (within 10%, ADR 0075) at b10, the rest over 50%."""
    return {"firm": firm, "ours": [], "bands": {r: "b10" if r in inside else "over50" for r in set(firm) | set(inside)}}


def test_by_line_counts_each_firm_line_and_noise_is_side_a_drafts_against_each_other(monkeypatch):
    _base(monkeypatch, ["R1", "R2", "R3"])
    a1 = _d([_g(["R1", "R2"], ["R1"])])
    a2 = _d([_g(["R1", "R2"], ["R1", "R3"])])
    b1 = _d([_g(["R1", "R2"], ["R1", "R2"])])
    b2 = _d([_g(["R1", "R2"], ["R1", "R2"])])
    line = Q.compare_job(None, "F-000", [a1, a2], [b1, b2], by="line")
    assert (line["clusters"], line["right_a"], line["right_b"], line["won"], line["lost"]) == (3, 1, 2, 1, 0)
    assert line["noise"] == 1                              # R3 right in a2 only
    cl = Q.compare_job(None, "F-000", [a1, a2], [b1, b2])
    assert (cl["clusters"], cl["won"]) == (2, 1)            # R1+R2 one cluster


def test_money_mcnemar_on_priced_lines_only(monkeypatch):
    _base(monkeypatch, ["R1", "R2"])
    a = _d([_g(["R1"], []), _g(["R2"], [])])
    b = _d([_g(["R1"], ["R1"]), _g(["R2"], ["R2"])])
    m = Q.compare_job(None, "F-000", [a], [b], by="line", weights={"R1": 0.3})["money"]
    assert (m["units"], m["won"], m["lost"], m["won_share"], m["right_b"]) == (1, 1, 0, 1.0, 1.0)


def test_the_verdict_is_on_within_10_and_a_file_without_bands_asks_for_a_rescore(monkeypatch, tmp_path):
    _base(monkeypatch, ["R1"])
    a = _d([{"firm": ["R1"], "ours": [], "bands": {"R1": "b25"}}])     # within 25%, not within 10%
    b = _d([{"firm": ["R1"], "ours": [], "bands": {"R1": "b10"}}])
    x = Q.compare_job(None, "F-000", [a], [b], by="line", weights={"R1": 1.0})
    assert (x["won"], x["money"]["won"]) == (1, 1) and x["bands"]["le25"]["won"] == 0
    old = _d([{"firm": ["R1"], "ours": [], "right": ["R1"]}]) | {"score": {}}   # saved before the bands: within 25% only
    y = Q.compare_job(None, "F-000", [old], [old], by="line", weights={"R1": 1.0})
    assert "won" not in y and "money" not in y and y["bands"]["le25"]["right_a"] == 1
    monkeypatch.setattr(Q, "_drafts", lambda runs, job, mode=None, golden=None: [old])
    monkeypatch.setattr(Q.F, "judge_mode", lambda d: "pair")
    (tmp_path / "A" / "F-000").mkdir(parents=True)
    r = Q.compare(None, [tmp_path / "A"], [tmp_path / "A"])
    assert r["verdict_band"] == "le10" and r["verdict"] == "no saved bands on every job: rescore"


def test_readers_refuse_a_file_with_no_mode_or_another_mode(tmp_path):
    import json
    import pytest
    from evals import judge_flow as F
    jd = tmp_path / "RUN" / "F-000"
    (jd / "plain").mkdir(parents=True)
    f = jd / "plain" / F.OUT_FILE
    f.write_text(json.dumps({"score": {}, "qty_groups": []}))
    with pytest.raises(F.ModeError):
        F.load_flow(jd)
    f.write_text(json.dumps({"score": F.mode_stamp(None, None, True) | {"count_mode": "once"}, "qty_groups": []}))
    with pytest.raises(F.ModeError):
        F.load_flow(jd, "plain")
    assert F.load_flow(jd, "once")["score"]["count_mode"] == "once"
    with pytest.raises(F.ModeError):                       # other counting rule than today's
        json.dump({"score": {"count_mode": "once", "count_rules": "old", "tags_rules": None}}, open(f, "w"))
        F.load_flow(jd, "once", tmp_path)


def test_a_side_mixing_modes_is_refused(tmp_path):
    import json
    import pytest
    from evals import judge_flow as F
    for run, once in (("A1", False), ("A2", True)):
        (tmp_path / run / "F-000" / "plain").mkdir(parents=True)
        (tmp_path / run / "F-000" / "plain" / F.OUT_FILE).write_text(
            json.dumps({"score": F.mode_stamp(None, None, once), "qty_groups": []}))
    with pytest.raises(F.ModeError):
        Q._drafts([tmp_path / "A1", tmp_path / "A2"], "F-000")
