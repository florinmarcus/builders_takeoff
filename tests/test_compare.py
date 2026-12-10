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


def test_group_closeness_sums_linked_lines_and_counts_layers_once():
    # Firm: board, skim and paint over one 100 m2 wall (layers), plus 20 m2 wet wall. Ours: dry 90 + wet 25.
    firm = {"R1": {"quantity": 100.0, "unit": "m2"}, "R2": {"quantity": 100.0, "unit": "m2"},
            "R3": {"quantity": 100.0, "unit": "m2"}, "R4": {"quantity": 20.0, "unit": "m2"},
            "R5": {"quantity": 1.0, "unit": "item"}}
    ours = {"O1": {"quantity": 90.0, "unit": "m2"}, "O2": {"quantity": 25.0, "unit": "m2"},
            "O3": {"quantity": 1.0, "unit": "item"}}
    v = {"R1": {"kind": "same", "ours": "O1"}, "R2": {"kind": "covers", "ours": "O1"},
         "R3": {"kind": "same", "ours": "O1"}, "R4": {"kind": "same", "ours": "O2"},
         "R5": {"kind": "same", "ours": "O3"}}                # items say nothing: left out
    g = C.group_closeness(firm, ours, v)
    assert g["groups"] == 2 and g["by_unit"]["m2"][1] == 2
    assert abs(g["closeness"] - (0.9 + 0.8) / 2) < 1e-9       # 90/100 with layers once, 20/25


def test_verdict_needs_pooled_significance_and_no_significantly_worse_job(tmp_path, monkeypatch):
    def fake_side(golden, plain, job):
        return plain, {}
    monkeypatch.setattr(C, "side", fake_side)
    s, n = {"kind": "same"}, {"kind": "none"}
    a = {"J1": {f"R{i}": n for i in range(30)}, "J2": {f"R{i}": s for i in range(10)}}
    b = {"J1": {f"R{i}": s for i in range(30)}, "J2": {f"R{i}": s for i in range(10)}}
    monkeypatch.setattr(C, "_jobs", lambda runs: {j: [d] for j, d in (a if runs == ["A"] else b).items()})
    assert C.compare(tmp_path, ["A"], ["B"])["verdict"] == "better"
    b["J2"] = {f"R{i}": n for i in range(10)}               # J2 loses 10 of 10: significantly worse
    r = C.compare(tmp_path, ["A"], ["B"])
    assert r["worse_significant"] == ["J2"] and r["verdict"] == "worse"


def test_stable_keeps_only_lines_every_draft_agrees_on():
    s, n = {"kind": "same"}, {"kind": "none"}
    d1 = {"R1": s, "R2": s, "R3": n, "R4": s, "R5": n}
    d2 = {"R1": s, "R2": n, "R3": n, "R4": {"kind": "covers"}, "R6": s}
    out = C.stable([d1, d2])
    assert set(out) == {"R1", "R3", "R4"}                   # R2 flips (out), R5 and R6 are in one draft only (out)
    assert out["R1"]["kind"] == "same" and out["R3"]["kind"] == "none"


def test_two_drafts_a_side_flips_are_noise_and_job_worse_only_beyond_it(tmp_path, monkeypatch):
    s, n = {"kind": "same"}, {"kind": "none"}
    # Before, J1: R0-R3 flip between its two drafts (noise 4); R4-R19 covered in both.
    # After, J1: R4-R9 missed in both drafts, so 6 stable lines lost (6 > noise 4, p < 0.05): worse.
    # After, J2: all 10 missed in both drafts; no noise on its before side, so worse.
    before = {"J1": [{f"R{i}": s for i in range(20)}, {f"R{i}": (n if i < 4 else s) for i in range(20)}],
              "J2": [{f"R{i}": s for i in range(10)}, {f"R{i}": s for i in range(10)}]}
    after = {"J1": [{f"R{i}": (n if 4 <= i < 10 else s) for i in range(20)}] * 2,
             "J2": [{f"R{i}": n for i in range(10)}] * 2}
    monkeypatch.setattr(C, "side", lambda golden, plain, job: (plain, {}))
    monkeypatch.setattr(C, "_jobs", lambda runs: before if runs == ["A"] else after)
    r = C.compare(tmp_path, ["A"], ["B"])
    j1 = r["jobs"]["J1"]
    assert (j1["noise"], j1["drafts_a"], j1["drafts_b"]) == (4, 2, 2)
    assert j1["lost"] == 6 and j1["won"] == 0
    assert r["jobs"]["J2"]["noise"] == 0 and r["jobs"]["J2"]["lost"] == 10
    assert r["worse_significant"] == ["J1", "J2"] and r["verdict"] == "worse"


def test_job_not_worse_when_loss_is_inside_its_noise(tmp_path, monkeypatch):
    s, n = {"kind": "same"}, {"kind": "none"}
    # J1 before drafts flip on R0-R7 (noise 8). After loses R8-R15 (8 lines, p < 0.05), but 8 is not above noise 8.
    before = {"J1": [{f"R{i}": s for i in range(20)}, {f"R{i}": (n if i < 8 else s) for i in range(20)}]}
    after = {"J1": [{f"R{i}": (n if 8 <= i < 16 else s) for i in range(20)}] * 2}
    monkeypatch.setattr(C, "side", lambda golden, plain, job: (plain, {}))
    monkeypatch.setattr(C, "_jobs", lambda runs: before if runs == ["A"] else after)
    r = C.compare(tmp_path, ["A"], ["B"])
    assert r["jobs"]["J1"]["lost"] == 8 and r["jobs"]["J1"]["noise"] == 8
    assert r["worse_significant"] == []                      # pooled may still say worse; this job is not flagged
