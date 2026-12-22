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
ITEMS = [{"ref": r, "node": "n", "unit": "m2", "building": "B1", "storey": "all", "on_line": False}
         for r in ("R1", "R2", "R4")]


def _r(method, q, status="measured", unit="m2"):
    return {"method": method, "quantity": q, "unit": unit, "status": status, "evidence": EV}


def test_assign_gives_each_estimator_one_method_and_skips_out_and_not_shown():
    assert T.assign(PLAN, 0) == {"R1": {"node": "int_wall.unspecified", "unit": "m2", "method": PLAN["R1"]["methods"][0]},
                                 "R4": {"node": "ext_wall.lintel_nr", "unit": "nr", "method": PLAN["R4"]["methods"][0]}}


def test_compare_needs_two_different_methods_within_5_percent_and_never_averages():
    c = _cmp()
    assert c["R1"]["status"] == "agreed" and c["R1"]["quantity"] == 760.0        # a measured number, not 752.5
    assert c["R4"]["status"] == "apart" and c["R4"]["next_allowed"]
    assert c["R2"]["status"] == "not_shown" and c["R3"]["status"] == "out"
    same = T.compare(PLAN, [{"R1": _r("scaled plan", 760.0)}, {"R1": _r("scaled plan", 760.0)}])
    assert same["R1"]["status"] == "apart"                                       # one method twice is not two
    assumed = T.compare(PLAN, [{"R1": _r("scaled plan", 760.0, "assumed")}, {"R1": _r("printed dims", 760.0)}])
    assert assumed["R1"]["status"] == "apart"                                    # an assumed number is not measured


def _cmp():
    return T.compare(PLAN, [{"R1": _r("scaled plan", 760.0), "R4": _r("plans", 40, unit="nr")},
                            {"R1": _r("printed dims", 745.0), "R4": _r("elevations", 34, unit="nr")}])


def test_edits_agreed_is_our_line_not_shown_is_removed_apart_needs_the_lead():
    c = _cmp()
    with pytest.raises(T.TeamError, match="names the next one first"):
        T.to_edits(ITEMS, PLAN, c)
    # the lead's answer, exactly as team_lead_compare.v1 shapes it
    lead = {"R4": {"why_apart": "3 windows hidden on one elevation", "next": None,
                   "own": {"method": "lead: openings on plans and elevations", "quantity": 38, "unit": "nr",
                           "evidence": EV}}}
    with pytest.raises(T.TeamError, match="is the 4th method; only 2 tried"):
        T.to_edits(ITEMS, PLAN, c, lead)
    c["R4"]["tried"] += ["sections"]                                    # a 3rd method tried, still apart
    e = T.to_edits(ITEMS, PLAN, c, lead)
    assert [o["id"] for o in e["ours"]] == ["TR1", "TR4"] and e["ours"][0]["quantity"] == 760.0
    assert len(e["ours"][0]["methods"]) == 2 and e["ours"][1]["default"] and e["ours"][1]["confidence"] == "low"
    assert [r["ref"] for r in e["removed"]] == ["R2"] and e["gaps"][0]["lines"] == ["TR4"]
    assert e["gaps"][0]["why"] == "3 windows hidden on one elevation"
    nxt = {"R4": {"why_apart": "x", "next": {"name": "sections", "how": "y"}, "own": None}}
    with pytest.raises(T.TeamError, match="measures it in its own way"):           # next only: no own number yet
        T.to_edits(ITEMS, PLAN, c | {"R4": c["R4"] | {"next_allowed": False}}, nxt)


def test_units_must_match_the_plan():
    with pytest.raises(T.TeamError, match="the plan's unit is 'nr'"):
        T.compare(PLAN, [{"R4": _r("plans", 40, unit="m")}, {"R4": _r("elevations", 40, unit="nr")}])
    c = _cmp()
    c["R4"]["tried"] += ["sections"]
    lead = {"R4": {"why_apart": "x", "own": {"method": "lead", "quantity": 38, "unit": "m", "evidence": EV}}}
    with pytest.raises(T.TeamError, match="lead's number is in 'm'"):
        T.to_edits(ITEMS, PLAN, c, lead)


def test_an_item_missing_from_plan_or_compare_is_refused():
    c = _cmp()
    del c["R1"]
    with pytest.raises(T.TeamError, match="R1: not in the plan or in compare.json"):
        T.to_edits(ITEMS, PLAN, c)
    with pytest.raises(T.TeamError, match="unknown compare status"):
        T.to_edits(ITEMS[:1], PLAN, {"R1": {"status": "maybe"}})


def test_prepare_writes_items_scope_and_nodes(tmp_path):
    base = {"lines": [{"id": "X1", "node": "int_wall.unspecified", "building": "B2", "storey": "gf", "unit": "m2",
                       "from": ["R1"]}],
            "not_scored": [{"ref": "R2", "why": "unit_differs", "node": "low_floor.beam_block", "node_unit": "m2"},
                           {"ref": "R3", "why": "no_node"}]}
    firm = {r: {"ref": r, "description": "invented", "unit": u} for r, u in (("R1", "m2"), ("R2", "item"), ("R3", "m"))}
    base["buildings"] = ["B1", "B2", "site"]
    with pytest.raises(T.TeamError, match="R2: no building"):                # two buildings: never a silent B1
        T.prepare(base, ["R2"], firm, {}, {}, tmp_path)
    items = T.prepare(base, ["R1", "R2", "R3"], firm, {"scope": "whole building"},
                      {"a.b": {"unit": "m2", "what": "x"}}, tmp_path, {"R2": "B1", "R3": "B1"})
    assert [(i["node"], i["unit"], i["building"]) for i in items] == [
        ("int_wall.unspecified", "m2", "B2"), ("low_floor.beam_block", "m2", "B1"), (None, "m", "B1")]
    assert (tmp_path / "items.json").exists() and (tmp_path / "scope.json").exists()
    with pytest.raises(T.TeamError, match="R9: not a firm line"):
        T.prepare(base, ["R9"], firm, {}, {}, tmp_path)


def test_render_appends_paths_and_refuses_an_unknown_role():
    assert "- out: o.json" in T.render("estimator", {"out": "o.json"})
    with pytest.raises(T.TeamError):
        T.render("boss", {})


def test_a_bad_plan_or_a_bad_lead_number_is_refused():
    for bad, msg in (({"scope": "maybe"}, "scope must be"), ({"scope": "in", "shown": "false"}, "shown must be"),
                     ({"scope": "in", "shown": True, "methods": [{"name": "a", "how": "x"}]}, "2 independent")):
        with pytest.raises(T.TeamError, match=msg):
            T.compare({"R1": bad}, [])
    c = _cmp()
    c["R4"]["tried"] += ["sections"]
    for own, msg in (({"method": "lead", "quantity": None, "unit": "nr", "evidence": EV}, "positive number"),
                     ({"method": "lead", "quantity": True, "unit": "nr", "evidence": EV}, "positive number"),
                     ({"method": "", "quantity": 38, "unit": "nr", "evidence": EV}, "needs a method name"),
                     ({"method": "lead", "quantity": 38, "evidence": EV}, "lead's number is in None")):
        with pytest.raises(T.TeamError, match=msg):
            T.to_edits(ITEMS, PLAN, c, {"R4": {"why_apart": "x", "own": own}})


def test_no_node_is_refused_and_the_firm_figure_is_set_only_in_the_same_unit():
    with pytest.raises(T.TeamError, match="needs a node"):
        T.compare({"R1": PLAN["R1"] | {"node": None}}, [])
    c = _cmp()
    c["R4"]["tried"] += ["sections"]
    lead = {"R4": {"why_apart": "x", "own": {"method": "lead", "quantity": 38, "unit": "nr", "evidence": EV}}}
    e = T.to_edits(ITEMS, PLAN, c, lead, {"R1": (700.0, "m2"), "R4": (1.0, "item")})
    by = {o["id"]: o for o in e["ours"]}
    assert by["TR1"]["firm_quantity"] == 700.0 and "firm_quantity" not in by["TR4"]


def test_the_firm_figure_is_left_to_build_for_a_ref_on_a_scored_line():
    items = [dict(i, on_line=(i["ref"] == "R1")) for i in ITEMS]
    e = T.to_edits(items, PLAN, _cmp() | {"R4": {"status": "out"}}, None, {"R1": (700.0, "m2")})
    assert "firm_quantity" not in e["ours"][0]


def test_edits_cli_needs_golden_and_job():
    assert T.main(["edits", "--items", "i", "--plan", "p", "--compare", "c", "--out", "o"]) == 2
    assert T.main(["edits", "--items", "i", "--plan", "p", "--compare", "c", "--out", "o", "--scope-job",
                   "--golden", "g"]) == 2


def test_a_scope_job_s_lines_replace_nothing():
    e = T.to_edits(ITEMS[:2], PLAN, _cmp(), None, None, scope_job=True)     # R2 not shown: no line, no removal
    assert e["ours"][0]["replaces"] == [] and "firm_quantity" not in e["ours"][0] and e["removed"] == []


SPLIT = {"R1": PLAN["R1"] | {"parts": [{"building": "B1", "storey": "gf"}, {"building": "B2", "storey": "gf"}]}}


def _sp(method, b1, b2, unit="m2"):
    return _r(method, b1 + b2, unit=unit) | {"parts": [{"building": "B1", "storey": "gf", "quantity": b1},
                                                       {"building": "B2", "storey": "gf", "quantity": b2}]}


def test_a_split_item_agrees_only_when_every_part_agrees_and_makes_one_line_per_part():
    c = T.compare(SPLIT, [{"R1": _sp("scaled plan", 400.0, 300.0)}, {"R1": _sp("printed dims", 395.0, 305.0)}])
    assert c["R1"]["status"] == "agreed"
    e = T.to_edits(ITEMS[:1], SPLIT, c, None, {"R1": (700.0, "m2")})
    assert [(o["id"], o["building"], o["quantity"]) for o in e["ours"]] == [("TR1.B1.gf", "B1", 400.0),
                                                                            ("TR1.B2.gf", "B2", 300.0)]
    assert all(o["firm_group"] == ["R1"] and len(o["methods"]) == 2 for o in e["ours"])
    swapped = T.compare(SPLIT, [{"R1": _sp("scaled plan", 400.0, 300.0)}, {"R1": _sp("printed dims", 300.0, 400.0)}])
    assert swapped["R1"]["status"] == "agreed" and swapped["R1"]["unsplit"]     # same total, parts swapped:
    e2 = T.to_edits(ITEMS[:1], SPLIT, swapped)                                  # one line at the total, unsplit
    assert [(o["id"], o["quantity"], o["storey"]) for o in e2["ours"]] == [("TR1", 700.0, "all")]
    apart = T.compare(SPLIT, [{"R1": _sp("scaled plan", 400.0, 300.0)}, {"R1": _sp("printed dims", 500.0, 400.0)}])
    assert apart["R1"]["status"] == "apart"                    # totals 700 against 900: apart
    bad = T.compare(SPLIT, [{"R1": _r("scaled plan", 700.0)}, {"R1": _sp("printed dims", 400.0, 300.0)}])
    assert bad["R1"]["status"] == "apart"                      # a result with no parts does not count
    assert T.assign(SPLIT, 0)["R1"]["parts"] == SPLIT["R1"]["parts"]
    with pytest.raises(T.TeamError, match="parts must be"):
        T.compare({"R1": PLAN["R1"] | {"parts": []}}, [])
    one = {"R1": PLAN["R1"] | {"parts": [{"building": "B2", "storey": "ff"}]}}     # one part places the item
    c1 = T.compare(one, [{"R1": _r("scaled plan", 70.0) | {"parts": [{"building": "B2", "storey": "ff", "quantity": 70.0}]}},
                         {"R1": _r("printed dims", 69.0) | {"parts": [{"building": "B2", "storey": "ff", "quantity": 69.0}]}}])
    assert [(o["building"], o["storey"]) for o in T.to_edits(ITEMS[:1], one, c1)["ours"]] == [("B2", "ff")]


def test_bad_parts_never_count_and_a_zero_part_makes_no_line():
    def with_parts(method, parts, total):
        return _r(method, total) | {"parts": [{"building": b, "storey": "gf", "quantity": q} for b, q in parts]}
    good = with_parts("printed dims", [("B1", 400.0), ("B2", 300.0)], 700.0)
    for bad in (with_parts("scaled plan", [("B1", 400.0), ("B2", 300.0)], 760.0),     # parts do not add up
                with_parts("scaled plan", [("B1", 710.0), ("B2", -10.0)], 700.0),      # a negative part
                with_parts("scaled plan", [("B1", 400.0), ("B2", "300")], 700.0)):     # not a number
        assert T.compare(SPLIT, [{"R1": bad}, {"R1": good}])["R1"]["status"] == "apart"
    zero = T.compare(SPLIT, [{"R1": _sp("scaled plan", 700.0, 0.0)}, {"R1": _sp("printed dims", 695.0, 0.0)}])
    e = T.to_edits(ITEMS[:1], SPLIT, zero)
    assert [o["id"] for o in e["ours"]] == ["TR1.B1.gf"]


def test_parts_must_use_the_jobs_buildings_and_storeys(tmp_path):
    job = {"buildings": ["B1", "B2", "site"], "storeys": ["gf", "ff"]}
    T.check_plan(SPLIT, job)
    with pytest.raises(T.TeamError, match="not one of the job's buildings"):
        T.check_plan({"R1": SPLIT["R1"] | {"parts": [{"building": "B1", "storey": "gf"},
                                                     {"building": "B9", "storey": "gf"}]}}, job)
    E = __import__("evals.expected_set", fromlist=["x"])
    E._write(tmp_path / "plan.json", SPLIT)
    assert T.main(["compare", "--plan", str(tmp_path / "plan.json"), "--results", str(tmp_path / "plan.json"),
                   "--out", str(tmp_path / "c.json")]) == 2           # a split plan without --job-info is refused


def test_prepare_writes_job_json_and_the_cli_checks_parts_against_it(tmp_path):
    import json
    base = {"buildings": ["B1", "B2", "site"], "lines": [{"id": "X1", "node": "n", "building": "B1", "storey": "all",
                                                          "unit": "m2", "from": ["R1"]}]}
    T.prepare(base, ["R1"], {"R1": {"ref": "R1", "unit": "m2"}}, {}, {}, tmp_path, storeys=["gf", "ff"])
    assert json.loads((tmp_path / "job.json").read_text()) == {"buildings": ["B1", "B2", "site"], "storeys": ["gf", "ff"]}
    bad = {"R1": SPLIT["R1"] | {"parts": [{"building": "B1", "storey": "gf"}, {"building": "B1", "storey": "sf"}]}}
    (tmp_path / "plan.json").write_text(json.dumps(bad))
    (tmp_path / "res.json").write_text("{}")
    for cmd in (["assign", "--k", "0"], ["compare", "--results", str(tmp_path / "res.json")]):
        assert T.main(cmd + ["--plan", str(tmp_path / "plan.json"), "--out", str(tmp_path / "o.json"),
                             "--job-info", str(tmp_path / "job.json")]) == 2      # storey sf is not the job's
    (tmp_path / "plan.json").write_text(json.dumps(SPLIT))
    assert T.main(["assign", "--k", "0", "--plan", str(tmp_path / "plan.json"), "--out", str(tmp_path / "o.json"),
                   "--job-info", str(tmp_path / "job.json")]) == 0


def test_one_part_places_the_leads_own_number_too():
    one = {"R4": PLAN["R4"] | {"parts": [{"building": "B2", "storey": "ff"}]}}
    c = {"R4": {"status": "apart", "tried": ["a", "b", "c"], "results": [], "next_allowed": True}}
    lead = {"R4": {"why_apart": "x", "own": {"method": "lead", "quantity": 38, "unit": "nr", "evidence": EV}}}
    e = T.to_edits([dict(ITEMS[2])], one, c, lead)
    assert [(o["building"], o["storey"]) for o in e["ours"]] == [("B2", "ff")]


def test_our_measure_of_a_firm_deduction_line_is_negative():
    """The firm deducts openings on their own line (a negative quantity); estimators measure the opening area as a
    positive number. Our line keeps the firm line's sign, so it subtracts instead of adding (F-008 brick)."""
    e = T.to_edits(ITEMS[:1], PLAN, _cmp(), None, {"R1": (-148.2, "m2")})
    o = e["ours"][0]
    assert o["quantity"] == -760.0 and o["deduction"] and all(m["quantity"] < 0 for m in o["methods"])
    from evals import answer_key as AK
    assert AK.methods_agree(o) and not AK.methods_agree(o | {"methods": [o["methods"][0], o["methods"][1] | {"quantity": 745.0}]})


def test_a_deduction_off_a_scored_line_gets_the_firm_figure_and_its_gap_default_is_negative():
    c = _cmp()
    c["R4"]["tried"] += ["sections"]
    lead = {"R4": {"why_apart": "x", "own": {"method": "lead", "quantity": 38, "unit": "nr", "evidence": EV}}}
    plan = PLAN | {"R4": PLAN["R4"] | {"unit": "m2"}}
    lead["R4"]["own"]["unit"] = "m2"
    e = T.to_edits(ITEMS, plan, c, lead, {"R1": (-700.0, "m2"), "R4": (-40.0, "m2")})
    by = {o["id"]: o for o in e["ours"]}
    assert by["TR1"]["firm_quantity"] == -700.0 and by["TR4"]["quantity"] == -38
    assert e["gaps"][0]["default"] == "-38 m2"
    from evals import answer_key as AK
    far = [{"id": "O1", "source": "ours", "unit": "m2", "headline": True, "quantity": -500.0, "firm_quantity": -700.0}]
    assert AK._check_firm(far, []) and not AK._check_firm([far[0] | {"quantity": -690.0}], [])


def test_the_leads_question_reaches_the_gap():
    """team_lead_compare.v2 puts `question` beside `own`, not inside it; the gap must carry the lead's words."""
    c = _cmp()
    c["R4"]["tried"] += ["sections"]
    lead = {"R4": {"why_apart": "x", "question": "Are the 3 west windows in?",
                   "own": {"method": "lead", "quantity": 38, "unit": "nr", "evidence": EV}}}
    plan = PLAN | {"R4": PLAN["R4"] | {"unit": "nr"}}
    e = T.to_edits(ITEMS, plan, c, lead)
    assert e["gaps"][0]["question"] == "Are the 3 west windows in?"


def test_the_compare_prompt_asks_for_the_question():
    assert '"question"' in T.render("compare", {})
