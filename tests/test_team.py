"""W1.200: the estimator team's plain code. Invented items, no firm text, no model."""
import pytest

from evals import team as T

EV = {"pages": ["P003"], "how": "scaled at 1:100"}
PLAN = {"R1": {"scope": "in", "shown": True, "node": "int_wall.unspecified", "unit": "m2",
               "methods": [{"name": "scaled plan", "how": "x"}, {"name": "printed dims", "how": "y"}]},
        "R2": {"scope": "in", "shown": False, "pages_checked": ["P003", "P004"]},
        "R3": {"scope": "out"},
        "R4": {"scope": "in", "shown": True, "node": "ext_wall.lintel_nr", "unit": "nr",
               "methods": [{"name": "plans", "how": "x"}, {"name": "elevations", "how": "y"}]}}
ITEMS = [{"ref": r, "node": "n", "unit": "m2", "building": "B1", "storey": "all"} for r in ("R1", "R2", "R4")]


def _r(method, q, status="measured"):
    return {"method": method, "quantity": q, "unit": "m2", "status": status, "evidence": EV}


def test_assign_gives_each_estimator_one_method_and_skips_out_and_not_shown():
    assert T.assign(PLAN, 0) == {"R1": {"node": "int_wall.unspecified", "unit": "m2", "method": PLAN["R1"]["methods"][0]},
                                 "R4": {"node": "ext_wall.lintel_nr", "unit": "nr", "method": PLAN["R4"]["methods"][0]}}


def test_compare_needs_two_different_methods_within_5_percent_and_never_averages():
    c = T.compare(PLAN, [{"R1": _r("scaled plan", 760.0), "R4": _r("plans", 40)},
                         {"R1": _r("printed dims", 745.0), "R4": _r("elevations", 34)}])
    assert c["R1"]["status"] == "agreed" and c["R1"]["quantity"] == 760.0        # a measured number, not 752.5
    assert c["R4"]["status"] == "apart" and c["R4"]["next_allowed"]
    assert c["R2"]["status"] == "not_shown" and c["R3"]["status"] == "out"
    same = T.compare(PLAN, [{"R1": _r("scaled plan", 760.0)}, {"R1": _r("scaled plan", 760.0)}])
    assert same["R1"]["status"] == "apart"                                       # one method twice is not two
    assumed = T.compare(PLAN, [{"R1": _r("scaled plan", 760.0, "assumed")}, {"R1": _r("printed dims", 760.0)}])
    assert assumed["R1"]["status"] == "apart"                                    # an assumed number is not measured


def test_edits_agreed_is_our_line_not_shown_is_removed_apart_needs_the_lead():
    c = T.compare(PLAN, [{"R1": _r("scaled plan", 760.0), "R4": _r("plans", 40)},
                         {"R1": _r("printed dims", 745.0), "R4": _r("elevations", 34)}])
    with pytest.raises(T.TeamError, match="names the next one first"):
        T.to_edits(ITEMS, PLAN, c)
    c["R4"]["next_allowed"] = False
    with pytest.raises(T.TeamError, match="measures it in its own way"):
        T.to_edits(ITEMS, PLAN, c)
    own = {"R4": {"method": "lead: count openings on plans and elevations", "quantity": 38, "evidence": EV,
                  "why_apart": "3 windows hidden on one elevation"}}
    e = T.to_edits(ITEMS, PLAN, c, own)
    assert [o["id"] for o in e["ours"]] == ["TR1", "TR4"] and e["ours"][0]["quantity"] == 760.0
    assert len(e["ours"][0]["methods"]) == 2 and e["ours"][1]["default"] and e["ours"][1]["confidence"] == "low"
    assert [r["ref"] for r in e["removed"]] == ["R2"] and e["gaps"][0]["lines"] == ["TR4"]


def test_render_appends_paths_and_refuses_an_unknown_role():
    assert "- out: o.json" in T.render("estimator", {"out": "o.json"})
    with pytest.raises(T.TeamError):
        T.render("boss", {})
