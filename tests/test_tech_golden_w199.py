"""W1.99 (ADR 0088): the expected set in OUR terms. A firm line priced per point ("lighting points 10") is split into
the kinds the drawings show, counted twice; a line never sits on a twin node. Invented lines (T-EX04), no firm text,
no model: the counting answers are written here by hand (the live counter is on the prompt bench).

All cases fail on main before W1.99 (no `split_kinds`, no `twin_of`, no count step).
"""
import json

import pytest

from evals import bench_expected as B
from evals import expected_set as E
from extract import dictionary as DI
from extract.tasks import CallModel

pytestmark = [pytest.mark.techgolden]

NODES = E.node_table(DI.load())
LINES, JOB = B.LINES4, B.JOB4
PEND, DOWN, WALL = "lighting.pendant_point_nr", "lighting.downlight_nr", "lighting.wall_light_nr"


def _diff(placed: dict | None = None) -> dict:
    """Every line agreed, as placed by hand."""
    run = {"answers": {r: E.clean(a | {"ref": r}, NODES) for r, a in (placed or B.PLACED4).items()}}
    return E.diff(run, run)


def _build(k1, k2, placed=None, lines=LINES):
    """R2 (lighting points 10) counted as k1 and k2; R5 (power points 9): 5 twin + 4 USB sockets in both runs."""
    d = _diff(placed)
    items = E.to_count(lines, d, None, NODES)
    sockets = {"power.twin_socket_nr": 5, "power.usb_socket_nr": 4}
    runs = tuple({"items": items, "answers": {r: _ans(k if r == "R2" else sockets) for r in items}} for k in (k1, k2))
    return E.build_expected(lines, d, None, NODES, JOB, None, runs)


def _ans(kinds: dict | None) -> dict:
    return {"kinds": None if kinds is None else {k: {"count": c, "pages": [{"page": "P002", "count": c}], "saw": "x"}
                                                 for k, c in kinds.items()}, "saw": "x"}


# ------------------------------------------------------------------------------------------- the dictionary marks
def test_the_dictionary_marks_the_point_nodes_with_their_kinds_and_the_twins_with_the_node_kept():
    assert DI.check_marks(DI.load()) == []
    assert {PEND, DOWN, WALL} <= set(DI.split_kinds(NODES["lighting.point_nr"]))
    assert "power.usb_socket_nr" in DI.split_kinds(NODES["power.power_point_nr"])
    assert DI.twin_of(NODES["power.consumer_unit_nr"]) == "mains_dist.consumer_unit_nr"
    assert DI.twin_of(NODES["mains_dist.distribution_board_nr"]) == "mains_dist.consumer_unit_nr"
    assert DI.twin_of(NODES["lift.platform_item"]) == "lift.platform_nr"
    assert DI.twin_of(NODES["mains_dist.consumer_unit_nr"]) is None


def test_a_twin_pointing_at_a_twin_or_a_kind_of_another_unit_fails_the_dictionary_check():
    dic = DI.load()
    for g in dic["groups"]:
        for e in g["elements"]:
            for n in e["nodes"]:
                if n["id"] == "mains_dist.consumer_unit_nr":
                    n["twin_of"] = "lift.platform_nr"
                if n["id"] == "lighting.point_nr":
                    n["split_kinds"] = n["split_kinds"] + ["lighting.strip_item"]
    errs = DI.check_marks(dic)
    assert any("power.consumer_unit_nr: twin_of" in x for x in errs)
    assert any("lighting.strip_item" in x for x in errs)


# ------------------------------------------------------------------------------------------- the split (rule 1)
def test_lighting_points_10_with_6_pendants_and_4_downlights_drawn_become_two_expected_lines_6_and_4():
    exp = _build({PEND: 6, DOWN: 4}, {PEND: 6, DOWN: 4})
    by = {x["node"]: x for x in exp["lines"]}
    assert "lighting.point_nr" not in by and WALL not in by                    # a kind not drawn is not added
    assert (by[PEND]["quantity"], by[DOWN]["quantity"]) == (6.0, 4.0)
    assert by[PEND]["split_from"] == ["R2"] and by[PEND]["from"] == [f"R2:{PEND}"]
    assert by[DOWN]["from"] == [f"R2:{DOWN}"] and (by[DOWN]["building"], by[DOWN]["storey"]) == ("B1", "all")
    assert exp["counts"]["split"] == 2 and {x["ref"]: x["status"] for x in exp["counted"]} == {"R2": "split", "R5": "split"}
    assert "| R2 | lighting.point_nr | 10 | split |" in E.table(exp)


def test_kinds_summing_to_7_against_the_firm_10_are_flagged_split_differs_and_the_firm_total_is_kept_unscored():
    exp = _build({PEND: 4, DOWN: 3}, {PEND: 4, DOWN: 3})
    assert not [x for x in exp["lines"] if x["node"] in ("lighting.point_nr", PEND, DOWN)]
    assert [(x["ref"], x["why"]) for x in exp["not_scored"]] == [("R2", "split_differs")]
    assert {"ref": "R2", "flag": "split_differs", "with": "-"} in exp["review"]


def test_a_sum_within_10_percent_splits_and_a_count_the_two_runs_disagree_on_is_not_scored():
    within = _build({PEND: 6, DOWN: 5}, {PEND: 6, DOWN: 5})                   # 11 vs 10: within 10%
    assert {x["node"]: x["quantity"] for x in within["lines"] if x["node"] in (PEND, DOWN)} == {PEND: 6.0, DOWN: 5.0}
    apart = _build({PEND: 6, DOWN: 4}, {PEND: 4, DOWN: 4})                    # 6 vs 4: over 5%
    assert [(x["ref"], x["why"]) for x in apart["not_scored"]] == [("R2", "count_differs")]
    one = _build({PEND: 6, DOWN: 4}, {PEND: 6})                               # one run never saw the downlights
    assert [(x["ref"], x["why"]) for x in one["not_scored"]] == [("R2", "count_differs")]


def test_no_kind_on_any_page_keeps_the_line_on_its_point_node_as_the_firm_counts_it():
    exp = _build(None, None)
    pt = next(x for x in exp["lines"] if x["node"] == "lighting.point_nr")
    assert pt["quantity"] == 10.0 and pt["from"] == ["R2"] and "R2: per point, no_kinds" in pt["flags"]


def test_a_firm_line_already_on_a_kind_node_stops_the_split_so_nothing_is_counted_twice():
    placed = B.PLACED4 | {"R3": {"outcome": "node", "node": DOWN, "building": "B1", "storey": "gf"}}
    extra = {"ref": "R3", "section": "Electrical", "description": "Recessed downlights to garage", "unit": "nr",
             "quantity": 3, "code": "5.8.3"}
    exp = _build({PEND: 6, DOWN: 4}, {PEND: 6, DOWN: 4}, placed, LINES + [extra])
    q = {x["node"]: x["quantity"] for x in exp["lines"]}
    assert q["lighting.point_nr"] == 10.0 and q[DOWN] == 3.0 and PEND not in q
    assert {"ref": "R2", "flag": "kept_kind_also_priced", "with": "R3"} in exp["review"]


def test_the_sum_refuses_to_run_without_both_counting_runs():
    with pytest.raises(E.NotExpectedSet, match="priced per point"):
        E.build_expected(LINES, _diff(), None, NODES, JOB)


# ---------------------------------------------------------------------------------------------- the count step
def test_the_counter_reads_the_cited_pages_and_the_symbol_pages_and_its_answer_is_checked():
    good = {"answers": [{"ref": "R2", "kinds": [
        {"node": PEND, "count": 6, "pages": [{"page": "P002", "count": 2}, {"page": "P003", "count": 4}], "saw": "a"},
        {"node": DOWN, "count": 4, "pages": [{"page": "P002", "count": 4}], "saw": "b"}]}]}
    bad = {"answers": [{"ref": "R2", "kinds": [
        {"node": PEND, "count": 6, "pages": [{"page": "P009", "count": 5}], "saw": "a"},
        {"node": "lighting.strip_item", "count": 1, "pages": [{"page": "P002", "count": 1}], "saw": "c"}]}]}
    prompts = []

    def call(p):
        prompts.append(p)
        return json.dumps(bad if len(prompts) == 1 else good), 0.0, 0.0
    tags = {"R2": {"page": "P002", "searched": "P002, P003"}}                  # the line check's list as a string
    c = E.count(CallModel(call), LINES[:1], _diff(), None, NODES, tags, ["P004"], lambda r: f"reading of {r}", JOB, 1)
    assert "### Page P002" in prompts[0] and "### Page P003" in prompts[0] and "### Page P004" in prompts[0]
    assert "pages ['P009'] are not among the pages given" in prompts[1]
    assert "the page counts must be whole numbers adding up to `count`" in prompts[1]
    assert "kind 'lighting.strip_item' is not one of the line's kinds" in prompts[1]
    assert c["answers"]["R2"]["kinds"][PEND]["count"] == 6 and set(c["items"]) == {"R2"}


# --------------------------------------------------------------------------------------------- the twins (cause D)
def test_a_placement_on_a_twin_node_is_an_error_naming_the_node_kept():
    a = {"ref": "R5", "outcome": "node", "node": "mains_dist.distribution_board_nr", "building": "B1"}
    assert E.check_placement(a, NODES, {"B1", "site"}, B.STOREYS) == \
        ["R5: node mains_dist.distribution_board_nr is a twin of mains_dist.consumer_unit_nr: "
         "place the line on mains_dist.consumer_unit_nr"]


def test_no_expected_line_sits_on_a_twin_the_sum_refuses_one():
    placed = B.PLACED4 | {"R4": {"outcome": "node", "node": "lift.platform_item", "building": "B1"}}
    with pytest.raises(E.NotExpectedSet, match="twin node"):
        E.build_expected(LINES, _diff(placed), None, NODES, JOB)


def test_the_v3_prompts_show_the_marks_and_the_v2_prompts_stay_as_recorded():
    nodes = {k: NODES[k] for k in ("lighting.point_nr", "power.consumer_unit_nr", PEND)}
    v3 = E.render_rewrite(LINES, nodes, B.BUILDINGS, B.STOREYS, JOB, 1)
    assert '"twin of mains_dist.consumer_unit_nr"' in v3 and "per point; kinds:" in v3
    v2 = E.render_rewrite(LINES, nodes, B.BUILDINGS, B.STOREYS, JOB, 1, E.PROMPTS / "expected_rewrite.v2.md")
    assert "twin of" not in v2.split("## Nodes")[1] and "per point" not in v2.split("## Nodes")[1]
    d = {"R5": {"run1": {"node": "power.consumer_unit_nr"}, "run2": {"node": "power.consumer_unit_nr"}}}
    assert "mains_dist.consumer_unit_nr" in E.verify_nodes(d, NODES)           # the kept node, from another element
