"""ADR 0050: the second score view takes our gross where a line has one; the headline is left as it is."""
import json

from evals import gross_view as G


def test_use_gross_swaps_only_lines_that_carry_a_gross():
    ours = [{"ref": "o1", "description": "Facing  brick", "quantity": 102.0},
            {"ref": "o2", "description": "Studs", "quantity": 50.0}]
    n = G.use_gross(ours, [{"description": "Facing brick", "gross": 120.0}, {"description": "Gone", "gross": 9.0}])
    assert n == 1 and ours[0]["quantity"] == 120.0 and ours[1]["quantity"] == 50.0


def test_job_view_keeps_the_headline_and_reports_the_gross_view_apart(tmp_path, monkeypatch):
    golden, jd = tmp_path / "g", tmp_path / "run" / "F-001"
    (golden / "F-001").mkdir(parents=True)
    (golden / "F-001" / G.K.FILE).write_text("{}", encoding="utf-8")
    (jd / "plain").mkdir(parents=True)
    (jd / "plain" / G.F.OUT_FILE).write_text(json.dumps({"score": {"headline_qty": 0.5}, "pieces": {}}),
                                              encoding="utf-8")
    (jd / "plain" / "gross.json").write_text(json.dumps({"lines": [{"description": "Brick", "gross": 120.0}]}),
                                             encoding="utf-8")
    firm = [{"ref": "f1", "quantity": 118.0}]
    ours = [{"ref": "o1", "description": "Brick", "quantity": 100.0}]
    monkeypatch.setattr(G.Q, "job_lines", lambda g, j: (firm, ours))
    monkeypatch.setattr(G.F, "match_groups", lambda *a: [{"firm": ["f1"], "ours": ["o1"]}])
    seen = {}

    def qty_right(f, o, groups, kinds):
        seen["ours"] = o[0]["quantity"]
        return {"qty_lines": 1, "qty_right": 1, "headline_qty": 1.0, "qty_groups": [groups[0] | {"right": ["f1"]}]}
    monkeypatch.setattr(G.F, "qty_right", qty_right)
    v = G.job_view(golden, jd)
    assert seen["ours"] == 120.0 and v["headline_qty"] == 0.5 and v["gross_view_qty"] == 1.0
    assert json.loads((jd / "plain" / G.F.OUT_FILE).read_text())["score"] == {"headline_qty": 0.5}   # untouched
    assert (jd / "plain" / G.OUT_FILE).exists()
