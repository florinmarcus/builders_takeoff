"""W1.200 (ADR 0107): NRM 1 for whole buildings, NRM 2 work sections for trade packages. No NRM text in the map."""
import pytest

from evals import dictionary as DI
from evals import expected_set as E
from evals import nrm2 as N


def test_the_map_names_real_nodes_and_its_own_sections():
    assert N.check_map(N.load(), E.node_table(DI.load())) == []


def test_kind_picks_the_standard_and_an_unknown_kind_is_refused():
    assert N.standard("whole_building") == "NRM 1" and N.standard("trade_package") == "NRM 2"
    with pytest.raises(N.NotMapped):
        N.standard("refurb")


def test_dry_lining_nodes_map_to_partitions_and_an_unmapped_node_is_refused():
    assert N.section_of("int_wall.metal_stud_partition") == {
        "section": "20", "item": "metal stud partition, lined both faces", "height_banded": True}
    assert N.section_of("false_ceiling.plasterboard")["section"] == "30"
    with pytest.raises(N.NotMapped, match="no NRM 2 work section"):
        N.section_of("fnd.strip_m")


def test_height_bands_come_from_given_edges_only():
    edges = [3.0, 4.5]                                   # invented edges for the test; real ones are not in git
    assert [N.height_band(h, edges) for h in (2.4, 3.0, 4.0, 6.0)] == [
        "up to 3 m", "up to 3 m", "3 to 4.5 m", "over 4.5 m"]
    for bad in ([], [4.5, 3.0], [0, 3.0]):
        with pytest.raises(N.NotMapped):
            N.height_band(3.0, bad)


def test_a_broken_map_is_reported():
    m = {"sections": {"20": "x"}, "nodes": {"no.such_node": {"section": "99", "item": "", "height_banded": "yes"}}}
    assert len(N.check_map(m, {})) == 4


def test_a_bad_height_or_an_empty_map_is_refused():
    for h in (float("nan"), 0, -1.0, None, True):
        with pytest.raises(N.NotMapped):
            N.height_band(h, [3.0])
    with pytest.raises(N.NotMapped):
        N.section_of("int_wall.stud_partition", {})


def test_linings_band_by_width_skirting_paint_by_girth_and_one_band_kind_only():
    """W1.205, checked against the NRM 2 text in the private repo: wall linings are banded by width on face
    (section 20), decoration of skirtings by girth (section 29); partitions keep their height bands."""
    m = N.load()["nodes"]
    for k in ("wall_finish.plasterboard_board", "wall_finish.stud_lining_finish"):
        assert m[k]["width_banded"] and not m[k]["height_banded"]
    assert m["floor_finish.skirting_paint_m"]["girth_banded"] and m["floor_finish.skirting_paint_m"]["section"] == "29"
    bad = {"nodes": {"x": {"section": "20", "item": "w", "height_banded": True, "width_banded": True}},
           "sections": {"20": "s"}}
    assert any("one band kind" in p for p in N.check_map(bad, {"x": {}}))
    assert N.band(0.25, [0.3], "girth") == "up to 0.3 m" and N.band(1.2, [0.3], "width") == "over 0.3 m"
    with pytest.raises(N.NotMapped, match="a missing girth is a question"):
        N.band(None, [0.3], "girth")


def test_a_node_nrm2_measures_in_another_unit_points_to_the_node_to_use():
    m, nodes = N.load(), {n["id"]: n for n in DI.nodes(DI.load())}
    for old, new in (("int_wall.fair_end_nr", "int_wall.fair_end_m"), ("int_door.trim_nr", "int_door.trim_m")):
        assert m["nodes"][old]["nrm2_unit"] == "m" and m["nodes"][old]["use"] == new and nodes[new]["unit"] == "m"
    broken = m | {"nodes": m["nodes"] | {"int_door.trim_nr": m["nodes"]["int_door.trim_nr"] | {"use": "int_door.trim_nr"}}}
    assert any("is not in m" in p for p in N.check_map(broken, nodes))


def test_items_with_no_nrm2_item_name_the_nearest_work_and_stay_mapped():
    m = N.load()["nodes"]
    for k in ("int_wall.niche_nr", "int_wall.false_chimney_breast_nr", "alter.make_good_junction_nr"):
        assert m[k]["nrm2_item"] == "none" and m[k]["nearest"].strip() and N.section_of(k)


@pytest.mark.parametrize("entry,problem", [
    ({"width_banded": "yes"}, "must be true or false"),
    ({"girth_banded": 1}, "must be true or false"),
    ({"nrm2_item": "some"}, "nrm2_item is only 'none'"),
    ({"nrm2_item": "none", "nearest": " "}, "nrm2_item is only 'none'"),
    ({"nrm2_unit": "m"}, "`use` must name a mapped node"),
    ({"nrm2_unit": "m", "use": "dict.only_m"}, "`use` must name a mapped node"),
])
def test_a_broken_map_entry_is_named(entry, problem):
    m = {"sections": {"20": "s"}, "nodes": {"x": {"section": "20", "item": "w", "height_banded": False} | entry}}
    assert any(problem in p for p in N.check_map(m, {"x": {}, "dict.only_m": {"unit": "m"}}))


def test_the_nodes_the_trade_package_keys_use_are_mapped():
    """W1.205 (d): the nodes of B-002's and B-004's answer keys have NRM 2 entries; soffit insulation waits for
    the NRM 2 insulation text (P245)."""
    m = N.load()["nodes"]
    for k in ("false_ceiling.paint_paint_m", "false_ceiling.upstand_m", "floor_finish.skirting_paint_m2",
              "int_door.decoration_item", "int_wall.stud_partition_extra_over"):
        assert N.section_of(k, N.load()) and m[k]["section"] in ("20", "29")
    assert m["floor_finish.skirting_paint_m2"]["use"] == "floor_finish.skirting_paint_m"
    assert "upper_floor.rigid_insulation" not in m
