"""W1.86 (ADR 0085): the expected set and its plain judge, on an invented take-off. No firm's text, no model: the
rewriter and verifier answers are written here by hand (the live rewriter is on the prompt bench,
tests/test_prompt_bench_expected.py).

The job: carpet split over two first-floor lines (summed into one expected line), a strip light (lighting.batten_nr),
a slab in m3 with a printed 150mm (converted to m2) and one with none (unit_differs, not scored), a provisional sum
(no_node).
"""
import json

import pytest

from evals import bench_expected as B
from evals import expected_judge as J
from evals import expected_set as E
from ai.tasks import CallModel

pytestmark = [pytest.mark.techgolden]

NODES = B.nodes()
BIDS = {"B1", "site"}


def _run(over: dict | None = None) -> dict:
    ans = {r: ({"outcome": "node", "node": n, "building": "B1", "storey": s} if n else
               {"outcome": "no_node", "reason": "a provisional sum"}) for r, (n, s) in B.TRUTH.items()}
    ans["R8"]["dimension"] = "150mm"
    ans |= over or {}
    return {"answers": {r: E.clean(a | {"ref": r}, NODES) for r, a in ans.items()}}


def _expected(over=None, ver=None):
    d = E.diff(_run(), _run(over))
    # W1.87 rule 7: R9 (m3, no thickness) is measured; here no page gives it, so it stays unit_differs
    return d, E.build_expected(B.LINES, d, ver, NODES, B.JOB, B.found_none(B.LINES, d, ver, NODES))


# ----------------------------------------------------------------------------------------------------- the sum
def test_split_carpet_lines_sum_to_one_expected_line_and_units_are_never_guessed():
    d, exp = _expected()
    assert d["counts"] == {"lines": 7, "agreed": 7, "disputed": 0}
    by = {x["node"]: x for x in exp["lines"]}
    carpet = by["floor_finish.carpet_finish"]
    assert (carpet["building"], carpet["storey"], carpet["unit"], carpet["quantity"], carpet["from"]) == \
        ("B1", "ff", "m2", 26.0, ["R2", "R3"])
    assert by["lighting.batten_nr"]["quantity"] == 2 and by["lighting.batten_nr"]["from"] == ["R6"]
    slab = by["low_floor.concrete_slab_m2"]                       # 9.0 m3 / 0.15 m = 60 m2; R9 prints no thickness
    assert slab["quantity"] == 60.0 and slab["from"] == ["R8"] and slab["flags"] == ["R8: m3 / 150mm = m2"]
    ns = {x["ref"]: x["why"] for x in exp["not_scored"]}
    assert ns == {"R9": "unit_differs", "R11": "no_node"}


def test_a_dimension_not_printed_in_the_line_does_not_convert():
    _, exp = _expected({"R9": {"outcome": "node", "node": "low_floor.concrete_slab_m2", "building": "B1",
                               "storey": "gf", "dimension": "100mm"}},
                       ver={"verdicts": {"R9": {"pick": "run2", "final": E.clean(
                           {"outcome": "node", "node": "low_floor.concrete_slab_m2", "building": "B1",
                            "storey": "gf", "dimension": "100mm"}, NODES)}}})
    assert {x["ref"]: x["why"] for x in exp["not_scored"]}["R9"] == "unit_differs"
    assert E.dimension_m("150mm") == 0.15 and E.dimension_m("2.4 m") == 2.4 and E.dimension_m("thick") is None


def test_a_node_not_per_storey_drops_the_storey_so_two_runs_still_agree():
    a = E.clean({"outcome": "node", "node": "lighting.batten_nr", "building": "B1", "storey": "gf"}, NODES)
    assert a["storey"] == "gf"                                     # lighting.batten_nr is per storey
    site = next(k for k, n in NODES.items() if n["measured_at"] == "building")
    assert E.clean({"outcome": "node", "node": site, "building": "B1", "storey": "gf"}, NODES)["storey"] is None


# ------------------------------------------------------------------------------------------- diff and verify
def test_two_rewrites_that_differ_on_one_line_dispute_only_it_and_the_sum_waits_for_the_verifier():
    other = {"R9": {"outcome": "node", "node": "low_floor.build_up_m2", "building": "B1", "storey": "gf"}}
    d = E.diff(_run(), _run(other))
    assert d["counts"] == {"lines": 7, "agreed": 6, "disputed": 1} and list(d["disputed"]) == ["R9"]
    with pytest.raises(E.NotExpectedSet, match="not verified"):
        E.build_expected(B.LINES, d, None, NODES, B.JOB)


def test_the_verifier_picks_with_a_page_and_flags_firm_vs_drawing_never_changing_the_firm_quantity():
    other = {"R6": {"outcome": "node", "node": "lighting.pendant_point_nr", "building": "B1", "storey": "gf"}}
    d = E.diff(_run(), _run(other))
    answer = {"answers": [{"ref": "R6", "pick": "run1", "page": "P002", "saw": "two batten fittings in the garage",
                           "firm_vs_drawing": {"value": 3, "unit": "nr", "page": "P002", "saw": "three drawn"}}]}
    prompts = []

    def call(p):
        prompts.append(p)
        return json.dumps(answer), 0.0, 0.0
    tags = {"R6": {"page": "P002", "searched": ["P001", "P002"]}}
    v = E.verify(CallModel(call), d, {f["ref"]: f for f in B.LINES}, NODES, B.BUILDINGS, B.STOREYS, tags,
                 lambda r: f"reading of {r}", B.JOB)
    assert "### Page P002" in prompts[0] and "### Page P001" in prompts[0]
    assert v["verdicts"]["R6"]["final"]["node"] == "lighting.batten_nr"
    exp = E.build_expected(B.LINES, d, v, NODES, B.JOB, B.found_none(B.LINES, d, v, NODES))
    light = next(x for x in exp["lines"] if x["node"] == "lighting.batten_nr")
    assert light["quantity"] == 2 and light["how"] == "verified" and "R6: firm_vs_drawing" in light["flags"]
    assert exp["firm_vs_drawing"][0] | {} == {"ref": "R6", "firm_qty": 2, "firm_unit": "nr", "value": 3, "unit": "nr",
                                              "page": "P002", "saw": "three drawn"}
    assert "| R6 | 2 | nr | 3 | nr | P002 |" in E.table(exp)


def test_a_verifier_answer_citing_a_page_it_was_not_given_is_an_error():
    errs = E.check_verify([{"ref": "R6", "pick": "run1", "page": "P009", "saw": "x"}], ["R6"], NODES, BIDS,
                          B.STOREYS, {"P002"})
    assert errs == ["R6: page 'P009' is not one of the pages given (['P002'])"]
    errs = E.check_verify([{"ref": "R6", "pick": "other", "outcome": "node", "node": "no.such", "building": "B1",
                            "page": "P002", "saw": "x"}], ["R6"], NODES, BIDS, B.STOREYS, {"P002"})
    assert errs == ["R6: node 'no.such' is not in the node list"]


def test_the_rewriter_is_told_its_errors_and_fixes_them():
    good = [{"ref": f["ref"], **({"outcome": "node", "node": n, "building": "B1", "storey": s} if n else
                                 {"outcome": "no_node", "reason": "sum"})} for f in B.LINES
            for n, s in [B.TRUTH[f["ref"]]]]
    bad = [dict(good[0], storey=None)] + good[1:-1]                  # no storey on a per-storey node; R11 missing
    calls = []

    def call(p):
        calls.append(p)
        return json.dumps({"answers": bad if len(calls) == 1 else good}), 0.0, 0.0
    res = E.rewrite(CallModel(call), B.LINES, NODES, B.BUILDINGS, B.STOREYS, B.JOB, 1, workers=1)
    assert len(calls) == 2 and "R2: node floor_finish.carpet_finish is measured per storey" in calls[1]
    assert "R11: no answer" in calls[1] and res["answers"]["R11"]["outcome"] == "no_node"


# ------------------------------------------------------------------------------------------------ approval
@pytest.fixture
def exp_dir(tmp_path, monkeypatch):
    golden = tmp_path / "drawn"
    golden.mkdir()
    (golden / "drawn-set.json").write_text(json.dumps({"jobs": {B.JOB: {"takeoff_sha256": "aaa"}}}))
    monkeypatch.setattr(E.DS, "require", lambda g, j: None)
    _, exp = _expected()
    out = tmp_path / "exp"
    E.save_expected(out, golden, B.JOB, exp | {"buildings": ["B1"]}, {})
    return out, golden


def test_scorers_refuse_an_unapproved_changed_or_stale_expected_set(exp_dir):
    out, golden = exp_dir
    with pytest.raises(E.NotExpectedSet, match="not approved"):
        E.require(out, golden, B.JOB)
    E.approve(out, B.JOB, "Florin 16 Dec")
    assert E.require(out, golden, B.JOB)["job"] == B.JOB
    (golden / "drawn-set.json").write_text(json.dumps({"jobs": {B.JOB: {"takeoff_sha256": "bbb"}}}))
    with pytest.raises(E.NotExpectedSet, match="drawings-only take-off changed"):
        E.require(out, golden, B.JOB)
    (golden / "drawn-set.json").write_text(json.dumps({"jobs": {B.JOB: {"takeoff_sha256": "aaa"}}}))
    p = out / B.JOB / E.EXPECTED
    p.write_text(p.read_text().replace("26.0", "27.0"))
    with pytest.raises(E.NotExpectedSet, match="changed since it was approved"):
        E.require(out, golden, B.JOB)


def test_everyday_sessions_read_the_approved_key_without_the_drawings_only_set(exp_dir):
    """W1.196: an everyday session passes no drawings-only set; approval and the hash still bind the key."""
    out, _ = exp_dir
    with pytest.raises(E.NotExpectedSet, match="not approved"):
        E.require(out, None, B.JOB)
    E.approve(out, B.JOB, "Florin 16 Dec")
    assert E.require(out, None, B.JOB)["job"] == B.JOB
    p = out / B.JOB / E.EXPECTED
    p.write_text(p.read_text().replace("26.0", "27.0"))
    with pytest.raises(E.NotExpectedSet, match="changed since it was approved"):
        E.require(out, None, B.JOB)


def test_the_plain_judge_says_when_the_drawings_only_check_was_not_made(monkeypatch):
    """W1.196: the everyday judge has no drawings-only set; its report must say the staleness check was not made."""
    from pathlib import Path
    monkeypatch.setattr(J, "score_job", lambda *a: {})
    for golden, said in ((None, True), (Path("d"), False)):
        res = J.score(Path("e"), golden, Path("r"), [B.JOB])
        assert res["stale_checked"] is not said and ("Not checked" in J.to_markdown(res)) is said


# ------------------------------------------------------------------------------------------------ the judge
def _exp():
    return _expected()[1]


def test_the_plain_judge_bands_each_expected_line_on_the_key_alone():
    exp = _exp()
    ours = [  # carpet per room on ff (summed: 25.0 vs 26.0, within 10%), batten 4 vs 2 (over 50%),
        {"id": "h1", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "ff", "unit": "m2", "value": 13.0},
        {"id": "h2", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "ff", "unit": "m2", "value": 12.0},
        {"id": "h3", "node": "lighting.batten_nr", "building": "B1", "storey": "gf", "unit": "nr", "value": 4.0},
        {"id": "h4", "node": "floor_finish.timber_skirting_m", "building": "B1", "storey": "ff", "unit": "m2",
         "value": 9.0},                                              # skirting in m2: unit mismatch
        {"id": "h5", "node": "floor_finish.vinyl_finish", "building": "B1", "storey": "gf", "unit": "m2",
         "value": 8.0}]                                              # not in the expected set: ours only
    res = J.join(exp, ours)
    band = {r["node"]: r["band"] for r in res["rows"]}
    assert band == {"floor_finish.carpet_finish": "b10", "lighting.batten_nr": "over50",
                    "floor_finish.timber_skirting_m": "unit_mismatch", "low_floor.concrete_slab_m2": "not_found"}
    assert res["refs"] == {"R2": "b10", "R3": "b10", "R4": "unit_mismatch", "R6": "over50", "R8": "not_found"}
    assert res["cum"] == {"le10": 1, "le25": 1, "le50": 1} and res["lines"]["cum"]["le10"] == 2
    assert [r["node"] for r in res["ours_only"]] == ["floor_finish.vinyl_finish"]


def test_a_side_at_building_level_sums_both_sides_over_storeys():
    exp = {"lines": [{"id": "X1", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "gf",
                      "unit": "m2", "quantity": 10.0, "from": ["R1"]},
                     {"id": "X2", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "ff",
                      "unit": "m2", "quantity": 20.0, "from": ["R2"]}]}
    ours = [{"id": "d1", "node": "floor_finish.carpet_finish", "building": "B1", "storey": None, "unit": "m2",
             "value": 28.0}]
    res = J.join(exp, ours)
    assert [(r["storey"], r["expected"], r["ours"], r["band"]) for r in res["rows"]] == [("all", 30.0, 28.0, "b10")]


def test_the_key_set_finds_an_entry_by_node_building_and_storey():
    exp = _exp()
    ks = {"entries": [{"id": "e1", "node": "floor_finish.carpet_finish", "buildings": ["B1"], "storeys": ["ff"]},
                      {"id": "e2", "node": "lighting.batten_nr", "buildings": ["B1"], "storeys": ["ff"]},
                      {"id": "e3", "node": "low_floor.concrete_slab_m2", "buildings": ["B1"], "storeys": ["all"]},
                      {"id": "e4", "node": "ext_wall.brick", "buildings": ["B1"], "storeys": ["all"]}]}
    inv = J.keyset_found(exp, ks)
    st = {r["node"]: r["status"] for r in inv["rows"]}
    assert st == {"floor_finish.carpet_finish": "found", "lighting.batten_nr": "not_found",
                  "floor_finish.timber_skirting_m": "not_found", "low_floor.concrete_slab_m2": "found"}
    assert inv["ours_only"] == ["e4"]


def test_a_run_with_other_buildings_is_refused_not_joined_by_guess():
    with pytest.raises(J.JudgeError, match="buildings"):
        J.check_buildings({"buildings": ["B1", "site"]}, {"buildings": [{"id": "B1"}, {"id": "B2"}]}, B.JOB)
    J.check_buildings({"buildings": ["B1", "site"]}, {"buildings": [{"id": "B1"}, {"id": "site"}]}, B.JOB)


def test_draft_lines_join_on_their_key_and_total_rows_are_left_out():
    dr = {"lines": [{"line_id": "t:e1", "total": True, "node": "floor_finish.carpet_finish", "quantity": None},
                    {"line_id": "k:e1/B1/ff", "node": "floor_finish.carpet_finish", "unit": "m2", "quantity": 26.0,
                     "key": {"building": "B1", "storey": "ff", "room": None}}]}
    got = J.draft_lines(dr)
    assert got == [{"id": "k:e1/B1/ff", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "ff",
                    "unit": "m2", "value": 26.0}]
    assert {r["node"]: r["band"] for r in J.join(_exp(), got)["rows"]}["floor_finish.carpet_finish"] == "b10"
