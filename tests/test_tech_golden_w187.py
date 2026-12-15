"""W1.87 (ADR 0086): the five faults the first real expected-set build found, each on the invented job T-EX02
(evals/bench_expected.py: LINES2). No firm text, no model: rewriter answers written here by hand. Each test failed on
the W1.86 code and passes on W1.87.

1. supply + install lines of one item are ONE quantity, not a sum (part_of, and plain code on the words);
2. two options for one area: the first kept, the other flagged `alternative`, never both;
3. one item's lines on a general node and a specific node of one family: disputed, sent to the verifier;
4. one node fed by lines of 2+ firm sub-elements (x.y.z): disputed, sent to the verifier;
5. m3 to m by width x depth, both printed in the line; never by one dimension or an unprinted one.
"""
import json

import pytest

from evals import bench_expected as B
from evals import expected_set as E
from extract.tasks import CallModel

pytestmark = [pytest.mark.techgolden]

NODES = B.nodes(B.JOB2)
LINES = B.LINES2
BY = {f["ref"]: f for f in LINES}


def _place(over: dict | None = None) -> dict:
    """The right answer for every T-EX02 line (the first of its acceptable nodes), with `over` replacing some."""
    ans = {}
    for r, (ok, st, part, alt) in B.TRUTH2.items():
        a = {"outcome": "node", "node": sorted(n for n in ok if n)[0], "building": "site" if r in ("R5", "R6", "R8", "R9") else "B1",
             "storey": st or "all"}
        if part:
            a["part_of"] = part
        if alt:
            a["alternative_of"] = alt
        ans[r] = a
    ans["R22"]["dimension"] = "600 x 225mm"
    for r, a in (over or {}).items():
        ans[r] = a
    return {"answers": {r: E.clean(a | {"ref": r}, NODES) for r, a in ans.items()}}


def _expected(r1: dict, r2: dict | None = None):
    d = E.diff(r1, r2 or r1)
    return E.build_expected(LINES, d, None, NODES, B.JOB2)


def _line(exp: dict, node: str) -> dict:
    return next(x for x in exp["lines"] if x["node"] == node)


# ------------------------------------------------------------------------------- 1. supply + install: once
def test_supply_and_install_lines_of_one_item_are_one_quantity_not_a_sum():
    exp = _expected(_place())
    jb = _line(exp, "balustrade.juliet_guard_nr")
    assert (jb["quantity"], jb["from"]) == (2.0, ["R2", "R3"])           # not 4
    gate = _line(exp, "fence.timber_gate_nr")
    assert (gate["quantity"], gate["from"]) == (1.0, ["R5", "R6"])       # not 2


def test_same_words_but_supply_or_install_are_taken_once_even_when_the_rewriter_did_not_say_part_of():
    r = _place({"R3": {"outcome": "node", "node": "balustrade.juliet_guard_nr", "building": "B1", "storey": "ff"}})
    assert r["answers"]["R3"]["part_of"] is None
    jb = _line(_expected(r), "balustrade.juliet_guard_nr")
    assert jb["quantity"] == 2.0 and "R3: part of R2 (supply / fix words)" in jb["flags"]


def test_two_parts_of_one_item_with_other_quantities_keep_the_first_and_flag_split_differs():
    lines = [dict(f, quantity=3) if f["ref"] == "R3" else f for f in LINES]
    d = E.diff(_place(), _place())
    exp = E.build_expected(lines, d, None, NODES, B.JOB2)
    jb = _line(exp, "balustrade.juliet_guard_nr")
    assert jb["quantity"] == 2.0 and "R3: split_differs (3.0 vs 2.0 of R2)" in jb["flags"]
    assert {"ref": "R3", "flag": "split_differs", "with": "R2"} in exp["review"]


def test_a_part_of_or_alternative_of_naming_no_line_is_an_error_the_rewriter_is_told():
    errs = E.check_placement({"ref": "R3", "outcome": "node", "node": "balustrade.juliet_guard_nr", "building": "B1",
                              "storey": "ff", "part_of": "R99"}, NODES, {"B1", "site"}, B.STOREYS, set(BY))
    assert errs == ["R3: part_of 'R99' is not a firm line of this job"]
    errs = E.check_placement({"ref": "R9", "outcome": "node", "node": "paving.asphalt_surface_m2", "building": "site",
                              "alternative_of": "R9"}, NODES, {"B1", "site"}, B.STOREYS, set(BY))
    assert errs == ["R9: alternative_of names the line itself"]


# --------------------------------------------------------------------------------------- 2. alternatives
def test_two_options_for_one_area_keep_the_first_and_flag_the_other_never_both():
    exp = _expected(_place())
    assert _line(exp, "paving.resin_bound_gravel_m2")["quantity"] == 350.0
    assert not any(x["node"] == "paving.asphalt_surface_m2" for x in exp["lines"])
    ns = {x["ref"]: x for x in exp["not_scored"]}
    assert ns["R9"]["why"] == "alternative" and ns["R9"]["of"] == "R8"
    assert {"ref": "R9", "flag": "alternative", "with": "R8"} in exp["review"]
    assert "| R9 | alternative | R8 |" in E.table(exp)


def test_an_alternative_marked_on_the_first_line_still_keeps_the_first():
    r = _place({"R8": {"outcome": "node", "node": "paving.resin_bound_gravel_m2", "building": "site",
                       "alternative_of": "R9"},
                "R9": {"outcome": "node", "node": "paving.asphalt_surface_m2", "building": "site"}})
    exp = _expected(r)
    assert _line(exp, "paving.resin_bound_gravel_m2")["quantity"] == 350.0
    assert {x["ref"]: x["why"] for x in exp["not_scored"]}["R9"] == "alternative"


# ------------------------------------------------------------------------- 3. general vs specific node
def test_one_items_lines_on_a_general_and_a_specific_node_of_one_family_are_disputed():
    r = _place({"R11": {"outcome": "node", "node": "int_door.general_nr", "building": "B1", "storey": "gf"}})
    d = E.diff(r, r, LINES, NODES)
    assert set(d["disputed"]) == {"R11", "R12", "R13"}                # every door set the general one shares words with
    assert d["disputed"]["R11"]["why"] == ["general_vs_specific"] and d["disputed"]["R11"]["with"] == ["R12", "R13"]
    assert d["disputed"]["R11"]["run1"] == d["disputed"]["R11"]["run2"]
    assert "R2" in d["agreed"] and d["counts"]["by_check"] == 3


def test_lines_of_one_family_on_two_specific_nodes_stay_agreed():
    d = E.diff(_place(), _place(), LINES, NODES)
    assert d["counts"]["disputed"] == 0


# ------------------------------------------------------------------------ 4. one node, 2+ sub-elements
def test_a_node_fed_by_lines_of_two_firm_sub_elements_is_disputed():
    r = _place({"R16": {"outcome": "node", "node": "fnd_wall.block_m2", "building": "B1"},
                "R15": {"outcome": "node", "node": "fnd_wall.block_m2", "building": "B1"}})
    d = E.diff(r, r, LINES, NODES)
    assert set(d["disputed"]) == {"R15", "R16"}
    assert d["disputed"]["R16"]["why"] == ["mixed_sub_elements"] and d["disputed"]["R16"]["with"] == ["R15"]


def test_the_verifier_is_given_the_why_and_the_lines_of_one_cluster_together():
    r = _place({"R11": {"outcome": "node", "node": "int_door.general_nr", "building": "B1", "storey": "gf"}})
    d = E.diff(r, r, LINES, NODES)
    prompts = []

    def call(p):
        prompts.append(p)
        return json.dumps({"answers": [
            {"ref": "R11", "pick": "other", "outcome": "node", "node": "int_door.room_fd30", "building": "B1",
             "storey": "gf", "page": "P002", "saw": "FD30 marked on the kitchen door"},
            {"ref": "R12", "pick": "run1", "page": "P002", "saw": "pair of FD30 doors to the lounge"},
            {"ref": "R13", "pick": "run1", "page": "P002", "saw": "plain flush doors to the bedrooms"}]}), 0.0, 0.0
    v = E.verify(CallModel(call), d, BY, NODES, B.BUILDINGS, B.STOREYS, {"R11": {"page": "P002"}},
                 lambda p: f"reading of {p}", B.JOB2, prompt=E.VERIFY)
    assert len(prompts) == 1 and '"why":["general_vs_specific"]' in prompts[0]
    assert v["verdicts"]["R11"]["final"]["node"] == "int_door.room_fd30"


# --------------------------------------------------------------------- 5. two printed dimensions
def test_m3_converts_to_m_by_width_and_depth_printed_in_the_line():
    exp = _expected(_place())
    strip = _line(exp, "fnd.concrete_m")
    assert strip["quantity"] == 70.0 and strip["flags"] == ["R22: m3 / 600 x 225mm = m"]   # 9.45 / (0.6 x 0.225)
    assert E.dimensions_m("600 x 225mm") == [0.6, 0.225] and E.dimensions_m(["600mm", "225mm"]) == [0.6, 0.225]


def test_m3_to_m_by_one_dimension_or_an_unprinted_one_stays_unit_differs():
    one = _place({"R22": {"outcome": "node", "node": "fnd.concrete_m", "building": "B1", "dimension": "225mm"}})
    assert {x["ref"]: x["why"] for x in _expected(one)["not_scored"]}["R22"] == "unit_differs"
    other = _place({"R22": {"outcome": "node", "node": "fnd.concrete_m", "building": "B1",
                            "dimension": "600 x 300mm"}})
    assert {x["ref"]: x["why"] for x in _expected(other)["not_scored"]}["R22"] == "unit_differs"
    listed = _place({"R22": {"outcome": "node", "node": "fnd.concrete_m", "building": "B1",
                             "dimension": ["600", "225mm"]}})                # "600" alone prints no unit
    assert {x["ref"]: x["why"] for x in _expected(listed)["not_scored"]}["R22"] == "unit_differs"


# ------------------------------------------------------------------- the check's input never fails open
def test_a_drawings_only_set_without_nrm_codes_refuses_to_build_rather_than_skip_the_sub_element_check(
        tmp_path, monkeypatch):
    from evals import judge as J
    from evals import judge_nrm as N
    monkeypatch.setattr(E.DS, "require", lambda g, j: None)
    monkeypatch.setattr(J, "firm_lines", lambda g, j: [dict(f) for f in LINES])
    (tmp_path / B.JOB2).mkdir()
    with pytest.raises(E.NotExpectedSet, match="no nrm-tags.json"):
        E.firm(tmp_path, B.JOB2)
    tags = {N._key(f): f["code"] for f in LINES if f["ref"] != "R16"}
    (tmp_path / B.JOB2 / "nrm-tags.json").write_text(json.dumps(tags))
    with pytest.raises(E.NotExpectedSet, match=r"1 firm lines have no NRM 1 code .*R16"):
        E.firm(tmp_path, B.JOB2)
    tags[N._key(BY["R16"])] = "2.7.1"
    (tmp_path / B.JOB2 / "nrm-tags.json").write_text(json.dumps(tags))
    assert [f["code"] for f in E.firm(tmp_path, B.JOB2)] == [f["code"] for f in LINES]
