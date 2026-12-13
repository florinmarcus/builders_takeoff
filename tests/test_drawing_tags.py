"""Drawing-only score view (E51): tags from the short circuit, coverage beside the headline. Made-up data."""
from evals import drawing_tags as DT
from evals import judge_nrm as N
from evals import ledger

DIC = {"groups": [{"nrm": "2.5", "other": "2.5.other", "elements": [{"nrm": "2.5.1", "nodes": [
    {"id": "wall.brick"}, {"id": "wall.render"}, {"id": "wall.block"}]}]}]}
KS = {"entries": [
    {"id": "e1", "node": "wall.brick", "element": "2.5.1", "outcome": "listed", "locator": {"page": "P018"},
     "type": {"status": "confirmed"}},
    {"id": "e2", "node": "wall.render", "element": "2.5.1", "outcome": "listed", "locator": None,
     "type": {"status": "to_confirm", "page": "S044"}, "rows": []}]}


def _ln(i, node, code="2.5.1", text="wall"):
    return {"uid": f"F-0:f{i}", "key": f"k{i}", "node": node, "code": code, "kind": "measured", "text": text}


def test_drawing_only_when_listed_counted_and_sourced():
    tags = DT.tag_lines([_ln(0, "wall.brick"), _ln(1, "wall.render"), _ln(2, "wall.block"), _ln(3, "2.5.other"),
                         _ln(4, "wall.brick", text="provisional sum for walls")], KS, DIC)
    t = {x["key"]: x for x in tags}
    assert (t["k0"]["drawing"], t["k0"]["source"]) == (True, "drawing")
    assert (t["k1"]["drawing"], t["k1"]["source"]) == (True, "spec")
    assert (t["k2"]["drawing"], t["k2"]["bucket"]) == (False, "on_list_tc")        # element rule: not drawing
    assert t["k3"]["drawing"] is False and t["k4"]["drawing"] is False             # other; a provisional sum
    c = DT.counts(tags)
    assert (c["lines"], c["drawing"], c["spec_only"], c["not"], c["upper"]) == (5, 2, 1, 3, 3)


def test_coverage_on_drawing_lines_beside_the_headline():
    res = {"verdicts": {0: {"ours": 0, "kind": "same"}, 1: {"ours": None, "kind": "none"},
                        2: {"ours": 0, "kind": "covers"}}, "unjudged": 0, "dropped_covers": 0, "cost_usd": 0.0}
    s = N.summary(res, 3, drawing={0, 1})
    assert (s["covered"], s["drawing_n"], s["drawing_covered"], s["drawing_share"]) == (2, 2, 1, 0.5)
    assert "drawing_n" not in N.summary(res, 3)                                     # not tagged: nothing new


def test_ledger_shows_drawing_only_next_to_coverage(tmp_path):
    p = tmp_path / "scores.csv"
    base = {"label": "b", "set": "work", "job": "F-008", "firm_lines": 50, "ours_lines": 9, "qty_comparable": 0,
            "judge_usd": 0, "draft_usd": 0, "when": "2026-12-13", "same": 10, "qty_ok": 0, "unpaired_ours": 1}
    ledger.append([base | {"run": 1, "covered": 20, "drawing_lines": 9, "drawing_covered": 6},
                   base | {"run": 2, "covered": 22, "drawing_lines": 9, "drawing_covered": 9}], p)
    r = ledger.table(ledger.read(p))[0]
    assert round(r["coverage"], 2) == 0.42 and round(r["drawing"], 3) == 0.833
    assert "| Drawing-only |" in ledger.to_markdown(ledger.read(p))
