"""Data dictionary and job key set (W1.34, ADR 0055): one tree of nodes, every node an outcome, every line on a node,
door and window counts from house elements. A made-up job, end to end, no model."""
import json

import pytest

from extract import draft as D
from extract import keyed as KD
from extract import keys as KY
from extract import measures as M
from extract import nodes as N


def q(i, v, unit="m2", storey=None):
    return {"id": i, "unit": unit, "value": v, "expr": str(v), "storey": storey}


HOUSE = {"storeys": [{"id": "GF"}, {"id": "FF"}], "quantities": [
    q("wall_lining_dry_gf", 200.0), q("wall_lining_wet_ff", 60.0), q("wall_tiling_ff", 45.0),
    q("ceiling_dry_gf", 95.0), q("ceiling_dry_ff", 90.0), q("floor_living_gf", 40.0), q("floor_circulation_ff", 12.0),
    q("floor_wet_ff", 9.0), q("int_wall_stud70_ff", 90.0),
    q("roof_pitched_slope_area", 120.0), q("roof_flat_garage_area", 18.5), q("roof_flat_rear_area", 6.0),
    q("roof_flat_total", 24.5), q("eaves_length", 30.0, "m"), q("hip_length", 12.0, "m"),
    q("ceiling_sloping_ff", 22.0, storey="FF"), q("downpipe_count", 4, "nr"),
    q("found_trench_length_external", 40.0, "m"), q("site_strip_area", 110.0)],
    "elements": [
        {"id": "e1", "kind": "window", "tag": "W1-W4", "storey": "GF", "count": 4, "type": "casement"},
        {"id": "e2", "kind": "window", "tag": "W5", "storey": "FF", "count": 1, "type": "casement"},
        {"id": "e3", "kind": "external door", "tag": "D1", "storey": "GF", "count": 1, "type": "front"},
        {"id": "e4", "kind": "internal door", "tag": "D2", "storey": "FF", "count": 6, "type": "FD30"},
        {"id": "e5", "kind": "internal door", "tag": "D3", "storey": "GF", "type": "pocket"}]}


@pytest.fixture
def ks():
    return N.keyset(HOUSE, job="X-001")


def node(ks, i):
    return next(n for n in ks["nodes"] if n["id"] == i)


def test_dictionary_is_one_tree_with_fixed_enums_and_keys_reads_them():
    dic = N.load()
    assert KY.FACES == tuple(dic["enums"]["faces"]) and KY.OUTCOMES == ("measured", "question", "not_on_job")
    assert KY.same_lists() == []
    ns = N.nodes(dic)
    assert len({n["id"] for n in ns}) == len(ns)
    for n in ns:
        assert n["unit"] in KY.UNITS and n["faces"] in KY.FACES and (n.get("layer") or "whole") in KY.LAYERS
        assert n["element"].startswith(n["group"] + ".") and len(n["source"]) in (1, 2)
    groups = {n["group"] for n in ns}
    assert {"1.1", "2.3", "2.5", "2.6", "2.7", "2.8", "3.1", "3.2", "3.3"} <= groups
    assert node({"nodes": ns}, "ceiling_sloped")["element"] == "3.3.1"


def test_every_node_has_an_outcome_and_house_quantities_land_once(ks):
    assert N.check_keyset(ks) == []
    out = {n["id"]: n["outcome"] for n in ks["nodes"]}
    assert set(out.values()) <= set(KY.OUTCOMES) and len(out) == len(N.nodes())
    assert out["roof_pitched"] == "measured" and out["roof_verge"] == "not_on_job"
    assert node(ks, "roof_verge")["reason"]
    flat = node(ks, "roof_flat")
    assert [x["key"] for x in flat["instances"]] == ["q:roof_flat_garage_area", "q:roof_flat_rear_area"]  # total dropped
    assert N.query(ks, "roof_flat")["quantity"] == 24.5
    assert N.query(ks, "ceiling_sloped")["quantity"] == 22.0 and node(ks, "ceiling_sloped")["layer"] == "extra_over"
    keys = [x["key"] for n in ks["nodes"] for x in n["instances"]]
    assert len(keys) == len(set(keys))


def test_door_and_window_counts_come_from_the_house_elements(ks):
    assert N.query(ks, "window")["quantity"] == 5.0 and N.query(ks, "ext_door")["quantity"] == 1.0
    door = node(ks, "int_door")
    assert door["outcome"] == "measured" and N.query(ks, "int_door")["quantity"] == 6.0
    assert any(x.get("question") for x in door["instances"])        # the pocket door has no count: a question
    ln = KD.house_line({"section": "2.8.1", "description": "FD30 doors", "unit": "item", "qty": "e:e4 + e:e1"},
                       HOUSE, set())
    assert ln["quantity"] == 10.0 and ln["unit"] == "nr" and ln["key"]["kind"] == "element" and KY.problems(ln) == []
    bad = KD.house_line({"section": "2.8.1", "description": "Pocket", "unit": "nr", "qty": "e:e5"}, HOUSE, set())
    assert bad["quantity"] is None and bad["problem"].startswith("refused")


def test_an_unknown_enum_or_a_node_with_no_outcome_fails(ks):
    broken = json.loads(json.dumps(ks))
    broken["nodes"][0]["outcome"] = None
    broken["nodes"][1]["faces"] = "gable"
    probs = N.check_keyset(broken)
    assert len(probs) == 2


def test_freeze_writes_once_and_refuses_another_house(tmp_path, ks):
    N.freeze(tmp_path, ks)
    assert N.freeze(tmp_path, N.keyset(HOUSE, job="X-001"))["house_sha"] == ks["house_sha"]
    other = json.loads(json.dumps(HOUSE))
    other["quantities"][0]["value"] = 1.0
    with pytest.raises(SystemExit):
        N.freeze(tmp_path, N.keyset(other))


def test_code_writes_one_line_per_instance_and_the_checks_pass(ks):
    ms = M.measures(HOUSE)
    code = KD.ks_lines(ks, ms)
    assert len(code) == len(N.instances(ks))
    chk = KD.check_ks(code, ks)
    assert chk["ok"], chk
    assert chk["lines_on_node_share"] == 1.0 and chk["keyed_share"] == 1.0 and chk["nodes_with_outcome"] == chk["nodes"]
    slope = next(ln for ln in code if ln["node"] == "ceiling_sloped")
    assert slope["extra"] and slope["key"]["layer"] == "extra_over"


def test_merge_joins_words_others_and_fails_a_line_off_node(ks):
    ms = M.measures(HOUSE)
    code = KD.ks_lines(ks, ms)
    liv = next(ln["line_id"] for ln in code if ln["node"] == "floor_living")
    circ = next(ln["line_id"] for ln in code if ln["node"] == "floor_circulation")
    wet = next(ln["line_id"] for ln in code if ln["node"] == "floor_wet")
    got = {"join": [{"line_ids": [liv, circ], "description": "Oak floor, living rooms and halls"},
                    {"line_ids": [liv, wet], "description": "again"}],
           "lines": [{"section": "9 Preliminaries", "description": "Site set-up", "unit": "item", "qty": None},
                     {"section": "2.3.2 Roof", "description": "Slates again", "unit": "m2", "qty": "q:roof_pitched_slope_area"},
                     {"section": "2.3.4 Roof drainage", "description": "Downpipes", "unit": "nr", "qty": "q:downpipe_count"}]}
    lines, probs = KD.merge_ks(code, got, HOUSE, ms, ks)
    by = {ln["description"]: ln for ln in lines}
    assert by["Oak floor, living rooms and halls"]["quantity"] == 52.0
    assert by["Oak floor, living rooms and halls"]["nodes"] == ["floor_circulation", "floor_living"]
    assert any("join refused" in p for p in probs)
    assert by["Site set-up"]["node"] == "9.other" and by["Slates again"]["quantity"] is None
    assert by["Downpipes"]["quantity"] is None                         # the code line holds q:downpipe_count
    chk = KD.check_ks(lines, ks)
    assert chk["ok"], chk
    assert N.query(lines, "floor_living")["quantity"] == 52.0
    off = lines + [{"description": "stray", "unit": "m2", "quantity": 3.0}]
    assert not KD.check_ks(off, ks)["ok"]
    dropped = [ln for ln in lines if ln.get("node") != "window"]
    assert KD.check_ks(dropped, ks)["instances_unused"]


def test_firm_lines_tag_onto_the_same_nodes_or_other():
    ns = N.nodes()
    assert N.tag_firm({"code": "2.3.2", "unit": "m", "description": "Hip tiles bedded"}, ns) == "roof_hip"
    assert N.tag_firm({"code": "2.6.1", "unit": "nr", "description": "Casement window W1"}, ns) == "window"
    assert N.tag_firm({"code": "2.3.2", "unit": "item", "description": "Lead work generally"}, ns) == "2.3.other"
    assert N.tag_firm({"code": "9.1", "unit": "week", "description": "Site manager"}, ns) == "9.1.other"


def test_build_v12_end_to_end(tmp_path):
    (tmp_path / "house.json").write_text(json.dumps(HOUSE), encoding="utf-8")
    (tmp_path / "specs.json").write_text(json.dumps({"items": []}), encoding="utf-8")
    (tmp_path / "scrapbook.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"words": [], "questions": [{"node": "roof_verge", "q": "verges on the gable?"}],
                           "lines": [{"section": "9 Preliminaries", "description": "Scaffold", "unit": "week",
                                      "qty": None}] if "9 Main" in prompt else []}), 0.1, 1
    d = D.build(tmp_path, call, jobs=1, prompt=tmp_path / "draft.v12.md")
    assert d["keyset"] and (tmp_path / "keyset.json").exists()
    kc = d["key_check"]
    assert kc["ok"], kc
    assert kc["nodes_with_outcome"] == kc["nodes"] and kc["lines_on_node_share"] == 1.0
    assert any("NOT ON THIS JOB" in p for p in seen) and all("never write" in p for p in seen)
    assert d["questions"]
    ks = json.loads((tmp_path / "keyset.json").read_text(encoding="utf-8"))
    for n in ks["nodes"]:
        if n["outcome"] == "measured":
            assert N.query(d["lines"], n["id"])["quantity"] == pytest.approx(N.query(ks, n["id"])["quantity"])
