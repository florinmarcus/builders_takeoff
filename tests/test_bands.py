"""Score bands (W1.52, ADR 0074): every counted firm line in one band, by number only; cumulative shares add up."""
import json

from evals import judge_flow as F
from evals import judge_nrm as N
from evals import ledger
from evals import money_right as M
from evals import qty_compare as QC


def _l(ref, unit, q, code="2.5.1"):
    return {"ref": ref, "description": f"line {ref}", "unit": unit, "quantity": q, "code": code}


def test_band_edges_fall_in_the_lower_band():
    assert F.band_of(110, 100) == "b10" and F.band_of(90, 100) == "b10"        # exactly 10%
    assert F.band_of(110.01, 100) == "b25" and F.band_of(125, 100) == "b25"    # exactly 25%
    assert F.band_of(75, 100) == "b25" and F.band_of(150, 100) == "b50"       # exactly 50%
    assert F.band_of(50, 100) == "b50" and F.band_of(150.01, 100) == "over50"
    assert F.band_of(5, 0) == "over50" and F.band_of(100, 100) == "b10"


FIRM = [_l("R1", "m2", 100), _l("R2", "m2", 100), _l("R3", "m2", 100), _l("R4", "m2", 100), _l("R5", "m", 10),
        _l("R6", "nr", 4), _l("R7", "nr", 2), _l("R8", "item", 1)]
OURS = [_l("O1", "m2", 108), _l("O2", "m2", 120), _l("O3", "m2", 140), _l("O4", "m2", 300), _l("O5", "m2", 9),
        _l("O6", "nr", None)]
KINDS = {N._key(f): "measured" for f in FIRM}
GROUPS = [{"firm": ["R1"], "ours": ["O1"]}, {"firm": ["R2"], "ours": ["O2"]}, {"firm": ["R3"], "ours": ["O3"]},
          {"firm": ["R4"], "ours": ["O4"]},
          {"firm": ["R5"], "ours": ["O5"]},          # ours only in m2, his in m: unit mismatch
          {"firm": ["R6"], "ours": []}]              # nothing of ours: not found; R7 in no group: not found


def test_one_function_gives_every_counted_line_one_band_and_the_cumulative_sums():
    b = F.bands(FIRM, OURS, GROUPS, KINDS)
    assert b["lines"] == 7                            # R8 is an item line: not counted
    assert b["counts"] == {"b10": 1, "b25": 1, "b50": 1, "over50": 1, "unit_mismatch": 1, "not_found": 2}
    assert sum(b["counts"].values()) == b["lines"]
    assert b["cum"] == {"le10": 1, "le25": 2, "le50": 3}
    assert b["shares"]["le25"] == round(2 / 7, 4)
    assert F.band_text(2, 7) == "2/7 = 29%"


def test_within_25_is_the_old_quantity_right_and_groups_keep_their_bands():
    q = F.qty_right(FIRM, OURS, GROUPS, KINDS)
    assert q["qty_right"] == q["bands_within"]["le25"] == 2
    assert q["qty_groups"][0]["bands"] == {"R1": "b10"} and q["qty_groups"][0]["right"] == ["R1"]
    assert q["qty_groups"][4]["bands"] == {"R5": "unit_mismatch"}


def test_a_generic_node_is_not_found_and_a_group_with_no_quantity_is_a_unit_mismatch():
    g = [{"firm": ["R1"], "ours": ["O1"], "generic": True}, {"firm": ["R6"], "ours": ["O6"]}]
    assert F.ref_bands(FIRM, OURS, g) == {"R1": "not_found", "R6": "unit_mismatch"}


def test_money_bands_weigh_lines_by_his_money_and_within_25_is_money_right():
    groups = F.qty_right(FIRM, OURS, GROUPS, KINDS)["qty_groups"]
    w = {"R1": 0.1, "R2": 0.2, "R3": 0.3, "R4": 0.1, "R5": 0.1, "R6": 0.1, "R7": 0.1}
    s = M.money_right(FIRM, OURS, groups, KINDS, w)
    assert s["money_within"] == {"le10": 0.1, "le25": 0.3, "le50": 0.6}
    assert s["money_within"]["le25"] == s["money_right"]
    assert s["money_bands"]["not_found"] == 0.2 and round(sum(s["money_bands"].values()), 4) == 1.0
    assert s["bands"]["b50"] == 1


def test_ledger_stores_bands_and_the_table_uses_band_words_only(tmp_path):
    p = tmp_path / "scores.csv"
    row = {"when": "2026-12-15", "label": "bd", "set": "work", "job": "F-002", "run": "r1", "qty_lines": 7,
           "qty_right": 2, "money_right": 0.3, "count_mode": "plain", "b10": 1, "b25": 1, "b50": 1, "over50": 1,
           "unit_mismatch": 1, "not_found": 2, "qty_le10": 0.1429, "qty_le25": 0.2857, "qty_le50": 0.4286,
           "money_le10": 0.1, "money_le25": 0.3, "money_le50": 0.6}
    ledger.append([row], p)
    r = ledger.read(p)[0]
    assert all(k in r for k in ledger.BAND_FIELDS) and r["qty_le50"] == "0.4286"
    t = ledger.qty_table([r])
    assert "| bd | plain | work | F-002 | 1 | 7 | 14% | 29% | 43% | 1 | 1 | 1 | 1 | 1 | 2 | 10% | 30% | 60% |" in t
    assert "60%, band pending Florin" in t
    for word in ("right", "close", "rough", "wrong"):
        assert word not in t.lower()


def _d(bands):
    return {"qty_groups": [{"firm": list(bands), "ours": [], "bands": bands}]}


def test_compare_runs_mcnemar_per_band_and_reports_every_band(monkeypatch):
    refs = ["R1", "R2", "R3"]
    monkeypatch.setattr(QC.Q.J, "firm_lines", lambda golden, job: [{"ref": r} for r in refs])
    monkeypatch.setattr(QC, "base_lines", lambda golden, job, firm: set(refs))
    a = [_d({"R1": "b25", "R2": "b50", "R3": "over50"})] * 2
    b = [_d({"R1": "b10", "R2": "b25", "R3": "over50"})] * 2
    x = QC.compare_job(None, "F-000", a, b, by="line")
    assert (x["bands"]["le10"]["won"], x["bands"]["le10"]["lost"]) == (1, 0)
    assert (x["bands"]["le25"]["right_a"], x["bands"]["le25"]["right_b"]) == (1, 2)
    assert x["bands"]["le50"]["won"] == 0 and x["won"] == x["bands"]["le25"]["won"]
    assert x["counts_b"][0] == {"b10": 1, "b25": 1, "b50": 0, "over50": 1, "unit_mismatch": 0, "not_found": 0}
    pooled = QC.pooled_bands({"F-000": x})
    assert set(pooled) == {"le10", "le25", "le50"} and pooled["le25"]["verdict"] == "no clear change"


def test_compare_on_a_file_saved_before_the_bands_has_within_25_only(monkeypatch):
    monkeypatch.setattr(QC.Q.J, "firm_lines", lambda golden, job: [{"ref": "R1"}])
    monkeypatch.setattr(QC, "base_lines", lambda golden, job, firm: {"R1"})
    old = {"qty_groups": [{"firm": ["R1"], "ours": [], "right": ["R1"]}]}
    x = QC.compare_job(None, "F-000", [old], [old], by="line")
    assert x["bands"]["le10"] is None and x["bands"]["le25"]["right_a"] == 1
    assert QC.pooled_bands({"F-000": x})["le10"] is None


def test_qty_rows_write_the_band_columns(tmp_path, monkeypatch):
    jd = tmp_path / "run" / "F-002"
    (jd / "plain").mkdir(parents=True)
    (jd / "plain" / F.OUT_FILE).write_text(json.dumps({"score": {"count_mode": "plain"}}))
    groups = F.qty_right(FIRM, OURS, GROUPS, KINDS)["qty_groups"]
    monkeypatch.setattr(M, "regroup", lambda *a, **k: (groups, {"count_mode": "plain"}))
    monkeypatch.setattr(M, "job_money", lambda *a, **k: M.money_right(FIRM, OURS, groups, KINDS, {}))
    r = ledger.qty_rows(tmp_path, tmp_path, [tmp_path / "run"], "bd", "abc", "now")[0]
    assert (r["b10"], r["not_found"], r["qty_le25"], r["qty_le50"], r["money_le25"]) == (1, 2, 0.2857, 0.4286, "")
    assert r["qty_right"] == 2
