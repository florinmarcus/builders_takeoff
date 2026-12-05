"""ADR 0033: McNemar on firm lines, the sign test over jobs, split-aware quantities."""
from evals import compare as C


def test_binom_p():
    assert C.binom_p(0, 0) == 1.0
    assert C.binom_p(5, 5) == 1.0
    assert abs(C.binom_p(3, 26) - 1.5e-5) < 1e-5          # F-002 on 2026-12-05
    assert C.binom_p(0, 6) < 0.05 and C.binom_p(1, 6) > 0.05


def test_mcnemar_counts_only_changed_lines():
    s, n = {"kind": "same"}, {"kind": "none"}
    a = {"R1": s, "R2": s, "R3": n, "R4": n, "R5": {"kind": "covers"}}
    b = {"R1": s, "R2": n, "R3": s, "R4": s, "R5": s}
    m = C.mcnemar(a, b)
    assert (m["lines"], m["lost"], m["won"], m["covered_a"], m["covered_b"]) == (5, 1, 2, 3, 4)


def test_split_qty_sums_the_firm_parts():
    firm = {"R1": {"quantity": 55.0, "unit": "m2"}, "R2": {"quantity": 38.0, "unit": "m2"},
            "R3": {"quantity": 7.0, "unit": "m2"}, "R4": {"quantity": 2.0, "unit": "nr"},
            "R5": {"quantity": 1.0, "unit": "item"}}
    ours = {"O1": {"quantity": 102.0, "unit": "m2"}, "O2": {"quantity": 3.0, "unit": "nr"},
            "O3": {"quantity": 4.0, "unit": "m"}}
    v = {"R1": {"kind": "same", "ours": "O1"}, "R2": {"kind": "same", "ours": "O1"},
         "R3": {"kind": "same", "ours": "O1"}, "R4": {"kind": "same", "ours": "O2"},
         "R5": {"kind": "same", "ours": "O3"}}                # unit differs: not comparable
    q = C.split_qty(firm, ours, v)
    assert q["compared"] == 2 and q["ok"] == 1 and q["m2_ok"] == 1 and q["nr_n"] == 1
    assert q["within_25"] == 1 and q["not_comparable"] == 1   # 3 nr against 2 is outside 25%


def test_verdict_needs_pooled_significance_and_no_significantly_worse_job(tmp_path, monkeypatch):
    def fake_side(golden, plain, job):
        return plain, {}
    monkeypatch.setattr(C, "side", fake_side)
    s, n = {"kind": "same"}, {"kind": "none"}
    a = {"J1": {f"R{i}": n for i in range(30)}, "J2": {f"R{i}": s for i in range(10)}}
    b = {"J1": {f"R{i}": s for i in range(30)}, "J2": {f"R{i}": s for i in range(10)}}
    monkeypatch.setattr(C, "_jobs", lambda runs: a if runs == ["A"] else b)
    assert C.compare(tmp_path, ["A"], ["B"])["verdict"] == "better"
    b["J2"] = {f"R{i}": n for i in range(10)}               # J2 loses 10 of 10: significantly worse
    r = C.compare(tmp_path, ["A"], ["B"])
    assert r["worse_significant"] == ["J2"] and r["verdict"] == "worse"
